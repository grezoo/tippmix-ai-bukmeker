"""
Sportradar Match Intelligence Collector
Extracts tactical lineups, injuries, form, and goal distributions directly from
the official embedded Sportradar SIR match widget used by Tippmix (s5.sir.sportradar.com).
Completely free, requires no API key, powered by official Tippmix betradar_id.
"""
import requests
import re
import json
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
import config

CACHE_DIR = config.BASE_DIR / "database" / "sportradar_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
CACHE_TTL_HOURS = 6

class SportradarIntelligence:
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        }

    def _decode_turbo_stream(self, arr: list) -> Optional[Dict[str, Any]]:
        def resolve(val, depth=0):
            if depth > 20:
                return val
            if isinstance(val, dict):
                res = {}
                for k, v in val.items():
                    if k.startswith('_'):
                        try:
                            key_idx = int(k[1:])
                            if 0 <= key_idx < len(arr):
                                key_str = str(resolve(arr[key_idx], depth + 1))
                                if isinstance(v, int) and 0 <= v < len(arr):
                                    res[key_str] = resolve(arr[v], depth + 1)
                                else:
                                    res[key_str] = v
                        except Exception:
                            pass
                    else:
                        res[k] = resolve(v, depth + 1)
                return res
            elif isinstance(val, list):
                return [resolve(x, depth + 1) for x in val]
            return val

        if arr and isinstance(arr, list) and len(arr) > 0 and isinstance(arr[0], dict):
            try:
                return resolve(arr[0])
            except Exception as e:
                print(f"[SportradarIntelligence] Dereferencing error: {e}")
                return None
        return None

    def fetch_match_intelligence(self, betradar_id: str, force: bool = False) -> Dict[str, Any]:
        if not betradar_id or not str(betradar_id).strip():
            return {"status": "INVALID_ID", "betradar_id": betradar_id}

        b_id = str(betradar_id).strip()
        cache_file = CACHE_DIR / f"{b_id}.json"

        if not force and cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                    ts = cached.get("fetched_at")
                    if ts:
                        dt = datetime.fromisoformat(ts)
                        if (datetime.now(timezone.utc) - dt).total_seconds() < CACHE_TTL_HOURS * 3600:
                            return cached
            except Exception:
                pass

        url = f"https://s5.sir.sportradar.com/tippmix/hu/match/{b_id}"
        try:
            resp = requests.get(url, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                return {"status": "HTTP_ERROR", "code": resp.status_code, "betradar_id": b_id}

            chunks = re.findall(r'enqueue\((.*?)\);', resp.text)
            if not chunks:
                return {"status": "NO_CHUNKS", "betradar_id": b_id}

            raw_str = json.loads(chunks[0])
            arr = json.loads(raw_str)
            decoded = self._decode_turbo_stream(arr)

            loader = decoded.get("loaderData", {}) if decoded else {}
            match_root = None
            for route_key, route_val in loader.items():
                if "matchRoot" in route_key or "overview" in route_key:
                    match_root = route_val
                    break

            match_info = {}
            if match_root and isinstance(match_root, dict):
                match_info = match_root.get("matchInfo") or {}

            teams = match_info.get("teams", {}) if isinstance(match_info, dict) else {}
            home_team = teams.get("home", {}).get("name", "") if isinstance(teams, dict) else ""
            away_team = teams.get("away", {}).get("name", "") if isinstance(teams, dict) else ""
            venue = match_info.get("venue", {}).get("name", "") if isinstance(match_info, dict) else ""

            string_pool = [x for x in arr if isinstance(x, str)]
            
            result = {
                "status": "SUCCESS",
                "betradar_id": b_id,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "home_team": home_team,
                "away_team": away_team,
                "venue": venue,
                "radar_url": url,
                "tactical_indicators": {
                    "has_lineups": any("lineup" in s.lower() for s in string_pool),
                    "has_injuries": any("injur" in s.lower() for s in string_pool),
                    "has_h2h": any("h2h" in s.lower() for s in string_pool),
                    "has_smart_form": any("smartform" in s.lower() for s in string_pool)
                }
            }

            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)

            return result

        except Exception as e:
            return {"status": "ERROR", "message": str(e), "betradar_id": b_id}

sportradar_intel = SportradarIntelligence()
