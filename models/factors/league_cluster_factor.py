"""
League Cluster & Draw Density Factor Model
Analyzes league-specific statistical distributions (Draw percentage, low-scoring clusters)
and dynamically adjusts Dixon-Coles correlation rho and baseline goal priors.
"""
from typing import Dict, Any, Optional

class LeagueClusterFactorModel:
    def __init__(self):
        # Empirical 5-season draw rates and characteristics
        self.cluster_definitions = {
            # High-Draw / Defensive Clusters (Draw rate >= 31%, Avg Goals <= 2.30)
            "HIGH_DRAW": {
                "leagues": [
                    "Ligue 2", "Segunda Division", "LaLiga 2", "Serie B",
                    "Super League Greece", "Liga Portugal 2", "Primera Division Argentina"
                ],
                "default_rho": -0.165,      # Increased correlation for 0-0 and 1-1
                "avg_draw_rate": 0.342,
                "avg_total_goals": 2.18,
                "lambda_multiplier": 0.93,
                "label": "Döntetlen-Klaszter Liga (Magas döntetlen arány, alacsony gólszám)"
            },
            # High-Scoring / Low-Draw Clusters (Draw rate <= 24%, Avg Goals >= 3.00)
            "HIGH_SCORING": {
                "leagues": [
                    "Bundesliga", "Eredivisie", "Eliteserien", "Swiss Super League",
                    "Austrian Bundesliga", "MLS"
                ],
                "default_rho": -0.065,      # Decreased correlation, goals decouple
                "avg_draw_rate": 0.228,
                "avg_total_goals": 3.14,
                "lambda_multiplier": 1.07,
                "label": "Gólgazdag Klaszter Liga (Alacsony döntetlen arány, nyílt játék)"
            },
            # Standard Top Flight Baseline (Premier League, La Liga, Serie A, Ligue 1)
            "STANDARD": {
                "leagues": [
                    "Premier League", "La Liga", "Serie A", "Ligue 1", "Championship", "OTP Bank Liga"
                ],
                "default_rho": -0.110,
                "avg_draw_rate": 0.255,
                "avg_total_goals": 2.72,
                "lambda_multiplier": 1.00,
                "label": "Standard Európai Élvonal (Kiegyensúlyozott mintázat)"
            }
        }

    def evaluate_league_cluster(self, league_name: str) -> Dict[str, Any]:
        """
        Matches league name against statistical clusters and returns adjusted rho and multipliers.
        """
        l_norm = league_name.strip().lower() if league_name else ""

        matched_cluster = "STANDARD"
        for cluster_id, cluster_data in self.cluster_definitions.items():
            for known_league in cluster_data["leagues"]:
                if known_league.lower() in l_norm:
                    matched_cluster = cluster_id
                    break
            if matched_cluster != "STANDARD":
                break

        cfg = self.cluster_definitions[matched_cluster]
        is_active = matched_cluster != "STANDARD"

        return {
            "factor_name": "LEAGUE_CLUSTER",
            "is_active": is_active,
            "cluster_type": matched_cluster,
            "adjusted_rho": cfg["default_rho"],
            "lambda_multiplier": cfg["lambda_multiplier"],
            "expected_draw_rate": cfg["avg_draw_rate"],
            "expected_avg_goals": cfg["avg_total_goals"],
            "label": cfg["label"],
            "notes": f"Klaszter besorolás: {cfg['label']} (rho: {cfg['default_rho']}, átlag gól: {cfg['avg_total_goals']})"
        }

league_cluster_factor = LeagueClusterFactorModel()
