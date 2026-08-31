"""
E-Sports and Synthetic RNG Sports Anomaly & Wave Analyzer
"""
import math
import random
from typing import Dict, Any, List
from scipy import stats
import config

class EsportsRngTracker:
    def __init__(self):
        # Simulated rolling history buffer of recent RNG event outcomes
        self.history_buffer = []
        self._seed_initial_history()

    def _seed_initial_history(self):
        outcomes = ["1", "X", "2", "Red", "Black", "Over", "Under"]
        for _ in range(config.RNG_ANOMALY_WINDOW):
            self.history_buffer.append(random.choice(outcomes))

    def record_outcome(self, outcome: str):
        self.history_buffer.append(outcome)
        if len(self.history_buffer) > 200:
            self.history_buffer.pop(0)

    def analyze_rng_anomalies(self, event_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyzes statistical randomness, frequency deviations, and wave patterns in RNG/E-sports lines:
        - Chi-Square goodness of fit test against uniform/house expectation.
        - Longest current run/streak (e.g. 6 consecutive Over or Red outcomes).
        - Value anomaly trigger if deviation p-value < 0.05.
        """
        recent = self.history_buffer[-config.RNG_ANOMALY_WINDOW:]
        n = len(recent)
        if n == 0:
            return {"status": "INSUFFICIENT_DATA"}

        # Count frequencies
        freq_1 = int(recent.count("1"))
        freq_x = int(recent.count("X"))
        freq_2 = int(recent.count("2"))
        total_1x2 = freq_1 + freq_x + freq_2

        # Streak calculation on latest outcome
        last_outcome = str(recent[-1])
        streak_len = 0
        for item in reversed(recent):
            if item == last_outcome:
                streak_len += 1
            else:
                break

        # Chi-Square test on 1X2 distribution vs theoretical expected (42% - 26% - 32%)
        observed = [freq_1, max(1, freq_x), freq_2]
        expected = [total_1x2 * 0.42, total_1x2 * 0.26, total_1x2 * 0.32] if total_1x2 > 5 else [1.0, 1.0, 1.0]
        
        try:
            chi2_stat, p_val = stats.chisquare(f_obs=observed, f_exp=expected)
            chi2_float = float(chi2_stat)
            p_val_float = float(p_val)
        except Exception:
            chi2_float, p_val_float = 0.0, 1.0

        is_statistically_anomalous = bool(p_val_float < config.RNG_SIGNIFICANCE_ALPHA)
        trend_direction = "MEAN_REVERTING" if streak_len >= 4 else "BALANCED_RANDOM"

        return {
            "window_size": int(n),
            "streak_outcome": last_outcome,
            "streak_length": int(streak_len),
            "chi2_statistic": round(chi2_float, 4),
            "p_value": round(p_val_float, 4),
            "is_anomaly": is_statistically_anomalous,
            "trend_type": trend_direction,
            "wave_recommendation": (
                f"Hullám-anomália észlelve: {streak_len} egymást követő '{last_outcome}' kimenetel. "
                f"A véletlenszám-generátor eltérést mutat (p={p_val_float:.3f}). Ellen-irányú vagy trendkövető fogadás javasolt."
                if is_statistically_anomalous or streak_len >= 4 else
                "A véletlenszám-eloszlás normális tartományon belül ingadozik."
            )
        }

esports_rng_tracker = EsportsRngTracker()
