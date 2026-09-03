import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path

sys.path.append(r"C:\Users\grezo\.gemini\antigravity\scratch\autonomous_betting_agent")
from backtesting.historical_backtester import HistoricalBacktester

print("========================================================================")
print("🔬 KVANTITATÍV PARAMÉTER-OPTIMALIZÁLÁS (18 009 ÉLES MECCS ALAPJÁN)")
print("========================================================================")

experiments = [
    {"name": "1. Alapmodell (Minden odds, EV >= 3.5%)", "max_odds": 99.0, "min_ev": 0.035, "kelly": 0.25},
    {"name": "2. Szigorú +EV (Minden odds, EV >= 6.0%)", "max_odds": 99.0, "min_ev": 0.060, "kelly": 0.25},
    {"name": "3. Szórásvédett Modell (Odds <= 3.50, EV >= 3.5%)", "max_odds": 3.50, "min_ev": 0.035, "kelly": 0.25},
    {"name": "4. Szórásvédett Szigorú (Odds <= 3.50, EV >= 5.0%)", "max_odds": 3.50, "min_ev": 0.050, "kelly": 0.25},
    {"name": "5. Konzervatív Favorit (Odds <= 2.50, EV >= 3.0%)", "max_odds": 2.50, "min_ev": 0.030, "kelly": 0.25},
    {"name": "6. Döntetlen & Értékvadász (2.80 <= Odds <= 4.20, EV >= 4.0%)", "min_odds": 2.80, "max_odds": 4.20, "min_ev": 0.040, "kelly": 0.25}
]

# Add max_odds / min_odds support to HistoricalBacktester
class EnhancedBacktester(HistoricalBacktester):
    def __init__(self, starting_bankroll=100000.0, kelly_fraction=0.25, min_ev=0.035, max_stake_pct=0.04, min_odds=1.20, max_odds=99.0):
        super().__init__(starting_bankroll, kelly_fraction, min_ev, max_stake_pct)
        self.min_odds = min_odds
        self.max_odds = max_odds

    def run_backtest(self, selected_leagues=None, selected_seasons=None):
        # Override to filter candidates by odds range
        leagues = selected_leagues or ["E0", "SP1", "D1", "I1", "F1"]
        seasons = selected_seasons or ["2425", "2324", "2223", "2122", "2021", "1920", "1819", "1718", "1617", "1516"]

        all_matches = []
        for s in seasons:
            for l in leagues:
                content = self._fetch_season_csv(l, s)
                if not content: continue
                import csv, io
                reader = csv.DictReader(io.StringIO(content))
                for row in reader:
                    ftr = row.get("FTR", "").strip()
                    if ftr not in ("H", "D", "A"): continue
                    psh = self._parse_float(row.get("PSH") or row.get("PSCH") or row.get("PinH"))
                    psd = self._parse_float(row.get("PSD") or row.get("PSCD") or row.get("PinD"))
                    psa = self._parse_float(row.get("PSA") or row.get("PSCA") or row.get("PinA"))
                    b365h = self._parse_float(row.get("B365H") or row.get("B365CH") or row.get("AvgH"))
                    b365d = self._parse_float(row.get("B365D") or row.get("B365CD") or row.get("AvgD"))
                    b365a = self._parse_float(row.get("B365A") or row.get("B365CA") or row.get("AvgA"))
                    if not (psh and psd and psa and b365h and b365d and b365a): continue

                    all_matches.append({
                        "season": s, "league_code": l, "ftr": ftr,
                        "psh": psh, "psd": psd, "psa": psa,
                        "b365h": b365h, "b365d": b365d, "b365a": b365a
                    })

        all_matches.sort(key=lambda m: (m["season"]))

        bankroll = self.starting_bankroll
        peak_bankroll = bankroll
        max_drawdown = 0.0
        bets_placed = []
        current_streak = 0
        max_win_streak = 0
        max_loss_streak = 0

        for m in all_matches:
            inv_h = 1.0 / m["psh"]; inv_d = 1.0 / m["psd"]; inv_a = 1.0 / m["psa"]
            sum_inv = inv_h + inv_d + inv_a
            fair_p_h = inv_h / sum_inv; fair_p_d = inv_d / sum_inv; fair_p_a = inv_a / sum_inv

            candidates = [
                ("1", m["b365h"], fair_p_h, "H"),
                ("X", m["b365d"], fair_p_d, "D"),
                ("2", m["b365a"], fair_p_a, "A")
            ]

            for sel, odds, fair_p, win_ftr in candidates:
                if not (self.min_odds <= odds <= self.max_odds):
                    continue
                ev = (fair_p * odds) - 1.0
                if ev >= self.min_ev:
                    b_odds = odds - 1.0
                    q = 1.0 - fair_p
                    full_kelly = max(0.0, (fair_p * b_odds - q) / b_odds)
                    stake = round(bankroll * min(self.max_stake_pct, full_kelly * self.kelly_fraction), 0)
                    if stake < 200.0: stake = 200.0 if bankroll >= 200.0 else 0.0
                    if stake <= 0: continue

                    is_win = (m["ftr"] == win_ftr)
                    if is_win:
                        profit = round(stake * (odds - 1.0), 0)
                        bankroll += profit
                        current_streak = current_streak + 1 if current_streak >= 0 else 1
                        max_win_streak = max(max_win_streak, current_streak)
                    else:
                        profit = -stake
                        bankroll += profit
                        current_streak = current_streak - 1 if current_streak <= 0 else -1
                        max_loss_streak = max(max_loss_streak, abs(current_streak))

                    if bankroll > peak_bankroll: peak_bankroll = bankroll
                    dd = ((peak_bankroll - bankroll) / peak_bankroll) * 100.0 if peak_bankroll > 0 else 0.0
                    max_drawdown = max(max_drawdown, dd)
                    bets_placed.append(is_win)

        won = sum(1 for w in bets_placed if w)
        tot = len(bets_placed)
        pnl = bankroll - self.starting_bankroll
        roi = (pnl / self.starting_bankroll) * 100.0
        win_rate = (won / tot * 100.0) if tot > 0 else 0.0

        return {
            "total_bets": tot,
            "won_bets": won,
            "win_rate": round(win_rate, 1),
            "final_bankroll": round(bankroll, 0),
            "pnl": round(pnl, 0),
            "roi": round(roi, 1),
            "max_dd": round(max_drawdown, 1),
            "max_loss_streak": max_loss_streak
        }

print(f"{'Stratégia':<55} | {'Fogadások':<8} | {'Win Rate':<8} | {'Max DD':<7} | {'Vesztő Széria':<13} | {'10 Éves Profit':<15}")
print("-" * 125)

for exp in experiments:
    min_o = exp.get("min_odds", 1.20)
    max_o = exp.get("max_odds", 99.0)
    bt = EnhancedBacktester(starting_bankroll=100000.0, kelly_fraction=exp["kelly"], min_ev=exp["min_ev"], min_odds=min_o, max_odds=max_o)
    r = bt.run_backtest()
    pnl_str = f"{r['pnl']:+,.0f} Ft ({r['roi']:+.1f}%)"
    print(f"{exp['name']:<55} | {r['total_bets']:<8} | {r['win_rate']:>5.1f}%  | {r['max_dd']:>5.1f}% | {r['max_loss_streak']:>6} meccs   | {pnl_str}")
