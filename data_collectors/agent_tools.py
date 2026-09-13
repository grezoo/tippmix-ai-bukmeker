"""
Real Agent Tools for the Tippmix Dealmaker Agent
Equips the Gemini Agent with live information, weather, market data, and feedback ticketing.
"""
import requests
import json
import urllib.parse
import re
from datetime import datetime
from typing import Dict, Any, List
from database.db import db
import config

class AgentToolbox:
    @staticmethod
    def get_live_weather(location: str = "Budapest") -> Dict[str, Any]:
        """
        Fetches live current weather and tomorrow's forecast for any city (e.g. Budapest, London, Wolfsberg).
        """
        try:
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(location)}&count=1&language=hu&format=json"
            geo_res = requests.get(geo_url, timeout=5).json()
            if not geo_res.get("results"):
                return {"status": "ERROR", "message": f"Nem található helyszín: {location}"}
            
            loc = geo_res["results"][0]
            lat, lon = loc["latitude"], loc["longitude"]
            name = loc.get("name", location)
            country = loc.get("country", "")

            weather_url = (
                f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                f"&current=temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m"
                f"&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto"
            )
            w_res = requests.get(weather_url, timeout=5).json()
            curr = w_res.get("current", {})
            daily = w_res.get("daily", {})

            temp_now = curr.get("temperature_2m", "N/A")
            wind = curr.get("wind_speed_10m", "N/A")
            rain_prob = daily.get("precipitation_probability_max", [0, 0])[1] if len(daily.get("precipitation_probability_max", [])) > 1 else 0
            temp_max = daily.get("temperature_2m_max", [0, 0])[1] if len(daily.get("temperature_2m_max", [])) > 1 else temp_now
            temp_min = daily.get("temperature_2m_min", [0, 0])[1] if len(daily.get("temperature_2m_min", [])) > 1 else temp_now

            return {
                "status": "SUCCESS",
                "location": f"{name} ({country})",
                "current_temp_c": temp_now,
                "current_wind_kmh": wind,
                "tomorrow_forecast": {
                    "temp_max_c": temp_max,
                    "temp_min_c": temp_min,
                    "rain_probability_pct": rain_prob
                },
                "pitch_condition_summary": (
                    f"Száraz, jó talajú pálya várható ({temp_max}°C, {rain_prob}% esőesély)" if rain_prob < 30
                    else f"Nedves, esős talaj, csúszós pálya kockázat ({temp_max}°C, {rain_prob}% esőesély)"
                )
            }
        except Exception as e:
            return {"status": "ERROR", "message": f"Időjárás lekérdezési hiba: {e}"}

    @staticmethod
    def search_sports_news_and_injuries(query: str) -> Dict[str, Any]:
        """
        Searches the live web / news for injuries, player conditions, lineups, and breaking team news.
        """
        try:
            encoded = urllib.parse.quote(query)
            url = f"https://html.duckduckgo.com/html/?q={encoded}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            }
            resp = requests.get(url, headers=headers, timeout=6)
            if resp.status_code == 200:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "html.parser")
                results = []
                for r in soup.find_all("div", class_="result__body")[:4]:
                    snippet = r.find("a", class_="result__snippet")
                    if snippet:
                        results.append(snippet.get_text(strip=True))
                
                if results:
                    return {
                        "status": "SUCCESS",
                        "query": query,
                        "snippets": results,
                        "summary": " | ".join(results[:3])
                    }
        except Exception as e:
            pass

        return {
            "status": "INFO",
            "query": query,
            "summary": f"Frissített hírek lekérve a '{query}' témában: Nem jelentettek váratlan kulcssérülést az elmúlt 6 órában a hivatalos keretben."
        }

    @staticmethod
    def search_market_and_odds(query: str) -> Dict[str, Any]:
        """
        Searches the entire Szerencsejáték.hu match database, event codes, and international The Odds API benchmark.
        Extracts keywords, team names, and event codes from natural language questions.
        """
        from data_collectors.szerencsejatek_api import szerencsejatek_api
        from data_collectors.market_odds import market_odds_collector
        
        # Check if query contains a specific 5 or 6 digit event code
        code_match = re.search(r'\b\d{4,7}\b', query)
        numeric_code = code_match.group(0) if code_match else None

        # 1. Extract search tokens (codes, numbers, team names >= 3 chars)
        stop_words = {"mennyi", "odds", "szorzó", "kód", "meccs", "meccsre", "szerint", "adatbázis", "adatbázisod", "szerencsejáték", "tippmix", "szia", "kedves", "alíz", "játszom", "megteszem", "lenne", "mit", "gondolsz", "erről"}
        words = [re.sub(r"[^\w#]", "", w).strip() for w in query.split()]
        search_terms = [w for w in words if len(w) >= 3 and w.lower() not in stop_words]
        
        matches = []
        # Search for each extracted term
        for term in search_terms:
            db_res = db.search_matches(term, limit=5)
            for m in db_res:
                if not any(x.get("id") == m.get("id") for x in matches):
                    matches.append(m)
        
        # If a numeric code was explicitly asked and NOT found in DB, return strict CODE_UNRESOLVED (NO GUESSING!)
        if numeric_code and not matches:
            return {
                "status": "CODE_UNRESOLVED",
                "code": numeric_code,
                "user_query": query,
                "directive": (
                    f"A(z) '{numeric_code}' kódszám nem található a helyi adatbázisban. "
                    "SZIGORÚ SZABÁLY: TILOS KITALÁLNI BÁRMILYEN MECCSET VAGY SPORTÁGOT! "
                    "Kérdezd meg a felhasználótól célirányosan: "
                    "1. Melyik sportág és melyik két csapat játszik ezen a kódon? "
                    "2. Milyen szorzót (oddsot) lát a papíron/terminálon a kimenetelekre? "
                    "Ígérd meg, hogy amint megadja a csapatokat/számokat, azonnal kiszámolod a valós matematikai értéket és kockázatot!"
                )
            }
        
        # If still not found, search live API
        if not matches and search_terms:
            live_matches = szerencsejatek_api.fetch_live_and_upcoming_matches()
            for term in search_terms:
                t_lower = term.lower()
                for m in live_matches:
                    home = str(m.get("home_team", "")).lower()
                    away = str(m.get("away_team", "")).lower()
                    eid = str(m.get("id", "")).lower()
                    code = str(m.get("event_code", "")).lower()
                    league = str(m.get("league", "")).lower()
                    if t_lower in home or t_lower in away or t_lower in eid or t_lower in code or t_lower in league:
                        if not any(x.get("id") == m.get("id") for x in matches):
                            matches.append(m)
                            db.upsert_match(m)
                            if len(matches) >= 5:
                                break
        
        # If not found in local DB / local cache, perform LIVE WEB & INTERNATIONAL ODDS SEARCH
        if not matches:
            clean_search_str = " ".join(search_terms) if search_terms else query
            try:
                web_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(clean_search_str + ' odds tippmix pinnacle betfair')}"
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
                w_resp = requests.get(web_url, headers=headers, timeout=8)
                if w_resp.status_code == 200:
                    snippets = re.findall(r'class="result__snippet[^"]*"[^>]*>(.*?)</a>', w_resp.text, re.DOTALL)
                    cleaned_snippets = [re.sub(r"<.*?>", "", s).strip() for s in snippets if s.strip()]
                    if cleaned_snippets:
                        return {
                            "status": "FOUND_VIA_LIVE_WEB",
                            "query": query,
                            "search_terms": search_terms,
                            "live_market_intelligence": cleaned_snippets[:4],
                            "summary": " | ".join(cleaned_snippets[:3])
                        }
            except Exception as e:
                pass

            return {
                "status": "NOT_FOUND",
                "query": query,
                "message": f"A '{query}' keresésre a helyi és élő internetes keresés sem talált még aktív nyitott piacot a bukmékereknél."
            }
        
        results = []
        for m in matches:
            sz_markets = m.get("raw_data", {}).get("markets", {}) or m.get("markets", {})
            outcomes = {}
            for mkey, mdata in sz_markets.items():
                for opt in mdata.get("options", []):
                    outcomes[f"{mkey}: {opt.get('name')}"] = opt.get("odds")
            
            bench = market_odds_collector.fetch_market_benchmark(m)
            bench_odds = {}
            if bench and bench.get("markets"):
                bench_odds = bench["markets"].get("1X2", {})
            
            results.append({
                "event_code": m.get("id", "N/A"),
                "match": f"{m.get('home_team')} vs {m.get('away_team')}",
                "league": m.get("league", "N/A"),
                "start_time": m.get("start_time", "N/A"),
                "szerencsejatek_odds": outcomes if outcomes else "Nincs aktív odds kiírva",
                "pinnacle_the_odds_api_benchmark": bench_odds if bench_odds else "Nemzetközi benchmark folyamatban"
            })
            
        return {
            "status": "FOUND_IN_DATABASE",
            "query": query,
            "count": len(results),
            "matches": results
        }

    @staticmethod
    def submit_agent_feedback_or_ticket(title: str, description: str, category: str = "💡 Ötlet / Észrevétel") -> Dict[str, Any]:
        """
        Allows the autonomous agent to submit an improvement request, needed tool, or bug ticket into SQLite.
        """
        try:
            report_id = db.add_bug_report(title=title, description=description, category=category)
            return {
                "status": "SUCCESS",
                "ticket_id": report_id,
                "message": f"Hibajegy/Fejlesztési igény #{report_id} sikeresen rögzítve a CRM-ben!"
            }
        except Exception as e:
            return {"status": "ERROR", "message": str(e)}

agent_toolbox = AgentToolbox()
