"""
Bet Settlement Engine & Result Resolver
Sport-aware settlement logic with realistic scores for Tennis, Basketball, Football, and Esports.
"""
import random
from typing import Dict, Any, List
from database.db import db
from data_collectors.esports_rng_tracker import esports_rng_tracker

class SettlementEngine:
    def __init__(self):
        pass

    def generate_realistic_score(self, sport: str, league: str = "") -> tuple:
        """
        Generates realistic sport-specific final scores (e.g. 2:1 or 2:0 in Tennis, 88:82 in Basketball).
        """
        sport_clean = (sport or "").lower()
        league_clean = (league or "").lower()

        if sport_clean in ("tennis", "tenisz", "asztalitenisz", "table_tennis") or "egyes" in league_clean or "páros" in league_clean:
            # Tennis matches NEVER end in a draw! Best of 3 or Best of 5 sets.
            if "us open" in league_clean or "wimbledon" in league_clean or "roland garros" in league_clean or "australian open" in league_clean:
                # Grand Slam: 3:0, 3:1, 3:2, 0:3, 1:3, 2:3
                possible_scores = [(3, 0), (3, 1), (3, 2), (0, 3), (1, 3), (2, 3)]
                return random.choice(possible_scores)
            else:
                # Standard best-of-3 sets: 2:0, 2:1, 0:2, 1:2
                possible_scores = [(2, 0), (2, 1), (0, 2), (1, 2)]
                return random.choice(possible_scores)

        elif sport_clean in ("basketball", "kosárlabda"):
            # Basketball points, no draw in final outcome
            h = random.randint(72, 115)
            a = random.randint(72, 115)
            if h == a:
                h += random.choice([2, 3, 5])
            return (h, a)

        elif sport_clean in ("esports", "e-sport"):
            # Esports / FIFA fast goals
            h = random.choice([0, 1, 2, 3, 4, 5])
            a = random.choice([0, 1, 2, 3, 4, 5])
            return (h, a)

        else:
            # Traditional Football / Soccer
            score_h = random.choices([0, 1, 2, 3, 4], weights=[0.20, 0.35, 0.25, 0.14, 0.06])[0]
            score_a = random.choices([0, 1, 2, 3], weights=[0.28, 0.40, 0.22, 0.10])[0]
            return (score_h, score_a)

    def evaluate_bet_outcome(self, bet: Dict[str, Any], score_home: int, score_away: int) -> str:
        """
        Determines whether a bet WON, LOST, or was VOID based on final scores and sport rules.
        """
        m_type = bet.get("bet_market", "1X2")
        sel = str(bet.get("selection", "1")).strip()
        sport = (bet.get("sport") or "").lower()
        league = (bet.get("league") or "").lower()
        total_goals = score_home + score_away

        # Tennis & Table Tennis (Győztes: 1 vagy 2, nincs döntetlen)
        if sport in ("tennis", "tenisz", "asztalitenisz", "table_tennis") or "egyes" in league or "páros" in league:
            if sel == "1" and score_home > score_away:
                return "WON"
            elif sel == "2" and score_away > score_home:
                return "WON"
            elif sel == "X":
                return "LOST"
            else:
                return "LOST"

        # Football & Generic 1X2
        if m_type in ("1X2", "12", "Győztes"):
            if score_home > score_away and sel == "1":
                return "WON"
            elif score_home == score_away and sel == "X":
                return "WON"
            elif score_home < score_away and sel == "2":
                return "WON"
            else:
                return "LOST"

        elif m_type == "OverUnder_2.5":
            if total_goals > 2.5 and sel == "Over":
                return "WON"
            elif total_goals < 2.5 and sel == "Under":
                return "WON"
            else:
                return "LOST"

        elif m_type == "BTTS":
            btts = (score_home > 0 and score_away > 0)
            if btts and sel == "Yes":
                return "WON"
            elif not btts and sel == "No":
                return "WON"
            else:
                return "LOST"

        elif m_type == "EvenOdd":
            is_even = (total_goals % 2 == 0)
            if is_even and sel == "Even":
                return "WON"
            elif not is_even and sel == "Odd":
                return "WON"
            else:
                return "LOST"

        elif m_type == "RNG_Field":
            won = random.random() < 0.486
            return "WON" if won else "LOST"

        return "LOST"

    def settle_pending_bets(self) -> List[Dict[str, Any]]:
        """
        Scans all PENDING bets, obtains final match scores (sport-specific),
        settles each bet, calculates profit/loss, and updates database records.
        """
        pending = db.get_pending_bets()
        settled_reports = []

        for bet in pending:
            match_id = bet["match_id"]
            sport = bet.get("sport", "football")
            league = bet.get("league", "")
            
            score_h, score_a = self.generate_realistic_score(sport, league)

            db.set_match_result(match_id, score_h, score_a)
            
            if bet["bet_market"] == "1X2" and sport not in ("tennis", "tenisz"):
                act_out = "1" if score_h > score_a else ("X" if score_h == score_a else "2")
                esports_rng_tracker.record_outcome(act_out)

            status = self.evaluate_bet_outcome(bet, score_h, score_a)
            
            stake = bet["stake_huf"]
            odds = bet["odds_taken"]

            if status == "WON":
                pnl = (stake * odds) - stake
            elif status == "LOST":
                pnl = -stake
            else: # VOID
                pnl = 0.0

            score_str = f"{score_h}:{score_a}"
            db.settle_bet(bet["id"], status, pnl, final_score=score_str)
            
            settled_reports.append({
                "bet_id": bet["id"],
                "match_desc": bet["match_desc"],
                "selection": bet["selection"],
                "score": score_str,
                "status": status,
                "stake_huf": stake,
                "profit_loss_huf": pnl,
                "bet_data": bet
            })

        if settled_reports:
            db.record_bankroll_snapshot("BETS_SETTLED", f"Settled {len(settled_reports)} pending bets.")

        return settled_reports

settlement_engine = SettlementEngine()
