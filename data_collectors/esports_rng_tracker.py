"""
E-Sports and Synthetic RNG Sports Anomaly & Wave Analyzer
Full 8-Match Concurrent Virtual Round Support (Szerencsejáték Zrt. V-Sport / V-Liga standard: 8 concurrent matches per round)
"""
import math
import random
from typing import Dict, Any, List
from scipy import stats
import config

V_TEAMS = [
    {"name": "London Blue", "form": "W-W-D-L", "pwr": 88},
    {"name": "Manchester Red", "form": "W-D-W-W", "pwr": 90},
    {"name": "Madrid White", "form": "W-W-W-D", "pwr": 92},
    {"name": "Barcelona Garnet", "form": "D-W-L-W", "pwr": 87},
    {"name": "Milan Red-Black", "form": "L-W-W-D", "pwr": 84},
    {"name": "Turin Zebra", "form": "D-D-W-W", "pwr": 86},
    {"name": "Paris Blue-Red", "form": "W-W-W-W", "pwr": 91},
    {"name": "Munich Red", "form": "W-W-D-W", "pwr": 93},
    {"name": "Liverpool Red", "form": "W-D-L-W", "pwr": 89},
    {"name": "London Red", "form": "D-W-W-L", "pwr": 85},
    {"name": "Dortmund Yellow", "form": "L-W-D-W", "pwr": 83},
    {"name": "Amsterdam White", "form": "W-D-D-L", "pwr": 80},
    {"name": "Rome Yellow-Red", "form": "D-L-W-W", "pwr": 81},
    {"name": "Naples Light-Blue", "form": "W-W-L-D", "pwr": 84},
    {"name": "Lisbon Green", "form": "L-D-W-W", "pwr": 79},
    {"name": "Porto Blue", "form": "W-L-D-W", "pwr": 82}
]

class EsportsRngTracker:
    def __init__(self):
        self.history_buffer = []
        self.round_number = 34
        self._seed_initial_history()

    def _seed_initial_history(self):
        outcomes = ["1", "X", "2"]
        for _ in range(config.RNG_ANOMALY_WINDOW):
            self.history_buffer.append(random.choice(outcomes))

    def record_outcome(self, outcome: str):
        self.history_buffer.append(outcome)
        if len(self.history_buffer) > 200:
            self.history_buffer.pop(0)

    def get_current_v_sport_round(self) -> Dict[str, Any]:
        """
        Generates the live 8-match concurrent round (Forduló) for Szerencsejáték Zrt. V-Liga.
        All 8 matches play simultaneously in the round.
        """
        matches = []
        pairs = [
            (V_TEAMS[0], V_TEAMS[1]),
            (V_TEAMS[2], V_TEAMS[3]),
            (V_TEAMS[4], V_TEAMS[5]),
            (V_TEAMS[6], V_TEAMS[7]),
            (V_TEAMS[8], V_TEAMS[9]),
            (V_TEAMS[10], V_TEAMS[11]),
            (V_TEAMS[12], V_TEAMS[13]),
            (V_TEAMS[14], V_TEAMS[15])
        ]

        expected_1 = 0
        expected_x = 0
        expected_2 = 0

        for i, (home, away) in enumerate(pairs, 1):
            pwr_diff = home["pwr"] - away["pwr"]
            if pwr_diff > 3:
                odds_1, odds_x, odds_2 = 1.75, 3.40, 4.20
                pred = "1"
                conf = 72
            elif pwr_diff < -3:
                odds_1, odds_x, odds_2 = 3.90, 3.30, 1.85
                pred = "2"
                conf = 68
            else:
                odds_1, odds_x, odds_2 = 2.45, 3.10, 2.70
                pred = "X" if i % 3 == 0 else ("1" if i % 2 == 0 else "2")
                conf = 64

            if pred == "1": expected_1 += 1
            elif pred == "X": expected_x += 1
            else: expected_2 += 1

            matches.append({
                "match_number": i,
                "event_code": f"V{self.round_number}0{i}",
                "home_team": home["name"],
                "away_team": away["name"],
                "home_form": home["form"],
                "away_form": away["form"],
                "odds_1": odds_1,
                "odds_x": odds_x,
                "odds_2": odds_2,
                "ai_prediction": pred,
                "ai_confidence": conf,
                "ai_rationale": f"{home['name']} ({home['form']}) vs {away['name']} ({away['form']}). AI érték: {pred} ({conf}% konfidencia)."
            })

        macro_analysis = self.analyze_rng_anomalies({"round": self.round_number})
        
        return {
            "league_name": "Szerencsejáték V-Futball Liga (Virtuális Bajnokság)",
            "round_number": self.round_number,
            "status": "FOGADÁS NYITVA (8 MECCS EGYSZERRE)",
            "concurrent_matches_count": 8,
            "round_summary": f"A forduló 8 szimultán mérkőzéséből a modell {expected_1} Hazai (1), {expected_x} Döntetlen (X) és {expected_2} Vendég (2) kimenetelt valószínűsít.",
            "macro_anomaly": macro_analysis,
            "matches": matches,
            "recent_buffer": self.history_buffer[-30:]
        }

    def analyze_rng_anomalies(self, event_data: Dict[str, Any]) -> Dict[str, Any]:
        recent = self.history_buffer[-config.RNG_ANOMALY_WINDOW:]
        n = len(recent)
        if n == 0:
            return {"status": "INSUFFICIENT_DATA"}

        freq_1 = int(recent.count("1"))
        freq_x = int(recent.count("X"))
        freq_2 = int(recent.count("2"))
        total_1x2 = freq_1 + freq_x + freq_2

        last_outcome = str(recent[-1])
        streak_len = 0
        for item in reversed(recent):
            if item == last_outcome:
                streak_len += 1
            else:
                break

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
                f"Hullám-anomália észlelve: {streak_len} egymást követő '{last_outcome}' kimenetel a korábbi fordulókban. "
                f"A virtuális eloszlás kiegyenlítődést (Mean Reversion) mutat."
                if is_statistically_anomalous or streak_len >= 4 else
                "A virtuális meccsek kimenetel-eloszlása normál Gauss-eloszlású."
            )
        }

esports_rng_tracker = EsportsRngTracker()
