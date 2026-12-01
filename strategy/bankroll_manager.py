"""
Kelly Criterion & Autonomous Dynamic Bankroll Manager (with Adaptive Calibrations)
"""
import math
from typing import Dict, Any, List
import config
from database.db import db

class BankrollManager:
    def __init__(self):
        pass

    # --- Közgazdasági & Kvantitatív Portfólió Modell ---
    def determine_portfolio_tier(self, active_bankroll: float) -> Dict[str, Any]:
        """
        Közgazdasági Lépcsős Tőkeszint Meghatározása (Tier System):
        Biztosítja a fegyelmezett, lépcsőzetes növekedést anélkül, hogy a tétek elszállnának.
        """
        if active_bankroll < 300000.0:
            return {
                "tier_name": "Tier 1 (Magvető / Alapszint)",
                "tier_level": 1,
                "min_stake": 500.0,
                "max_stake": 3000.0,
                "base_cushion": 115000.0,
                "target_threshold": 160000.0
            }
        elif active_bankroll < 1000000.0:
            return {
                "tier_name": "Tier 2 (Növekedési Lépcső)",
                "tier_level": 2,
                "min_stake": 1500.0,
                "max_stake": 7500.0,
                "base_cushion": 350000.0,
                "target_threshold": 500000.0
            }
        elif active_bankroll < 3000000.0:
            return {
                "tier_name": "Tier 3 (Haladó Tőkefelhalmozó)",
                "tier_level": 3,
                "min_stake": 3000.0,
                "max_stake": 15000.0,
                "base_cushion": 1200000.0,
                "target_threshold": 1600000.0
            }
        else:
            return {
                "tier_name": "Tier 4 (Intézményi Vagyonkezelő)",
                "tier_level": 4,
                "min_stake": 5000.0,
                "max_stake": 25000.0,
                "base_cushion": 3000000.0,
                "target_threshold": 4000000.0
            }

    def check_and_execute_autonomous_profit_skim(self, bankroll_state: Dict[str, Any], candidate_bets: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        100% Autonóm Közgazdasági Profit-Megosztó Motor:
        Nem vonja el az összes profitot, hanem egyensúlyt teremt:
        - 70-80% megy a Széfbe (biztos lezárt nyereség)
        - 20-30% marad az aktív tőkében (ez táplálja a következő szintlépést!)
        """
        active_bankroll = float(bankroll_state.get("active_bankroll_huf", bankroll_state.get("bankroll_huf", config.STARTING_BANKROLL)))
        free_capital = float(bankroll_state.get("free_capital_huf", active_bankroll))
        dd = float(bankroll_state.get("drawdown_percentage", 0.0))
        effective_mode = self.determine_effective_risk_mode(bankroll_state)

        tier = self.determine_portfolio_tier(active_bankroll)
        target_threshold = tier["target_threshold"]
        base_cushion = tier["base_cushion"]

        if active_bankroll >= target_threshold and free_capital >= base_cushion:
            surplus = active_bankroll - base_cushion
            
            # Dinamikus közgazdasági megosztási arány a piaci kockázat függvényében
            if dd > 10.0 or effective_mode == "conservative":
                vault_pct = 0.80  # 80% Széf / 20% Újrabefektetés
            elif effective_mode == "aggressive":
                vault_pct = 0.60  # 60% Széf / 40% Újrabefektetés
            else:
                vault_pct = 0.70  # 70% Széf / 30% Újrabefektetés (Standard Arany Középút)

            vault_share = round((surplus * vault_pct) / 100.0) * 100.0
            reinvest_share = surplus - vault_share

            if vault_share >= 10000.0:
                new_vault = db.deposit_to_vault(
                    vault_share,
                    f"🏦 Közgazdasági Profit-Megosztás ({int(vault_pct*100)}% Széf / {int((1-vault_pct)*100)}% Tőkenövelés): {vault_share:,.0f} Ft zárolva a Széfbe."
                )
                new_active = active_bankroll - vault_share
                new_tier = self.determine_portfolio_tier(new_active)

                return {
                    "skim_executed": True,
                    "vault_share_huf": vault_share,
                    "reinvest_share_huf": reinvest_share,
                    "vault_pct": int(vault_pct * 100),
                    "reinvest_pct": int((1 - vault_pct) * 100),
                    "new_active_bankroll_huf": new_active,
                    "total_vault_huf": new_vault,
                    "tier_info": new_tier["tier_name"],
                    "reason": f"Közgazdasági Tőkeallokáció: Az AI a megtermelt {surplus:,.0f} Ft profittöbbletből {vault_share:,.0f} Ft-ot ({int(vault_pct*100)}%) a Széfbe zárolt, míg {reinvest_share:,.0f} Ft-ot ({int((1-vault_pct)*100)}%) az aktív tőkealapba fektetett a {new_tier['tier_name']} szintlépéshez!"
                }
        return {"skim_executed": False}

    def determine_effective_risk_mode(self, bankroll_state: Dict[str, Any], recent_drawdown: float = 0.0) -> str:
        """
        Autonomous risk profile determination based on experience & portfolio health:
        - If Drawdown > 12% -> Shift to 'conservative' (capital preservation mode)
        - If Bankroll up > 15% and Drawdown < 4% -> Shift to 'aggressive' (growth acceleration)
        - Otherwise -> 'balanced' (quarter Kelly optimum)
        """
        if config.DEFAULT_RISK_MODE != "auto":
            return config.DEFAULT_RISK_MODE

        dd = bankroll_state.get("drawdown_percentage", recent_drawdown)
        roi = bankroll_state.get("roi_percentage", 0.0)

        if dd > 12.0:
            return "conservative"
        elif roi > 15.0 and dd < 4.0:
            return "aggressive"
        else:
            return "balanced"

    def calculate_stake(
        self,
        bankroll_state: Dict[str, Any],
        model_prob: float,
        odds: float,
        ev_percent: float,
        risk_mode: str = "auto",
        league: str = "Global",
        market: str = "1X2"
    ) -> Dict[str, Any]:
        """
        Computes the mathematically optimal stake using the Fractional Kelly Criterion + Tier Constraints:
        f* = ((b * p - q) / b) * AdaptiveMultiplier
        """
        free_capital = bankroll_state.get("free_capital_huf", config.STARTING_BANKROLL)
        active_bankroll = bankroll_state.get("active_bankroll_huf", bankroll_state.get("bankroll_huf", config.STARTING_BANKROLL))
        
        if free_capital <= 1000.0 or odds <= 1.0 or model_prob <= 0.0:
            return {"stake_huf": 0.0, "kelly_fraction": 0.0, "effective_mode": "conservative"}

        effective_mode = self.determine_effective_risk_mode(bankroll_state) if risk_mode == "auto" else risk_mode
        kelly_fraction_multiplier = config.KELLY_FRACTION_MAP.get(effective_mode, 0.25)
        max_stake_percent = config.MAX_STAKE_PERCENT_MAP.get(effective_mode, 0.04)

        b = odds - 1.0
        p = model_prob
        q = 1.0 - p

        raw_kelly = (b * p - q) / b

        if raw_kelly <= 0:
            return {"stake_huf": 0.0, "kelly_fraction": 0.0, "effective_mode": effective_mode}

        # Apply fractional Kelly
        fractional_kelly = raw_kelly * kelly_fraction_multiplier

        # Cap by maximum allowed single-bet percentage
        final_stake_fraction = min(fractional_kelly, max_stake_percent)
        
        # Calculate raw HUF stake based on active working bankroll
        calculated_huf = active_bankroll * final_stake_fraction
        
        # Apply adaptive feedback calibration from past wins/losses
        from auditor.adaptive_learning import adaptive_learner
        calib_mult = adaptive_learner.get_market_multiplier(league, market)
        calculated_huf = calculated_huf * calib_mult

        # High Odds Variance Damping: for longshots (odds > 3.0), scale down stake to avoid heavy drawdowns
        if odds > 3.0:
            odds_damping = max(0.25, 2.0 / math.sqrt(odds))
            calculated_huf = calculated_huf * odds_damping

        # Lépcsős Szintrendszer Korlátai (Tier Constraints)
        tier = self.determine_portfolio_tier(active_bankroll)
        calculated_huf = min(calculated_huf, tier["max_stake"])

        if calculated_huf < tier["min_stake"]:
            return {
                "stake_huf": 0.0,
                "raw_kelly_pct": round(raw_kelly * 100.0, 2),
                "fractional_kelly_pct": round(final_stake_fraction * 100.0, 2),
                "effective_mode": effective_mode,
                "tier_name": tier["tier_name"],
                "calibration_multiplier": calib_mult,
                "reason": f"Calculated stake ({calculated_huf:.0f} HUF) below tier minimum ({tier['min_stake']:.0f} HUF)"
            }

        # Ensure it does not exceed available free capital
        stake_huf = min(calculated_huf, free_capital * 0.85)

        # Round to reasonable HUF (minimum 500 HUF, rounded to nearest 100 HUF)
        if stake_huf < 500.0:
            if ev_percent > 8.0 and free_capital >= 500.0:
                stake_huf = 500.0
            else:
                stake_huf = 0.0
        else:
            stake_huf = round(stake_huf / 100.0) * 100.0

        return {
            "stake_huf": float(stake_huf),
            "raw_kelly_pct": round(raw_kelly * 100.0, 2),
            "fractional_kelly_pct": round(final_stake_fraction * 100.0, 2),
            "effective_mode": effective_mode,
            "tier_name": tier["tier_name"],
            "calibration_multiplier": calib_mult,
            "reason": "OK" if stake_huf > 0 else "Stake below 500 HUF minimum"
        }

    def determine_slip_strategy(self, bankroll_state: Dict[str, Any], candidate_bets: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Autonomously determines the mathematically optimal betting structure:
        - 'SINGLES': Separate single bets (maximum safety, minimum variance)
        - 'SYSTEM_COMBO': (e.g. 2/3 or 3/4 combo) 1 error tolerated, multiplies ROI
        - 'PARLAY': All combined (low stake, exponential jackpot multiplier)
        """
        if not candidate_bets:
            return {
                "strategy_type": "CAPITAL_PROTECTION",
                "badge": "🛡️ TŐKEVÉDELEM (KASSA ZÁRVA)",
                "action_title": "Ma nincs feladandó szelvény",
                "suggested_total_stake_huf": 0.0,
                "reasoning": "A mai napon nincs a szigorú 3.50 alatti szorzójú +EV kritériumoknak megfelelő mérkőzés. A tőke a Széfben védve pihen.",
                "cashier_instruction": "Ma nincs feladandó szelvény (A tőke a Széfben marad)."
            }

        n = len(candidate_bets)
        effective_mode = self.determine_effective_risk_mode(bankroll_state)
        total_stake = sum(float(b.get("stake_huf") or 1500.0) for b in candidate_bets)
        has_extreme_longshots = any(float(b.get("odds_taken") or 1.0) >= 3.50 for b in candidate_bets)

        # 1 Match: Strictly SOLO
        if n == 1:
            b = candidate_bets[0]
            code = b.get("event_code", "N/A")
            return {
                "strategy_type": "SOLO_VALUE",
                "badge": "🎯 KIEMELT SZÓLÓ ÉRTÉKFOGADÁS",
                "action_title": "1 db Szóló fogadás (Kötés tiltva!)",
                "suggested_total_stake_huf": total_stake,
                "reasoning": "Egyetlen kiemelt mérkőzés a mai kínálatból. A szórásvédelem érdekében önálló szólóként kell megjátszani.",
                "cashier_instruction": f"1 db SZÓLÓ fogadás (#{code}), Tét: {total_stake:,.0f} Ft (Kötés tilos!)"
            }

        # Cross-Sport Hedging Check: If non-football anchor + football +EV exists
        from strategy.cross_sport_hedger import cross_sport_hedger
        anchors = cross_sport_hedger.identify_potential_anchors(candidate_bets)
        football_bets = [
            b for b in candidate_bets 
            if any(s in str(b.get("sport", "")).lower() for s in ["football", "foci", "labdarúgás"]) 
            or b.get("sport") in [None, ""]
        ]
        if anchors and football_bets and len(candidate_bets) >= 2:
            hedged_slip = cross_sport_hedger.construct_cross_sport_slip(football_bets, anchors)
            if hedged_slip:
                return {
                    "strategy_type": "CROSS_SPORT_HEDGED",
                    "badge": "🛡️ KERESZT-SPORT SZÓRÁSVÉDELEM",
                    "action_title": "Horgony-alapú Kereszt-Sport Szelvény",
                    "suggested_total_stake_huf": total_stake,
                    "reasoning": hedged_slip["rationale"],
                    "cashier_instruction": f"A pénztárosnak: 'Kérem ezen {hedged_slip['total_legs']} eseményt egy szelvényen megjátszani!'",
                    "leg_count": hedged_slip["total_legs"],
                    "min_kotes": hedged_slip["total_legs"],
                    "hedged_info": hedged_slip
                }

        # 2 Matches or Conservative mode or Longshots: Strictly SINGLES
        if effective_mode == "conservative" or n == 2 or has_extreme_longshots:
            return {
                "strategy_type": "SINGLES",
                "badge": "🛡️ SZÓLÓ FOGADÁSOK (KÖTÉS TILOS!)",
                "action_title": "Minden meccset külön-külön adj fel!",
                "suggested_total_stake_huf": total_stake,
                "reasoning": "Tőkevédelmi fegyelem: Az AI a mérkőzések szigorúan külön-külön megjátszását rendeli el (a kötés tilos) a szórás minimalizálására.",
                "cashier_instruction": "A pénztárosnak: 'Kérem a meccseket külön-külön szólóban feladni!'"
            }

        # 2. If balanced/aggressive with 3-4 matches -> SYSTEM COMBO (1 error tolerated!)
        avg_ev = sum(b.get("ev_percentage", 0.0) for b in candidate_bets) / n
        avg_prob = sum(b.get("model_probability", 0.3) for b in candidate_bets) / n
        k = max(2, n - 1)
        base_combo_stake = 300.0
        
        # Calculate combinations count
        import math
        combo_count = math.comb(n, k)
        total_combo_stake = combo_count * base_combo_stake

        strat_type = "SYSTEM_3_4" if (n == 4 and k == 3) else "SYSTEM_COMBO"
        return {
            "strategy_type": strat_type,
            "badge": f"🎯 {k}/{n} RENDSZERKÖTÉS (1 HIBA BELEFÉR!)",
            "action_title": f"Add fel {k}/{n} Rendszerkombinációban! ({combo_count} oszlop)",
            "suggested_total_stake_huf": total_combo_stake,
            "combo_formula": f"{k}/{n} Kombináció",
            "leg_count": n,
            "min_kotes": k,
            "reasoning": f"Kvantitatív Értékmaximalizálás: Az átlagos +{avg_ev:.1f}% EV és a szórásvédelem miatt az AI a {k}/{n} rendszerkötést választotta, ahol 1 hiba esetén is nyerő a szelvény.",
            "cashier_instruction": f"A pénztárosnak: 'Kérem {k}/{n}-es kombinációban, {base_combo_stake:,.0f} Ft alaptéttel (összesen {total_combo_stake:,.0f} Ft)!'"
        }

bankroll_manager = BankrollManager()
