"""
Multi-Variable AI Ranking & Conviction Engine (Formulatár & Multi-Model Council)
Calculates composite multi-variable rank scores (EV, win probability, margin delta, league weight)
and assigns absolute Diamond, Gold, Silver, Bronze tiers.
"""
from typing import Dict, Any, List

class MultiVariableRankEngine:
    def __init__(self):
        pass

    def compute_composite_rank_score(self, opp: Dict[str, Any]) -> float:
        """
        Computes multi-variable AI rank score:
        Score = (EV_percent * 0.40) + (Model_Prob * 100 * 0.35) + (Odds_Taken_Weight * 0.15) + (League_Reliability * 0.10)
        """
        ev = opp.get("ev_percentage", 0.0)
        prob = opp.get("model_probability", 0.30)
        odds = opp.get("odds_taken", 2.0)
        sport = (opp.get("sport") or "football").lower()
        league = opp.get("league", "")

        # Sport & League reliability factor
        sport_bonus = 5.0 if sport in ("football", "foci") else (3.0 if sport in ("tennis", "tenisz") else 0.0)
        
        # Longshot damping
        odds_score = min(20.0, odds * 3.5) if odds <= 3.5 else max(5.0, 30.0 / odds)

        composite_score = (ev * 0.45) + (prob * 100.0 * 0.35) + (odds_score * 0.10) + sport_bonus
        return round(composite_score, 2)

    def classify_rank_tier(self, opp: Dict[str, Any], composite_score: float) -> Dict[str, str]:
        """
        Classifies an opportunity into an absolute tier based on its multi-variable composite score and metrics.
        """
        ev = opp.get("ev_percentage", 0.0)
        prob = opp.get("model_probability", 0.30)
        odds = opp.get("odds_taken", 2.0)

        # 💎 DIAMOND TIER: High EV (>=15%) AND Solid Win Prob (>=30%)
        if ev >= 15.0 and prob >= 0.30 and odds <= 3.60:
            return {
                "rank_tier": "DIAMOND",
                "tier_name": "GYÉMÁNT",
                "tier_icon": "💎",
                "tier_badge": "💎 GYÉMÁNT (KÖTELEZŐ ALAPKŐ)",
                "tier_class": "from-cyan-500 via-blue-600 to-indigo-700",
                "text_color": "text-cyan-300",
                "border_color": "border-cyan-500/50"
            }

        # 🥇 GOLD TIER: Strong EV (>=10%) and Prob >= 25%
        elif ev >= 10.0 and prob >= 0.25:
            return {
                "rank_tier": "GOLD",
                "tier_name": "ARANY",
                "tier_icon": "🥇",
                "tier_badge": "🥇 ARANY (ERŐS ÉRTÉK)",
                "tier_class": "from-amber-400 via-yellow-500 to-amber-600",
                "text_color": "text-amber-300",
                "border_color": "border-amber-500/50"
            }

        # 🥈 SILVER TIER: Solid EV (>=5%)
        elif ev >= 5.0:
            return {
                "rank_tier": "SILVER",
                "tier_name": "EZÜST",
                "tier_icon": "🥈",
                "tier_badge": "🥈 EZÜST (STABIL ÉRTÉK)",
                "tier_class": "from-slate-300 via-slate-400 to-slate-500",
                "text_color": "text-slate-200",
                "border_color": "border-slate-400/50"
            }

        # 🥉 BRONZE / GROWTH TIER: High odds longshots
        else:
            return {
                "rank_tier": "BRONZE",
                "tier_name": "BRONZ",
                "tier_icon": "🥉",
                "tier_badge": "🥉 BRONZ (BÓNUSZ NÖVEKEDÉS)",
                "tier_class": "from-amber-700 via-orange-800 to-yellow-900",
                "text_color": "text-amber-400",
                "border_color": "border-amber-700/50"
            }

    def rank_and_classify_opportunities(self, opportunities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Calculates composite scores, ranks all opportunities descending,
        and assigns absolute Diamond, Gold, Silver, Bronze badges.
        """
        for opp in opportunities:
            score = self.compute_composite_rank_score(opp)
            opp["composite_rank_score"] = score
            tier_info = self.classify_rank_tier(opp, score)
            opp.update(tier_info)

        # Sort descending by multi-variable composite score
        ranked = sorted(opportunities, key=lambda x: x["composite_rank_score"], reverse=True)
        
        for idx, opp in enumerate(ranked):
            opp["daily_order"] = idx + 1
            opp["order_badge"] = f"#{idx+1} {opp['tier_icon']} {opp['tier_name']}"

        return ranked

rank_engine = MultiVariableRankEngine()
