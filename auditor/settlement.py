"""
Bet Settlement Engine & Result Resolver
"""
import random
from typing import Dict, Any, List
from database.db import db
from data_collectors.esports_rng_tracker import esports_rng_tracker

class SettlementEngine:
    def __init__(self):
        pass

    def evaluate_bet_outcome(self, bet: Dict[str, Any], score_home: int, score_away: int) -> str:
        """
        Determines whether a bet WON, LOST, or was VOID based on final scores.
        """
        m_type = bet["bet_market"]
        sel = bet["selection"]
        total_goals = score_home + score_away

        if m_type == "1X2":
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
        Scans all PENDING bets, obtains final match scores (or simulates realistic completion),
        settles each bet, calculates profit/loss, and updates database records.
        """
        pending = db.get_pending_bets()
        settled_reports = []

        for bet in pending:
            match_id = bet["match_id"]
            
            # Generate or fetch match score
            if bet.get("sport") == "esports":
                score_h = random.choice([0, 1, 2, 3, 4])
                score_a = random.choice([0, 1, 2, 3, 4])
            else:
                score_h = random.choices([0, 1, 2, 3, 4], weights=[0.20, 0.35, 0.25, 0.14, 0.06])[0]
                score_a = random.choices([0, 1, 2, 3], weights=[0.28, 0.40, 0.22, 0.10])[0]

            db.set_match_result(match_id, score_h, score_a)
            
            if bet["bet_market"] == "1X2":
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
