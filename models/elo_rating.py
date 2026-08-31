"""
Elo and Team Power Rating Engine
"""
import math
from typing import Dict, Tuple

class EloRatingEngine:
    def __init__(self, base_elo: float = 1500.0, home_advantage: float = 65.0, k_factor: float = 32.0):
        self.base_elo = base_elo
        self.home_advantage = home_advantage
        self.k_factor = k_factor
        self.ratings: Dict[str, float] = {}

    def get_rating(self, team: str) -> float:
        if team not in self.ratings:
            # Seed default rating based on team reputation
            if any(top in team for top in ["Real Madrid", "Manchester City", "Bayern", "Arsenal", "Barcelona", "PSG", "Inter"]):
                self.ratings[team] = 1820.0
            elif any(mid in team for mid in ["Ferencváros", "Liverpool", "Juventus", "Atletico", "Dortmund"]):
                self.ratings[team] = 1680.0
            elif any(hun in team for hun in ["Újpest", "Debrecen", "Fehérvár", "Puskás", "Paks"]):
                self.ratings[team] = 1450.0
            else:
                self.ratings[team] = self.base_elo
        return self.ratings[team]

    def predict_expected_goals(self, home_team: str, away_team: str) -> Tuple[float, float]:
        """
        Converts Elo difference + home advantage into expected lambda (home) and mu (away) goals.
        """
        r_home = self.get_rating(home_team) + self.home_advantage
        r_away = self.get_rating(away_team)
        
        elo_diff = r_home - r_away
        
        # Base league average goals (approx 1.45 home, 1.15 away)
        base_home_goals = 1.45
        base_away_goals = 1.15
        
        # Goal expectancy scaling factor (approx 400 Elo points = ~1.2 goal shift)
        goal_shift = elo_diff / 400.0 * 0.65
        
        lambda_h = max(0.40, base_home_goals + goal_shift)
        mu_a = max(0.35, base_away_goals - (goal_shift * 0.75))
        
        return round(lambda_h, 3), round(mu_a, 3)

elo_engine = EloRatingEngine()
