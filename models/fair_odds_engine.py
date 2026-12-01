"""
Bayesian Quantitative Fair Odds Engine
"""
from typing import Dict, Any
from models.dixon_coles import dixon_coles
from models.elo_rating import elo_engine
from data_collectors.market_odds import market_odds_collector
from models.factors.weather_factor import weather_factor
from models.factors.league_cluster_factor import league_cluster_factor
from models.factors.news_squad_factor import news_squad_factor

class FairOddsEngine:
    def __init__(self):
        pass

    def compute_fair_probabilities(self, match: Dict[str, Any], research: Dict[str, Any] = None, market_benchmark: Dict[str, Any] = None) -> Dict[str, Dict[str, float]]:
        """
        Synthesizes:
        1. Pure Statistical Prior: Dixon-Coles goal expectancy from Elo difference.
        2. League Cluster Factor: Dynamic rho correlation and low-scoring/draw tendency adjustment.
        3. Environmental & Weather Factor: Precipitation and gale force wind xG shrinkage.
        4. Squad & Injury Intelligence: Positional delta (Goalkeeper/Striker absences).
        5. Market Consensus Prior: Vig-free probabilities from sharp benchmark odds.
        """
        research = research or {}
        market_benchmark = market_benchmark or {}
        home = match["home_team"]
        away = match["away_team"]
        league = match.get("league", "")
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

        sport = str(match.get("sport", "football")).lower()
        if sport not in ("football", "soccer", "labdarúgás", "labdarugas"):
            # Non-football sports (tennis, NFL, basketball, handball, etc.) must NEVER use
            # the football Dixon-Coles goal model. Use sharp vig-free market consensus only.
            sharp_only_probs = {}
            for m_type, bench_m in market_benchmark.items():
                if bench_m:
                    vf = market_odds_collector.remove_vig_multiplicative(bench_m)
                    if vf:
                        sharp_only_probs[m_type] = {k: round(v, 4) for k, v in vf.items()}
            return sharp_only_probs

        # 1. Elo expected goals
        lambda_h, mu_a = elo_engine.predict_expected_goals(home, away)

        # 2. Factor: League Cluster & Draw Density
        cluster_eval = league_cluster_factor.evaluate_league_cluster(league)
        current_rho = cluster_eval.get("adjusted_rho", -0.11)
        if cluster_eval.get("is_active"):
            lambda_h *= cluster_eval.get("lambda_multiplier", 1.0)
            mu_a *= cluster_eval.get("lambda_multiplier", 1.0)

        # 3. Factor: Environmental & Weather Impact
        weather_data = research.get("weather") or match.get("weather")
        stadium_info = research.get("stadium") or match.get("stadium")
        weather_eval = weather_factor.evaluate_weather_impact(weather_data, stadium_info)
        if weather_eval.get("is_active"):
            lambda_h *= weather_eval.get("lambda_multiplier", 1.0)
            mu_a *= weather_eval.get("lambda_multiplier", 1.0)

        # 4. Factor: Squad & Injury Intelligence
        intel_report = research.get("intel_report") or match.get("intel_report")
        news_eval = news_squad_factor.evaluate_squad_impact(home, away, intel_report)
        if news_eval.get("is_active"):
            lambda_h = max(0.30, lambda_h + news_eval.get("delta_lambda_home", 0.0))
            mu_a = max(0.30, mu_a + news_eval.get("delta_mu_away", 0.0))

        # 5. Qualitative delta (backwards-compatible)
        q_delta = research.get("qualitative_delta_home", 0.0)
        lambda_h = max(0.35, lambda_h + (q_delta * 0.8))
        mu_a = max(0.35, mu_a - (q_delta * 0.4))

        # Record factor snapshot on match dict for empirical auditing
        match["factor_snapshot"] = {
            "cluster": cluster_eval,
            "weather": weather_eval,
            "news": news_eval,
            "effective_rho": current_rho
        }

        # 6. Dixon-Coles statistical market probabilities with calibrated rho
        stat_probs = dixon_coles.calculate_all_market_probabilities(lambda_h, mu_a, rho=current_rho)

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
