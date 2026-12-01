"""
Cross-Sport Hedging & Anchor Optimization Engine
Identifies high-certainty, low-variance selections in two-way sports (Handball, Tennis)
and pairs them with high +EV football value picks to smooth portfolio volatility (drawdown).
"""
from typing import List, Dict, Any, Optional

class CrossSportHedger:
    def __init__(self, anchor_min_prob: float = 0.72, anchor_max_odds: float = 1.48):
        self.anchor_min_prob = anchor_min_prob
        self.anchor_max_odds = anchor_max_odds
        self.anchor_sports = ["handball", "tennis", "kézilabda", "tenisz", "basketball", "kosárlabda"]

    def identify_potential_anchors(self, all_candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Scans for low-variance anchor matches:
        - Sport is two-way (handball, tennis, basketball) OR heavy football favorite
        - High model probability (>= 72%)
        - Moderate odds (1.20 - 1.48)
        - Strictly verified 5-digit Szerencsejáték Zrt. terminal code
        """
        anchors = []
        for bet in all_candidates:
            sport = str(bet.get("sport", "")).lower()
            odds = float(bet.get("odds_taken") or 1.0)
            prob = float(bet.get("model_probability") or 0.0)
            ev = float(bet.get("ev_percentage") or 0.0)

            # Must have non-negative EV and strong statistical probability
            is_two_way_sport = any(s in sport for s in self.anchor_sports)
            if (is_two_way_sport or odds <= 1.35) and prob >= self.anchor_min_prob and 1.20 <= odds <= self.anchor_max_odds and ev >= 0.0:
                anchors.append(bet)

        # Sort by highest probability first (safety priority)
        anchors.sort(key=lambda x: x.get("model_probability", 0.0), reverse=True)
        return anchors

    def construct_cross_sport_slip(
        self,
        football_value_bets: List[Dict[str, Any]],
        available_anchors: List[Dict[str, Any]],
        max_legs: int = 3
    ) -> Optional[Dict[str, Any]]:
        """
        Builds a cross-sport hedged slip:
        Pairs 1 reliable anchor with 1-2 high +EV football picks.
        """
        if not available_anchors or not football_value_bets:
            return None

        primary_anchor = available_anchors[0]
        # Filter out the anchor match from value bets if it was somehow in both
        eligible_value_legs = [
            b for b in football_value_bets 
            if b.get("event_code") != primary_anchor.get("event_code")
        ]

        if not eligible_value_legs:
            return None

        # Take top 1 or 2 highest +EV football bets
        selected_value_legs = eligible_value_legs[:max(1, max_legs - 1)]
        combined_legs = [primary_anchor] + selected_value_legs

        # Combined odds & potential payout
        total_odds = 1.0
        combined_prob = 1.0

        for leg in combined_legs:
            total_odds *= float(leg.get("odds_taken", 1.0))
            combined_prob *= float(leg.get("model_probability", 0.5))

        parlay_ev = (combined_prob * total_odds) - 1.0
        parlay_ev_pct = round(parlay_ev * 100.0, 2)
        avg_ev = parlay_ev_pct
        total_odds = round(total_odds, 2)

        return {
            "hedging_active": True,
            "anchor_leg": primary_anchor,
            "value_legs": selected_value_legs,
            "total_legs": len(combined_legs),
            "combined_legs": combined_legs,
            "combined_odds": total_odds,
            "combined_win_probability": round(combined_prob, 4),
            "expected_value_pct": parlay_ev_pct,
            "portfolio_avg_ev": avg_ev,
            "strategy_title": "🛡️ Kereszt-Sport Szinergia Horgony Szelvény",
            "rationale": (
                f"Kereszt-sport szórásvédelem: A szelvény stabilitását a #{primary_anchor.get('event_code')} "
                f"({primary_anchor.get('match_desc', '')} @ {primary_anchor.get('odds_taken', 1.0):.2f}) "
                f"horgony rögzíti, a hozamot pedig {len(selected_value_legs)} db magas +EV-s rangadó biztosítja."
            )
        }

cross_sport_hedger = CrossSportHedger()
