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
APP_PASSWORD = os.getenv("APP_PASSWORD", "change-me")  # Jelszavas felhős védelem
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

# External API Keys (loaded strictly from .env / environment variables)
ODDS_API_KEYS_RAW = os.getenv("ODDS_API_KEYS", os.getenv("ODDS_API_KEY", ""))
ODDS_API_KEYS = [k.strip() for k in ODDS_API_KEYS_RAW.split(",") if k.strip()]
ODDS_API_KEY = ODDS_API_KEYS[0] if ODDS_API_KEYS else ""
FOOTBALL_DATA_API_KEY = os.getenv("FOOTBALL_DATA_API_KEY", "")
RAPID_API_KEY = os.getenv("RAPID_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# Autonomous Google Gemini Neural Agent Configuration
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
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

# Database and Persistent Volume Storage
_env_db_path = os.getenv("DB_PATH", "").strip()
_env_data_dir = os.getenv("DATA_DIR", "").strip() or os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "").strip()

if _env_data_dir:
    DATA_DIR = Path(_env_data_dir)
elif _env_db_path:
    DATA_DIR = Path(_env_db_path).parent
else:
    DATA_DIR = BASE_DIR / "database"

DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = Path(_env_db_path) if _env_db_path else (DATA_DIR / "betting_auditor.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# One-time safe seed: if DB_PATH does not exist yet on persistent volume, copy bundled seed DB
_seed_db_path = BASE_DIR / "database" / "betting_auditor.db"
if (
    not DB_PATH.exists()
    and _seed_db_path.exists()
    and _seed_db_path.resolve() != DB_PATH.resolve()
    and _seed_db_path.stat().st_size > 0
):
    import shutil
    shutil.copy2(_seed_db_path, DB_PATH)

EXPORTS_DIR = DATA_DIR / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
LOCAL_TIPPMIX_JSON = DATA_DIR / "tippmix_events.json"
SPORTRADAR_CACHE_DIR = DATA_DIR / "sportradar_cache"
SPORTRADAR_CACHE_DIR.mkdir(parents=True, exist_ok=True)
ODDS_API_CACHE_FILE = DATA_DIR / "the_odds_api_cache.json"
UNDERSTAT_XG_CACHE_FILE = DATA_DIR / "understat_xg_cache.json"
LOVI_LEDGER_FILE = DATA_DIR / "lovi_bets_ledger.json"
BUG_REPORTS_JSON_FILE = DATA_DIR / "bug_reports_persistent.json"
BUG_REPORTS_LOG_FILE = DATA_DIR / "bug_reports_log.txt"

# Dashboard Server
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
