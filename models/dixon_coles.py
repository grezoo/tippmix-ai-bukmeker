"""
Dixon-Coles & Bivariate Poisson Statistical Goal Model
"""
import math
import numpy as np
from scipy.stats import poisson
from typing import Dict, Any, Tuple

class DixonColesModel:
    def __init__(self, rho: float = -0.11):
        """
        rho: Correlation parameter between home and away goals (typically around -0.10 to -0.13 in European leagues)
        """
        self.rho = rho

    def _tau(self, x: int, y: int, lambda_h: float, mu_a: float, rho: float = None) -> float:
        """
        Dixon-Coles adjustment factor for low scoring matches (0-0, 1-0, 0-1, 1-1).
        """
        eff_rho = self.rho if rho is None else rho
        if x == 0 and y == 0:
            return 1.0 - (lambda_h * mu_a * eff_rho)
        elif x == 0 and y == 1:
            return 1.0 + (lambda_h * eff_rho)
        elif x == 1 and y == 0:
            return 1.0 + (mu_a * eff_rho)
        elif x == 1 and y == 1:
            return 1.0 - eff_rho
        else:
            return 1.0

    def compute_score_matrix(self, lambda_h: float, mu_a: float, max_goals: int = 10, rho: float = None) -> np.ndarray:
        """
        Calculates the full probability matrix P(Home = x, Away = y) with Dixon-Coles correction.
        """
        eff_rho = self.rho if rho is None else rho
        matrix = np.zeros((max_goals + 1, max_goals + 1))
        for x in range(max_goals + 1):
            for y in range(max_goals + 1):
                prob_x = poisson.pmf(x, lambda_h)
                prob_y = poisson.pmf(y, mu_a)
                tau_adj = self._tau(x, y, lambda_h, mu_a, rho=eff_rho)
                matrix[x, y] = max(0.0, prob_x * prob_y * tau_adj)
        
        # Normalize matrix to ensure sum = 1.0
        total = matrix.sum()
        if total > 0:
            matrix /= total
        return matrix

    def calculate_all_market_probabilities(self, lambda_h: float, mu_a: float, rho: float = None) -> Dict[str, Dict[str, float]]:
        """
        Derives all key betting market probabilities from the score matrix:
        - 1X2 (Home Win, Draw, Away Win)
        - Over / Under (1.5, 2.5, 3.5)
        - BTTS (Both Teams To Score Yes/No)
        - Even / Odd Goal Count
        """
        matrix = self.compute_score_matrix(lambda_h, mu_a, rho=rho)
        
        # 1X2 Probabilities
        prob_home = float(np.sum(np.tril(matrix, -1)))  # Home > Away
        prob_draw = float(np.sum(np.diag(matrix)))      # Home == Away
        prob_away = float(np.sum(np.triu(matrix, 1)))   # Home < Away

        # Over / Under 2.5
        over_25 = 0.0
        under_25 = 0.0
        for x in range(matrix.shape[0]):
            for y in range(matrix.shape[1]):
                if x + y > 2.5:
                    over_25 += matrix[x, y]
                else:
                    under_25 += matrix[x, y]

        # BTTS (Both Teams to Score)
        btts_yes = float(np.sum(matrix[1:, 1:]))
        btts_no = max(0.0, 1.0 - btts_yes)

        # Even / Odd Goals (0 is even: 0-0 = 0, 1-1 = 2)
        even_prob = 0.0
        odd_prob = 0.0
        for x in range(matrix.shape[0]):
            for y in range(matrix.shape[1]):
                if (x + y) % 2 == 0:
                    even_prob += matrix[x, y]
                else:
                    odd_prob += matrix[x, y]

        return {
            "1X2": {
                "1": round(prob_home, 4),
                "X": round(prob_draw, 4),
                "2": round(prob_away, 4)
            },
            "OverUnder_2.5": {
                "Over": round(float(over_25), 4),
                "Under": round(float(under_25), 4)
            },
            "BTTS": {
                "Yes": round(btts_yes, 4),
                "No": round(btts_no, 4)
            },
            "EvenOdd": {
                "Even": round(float(even_prob), 4),
                "Odd": round(float(odd_prob), 4)
            }
        }

dixon_coles = DixonColesModel()
