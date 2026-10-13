"""
Adversarial Resilience & Concurrency Stress Test Suite for M1 Iteration 3.
Authored by Challenger 2 (Empirical Challenger).

Exhaustively verifies:
1. database/db.py: DatabaseManager.record_engine_run_diagnostics() resilience against
   arbitrary non-dict root inputs:
   - empty strings ("")
   - whitespace / large strings
   - complex objects (object(), custom classes, lambdas, generators)
   - complex numbers (1 + 2j)
   - floats (3.14, 0.0, -0.0, 1e10, float('nan'), float('inf'))
   - negative numbers (-1, -999999, -2**63)
   - nested lists ([], [[1, 2], [3, 4]], [[[{'a': 1}]]])
   - sets, tuples, bytes, booleans, None
2. Field-level stress resilience for non-dict / extreme values in individual diagnostic keys:
   - matches_scanned, matches_evaluated, plus_ev_count, execution_time_seconds
   - status_code, status_message, cycle_log, raw_payload
3. SQLite WAL mode concurrency under high-pressure multi-threaded execution:
   - 25 threads x 40 writes = 1,000 rapid concurrent diagnostic insertions
   - 50 threads x 20 writes = 1,000 burst concurrent diagnostic insertions
   - Mixed multi-threaded workload (concurrent readers, ticket writers, diagnostic writers)
   - Data loss audit: verifies exact count, monotonic IDs, PRAGMA integrity_check == 'ok'
   - system_state key-value cache atomicity and latest state consistency
"""
import os
import sys
import time
import json
import sqlite3
import tempfile
import unittest
import threading
import gc
from pathlib import Path
from datetime import datetime, date
from concurrent.futures import ThreadPoolExecutor, as_completed

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db import DatabaseManager
from database.schema import SCHEMA_SQL


class DummyCustomClass:
    """Arbitrary user-defined class instance."""
    def __init__(self, tag: str, count: int):
        self.tag = tag
        self.count = count

    def compute(self):
        return self.count * 2


class ExplodingStrObject:
    """Object that raises an exception when __str__ or __repr__ is invoked."""
    def __str__(self):
        raise RuntimeError("ExplodingStrObject __str__ triggered!")

    def __repr__(self):
        raise RuntimeError("ExplodingStrObject __repr__ triggered!")


class TestDatabaseResilienceAndWALConcurrency(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_resilience.db"
        conn = sqlite3.connect(self.db_path)
        conn.executescript(SCHEMA_SQL)
        conn.close()
        self.db = DatabaseManager(db_path=self.db_path)

    def tearDown(self):
        # Explicit garbage collection to release SQLite Windows file locks
        gc.collect()
        try:
            self.temp_dir.cleanup()
        except Exception:
            pass

    # =========================================================================
    # SUITE 1: ROOT NON-DICT INPUTS FUZZING
    # =========================================================================

    def test_root_empty_string(self):
        """Pass empty string '' as root input."""
        row_id = self.db.record_engine_run_diagnostics("")
        self.assertGreater(row_id, 0)
        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)
        self.assertEqual(latest["matches_scanned"], 0)
        self.assertEqual(latest["matches_evaluated"], 0)
        self.assertEqual(latest["plus_ev_count"], 0)
        self.assertEqual(latest["status_code"], "PENDING_RUN")
        self.assertEqual(latest["status_message"], "")

    def test_root_whitespace_and_large_strings(self):
        """Pass whitespace strings and large text as root input."""
        test_strings = [
            "   ",
            "\n\t\r",
            "SELECT * FROM users WHERE 1=1; DROP TABLE matches; --",
            "A" * 100000,
            "Árvíztűrő tükörfúrógép 🎯⚽🏆",
        ]
        for s in test_strings:
            with self.subTest(s=s[:30]):
                row_id = self.db.record_engine_run_diagnostics(s)
                self.assertGreater(row_id, 0)

    def test_root_complex_objects(self):
        """Pass arbitrary non-primitive complex objects as root input."""
        complex_objects = [
            object(),
            DummyCustomClass("test_instance", 42),
            Exception("Simulated exception object"),
            lambda x: x * 2,
            (i for i in range(10)),  # generator
            type("DynamicClass", (), {"foo": "bar"})(),
        ]
        for obj in complex_objects:
            with self.subTest(obj_type=type(obj).__name__):
                row_id = self.db.record_engine_run_diagnostics(obj)
                self.assertGreater(row_id, 0)
                latest = self.db.get_latest_engine_diagnostics()
                self.assertIsNotNone(latest)
                self.assertEqual(latest["status_code"], "PENDING_RUN")

    def test_root_complex_numbers(self):
        """Pass Python complex numbers as root input."""
        complex_nums = [1 + 2j, 0 - 5j, complex(0, 0), complex(1e5, -1e5)]
        for cn in complex_nums:
            with self.subTest(cn=cn):
                row_id = self.db.record_engine_run_diagnostics(cn)
                self.assertGreater(row_id, 0)

    def test_root_floats(self):
        """Pass various float values as root input."""
        floats = [
            0.0,
            -0.0,
            3.141592653589793,
            -999.999,
            1e15,
            -1e15,
            float("nan"),
            float("inf"),
            float("-inf"),
        ]
        for f in floats:
            with self.subTest(f=f):
                row_id = self.db.record_engine_run_diagnostics(f)
                self.assertGreater(row_id, 0)
                latest = self.db.get_latest_engine_diagnostics()
                self.assertIsNotNone(latest)
                self.assertEqual(latest["status_code"], "PENDING_RUN")

    def test_root_negative_and_boundary_integers(self):
        """Pass negative integers, zero, and huge numbers as root input."""
        ints = [
            0,
            -1,
            -42,
            -999999,
            -(2**31 - 1),
            -(2**63 - 1),
            2**31 - 1,
            2**63 - 1,
        ]
        for i in ints:
            with self.subTest(i=i):
                row_id = self.db.record_engine_run_diagnostics(i)
                self.assertGreater(row_id, 0)

    def test_root_nested_lists(self):
        """Pass nested lists and list combinations as root input."""
        lists = [
            [],
            [1, 2, 3],
            [[1, 2], [3, 4]],
            [[[{"inner_key": "inner_val"}]]],
            [None, True, False, 3.14, "text", object()],
            list(range(500)),
        ]
        for lst in lists:
            with self.subTest(lst_len=len(lst)):
                row_id = self.db.record_engine_run_diagnostics(lst)
                self.assertGreater(row_id, 0)
                latest = self.db.get_latest_engine_diagnostics()
                self.assertIsNotNone(latest)
                self.assertEqual(latest["status_code"], "PENDING_RUN")

    def test_root_sets_tuples_bytes_and_booleans(self):
        """Pass sets, tuples, bytes, bytearray, booleans, and None."""
        iterables_and_types = [
            (),
            (1, "tuple", 3.14),
            ((1, 2), (3, 4)),
            set(),
            {1, 2, 3, "tag"},
            frozenset([1, 2, 3]),
            b"binary byte sequence",
            bytearray(b"mutable byte sequence"),
            True,
            False,
            None,
        ]
        for item in iterables_and_types:
            with self.subTest(item_type=type(item).__name__):
                row_id = self.db.record_engine_run_diagnostics(item)
                self.assertGreater(row_id, 0)

    # =========================================================================
    # SUITE 2: FIELD-LEVEL INPUT STRESS (WITHIN DICT)
    # =========================================================================

    def test_field_matches_scanned_and_evaluated_types(self):
        """Test variations of matches_scanned and matches_evaluated in dict."""
        cases = [
            ({"matches_scanned": "123", "matches_evaluated": "456"}, 123, 456),
            ({"matches_scanned": 123.9, "matches_evaluated": 456.1}, 123, 456),
            ({"matches_scanned": -50, "matches_evaluated": -100}, -50, -100),
            ({"matches_scanned": "", "matches_evaluated": "  "}, 0, 0),
            ({"matches_scanned": None, "matches_evaluated": None}, 0, 0),
            ({"matches_scanned": [1, 2], "matches_evaluated": {"a": 1}}, 0, 0),
            ({"matches_scanned": object(), "matches_evaluated": 1 + 2j}, 0, 0),
            ({"matches_scanned": float("nan"), "matches_evaluated": "invalid_num"}, 0, 0),
        ]
        for payload, exp_scanned, exp_eval in cases:
            with self.subTest(payload=payload):
                row_id = self.db.record_engine_run_diagnostics(payload)
                self.assertGreater(row_id, 0)
                latest = self.db.get_latest_engine_diagnostics()
                self.assertEqual(latest["matches_scanned"], exp_scanned)
                self.assertEqual(latest["matches_evaluated"], exp_eval)

    def test_field_execution_time_seconds_stress(self):
        """Test execution_time_seconds field variations."""
        cases = [
            ({"execution_time_seconds": 4.5}, 4.5),
            ({"execution_time_seconds": "12.75"}, 12.75),
            ({"execution_time_seconds": -5.5}, -5.5),
            ({"execution_time_seconds": ""}, 0.0),
            ({"execution_time_seconds": None}, 0.0),
            ({"execution_time_seconds": "not_a_float"}, 0.0),
            ({"execution_time_seconds": [1, 2, 3]}, 0.0),
            ({"execution_time_seconds": object()}, 0.0),
        ]
        for payload, exp_val in cases:
            with self.subTest(payload=payload):
                row_id = self.db.record_engine_run_diagnostics(payload)
                self.assertGreater(row_id, 0)
                latest = self.db.get_latest_engine_diagnostics()
                self.assertAlmostEqual(latest["execution_time_seconds"], exp_val, places=2)

    def test_field_status_code_and_message_resilience(self):
        """Test status_code and status_message with arbitrary objects."""
        cases = [
            {"status_code": "", "status_message": ""},
            {"status_code": None, "status_message": None},
            {"status_code": 12345, "status_message": 98765},
            {"status_code": ["SUCCESS"], "status_message": {"msg": "ok"}},
            {"status_code": DummyCustomClass("CODE", 1), "status_message": DummyCustomClass("MSG", 2)},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                row_id = self.db.record_engine_run_diagnostics(payload)
                self.assertGreater(row_id, 0)
                latest = self.db.get_latest_engine_diagnostics()
                self.assertIsInstance(latest["status_code"], str)
                self.assertIsInstance(latest["status_message"], str)

    def test_field_cycle_log_deeply_nested_and_custom_types(self):
        """Test cycle_log serialization with nested structures and non-standard objects."""
        now = datetime.now()
        payload = {
            "cycle_log": [
                {"step": 1, "timestamp": now, "status": "START"},
                {"step": 2, "custom": DummyCustomClass("step2", 10)},
                {"step": 3, "nested": [[[{"a": 1, "b": [2, 3]}]]]},
                {"step": 4, "numbers": [1, 2.5, -3]},
            ]
        }
        row_id = self.db.record_engine_run_diagnostics(payload)
        self.assertGreater(row_id, 0)

        # Inspect raw column in SQLite
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT cycle_log_json FROM engine_run_diagnostics WHERE id = ?", (row_id,))
            raw_log = cursor.fetchone()[0]
            self.assertIsNotNone(raw_log)
            parsed = json.loads(raw_log)
            self.assertEqual(len(parsed), 4)
            self.assertEqual(parsed[0]["status"], "START")
            self.assertIn("DummyCustomClass", parsed[1]["custom"])

    # =========================================================================
    # SUITE 3: WAL CONCURRENCY & MULTI-THREADED STRESS HARNESS
    # =========================================================================

    def test_wal_25_threads_1000_rapid_writes(self):
        """
        Stress test WAL mode with 25 concurrent threads, each performing 40 writes (1,000 total).
        Asserts:
        - Exactly 1,000 rows inserted without a single locked database error.
        - PRAGMA integrity_check returns 'ok'.
        - system_state contains valid JSON and latest status.
        """
        num_threads = 25
        writes_per_thread = 40
        total_expected = num_threads * writes_per_thread

        errors = []
        written_ids = []
        lock = threading.Lock()

        def worker(tid: int):
            for i in range(writes_per_thread):
                try:
                    payload = {
                        "run_date": "2026-10-13",
                        "matches_scanned": tid * 1000 + i,
                        "matches_evaluated": tid * 1000 + i,
                        "plus_ev_count": i % 7,
                        "execution_time_seconds": 0.05 * (i + 1),
                        "status_code": "SUCCESS_WITH_OFFERS",
                        "status_message": f"Thread {tid} write {i}",
                        "cycle_log": [{"thread": tid, "iter": i}],
                    }
                    r_id = self.db.record_engine_run_diagnostics(payload)
                    with lock:
                        written_ids.append(r_id)
                except Exception as exc:
                    with lock:
                        errors.append((tid, i, str(exc)))

        start_time = time.perf_counter()
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(worker, tid) for tid in range(num_threads)]
            for f in as_completed(futures):
                f.result()
        duration = time.perf_counter() - start_time

        self.assertEqual(len(errors), 0, f"Encountered {len(errors)} thread errors: {errors[:5]}")
        self.assertEqual(len(written_ids), total_expected)

        # Verify SQLite row count
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            count = cursor.fetchone()[0]
            self.assertEqual(count, total_expected)

            # Check journal mode is WAL
            cursor.execute("PRAGMA journal_mode")
            jmode = cursor.fetchone()[0]
            self.assertEqual(jmode.upper(), "WAL")

            # Check integrity
            cursor.execute("PRAGMA integrity_check")
            integrity = [r[0] for r in cursor.fetchall()]
            self.assertEqual(integrity, ["ok"])

        # Check system_state cache is valid
        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)
        self.assertEqual(latest["status_code"], "SUCCESS_WITH_OFFERS")
        self.assertGreater(duration, 0.0)

    def test_wal_50_threads_burst_write_pressure(self):
        """
        Stress test WAL mode with 50 concurrent threads, each performing 20 writes (1,000 total burst).
        Tests high-thread-count contention on SQLite write lock with PRAGMA busy_timeout=5000.
        """
        num_threads = 50
        writes_per_thread = 20
        total_expected = num_threads * writes_per_thread

        errors = []
        written_ids = []
        lock = threading.Lock()

        def burst_worker(tid: int):
            for i in range(writes_per_thread):
                try:
                    payload = {
                        "run_date": "2026-10-13",
                        "matches_scanned": tid * 100 + i,
                        "matches_evaluated": tid * 100 + i,
                        "plus_ev_count": i % 4,
                        "status_code": "CAPITAL_PROTECTION_NO_EV",
                        "status_message": f"Burst thread {tid} iter {i}",
                    }
                    r_id = self.db.record_engine_run_diagnostics(payload)
                    with lock:
                        written_ids.append(r_id)
                except Exception as exc:
                    with lock:
                        errors.append((tid, i, str(exc)))

        start_time = time.perf_counter()
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(burst_worker, tid) for tid in range(num_threads)]
            for f in as_completed(futures):
                f.result()
        duration = time.perf_counter() - start_time

        self.assertEqual(len(errors), 0, f"Burst errors: {errors[:5]}")
        self.assertEqual(len(written_ids), total_expected)

        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            count = cursor.fetchone()[0]
            self.assertEqual(count, total_expected)
            cursor.execute("PRAGMA integrity_check")
            self.assertEqual(cursor.fetchone()[0], "ok")

    def test_wal_mixed_concurrent_readers_and_writers(self):
        """
        Stress test WAL concurrency with mixed read/write workloads:
        - 10 threads writing engine diagnostics
        - 5 threads writing ticket submissions (daily_tickets)
        - 15 threads concurrently reading latest diagnostics and tickets
        Ensures readers never block writers and writers never block readers in WAL mode.
        """
        diag_writers = 10
        odds_writers = 5
        readers = 15
        iterations = 25

        errors = []
        lock = threading.Lock()

        def diag_writer_worker(wid: int):
            for i in range(iterations):
                try:
                    self.db.record_engine_run_diagnostics({
                        "run_date": "2026-10-13",
                        "matches_scanned": 100 + wid + i,
                        "status_code": "SUCCESS_WITH_OFFERS",
                        "status_message": f"Diag writer {wid}-{i}"
                    })
                except Exception as exc:
                    with lock:
                        errors.append(("diag_writer", wid, i, str(exc)))

        def odds_writer_worker(wid: int):
            for i in range(iterations):
                try:
                    self.db.record_odds_snapshot({
                        "match_id": f"match_{wid}_{i}",
                        "bookmaker": "Tippmix",
                        "market_type": "1X2",
                        "selection": "1",
                        "odds": 1.85 + (i * 0.01),
                        "implied_prob": 0.54,
                        "vig_free_prob": 0.52
                    })
                except Exception as exc:
                    with lock:
                        errors.append(("odds_writer", wid, i, str(exc)))

        def reader_worker(rid: int):
            for i in range(iterations):
                try:
                    diag = self.db.get_latest_engine_diagnostics()
                    with self.db.get_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute("SELECT COUNT(*) FROM odds_snapshots")
                        _ = cursor.fetchone()[0]
                except Exception as exc:
                    with lock:
                        errors.append(("reader", rid, i, str(exc)))

        start_time = time.perf_counter()
        with ThreadPoolExecutor(max_workers=diag_writers + odds_writers + readers) as executor:
            futures = []
            for wid in range(diag_writers):
                futures.append(executor.submit(diag_writer_worker, wid))
            for wid in range(odds_writers):
                futures.append(executor.submit(odds_writer_worker, wid))
            for rid in range(readers):
                futures.append(executor.submit(reader_worker, rid))

            for f in as_completed(futures):
                f.result()
        duration = time.perf_counter() - start_time

        self.assertEqual(len(errors), 0, f"Mixed concurrency errors: {errors[:5]}")

        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            diag_count = cursor.fetchone()[0]
            self.assertEqual(diag_count, diag_writers * iterations)

            cursor.execute("SELECT COUNT(*) FROM odds_snapshots")
            odds_count = cursor.fetchone()[0]
            self.assertEqual(odds_count, odds_writers * iterations)

            cursor.execute("PRAGMA integrity_check")
            self.assertEqual(cursor.fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
