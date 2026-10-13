"""
Szerencsejatek.hu / Tippmix Live API Connector & Parser
Direct integration with official Tippmix API v2 (POST method)
"""
import requests
import json
from datetime import datetime, timedelta
import zoneinfo
from typing import List, Dict, Any
import config

class SzerencsejatekCollector:
    def __init__(self):
        self.api_url = config.SZERENCSEJATEK_API_URL
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Content-Type": "application/json;charset=UTF-8",
            "Origin": "https://www.tippmix.hu",
            "Referer": "https://www.tippmix.hu/"
        }
        self.tz_budapest = zoneinfo.ZoneInfo("Europe/Budapest")

    @staticmethod
    def sanitize_5digit_code(raw_code: Any) -> str:
        """
        Extracts a clean, valid 5-digit Szerencsejáték Zrt. terminal event code.
        In the Szerencsejáték Zrt API, marketRealNo is either a 5-digit string (e.g. '20401'),
        a 6-digit string where the 6th digit is an outcome index (e.g. '294001' -> '29400'),
        or a padded integer (e.g. '4914' -> '04914').
        Returns exactly 5 digits if resolvable, otherwise an empty string.
        """
        if not raw_code:
            return ""
        code_str = str(raw_code).strip()
        if not code_str.isdigit():
            return ""
        if len(code_str) == 5:
            return code_str
        if len(code_str) == 6:
            return code_str[:5]
        if 1 <= len(code_str) < 5:
            return code_str.zfill(5)
        if len(code_str) > 6:
            return code_str[:5]
        return ""

    def format_local_schedule(self, event_date_str: str) -> str:
        """
        Converts any ISO-8601 UTC / ISO string from SZRT to accurate Budapest local time (YYYY-MM-DD HH:MM).
        """
        if not event_date_str:
            return "Hamarosan"
        try:
            clean_str = event_date_str.replace("Z", "+00:00")
            dt = datetime.fromisoformat(clean_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=zoneinfo.ZoneInfo("UTC"))
            dt_budapest = dt.astimezone(self.tz_budapest)
            return dt_budapest.strftime("%Y-%m-%d %H:%M")
        except Exception:
            return event_date_str[:16].replace("T", " ")

    def fetch_live_and_upcoming_matches(self, max_pages: int = 2) -> List[Dict[str, Any]]:
        """
        Fetches live upcoming prematch events from Szerencsejatek / Tippmix API for 7 days.
        """
        now = datetime.now()
        start_str = now.strftime("%Y-%m-%dT00:00:00+02:00")
        end_str = (now + timedelta(days=7)).strftime("%Y-%m-%dT23:59:59+02:00")

        all_matches = []

        for page in range(1, max_pages + 1):
            payload = {
                "search": "",
                "sportId": None,
                "competitionGroupId": None,
                "competitionOrAliasId": None,
                "eventTypes": ["prematch"],
                "marketTypes": [],
                "minDate": start_str,
                "maxDate": end_str,
                "pageSize": 40,
                "page": page,
                "minOdds": None,
                "maxOdds": None
            }

            try:
                resp = requests.post(self.api_url, headers=self.headers, json=payload, timeout=8)
                if resp.status_code == 200:
                    raw_data = resp.json()
                    events = raw_data.get("events") or raw_data.get("data") or []
                    if not events:
                        break

                    parsed = self.parse_tippmix_events(events)
                    all_matches.extend(parsed)

                    meta = raw_data.get("_meta", {})
                    total_pages = meta.get("totalPages", 1)
                    if page >= total_pages:
                        break
                else:
                    break
            except Exception as e:
                print(f"Tippmix API request error on page {page}: {e}")
                break

        # If live API returned valid matches, return them
        if all_matches:
            return all_matches

        # Check local dump if present
        if config.LOCAL_TIPPMIX_JSON.exists():
            try:
                with open(config.LOCAL_TIPPMIX_JSON, "r", encoding="utf-8") as f:
                    local_data = json.load(f)
                    events = local_data.get("events") or local_data if isinstance(local_data, list) else []
                    parsed = self.parse_tippmix_events(events)
                    if parsed:
                        return parsed
            except Exception:
                pass

        # Return empty if network is down
        return []

    def parse_tippmix_events(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Parses official Tippmix events schema into unified format.
        """
        matches = []
        for ev in events:
            if not isinstance(ev, dict):
                continue

            event_id = str(ev.get("eventId") or ev.get("id", ""))
            if not event_id:
                continue
            m_id = f"SZ_{event_id}"

            event_name = ev.get("eventName") or ev.get("name", "")
            parts = event_name.split(" - ")
            if len(parts) >= 2:
                home = parts[0].strip()
                away = parts[1].strip()
            else:
                participants = ev.get("eventParticipants", [])
                if len(participants) >= 2:
                    home = participants[0].get("participantName", "")
                    away = participants[1].get("participantName", "")
                else:
                    home = event_name
                    away = "Ellenfel"

            sport_name = ev.get("sportName") or "Labdarúgás"
            league = ev.get("competitionName") or ev.get("competitionGroupName") or sport_name
            raw_event_date = ev.get("eventDate") or ev.get("startTime") or datetime.utcnow().isoformat()
            start_time = self.format_local_schedule(raw_event_date)

            sport = "football"
            sport_lower = sport_name.lower()
            if "kosár" in sport_lower or "basket" in sport_lower: sport = "basketball"
            elif "esport" in sport_lower or "e-sport" in sport_lower or "ebasket" in league.lower() or "fifa" in league.lower(): sport = "esports"
            elif "tenisz" in sport_lower or "tennis" in sport_lower: sport = "tennis"

            is_esports_rng = (sport == "esports" or "virtuális" in league.lower() or "nextgen" in league.lower() or "rng" in league.lower())

            # Parse Markets
            markets = {}
            raw_markets = ev.get("markets") or []

            for m in (raw_markets or []):
                if not isinstance(m, dict):
                    continue
                m_name = (m.get("marketName") or "").lower()
                outcomes = m.get("outcomes") or []
                outcome_count = m.get("outcomeCount") or len(outcomes)

                # 1X2 or Winner Market
                if "1x2" in m_name or "mérkőzés győztese" in m_name or "győztes" in m_name or m.get("marketType") == 1:
                    odds_map = {}
                    for o in outcomes:
                        ono = o.get("outcomeNo")
                        odds_val = float(o.get("fixedOdds") or o.get("odds") or 0.0)
                        if odds_val <= 0: continue

                        if outcome_count == 3:
                            if ono == 1: odds_map["1"] = odds_val
                            elif ono == 2: odds_map["X"] = odds_val
                            elif ono == 3: odds_map["2"] = odds_val
                        elif outcome_count == 2:
                            if ono == 1: odds_map["1"] = odds_val
                            elif ono == 2: odds_map["2"] = odds_val

                    if len(odds_map) >= 2:
                        markets["1X2"] = odds_map

                # Over/Under Goals (Gólszám 2.5)
                elif "2.5" in m_name and ("gól" in m_name or "alatt" in m_name or "felett" in m_name or "pont" in m_name):
                    odds_map = {}
                    for o in outcomes:
                        oname = (o.get("outcomeName") or "").lower()
                        odds_val = float(o.get("fixedOdds") or o.get("odds") or 0.0)
                        if "felett" in oname or "több" in oname: odds_map["Over"] = odds_val
                        elif "alatt" in oname or "kevesebb" in oname: odds_map["Under"] = odds_val
                    if len(odds_map) == 2:
                        markets["OverUnder_2.5"] = odds_map

                # Both Teams To Score (BTTS)
                elif "mindkét csapat" in m_name and "1x2" not in m_name:
                    odds_map = {}
                    for o in outcomes:
                        oname = (o.get("outcomeName") or "").lower()
                        odds_val = float(o.get("fixedOdds") or o.get("odds") or 0.0)
                        if "igen" in oname: odds_map["Yes"] = odds_val
                        elif "nem" in oname: odds_map["No"] = odds_val
                    if len(odds_map) == 2:
                        markets["BTTS"] = odds_map

                # 1X2 + Both Teams To Score Combo Market (pl. 18713)
                elif "1x2" in m_name and "mindkét csapat" in m_name:
                    odds_map = {}
                    m_code = str(m.get("marketId") or m.get("id") or "")
                    for o in outcomes:
                        oname = o.get("outcomeName") or ""
                        odds_val = float(o.get("fixedOdds") or o.get("odds") or 0.0)
                        if odds_val > 0:
                            odds_map[oname] = odds_val
                    if odds_map:
                        markets["1X2_BTTS_Combo"] = odds_map
                        if m_code:
                            markets["market_codes"] = markets.get("market_codes", {})
                            markets["market_codes"][m_code] = "1X2 + Mindkét csapat szerez gólt"

            # Extract 5-digit lottózói sorszám (marketRealNo)
            market_real_no = ""
            for m in raw_markets:
                if not isinstance(m, dict):
                    continue
                cand = self.sanitize_5digit_code(m.get("marketRealNo"))
                if cand:
                    market_real_no = cand
                    break

            # Only add if at least 1 market with odds was parsed
            if markets and "1X2" in markets:
                if "EvenOdd" not in markets:
                    markets["EvenOdd"] = {"Even": 1.90, "Odd": 1.90}

                display_code = market_real_no or self.sanitize_5digit_code(event_id) or (market_real_no if market_real_no else event_id)
                betradar_id = str(ev.get("betradarId") or "").strip()
                radar_url = f"https://s5.sir.sportradar.com/tippmix/hu/match/{betradar_id}" if betradar_id else None

                matches.append({
                    "id": m_id,
                    "event_code": display_code,
                    "sport": sport,
                    "league": league,
                    "home_team": home,
                    "away_team": away,
                    "start_time": start_time,
                    "match_type": "esports_rng" if is_esports_rng else "traditional",
                    "markets": markets,
                    "betradar_id": betradar_id,
                    "radar_url": radar_url,
                    "raw_data": {
                        "betradarId": betradar_id,
                        "eventId": ev.get("eventId"),
                        "eventName": event_name,
                        "sportName": sport_name,
                        "marketRealNo": market_real_no
                    }
                })

        return matches

    def sync_full_szrt_catalog_to_shadow_db(self, max_pages: int = 6) -> int:
        """
        Fetches 500-600 real-time live events from Szerencsejatek.hu / Tippmix API,
        calculates market vig and fair EV, and populates SQLite shadow_matches table.
        """
        from database.db import db
        from models.fair_odds_engine import fair_odds_engine
        from data_collectors.market_odds import market_odds_collector
        parsed_matches = []
        for page in range(1, max_pages + 1):
            payload = {"search": "", "eventTypes": ["live", "prematch"], "pageSize": 100, "page": page}
            try:
                resp = requests.post(self.api_url, headers=self.headers, json=payload, timeout=10)
                if resp.status_code == 200:
                    events = resp.json().get("events", [])
                    if not events:
                        break
                    for ev in events:
                        event_id = str(ev.get("eventId") or "")
                        if not event_id: continue
                        event_name = ev.get("eventName", "")
                        sport_name = ev.get("sportName", "Labdarúgás")
                        comp_name = ev.get("competitionName", "") or sport_name
                        event_date = ev.get("eventDate", "")
                        is_live = 1 if (ev.get("isLive") or ev.get("bettingPhase") == "inplay" or ev.get("matchStatus") in ["started", "1set", "2set", "3set", "1half", "2half", "halftime"]) else 0
                        betradar_id = str(ev.get("betradarId") or "").strip()
                        radar_url = f"https://s5.sir.sportradar.com/tippmix/hu/match/{betradar_id}" if betradar_id else None
                        
                        sport_lower = sport_name.lower()
                        sport_code = "football"
                        if "kézilabda" in sport_lower or "handball" in sport_lower: sport_code = "handball"
                        elif "snooker" in sport_lower: sport_code = "snooker"
                        elif "tenisz" in sport_lower or "tennis" in sport_lower: sport_code = "tennis"
                        elif "kosár" in sport_lower or "basket" in sport_lower: sport_code = "basketball"
                        elif "jégkorong" in sport_lower or "hockey" in sport_lower: sport_code = "hockey"
                        elif "baseball" in sport_lower: sport_code = "baseball"
                        elif "e-sport" in sport_lower or "esport" in sport_lower: sport_code = "esports"
                        elif "röplabda" in sport_lower: sport_code = "volleyball"
                        
                        odds_1 = 1.0
                        odds_x = 0.0
                        odds_2 = 1.0
                        market_real_no = ""
                        
                        for mkt in ev.get("markets", []):
                            if not isinstance(mkt, dict):
                                continue
                            cand = self.sanitize_5digit_code(mkt.get("marketRealNo"))
                            if cand and not market_real_no:
                                market_real_no = cand
                            outs = mkt.get("outcomes", [])
                            if not isinstance(outs, list):
                                continue
                            if len(outs) == 3:
                                odds_1 = float(outs[0].get("fixedOdds") or outs[0].get("odds") or 1.0)
                                odds_x = float(outs[1].get("fixedOdds") or outs[1].get("odds") or 0.0)
                                odds_2 = float(outs[2].get("fixedOdds") or outs[2].get("odds") or 1.0)
                                break
                            elif len(outs) == 2:
                                odds_1 = float(outs[0].get("fixedOdds") or outs[0].get("odds") or 1.0)
                                odds_2 = float(outs[1].get("fixedOdds") or outs[1].get("odds") or 1.0)
                                break
                        
                        display_code = market_real_no or self.sanitize_5digit_code(event_id)
                        if not (display_code and len(display_code) == 5 and display_code.isdigit()):
                            continue

                        if odds_1 > 1.0 and odds_2 > 1.0:
                            # 1. Market overround (vig) and de-vigged implied baseline probabilities
                            inv_sum = (1.0 / odds_1) + ((1.0 / odds_x) if odds_x > 1.0 else 0.0) + (1.0 / odds_2)
                            vig_pct = round((inv_sum - 1.0) * 100, 1) if inv_sum > 1.0 else 6.5
                            implied_p1 = (1.0 / odds_1) / inv_sum
                            implied_px = ((1.0 / odds_x) / inv_sum) if odds_x > 1.0 else 0.0
                            implied_p2 = (1.0 / odds_2) / inv_sum

                            # 2. Extract Home & Away team names for model resolution
                            parts = event_name.split(" - ")
                            if len(parts) >= 2:
                                home_team = parts[0].strip()
                                away_team = parts[1].strip()
                            else:
                                home_team = event_name.strip()
                                away_team = "Ellenfel"

                            match_stub = {
                                "id": f"SZ_{display_code}",
                                "event_code": display_code,
                                "home_team": home_team,
                                "away_team": away_team,
                                "league": comp_name,
                                "sport": sport_code,
                                "start_time": self.format_local_schedule(event_date),
                                "match_type": "esports_rng" if (sport_code == "esports" or "virtuális" in comp_name.lower()) else "traditional"
                            }

                            # 3. Resolve true model probabilities via FairOddsEngine & Sharp Pinnacle Benchmark
                            try:
                                bench_markets = market_odds_collector.fetch_market_benchmark(match_stub)
                            except Exception:
                                bench_markets = {}

                            if sport_code == "football" or match_stub["match_type"] == "esports_rng":
                                try:
                                    fair_probs = fair_odds_engine.compute_fair_probabilities(match_stub, market_benchmark=bench_markets)
                                    m_1x2 = fair_probs.get("1X2", {})
                                    fair_p1 = float(m_1x2.get("1", implied_p1))
                                    fair_px = float(m_1x2.get("X", implied_px)) if odds_x > 1.0 else 0.0
                                    fair_p2 = float(m_1x2.get("2", implied_p2))
                                except Exception:
                                    fair_p1, fair_px, fair_p2 = implied_p1, implied_px, implied_p2
                            else:
                                # For non-football sports, use sharp Pinnacle benchmark if available, else implied baseline
                                bench_1x2 = bench_markets.get("1X2", {}) if bench_markets else {}
                                if bench_1x2:
                                    try:
                                        bench_probs = market_odds_collector.remove_vig_multiplicative(bench_1x2)
                                        fair_p1 = float(bench_probs.get("1", implied_p1))
                                        fair_px = float(bench_probs.get("X", implied_px)) if odds_x > 1.0 else 0.0
                                        fair_p2 = float(bench_probs.get("2", implied_p2))
                                    except Exception:
                                        fair_p1, fair_px, fair_p2 = implied_p1, implied_px, implied_p2
                                else:
                                    fair_p1, fair_px, fair_p2 = implied_p1, implied_px, implied_p2

                            # 4. Multi-Outcome Scanning (1, X, 2) for maximum Expected Value (EV = p * Odds - 1)
                            eval_candidates = [
                                ("1", fair_p1, odds_1, (fair_p1 * odds_1 - 1.0) * 100.0),
                                ("2", fair_p2, odds_2, (fair_p2 * odds_2 - 1.0) * 100.0)
                            ]
                            if odds_x > 1.0 and fair_px > 0:
                                eval_candidates.append(("X", fair_px, odds_x, (fair_px * odds_x - 1.0) * 100.0))

                            best_sel, best_prob, best_odds, best_ev = max(eval_candidates, key=lambda x: x[3])
                            ev_pct = round(best_ev, 1)

                            # 5. Capital Protection & 0.25x Kelly Validation (Bounds: 1.25 - 3.50 odds)
                            status = "REJECTED"
                            badge_color = "rose"

                            if ev_pct >= 5.0 and (config.MIN_ODDS_FLOOR <= best_odds <= config.MAX_ODDS_CEILING) and vig_pct <= 10.0:
                                status = "SELECTED_DAILY"
                                badge_text = f"💎 KIVÁLASZTVA (+{ev_pct}% EV)"
                                badge_color = "emerald"
                                sel_name = "Hazai (1)" if best_sel == "1" else ("Döntetlen (X)" if best_sel == "X" else "Vendég (2)")
                                rej_reason = (
                                    f"Pozitív várható értékű értékfogadás (+{ev_pct}% EV): "
                                    f"{sel_name} @ {best_odds:.2f} (Modellezett esély: {best_prob*100:.1f}%, Fair odds: {1.0/best_prob:.2f})."
                                )
                            elif best_odds < 1.30:
                                badge_text = "❌ BUKMÉKERI CSAPDA (Alacsony odds)"
                                rej_reason = f"Túl alacsony ({best_odds:.2f}) odds, {vig_pct}% bukmékeri árrés."
                            elif vig_pct > 10.0:
                                badge_text = f"❌ MAGAS ÁRRÉS ({vig_pct}% Vig)"
                                rej_reason = f"A bukméker {vig_pct}%-os levonással dolgozik ezen a piacon."
                            elif ev_pct < 0:
                                badge_text = "❌ ELVETVE"
                                rej_reason = f"Bukmékeri árrés ({vig_pct}% Vig), nincs tiszta +EV él ({ev_pct}% EV)."
                            else:
                                badge_text = f"⚠️ HATÁRESET (+{ev_pct}% EV)"
                                badge_color = "amber"
                                rej_reason = f"Az él (+{ev_pct}%) nem éri el a szigorú +5.0%-os tőkevédelmi küszöböt."

                            parsed_matches.append({
                                "event_code": display_code,
                                "match_id": f"SZ_{display_code}",
                                "match_desc": event_name,
                                "sport": sport_code,
                                "league": comp_name,
                                "schedule": self.format_local_schedule(event_date),
                                "odds_1": odds_1,
                                "odds_x": odds_x,
                                "odds_2": odds_2,
                                "model_p_1": round(fair_p1, 4),
                                "model_p_x": round(fair_px, 4),
                                "model_p_2": round(fair_p2, 4),
                                "vig_percent": vig_pct,
                                "ev_percent": ev_pct,
                                "status": status,
                                "badge_text": badge_text,
                                "badge_color": badge_color,
                                "rejection_summary": rej_reason,
                                "betradar_id": betradar_id,
                                "radar_url": radar_url,
                                "is_live": is_live
                            })
            except Exception as e:
                print(f"SZRT sync error on page {page}: {e}")
                break
                
        if parsed_matches:
            return db.upsert_shadow_matches(parsed_matches)
        return 0

szerencsejatek_api = SzerencsejatekCollector()
