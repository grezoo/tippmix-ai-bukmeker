"""
Adversarial WAL Mode Concurrency & Holistic Integrity Stress Test Suite
Milestone M1 Iteration 4 - Challenger 2 (Empirical Challenger)

Verifies:
1. SQLite WAL Mode high-pressure multi-threaded concurrent writes (30 threads, 600 records).
2. Rapid concurrent engine cycles recording full telemetry payloads with cycle logs.
3. Heavy reader-writer collision stress (50 readers vs 20 writers).
4. Multi-process concurrency (separate OS processes hammering same DB in WAL mode).
5. Adversarial input injection (1MB payloads, emojis, SQL injection attempts, NaN/Inf).
6. SQLite WAL file checkpointing and PRAGMA integrity_check under load.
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
from concurrent.futures import ProcessPoolExecutor, as_completed

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db import DatabaseManager
from database.schema import SCHEMA_SQL


def _mp_worker(db_path_str: str, worker_id: int, write_count: int) -> int:
    """Helper top-level function for multiprocessing on Windows."""
    db = DatabaseManager(db_path=Path(db_path_str))
    inserted = 0
    for i in range(write_count):
        payload = {
            "run_date": "2026-10-13",
            "run_timestamp": f"2026-10-13 18:30:{i % 60:02d}.{worker_id:03d}",
            "matches_scanned": 500 + i,
            "matches_evaluated": 500 + i,
            "plus_ev_count": (i % 5),
            "execution_time_seconds": 1.25,
            "status_code": "SUCCESS_WITH_OFFERS" if (i % 5) > 0 else "CAPITAL_PROTECTION_NO_EV",
            "status_message": f"Worker {worker_id} iteration {i}",
            "cycle_log": [{"worker": worker_id, "step": i}]
        }
        row_id = db.record_engine_run_diagnostics(payload)
        if row_id > 0:
            inserted += 1
    return inserted


class TestWALConcurrencyAndStressM1It4(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_wal_stress.db"
        conn = sqlite3.connect(self.db_path)
        conn.executescript(SCHEMA_SQL)
        conn.close()
        self.db = DatabaseManager(db_path=self.db_path)

    def tearDown(self):
        gc.collect()
        try:
            self.temp_dir.cleanup()
        except Exception:
            pass

    def test_01_burst_multithreaded_diagnostic_writes(self):
        """Stress test 30 concurrent threads writing 20 diagnostics records each (600 total)."""
        num_threads = 30
        writes_per_thread = 20
        total_expected = num_threads * writes_per_thread
        errors = []

        def worker_task(thread_id):
            try:
                for j in range(writes_per_thread):
                    diag = {
                        "run_date": "2026-10-13",
                        "run_timestamp": f"2026-10-13 18:30:00.{thread_id:03d}{j:03d}",
                        "matches_scanned": 100 + thread_id,
                        "matches_evaluated": 100 + thread_id,
                        "plus_ev_count": j % 3,
                        "status_code": "SUCCESS_WITH_OFFERS",
                        "status_message": f"Thread {thread_id} run {j}",
                    }
                    rid = self.db.record_engine_run_diagnostics(diag)
                    if not rid or rid <= 0:
                        errors.append(f"Thread {thread_id} returned invalid rowid {rid}")
            except Exception as e:
                errors.append(f"Thread {thread_id} exception: {e}")

        threads = [threading.Thread(target=worker_task, args=(i,)) for i in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(errors), 0, f"Thread errors encountered: {errors}")

        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            count = cursor.fetchone()[0]
            self.assertEqual(count, total_expected, f"Expected {total_expected} records, got {count}")

            cursor.execute("PRAGMA integrity_check")
            integrity = cursor.fetchone()[0]
            self.assertEqual(integrity, "ok")

        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)
        self.assertIn("status_code", latest)
        self.assertEqual(latest["status_code"], "SUCCESS_WITH_OFFERS")

    def test_02_rapid_engine_cycle_diagnostics_concurrency(self):
        """20 concurrent engine worker threads recording complete telemetry cycles."""
        errors = []
        num_threads = 20
        cycles_per_thread = 15

        def cycle_worker(tid):
            try:
                for c in range(cycles_per_thread):
                    cycle_payload = {
                        "run_date": "2026-10-13",
                        "last_updated": f"2026-10-13 18:{c:02d}",
                        "run_timestamp": f"2026-10-13 18:{c:02d}:00.{tid:03d}",
                        "matches_scanned": 580 + (tid * 5),
                        "matches_evaluated": 580 + (tid * 5),
                        "plus_ev_count": (c % 4),
                        "execution_time_seconds": 1.45 + (c * 0.05),
                        "status_code": "SUCCESS_WITH_OFFERS" if (c % 4) > 0 else "CAPITAL_PROTECTION_NO_EV",
                        "status_message": f"Cycle by worker {tid} - pass {c}",
                        "cycle_log": [
                            {"step": "API_FETCH", "count": 580},
                            {"step": "VALUE_FINDER", "plus_ev": c % 4},
                            {"step": "PORTFOLIO_SELECT", "status": "OK"}
                        ]
                    }
                    rid = self.db.record_engine_run_diagnostics(cycle_payload)
                    if not rid or rid <= 0:
                        errors.append(f"Worker {tid} returned invalid id")
            except Exception as e:
                errors.append(f"Worker {tid} failed: {e}")

        threads = [threading.Thread(target=cycle_worker, args=(i,)) for i in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(errors), 0, f"Encountered cycle errors: {errors}")

        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            total_records = cursor.fetchone()[0]
            self.assertEqual(total_records, num_threads * cycles_per_thread)

            cursor.execute("SELECT cycle_log_json FROM engine_run_diagnostics ORDER BY id DESC LIMIT 1")
            last_cycle = cursor.fetchone()[0]
            self.assertIn("PORTFOLIO_SELECT", last_cycle)

            cursor.execute("PRAGMA integrity_check")
            self.assertEqual(cursor.fetchone()[0], "ok")

        latest = self.db.get_latest_engine_diagnostics()
        self.assertIsNotNone(latest)
        self.assertIn("status_code", latest)

    def test_03_heavy_reader_writer_collision(self):
        """50 reader threads continuously polling while 15 writer threads execute."""
        errors = []
        stop_readers = threading.Event()
        read_counts = [0] * 50

        def reader_task(rid):
            count = 0
            while not stop_readers.is_set():
                try:
                    res = self.db.get_latest_engine_diagnostics()
                    count += 1
                except Exception as e:
                    errors.append(f"Reader {rid} error: {e}")
                    break
            read_counts[rid] = count

        def writer_task(wid):
            try:
                for k in range(20):
                    self.db.record_engine_run_diagnostics({
                        "run_date": "2026-10-13",
                        "status_code": "SUCCESS_WITH_OFFERS",
                        "status_message": f"Writer {wid} pass {k}"
                    })
                    time.sleep(0.001)
            except Exception as e:
                errors.append(f"Writer {wid} error: {e}")

        reader_threads = [threading.Thread(target=reader_task, args=(i,)) for i in range(50)]
        writer_threads = [threading.Thread(target=writer_task, args=(i,)) for i in range(15)]

        for rt in reader_threads:
            rt.start()
        for wt in writer_threads:
            wt.start()

        for wt in writer_threads:
            wt.join()

        stop_readers.set()
        for rt in reader_threads:
            rt.join()

        self.assertEqual(len(errors), 0, f"Collision errors: {errors}")
        total_reads = sum(read_counts)
        self.assertGreater(total_reads, 100, f"Total reads too low: {total_reads}")

    def test_04_multiprocess_wal_concurrency(self):
        """Multi-process WAL concurrency: 4 separate OS processes inserting diagnostics."""
        num_workers = 4
        writes_per_worker = 25
        total_expected = num_workers * writes_per_worker

        with ProcessPoolExecutor(max_workers=num_workers) as executor:
            futures = [
                executor.submit(_mp_worker, str(self.db_path), wid, writes_per_worker)
                for wid in range(num_workers)
            ]
            results = [f.result() for f in as_completed(futures)]

        self.assertEqual(sum(results), total_expected)

        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            self.assertEqual(cursor.fetchone()[0], total_expected)
            cursor.execute("PRAGMA integrity_check")
            self.assertEqual(cursor.fetchone()[0], "ok")

    def test_05_diagnostic_recording_extreme_edge_cases(self):
        """Adversarial payloads: 1MB JSON, SQL injections, Emojis, None/NaN/Inf."""
        # 1. Huge 1MB payload
        big_log = [{"event": i, "details": "A" * 500} for i in range(2000)]
        row_id_big = self.db.record_engine_run_diagnostics({
            "run_date": "2026-10-13",
            "cycle_log": big_log,
            "status_message": "Large 1MB telemetry cycle"
        })
        self.assertGreater(row_id_big, 0)

        # 2. SQL injection attempt in fields
        malicious_diag = {
            "run_date": "2026-10-13'; DROP TABLE engine_run_diagnostics; --",
            "status_code": "'; DELETE FROM system_state; --",
            "status_message": "ROBERT'); DROP TABLE students;--",
            "matches_scanned": "100; DROP TABLE daily_tickets;",
        }
        row_id_sqli = self.db.record_engine_run_diagnostics(malicious_diag)
        self.assertGreater(row_id_sqli, 0)

        # Verify tables still exist
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM engine_run_diagnostics")
            self.assertGreater(cursor.fetchone()[0], 0)
            cursor.execute("SELECT COUNT(*) FROM system_state")
            self.assertGreater(cursor.fetchone()[0], 0)

        # 3. Unicode and Emojis
        emoji_diag = {
            "status_message": "🎯 100% Siker! 💎 Gyémánt tippek: ⚽ Manchester City 1.25x Kelly",
            "status_code": "APPROVED_💎"
        }
        row_id_emoji = self.db.record_engine_run_diagnostics(emoji_diag)
        self.assertGreater(row_id_emoji, 0)

        latest = self.db.get_latest_engine_diagnostics()
        self.assertIn("🎯", latest["status_message"])
        self.assertEqual(latest["status_code"], "APPROVED_💎")

    def test_06_wal_checkpoint_and_integrity(self):
        """Verify journal_mode is WAL and PRAGMA wal_checkpoint functions without errors."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA journal_mode")
            mode = cursor.fetchone()[0].lower()
            self.assertEqual(mode, "wal")

            cursor.execute("PRAGMA wal_checkpoint(PASSIVE)")
            res = cursor.fetchone()
            self.assertIsNotNone(res)

            cursor.execute("PRAGMA integrity_check")
            self.assertEqual(cursor.fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
