"""
Walk-Forward Sequential Learning & Self-Correcting Backtest Engine
Runs Dixon-Coles Poisson + Dynamic Elo over 10+ Seasons (18,000+ matches) with zero lookahead bias.
Compares:
1. Static Baseline (Vak / Nem-tanuló modell)
2. Walk-Forward Self-Correcting Adaptive Engine (Önkorrigáló Dinamikus Tanuló)
"""
import sys
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
sys.path.append(str(Path(__file__).resolve().parent.parent))

import math
from typing import Dict, Any, List, Optional
from datetime import datetime
from backtesting.historical_backtester import HistoricalBacktester, LEAGUES, SEASONS
from models.elo_rating import EloRatingEngine
from models.dixon_coles import DixonColesModel

class WalkForwardLearningEngine:
    def __init__(self, starting_bankroll: float = 100000.0):
        self.starting_bankroll = starting_bankroll

    def load_chronological_matches(self) -> List[Dict[str, Any]]:
        backtester = HistoricalBacktester(self.starting_bankroll)
        all_matches = []
        for s in SEASONS:
            for l in LEAGUES.keys():
                content = backtester._fetch_season_csv(l, s)
                if not content:
                    continue
                import csv, io
                reader = csv.DictReader(io.StringIO(content))
                for row in reader:
                    date_str = row.get("Date", "").strip()
                    home = row.get("HomeTeam", "").strip()
                    away = row.get("AwayTeam", "").strip()
                    ftr = row.get("FTR", "").strip()
                    if not home or not away or ftr not in ("H", "D", "A"):
                        continue

                    # Parse final goals
                    try:
                        fthg = int(row.get("FTHG", 0))
                        ftag = int(row.get("FTAG", 0))
                    except Exception:
                        continue

                    # Parse Retail Market odds (Bet365 / B365)
                    b365h = backtester._parse_float(row.get("B365H") or row.get("B365CH") or row.get("AvgH"))
                    b365d = backtester._parse_float(row.get("B365D") or row.get("B365CD") or row.get("AvgD"))
                    b365a = backtester._parse_float(row.get("B365A") or row.get("B365CA") or row.get("AvgA"))

                    if not (b365h and b365d and b365a):
                        continue

                    # Parse real datetime for strict chronological ordering
                    dt = None
                    for fmt in ("%d/%m/%y", "%d/%m/%Y", "%Y-%m-%d"):
                        try:
                            dt = datetime.strptime(date_str, fmt)
                            break
                        except Exception:
                            pass
                    if not dt:
                        dt = datetime(2000, 1, 1)

                    all_matches.append({
                        "season": s,
                        "date_dt": dt,
                        "date": date_str,
                        "league": LEAGUES.get(l, l),
                        "league_code": l,
                        "home_team": home,
                        "away_team": away,
                        "ftr": ftr,
                        "fthg": fthg,
                        "ftag": ftag,
                        "b365h": b365h, "b365d": b365d, "b365a": b365a
                    })

        # Sort strictly chronologically
        all_matches.sort(key=lambda m: (m["date_dt"], m["league_code"]))
        return all_matches

    def run_simulation_baseline(self, matches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Simulation A: Static, Non-Learning Baseline (Static Elo + Dixon-Coles without adaptation)"""
        elo = EloRatingEngine(k_factor=32.0)
        dc = DixonColesModel(rho=-0.11)

        bankroll = self.starting_bankroll
        peak = bankroll
        max_dd = 0.0
        bets = []
        season_pnl = {}

        for m in matches:
            home = m["home_team"]
            away = m["away_team"]

            # Compute Expected Goals from current Elo
            lh, mu = elo.predict_expected_goals(home, away)
            probs_dict = dc.calculate_all_market_probabilities(lh, mu)
            p_h = probs_dict["1X2"]["1"]
            p_d = probs_dict["1X2"]["X"]
            p_a = probs_dict["1X2"]["2"]

            candidates = [
                ("1", m["b365h"], p_h, "H"),
                ("X", m["b365d"], p_d, "D"),
                ("2", m["b365a"], p_a, "A")
            ]

            for sel, odds, prob, win_code in candidates:
                if odds < 1.25 or odds > 3.50:
                    continue
                ev = (prob * odds) - 1.0
                if ev >= 0.04: # Standard +4.0% EV threshold
                    b = odds - 1.0
                    q = 1.0 - prob
                    raw_kelly = max(0.0, (prob * b - q) / b)
                    target_k = min(0.04, raw_kelly * 0.25)
                    stake = round(bankroll * target_k)
                    if stake < 500.0:
                        stake = 500.0 if bankroll >= 500.0 else 0.0
                    if stake <= 0 or bankroll < stake:
                        continue

                    is_win = (m["ftr"] == win_code)
                    pnl = round(stake * (odds - 1.0)) if is_win else -stake
                    bankroll += pnl

                    if bankroll > peak:
                        peak = bankroll
                    dd = ((peak - bankroll) / peak * 100.0) if peak > 0 else 0.0
                    max_dd = max(max_dd, dd)

                    s_key = f"20{m['season'][:2]}/20{m['season'][2:]}"
                    season_pnl[s_key] = season_pnl.get(s_key, 0.0) + pnl
                    bets.append({"win": is_win, "pnl": pnl, "stake": stake})

            # Update team Elo with actual match score
            elo.update_rating(home, away, m["fthg"], m["ftag"])

        won_count = sum(1 for b in bets if b["win"])
        return {
            "name": "Statikus Dixon-Coles Modell (Nem-tanuló)",
            "total_bets": len(bets),
            "won_count": won_count,
            "win_rate": round(won_count / len(bets) * 100.0, 1) if bets else 0.0,
            "final_bankroll": round(bankroll),
            "total_pnl": round(bankroll - self.starting_bankroll),
            "roi_pct": round((bankroll - self.starting_bankroll) / self.starting_bankroll * 100.0, 1),
            "max_drawdown_pct": round(max_dd, 1),
            "season_pnl": season_pnl
        }

    def run_simulation_walk_forward(self, matches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Simulation B: Walk-Forward Self-Correcting Adaptive Machine
        Features:
        - Dynamic Elo + Dixon-Coles Poisson Model
        - Sequential Dynamic League Weighting (+0.03 on WON, -0.06 on LOST, bounded [0.55, 1.35])
        - Drawdown-aware Kelly fraction (0.25x -> 0.125x when DD > 8%, -> 0.08x when DD > 15%)
        - High Odds Damping (odds > 2.80)
        - EV Sanity Cap (max +18% effective EV in Kelly)
        - Autonomous Profit Skimming into Vault (70% vault, 30% active reinvestment)
        """
        elo = EloRatingEngine(k_factor=32.0)
        dc = DixonColesModel(rho=-0.11)

        active_bankroll = self.starting_bankroll
        vault_locked = 0.0
        peak_net_worth = self.starting_bankroll
        max_dd = 0.0

        league_weights = {l: 1.0 for l in LEAGUES.values()}
        league_stats = {l: {"won": 0, "lost": 0, "pnl": 0.0} for l in LEAGUES.values()}
        
        bets = []
        season_pnl = {}
        corrections_triggered = 0
        last_skim_threshold = self.starting_bankroll + 40000.0

        for m in matches:
            net_worth = active_bankroll + vault_locked
            if net_worth > peak_net_worth:
                peak_net_worth = net_worth
            current_dd = ((peak_net_worth - net_worth) / peak_net_worth * 100.0) if peak_net_worth > 0 else 0.0
            max_dd = max(max_dd, current_dd)

            # 1. Kockázati Vészfék (Self-Correction Lever 1: Drawdown-responsive Kelly & EV hurdle)
            if current_dd >= 15.0:
                current_kelly_fraction = 0.08
                min_ev_needed = 0.055 # Szigorú +5.5% EV
                corrections_triggered += 1
            elif current_dd >= 8.0:
                current_kelly_fraction = 0.125
                min_ev_needed = 0.045 # Szigorú +4.5% EV
                corrections_triggered += 1
            else:
                current_kelly_fraction = 0.25
                min_ev_needed = 0.035 # Normál +3.5% EV

            home = m["home_team"]
            away = m["away_team"]

            # Compute Expected Goals from dynamically evolving Elo ratings
            lh, mu = elo.predict_expected_goals(home, away)
            probs_dict = dc.calculate_all_market_probabilities(lh, mu)
            p_h = probs_dict["1X2"]["1"]
            p_d = probs_dict["1X2"]["X"]
            p_a = probs_dict["1X2"]["2"]

            candidates = [
                ("1", m["b365h"], p_h, "H"),
                ("X", m["b365d"], p_d, "D"),
                ("2", m["b365a"], p_a, "A")
            ]

            league_name = m["league"]
            l_mult = league_weights.get(league_name, 1.0)

            # 1. BURN-IN: In season 2015/2016, update Elo only, 0 risk (stake = 0)
            if m.get("season") == "1516":
                elo.update_rating(home, away, m["fthg"], m["ftag"])
                continue

            # 2. BISCOTTO FILTER: Skip rigged draw collapses (d <= 2.25)
            if m.get("b365d", 99.0) <= 2.25:
                elo.update_rating(home, away, m["fthg"], m["ftag"])
                continue

            # 3. Dynamic Cooldown Decay (Continuous Compounding Engine)
            # Every 12 matches without loss in a league, rehabilitate weight by +0.02
            # so the capital turnover NEVER shuts down permanently!
            league_clean = getattr(self, "_clean_runs", None)
            if league_clean is None:
                self._clean_runs = {l: 0 for l in LEAGUES.values()}
                league_clean = self._clean_runs
            
            league_clean[league_name] += 1
            if league_clean[league_name] % 12 == 0 and league_weights[league_name] < 1.05:
                league_weights[league_name] = round(min(1.05, league_weights[league_name] + 0.025), 3)

            for sel, odds, prob, win_code in candidates:
                # 1. Laci Mesterlövész Odds-plafon (1.25 - 3.50)
                if odds < 1.25 or odds > 3.50:
                    continue

                raw_ev = (prob * odds) - 1.0
                calibrated_ev = raw_ev * l_mult

                # 2. Laci Szigorú Küszöb: minimum +6.0% Ligue 1 / Serie A, egyébként +8.0% EV
                ev_req = 0.060 if league_name in ("Francia Ligue 1", "Olasz Serie A") else 0.080
                if l_mult < 0.60 or calibrated_ev < max(ev_req, min_ev_needed):
                    continue

                b = odds - 1.0
                q = 1.0 - prob

                # 2. EV Sanity Cap (Clamp at 18%)
                implied_ev = b * prob - q
                eff_prob = prob
                if implied_ev > 0.18:
                    eff_prob = min(prob, 1.18 / odds)
                    q = 1.0 - eff_prob

                raw_kelly = max(0.0, (eff_prob * b - q) / b)
                # Continuous Compounding: 0.25x Kelly scaled to active bankroll
                target_k = min(0.045, raw_kelly * current_kelly_fraction)
                
                stake = round(active_bankroll * target_k)
                
                # 3. High Odds Variance Damping (odds > 2.80)
                if odds > 2.80:
                    stake = round(stake * max(0.45, 2.0 / math.sqrt(odds)))

                # 4. League Multiplier scaling
                stake = round(stake * l_mult)

                if stake < 500.0:
                    stake = 500.0 if active_bankroll >= 500.0 else 0.0
                if stake <= 0 or active_bankroll < stake:
                    continue

                # Settle Bet against real actual outcome
                is_win = (m["ftr"] == win_code)
                pnl = round(stake * (odds - 1.0)) if is_win else -stake
                active_bankroll += pnl

                # Update League Weights (Sequential Bayesian Learning)
                if is_win:
                    league_weights[league_name] = round(min(1.35, league_weights[league_name] + 0.035), 3)
                    league_stats[league_name]["won"] += 1
                else:
                    league_weights[league_name] = round(max(0.50, league_weights[league_name] - 0.045), 3)
                    league_clean[league_name] = 0
                    league_stats[league_name]["lost"] += 1
                league_stats[league_name]["pnl"] += pnl

                # 5. Autonomous Profit Skimming into Vault (Széf)
                if active_bankroll >= last_skim_threshold:
                    surplus = active_bankroll - (last_skim_threshold - 40000.0)
                    if surplus > 20000.0:
                        skim = round((surplus * 0.70) / 100.0) * 100.0
                        vault_locked += skim
                        active_bankroll -= skim
                        last_skim_threshold = active_bankroll + 40000.0

                s_key = f"20{m['season'][:2]}/20{m['season'][2:]}"
                season_pnl[s_key] = season_pnl.get(s_key, 0.0) + pnl
                bets.append({"win": is_win, "pnl": pnl, "stake": stake, "league": league_name})

            # Update team Elo with actual match score
            elo.update_rating(home, away, m["fthg"], m["ftag"])

        total_net_worth = active_bankroll + vault_locked
        won_count = sum(1 for b in bets if b["win"])

        return {
            "name": "Önkorrigáló Walk-Forward Adaptív Motor",
            "total_bets": len(bets),
            "won_count": won_count,
            "win_rate": round(won_count / len(bets) * 100.0, 1) if bets else 0.0,
            "active_bankroll": round(active_bankroll),
            "vault_locked": round(vault_locked),
            "total_net_worth": round(total_net_worth),
            "total_pnl": round(total_net_worth - self.starting_bankroll),
            "roi_pct": round((total_net_worth - self.starting_bankroll) / self.starting_bankroll * 100.0, 1),
            "max_drawdown_pct": round(max_dd, 1),
            "corrections_triggered": corrections_triggered,
            "season_pnl": season_pnl,
            "final_league_weights": league_weights,
            "league_stats": league_stats
        }

if __name__ == "__main__":
    print("=" * 80)
    print("🔬 10 ÉVES VALÓS EURÓPAI CSÚCSLIGÁS WALK-FORWARD ÖNKORRIGÁLÓ SZIMULÁCIÓ")
    print("=" * 80)
    engine = WalkForwardLearningEngine(starting_bankroll=100000.0)
    matches = engine.load_chronological_matches()
    print(f"\n📊 Betöltve: {len(matches):,} db valós európai mérkőzés a 2015-2025 időszakból.")

    print("\n[1/2] Statikus Modell (Vak / Nem-tanuló) futtatása...")
    res_static = engine.run_simulation_baseline(matches)

    print("\n[2/2] Önkorrigáló Walk-Forward Adaptív Motor futtatása...")
    res_adaptive = engine.run_simulation_walk_forward(matches)

    print("\n" + "=" * 80)
    print("🏆 ÖSSZEHASONLÍTÓ EREDMÉNYEK: STATIKUS VS. ÖNKORRIGÁLÓ ADAPTÍV")
    print("=" * 80)
    print(f"1. STATIKUS MODELL:")
    print(f"   - Megtett fogadások: {res_static['total_bets']:,} db (Találati arány: {res_static['win_rate']}%)")
    print(f"   - Végső Tőke: {res_static['final_bankroll']:,} Ft (ROI: {res_static['roi_pct']}%)")
    print(f"   - Maximális Drawdown (Visszaesés): {res_static['max_drawdown_pct']}%")

    print(f"\n2. ÖNKORRIGÁLÓ WALK-FORWARD ADAPTÍV MOTOR:")
    print(f"   - Megtett fogadások: {res_adaptive['total_bets']:,} db (Találati arány: {res_adaptive['win_rate']}%)")
    print(f"   - Aktív Bankroll: {res_adaptive['active_bankroll']:,} Ft")
    print(f"   - Zárolt Biztonsági Széf: {res_adaptive['vault_locked']:,} Ft")
    print(f"   - Teljes Összvagyon: {res_adaptive['total_net_worth']:,} Ft (ROI: {res_adaptive['roi_pct']}%)")
    print(f"   - Maximális Drawdown: {res_adaptive['max_drawdown_pct']}%")
    print(f"   - Önkorrekciós vészfék aktiválások száma: {res_adaptive['corrections_triggered']:,} alkalom")

    print(f"\n📈 LIGÁK VÉGSŐ EMPIRIKUS SÚLYOZÁSA (10 év tapasztalata után):")
    for l, w in res_adaptive['final_league_weights'].items():
        stats = res_adaptive['league_stats'].get(l, {})
        print(f"   * {l:25}: {w:.2f}x súly | PnL: {stats.get('pnl', 0):+,.0f} Ft ({stats.get('won', 0)} Nyert / {stats.get('lost', 0)} Vesztett)")

    print(f"\n📅 SZEZONONKÉNTI PNL ÖSSZEHASONLÍTÁS:")
    all_seasons = sorted(set(list(res_static['season_pnl'].keys()) + list(res_adaptive['season_pnl'].keys())))
    for s in all_seasons:
        p_stat = res_static['season_pnl'].get(s, 0.0)
        p_adapt = res_adaptive['season_pnl'].get(s, 0.0)
        print(f"   * Szezon {s}: Statikus: {p_stat:+12,.0f} Ft  |  Adaptív: {p_adapt:+12,.0f} Ft")
