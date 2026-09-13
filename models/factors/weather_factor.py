"""
Environmental & Weather Factor Model
Evaluates live/forecasted weather conditions (precipitation, wind speed, pitch conditions)
and computes mathematically sound goal expectancy multipliers for Dixon-Coles / Poisson.
"""
from typing import Dict, Any, Optional

class WeatherFactorModel:
    def __init__(self):
        # Empirical thresholds based on sports analytics literature:
        # Wind > 30 km/h impairs long-range accuracy and crossing.
        # Rain > 4 mm/h slows ball roll, increases defensive errors, but reduces clean shot opportunities.
        self.wind_mild_threshold = 25.0  # km/h
        self.wind_high_threshold = 40.0  # km/h
        self.rain_heavy_threshold = 5.0  # mm/h

    def evaluate_weather_impact(
        self,
        weather_data: Optional[Dict[str, Any]] = None,
        stadium_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Evaluates weather impact on expected goals (lambda).
        Returns multipliers and an activation summary.
        """
        if not weather_data or weather_data.get("status") == "UNAVAILABLE":
            return {
                "factor_name": "WEATHER_PITCH",
                "is_active": False,
                "lambda_multiplier": 1.0,
                "under_bias_prob": 0.0,
                "notes": "Időjárási adat nem elérhető vagy nem releváns (beltér/zárt tető)."
            }

        # Check if stadium has closed roof
        if stadium_info and stadium_info.get("has_retractable_roof") and stadium_info.get("roof_closed"):
            return {
                "factor_name": "WEATHER_PITCH",
                "is_active": False,
                "lambda_multiplier": 1.0,
                "under_bias_prob": 0.0,
                "notes": "Zárt tetős stadion: az időjárás nincs hatással a mérkőzésre."
            }

        wind_speed = float(weather_data.get("wind_speed_kmh", 0.0))
        rain_rate = float(weather_data.get("rain_mm_h", weather_data.get("precipitation_mm", 0.0)))
        temp_c = float(weather_data.get("temp_c", 15.0))
        condition = str(weather_data.get("condition", "")).lower()

        multiplier = 1.0
        reasons = []

        # 1. Wind impact
        if wind_speed >= self.wind_high_threshold:
            # Extreme gale: major disruption to passing and crossing
            multiplier *= 0.88
            reasons.append(f"Viharos szél ({wind_speed:.0f} km/h: -12% xG)")
        elif wind_speed >= self.wind_mild_threshold:
            multiplier *= 0.94
            reasons.append(f"Élénk szél ({wind_speed:.0f} km/h: -6% xG)")

        # 2. Rain / Pitch impact
        if rain_rate >= self.rain_heavy_threshold or any(w in condition for w in ["heavy rain", "felhőszakadás", "vihar", "havazás", "snow"]):
            multiplier *= 0.90
            reasons.append(f"Heves csapadék ({rain_rate:.1f} mm/h: -10% xG)")
        elif rain_rate > 1.0 or any(w in condition for w in ["rain", "eső", "zápor"]):
            multiplier *= 0.96
            reasons.append(f"Esős idő ({rain_rate:.1f} mm/h: -4% xG)")

        # 3. Freezing cold
        if temp_c < -2.0:
            multiplier *= 0.94
            reasons.append(f"Fagypont alatti hőmérséklet ({temp_c:.1f}°C: -6% xG)")

        # Clamp multiplier between 0.75 and 1.05
        multiplier = max(0.75, min(1.05, multiplier))
        is_active = multiplier < 0.98

        notes = " | ".join(reasons) if reasons else "Optimális pályaviszonyok (nincs szignifikáns xG hatás)."

        return {
            "factor_name": "WEATHER_PITCH",
            "is_active": is_active,
            "lambda_multiplier": round(multiplier, 4),
            "wind_speed_kmh": wind_speed,
            "rain_mm_h": rain_rate,
            "temp_c": temp_c,
            "notes": notes
        }

weather_factor = WeatherFactorModel()
