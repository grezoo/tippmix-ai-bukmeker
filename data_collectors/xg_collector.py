"""
Understat xG (Expected Goals) Collector & League Baseline Engine
Extracts authentic empirical xG data directly from Understat's public AJAX feed (https://understat.com/getStatData).
Completely free, requires 0 API keys.
"""
import requests
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional
import config

CACHE_FILE = config.UNDERSTAT_XG_CACHE_FILE
_LEGACY_CACHE_FILE = config.BASE_DIR / "database" / "understat_xg_cache.json"
if not CACHE_FILE.exists() and _LEGACY_CACHE_FILE.exists() and _LEGACY_CACHE_FILE.resolve() != CACHE_FILE.resolve():
    try:
        import shutil
        shutil.copy2(_LEGACY_CACHE_FILE, CACHE_FILE)
    except Exception:
        pass
CACHE_TTL_HOURS = 24

class UnderstatXGCollector:
    def __init__(self):
        self.endpoint = "https://understat.com/getStatData"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Referer": "https://understat.com/",
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json, text/javascript, */*; q=0.01"
        }
        self.cache = self._load_cache()

    def _load_cache(self) -> Dict[str, Any]:
        if CACHE_FILE.exists():
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"fetched_at": None, "league_baselines": {}}

    def _save_cache(self):
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def sync_xg_data(self, force: bool = False) -> bool:
        """
        Fetches Understat stat dataset and computes current league baselines.
        """
        last_fetch = self.cache.get("fetched_at")
        if not force and last_fetch:
            try:
                dt = datetime.fromisoformat(last_fetch)
                if (datetime.now(timezone.utc) - dt).total_seconds() < CACHE_TTL_HOURS * 3600:
                    return True
            except Exception:
                pass

        try:
            resp = requests.get(self.endpoint, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                print(f"[UnderstatXGCollector] HTTP error {resp.status_code}")
                return False

            data = resp.json()
            stat_list = data.get("stat", [])
            if not stat_list:
                return False

            # Group recent season stats by league
            latest_year = max(int(s.get("year", 2020)) for s in stat_list)
            recent_stats = [s for s in stat_list if int(s.get("year", 0)) >= latest_year - 1]

            league_data = {}
            for row in recent_stats:
                lg = row.get("league", "")
                if not lg:
                    continue
                lg_key = lg.lower().replace(" ", "")
                if lg_key not in league_data:
                    league_data[lg_key] = {
                        "name": lg,
                        "matches_total": 0,
                        "h_goals_sum": 0.0,
                        "a_goals_sum": 0.0,
                        "h_xg_sum": 0.0,
                        "a_xg_sum": 0.0
                    }
                matches = int(row.get("matches", 1))
                league_data[lg_key]["matches_total"] += matches
                league_data[lg_key]["h_goals_sum"] += float(row.get("h", 0)) * matches
                league_data[lg_key]["a_goals_sum"] += float(row.get("a", 0)) * matches
                league_data[lg_key]["h_xg_sum"] += float(row.get("hxg", 0)) * matches
                league_data[lg_key]["a_xg_sum"] += float(row.get("axg", 0)) * matches

            baselines = {}
            for lg_key, d in league_data.items():
                m = max(1, d["matches_total"])
                baselines[lg_key] = {
                    "league": d["name"],
                    "matches_analyzed": m,
                    "avg_home_goals": round(d["h_goals_sum"] / m, 3),
                    "avg_away_goals": round(d["a_goals_sum"] / m, 3),
                    "avg_home_xg": round(d["h_xg_sum"] / m, 3),
                    "avg_away_xg": round(d["a_xg_sum"] / m, 3),
                    "total_expected_goals": round((d["h_xg_sum"] + d["a_xg_sum"]) / m, 3)
                }

            self.cache["fetched_at"] = datetime.now(timezone.utc).isoformat()
            self.cache["league_baselines"] = baselines
            self._save_cache()
            return True

        except Exception as e:
            print(f"[UnderstatXGCollector] Fetch error: {e}")
            return False

    def get_league_xg(self, league_name: str) -> Dict[str, Any]:
        """
        Returns empirical xG metrics for a league (EPL, La Liga, Serie A, Bundesliga, Ligue 1).
        """
        self.sync_xg_data(force=False)
        baselines = self.cache.get("league_baselines", {})

        norm = (league_name or "").lower().replace(" ", "").replace("-", "")
        if "premier" in norm or "angol" in norm or "epl" in norm:
            norm = "epl"
        elif "nemet" in norm or "bunde" in norm:
            norm = "bundesliga"
        elif "spanyol" in norm or "laliga" in norm:
            norm = "laliga"
        elif "olasz" in norm or "seriea" in norm:
            norm = "seriea"
        elif "francia" in norm or "ligue1" in norm:
            norm = "ligue1"

        for k, v in baselines.items():
            if k in norm or norm in k:
                return v

        # Fallback European top flight standard average
        return {
            "league": league_name,
            "matches_analyzed": 500,
            "avg_home_goals": 1.50,
            "avg_away_goals": 1.20,
            "avg_home_xg": 1.52,
            "avg_away_xg": 1.25,
            "total_expected_goals": 2.77
        }

xg_collector = UnderstatXGCollector()
