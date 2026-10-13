"""
Test Fixtures & Isolated Environment Harness for E2E Test Suite.
Ensures zero test cross-contamination and 100% isolated SQLite execution.
"""
import os
import sys
import json
import sqlite3
import tempfile
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
from contextlib import contextmanager

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import config
from database.schema import SCHEMA_SQL
from database.db import db, DatabaseManager
from starlette.testclient import TestClient

# Extended DDL for M2 Persistence Tables if not yet in schema.py
MIGRATIONS_SQL = """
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

CREATE TABLE IF NOT EXISTS engine_run_diagnostics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date TEXT NOT NULL,
    last_updated TEXT NOT NULL,
    matches_scanned INTEGER NOT NULL DEFAULT 0,
    matches_evaluated INTEGER NOT NULL DEFAULT 0,
    plus_ev_count INTEGER NOT NULL DEFAULT 0,
    status_code TEXT NOT NULL DEFAULT 'PENDING_RUN',
    status_message TEXT NOT NULL,
    raw_payload TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

class TestEnvironment:
    """Encapsulates an isolated test database and FastAPI TestClient."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_manager = DatabaseManager(db_path=db_path)
        # Import server app lazily to allow path configuration
        from dashboard.server import app
        self.app = app
        self.client = TestClient(app, raise_server_exceptions=False)

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        return conn

    def seed_match_and_bet(
        self,
        event_code: str,
        match_desc: str,
        odds: float = 1.85,
        ev_percent: float = 12.5,
        confirmed: bool = False,
        stake_huf: float = 1500.0,
        package_type: str = "daily",
        schedule: str = None
    ) -> int:
        """Seeds a realistic match into shadow_matches and virtual_bets with official 5-digit code."""
        if schedule is None:
            now_local = datetime.now() + timedelta(hours=3)
            schedule = now_local.strftime("%Y-%m-%d %H:%M")

        match_id = f"SZ_{event_code}"
        with self.get_connection() as conn:
            cursor = conn.cursor()
            # 1. Shadow match
            cursor.execute("""
                INSERT OR REPLACE INTO shadow_matches (
                    event_code, match_id, match_desc, sport, league,
                    schedule, odds_1, odds_x, odds_2,
                    ev_percent, status, is_recommended, package_type,
                    recommended_selection, recommended_odds, stake_huf
                ) VALUES (?, ?, ?, 'football', 'OTP Bank Liga', ?, ?, 3.30, 4.20, ?, 'RECOMMENDED', 1, ?, 'Hazai (1)', ?, ?)
            """, (event_code, match_id, match_desc, schedule, odds, ev_percent, package_type, odds, stake_huf))

            # 2. Virtual bet
            cursor.execute("""
                INSERT INTO virtual_bets (
                    match_id, event_code, match_desc, sport, league, schedule,
                    bet_market, selection, odds_taken, model_probability, market_vig_free_prob,
                    ev_percentage, stake_huf, potential_payout_huf, status,
                    confirmed_by_user, risk_mode
                ) VALUES (?, ?, ?, 'football', 'OTP Bank Liga', ?, '1X2', '1', ?, 0.65, 0.52, ?, ?, ?, 'PENDING', ?, 'auto')
            """, (match_id, event_code, match_desc, schedule, odds, ev_percent, stake_huf, round(stake_huf * odds), 1 if confirmed else 0))
            conn.commit()
            return cursor.lastrowid

    def seed_diagnostics_record(
        self,
        run_date: str,
        last_updated: str,
        matches_scanned: int = 580,
        matches_evaluated: int = 580,
        plus_ev_count: int = 4,
        status_code: str = "SUCCESS_WITH_OFFERS",
        status_message: str = "Sikeres elemzés: 4 db szigorú +EV értékfogadás játékban."
    ) -> int:
        """Seeds a diagnostics record in both engine_run_diagnostics and system_state."""
        diag_payload = {
            "run_date": run_date,
            "last_updated": last_updated,
            "matches_scanned": matches_scanned,
            "matches_evaluated": matches_evaluated,
            "plus_ev_count": plus_ev_count,
            "status_code": status_code,
            "status_message": status_message
        }
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO engine_run_diagnostics (
                    run_date, last_updated, matches_scanned, matches_evaluated,
                    plus_ev_count, status_code, status_message, raw_payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                run_date, last_updated, matches_scanned, matches_evaluated,
                plus_ev_count, status_code, status_message, json.dumps(diag_payload)
            ))
            row_id = cursor.lastrowid
            cursor.execute("""
                INSERT OR REPLACE INTO system_state (key, value, updated_at)
                VALUES ('last_engine_diagnostics', ?, CURRENT_TIMESTAMP)
            """, (json.dumps(diag_payload),))
            conn.commit()
            return row_id

    def seed_daily_ticket(
        self,
        ticket_date: str,
        event_codes: List[str],
        total_stake_huf: float = 6000.0,
        ticket_type: str = "daily",
        strategy_badge: str = "🎯 AKTÍV SZELVÉNY"
    ) -> int:
        """Seeds an explicit daily ticket submission record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO daily_tickets (
                    ticket_type, ticket_date, status, event_codes,
                    total_stake_huf, strategy_badge, submitted_at
                ) VALUES (?, ?, 'SUBMITTED', ?, ?, ?, CURRENT_TIMESTAMP)
            """, (ticket_type, ticket_date, json.dumps(event_codes), total_stake_huf, strategy_badge))
            conn.commit()
            return cursor.lastrowid

@contextmanager
def isolated_test_env():
    """
    Context manager creating a temporary SQLite database, initializing schema,
    redirecting db singleton, and yielding TestEnvironment. Cleans up upon exit.
    """
    temp_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    temp_path = Path(temp_file.name)
    temp_file.close()

    # Initialize schema + migrations in temp database
    conn = sqlite3.connect(temp_path)
    conn.executescript(SCHEMA_SQL)
    conn.executescript(MIGRATIONS_SQL)
    # Clean slate bankroll setup
    conn.execute("""
        INSERT INTO bankroll_history (
            bankroll_huf, free_capital_huf, locked_capital_huf,
            total_pnl_huf, roi_percentage, drawdown_percentage,
            event_type, notes
        ) VALUES (100000.0, 100000.0, 0.0, 0.0, 0.0, 0.0, 'CLEAN_SLATE_RESET', 'Test Bankroll')
    """)
    conn.commit()
    conn.close()

    # Save original db_path
    original_db_path = db.db_path
    db.db_path = temp_path

    # Prevent server ensure_fresh_cycle_if_stale_async from triggering live external web scraper
    import dashboard.server as server_mod
    original_last_cycle = server_mod.last_cycle_timestamp
    server_mod.last_cycle_timestamp = datetime.now(timezone.utc)

    # Mock ensure_fresh_cycle_if_stale_async to avoid blocking HTTP timeouts during isolated tests
    original_ensure_cycle = server_mod.ensure_fresh_cycle_if_stale_async
    async def fast_mock_ensure_cycle(max_age_minutes: int = 180):
        server_mod.last_cycle_timestamp = datetime.now(timezone.utc)
    server_mod.ensure_fresh_cycle_if_stale_async = fast_mock_ensure_cycle

    env = TestEnvironment(temp_path)

    try:
        yield env
    finally:
        # Restore server functions & timestamps
        server_mod.last_cycle_timestamp = original_last_cycle
        server_mod.ensure_fresh_cycle_if_stale_async = original_ensure_cycle

        # Restore original path
        db.db_path = original_db_path
        # Remove temporary file
        try:
            if temp_path.exists():
                os.remove(temp_path)
        except Exception:
            pass
