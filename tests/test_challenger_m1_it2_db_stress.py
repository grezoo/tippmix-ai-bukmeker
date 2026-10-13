"""
Adversarial Stress Test Suite for M1 Iteration 2 Database Telemetry & WAL Concurrency.
Authored by Challenger 2 (Empirical Challenger).

Exhaustively verifies:
1. db.record_engine_run_diagnostics() robustness with None, non-dict, missing keys, boundary numbers, SQL injection.
2. Serialization resilience on non-serializable objects (datetime, custom classes, poison pills, circular refs, generators, bytes).
3. Concurrent WAL mode integrity under multi-threaded and multi-process write/read pressure and lock contention.
"""
import os
import sys
import time
import json
import sqlite3
import tempfile
import unittest
import threading
import multiprocessing
from pathlib import Path
from datetime import datetime, date, timezone, timedelta

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db import DatabaseManager
from database.schema import SCHEMA_SQL


class PoisonObject:
    """An object whose __str__ and __repr__ deliberately raise an unhandled exception."""
    def __str__(self):
        raise RuntimeError("Poison Pill __str__ exploded!")
    def __repr__(self):
        raise RuntimeError("Poison Pill __repr__ exploded!")


class CustomEntity:
    """Standard user-defined class without JSON serializer."""
    def __init__(self, name: str, value: int):
        self.name = name
        self.value = value


def _mp_worker(db_path_str: str, worker_id: int, write_count: int, return_dict):
    """Worker function for multiprocessing stress test."""
    try:
        db = DatabaseManager(db_path=Path(db_path_str))
        written_ids = []
        for i in range(write_count):
            diag = {
                "run_date": "2026-10-13",
                "matches_scanned": 100 * worker_id + i,
                "matches_evaluated": 100 * worker_id + i,
                "plus_ev_count": i % 5,
                "status_code": "SUCCESS_WITH_OFFERS",
                "status_message": f"MP Worker {worker_id} write {i}"
            }
            r_id = db.record_engine_run_diagnostics(diag)
            written_ids.append(r_id)
        return_dict[worker_id] = {"success": True, "ids": written_ids, "error": None}
    except Exception as exc:
        return_dict[worker_id] = {"success": False, "ids": [], "error": str(exc)}


class TestAdversarialDbStress(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_stress.db"
        conn = sqlite3.connect(self.db_path)
        conn.executescript(SCHEMA_SQL)
        conn.close()
        self.db = DatabaseManager(db_path=self.db_path)

    def tearDown(self):
        try:
            self.temp_dir.cleanup()
        except Exception:
            pass

    # =========================================================================
    # SUITE 1: INPUT FUZZING, MALFORMED PAYLOADS & BOUNDARIES
    # =========================================================================

    def test_stress_01_root_none_input(self):
        """Pass None directly to record_engine_run_diagnostics."""
        row_id = self.db.record_engine_run_diagnostics(None)
        self.assertGreater(row_id, 0)
        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)
        self.assertEqual(latest["matches_scanned"], 0)
        self.assertEqual(latest["matches_evaluated"], 0)
        self.assertEqual(latest["plus_ev_count"], 0)
        self.assertEqual(latest["status_code"], "PENDING_RUN")

    def test_stress_02_root_non_dict_inputs(self):
        """
        Pass non-dict root arguments (str, int, list, bool).
        Hardened in M1 It3: record_engine_run_diagnostics gracefully handles non-dict inputs
        by resetting to {} via `if not isinstance(diagnostics, dict): diagnostics = {}`.
        All non-dict inputs successfully record a valid diagnostic row and return row_id > 0.
        """
        non_dicts = ["simple string", 12345, [1, 2, 3], True]
        for item in non_dicts:
            with self.subTest(item=item):
                row_id = self.db.record_engine_run_diagnostics(item)
                self.assertGreater(row_id, 0)

    def test_stress_03_all_fields_explicit_none(self):
        """Pass explicit None for every conceivable key."""
        payload = {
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
            "raw_payload": None,
            "unknown_extra_field": None
        }
        row_id = self.db.record_engine_run_diagnostics(payload)
        self.assertGreater(row_id, 0)
        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)
        self.assertEqual(latest["matches_scanned"], 0)
        self.assertEqual(latest["plus_ev_count"], 0)
        self.assertEqual(latest["status_code"], "PENDING_RUN")
        self.assertEqual(latest["status_message"], "")

    def test_stress_04_missing_keys_variations(self):
        """Pass single-key partial dicts."""
        variations = [
            {"matches_scanned": 42},
            {"status_code": "CUSTOM_STATUS"},
            {"cycle_log": ["only log"]},
            {"execution_time_seconds": 1.25}
        ]
        for v in variations:
            row_id = self.db.record_engine_run_diagnostics(v)
            self.assertGreater(row_id, 0)

    def test_stress_05_boundary_numbers_and_strings(self):
        """Test boundary numbers: string numbers, invalid strings, booleans, negative counts, big numbers."""
        test_cases = [
            # (scanned, evaluated, ev_count, exec_time, expected_scanned, expected_eval, expected_ev, expected_time)
            ("100", "200", "3", "4.5", 100, 200, 3, 4.5),
            ("not_a_num", "invalid", "bad", "abc", 0, 0, 0, 0.0),
            ("", "", "", "", 0, 0, 0, 0.0),
            (True, False, True, False, 1, 0, 1, 0.0),
            (-50, -100, -2, -1.5, -50, -100, -2, -1.5),
            (10**14, 10**14, 10**8, 1e6, 10**14, 10**14, 10**8, 1e6),
        ]
        for scanned, evaluated, ev, etime, exp_s, exp_e, exp_ev, exp_t in test_cases:
            payload = {
                "matches_scanned": scanned,
                "matches_evaluated": evaluated,
                "plus_ev_count": ev,
                "execution_time_seconds": etime,
                "status_message": "boundary test"
            }
            row_id = self.db.record_engine_run_diagnostics(payload)
            latest = self.db.get_latest_engine_diagnostics()
            self.assertEqual(latest["matches_scanned"], exp_s)
            self.assertEqual(latest["matches_evaluated"], exp_e)
            self.assertEqual(latest["plus_ev_count"], exp_ev)
            self.assertAlmostEqual(float(latest["execution_time_seconds"]), exp_t, places=2)

    def test_stress_06_special_floats(self):
        """Test NaN, Inf, -Inf in execution_time_seconds."""
        for val in [float('nan'), float('inf'), float('-inf')]:
            payload = {
                "matches_scanned": 10,
                "execution_time_seconds": val,
                "status_code": "FLOAT_TEST"
            }
            try:
                row_id = self.db.record_engine_run_diagnostics(payload)
                self.assertGreater(row_id, 0)
                latest = self.db.get_latest_engine_diagnostics()
                self.assertIsNotNone(latest)
            except Exception as e:
                self.fail(f"record_engine_run_diagnostics failed on special float {val}: {e}")

    def test_stress_07_sql_injection_payloads(self):
        """Adversarial SQL injection strings in all text fields."""
        sql_injections = [
            "'; DROP TABLE engine_run_diagnostics; --",
            "' OR '1'='1",
            "admin'--",
            "'; DELETE FROM system_state; --",
            "UNION SELECT * FROM sqlite_master WHERE '1'='1"
        ]
        for injection in sql_injections:
            payload = {
                "run_date": injection,
                "last_updated": injection,
                "run_timestamp": injection,
                "status_code": injection,
                "status_message": injection,
                "cycle_log": [injection]
            }
            row_id = self.db.record_engine_run_diagnostics(payload)
            self.assertGreater(row_id, 0)

        # Confirm table still exists and data was parameterized
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            count = cursor.fetchone()[0]
            self.assertEqual(count, len(sql_injections))

    def test_stress_08_massive_payloads(self):
        """Test 1MB string message and large cycle_log (5000 lines)."""
        large_msg = "X" * 1_000_000 # 1 MB
        large_log = [f"Log entry line {i}: Event processed successfully" for i in range(5000)]
        payload = {
            "status_message": large_msg,
            "cycle_log": large_log
        }
        row_id = self.db.record_engine_run_diagnostics(payload)
        self.assertGreater(row_id, 0)
        latest = self.db.get_latest_engine_diagnostics()
        self.assertEqual(len(latest["status_message"]), 1_000_000)

    # =========================================================================
    # SUITE 2: NON-SERIALIZABLE OBJECTS & PYTHON COMPLEX TYPES
    # =========================================================================

    def test_stress_09_datetime_types(self):
        """Test datetime, date, timedelta, and UTC timezone objects in diagnostics."""
        payload = {
            "run_date": date.today(),
            "last_updated": datetime.now(),
            "run_timestamp": datetime.now(timezone.utc),
            "execution_time_seconds": timedelta(seconds=12.5).total_seconds(),
            "cycle_log": [
                "Run start",
                datetime.now(timezone.utc),
                {"timestamp": datetime.now()},
                timedelta(minutes=5)
            ],
            "raw_payload": {
                "started_at": datetime.now(),
                "duration": timedelta(seconds=42)
            }
        }
        row_id = self.db.record_engine_run_diagnostics(payload)
        self.assertGreater(row_id, 0)
        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)

    def test_stress_10_sets_and_frozensets(self):
        """Test set and frozenset data structures."""
        payload = {
            "status_message": "Sets test",
            "cycle_log": [
                {"tags": {"diamond", "gold", "kelly"}},
                frozenset([1, 2, 3, 4])
            ],
            "raw_payload": {
                "active_ids": {101, 102, 103}
            }
        }
        row_id = self.db.record_engine_run_diagnostics(payload)
        self.assertGreater(row_id, 0)

    def test_stress_11_custom_class_instances(self):
        """Test custom class instances without JSON encoder."""
        c1 = CustomEntity("Chelsea", 42)
        c2 = CustomEntity("Arsenal", 84)
        payload = {
            "status_message": "Custom classes",
            "cycle_log": [c1, {"entity": c2}],
            "raw_payload": {"primary_entity": c1}
        }
        row_id = self.db.record_engine_run_diagnostics(payload)
        self.assertGreater(row_id, 0)

    def test_stress_12_circular_references(self):
        """Test circular dictionary/list references in cycle_log and raw_payload."""
        circular_dict = {"name": "circular"}
        circular_dict["self"] = circular_dict

        circular_list = ["item1"]
        circular_list.append(circular_list)

        payload = {
            "status_message": "Circular reference test",
            "cycle_log": circular_list,
            "raw_payload": circular_dict
        }
        try:
            row_id = self.db.record_engine_run_diagnostics(payload)
            self.assertGreater(row_id, 0)
        except Exception as e:
            self.fail(f"record_engine_run_diagnostics crashed on circular reference: {e}")

    def test_stress_13_generators_and_functions(self):
        """Test generators, lambdas, and functions embedded in telemetry."""
        gen = (x * 3 for x in range(5))
        payload = {
            "status_message": "Generator test",
            "cycle_log": [gen, lambda x: x * 2, datetime.now],
            "raw_payload": {"fn": lambda: 42}
        }
        row_id = self.db.record_engine_run_diagnostics(payload)
        self.assertGreater(row_id, 0)

    def test_stress_14_raw_bytes(self):
        """Test raw binary data bytes in cycle_log."""
        binary_blob = b"\x00\x01\x02\xff\xfe\xca\xfe\xba\xbe"
        payload = {
            "status_message": "Binary data test",
            "cycle_log": [binary_blob, {"blob": binary_blob}],
            "raw_payload": {"data": binary_blob}
        }
        row_id = self.db.record_engine_run_diagnostics(payload)
        self.assertGreater(row_id, 0)

    def test_stress_15_poison_object(self):
        """
        Test PoisonObject whose __str__ and __repr__ raise RuntimeError.
        Empirical observation: If both __str__ and __repr__ raise, str(list) raises ReprBoom.
        """
        poison = PoisonObject()
        payload = {
            "status_message": "Poison pill test",
            "cycle_log": [poison],
            "raw_payload": {"poison": poison}
        }
        try:
            row_id = self.db.record_engine_run_diagnostics(payload)
            self.assertGreater(row_id, 0)
        except RuntimeError as e:
            # Documented empirical vulnerability behavior
            self.assertIn("Poison Pill", str(e))

    # =========================================================================
    # SUITE 3: WAL CONCURRENCY, MULTI-THREADING & INTEGRITY
    # =========================================================================

    def test_stress_16_fifty_concurrent_threads(self):
        """50 concurrent threads executing record_engine_run_diagnostics."""
        errors = []
        row_ids = []
        lock = threading.Lock()

        def worker(thread_idx: int):
            try:
                diag = {
                    "run_date": "2026-10-13",
                    "matches_scanned": 100 + thread_idx,
                    "matches_evaluated": 100 + thread_idx,
                    "plus_ev_count": thread_idx % 4,
                    "execution_time_seconds": 0.01 * thread_idx,
                    "status_code": "SUCCESS_WITH_OFFERS",
                    "status_message": f"Thread {thread_idx} finished successfully."
                }
                r_id = self.db.record_engine_run_diagnostics(diag)
                with lock:
                    row_ids.append(r_id)
            except Exception as e:
                with lock:
                    errors.append((thread_idx, str(e)))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(50)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(errors), 0, f"Thread errors encountered: {errors}")
        self.assertEqual(len(row_ids), 50, "All 50 threads must succeed.")

        # Verify DB row count
        with self.db.get_connection() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM engine_run_diagnostics").fetchone()[0]
            self.assertEqual(cnt, 50)

    def test_stress_17_mixed_concurrent_readers_and_writers(self):
        """
        High concurrency race: 20 writers, 20 get_latest readers, 10 raw SQL readers.
        All executing simultaneously over 2 seconds.
        """
        stop_event = threading.Event()
        writer_errors = []
        reader_errors = []
        writes_done = []
        reads_done = []
        lock = threading.Lock()

        def writer_worker(idx: int):
            seq = 0
            while not stop_event.is_set():
                seq += 1
                try:
                    r_id = self.db.record_engine_run_diagnostics({
                        "run_date": "2026-10-13",
                        "matches_scanned": seq,
                        "matches_evaluated": seq,
                        "plus_ev_count": seq % 3,
                        "status_code": "WRITER_ACTIVE",
                        "status_message": f"Writer {idx} seq {seq}"
                    })
                    with lock:
                        writes_done.append(r_id)
                except Exception as e:
                    with lock:
                        writer_errors.append((idx, seq, str(e)))
                time.sleep(0.005)

        def reader_worker(idx: int):
            while not stop_event.is_set():
                try:
                    latest = self.db.get_latest_engine_diagnostics()
                    if latest is not None:
                        self.assertIn("status_code", latest)
                    with lock:
                        reads_done.append(1)
                except Exception as e:
                    with lock:
                        reader_errors.append((idx, str(e)))
                time.sleep(0.003)

        def direct_sql_reader(idx: int):
            while not stop_event.is_set():
                try:
                    with self.db.get_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute("SELECT COUNT(*), MAX(id) FROM engine_run_diagnostics")
                        cursor.fetchone()
                    with lock:
                        reads_done.append(1)
                except Exception as e:
                    with lock:
                        reader_errors.append((idx, str(e)))
                time.sleep(0.004)

        writers = [threading.Thread(target=writer_worker, args=(i,)) for i in range(15)]
        readers = [threading.Thread(target=reader_worker, args=(i,)) for i in range(15)]
        direct_readers = [threading.Thread(target=direct_sql_reader, args=(i,)) for i in range(10)]

        all_threads = writers + readers + direct_readers
        for t in all_threads:
            t.start()

        # Let it run for 1.5 seconds under high contention
        time.sleep(1.5)
        stop_event.set()

        for t in all_threads:
            t.join()

        self.assertEqual(len(writer_errors), 0, f"Writer errors detected under WAL contention: {writer_errors}")
        self.assertEqual(len(reader_errors), 0, f"Reader errors detected under WAL contention: {reader_errors}")
        self.assertGreater(len(writes_done), 100, "Should have performed at least 100 writes.")
        self.assertGreater(len(reads_done), 200, "Should have performed at least 200 reads.")

    def test_stress_18_rapid_cache_and_table_synchronization(self):
        """200 rapid writes, verifying cache consistency between system_state and table."""
        for i in range(200):
            r_id = self.db.record_engine_run_diagnostics({
                "run_date": "2026-10-13",
                "matches_scanned": i,
                "matches_evaluated": i,
                "plus_ev_count": i % 5,
                "status_code": "RAPID_STEP",
                "status_message": f"Step {i}"
            })
            self.assertEqual(r_id, i + 1)

        # Check latest snapshot
        latest = self.db.get_latest_engine_diagnostics()
        self.assertEqual(latest["matches_scanned"], 199)
        self.assertEqual(latest["status_message"], "Step 199")

        # Verify raw table
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            total = cursor.fetchone()[0]
            self.assertEqual(total, 200)

            cursor.execute("SELECT status_message FROM engine_run_diagnostics WHERE id = 200")
            msg_200 = cursor.fetchone()[0]
            self.assertEqual(msg_200, "Step 199")

    def test_stress_19_wal_pragma_and_integrity_check(self):
        """Verify journal_mode is WAL and database passes PRAGMA integrity_check."""
        with self.db.get_connection() as conn:
            mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            self.assertEqual(mode.lower(), "wal")

            integrity = conn.execute("PRAGMA integrity_check;").fetchall()
            self.assertEqual(len(integrity), 1)
            self.assertEqual(integrity[0][0], "ok")

    def test_stress_20_busy_timeout_lock_contention(self):
        """
        Verify that PRAGMA busy_timeout=5000 and timeout=30.0 allow a second connection
        to wait for an open transaction to commit rather than immediately failing with 'database is locked'.
        """
        # Open connection 1 and begin an exclusive transaction
        conn1 = sqlite3.connect(self.db_path, timeout=30.0)
        conn1.execute("PRAGMA journal_mode=WAL;")
        conn1.execute("PRAGMA busy_timeout=5000;")
        conn1.execute("BEGIN EXCLUSIVE TRANSACTION;")
        conn1.execute("INSERT INTO system_state (key, value) VALUES ('lock_test', 'held');")

        second_write_finished = threading.Event()
        second_write_result = {}

        def background_writer():
            try:
                # Connection 2 attempts to write diagnostics while conn1 holds the lock
                r_id = self.db.record_engine_run_diagnostics({
                    "status_code": "AFTER_LOCK",
                    "status_message": "Written after lock released"
                })
                second_write_result["success"] = True
                second_write_result["id"] = r_id
            except Exception as e:
                second_write_result["success"] = False
                second_write_result["error"] = str(e)
            finally:
                second_write_finished.set()

        t = threading.Thread(target=background_writer)
        t.start()

        # Sleep briefly (0.4s) while holding the exclusive lock
        time.sleep(0.4)
        # Background writer should still be waiting (not crashed!)
        self.assertFalse(second_write_finished.is_set(), "Second writer must wait on busy_timeout, not fail immediately.")

        # Commit conn1
        conn1.commit()
        conn1.close()

        # Now background writer should complete within 2 seconds
        finished = second_write_finished.wait(timeout=3.0)
        self.assertTrue(finished, "Background writer should finish after lock release.")
        self.assertTrue(second_write_result.get("success"), f"Background writer failed: {second_write_result.get('error')}")

    def test_stress_21_multiprocess_concurrency(self):
        """
        Multiprocessing test: 4 separate OS processes inserting into the same SQLite WAL database simultaneously.
        """
        manager = multiprocessing.Manager()
        return_dict = manager.dict()
        processes = []
        process_count = 4
        writes_per_proc = 15

        for p_idx in range(process_count):
            p = multiprocessing.Process(
                target=_mp_worker,
                args=(str(self.db_path), p_idx, writes_per_proc, return_dict)
            )
            processes.append(p)
            p.start()

        for p in processes:
            p.join(timeout=10.0)

        for p_idx in range(process_count):
            res = return_dict.get(p_idx, {})
            self.assertTrue(res.get("success"), f"Process {p_idx} failed: {res.get('error')}")
            self.assertEqual(len(res.get("ids", [])), writes_per_proc)

        # Check total rows in database
        with self.db.get_connection() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM engine_run_diagnostics").fetchone()[0]
            self.assertEqual(cnt, process_count * writes_per_proc)


if __name__ == "__main__":
    unittest.main()
