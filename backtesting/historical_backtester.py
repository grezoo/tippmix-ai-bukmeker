"""
Massive Historical Backtesting Engine
Analyzes 10+ seasons of European Top Flight Football (Premier League, La Liga, Serie A, Bundesliga, Ligue 1)
using real Pinnacle closing lines and retail bookmaker odds.
"""
import os
import csv
import io
import math
import requests
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

CACHE_DIR = Path(__file__).resolve().parent.parent / "database" / "historical_data"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

LEAGUES = {
    "E0": "Angol Premier League",
    "SP1": "Spanyol La Liga",
    "D1": "Német Bundesliga",
    "I1": "Olasz Serie A",
    "F1": "Francia Ligue 1"
}

SEASONS = [
    "2425", "2324", "2223", "2122", "2021",
    "1920", "1819", "1718", "1617", "1516"
]

class HistoricalBacktester:
    def __init__(self, starting_bankroll: float = 100000.0, kelly_fraction: float = 0.25, min_ev: float = 0.035, max_stake_pct: float = 0.04):
        self.starting_bankroll = starting_bankroll
        self.kelly_fraction = kelly_fraction
        self.min_ev = min_ev
        self.max_stake_pct = max_stake_pct

    def _fetch_season_csv(self, league_code: str, season: str) -> Optional[str]:
        file_path = CACHE_DIR / f"{league_code}_{season}.csv"
        if file_path.exists() and file_path.stat().st_size > 500:
            return file_path.read_text(encoding="utf-8", errors="ignore")

        url = f"https://www.football-data.co.uk/mmz4281/{season}/{league_code}.csv"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200 and len(resp.text) > 500:
                file_path.write_text(resp.text, encoding="utf-8", errors="ignore")
                return resp.text
        except Exception as e:
            print(f"Failed to fetch {url}: {e}")
        return None

    def run_backtest(self, selected_leagues: Optional[List[str]] = None, selected_seasons: Optional[List[str]] = None) -> Dict[str, Any]:
        leagues = selected_leagues or list(LEAGUES.keys())
        seasons = selected_seasons or SEASONS

        all_matches = []
        for s in seasons:
            for l in leagues:
                content = self._fetch_season_csv(l, s)
                if not content:
                    continue
                reader = csv.DictReader(io.StringIO(content))
                for row in reader:
                    # Clean and validate row
                    date_str = row.get("Date", "").strip()
                    home = row.get("HomeTeam", "").strip()
                    away = row.get("AwayTeam", "").strip()
                    ftr = row.get("FTR", "").strip()  # 'H', 'D', 'A'
                    if not home or not away or ftr not in ("H", "D", "A"):
                        continue

                    # Parse Pinnacle odds (Benchmark Sharp Line)
                    psh = self._parse_float(row.get("PSH") or row.get("PSCH") or row.get("PinH"))
                    psd = self._parse_float(row.get("PSD") or row.get("PSCD") or row.get("PinD"))
                    psa = self._parse_float(row.get("PSA") or row.get("PSCA") or row.get("PinA"))

                    # Parse Retail Market odds (Bet365 / B365)
                    b365h = self._parse_float(row.get("B365H") or row.get("B365CH") or row.get("AvgH"))
                    b365d = self._parse_float(row.get("B365D") or row.get("B365CD") or row.get("AvgD"))
                    b365a = self._parse_float(row.get("B365A") or row.get("B365CA") or row.get("AvgA"))

                    if not (psh and psd and psa and b365h and b365d and b365a):
                        continue

                    all_matches.append({
                        "season": s,
                        "league": LEAGUES.get(l, l),
                        "league_code": l,
                        "date": date_str,
                        "home_team": home,
                        "away_team": away,
                        "ftr": ftr,
                        "fthg": row.get("FTHG", "?"),
                        "ftag": row.get("FTAG", "?"),
                        "psh": psh, "psd": psd, "psa": psa,
                        "b365h": b365h, "b365d": b365d, "b365a": b365a
                    })

        # Sort chronologically by season
        all_matches.sort(key=lambda m: (m["season"], m["date"]))

        # Execute Strategy Simulation
        bankroll = self.starting_bankroll
        peak_bankroll = bankroll
        max_drawdown = 0.0

        bets_placed = []
        equity_curve = [{"match_idx": 0, "bankroll": bankroll, "pnl": 0.0, "drawdown": 0.0}]

        current_streak = 0
        max_win_streak = 0
        max_loss_streak = 0

        season_pnl = {}

        for idx, m in enumerate(all_matches, 1):
            # 1. Remove vig from Pinnacle odds using inverse-sum normalization
            inv_h = 1.0 / m["psh"]
            inv_d = 1.0 / m["psd"]
            inv_a = 1.0 / m["psa"]
            sum_inv = inv_h + inv_d + inv_a

            fair_p_h = inv_h / sum_inv
            fair_p_d = inv_d / sum_inv
            fair_p_a = inv_a / sum_inv

            # 2. Check each market outcome for +EV against retail price
            candidates = [
                ("1 (Hazai)", m["b365h"], fair_p_h, "H"),
                ("X (Döntetlen)", m["b365d"], fair_p_d, "D"),
                ("2 (Vendég)", m["b365a"], fair_p_a, "A")
            ]

            for sel_name, retail_odds, fair_p, win_ftr in candidates:
                ev = (fair_p * retail_odds) - 1.0
                if ev >= self.min_ev:
                    # 3. Calculate Fractional Kelly Stake
                    b_odds = retail_odds - 1.0
                    q = 1.0 - fair_p
                    full_kelly = max(0.0, (fair_p * b_odds - q) / b_odds)
                    target_kelly = full_kelly * self.kelly_fraction
                    capped_pct = min(self.max_stake_pct, target_kelly)

                    stake = round(bankroll * capped_pct, 0)
                    if stake < 200.0:
                        stake = 200.0 if bankroll >= 200.0 else 0.0

                    if stake <= 0:
                        continue

                    # 4. Settle Bet against real actual outcome
                    is_win = (m["ftr"] == win_ftr)
                    if is_win:
                        profit = round(stake * (retail_odds - 1.0), 0)
                        bankroll += profit
                        if current_streak >= 0:
                            current_streak += 1
                        else:
                            current_streak = 1
                        max_win_streak = max(max_win_streak, current_streak)
                    else:
                        profit = -stake
                        bankroll += profit
                        if current_streak <= 0:
                            current_streak -= 1
                        else:
                            current_streak = -1
                        max_loss_streak = max(max_loss_streak, abs(current_streak))

                    # Track Drawdown
                    if bankroll > peak_bankroll:
                        peak_bankroll = bankroll
                    dd = ((peak_bankroll - bankroll) / peak_bankroll) * 100.0 if peak_bankroll > 0 else 0.0
                    max_drawdown = max(max_drawdown, dd)

                    # Season tracker
                    s_key = f"20{m['season'][:2]}/20{m['season'][2:]}"
                    season_pnl[s_key] = season_pnl.get(s_key, 0.0) + profit

                    bet_record = {
                        "date": m["date"],
                        "match": f"{m['home_team']} vs {m['away_team']}",
                        "league": m["league"],
                        "selection": sel_name,
                        "odds": retail_odds,
                        "fair_prob": round(fair_p * 100, 1),
                        "ev_pct": round(ev * 100, 1),
                        "stake": stake,
                        "is_win": is_win,
                        "profit": profit,
                        "bankroll_after": bankroll
                    }
                    bets_placed.append(bet_record)

                    if len(bets_placed) % 25 == 0:
                        equity_curve.append({
                            "match_idx": len(bets_placed),
                            "bankroll": bankroll,
                            "pnl": bankroll - self.starting_bankroll,
                            "drawdown": round(dd, 1)
                        })

        # Final Summary Computation
        total_bets = len(bets_placed)
        won_bets = [b for b in bets_placed if b["is_win"]]
        total_staked = sum(b["stake"] for b in bets_placed)
        total_pnl = bankroll - self.starting_bankroll
        roi = (total_pnl / self.starting_bankroll) * 100.0
        yield_pct = (total_pnl / total_staked * 100.0) if total_staked > 0 else 0.0
        win_rate = (len(won_bets) / total_bets * 100.0) if total_bets > 0 else 0.0

        equity_curve.append({
            "match_idx": total_bets,
            "bankroll": bankroll,
            "pnl": total_pnl,
            "drawdown": round(max_drawdown, 1)
        })

        return {
            "status": "SUCCESS",
            "total_matches_analyzed": len(all_matches),
            "total_bets_placed": total_bets,
            "starting_bankroll_huf": self.starting_bankroll,
            "final_bankroll_huf": bankroll,
            "total_profit_loss_huf": total_pnl,
            "roi_percentage": round(roi, 2),
            "yield_percentage": round(yield_pct, 2),
            "win_rate_percentage": round(win_rate, 2),
            "won_count": len(won_bets),
            "lost_count": total_bets - len(won_bets),
            "max_drawdown_percentage": round(max_drawdown, 2),
            "max_win_streak": max_win_streak,
            "max_loss_streak": max_loss_streak,
            "seasons_analyzed_count": len(seasons),
            "season_pnl_breakdown": season_pnl,
            "equity_curve_sample": equity_curve,
            "sample_winning_bets": [b for b in bets_placed if b["is_win"]][:5],
            "sample_losing_bets": [b for b in bets_placed if not b["is_win"]][:5]
        }

    def _parse_float(self, val: Any) -> Optional[float]:
        try:
            if val is None or str(val).strip() == "":
                return None
            f = float(str(val).replace(",", "."))
            return f if f > 1.0 else None
        except Exception:
            return None

historical_backtester = HistoricalBacktester()
