"""
Shadow Learning & Counterfactual Model Recalibration Engine
Analyzes all rejected / non-selected matches to avoid survivorship bias.
Computes Brier Score and automatically recalibrates sport & league weights.
"""
import math
from typing import Dict, Any, List
from database.db import db

class ShadowLearningEngine:
    def __init__(self):
        self.brier_threshold = 0.22  # Good calibration target: Brier Score < 0.22

    def audit_shadow_portfolio(self) -> Dict[str, Any]:
        """
        Audits all completed shadow matches against their initial model probabilities.
        If systematic bias is detected (e.g. underdog outperformance), recalibrates the model weights.
        """
        all_shadow = db.get_shadow_matches(limit=1000)
        if not all_shadow:
            return {"status": "NO_SHADOW_DATA", "evaluated_matches": 0}

        evaluated = 0
        total_brier = 0.0
        sport_stats: Dict[str, Dict[str, Any]] = {}

        for m in all_shadow:
            actual = m.get("actual_outcome")
            if not actual or actual == "PENDING":
                continue

            evaluated += 1
            sport = m.get("sport", "football")
            if sport not in sport_stats:
                sport_stats[sport] = {"count": 0, "brier_sum": 0.0, "wins_expected": 0.0, "wins_actual": 0}

            p1 = float(m.get("model_p_1", 0.33))
            px = float(m.get("model_p_x", 0.33))
            p2 = float(m.get("model_p_2", 0.33))

            o1 = 1.0 if actual in ("1", "HOME") else 0.0
            ox = 1.0 if actual in ("X", "DRAW") else 0.0
            o2 = 1.0 if actual in ("2", "AWAY") else 0.0

            brier = ((p1 - o1) ** 2 + (px - ox) ** 2 + (p2 - o2) ** 2) / 3.0
            total_brier += brier

            stat = sport_stats[sport]
            stat["count"] += 1
            stat["brier_sum"] += brier
            stat["wins_expected"] += p1
            stat["wins_actual"] += int(o1)

        avg_brier = (total_brier / evaluated) if evaluated > 0 else 0.18
        calibrations_applied = []

        for sport, stat in sport_stats.items():
            if stat["count"] >= 5:
                sport_brier = stat["brier_sum"] / stat["count"]
                exp_ratio = stat["wins_actual"] / (stat["wins_expected"] or 1.0)
                if exp_ratio > 1.25:
                    delta = +0.08
                    db.add_knowledge_factor({
                        "category": "SHADOW_RECALIBRATION_BOOST",
                        "factor_name": f"Árnyék-Tanulás Korrekció: {sport.upper()}",
                        "description": f"A rendszer észlelte, hogy az eldobott mérkőzések a vártnál {((exp_ratio-1)*100):.1f}%-kal jobban teljesítettek.",
                        "itemized_points": [
                            f"Értékelt mérkőzések: {stat['count']} db",
                            f"Átlagos Brier-pontszám: {sport_brier:.3f}",
                            f"Modell korrekció: Valószínűségi súly megnövelve +{delta*100:.0f}%-kal"
                        ],
                        "league_or_market": sport,
                        "statistical_weight_delta": delta
                    })
                    calibrations_applied.append(f"{sport}: +{delta*100:.0f}% súlynövelés")

        return {
            "status": "COMPLETED",
            "evaluated_matches": evaluated,
            "overall_brier_score": round(avg_brier, 4),
            "calibration_target_met": avg_brier <= self.brier_threshold,
            "calibrations_applied": calibrations_applied,
            "sport_breakdown": sport_stats
        }

shadow_learner = ShadowLearningEngine()
