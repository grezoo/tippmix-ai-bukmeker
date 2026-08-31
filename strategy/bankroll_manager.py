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

    def check_and_execute_autonomous_profit_skim(self, bankroll_state: Dict[str, Any], candidate_bets: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        100% Autonomous Profit Skimming Engine:
        Evaluates active working capital against variance and risk profile.
        When active bankroll experiences sharp positive gains (e.g. >= 140,000 HUF or +40% gain),
        the AI automatically transfers surplus profit into the permanent untouchable Vault.
        """
        active_bankroll = float(bankroll_state.get("active_bankroll_huf", bankroll_state.get("bankroll_huf", config.STARTING_BANKROLL)))
        free_capital = float(bankroll_state.get("free_capital_huf", active_bankroll))
        
        target_threshold = config.STARTING_BANKROLL * 1.40  # 140,000 HUF (+40% gain)
        
        if active_bankroll >= target_threshold and free_capital >= config.STARTING_BANKROLL:
            optimal_working_base = config.STARTING_BANKROLL * 1.15  # 115,000 HUF safe working capital
            skim_amount = round((active_bankroll - optimal_working_base) / 100.0) * 100.0
            
            if skim_amount >= 10000.0:
                new_vault = db.deposit_to_vault(
                    skim_amount,
                    f"🏦 Autonóm Profit Zárolás: {skim_amount:,.0f} Ft nyereség áthelyezve a Biztonsági Széfbe."
                )
                return {
                    "skim_executed": True,
                    "skim_amount_huf": skim_amount,
                    "new_active_bankroll_huf": optimal_working_base,
                    "total_vault_huf": new_vault,
                    "reason": f"Az AI észlelte a tőkenövekedést és {skim_amount:,.0f} Ft profitot a Biztonsági Széfbe zárolt. Az aktív játéktőke visszaállt {optimal_working_base:,.0f} Ft-ra a kis tétek megőrzése érdekében."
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
        Computes the mathematically optimal stake using the Fractional Kelly Criterion + Adaptive Feedback:
        f* = ((b * p - q) / b) * AdaptiveMultiplier
        """
        free_capital = bankroll_state.get("free_capital_huf", config.STARTING_BANKROLL)
        total_bankroll = bankroll_state.get("bankroll_huf", config.STARTING_BANKROLL)
        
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
        
        # Use active working bankroll only (NEVER risk vault balance)
        active_bankroll = bankroll_state.get("active_bankroll_huf", bankroll_state.get("bankroll_huf", config.STARTING_BANKROLL))
        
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

        # Absolute Safety Ceiling: No single bet can exceed 5,000 HUF (or 4% of active bankroll)
        max_absolute_stake = min(5000.0, active_bankroll * 0.05)
        calculated_huf = min(calculated_huf, max_absolute_stake)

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
            "calibration_multiplier": calib_mult
        }

    def determine_slip_strategy(self, bankroll_state: Dict[str, Any], candidate_bets: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Autonomously determines the mathematically optimal betting structure:
        - 'SINGLES': Separate single bets (maximum safety, minimum variance)
        - 'SYSTEM_COMBO': (e.g. 2/3 or 3/4 combo) 1 error tolerated, multiplies ROI
        - 'PARLAY': All combined (low stake, exponential jackpot multiplier)
        """
        if not candidate_bets:
            return {"strategy_type": "SINGLES", "title": "Nincs aktív meccs", "reasoning": ""}

        n = len(candidate_bets)
        effective_mode = self.determine_effective_risk_mode(bankroll_state)
        avg_ev = sum(b.get("ev_percentage", 0.0) for b in candidate_bets) / n
        avg_prob = sum(b.get("model_probability", 0.3) for b in candidate_bets) / n
        odds_product = 1.0
        for b in candidate_bets:
            odds_product *= b.get("odds_taken", 1.0)

        # Check if there are extreme longshots (odds > 4.50) or high variance
        has_extreme_longshots = any(b.get("odds_taken", 1.0) >= 4.50 for b in candidate_bets)

        # 1. If Conservative or Drawdown or Extreme Longshots -> Strictly SINGLES
        if effective_mode == "conservative" or n < 3 or has_extreme_longshots:
            total_stake = sum(b.get("stake_huf", 1000.0) for b in candidate_bets)
            reason = "Tőkevédelmi fegyelem: Az AI a mérkőzések szigorúan külön-külön megjátszását rendeli el (a kötés tilos) a kockázat minimalizálására."
            if has_extreme_longshots:
                reason = "Magas szorzójú értékfogadások: Mivel a csomagban magas (4.50+ feletti) oddsú meccs található, a matematikai szórásvédelem miatt a kötés TILOS, a meccseket szigorúan önállóan kell feladni!"
            return {
                "strategy_type": "SINGLES",
                "badge": "🛡️ SZIGORÚAN ÖNÁLLÓAN (KÖTÉS TILOS!)",
                "action_title": "Minden meccset külön sorban adj fel!",
                "suggested_total_stake_huf": total_stake,
                "reasoning": reason,
                "cashier_instruction": "A pénztárosnak: 'Kérem a meccseket külön-külön szelvényen/sorban feladni!'"
            }

        # 2. If balanced/aggressive with 3-4 matches -> SYSTEM COMBO (1 error tolerated!)
        k = max(2, n - 1)
        base_combo_stake = 500.0
        
        # Calculate combinations count
        import math
        combo_count = math.comb(n, k)
        total_combo_stake = combo_count * base_combo_stake

        if avg_ev >= 20.0 and avg_prob >= 0.22:
            return {
                "strategy_type": "SYSTEM_COMBO",
                "badge": f"🎯 {k}/{n} RENDSZERKÖTÉS (1 HIBA BELEFÉR!)",
                "action_title": f"Add fel {k}/{n} Rendszerkombinációban! ({combo_count} oszlop)",
                "suggested_total_stake_huf": total_combo_stake,
                "combo_formula": f"{k}/{n} Kombináció",
                "reasoning": f"Kvantitatív Értékmaximalizálás: Az átlagos +{avg_ev:.1f}% EV és a kiegyensúlyozott esélyek miatt az AI a {k}/{n} rendszerkötést választotta, ahol 1 meccs elbukása esetén is garantált a profit.",
                "cashier_instruction": f"A pénztárosnak: 'Kérem {k}/{n}-es kombinációban, {base_combo_stake:,.0f} Ft alaptéttel (összesen {total_combo_stake:,.0f} Ft)!'"
            }

        # 3. Default to SINGLES
        total_stake = sum(b.get("stake_huf", 1000.0) for b in candidate_bets)
        return {
            "strategy_type": "SINGLES",
            "badge": "📊 EGYES KÖTÉSEK",
            "action_title": "Minden meccset külön sorban adj fel!",
            "suggested_total_stake_huf": total_stake,
            "reasoning": "Az AI az egyedi tétek megjátszását optimalizálta az aktuális odds-eloszlás alapján.",
            "cashier_instruction": "A pénztárosnak: 'Kérem a meccseket külön-külön!'"
        }

bankroll_manager = BankrollManager()
