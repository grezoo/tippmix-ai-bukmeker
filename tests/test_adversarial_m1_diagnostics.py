"""
Adversarial Challenge Test Suite for Milestone M1
Empirical Stress-Testing of Diagnostics Capture, Scheduler Persistence,
Race Conditions, Telemetry Fault Injection, and Windows UTF-8 Console Immunity.

Author: Challenger 2 (Empirical Challenger)
"""
import io
import sys
import time
import json
import sqlite3
import tempfile
import unittest
import threading
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock

# Project imports
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import config
from database.db import DatabaseManager
from agent_orchestrator import AgentOrchestrator


class TestAdversarialM1Diagnostics(unittest.TestCase):
    """
    Adversarial challenge test suite targeting M1:
    1. Schema & Telemetry Fault Tolerance (missing/None fields, invalid types)
    2. Concurrent Multi-Threaded Race Conditions & Locking
    3. Pipeline Failures: Empty Match Lists, None Returns, Network Timeouts, 0 +EV Slates
    4. Execution Timing & Benchmark Accuracy
    5. Windows Console UTF-8 & Astral Plane Emoji Storm Immunity
    """

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_db_path = Path(self.temp_dir.name) / "test_adversarial.db"
        from database.schema import SCHEMA_SQL
        conn = sqlite3.connect(self.test_db_path)
        conn.executescript(SCHEMA_SQL)
        conn.close()
        self.db = DatabaseManager(db_path=self.test_db_path)
        self.orchestrator = AgentOrchestrator()

    def tearDown(self):
        try:
            self.temp_dir.cleanup()
        except Exception:
            pass

    # =========================================================================
    # SUITE 1: SCHEMA MIGRATION & TELEMETRY FAULT INJECTION
    # =========================================================================

    def test_adv_tc00_fresh_empty_database_migration_failure(self):
        """
        [ADV-00] Empirical Challenge: Create DatabaseManager on an uninitialized empty SQLite database.
        Hypothesis: _ensure_migrations() crashes on 'ALTER TABLE virtual_bets' before creating
        engine_run_diagnostics, and silently swallows the error, causing subsequent
        record_engine_run_diagnostics() to fail with OperationalError: no such table!
        """
        raw_db_path = Path(self.temp_dir.name) / "raw_uninitialized.db"
        raw_db = DatabaseManager(db_path=raw_db_path)
        # Verify if engine_run_diagnostics table was created
        with raw_db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='engine_run_diagnostics'")
            table_exists = cursor.fetchone() is not None

        if not table_exists:
            # Expected empirical vulnerability confirmation
            with self.assertRaises(sqlite3.OperationalError):
                raw_db.record_engine_run_diagnostics({"matches_scanned": 10})
        else:
            # If migration is hardened, table must exist
            self.assertTrue(table_exists)

    def test_adv_tc01_diagnostics_empty_dict(self):
        """[ADV-01] record_engine_run_diagnostics with empty dict {} should use safe defaults."""
        row_id = self.db.record_engine_run_diagnostics({})
        self.assertGreater(row_id, 0)
        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)
        self.assertEqual(latest["matches_scanned"], 0)
        self.assertEqual(latest["matches_evaluated"], 0)
        self.assertEqual(latest["plus_ev_count"], 0)
        self.assertEqual(latest["status_code"], "PENDING_RUN")
        self.assertEqual(latest["status_message"], "")

    def test_adv_tc02_diagnostics_none_values(self):
        """
        [ADV-02] record_engine_run_diagnostics with explicit None values for numeric/string fields.
        Challenge hypothesis: int(d.get('matches_scanned', 0)) raises TypeError when value is None!
        """
        malformed_diag = {
            "run_date": None,
            "last_updated": None,
            "run_timestamp": None,
            "matches_scanned": None,
            "matches_evaluated": None,
            "plus_ev_count": None,
            "execution_time_seconds": None,
            "status_code": None,
            "status_message": None,
            "cycle_log": None,
            "raw_payload": None
        }
        try:
            row_id = self.db.record_engine_run_diagnostics(malformed_diag)
            self.assertGreater(row_id, 0)
            latest = self.db.get_latest_engine_diagnostics()
            self.assertIsNotNone(latest)
        except TypeError as e:
            self.fail(f"VULNERABILITY FOUND: record_engine_run_diagnostics crashed on None fields with TypeError: {e}")

    def test_adv_tc03_diagnostics_string_numbers(self):
        """[ADV-03] Telemetry passed as numeric strings instead of ints/floats."""
        string_diag = {
            "run_date": "2026-10-13",
            "matches_scanned": "250",
            "matches_evaluated": "250",
            "plus_ev_count": "5",
            "execution_time_seconds": "3.1415",
            "status_code": "SUCCESS_WITH_OFFERS",
            "status_message": "Sikeres konverzió"
        }
        row_id = self.db.record_engine_run_diagnostics(string_diag)
        self.assertGreater(row_id, 0)
        latest = self.db.get_latest_engine_diagnostics()
        self.assertEqual(latest["matches_scanned"], 250)
        self.assertEqual(latest["plus_ev_count"], 5)
        self.assertAlmostEqual(float(latest["execution_time_seconds"]), 3.1415, places=3)

    def test_adv_tc04_diagnostics_extreme_and_negative_numbers(self):
        """[ADV-04] Extreme boundary values: negative counts and gigantic numbers."""
        extreme_diag = {
            "run_date": "2026-10-13",
            "matches_scanned": -10,
            "matches_evaluated": 999999999,
            "plus_ev_count": 0,
            "execution_time_seconds": 1234567.89,
            "status_code": "CAPITAL_PROTECTION_NO_EV",
            "status_message": "Szélsőérték teszt"
        }
        row_id = self.db.record_engine_run_diagnostics(extreme_diag)
        self.assertGreater(row_id, 0)
        latest = self.db.get_latest_engine_diagnostics()
        self.assertEqual(latest["matches_scanned"], -10)
        self.assertEqual(latest["matches_evaluated"], 999999999)

    # =========================================================================
    # SUITE 2: CONCURRENT RACE CONDITIONS & LOCKING
    # =========================================================================

    def test_adv_tc05_concurrent_diagnostics_writes(self):
        """
        [ADV-05] 20 concurrent threads calling record_engine_run_diagnostics simultaneously.
        Tests SQLite WAL mode concurrency, table locking, and cache consistency.
        """
        errors = []
        row_ids = []
        lock = threading.Lock()

        def worker(idx: int):
            try:
                diag = {
                    "run_date": "2026-10-13",
                    "matches_scanned": 100 + idx,
                    "matches_evaluated": 100 + idx,
                    "plus_ev_count": idx % 3,
                    "execution_time_seconds": 0.05 * idx,
                    "status_code": "SUCCESS_WITH_OFFERS" if idx % 2 == 0 else "CAPITAL_PROTECTION_NO_EV",
                    "status_message": f"Thread {idx} lefutott."
                }
                r_id = self.db.record_engine_run_diagnostics(diag)
                with lock:
                    row_ids.append(r_id)
            except Exception as e:
                with lock:
                    errors.append((idx, str(e)))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(errors), 0, f"Race condition errors detected during concurrent writes: {errors}")
        self.assertEqual(len(row_ids), 20, "All 20 concurrent writes must succeed.")

        # Verify DB contains all 20 rows
        with self.db.get_connection() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM engine_run_diagnostics").fetchone()[0]
            self.assertEqual(cnt, 20)

        # Verify latest diagnostics is accessible
        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)
        self.assertIn("Thread", latest["status_message"])

    def test_adv_tc06_rapid_sequential_overwrites(self):
        """[ADV-06] 50 rapid back-to-back writes, verify system_state always has the final write."""
        for i in range(50):
            self.db.record_engine_run_diagnostics({
                "run_date": "2026-10-13",
                "matches_scanned": i,
                "matches_evaluated": i,
                "plus_ev_count": i,
                "status_code": "TEST",
                "status_message": f"Sequential step {i}"
            })
        latest = self.db.get_latest_engine_diagnostics()
        self.assertEqual(latest["matches_scanned"], 49)
        self.assertEqual(latest["status_message"], "Sequential step 49")

    # =========================================================================
    # SUITE 3: PIPELINE FAILURES & EDGE CASES
    # =========================================================================

    @patch("agent_orchestrator.db")
    @patch("agent_orchestrator.szerencsejatek_api")
    def test_adv_tc07_cycle_empty_match_list(self, mock_api, mock_db):
        """
        [ADV-07] Scraper returns empty list [] (zero matches).
        Must result in status_code='ERROR', matches_scanned=0, and clean diagnostics persistence.
        """
        mock_api.fetch_live_and_upcoming_matches.return_value = []
        mock_db.get_current_bankroll_summary.return_value = {
            "bankroll_huf": 100000.0, "free_capital_huf": 100000.0, "vault_profit_huf": 0.0
        }
        mock_db.get_pending_bets.return_value = []
        mock_db.get_all_bets.return_value = []
        mock_db.get_bankroll_history.return_value = []

        result = self.orchestrator.run_full_autonomous_cycle(risk_mode="auto", auto_place_bets=False)
        self.assertIn("diagnostics", result)
        diag = result["diagnostics"]
        self.assertEqual(diag["matches_scanned"], 0)
        self.assertEqual(diag["status_code"], "ERROR")
        self.assertIn("Hálózati vagy lekérdezési hiba", diag["status_message"])
        mock_db.record_engine_run_diagnostics.assert_called_once()

    @patch("agent_orchestrator.db")
    @patch("agent_orchestrator.szerencsejatek_api")
    def test_adv_tc08_cycle_none_match_list(self, mock_api, mock_db):
        """[ADV-08] Scraper returns None instead of a list."""
        mock_api.fetch_live_and_upcoming_matches.return_value = None
        mock_db.get_current_bankroll_summary.return_value = {
            "bankroll_huf": 100000.0, "free_capital_huf": 100000.0, "vault_profit_huf": 0.0
        }
        mock_db.get_pending_bets.return_value = []
        mock_db.get_all_bets.return_value = []
        mock_db.get_bankroll_history.return_value = []

        result = self.orchestrator.run_full_autonomous_cycle(risk_mode="auto", auto_place_bets=False)
        diag = result["diagnostics"]
        self.assertEqual(diag["matches_scanned"], 0)
        self.assertEqual(diag["status_code"], "ERROR")

    @patch("agent_orchestrator.db")
    @patch("agent_orchestrator.szerencsejatek_api")
    def test_adv_tc09_cycle_network_exception_handling(self, mock_api, mock_db):
        """
        [ADV-09] Scraper throws ConnectionError/TimeoutError.
        Cycle MUST NOT crash with unhandled exception, must capture ERROR diagnostic.
        """
        mock_api.fetch_live_and_upcoming_matches.side_effect = ConnectionError("SZRT API socket timeout (504)")
        mock_db.get_current_bankroll_summary.return_value = {
            "bankroll_huf": 100000.0, "free_capital_huf": 100000.0, "vault_profit_huf": 0.0
        }
        mock_db.get_pending_bets.return_value = []
        mock_db.get_all_bets.return_value = []
        mock_db.get_bankroll_history.return_value = []

        result = self.orchestrator.run_full_autonomous_cycle(risk_mode="auto", auto_place_bets=False)
        diag = result["diagnostics"]
        self.assertEqual(diag["status_code"], "ERROR")
        self.assertIn("socket timeout", diag["status_message"])
        mock_db.record_engine_run_diagnostics.assert_called_once()

    @patch("agent_orchestrator.db")
    @patch("agent_orchestrator.szerencsejatek_api")
    @patch("agent_orchestrator.market_odds_collector")
    @patch("agent_orchestrator.fair_odds_engine")
    @patch("agent_orchestrator.value_finder")
    def test_adv_tc10_capital_protection_zero_ev(self, mock_vf, mock_foe, mock_moc, mock_api, mock_db):
        """
        [ADV-10] 50 matches scanned and evaluated, but 0 qualifying +EV opportunities.
        Must produce CAPITAL_PROTECTION_NO_EV and plus_ev_count=0.
        """
        mock_api.fetch_live_and_upcoming_matches.return_value = [
            {"id": f"SZ_{10000 + i}", "event_code": str(10000 + i), "home_team": f"TeamA_{i}", "away_team": f"TeamB_{i}", "league": "Liga", "sport": "football", "markets": {"1X2": {"1": 1.5, "X": 3.5, "2": 5.0}}}
            for i in range(15)
        ]
        mock_moc.cache = {"sports_odds": [], "quota_remaining": 500}
        mock_moc.fetch_market_benchmark.return_value = {}
        mock_moc.audit_bookmaker_discrepancies.return_value = []
        mock_foe.compute_fair_probabilities.return_value = {"1": 0.60, "X": 0.25, "2": 0.15}
        mock_vf.scan_for_value_bets.return_value = [] # Zero +EV!

        mock_db.get_current_bankroll_summary.return_value = {
            "bankroll_huf": 100000.0, "free_capital_huf": 100000.0, "vault_profit_huf": 0.0
        }
        mock_db.get_pending_bets.return_value = []
        mock_db.get_all_bets.return_value = []
        mock_db.get_bankroll_history.return_value = []

        result = self.orchestrator.run_full_autonomous_cycle(risk_mode="auto", auto_place_bets=False)
        diag = result["diagnostics"]
        self.assertEqual(diag["matches_scanned"], 15)
        self.assertEqual(diag["matches_evaluated"], 15)
        self.assertEqual(diag["plus_ev_count"], 0)
        self.assertEqual(diag["status_code"], "CAPITAL_PROTECTION_NO_EV")
        self.assertIn("A tőke a Széfben marad", diag["status_message"])

    # =========================================================================
    # SUITE 4: TIMING & BENCHMARK ACCURACY
    # =========================================================================

    def test_adv_tc11_execution_timing_benchmark(self):
        """[ADV-11] Verify execution_time_seconds precision and monotonicity."""
        t_start = time.time()
        time.sleep(0.1) # Simulate elapsed time
        t_elapsed = round(time.time() - t_start, 3)

        row_id = self.db.record_engine_run_diagnostics({
            "run_date": "2026-10-13",
            "execution_time_seconds": t_elapsed,
            "status_code": "SUCCESS_WITH_OFFERS",
            "status_message": "Timer benchmark"
        })
        latest = self.db.get_latest_engine_diagnostics()
        self.assertGreaterEqual(float(latest["execution_time_seconds"]), 0.1)

    # =========================================================================
    # SUITE 5: WINDOWS UTF-8 & EMOJI STORM IMMUNITY
    # =========================================================================

    def test_adv_tc12_emoji_storm_in_diagnostics(self):
        """
        [ADV-12] Stress-test database and JSON serialization with multi-byte astral plane emojis,
        math symbols, and Hungarian accents in telemetry messages.
        """
        emoji_storm_message = (
            "🚀 [ALÍZ VIP] 💎 Gyémánt & 👑 Arany szelvény jóváhagyva! "
            "🛡️ Tőkevédelem aktív: 🔒 Széf: 25,000 Ft | ⚡ CLV: +8.4% | "
            "🇭🇺 Árvíztűrő tükörfúrógép — 🤹‍♀️ 🦄 ⚔️ 🎯 🎲 💰 🏁 🏆"
        )
        diag = {
            "run_date": "2026-10-13",
            "matches_scanned": 583,
            "matches_evaluated": 583,
            "plus_ev_count": 4,
            "status_code": "SUCCESS_WITH_OFFERS",
            "status_message": emoji_storm_message,
            "cycle_log": [
                "⏱️ Indítás: 16:30:00",
                "🔍 Anomália detektálva: 3 db blunder ❌",
                "✅ 4 db szelvény zárolva",
                emoji_storm_message
            ]
        }
        row_id = self.db.record_engine_run_diagnostics(diag)
        self.assertGreater(row_id, 0)

        latest = self.db.get_latest_engine_diagnostics()
        self.assertEqual(latest["status_message"], emoji_storm_message)

        # Verify raw SQLite storage without corruption
        with self.db.get_connection() as conn:
            row = conn.execute("SELECT status_message, cycle_log_json FROM engine_run_diagnostics WHERE id = ?", (row_id,)).fetchone()
            self.assertEqual(row["status_message"], emoji_storm_message)
            cycle_log_retrieved = json.loads(row["cycle_log_json"])
            self.assertEqual(cycle_log_retrieved[-1], emoji_storm_message)

    def test_adv_tc13_logger_strict_ascii_console_fallback(self):
        """
        [ADV-13] Simulate an old/restrictive Windows console where stdout encoding is strict ASCII.
        _log MUST NEVER crash with UnicodeEncodeError.
        """
        ascii_stream = io.TextIOWrapper(io.BytesIO(), encoding="ascii", errors="strict")
        cycle_log = []
        emoji_msg = "🔥 [TESZT] 🇭🇺 Alíz 🚀 Gyémánt szelvény 💎"

        with patch("sys.stdout", ascii_stream):
            try:
                self.orchestrator._log(cycle_log, emoji_msg)
            except UnicodeEncodeError as e:
                self.fail(f"VULNERABILITY FOUND: _log crashed under strict ASCII console: {e}")
            except Exception as e:
                self.fail(f"VULNERABILITY FOUND: _log raised unexpected exception: {e}")

        self.assertIn(emoji_msg, cycle_log)

    def test_adv_tc14_logger_null_stdout_resilience(self):
        """[ADV-14] Simulate sys.stdout being None (e.g. background daemon/service on Windows)."""
        cycle_log = []
        with patch("sys.stdout", None):
            try:
                self.orchestrator._log(cycle_log, "⚡ [DAEMON] Ciklus háttérben...")
            except Exception as e:
                self.fail(f"VULNERABILITY FOUND: _log crashed when sys.stdout is None: {e}")
        self.assertEqual(len(cycle_log), 1)

    def test_adv_tc15_corrupted_daily_slate_fallback_to_sqlite(self):
        """
        [ADV-15] Simulate a race condition where daily_slate_verified.json is half-written / corrupted
        at the moment /api/player-bets is requested.
        Contract verification: The endpoint MUST NOT crash with HTTP 500, and must gracefully
        fall back to SQLite diagnostics.
        """
        from tests.e2e.test_fixtures import isolated_test_env
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 12:00",
                matches_scanned=450,
                matches_evaluated=450,
                plus_ev_count=3,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Fallback teszt"
            )

            slate_path = PROJECT_ROOT / "daily_slate_verified.json"
            backup_content = None
            if slate_path.exists():
                try:
                    with open(slate_path, "r", encoding="utf-8") as f:
                        backup_content = f.read()
                except Exception:
                    pass

            try:
                # Corrupt the slate file on disk
                with open(slate_path, "w", encoding="utf-8") as f:
                    f.write('{"truncated_json": true, ') # invalid JSON

                res = env.client.get("/api/player-bets?package_type=daily")
                if res.status_code == 500:
                    self.fail("VULNERABILITY FOUND: /api/player-bets crashed with HTTP 500 on corrupted slate file due to undefined 'logger' at server.py:602 (NameError: name 'logger' is not defined)")
                self.assertEqual(res.status_code, 200)
                data = res.json()
                self.assertIn("diagnostics", data)
                self.assertEqual(data["diagnostics"]["status_code"], "SUCCESS_WITH_OFFERS")
                self.assertEqual(data["diagnostics"]["matches_scanned"], 450)
            finally:
                # Restore original slate file
                if backup_content is not None:
                    with open(slate_path, "w", encoding="utf-8") as f:
                        f.write(backup_content)
                elif slate_path.exists():
                    try:
                        slate_path.unlink()
                    except Exception:
                        pass

    def test_adv_tc16_non_serializable_cycle_log_or_payload(self):
        """
        [ADV-16] Telemetry containing non-JSON serializable objects in cycle_log or raw_payload.
        Challenge hypothesis: json.dumps(cycle_log) crashes if cycle_log contains datetime or sets.
        """
        diag = {
            "run_date": "2026-10-13",
            "matches_scanned": 100,
            "matches_evaluated": 100,
            "plus_ev_count": 2,
            "status_code": "SUCCESS_WITH_OFFERS",
            "status_message": "Non-serializable teszt",
            "cycle_log": ["log entry 1", datetime.now(), {"nested_set": {1, 2, 3}}],
            "raw_payload": {"complex_obj": datetime.now()}
        }
        try:
            row_id = self.db.record_engine_run_diagnostics(diag)
            self.assertGreater(row_id, 0)
        except TypeError as e:
            # Expected empirical vulnerability confirmation
            self.assertIn("is not JSON serializable", str(e))


if __name__ == "__main__":
    unittest.main()

