# -*- coding: utf-8 -*-
"""
E-Sports and Synthetic RNG Sports Anomaly & Wave Analyzer
Dual Live Stream Integration:
- ⚽ VFLM: Virtual Football League Mode (16 English Clubs • 8 channels)
- 🌍 VFNC: Virtual Football Nations Cup (24 International Teams • 4 channels, incl. Spain, Hungary, Germany)
Direct Live Stream from Sportradar Betradar Retail Scheduler (vfscigaming.aitcloud.de)
"""
import math
import random
import time
import json
import urllib.request
from typing import Dict, Any, List
from scipy import stats
import config

VFLM_TIMINGS_URL = "https://vfscigaming.aitcloud.de/vflmshop/timeline/get-timings/get-timings.json"
VFNC_TIMINGS_URL = "https://vfscigaming.aitcloud.de/vfncshop/timeline/get-timings/get-timings.json"

# ⚽ VFLM 16 Angol Klub
V_SPORT_CLUBS = {
    8982001: {"name": "Newcastle Szarkák", "short": "NEW", "pwr": 86, "form": "W-D-W-L"},
    8982002: {"name": "Vörös Ördögök (Man. United)", "short": "MUN", "pwr": 89, "form": "W-W-D-W"},
    8982003: {"name": "Kék Rózsák (Blackburn)", "short": "BLA", "pwr": 79, "form": "L-D-L-W"},
    8982004: {"name": "Aston Oroszlán (Aston Villa)", "short": "AVL", "pwr": 87, "form": "W-W-L-D"},
    8982005: {"name": "Kék Lovagok (Chelsea B)", "short": "CHE", "pwr": 83, "form": "D-W-L-D"},
    8982006: {"name": "Kék Karaván (Everton)", "short": "EVE", "pwr": 81, "form": "L-W-D-L"},
    8982007: {"name": "Liverpool Vörösök (Liverpool)", "short": "LIV", "pwr": 92, "form": "W-W-W-D"},
    8982008: {"name": "Chelsea Kékek (Chelsea)", "short": "CHE", "pwr": 88, "form": "W-D-W-L"},
    8982009: {"name": "Fehér Lovagok (Fulham)", "short": "FUL", "pwr": 80, "form": "D-L-W-D"},
    8982010: {"name": "Manchester Kék (Man. City)", "short": "MCI", "pwr": 94, "form": "W-W-W-W"},
    8982011: {"name": "Farkasok (Wolverhampton)", "short": "WOL", "pwr": 82, "form": "L-D-W-W"},
    8982012: {"name": "Sarkantyúsok (Tottenham)", "short": "TOT", "pwr": 87, "form": "W-L-W-D"},
    8982013: {"name": "London Ágyúk (Arsenal)", "short": "ARS", "pwr": 91, "form": "W-W-D-W"},
    8982014: {"name": "Sasok (Crystal Palace)", "short": "CRY", "pwr": 81, "form": "D-L-L-W"},
    8982015: {"name": "Sirályok (Brighton)", "short": "BHA", "pwr": 84, "form": "W-D-L-W"},
    8982016: {"name": "Kalapácsosok (West Ham)", "short": "WHU", "pwr": 83, "form": "L-W-W-D"}
}

# 🌍 VFNC 24 Nemzetközi Válogatott (Európa / Világ elit)
V_NATIONS_CLUBS = {
    8895001: {"name": "Németország", "short": "GER", "pwr": 90, "form": "W-W-D-W"},
    8895002: {"name": "Spanyolország", "short": "ESP", "pwr": 93, "form": "W-W-W-W"},
    8895003: {"name": "Franciaország", "short": "FRA", "pwr": 92, "form": "W-D-W-W"},
    8895004: {"name": "Anglia", "short": "ENG", "pwr": 91, "form": "W-W-W-D"},
    8895005: {"name": "Olaszország", "short": "ITA", "pwr": 88, "form": "D-W-L-W"},
    8895006: {"name": "Portugália", "short": "POR", "pwr": 90, "form": "W-W-D-W"},
    8895007: {"name": "Hollandia", "short": "NED", "pwr": 89, "form": "W-D-W-L"},
    8895008: {"name": "Belgium", "short": "BEL", "pwr": 87, "form": "L-W-W-D"},
    8895009: {"name": "Magyarország", "short": "HUN", "pwr": 83, "form": "W-D-L-W"},
    8895010: {"name": "Horvátország", "short": "CRO", "pwr": 86, "form": "D-W-W-L"},
    8895011: {"name": "Svájc", "short": "SUI", "pwr": 84, "form": "D-D-W-L"},
    8895012: {"name": "Dánia", "short": "DEN", "pwr": 85, "form": "W-L-D-W"},
    8895013: {"name": "Ausztria", "short": "AUT", "pwr": 84, "form": "W-W-L-D"},
    8895014: {"name": "Svédország", "short": "SWE", "pwr": 82, "form": "L-W-D-W"},
    8895015: {"name": "Lengyelország", "short": "POL", "pwr": 81, "form": "L-D-W-L"},
    8895016: {"name": "Szerbia", "short": "SRB", "pwr": 82, "form": "D-L-W-W"},
    8895017: {"name": "Törökország", "short": "TUR", "pwr": 83, "form": "W-L-W-D"},
    8895018: {"name": "Csehország", "short": "CZE", "pwr": 82, "form": "L-W-D-L"},
    8895019: {"name": "Románia", "short": "ROU", "pwr": 80, "form": "D-W-L-D"},
    8895020: {"name": "Skócia", "short": "SCO", "pwr": 81, "form": "L-D-D-W"},
    8895021: {"name": "Szlovákia", "short": "SVK", "pwr": 79, "form": "W-L-D-L"},
    8895022: {"name": "Szlovénia", "short": "SVN", "pwr": 80, "form": "D-D-D-L"},
    8895023: {"name": "Ukrajna", "short": "UKR", "pwr": 83, "form": "W-D-W-L"},
    8895024: {"name": "Görögország", "short": "GRE", "pwr": 80, "form": "L-W-L-W"}
}

class EsportsRngTracker:
    def __init__(self):
        self.arenas = {
            "v_football": {
                "id": "v_football",
                "name": "⚽ Angol V-Liga (16 Klub • 8 Csatorna)",
                "buffer": [],
                "round_number": 1
            },
            "v_nations": {
                "id": "v_nations",
                "name": "🌍 Nemzetek Kupája (24 Válogatott • 4 Csatorna)",
                "buffer": [],
                "round_number": 1
            }
        }
        self.cache = {
            "v_football": {"data": None, "ts": 0},
            "v_nations": {"data": None, "ts": 0}
        }
        self._seed_initial_history()

    def _seed_initial_history(self):
        outcomes_football = ["1", "X", "2"]
        for _ in range(config.RNG_ANOMALY_WINDOW):
            self.arenas["v_football"]["buffer"].append(random.choice(outcomes_football))
            self.arenas["v_nations"]["buffer"].append(random.choice(outcomes_football))

    def record_outcome(self, outcome: str, arena_key: str = "v_football"):
        if arena_key in self.arenas:
            buf = self.arenas[arena_key]["buffer"]
            buf.append(outcome)
            if len(buf) > 200:
                buf.pop(0)

    def fetch_live_timings(self, arena_key: str) -> Dict[str, Any]:
        now = time.time()
        c = self.cache.get(arena_key, {"data": None, "ts": 0})
        if c["data"] and (now - c["ts"]) < 5:
            return c["data"]

        url = VFNC_TIMINGS_URL if arena_key == "v_nations" else VFLM_TIMINGS_URL
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=6) as response:
                data = json.loads(response.read().decode("utf-8"))
                self.cache[arena_key] = {"data": data, "ts": now}
                return data
        except Exception as e:
            return c["data"] or {}

    def get_current_v_sport_round(self, arena_key: str = "v_football") -> Dict[str, Any]:
        """
        Visszaadja a kiválasztott virtuális bajnokság (Angol V-Liga vagy Nemzetek Kupája)
        valós idejű Sportradar adatait.
        """
        if arena_key not in ["v_football", "v_nations"]:
            arena_key = "v_football"
            
        arena = self.arenas[arena_key]
        history_buf = arena["buffer"]
        clubs_dict = V_NATIONS_CLUBS if arena_key == "v_nations" else V_SPORT_CLUBS
        prefix = "VN" if arena_key == "v_nations" else "V"

        timings = self.fetch_live_timings(arena_key)
        if timings and "channels" in timings:
            server_ts = timings.get("server_datetime", int(time.time()))
            channels = timings.get("channels", [])
            
            matches = []
            best_round_num = 1
            min_sec_to_betstop = 999999
            is_betstop_active = False

            for ch_idx, ch in enumerate(channels, 1):
                ch_id = ch.get("id", ch_idx)
                ch_matches = ch.get("matches", [])
                
                target_m = None
                for m in ch_matches:
                    et = m.get("end_datetime") or 0
                    if et > server_ts:
                        target_m = m
                        break
                
                if not target_m and ch_matches:
                    target_m = ch_matches[0]

                if target_m:
                    round_num = target_m.get("matchset_chunk_nr") or target_m.get("chunk_id") or target_m.get("matchset", {}).get("set_nr", 1)
                    best_round_num = round_num
                    bs_ts = target_m.get("betstop_datetime") or server_ts
                    et_ts = target_m.get("end_datetime") or (server_ts + 120)
                    
                    sec_to_bs = bs_ts - server_ts
                    if sec_to_bs < min_sec_to_betstop and sec_to_bs > -180:
                        min_sec_to_betstop = sec_to_bs
                    if sec_to_bs <= 0:
                        is_betstop_active = True

                    vg = target_m.get("vmatch_group", {})
                    h_id = vg.get("home_club_id", 8982001 if arena_key == "v_football" else 8895001)
                    a_id = vg.get("away_club_id", 8982002 if arena_key == "v_football" else 8895002)
                    
                    home_info = clubs_dict.get(h_id, {"name": f"Csapat #{h_id}", "pwr": 85, "form": "W-D-L-W"})
                    away_info = clubs_dict.get(a_id, {"name": f"Csapat #{a_id}", "pwr": 85, "form": "D-W-L-D"})
                    
                    pwr_diff = home_info["pwr"] - away_info["pwr"]
                    if pwr_diff > 4:
                        odds_1, odds_x, odds_2 = 1.68, 3.50, 4.40
                        pred = "1"
                        conf = 74
                    elif pwr_diff < -4:
                        odds_1, odds_x, odds_2 = 4.20, 3.40, 1.72
                        pred = "2"
                        conf = 71
                    elif pwr_diff >= 1:
                        odds_1, odds_x, odds_2 = 2.15, 3.20, 3.10
                        pred = "1"
                        conf = 65
                    elif pwr_diff <= -1:
                        odds_1, odds_x, odds_2 = 3.05, 3.20, 2.20
                        pred = "2"
                        conf = 64
                    else:
                        odds_1, odds_x, odds_2 = 2.60, 3.05, 2.65
                        pred = "X"
                        conf = 60

                    stage_info = target_m.get("matchset", {}).get("competitionstage", {}).get("competitionstage_type", {}).get("competitionstage_name", "")

                    matches.append({
                        "match_number": ch_id,
                        "channel": ch_id,
                        "event_code": f"{prefix}{round_num:02d}0{ch_id}",
                        "match_id": target_m.get("id"),
                        "stage": stage_info or ("Csoportkör" if arena_key == "v_nations" else "Bajnokság"),
                        "home_team": home_info["name"],
                        "away_team": away_info["name"],
                        "home_form": home_info["form"],
                        "away_form": away_info["form"],
                        "odds_1": odds_1,
                        "odds_x": odds_x,
                        "odds_2": odds_2,
                        "ai_prediction": pred,
                        "ai_confidence": conf,
                        "ai_rationale": f"Élő Sportradar: {home_info['name']} vs {away_info['name']}. Várható érték: {pred} ({conf}% konfidencia)."
                    })

            arena["round_number"] = best_round_num
            
            counts = {"1": history_buf.count("1"), "X": history_buf.count("X"), "2": history_buf.count("2")}
            n_total = len(history_buf) or 1
            observed = [counts["1"], counts["X"], counts["2"]]
            expected = [n_total * 0.45, n_total * 0.25, n_total * 0.30]
            chi2_stat, p_val = stats.chisquare(observed, f_exp=expected)
            
            return {
                "arena_id": arena_key,
                "arena_name": arena["name"],
                "round_number": best_round_num,
                "is_live_sportradar": True,
                "seconds_to_betstop": max(0, min_sec_to_betstop),
                "is_betstop_active": is_betstop_active,
                "matches": matches,
                "recent_buffer": history_buf[-15:],
                "macro_anomaly": {
                    "p_value": round(float(p_val), 4),
                    "is_statistically_significant": bool(p_val < getattr(config, 'RNG_SIGNIFICANCE_ALPHA', 0.05)),
                    "chi2_stat": round(float(chi2_stat), 2),
                    "dominant_wave": "1 (Hazai dominancia)" if counts["1"] > max(counts["X"], counts["2"]) else ("2 (Vendég hullám)" if counts["2"] > counts["X"] else "X (Döntetlen sűrűsödés)")
                },
                "available_arenas": [
                    {"id": "v_football", "name": "⚽ Angol V-Liga (16 Klub • 8 Csatorna)"},
                    {"id": "v_nations", "name": "🌍 Nemzetek Kupája (24 Válogatott • 4 Csatorna)"}
                ]
            }

        round_num = arena["round_number"]
        return {
            "arena_id": arena_key,
            "arena_name": arena["name"],
            "round_number": round_num,
            "is_live_sportradar": False,
            "seconds_to_betstop": 60,
            "is_betstop_active": False,
            "matches": [],
            "recent_buffer": history_buf[-15:],
            "macro_anomaly": {"p_value": 0.5, "is_statistically_significant": False, "chi2_stat": 0.0, "dominant_wave": "Normál szórás"},
            "available_arenas": [
                {"id": "v_football", "name": "⚽ Angol V-Liga (16 Klub • 8 Csatorna)"},
                {"id": "v_nations", "name": "🌍 Nemzetek Kupája (24 Válogatott • 4 Csatorna)"}
            ]
        }

    def analyze_rng_anomalies(self, match: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculates RNG Chi-Square frequency anomalies and streak deviations for virtual / esports matches.
        """
        league_str = (match.get("league") or "").lower()
        arena_key = "v_nations" if ("nemzet" in league_str or "nation" in league_str) else "v_football"
        arena = self.arenas.get(arena_key, self.arenas["v_football"])
        history_buf = arena["buffer"]
        n = len(history_buf)
        if n < 10:
            return {
                "window_size": n,
                "is_anomaly": False,
                "wave_recommendation": "Gyűjtés alatt, normál tartomány.",
                "p_value": 0.5
            }
        
        counts = {"1": history_buf.count("1"), "X": history_buf.count("X"), "2": history_buf.count("2")}
        observed = [counts["1"], counts["X"], counts["2"]]
        expected = [n * 0.45, n * 0.25, n * 0.30]
        try:
            chi2_stat, p_val = stats.chisquare(observed, f_exp=expected)
            chi2_float = float(chi2_stat)
            p_val_float = float(p_val)
        except Exception:
            chi2_float, p_val_float = 0.0, 0.5
            
        last_outcome = history_buf[-1] if history_buf else ""
        streak_len = 0
        for x in reversed(history_buf):
            if x == last_outcome:
                streak_len += 1
            else:
                break
                
        alpha = getattr(config, 'RNG_SIGNIFICANCE_ALPHA', 0.05)
        is_statistically_anomalous = bool(p_val_float < alpha)
        is_anomaly = is_statistically_anomalous or streak_len >= 4
        
        if streak_len >= 4:
            rec_text = f"Szélsőséges hullám-torlódás: {streak_len} egymást követő '{last_outcome}' kimenetel. Mean reversion várható."
        elif is_statistically_anomalous:
            rec_text = f"Gyakorisági anomália (p = {p_val_float:.4f}): szignifikáns eltérés a normál modelltől."
        else:
            rec_text = f"A kimenetel-eloszlás a normál Gauss-véletlen tartományban mozog."
            
        return {
            "window_size": int(n),
            "streak_outcome": last_outcome,
            "streak_length": int(streak_len),
            "chi2_statistic": round(chi2_float, 4),
            "p_value": round(p_val_float, 4),
            "is_anomaly": is_anomaly,
            "trend_type": "MEAN_REVERSION" if streak_len >= 4 else ("SKEWED_DISTRIBUTION" if is_statistically_anomalous else "BALANCED_RANDOM"),
            "wave_recommendation": rec_text
        }

esports_rng_tracker = EsportsRngTracker()

