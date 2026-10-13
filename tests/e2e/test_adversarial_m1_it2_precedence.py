"""
Adversarial Challenge Test Suite - Milestone M1 Iteration 2
Authored by: Challenger 1 (critic, specialist)
Target: Server precedence hierarchy, test state isolation, zero disk-slate contamination,
        and resilience against corrupted slate JSON in dashboard/server.py and database/db.py.
"""
import os
import sys
import json
import time
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.e2e.test_fixtures import isolated_test_env, TestEnvironment
from database.db import DatabaseManager, db
import dashboard.server as server_mod


class TestAdversarialM1It2Precedence(unittest.TestCase):
    """
    Adversarially challenges:
    1. Server Precedence & Zero State Contamination:
       - Active stale disk slate vs unrun empty test DB -> PENDING_RUN or CAPITAL_PROTECTION_NO_EV, 0 bets, NO leak.
       - Active today disk slate vs unrun empty test DB -> 0 bets, NO leak.
       - Active disk slate vs DB CAPITAL_PROTECTION_NO_EV -> DB wins, 0 bets.
       - Active disk slate vs DB ACTIVE_BETS -> DB bets returned, disk slate ignored.
       - Active disk slate vs DB PENDING_RUN / ERROR -> DB status preserved, disk slate blocked.
    2. Slate JSON Corruption & Fault Tolerance:
       - Syntax error in JSON -> HTTP 200, no 500 error.
       - Zero-byte (empty) file -> HTTP 200, no 500 error.
       - Non-dict root (list) -> HTTP 200, no 500 error.
       - Binary/garbage data -> HTTP 200, no 500 error.
       - Malformed/unexpected field types -> HTTP 200, no 500 error.
       - Missing slate file -> HTTP 200, no 500 error.
    3. Concurrency & Deep Fault Injection:
       - Fatal DB exception handling -> HTTP 200 Capital Protection fallback, no 500 error.
       - High-concurrency race condition while slate is mutated on disk -> 100% HTTP 200.
    """

    def setUp(self):
        self.slate_path = PROJECT_ROOT / "daily_slate_verified.json"
        self.slate_backup_path = PROJECT_ROOT / "daily_slate_verified.json.bak_test"
        if self.slate_path.exists():
            shutil.copyfile(self.slate_path, self.slate_backup_path)

    def tearDown(self):
        if self.slate_backup_path.exists():
            shutil.copyfile(self.slate_backup_path, self.slate_path)
            try:
                os.remove(self.slate_backup_path)
            except Exception:
                pass
        elif self.slate_path.exists():
            # If there was no original file, clean up whatever test created
            try:
                os.remove(self.slate_path)
            except Exception:
                pass

    def _create_mock_slate(self, date_str: str, status_code: str = "SUCCESS_WITH_OFFERS", bet_count: int = 3):
        """Helper to create a realistic active slate payload."""
        future_time = (datetime.now() + timedelta(hours=4)).strftime("%Y-%m-%d %H:%M")
        bets = []
        for i in range(bet_count):
            bets.append({
                "match_id": f"SZ_{10000 + i}",
                "event_code": str(10000 + i),
                "match_desc": f"Stale Match {i+1} vs Opponent {i+1}",
                "sport": "football",
                "league": "Test League",
                "schedule": future_time,
                "start_time": future_time,
                "bet_market": "1X2",
                "selection": "1",
                "odds_taken": 1.95 + (i * 0.1),
                "ev_percentage": 8.5 + i,
                "stake_huf": 1500.0,
                "potential_payout_huf": round(1500.0 * (1.95 + (i * 0.1))),
                "status": "RECOMMENDED"
            })
        return {
            "engine": "Alíz Autonomous Engine (Test Mock)",
            "generated_at": f"{date_str} 06:00:00",
            "date": date_str,
            "status_code": status_code,
            "cycle_status": status_code,
            "status_message": f"MOCK: {bet_count} db szigorú +EV ajánlat.",
            "matches_synced_count": 250,
            "matches_evaluated_count": 250,
            "plus_ev_count": bet_count,
            "pending_bets_count": bet_count,
            "pending_bets": bets
        }

    # =========================================================================
    # SUITE 1: TEST ISOLATION & ZERO STATE CONTAMINATION
    # =========================================================================

    def test_adv_tc01_isolated_empty_db_with_old_active_disk_slate(self):
        """
        [ADV-M1-IT2-01] Old active bets in daily_slate_verified.json (yesterday)
        MUST NEVER leak into an empty test database.
        Expected: 0 bets returned, diagnostics in ['PENDING_RUN', 'CAPITAL_PROTECTION_NO_EV'].
        """
        yesterday_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        stale_slate = self._create_mock_slate(date_str=yesterday_str, bet_count=3)
        with open(self.slate_path, "w", encoding="utf-8") as f:
            json.dump(stale_slate, f, indent=2)

        with isolated_test_env() as env:
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()

            # Assert zero bet leakage
            self.assertEqual(len(data.get("daily_bets", [])), 0, "Stale disk slate daily_bets leaked into empty DB!")
            self.assertEqual(len(data.get("bets", [])), 0, "Stale disk slate bets leaked into empty DB!")

            # Assert diagnostics state
            diag = data.get("diagnostics", {})
            self.assertIn(diag.get("status_code"), ["PENDING_RUN", "CAPITAL_PROTECTION_NO_EV"])
            self.assertEqual(diag.get("plus_ev_count"), 0)

            # Assert leaked event codes are absent
            leaked_codes = [b.get("event_code") for b in stale_slate["pending_bets"]]
            returned_codes = [b.get("event_code") for b in data.get("bets", [])]
            for code in leaked_codes:
                self.assertNotIn(code, returned_codes)

    def test_adv_tc02_isolated_empty_db_with_today_active_disk_slate(self):
        """
        [ADV-M1-IT2-02] Even if daily_slate_verified.json has TODAY's date and active offers,
        an isolated test environment MUST NOT bleed those disk bets into an unseeded test DB.
        Expected: 0 bets, PENDING_RUN or CAPITAL_PROTECTION_NO_EV.
        """
        today_str = datetime.now().strftime("%Y-%m-%d")
        today_slate = self._create_mock_slate(date_str=today_str, bet_count=4)
        with open(self.slate_path, "w", encoding="utf-8") as f:
            json.dump(today_slate, f, indent=2)

        with isolated_test_env() as env:
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()

            self.assertEqual(len(data.get("daily_bets", [])), 0, "Today disk slate daily_bets leaked into isolated test DB!")
            self.assertEqual(len(data.get("bets", [])), 0, "Today disk slate bets leaked into isolated test DB!")

            diag = data.get("diagnostics", {})
            self.assertIn(diag.get("status_code"), ["PENDING_RUN", "CAPITAL_PROTECTION_NO_EV"])
            self.assertEqual(diag.get("plus_ev_count"), 0)

    def test_adv_tc03_db_capital_protection_overrides_active_disk_slate(self):
        """
        [ADV-M1-IT2-03] Database Precedence: If runtime DB reports CAPITAL_PROTECTION_NO_EV,
        it MUST completely override any active offers in daily_slate_verified.json.
        """
        today_str = datetime.now().strftime("%Y-%m-%d")
        today_slate = self._create_mock_slate(date_str=today_str, bet_count=5)
        with open(self.slate_path, "w", encoding="utf-8") as f:
            json.dump(today_slate, f, indent=2)

        with isolated_test_env() as env:
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:15",
                matches_scanned=450,
                matches_evaluated=450,
                plus_ev_count=0,
                status_code="CAPITAL_PROTECTION_NO_EV",
                status_message="Tőkevédelmi zár: 0 db +EV találat a mai kínálatban."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()

            self.assertEqual(len(data.get("bets", [])), 0)
            self.assertEqual(data.get("strategy_decision", {}).get("strategy_type"), "CAPITAL_PROTECTION")
            self.assertEqual(data.get("diagnostics", {}).get("status_code"), "CAPITAL_PROTECTION_NO_EV")
            self.assertEqual(data.get("diagnostics", {}).get("plus_ev_count"), 0)

    def test_adv_tc04_db_active_bets_take_precedence_over_disk_slate(self):
        """
        [ADV-M1-IT2-04] Database Precedence: If runtime DB has active recommendations (e.g. event 94444),
        it MUST return ONLY DB bets and completely ignore disk slate offers (10000, 10001, etc.).
        """
        today_str = datetime.now().strftime("%Y-%m-%d")
        slate = self._create_mock_slate(date_str=today_str, bet_count=3)
        with open(self.slate_path, "w", encoding="utf-8") as f:
            json.dump(slate, f, indent=2)

        with isolated_test_env() as env:
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:30",
                matches_scanned=500,
                matches_evaluated=500,
                plus_ev_count=1,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Sikeres elemzés: 1 db értékfogadás a DB-ben."
            )
            # Seed 1 genuine match into DB with code 94444
            env.seed_match_and_bet(
                event_code="94444",
                match_desc="DB Match: Real Madrid vs Barcelona",
                odds=2.10,
                ev_percent=14.2,
                stake_huf=2000.0
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()

            returned_bets = data.get("bets", [])
            self.assertEqual(len(returned_bets), 1)
            self.assertEqual(returned_bets[0].get("event_code"), "94444")

            # Verify no slate event codes appear
            returned_codes = [b.get("event_code") for b in returned_bets]
            for b in slate["pending_bets"]:
                self.assertNotIn(b.get("event_code"), returned_codes)

    def test_adv_tc05_db_pending_run_status_blocks_disk_slate(self):
        """
        [ADV-M1-IT2-05] If DB diagnostics indicates PENDING_RUN, server must NOT
        fall back to disk slate offers; it must return PENDING_RUN and 0 bets.
        """
        today_str = datetime.now().strftime("%Y-%m-%d")
        slate = self._create_mock_slate(date_str=today_str, bet_count=3)
        with open(self.slate_path, "w", encoding="utf-8") as f:
            json.dump(slate, f, indent=2)

        with isolated_test_env() as env:
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated="N/A",
                matches_scanned=0,
                matches_evaluated=0,
                plus_ev_count=0,
                status_code="PENDING_RUN",
                status_message="A napi adatfrissítés még nem futott le."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()

            self.assertEqual(len(data.get("bets", [])), 0)
            self.assertEqual(data.get("diagnostics", {}).get("status_code"), "PENDING_RUN")
            self.assertEqual(data.get("diagnostics", {}).get("plus_ev_count"), 0)

    def test_adv_tc06_db_error_status_blocks_disk_slate(self):
        """
        [ADV-M1-IT2-06] If DB diagnostics indicates ERROR, server must NOT
        fall back to disk slate offers; it must report ERROR and 0 bets.
        """
        today_str = datetime.now().strftime("%Y-%m-%d")
        slate = self._create_mock_slate(date_str=today_str, bet_count=3)
        with open(self.slate_path, "w", encoding="utf-8") as f:
            json.dump(slate, f, indent=2)

        with isolated_test_env() as env:
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 04:00",
                matches_scanned=0,
                matches_evaluated=0,
                plus_ev_count=0,
                status_code="ERROR",
                status_message="Hálózati hiba a leolvasás során."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()

            self.assertEqual(len(data.get("bets", [])), 0)
            self.assertEqual(data.get("diagnostics", {}).get("status_code"), "ERROR")

    # =========================================================================
    # SUITE 2: CORRUPTED SLATE JSON RESILIENCE (ZERO 500 ERRORS)
    # =========================================================================

    def test_adv_tc07_corrupted_json_syntax_error(self):
        """
        [ADV-M1-IT2-07] Broken JSON syntax in daily_slate_verified.json must NOT raise HTTP 500.
        Must catch json.JSONDecodeError gracefully and return HTTP 200.
        """
        with open(self.slate_path, "w", encoding="utf-8") as f:
            f.write('{\n  "date": "2026-10-13",\n  "status_code": "SUCCESS",\n  "pending_bets": [INVALID_JSON_HERE...\n')

        with isolated_test_env() as env:
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200, "Corrupted JSON syntax resulted in non-200 error!")
            data = res.json()
            self.assertIn("diagnostics", data)
            self.assertIn(data["diagnostics"]["status_code"], ["PENDING_RUN", "CAPITAL_PROTECTION_NO_EV", "ERROR"])

    def test_adv_tc08_corrupted_json_zero_bytes(self):
        """
        [ADV-M1-IT2-08] Completely empty (0 bytes) daily_slate_verified.json must NOT raise HTTP 500.
        """
        with open(self.slate_path, "w", encoding="utf-8") as f:
            f.write("")

        with isolated_test_env() as env:
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200, "Empty 0-byte file resulted in non-200 error!")
            data = res.json()
            self.assertIn("diagnostics", data)

    def test_adv_tc09_corrupted_json_root_list_not_dict(self):
        """
        [ADV-M1-IT2-09] Slate containing a JSON list [...] instead of a JSON object {...}
        must NOT crash with AttributeError ('list' object has no attribute 'get').
        """
        with open(self.slate_path, "w", encoding="utf-8") as f:
            f.write(json.dumps([{"some": "item"}, {"another": "item"}]))

        with isolated_test_env() as env:
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200, "Root JSON list resulted in non-200 error!")
            data = res.json()
            self.assertIn("diagnostics", data)

    def test_adv_tc10_corrupted_json_binary_garbage(self):
        """
        [ADV-M1-IT2-10] Non-UTF-8 binary garbage in daily_slate_verified.json
        must NOT crash with UnicodeDecodeError or raise HTTP 500.
        """
        with open(self.slate_path, "wb") as f:
            f.write(b"\x00\xff\xfe\xca\xfe\xba\xbe\x12\x34\x56\x78\x9a\xbc\xde\xf0")

        with isolated_test_env() as env:
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200, "Binary garbage in slate file resulted in non-200 error!")
            data = res.json()
            self.assertIn("diagnostics", data)

    def test_adv_tc11_corrupted_json_malformed_field_types(self):
        """
        [ADV-M1-IT2-11] Malformed types (e.g. pending_bets as a string instead of a list,
        date as an integer, status_code as None) must NOT crash server.
        """
        hostile_payload = {
            "date": 20261013,
            "status_code": None,
            "cycle_status": 12345,
            "status_message": {"nested": "not a string"},
            "pending_bets": "this should be a list but is a string",
            "matches_scanned": "ten thousand"
        }
        with open(self.slate_path, "w", encoding="utf-8") as f:
            json.dump(hostile_payload, f)

        with isolated_test_env() as env:
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200, "Hostile typed JSON fields crashed server!")
            data = res.json()
            self.assertIn("diagnostics", data)

    def test_adv_tc12_missing_slate_file_entirely(self):
        """
        [ADV-M1-IT2-12] Completely missing daily_slate_verified.json must NOT raise HTTP 500.
        """
        if self.slate_path.exists():
            os.remove(self.slate_path)

        with isolated_test_env() as env:
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200, "Missing slate file resulted in non-200 error!")
            data = res.json()
            self.assertIn("diagnostics", data)

    # =========================================================================
    # SUITE 3: DEEP FAULT INJECTION & CONCURRENCY
    # =========================================================================

    def test_adv_tc13_fatal_exception_in_route_returns_http_200_fallback(self):
        """
        [ADV-M1-IT2-13] Fatal Unhandled Error Defense: If an unexpected error occurs
        deep inside get_player_fresh_bets (e.g. SQLite disk I/O error or crash),
        the outer try-except MUST catch it and return an HTTP 200 Capital Protection fallback
        with diagnostics status_code 'ERROR', NEVER an uncaught HTTP 500!
        """
        with isolated_test_env() as env:
            with patch.object(server_mod.db, "get_current_bankroll_summary", side_effect=RuntimeError("Simulated Catastrophic DB Crash")):
                res = env.client.get("/api/player-bets?package_type=daily")
                self.assertEqual(res.status_code, 200, "Fatal route exception leaked as HTTP 500 instead of 200 fallback!")
                data = res.json()

                # Verify Capital Protection fallback structure
                strat = data.get("strategy_decision", {})
                self.assertEqual(strat.get("strategy_type"), "CAPITAL_PROTECTION")
                self.assertEqual(strat.get("suggested_total_stake_huf"), 0.0)

                diag = data.get("diagnostics", {})
                self.assertEqual(diag.get("status_code"), "ERROR")
                self.assertIn("Simulated Catastrophic DB Crash", diag.get("status_message", ""))
                self.assertIn("RuntimeError", strat.get("reasoning", ""))
                self.assertEqual(len(data.get("bets", [])), 0)

    def test_adv_tc14_concurrent_stress_with_live_slate_mutation(self):
        """
        [ADV-M1-IT2-14] Race Condition / Concurrency: Concurrently fire 25 requests to
        /api/player-bets while a background thread continuously mutates daily_slate_verified.json
        between valid JSON, corrupted bytes, empty file, and active slates.
        Zero 500 errors or unhandled crashes allowed.
        """
        stop_mutation = threading.Event()

        def slate_mutator():
            payloads = [
                b"",
                b'{"invalid": json...',
                b'{"date": "2026-10-13", "pending_bets": []}',
                b"\x00\xff\xfe\xca\xfe",
                b'{"date": "2026-10-13", "status_code": "CAPITAL_PROTECTION_NO_EV"}',
                b'[]'
            ]
            idx = 0
            while not stop_mutation.is_set():
                p = payloads[idx % len(payloads)]
                try:
                    with open(self.slate_path, "wb") as f:
                        f.write(p)
                except Exception:
                    pass
                idx += 1
                time.sleep(0.01)

        mutator_thread = threading.Thread(target=slate_mutator, daemon=True)
        mutator_thread.start()

        results = []
        errors = []

        def worker(client):
            try:
                r = client.get("/api/player-bets?package_type=daily")
                results.append(r.status_code)
            except Exception as e:
                errors.append(str(e))

        try:
            with isolated_test_env() as env:
                threads = [threading.Thread(target=worker, args=(env.client,)) for _ in range(25)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()
        finally:
            stop_mutation.set()
            mutator_thread.join(timeout=1.0)

        self.assertEqual(len(errors), 0, f"Encountered connection/client errors: {errors}")
        self.assertEqual(len(results), 25, "Not all concurrent requests completed!")
        for code in results:
            self.assertEqual(code, 200, f"Concurrent request returned non-200 code: {code}")


if __name__ == "__main__":
    unittest.main()
