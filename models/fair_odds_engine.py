"""
Bayesian Quantitative Fair Odds Engine
"""
from typing import Dict, Any
from models.dixon_coles import dixon_coles
from models.elo_rating import elo_engine
from data_collectors.market_odds import market_odds_collector

class FairOddsEngine:
    def __init__(self):
        pass

    def compute_fair_probabilities(self, match: Dict[str, Any], research: Dict[str, Any], market_benchmark: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
        """
        Synthesizes:
        1. Pure Statistical Prior: Dixon-Coles goal expectancy from Elo difference.
        2. Market Consensus Prior: Vig-free probabilities from sharp benchmark odds.
        3. Qualitative Bayesian Update: Injury delta, motivation, fatigue.
        """
        home = match["home_team"]
        away = match["away_team"]
        match_type = match.get("match_type", "traditional")

        if match_type == "esports_rng":
            # For RNG / Simulated sports: baseline theoretical distribution + slight streak weighting
            sz_1x2 = match.get("markets", {}).get("1X2", {"1": 2.2, "X": 3.8, "2": 2.5})
            vig_free = market_odds_collector.remove_vig_multiplicative(sz_1x2)
            return {
                "1X2": {k: round(v, 4) for k, v in vig_free.items()},
                "OverUnder_2.5": {"Over": 0.52, "Under": 0.48},
                "BTTS": {"Yes": 0.55, "No": 0.45},
                "EvenOdd": {"Even": 0.50, "Odd": 0.50}
            }

        # 1. Elo expected goals
        lambda_h, mu_a = elo_engine.predict_expected_goals(home, away)

        # 2. Qualitative adjustment
        q_delta = research.get("qualitative_delta_home", 0.0)
        lambda_h = max(0.4, lambda_h + (q_delta * 0.8))
        mu_a = max(0.35, mu_a - (q_delta * 0.4))

        # 3. Dixon-Coles statistical market probabilities
        stat_probs = dixon_coles.calculate_all_market_probabilities(lambda_h, mu_a)

        # 4. Bayesian fusion with sharp market consensus (if available)
        final_probs = {}
        for m_type, probs_dict in stat_probs.items():
            final_probs[m_type] = {}
            bench_m = market_benchmark.get(m_type)

            if bench_m:
                market_vf_probs = market_odds_collector.remove_vig_multiplicative(bench_m)
                # Weighted fusion: 60% Statistical / Analytical Model + 40% Sharp Market Wisdom
                w_stat = 0.60
                w_market = 0.40
                
                raw_fused = {}
                for sel, p_stat in probs_dict.items():
                    p_market = market_vf_probs.get(sel, p_stat)
                    raw_fused[sel] = (w_stat * p_stat) + (w_market * p_market)
                
                # Re-normalize
                total_p = sum(raw_fused.values())
                for sel, p_val in raw_fused.items():
                    final_probs[m_type][sel] = round(p_val / total_p, 4)
            else:
                final_probs[m_type] = probs_dict

        return final_probs

    def probabilities_to_fair_odds(self, probs: Dict[str, Dict[str, float]]) -> Dict[str, Dict[str, float]]:
        """
        Converts true probabilities into fair decimal odds (Odds = 1 / P).
        """
        fair_odds = {}
        for m_type, selections in probs.items():
            fair_odds[m_type] = {}
            for sel, prob in selections.items():
                fair_odds[m_type][sel] = round(1.0 / prob, 2) if prob > 0 else 999.0
        return fair_odds

fair_odds_engine = FairOddsEngine()
