"""
International Market Odds Collector, Vig-Removal Engine, Quota-Safe The Odds API & Pinnacle Benchmark
"""
import math
import requests
import json
import unicodedata
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
import config
from data_collectors.sport_synonyms import normalize_sport_name, match_sports

CACHE_FILE = config.BASE_DIR / "database" / "the_odds_api_cache.json"
CACHE_TTL_HOURS = 4  # Strict 4-hour cache to protect free tier quota (500 req/month)

class MarketOddsCollector:
    def __init__(self):
        self.api_keys: List[str] = config.ODDS_API_KEYS
        self.current_key_idx: int = 0
        self.cache: Dict[str, Any] = self._load_cache()

    @property
    def api_key(self) -> str:
        if not self.api_keys:
            return ""
        return self.api_keys[self.current_key_idx % len(self.api_keys)]

    def rotate_key(self) -> str:
        if len(self.api_keys) <= 1:
            return self.api_key
        self.current_key_idx = (self.current_key_idx + 1) % len(self.api_keys)
        new_key = self.api_key
        print(f"[MarketOddsCollector] Rotated to Odds API key #{self.current_key_idx + 1}/{len(self.api_keys)}: ...{new_key[-4:] if len(new_key)>=4 else ''}")
        return new_key

    def get_quota_status(self) -> Dict[str, Any]:
        return {
            "total_keys": len(self.api_keys),
            "active_key_index": (self.current_key_idx % len(self.api_keys)) + 1 if self.api_keys else 0,
            "quota_remaining": self.cache.get("quota_remaining"),
            "call_count": self.cache.get("call_count", 0),
            "last_fetched": self.cache.get("last_fetched"),
            "cached_matches_count": len(self.cache.get("sports_odds", []))
        }

    def _load_cache(self) -> Dict[str, Any]:
        if CACHE_FILE.exists():
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"last_fetched": None, "sports_odds": {}, "call_count": 0, "quota_remaining": None}

    def _save_cache(self):
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def normalize_team_name(self, name: str) -> str:
        """
        Strips Hungarian accents, removes club prefixes/suffixes (FC, TC, SC, SK, FK, etc.),
        and resolves Hungarian-English alias discrepancies.
        """
        if not name:
            return ""
        # 1. Strip accents
        nfkd = unicodedata.normalize('NFKD', str(name))
        s = ''.join([c for c in nfkd if not unicodedata.combining(c)]).lower()
        # 2. Remove common club suffixes / prefixes
        s = re.sub(r'\b(fc|tc|sc|cf|ac|fk|sk|bk|vsk|afc|bsc|ff|united|city|town)\b', '', s)
        # 3. Hungarian -> International Aliases
        aliases = {
            'ferencvarosi': 'ferencvaros',
            'ujpest': 'ujpest',
            'debreceni': 'debrecen',
            'fehervar': 'fehervar',
            'bayern munchen': 'bayern munich',
            'paris saint-germain': 'paris sg',
            'psg': 'paris sg',
            'internazionale': 'inter',
            'inter milan': 'inter',
            'atletico madrid': 'atletico',
            'real madrid': 'real madrid',
            'djokovic': 'djokovic',
            'navone': 'navone',
            'svitolina': 'svitolina'
        }
        for k, v in aliases.items():
            if k in s:
                s = s.replace(k, v)
        # 4. Clean punctuation & extra spaces
        s = re.sub(r'[^a-z0-9\s]', '', s)
        return ' '.join(s.split())

    def match_teams_and_time(self, sz_home: str, sz_away: str, sz_time_str: str,
                             pin_home: str, pin_away: str, pin_time_str: str) -> bool:
        """
        Fuzzy matches team names and handles Hungarian Local Time (+02:00) vs UTC ('Z') time alignment.
        """
        n_sz_h = self.normalize_team_name(sz_home)
        n_sz_a = self.normalize_team_name(sz_away)
        n_pin_h = self.normalize_team_name(pin_home)
        n_pin_a = self.normalize_team_name(pin_away)

        h_match = (n_sz_h == n_pin_h) or (n_sz_h in n_pin_h) or (n_pin_h in n_sz_h)
        a_match = (n_sz_a == n_pin_a) or (n_sz_a in n_pin_a) or (n_pin_a in n_sz_a)

        if not (h_match and a_match):
            return False

        # Verify time within ±4 hours tolerance to account for UTC vs CEST offset
        try:
            sz_dt = datetime.fromisoformat(sz_time_str.replace("Z", "+00:00"))
            pin_dt = datetime.fromisoformat(pin_time_str.replace("Z", "+00:00"))
            diff_hours = abs((sz_dt - pin_dt).total_seconds()) / 3600.0
            if diff_hours <= 4.5:
                return True
        except Exception:
            return True  # If time parsing fails but names match

        return False

    # Tippmix liga nev toredek -> Odds API sport kulcs mapping
    # A Tippmix "league" mezo alapjan (lowercase match) csak a relevaens ligat kerdezzuk le.
    # Ez menti a legtobb kvotát: ha ma nincsen EPL, nem kerdezzuk le az EPL endpointot.
    LEAGUE_TO_ODDS_API: List[tuple] = [
        # Futball - Europa
        ("premier", "soccer_epl"),
        ("angol", "soccer_epl"),
        ("epl", "soccer_epl"),
        ("laliga", "soccer_spain_la_liga"),
        ("spanyol", "soccer_spain_la_liga"),
        ("bundesliga", "soccer_germany_bundesliga"),
        ("nemet", "soccer_germany_bundesliga"),
        ("serie a", "soccer_italy_serie_a"),
        ("olasz", "soccer_italy_serie_a"),
        ("ligue 1", "soccer_france_ligue_1"),
        ("france ligue", "soccer_france_ligue_1"),
        ("francia", "soccer_france_ligue_1"),
        ("eredivisie", "soccer_netherlands_eredivisie"),
        ("holland", "soccer_netherlands_eredivisie"),
        ("primeira liga", "soccer_portugal_primeira_liga"),
        ("portugal", "soccer_portugal_primeira_liga"),
        ("super lig", "soccer_turkey_super_league"),
        ("török", "soccer_turkey_super_league"),
        ("jupiler", "soccer_belgium_first_div"),
        ("belga", "soccer_belgium_first_div"),
        ("austria", "soccer_austria_bundesliga"),
        ("osztrák", "soccer_austria_bundesliga"),
        ("champions", "soccer_uefa_champs_league"),
        ("bl ", "soccer_uefa_champs_league"),
        ("europa league", "soccer_uefa_europa_league"),
        ("el ", "soccer_uefa_europa_league"),
        # Futball - Amerika
        ("argentin", "soccer_argentina_primera_division"),
        ("brazil", "soccer_brazil_campeonato"),
        ("brasil", "soccer_brazil_campeonato"),
        ("mls", "soccer_usa_mls"),
        ("major league soccer", "soccer_usa_mls"),
        ("mexik", "soccer_mexico_ligamx"),
        ("liga mx", "soccer_mexico_ligamx"),
        ("chile", "soccer_chile_campeonato"),
        ("colombia", "soccer_colombia_primera_a"),
        ("libertadores", "soccer_conmebol_copa_libertadores"),
        ("sudamericana", "soccer_conmebol_copa_sudamericana"),
        ("usl", "soccer_usa_mls"),
        # Tenisz
        ("us open", "tennis_atp_us_open"),       # ATP
        ("us open, noi", "tennis_wta_us_open"),   # WTA (hosszabb match előbb)
        ("us open, ferfi", "tennis_atp_us_open"),
        ("roland", "tennis_atp_french_open"),
        ("wimbledon", "tennis_atp_wimbledon"),
        ("australian", "tennis_atp_aus_open"),
        # Kosárlabda
        ("nba", "basketball_nba"),
        ("euroleague", "basketball_euroleague"),
        ("wnba", "basketball_wnba"),
        # Jégkorong
        ("nhl", "icehockey_nhl"),
        ("shl", "icehockey_sweden_hockey_league"),
        ("svéd", "icehockey_sweden_hockey_league"),
        # Baseball
        ("mlb", "baseball_mlb"),
        # Kézilabda
        ("handball bundesliga", "handball_germany_bundesliga"),
        ("kézilabda bundesliga", "handball_germany_bundesliga"),
        # MMA
        ("ufc", "mma_mixed_martial_arts"),
        ("mma", "mma_mixed_martial_arts"),
    ]

    def sync_the_odds_api(self, force: bool = False,
                          szrt_leagues: Optional[List[str]] = None):
        """
        Fetches Pinnacle odds - LIGA-SZINTU kvota tarekossag:
        - szrt_leagues: a Tippmix aznapi liga neveinek listaja (pl. ['MLS', 'Argentin bajnokság'])
        - Csak azokat az Odds API kulcsokat kerdezi le, amelyeknek a neve
          egyezik az aznapi Tippmix ligak valamelyikevel.
        - Ha ma nincs EPL -> nem kerdezzuk le a soccer_epl endpointot.
        - 20 oras cache -> napi 1 futes.
        """
        if not self.api_key:
            return

        NIGHTLY_CACHE_TTL = 20 * 3600

        last_fetch = self.cache.get("last_fetched")
        if not force and last_fetch:
            try:
                last_dt = datetime.fromisoformat(last_fetch)
                if (datetime.now(timezone.utc) - last_dt).total_seconds() < NIGHTLY_CACHE_TTL:
                    return  # Cache meg friss, 0 kvota hasznalva
            except Exception:
                pass

        # Liga nev alapu Odds API kulcs valasztas
        target_sports = set()
        if szrt_leagues:
            leagues_lower = [l.lower() for l in szrt_leagues]
            for fragment, odds_key in self.LEAGUE_TO_ODDS_API:
                for league_name in leagues_lower:
                    if fragment in league_name:
                        target_sports.add(odds_key)
                        break
        else:
            # Fallback ha nincs liga lista: osszes bejegyzett liga
            target_sports = set(odds_key for _, odds_key in self.LEAGUE_TO_ODDS_API)

        target_sports = list(target_sports)

        all_pin_matches = []
        calls_made = 0
        quota_remaining = None

        for sport_key in target_sports:
            odds_url = (
                f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/"
                f"?apiKey={self.api_key}&regions=eu&markets=h2h&bookmakers=pinnacle"
            )
            try:
                resp = requests.get(odds_url, timeout=8)
                calls_made += 1
                quota_remaining = int(resp.headers.get("x-requests-remaining", -1))

                if resp.status_code in [401, 429] or quota_remaining == 0:
                    if len(self.api_keys) > 1:
                        self.rotate_key()
                        # Retry once with rotated key
                        odds_url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={self.api_key}&regions=eu&markets=h2h&bookmakers=pinnacle"
                        resp = requests.get(odds_url, timeout=8)
                        calls_made += 1
                        quota_remaining = int(resp.headers.get("x-requests-remaining", -1))
                        if resp.status_code != 200:
                            break
                    else:
                        break  # API kulcs ervenytelen / kvota 0

                if resp.status_code == 200:
                    data = resp.json()
                    for m in data:
                        bookmakers = m.get("bookmakers", [])
                        if not bookmakers:
                            continue
                        pin = bookmakers[0]
                        markets = pin.get("markets", [])
                        if not markets:
                            continue
                        mkt = markets[0]
                        odds1, oddsX, odds2 = None, None, None
                        for out in mkt.get("outcomes", []):
                            name = out.get("name", "")
                            price = float(out.get("price", 0) or 0)
                            if price <= 0:
                                continue
                            if name == m.get("home_team"):
                                odds1 = price
                            elif name == m.get("away_team"):
                                odds2 = price
                            elif name in ["Draw", "Döntetlen"]:
                                oddsX = price
                        all_pin_matches.append({
                            "home_team": m.get("home_team"),
                            "away_team": m.get("away_team"),
                            "start_time": m.get("commence_time"),
                            "sport": m.get("sport_title", sport_key),
                            "sport_key": sport_key,
                            "odds1": odds1,
                            "oddsX": oddsX,
                            "odds2": odds2,
                        })
            except Exception:
                continue

        self.cache["last_fetched"] = datetime.now(timezone.utc).isoformat()
        self.cache["sports_odds"] = all_pin_matches
        self.cache["call_count"] = self.cache.get("call_count", 0) + calls_made
        self.cache["quota_remaining"] = quota_remaining
        self._save_cache()

    def remove_vig_multiplicative(self, odds_dict: Dict[str, float]) -> Dict[str, float]:
        implied_probs = {k: 1.0 / v for k, v in odds_dict.items() if v > 0}
        total_implied = sum(implied_probs.values())
        if total_implied <= 0:
            return {k: 1.0 / len(odds_dict) for k in odds_dict}
        return {k: prob / total_implied for k, prob in implied_probs.items()}

    def fetch_market_benchmark(self, match_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Attempts to match Szerencsejatek fixture with Pinnacle benchmark from The Odds API cache.
        If match found in Pinnacle feed, returns exact sharp line; otherwise uses vig-free math.
        """
        self.sync_the_odds_api(force=False)
        
        sz_home = match_info.get("home_team", "")
        sz_away = match_info.get("away_team", "")
        sz_time = match_info.get("start_time", "")

        cached_pin_list = self.cache.get("sports_odds", [])
        
        # 1. Search for matching Pinnacle benchmark
        for pin_m in cached_pin_list:
            if self.match_teams_and_time(
                sz_home, sz_away, sz_time,
                pin_m.get("home_team", ""), pin_m.get("away_team", ""), pin_m.get("start_time", "")
            ):
                benchmark_1x2 = {}
                if pin_m.get("odds1"): benchmark_1x2["1"] = pin_m["odds1"]
                if pin_m.get("oddsX"): benchmark_1x2["X"] = pin_m["oddsX"]
                if pin_m.get("odds2"): benchmark_1x2["2"] = pin_m["odds2"]
                if len(benchmark_1x2) >= 2:
                    return {"1X2": benchmark_1x2}

        # 2. De-vigged baseline if match is in local league (e.g. NB I / Colombian)
        sz_markets = match_info.get("markets", {})
        benchmark_markets = {}

        if "1X2" in sz_markets:
            sz_1x2 = sz_markets["1X2"]
            fair_probs = self.remove_vig_multiplicative(sz_1x2)
            pinnacle_margin = 1.025  # Standard sharp 2.5% vig
            benchmark_markets["1X2"] = {
                k: round((1.0 / p) / pinnacle_margin, 2) for k, p in fair_probs.items()
            }

        if "OverUnder_2.5" in sz_markets:
            sz_ou = sz_markets["OverUnder_2.5"]
            fair_ou = self.remove_vig_multiplicative(sz_ou)
            benchmark_markets["OverUnder_2.5"] = {
                k: round((1.0 / p) / 1.025, 2) for k, p in fair_ou.items()
            }

        return benchmark_markets

    def audit_bookmaker_discrepancies(self, match_info: Dict[str, Any], sz_markets: Dict[str, Any], market_benchmark: Dict[str, Any]) -> List[Dict[str, Any]]:
        findings = []
        match_id = match_info.get("id")
        match_desc = f"{match_info.get('home_team')} vs {match_info.get('away_team')}"

        for m_type, sz_odds in sz_markets.items():
            bench_odds = market_benchmark.get(m_type)
            if not bench_odds:
                continue

            implied_sz_margin = sum(1.0 / v for v in sz_odds.values() if v > 0)
            if implied_sz_margin > 1.12:
                findings.append({
                    "match_id": match_id,
                    "finding_type": "BOOKMAKER_GREED_HIGH_VIG",
                    "severity": "MEDIUM",
                    "description": f"Szerencsejáték kirívóan magas árrést alkalmaz ({((implied_sz_margin-1)*100):.1f}% overround) ezen a piacon: {m_type} ({match_desc}).",
                    "discrepancy_data": {"sz_odds": sz_odds, "overround_pct": round((implied_sz_margin - 1) * 100, 2)}
                })

            for sel, sz_val in sz_odds.items():
                bench_val = bench_odds.get(sel)
                if not bench_val:
                    continue

                diff_ratio = (sz_val - bench_val) / bench_val
                if diff_ratio > config.BOOKMAKER_BLUNDER_THRESHOLD_PERCENT:
                    findings.append({
                        "match_id": match_id,
                        "finding_type": "BOOKMAKER_BLUNDER",
                        "severity": "HIGH",
                        "description": f"KÖNYVVIZSGÁLÓI ÉSZREVÉTEL (Árképzési hiba): A Szerencsejáték {sz_val:.2f}-es szorzót ad '{sel}' kimenetelre, miközben a nemzetközi éles piac konszenzusa csak {bench_val:.2f} ({diff_ratio*100:+.1f}% eltérés).",
                        "discrepancy_data": {
                            "market": m_type,
                            "selection": sel,
                            "sz_odds": sz_val,
                            "benchmark_odds": bench_val,
                            "discrepancy_pct": round(diff_ratio * 100, 2)
                        }
                    })

        return findings

market_odds_collector = MarketOddsCollector()
