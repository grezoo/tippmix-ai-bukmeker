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

        # 💎 DIAMOND TIER: True Sharp Arbitrage / High-Value Mispricing (Odds > Fair Odds Pinnacle)
        is_arbitrage = opp.get("is_sharp_arbitrage", False)
        if is_arbitrage or (ev >= 12.0 and prob >= 0.28 and odds <= 4.0):
            return {
                "rank_tier": "DIAMOND",
                "tier_name": "GYÉMÁNT",
                "tier_icon": "💎",
                "tier_badge": "💎 GYÉMÁNT (PIACI ARBITRÁZS / ROLEX)",
                "tier_class": "from-cyan-500 via-blue-600 to-indigo-700",
                "text_color": "text-cyan-300",
                "border_color": "border-cyan-500/50"
            }

        # 🥇 GOLD TIER: Strong Multi-Factor Statistical Model Consensus (EV >= 7.0%)
        elif ev >= 7.0 and prob >= 0.22:
            return {
                "rank_tier": "GOLD",
                "tier_name": "ARANY",
                "tier_icon": "🥇",
                "tier_badge": "🥇 ARANY (ERŐS MODELL ÉRTÉK)",
                "tier_class": "from-amber-400 via-yellow-500 to-amber-600",
                "text_color": "text-amber-300",
                "border_color": "border-amber-500/50"
            }

        # 🥈 SILVER TIER: Solid Balanced Value Edge (3.0% <= EV < 7.0%)
        elif ev >= 3.0:
            return {
                "rank_tier": "SILVER",
                "tier_name": "EZÜST",
                "tier_icon": "🥈",
                "tier_badge": "🥈 EZÜST (STABIL POZITÍV HOZAM)",
                "tier_class": "from-slate-300 via-slate-400 to-slate-500",
                "text_color": "text-slate-200",
                "border_color": "border-slate-400/50"
            }

        # 🥉 BRONZE TIER: Defensive High-Probability Value (1.0% <= EV < 3.0% & Prob >= 50%)
        elif ev >= 1.0 and prob >= 0.50:
            return {
                "rank_tier": "BRONZE",
                "tier_name": "BRONZ",
                "tier_icon": "🥉",
                "tier_badge": "🥉 BRONZ (DEFENZÍV BIZTONSÁG)",
                "tier_class": "from-amber-700 via-orange-800 to-yellow-900",
                "text_color": "text-amber-400",
                "border_color": "border-amber-700/50"
            }

        # 🛑 REJECT / SPECULATIVE
        else:
            return {
                "rank_tier": "BRONZE",
                "tier_name": "BRONZ",
                "tier_icon": "🥉",
                "tier_badge": "🥉 BRONZ (SPEKULATÍV BÓNUSZ)",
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
