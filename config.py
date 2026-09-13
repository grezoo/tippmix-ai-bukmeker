"""
Autonomous Bookmaker and Auditor Agent Configuration
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Financial and Bankroll Configuration
STARTING_BANKROLL = float(os.getenv("STARTING_BANKROLL", "100000.0"))  # 100,000 HUF default
CURRENCY = os.getenv("CURRENCY", "HUF")

# Risk and Kelly Management Modes: "auto", "aggressive", "balanced", "conservative"
APP_PASSWORD = os.getenv("APP_PASSWORD", "szelveny2026")  # Jelszavas felhős védelem
DEFAULT_RISK_MODE = os.getenv("RISK_MODE", "auto")

KELLY_FRACTION_MAP = {
    "aggressive": 0.45,     # Aggressive growth, higher variance
    "balanced": 0.25,       # Quarter Kelly (mathematically balanced)
    "conservative": 0.125,  # Eighth Kelly (strict capital preservation)
}

MAX_STAKE_PERCENT_MAP = {
    "aggressive": 0.08,    # Max 8% of bankroll on a single high-confidence bet
    "balanced": 0.04,      # Max 4% of bankroll per bet
    "conservative": 0.015  # Max 1.5% of bankroll per bet
}

MIN_EV_THRESHOLD_MAP = {
    "aggressive": 0.050,   # +5.0% EV minimum küszöb (agresszív)
    "balanced": 0.070,     # +7.0% EV minimum küszöb (Laci Mesterlövész szint)
    "conservative": 0.090  # +9.0% EV minimum küszöb (szigorú aranybánya)
}

# 10-Year Backtested Variance Protection Rules (18 009 match empirical proof)
MIN_ODDS_FLOOR = 1.25   # Minimum odds (below this, vig eats profit)
MAX_ODDS_CEILING = 3.50 # Maximum odds ceiling (protects against 31-match losing streak underdog traps)

MAX_TOTAL_OPEN_EXPOSURE_PERCENT = 0.35  # Max 35% of total bankroll locked in active open bets

# Bookmaker Auditing and Mispricing (Blunder) Detection Thresholds
BOOKMAKER_BLUNDER_THRESHOLD_PERCENT = 0.08  # 8%+ deviation from sharp Pinnacle consensus
ODDS_DELAY_DISCREPANCY_THRESHOLD = 0.12     # 12%+ discrepancy indicating stale line / delayed update

# External API Keys (loaded from .env with fallback)
ODDS_API_KEYS_RAW = os.getenv("ODDS_API_KEYS", os.getenv("ODDS_API_KEY", "***REDACTED_ODDS_KEY_1***,***REDACTED_ODDS_KEY_2***,***REDACTED_ODDS_KEY_3***"))
ODDS_API_KEYS = [k.strip() for k in ODDS_API_KEYS_RAW.split(",") if k.strip()]
ODDS_API_KEY = ODDS_API_KEYS[0] if ODDS_API_KEYS else ""
FOOTBALL_DATA_API_KEY = os.getenv("FOOTBALL_DATA_API_KEY", "")
RAPID_API_KEY = os.getenv("RAPID_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "***REDACTED_GEMINI_KEY***")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "***REDACTED_GITHUB_TOKEN***")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "***REDACTED_NVIDIA_KEY***")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "***REDACTED_GROQ_KEY***")

# Autonomous Google Gemini Neural Agent Configuration
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
MODEL_CEO_STRATEGIST = GEMINI_MODEL
MODEL_RISK_ANALYST = GEMINI_MODEL
MODEL_COMMUNICATOR = GEMINI_MODEL

# Szerencsejatek API Configuration
SZERENCSEJATEK_API_URL = os.getenv("SZERENCSEJATEK_API_URL", "https://api.tippmix.hu/v2/tippmix/events?compatibility=v1")
SZERENCSEJATEK_USER_AGENT = os.getenv("SZERENCSEJATEK_USER_AGENT", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
SZERENCSEJATEK_AUTH_HEADER = os.getenv("SZERENCSEJATEK_AUTH_HEADER", "")

# E-Sports and RNG Sports Settings
RNG_SIGNIFICANCE_ALPHA = 0.05
RNG_ANOMALY_WINDOW = 50

# Database and Storage
DB_PATH = BASE_DIR / "database" / "betting_auditor.db"
EXPORTS_DIR = BASE_DIR / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
LOCAL_TIPPMIX_JSON = BASE_DIR / "tippmix_events.json"

# Dashboard Server
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
