"""
Modular Quantitative Formula Repository (Formulatár)
Specialized mathematical, probabilistic, and capital growth engines for the Multi-Model AI Council.
"""
import math
from typing import Dict, Any, List, Tuple

class QuantitativeFormulaLibrary:
    def __init__(self):
        self.available_models = [
            "DIXON_COLES_SHIN",
            "BIVARIATE_POISSON",
            "TENNIS_GLICKO2",
            "MARKOV_RNG_STREAK",
            "CPPI_FRACTIONAL_KELLY",
            "SYSTEM_3_4_COMBO"
        ]

    # --- 1. Probabilistic & Outcome Models ---
    def compute_shin_vig_free_probabilities(self, odds_1x2: Dict[str, float]) -> Dict[str, float]:
        """
        Shin's method (1993) to strip bookmaker vig and insider transaction costs.
        Estimates the true probabilities (p1, px, p2) and the insider trading parameter (z).
        """
        raw_inv = {k: 1.0 / v for k, v in odds_1x2.items() if v > 1.0}
        total_margin = sum(raw_inv.values())
        if total_margin <= 0:
            return {"1": 0.33, "X": 0.33, "2": 0.33}

        # Iterative Shin approximation
        z = (total_margin - 1.0) / len(raw_inv)
        z = max(0.001, min(0.15, z))
        
        probs = {}
        for k, inv in raw_inv.items():
            sqrt_term = math.sqrt(z**2 + 4 * (1.0 - z) * (inv**2 / total_margin))
            probs[k] = (sqrt_term - z) / (2 * (1.0 - z))
        
        sum_p = sum(probs.values())
        return {k: p / sum_p for k, p in probs.items()}

    def compute_tennis_glicko_win_prob(self, elo_p1: float, elo_p2: float, surface_advantage: float = 0.0) -> Tuple[float, float]:
        """
        Calculates Win Probabilities for Tennis / Table Tennis (1 vs 2, Best-of-3 or Best-of-5, NO draws).
        """
        diff = (elo_p1 + surface_advantage) - elo_p2
        p1_win = 1.0 / (1.0 + math.pow(10.0, -diff / 400.0))
        p2_win = 1.0 - p1_win
        return (round(p1_win, 4), round(p2_win, 4))

    def compute_dixon_coles_adjustment(self, lambda_home: float, mu_away: float, rho: float = -0.11) -> Dict[Tuple[int, int], float]:
        """
        Computes bivariate Poisson grid with Dixon-Coles low-scoring dependence correction (0-0, 1-0, 0-1, 1-1).
        """
        grid = {}
        for h in range(6):
            for a in range(6):
                base_prob = (math.exp(-lambda_home) * (lambda_home**h) / math.factorial(h)) * \
                            (math.exp(-mu_away) * (mu_away**a) / math.factorial(a))
                tau = 1.0
                if h == 0 and a == 0:
                    tau = 1.0 - (lambda_home * mu_away * rho)
                elif h == 0 and a == 1:
                    tau = 1.0 + (lambda_home * rho)
                elif h == 1 and a == 0:
                    tau = 1.0 + (mu_away * rho)
                elif h == 1 and a == 1:
                    tau = 1.0 - rho
                grid[(h, a)] = max(0.0, base_prob * tau)
        return grid

    # --- 2. Capital Management & Staking Formulas ---
    def calculate_cppi_fractional_kelly(
        self,
        active_bankroll: float,
        model_prob: float,
        odds: float,
        kelly_fraction: float = 0.25,
        floor_multiplier: float = 0.80,
        league: str = "Global",
        market: str = "1X2"
    ) -> Dict[str, Any]:
        """
        Constant Proportion Portfolio Insurance (CPPI) + Fractional Kelly Staking Formula.
        Guarantees that active bankroll never breaks below the safety floor (Cushion protection).
        Incorporates dynamic league calibrations and high odds variance damping.
        """
        floor_capital = active_bankroll * floor_multiplier
        cushion = max(0.0, active_bankroll - floor_capital)

        b = odds - 1.0
        p = model_prob
        q = 1.0 - p

        # EV Sanity Cap: If raw EV exceeds +18%, clamp effective probability for Kelly calculation
        # to prevent model anomalies / data noise from blowing up single bet size!
        implied_ev = (b * p - q)
        if implied_ev > 0.18:
            p = min(p, 1.18 / odds)
            q = 1.0 - p

        raw_kelly = (b * p - q) / b

        if raw_kelly <= 0 or cushion <= 500.0:
            return {"stake_huf": 0.0, "kelly_fraction": 0.0, "cushion_huf": cushion}

        target_fraction = min(0.05, raw_kelly * kelly_fraction)
        stake_huf = round(min(cushion * 0.25, active_bankroll * target_fraction))
        
        # High Odds Variance Damping: for odds > 2.80, damp down stake to avoid heavy drawdowns
        if odds > 2.80:
            damping = max(0.40, 2.0 / math.sqrt(odds))
            stake_huf = round(stake_huf * damping)

        # Dynamic league & market multiplier from Adaptive Machine Learning
        league_mult = 1.0
        try:
            from auditor.adaptive_learning import adaptive_learner
            league_mult = adaptive_learner.get_market_multiplier(league, market)
            stake_huf = round(stake_huf * league_mult)
        except Exception:
            league_mult = 1.0

        # Szigorú Abszolút Tétplafon (Hard Stake Ceiling) a tőke védelmében
        # 1 millió Ft alatt max 5 000 Ft / szelvény, felette max 10 000 Ft!
        max_stake_cap = 5000.0 if active_bankroll < 1000000.0 else 10000.0
        stake_huf = min(max_stake_cap, float(stake_huf))
        if stake_huf < 500.0:
            stake_huf = 0.0

        return {
            "stake_huf": float(stake_huf),
            "kelly_fraction": target_fraction,
            "league_multiplier": league_mult,
            "cushion_huf": cushion,
            "safety_floor_huf": floor_capital,
            "max_stake_cap_huf": max_stake_cap
        }

    # --- 3. Combination & Lottery Terminal Rules ---
    def validate_terminal_minkotes(self, match: Dict[str, Any], strategy_type: str) -> bool:
        """
        Validates whether a match is eligible for the chosen betting strategy
        according to Szerencsejáték Zrt. minKotes rules.
        """
        raw = match.get("raw_data", {})
        min_kotes = raw.get("minKotes", 1) if isinstance(raw, dict) else 1
        sport = (match.get("sport") or "").lower()

        # Minor leagues default min_kotes = 3 if unspecified
        if "itf" in (match.get("league") or "").lower():
            min_kotes = max(min_kotes, 3)

        if strategy_type == "SINGLES" and min_kotes > 1:
            return False  # Terminal will reject single bet!
        
        if strategy_type in ("SYSTEM_3_4", "SYSTEM_2_3", "PARLAY") and min_kotes > 4:
            return False

        return True

formula_library = QuantitativeFormulaLibrary()
