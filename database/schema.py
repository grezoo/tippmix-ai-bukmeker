"""
Database Schema & Initialization
"""
import sqlite3
from pathlib import Path
import config

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS matches (
    id TEXT PRIMARY KEY,
    sport TEXT NOT NULL,
    league TEXT NOT NULL,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    start_time TEXT NOT NULL,
    match_type TEXT DEFAULT 'traditional',
    is_settled INTEGER DEFAULT 0,
    score_home INTEGER,
    score_away INTEGER,
    raw_data TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS odds_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id TEXT NOT NULL,
    bookmaker TEXT NOT NULL,
    market_type TEXT NOT NULL,
    selection TEXT NOT NULL,
    odds REAL NOT NULL,
    implied_prob REAL,
    vig_free_prob REAL,
    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(match_id) REFERENCES matches(id)
);

CREATE TABLE IF NOT EXISTS virtual_bets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id TEXT NOT NULL,
    event_code TEXT,
    match_desc TEXT NOT NULL,
    sport TEXT NOT NULL,
    league TEXT NOT NULL,
    schedule TEXT,
    bet_market TEXT NOT NULL,
    selection TEXT NOT NULL,
    odds_taken REAL NOT NULL,
    model_probability REAL NOT NULL,
    market_vig_free_prob REAL NOT NULL,
    ev_percentage REAL NOT NULL,
    stake_huf REAL NOT NULL,
    potential_payout_huf REAL NOT NULL,
    status TEXT DEFAULT 'PENDING',
    profit_loss_huf REAL DEFAULT 0.0,
    final_score TEXT,
    rationale TEXT,
    math_reasoning TEXT,
    risk_mode TEXT DEFAULT 'auto',
    confirmed_by_user INTEGER DEFAULT 0,
    radar_url TEXT,
    betradar_id TEXT,
    is_live INTEGER DEFAULT 0,
    placed_at TEXT DEFAULT CURRENT_TIMESTAMP,
    settled_at TEXT,
    FOREIGN KEY(match_id) REFERENCES matches(id)
);

CREATE TABLE IF NOT EXISTS bankroll_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
    bankroll_huf REAL NOT NULL,
    free_capital_huf REAL NOT NULL,
    locked_capital_huf REAL NOT NULL,
    total_pnl_huf REAL NOT NULL,
    roi_percentage REAL NOT NULL,
    drawdown_percentage REAL NOT NULL,
    event_type TEXT NOT NULL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS auditor_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id TEXT,
    finding_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    description TEXT NOT NULL,
    discrepancy_data TEXT,
    detected_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS learning_knowledge_base (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bet_id INTEGER,
    category TEXT NOT NULL,
    factor_name TEXT NOT NULL,
    description TEXT NOT NULL,
    itemized_points TEXT,
    league_or_market TEXT,
    statistical_weight_delta REAL DEFAULT 0.0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS system_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS bug_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    description TEXT NOT NULL,
    category TEXT DEFAULT 'Általános',
    status TEXT DEFAULT 'OPEN',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP,
    resolution_notes TEXT
);

CREATE TABLE IF NOT EXISTS shadow_matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_code TEXT,
    match_id TEXT UNIQUE,
    match_desc TEXT NOT NULL,
    sport TEXT NOT NULL,
    league TEXT NOT NULL,
    schedule TEXT,
    odds_1 REAL,
    odds_x REAL,
    odds_2 REAL,
    model_p_1 REAL,
    model_p_x REAL,
    model_p_2 REAL,
    vig_percent REAL,
    ev_percent REAL,
    status TEXT DEFAULT 'REJECTED',
    badge_text TEXT,
    badge_color TEXT DEFAULT 'rose',
    rejection_summary TEXT,
    actual_score TEXT,
    actual_outcome TEXT,
    brier_score REAL,
    radar_url TEXT,
    betradar_id TEXT,
    is_live INTEGER DEFAULT 0,
    is_recommended INTEGER DEFAULT 0,
    package_type TEXT,
    recommended_selection TEXT,
    recommended_odds REAL,
    is_placed INTEGER DEFAULT 0,
    stake_huf REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vsport_bets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    arena_id TEXT NOT NULL,
    round_nr INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    event_code TEXT,
    match_id INTEGER,
    match_desc TEXT NOT NULL,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    home_club_id INTEGER,
    away_club_id INTEGER,
    market_code TEXT NOT NULL,
    market_name TEXT NOT NULL,
    selection TEXT NOT NULL,
    odds REAL NOT NULL,
    model_prob REAL NOT NULL,
    confidence_desc TEXT,
    stake_huf REAL DEFAULT 1500.0,
    potential_payout_huf REAL,
    status TEXT DEFAULT 'PENDING',
    final_score TEXT,
    profit_loss_huf REAL DEFAULT 0.0,
    start_ts INTEGER,
    end_ts INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    settled_at TIMESTAMP,
    UNIQUE(match_id, market_code)
);

CREATE TABLE IF NOT EXISTS lotto_winning_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_type TEXT NOT NULL,
    draw_date TEXT NOT NULL,
    draw_week TEXT,
    draw_text TEXT,
    package_name TEXT NOT NULL,
    ticket_id INTEGER NOT NULL,
    played_main TEXT NOT NULL,
    played_euro TEXT,
    drawn_main TEXT NOT NULL,
    drawn_euro TEXT,
    hits_main INTEGER NOT NULL,
    hits_euro INTEGER DEFAULT 0,
    hit_numbers_main TEXT,
    hit_numbers_euro TEXT,
    tier_category TEXT NOT NULL,
    tier_name TEXT NOT NULL,
    payout_ft TEXT NOT NULL,
    payout_amount REAL DEFAULT 0.0,
    learning_features TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(game_type, draw_date, package_name, ticket_id)
);

CREATE TABLE IF NOT EXISTS engine_run_diagnostics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date TEXT NOT NULL,
    last_updated TEXT,
    run_timestamp TEXT,
    matches_scanned INTEGER NOT NULL DEFAULT 0,
    matches_evaluated INTEGER NOT NULL DEFAULT 0,
    plus_ev_count INTEGER NOT NULL DEFAULT 0,
    execution_time_seconds REAL DEFAULT 0.0,
    status_code TEXT NOT NULL DEFAULT 'PENDING_RUN',
    status_message TEXT NOT NULL,
    raw_payload TEXT,
    cycle_log_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS daily_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_type TEXT NOT NULL DEFAULT 'daily',
    ticket_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'SUBMITTED',
    event_codes TEXT NOT NULL,
    total_stake_huf REAL NOT NULL DEFAULT 0.0,
    strategy_badge TEXT,
    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(ticket_type, ticket_date)
);
"""

def init_db(db_path=None):
    target_path = Path(db_path) if db_path else config.DB_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target_path)
    cursor = conn.cursor()
    cursor.executescript(SCHEMA_SQL)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print(f"Database initialized successfully at {config.DB_PATH}")

