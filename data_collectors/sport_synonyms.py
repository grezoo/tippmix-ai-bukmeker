"""
Comprehensive Sport & League Synonym Dictionary & Normalizer
"""
import unicodedata
import re
from typing import Dict, Any, Optional

SPORT_SYNONYM_MAP = {
    # Asztalitenisz (longest key first)
    "asztalitenisz": "tabletennis",
    "table tennis": "tabletennis",
    "pingpong": "tabletennis",
    
    # Amerikai futball
    "amerikai futball": "americanfootball",
    "american football": "americanfootball",
    "nfl": "americanfootball",
    
    # Vízilabda
    "vizilabda": "waterpolo",
    "water polo": "waterpolo",
    
    # Kézilabda
    "kezilabda": "handball",
    "handball": "handball",
    
    # Röplabda
    "roplabda": "volleyball",
    "volleyball": "volleyball",
    
    # Jégkorong / Hoki
    "jegkorong": "icehockey",
    "ice hockey": "icehockey",
    "hoki": "icehockey",
    "nhl": "icehockey",
    
    # Kosárlabda
    "kosarlabda": "basketball",
    "basketball": "basketball",
    "kosar": "basketball",
    "nba": "basketball",
    
    # Tenisz
    "tenisz": "tennis",
    "tennis": "tennis",
    "us open": "tennis",
    "wimbledon": "tennis",
    "atp": "tennis",
    "wta": "tennis",
    
    # Labdarúgás / Football
    "labdarugas": "soccer",
    "football": "soccer",
    "futball": "soccer",
    "soccer": "soccer",
    "foci": "soccer",
    
    # Darts
    "darts": "darts",
    
    # Küzdősportok / Boksz
    "okolvivas": "boxing",
    "boxing": "boxing",
    "boksz": "boxing",
    "mma": "mma",
    "ufc": "mma",
    
    # Baseball
    "baseball": "baseball",
    "mlb": "baseball",
    
    # E-Sportok & Szimuláció
    "e-kosarlabda": "esports",
    "ebasket": "esports",
    "gt liga": "esports",
    "esport": "esports",
    "e-sport": "esports",
    "esports": "esports",
    "fifa": "esports",
    "nextgen": "esports",
    "virtualis": "esports_rng",
    "rng": "esports_rng"
}

def normalize_sport_name(sport_raw: str) -> str:
    if not sport_raw:
        return "soccer"
    nfkd = unicodedata.normalize('NFKD', str(sport_raw))
    clean = ''.join([c for c in nfkd if not unicodedata.combining(c)]).lower().strip()
    
    # Longest match first to avoid partial substring mismatch
    for key in sorted(SPORT_SYNONYM_MAP.keys(), key=len, reverse=True):
        if key in clean:
            return SPORT_SYNONYM_MAP[key]
    return "soccer"

def match_sports(sport_a: str, sport_b: str) -> bool:
    return normalize_sport_name(sport_a) == normalize_sport_name(sport_b)
