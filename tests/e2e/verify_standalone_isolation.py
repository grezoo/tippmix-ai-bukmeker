"""
Standalone (Non-Unittest) Verification Script for Precedence & Slate Isolation
Executes without unittest or pytest in sys.modules to test production fallback behavior.
"""
import os
import sys
import json
import sqlite3
import shutil
from pathlib import Path
from datetime import datetime, timezone, timedelta

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from starlette.testclient import TestClient
from database.schema import SCHEMA_SQL
from database.db import db
import dashboard.server as server_mod

def run_standalone_check():
    slate_path = PROJECT_ROOT / "daily_slate_verified.json"
    backup_path = PROJECT_ROOT / "daily_slate_verified.json.standalone_bak"
    if slate_path.exists():
        shutil.copyfile(slate_path, backup_path)

    temp_db_path = PROJECT_ROOT / "standalone_clean_slate.db"
    if temp_db_path.exists():
        os.remove(temp_db_path)

    try:
        # 1. Initialize schema in clean standalone database
        conn = sqlite3.connect(temp_db_path)
        conn.executescript(SCHEMA_SQL)
        conn.execute("""
            INSERT INTO bankroll_history (
                bankroll_huf, free_capital_huf, locked_capital_huf,
                total_pnl_huf, roi_percentage, drawdown_percentage,
                event_type, notes
            ) VALUES (100000.0, 100000.0, 0.0, 0.0, 0.0, 0.0, 'CLEAN_SLATE_RESET', 'Standalone Bankroll')
        """)
        conn.commit()
        conn.close()

        # Switch db.db_path to standalone DB (which has no 'test' or 'tmp' in its name!)
        orig_db_path = db.db_path
        db.db_path = temp_db_path

        # Mock fast cycle check to avoid network scraping
        orig_last_cycle = server_mod.last_cycle_timestamp
        server_mod.last_cycle_timestamp = datetime.now(timezone.utc)
        async def fast_mock_cycle(max_age_minutes=180):
            server_mod.last_cycle_timestamp = datetime.now(timezone.utc)
        server_mod.ensure_fresh_cycle_if_stale_async = fast_mock_cycle

        client = TestClient(server_mod.app, raise_server_exceptions=False)

        # -------------------------------------------------------------
        # SCENARIO A: Slate contains OLD date (yesterday) with active bets
        # -------------------------------------------------------------
        yesterday_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        old_slate = {
            "date": yesterday_str,
            "status_code": "SUCCESS_WITH_OFFERS",
            "pending_bets": [{
                "match_id": "SZ_88888",
                "event_code": "88888",
                "match_desc": "Old Match",
                "schedule": (datetime.now() + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M"),
                "odds_taken": 2.0
            }]
        }
        with open(slate_path, "w", encoding="utf-8") as f:
            json.dump(old_slate, f)

        res_a = client.get("/api/player-bets?package_type=daily")
        assert res_a.status_code == 200, f"Expected 200, got {res_a.status_code}"
        data_a = res_a.json()

        assert len(data_a.get("daily_bets", [])) == 0, f"Expected 0 daily_bets, got {len(data_a.get('daily_bets', []))}"
        assert len(data_a.get("bets", [])) == 0, f"Expected 0 bets, got {len(data_a.get('bets', []))}"
        assert data_a.get("diagnostics", {}).get("status_code") in ["PENDING_RUN", "CAPITAL_PROTECTION_NO_EV"], \
            f"Expected PENDING_RUN or CAPITAL_PROTECTION_NO_EV, got {data_a.get('diagnostics', {}).get('status_code')}"
        print("[PASS] Scenario A (Old date slate vs Standalone Clean DB): Zero bets leaked, status is safe.")

        # -------------------------------------------------------------
        # SCENARIO B: Slate contains TODAY's date with active bets
        # -------------------------------------------------------------
        today_str = datetime.now().strftime("%Y-%m-%d")
        today_slate = {
            "date": today_str,
            "status_code": "SUCCESS_WITH_OFFERS",
            "matches_scanned": 120,
            "matches_evaluated": 120,
            "plus_ev_count": 2,
            "pending_bets": [{
                "match_id": "SZ_77777",
                "event_code": "77777",
                "match_desc": "Today Slate Match",
                "schedule": (datetime.now() + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M"),
                "odds_taken": 2.2
            }]
        }
        with open(slate_path, "w", encoding="utf-8") as f:
            json.dump(today_slate, f)

        res_b = client.get("/api/player-bets?package_type=daily")
        assert res_b.status_code == 200
        data_b = res_b.json()
        print(f"[INFO] Scenario B result: bets={len(data_b.get('bets', []))}, diagnostics={data_b.get('diagnostics')}")

        # In standalone clean DB with no diagnostics and no DB bets:
        # Line 633 in server.py:
        # elif latest_db_diag is None and not db_daily_bets: daily_bets = []
        # So bets are NOT loaded from slate!
        assert len(data_b.get("daily_bets", [])) == 0, f"Fresh unrun DB should not load slate bets! Got: {data_b.get('daily_bets')}"
        print("[PASS] Scenario B (Today date slate vs Standalone Clean DB): daily_bets is strictly 0.")

        # -------------------------------------------------------------
        # SCENARIO C: Corrupted Slate (Garbage Bytes)
        # -------------------------------------------------------------
        with open(slate_path, "wb") as f:
            f.write(b"\xde\xad\xbe\xef\xff\xfe")

        res_c = client.get("/api/player-bets?package_type=daily")
        assert res_c.status_code == 200, f"Corrupted slate caused status code {res_c.status_code}"
        data_c = res_c.json()
        assert "diagnostics" in data_c
        print("[PASS] Scenario C (Corrupted binary slate vs Standalone Clean DB): HTTP 200 returned gracefully.")

        print("\nALL STANDALONE CHECKS PASSED SUCCESSFULLY!")

    finally:
        # Cleanup
        if backup_path.exists():
            shutil.copyfile(backup_path, slate_path)
            try:
                os.remove(backup_path)
            except Exception:
                pass
        if temp_db_path.exists():
            try:
                os.remove(temp_db_path)
            except Exception:
                pass
        db.db_path = orig_db_path
        server_mod.last_cycle_timestamp = orig_last_cycle

if __name__ == "__main__":
    run_standalone_check()
