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
        self.arenas = {
            "v_football": {
                "id": "v_football",
                "name": "⚽ Szerencsejáték V-Futball Liga (8 egyidejű meccs)",
                "buffer": [],
                "round_number": 34
            },
            "ebasket": {
                "id": "ebasket",
                "name": "🏀 NBA 2K eBasket Aréna (10 perces negyedek)",
                "buffer": [],
                "round_number": 12
            },
            "etennis": {
                "id": "etennis",
                "name": "🎾 eTenisz Grand Slam Bajnokság (Szett formátum)",
                "buffer": [],
                "round_number": 8
            }
        }
        self._seed_initial_history()

    def _seed_initial_history(self):
        outcomes_football = ["1", "X", "2"]
        outcomes_2way = ["1", "2"]
        
        for _ in range(config.RNG_ANOMALY_WINDOW):
            self.arenas["v_football"]["buffer"].append(random.choice(outcomes_football))
            self.arenas["ebasket"]["buffer"].append(random.choice(outcomes_2way))
            self.arenas["etennis"]["buffer"].append(random.choice(outcomes_2way))

    def record_outcome(self, outcome: str, arena_key: str = "v_football"):
        if arena_key in self.arenas:
            buf = self.arenas[arena_key]["buffer"]
            buf.append(outcome)
            if len(buf) > 200:
                buf.pop(0)

    def get_current_v_sport_round(self, arena_key: str = "v_football") -> Dict[str, Any]:
        """
        Returns the live round data and independent wave analysis for the selected virtual arena.
        """
        if arena_key not in self.arenas:
            arena_key = "v_football"
            
        arena = self.arenas[arena_key]
        round_num = arena["round_number"]
        history_buf = arena["buffer"]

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
            if arena_key == "v_football":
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
            else: # 2-way sports (eBasket, eTennis)
                odds_x = 0.0
                if pwr_diff >= 0:
                    odds_1, odds_2 = 1.65, 2.25
                    pred = "1"
                    conf = 70
                else:
                    odds_1, odds_2 = 2.30, 1.60
                    pred = "2"
                    conf = 66

            if pred == "1": expected_1 += 1
            elif pred == "X": expected_x += 1
            else: expected_2 += 1

            matches.append({
                "match_number": i,
                "event_code": f"V{round_num}0{i}",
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

        macro_analysis = self.analyze_rng_anomalies(arena_key)
        
        return {
            "selected_arena": arena_key,
            "available_arenas": [
                {"id": k, "name": v["name"]} for k, v in self.arenas.items()
            ],
            "league_name": arena["name"],
            "round_number": round_num,
            "status": "FOGADÁS NYITVA",
            "concurrent_matches_count": len(matches),
            "round_summary": f"A forduló 8 szimultán mérkőzéséből a modell {expected_1} Hazai (1), {expected_x} Döntetlen (X) és {expected_2} Vendég (2) kimenetelt valószínűsít.",
            "macro_anomaly": macro_analysis,
            "matches": matches,
            "recent_buffer": history_buf[-25:]
        }

    def analyze_rng_anomalies(self, arena_key: Any = "v_football") -> Dict[str, Any]:
        if not isinstance(arena_key, str) or arena_key not in self.arenas:
            arena_key = "v_football"
        arena = self.arenas[arena_key]
        recent = arena["buffer"][-config.RNG_ANOMALY_WINDOW:]
        n = len(recent)
        if n == 0:
            return {"status": "INSUFFICIENT_DATA"}

        freq_1 = int(recent.count("1"))
        freq_x = int(recent.count("X"))
        freq_2 = int(recent.count("2"))
        total_outcomes = freq_1 + freq_x + freq_2

        last_outcome = str(recent[-1])
        streak_len = 0
        for item in reversed(recent):
            if item == last_outcome:
                streak_len += 1
            else:
                break

        if arena_key == "v_football":
            observed = [freq_1, max(1, freq_x), freq_2]
            expected = [total_outcomes * 0.42, total_outcomes * 0.26, total_outcomes * 0.32] if total_outcomes > 5 else [1.0, 1.0, 1.0]
        else:
            observed = [freq_1, freq_2]
            expected = [total_outcomes * 0.52, total_outcomes * 0.48] if total_outcomes > 5 else [1.0, 1.0]
        
        try:
            chi2_stat, p_val = stats.chisquare(f_obs=observed, f_exp=expected)
            chi2_float = float(chi2_stat)
            p_val_float = float(p_val)
        except Exception:
            chi2_float, p_val_float = 0.0, 1.0

        is_statistically_anomalous = bool(p_val_float < config.RNG_SIGNIFICANCE_ALPHA)
        
        if streak_len >= 4:
            trend_direction = "MEAN_REVERTING"
            outcome_names = {"1": "Hazai (1)", "X": "Döntetlen (X)", "2": "Vendég (2)"}
            rec_text = (
                f"Széria-anomália a(z) {arena['name']} asztalon: {streak_len} egymást követő '{outcome_names.get(last_outcome, last_outcome)}' győzelem. "
                f"A modell szóráskiegyenlítődést (Mean Reversion) valószínűsít."
            )
        elif is_statistically_anomalous:
            trend_direction = "SKEWED_DISTRIBUTION"
            if total_outcomes > 0:
                p1 = (freq_1 / total_outcomes) * 100
                px = (freq_x / total_outcomes) * 100
                p2 = (freq_2 / total_outcomes) * 100
                rec_text = (
                    f"Gyakorisági anomália (p = {p_val_float:.4f}): A kimenetelek aránya szignifikánsan eltér a normáltól "
                    f"(1: {p1:.0f}%, X: {px:.0f}%, 2: {p2:.0f}%). Értéktöbblet az alulreprezentált ágon."
                )
            else:
                rec_text = f"Gyakorisági anomália észlelve (p = {p_val_float:.4f})."
        else:
            trend_direction = "BALANCED_RANDOM"
            rec_text = f"A(z) {arena['name']} asztal kimenetel-eloszlása a normál Gauss-véletlen tartományban mozog."

        return {
            "window_size": int(n),
            "streak_outcome": last_outcome,
            "streak_length": int(streak_len),
            "chi2_statistic": round(chi2_float, 4),
            "p_value": round(p_val_float, 4),
            "is_anomaly": is_statistically_anomalous or streak_len >= 4,
            "trend_type": trend_direction,
            "wave_recommendation": rec_text
        }

esports_rng_tracker = EsportsRngTracker()
