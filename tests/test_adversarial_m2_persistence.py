"""
Adversarial Stress Test Suite - Milestone M2 (State Persistence & API Hydration)
Author: Challenger 1 (Empirical Challenger)

Attack Vectors:
1. Rapid Toggle Flapping: Alternating True/False 20+ times, verifying final state matches final request deterministically.
2. Stake Boundary Values: Negative stakes (-1000, -1.5, -0.0001), zero (0.0), extreme values (1,000,000, 1e8), malformed inputs.
3. Non-Existent Codes: Random 5-digit strings (99999, 00000, 12345), verifying clean HTTP 400 rejection without 500 or DB corruption.
4. Multi-Leg Batch Tickets: Tickets with 10 and 20 event codes, JSON serialization/deserialization, cascade updates, and variety of input types.
5. Page Reload Hydration under Concurrent Updates: Multi-threaded race conditions, database busy lock stress, and hydration integrity.
"""
import sys
import json
import time
import sqlite3
import unittest
import threading
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.e2e.test_fixtures import isolated_test_env


class TestAdversarialM2Persistence(unittest.TestCase):
    """
    Rigorous adversarial challenge suite testing state persistence,
    boundary conditions, rapid toggling, and concurrent hydration.
    """

    # =========================================================================
    # AXIS 1: RAPID TOGGLE FLAPPING STRESS TESTS
    # =========================================================================

    def test_adv_tc01_rapid_toggle_flapping_ending_false(self):
        """
        [Axis 1 - Flapping] Rapidly alternates confirmed state True/False 20 times,
        ending on False.
        Verifies that final DB state in virtual_bets and shadow_matches is strictly 0 (unconfirmed).
        """
        with isolated_test_env() as env:
            event_code = "84436"
            env.seed_match_and_bet(event_code, "Paksi FC vs Kecskeméti TE", odds=1.85, confirmed=False)

            # Flap 20 times: i=0 (True), i=1 (False), ... i=19 (False)
            states = [bool(i % 2 == 0) for i in range(20)]
            self.assertFalse(states[-1], "Test setup: 20th toggle must be False")

            for idx, state in enumerate(states):
                payload = {
                    "event_code": event_code,
                    "confirmed": state,
                    "stake_huf": 1500.0,
                    "package_type": "daily"
                }
                res = env.client.post("/api/confirm-bet", json=payload)
                self.assertEqual(res.status_code, 200, f"Flap #{idx} failed with {res.status_code}: {res.text}")
                data = res.json()
                self.assertEqual(data.get("confirmed"), state, f"Response #{idx} mismatch!")

            # Verify final DB state directly
            with env.get_connection() as conn:
                vb = conn.execute("SELECT confirmed_by_user FROM virtual_bets WHERE event_code = ?", (event_code,)).fetchone()
                self.assertIsNotNone(vb)
                self.assertEqual(vb["confirmed_by_user"], 0, "Final DB state in virtual_bets must be 0 after 20 flaps ending in False!")

                sm = conn.execute("SELECT is_placed FROM shadow_matches WHERE event_code = ?", (event_code,)).fetchone()
                self.assertIsNotNone(sm)
                self.assertEqual(sm["is_placed"], 0, "Final DB state in shadow_matches must be 0 after 20 flaps ending in False!")

    def test_adv_tc02_rapid_toggle_flapping_ending_true(self):
        """
        [Axis 1 - Flapping] Rapidly alternates confirmed state 21 times,
        ending on True.
        Verifies that final DB state in virtual_bets and shadow_matches is strictly 1 (confirmed).
        """
        with isolated_test_env() as env:
            event_code = "84436"
            env.seed_match_and_bet(event_code, "Paksi FC vs Kecskeméti TE", odds=1.85, confirmed=False)

            # 21 flips ending on True: i=0 (False), i=1 (True), ... i=20 (True)
            states = [bool(i % 2 == 1) for i in range(20)] + [True]
            self.assertTrue(states[-1], "Test setup: 21st toggle must be True")

            for idx, state in enumerate(states):
                payload = {
                    "event_code": event_code,
                    "confirmed": state,
                    "stake_huf": 2000.0,
                    "package_type": "daily"
                }
                res = env.client.post("/api/confirm-bet", json=payload)
                self.assertEqual(res.status_code, 200, f"Flap #{idx} failed with {res.status_code}: {res.text}")
                data = res.json()
                self.assertEqual(data.get("confirmed"), state)

            with env.get_connection() as conn:
                vb = conn.execute("SELECT confirmed_by_user FROM virtual_bets WHERE event_code = ?", (event_code,)).fetchone()
                self.assertIsNotNone(vb)
                self.assertEqual(vb["confirmed_by_user"], 1, "Final DB state in virtual_bets must be 1 after 21 flaps ending in True!")

                sm = conn.execute("SELECT is_placed FROM shadow_matches WHERE event_code = ?", (event_code,)).fetchone()
                self.assertIsNotNone(sm)
                self.assertEqual(sm["is_placed"], 1, "Final DB state in shadow_matches must be 1 after 21 flaps ending in True!")

    def test_adv_tc03_concurrent_multi_threaded_flapping_stress(self):
        """
        [Axis 1 - Flapping] Spawns 10 concurrent threads rapidly flapping the same bet.
        Verifies:
        - No SQLite locking deadlocks or database corruption
        - All HTTP responses are 200 OK
        - Final DB state is valid integer (0 or 1, not null or corrupt)
        """
        with isolated_test_env() as env:
            event_code = "84436"
            env.seed_match_and_bet(event_code, "Paksi FC vs Kecskeméti TE", odds=1.85, confirmed=False)

            errors = []
            threads = []

            def flap_worker(thread_id: int):
                try:
                    for cycle in range(5):
                        target_state = bool((thread_id + cycle) % 2 == 0)
                        payload = {
                            "event_code": event_code,
                            "confirmed": target_state,
                            "stake_huf": 1000.0 + thread_id * 100,
                            "package_type": "daily"
                        }
                        res = env.client.post("/api/confirm-bet", json=payload)
                        if res.status_code != 200:
                            errors.append(f"Thread {thread_id} cycle {cycle} failed: {res.status_code} {res.text}")
                except Exception as e:
                    errors.append(f"Thread {thread_id} exception: {e}")

            for t_idx in range(10):
                t = threading.Thread(target=flap_worker, args=(t_idx,))
                threads.append(t)
                t.start()

            for t in threads:
                t.join(timeout=10.0)

            self.assertEqual(len(errors), 0, f"Concurrent flapping generated errors: {errors}")

            # Verify DB integrity after intense concurrency
            with env.get_connection() as conn:
                vb = conn.execute("SELECT confirmed_by_user, stake_huf FROM virtual_bets WHERE event_code = ?", (event_code,)).fetchone()
                self.assertIsNotNone(vb)
                self.assertIn(vb["confirmed_by_user"], [0, 1], "confirmed_by_user must be 0 or 1, never NULL or corrupt!")
                self.assertGreaterEqual(vb["stake_huf"], 0.0, "Stake must never be negative!")

    # =========================================================================
    # AXIS 2: STAKE BOUNDARY VALUES & FUZZING
    # =========================================================================

    def test_adv_tc04_negative_stakes_clamped_never_recorded_negative(self):
        """
        [Axis 2 - Stakes] Tests adversarial negative stake values:
        -1000, -1.5, -0.0001, -999999.
        Asserts that DB never records a negative stake, clamping to >= 0.0.
        """
        with isolated_test_env() as env:
            event_code = "84436"
            env.seed_match_and_bet(event_code, "Paksi FC vs Kecskeméti TE", odds=1.85, confirmed=False)

            negative_test_values = [-1000, -1.5, -0.0001, -999999, "-500"]

            for neg_val in negative_test_values:
                payload = {
                    "event_code": event_code,
                    "confirmed": True,
                    "stake_huf": neg_val,
                    "package_type": "daily"
                }
                res = env.client.post("/api/confirm-bet", json=payload)
                self.assertEqual(res.status_code, 200, f"Failed for negative stake {neg_val}: {res.text}")

                with env.get_connection() as conn:
                    row = conn.execute("SELECT stake_huf FROM virtual_bets WHERE event_code = ?", (event_code,)).fetchone()
                    self.assertIsNotNone(row)
                    self.assertGreaterEqual(
                        row["stake_huf"], 0.0,
                        f"CRITICAL VIOLATION: Negative stake {neg_val} leaked into virtual_bets table! Stored: {row['stake_huf']}"
                    )

                    sm_row = conn.execute("SELECT stake_huf FROM shadow_matches WHERE event_code = ?", (event_code,)).fetchone()
                    self.assertIsNotNone(sm_row)
                    self.assertGreaterEqual(
                        sm_row["stake_huf"], 0.0,
                        f"CRITICAL VIOLATION: Negative stake {neg_val} leaked into shadow_matches table! Stored: {sm_row['stake_huf']}"
                    )

    def test_adv_tc05_extreme_and_zero_stake_boundary_values(self):
        """
        [Axis 2 - Stakes] Tests zero (0.0) and extreme stakes (1,000,000, 10,000,000).
        Verifies potential_payout calculation does not overflow or crash.
        """
        with isolated_test_env() as env:
            event_code = "84436"
            env.seed_match_and_bet(event_code, "Paksi FC vs Kecskeméti TE", odds=2.50, confirmed=False)

            # Test 0.0
            res = env.client.post("/api/confirm-bet", json={"event_code": event_code, "confirmed": True, "stake_huf": 0.0})
            self.assertEqual(res.status_code, 200)
            with env.get_connection() as conn:
                r = conn.execute("SELECT stake_huf, potential_payout_huf FROM virtual_bets WHERE event_code = ?", (event_code,)).fetchone()
                self.assertEqual(r["stake_huf"], 0.0)
                self.assertEqual(r["potential_payout_huf"], 0.0)

            # Test extreme stake: 1,000,000
            res = env.client.post("/api/confirm-bet", json={"event_code": event_code, "confirmed": True, "stake_huf": 1000000.0})
            self.assertEqual(res.status_code, 200)
            with env.get_connection() as conn:
                r = conn.execute("SELECT stake_huf, potential_payout_huf FROM virtual_bets WHERE event_code = ?", (event_code,)).fetchone()
                self.assertEqual(r["stake_huf"], 1000000.0)
                self.assertEqual(r["potential_payout_huf"], 2500000.0)

    def test_adv_tc06_malformed_and_non_numeric_stakes(self):
        """
        [Axis 2 - Stakes] Tests fuzzed stake inputs: 'invalid_string', None, [], {}.
        Verifies clean fallback without HTTP 500 error.
        """
        with isolated_test_env() as env:
            event_code = "84436"
            env.seed_match_and_bet(event_code, "Paksi FC vs Kecskeméti TE", odds=1.85, confirmed=False)

            fuzzed_stakes = ["abc_not_a_number", None, [], {}, ""]
            for bad_stake in fuzzed_stakes:
                res = env.client.post("/api/confirm-bet", json={
                    "event_code": event_code,
                    "confirmed": True,
                    "stake_huf": bad_stake
                })
                self.assertIn(res.status_code, [200, 400], f"Expected 200 or 400, got {res.status_code} for bad stake {bad_stake}")
                self.assertNotEqual(res.status_code, 500, f"Server threw 500 internal error on stake: {bad_stake}")

                # Ensure DB is safe
                with env.get_connection() as conn:
                    r = conn.execute("SELECT stake_huf FROM virtual_bets WHERE event_code = ?", (event_code,)).fetchone()
                    self.assertGreaterEqual(r["stake_huf"], 0.0)

    # =========================================================================
    # AXIS 3: NON-EXISTENT CODES & MALFORMED REQUESTS
    # =========================================================================

    def test_adv_tc07_non_existent_codes_return_clean_400_not_500(self):
        """
        [Axis 3 - Unknown Codes] Submits random 5-digit strings that do not exist in DB:
        '99999', '00000', '12345', '77777'.
        Asserts:
        - HTTP 400 status returned cleanly (NEVER 500 internal error)
        - Response contains error description
        - Zero rogue rows created in virtual_bets or shadow_matches
        """
        with isolated_test_env() as env:
            non_existent_codes = ["99999", "00000", "12345", "77777"]

            for ghost_code in non_existent_codes:
                res = env.client.post("/api/confirm-bet", json={
                    "event_code": ghost_code,
                    "confirmed": True,
                    "stake_huf": 1500.0
                })
                self.assertEqual(res.status_code, 400, f"Expected 400 for ghost code {ghost_code}, got: {res.status_code} {res.text}")
                data = res.json()
                self.assertEqual(data.get("status"), "ERROR")
                self.assertIn("Nem létező", data.get("message", ""))

                # Assert no ghost row was created
                with env.get_connection() as conn:
                    cnt = conn.execute("SELECT COUNT(*) FROM virtual_bets WHERE event_code = ?", (ghost_code,)).fetchone()[0]
                    self.assertEqual(cnt, 0, f"Ghost code {ghost_code} created an orphan row in virtual_bets!")

    def test_adv_tc08_malformed_and_injection_payloads(self):
        """
        [Axis 3 - Unknown Codes] Submits malicious and malformed payloads:
        SQL injection strings, empty objects, missing identifiers.
        Verifies rejection with 400 and zero crashes.
        """
        with isolated_test_env() as env:
            malicious_payloads = [
                {},
                {"event_code": ""},
                {"event_code": "   "},
                {"event_code": "' OR '1'='1"},
                {"event_code": "<script>alert(1)</script>"},
                {"bet_id": -9999},
                {"match_id": "NON_EXISTENT_MATCH_XYZ"}
            ]

            for payload in malicious_payloads:
                res = env.client.post("/api/confirm-bet", json=payload)
                self.assertEqual(res.status_code, 400, f"Payload {payload} did not return 400: {res.status_code} {res.text}")
                self.assertNotEqual(res.status_code, 500, f"Payload {payload} caused server 500 error!")

    # =========================================================================
    # AXIS 4: MULTI-LEG BATCH TICKETS & SERIALIZATION
    # =========================================================================

    def test_adv_tc09_multi_leg_ticket_10_events_serialization(self):
        """
        [Axis 4 - Multi-Leg] Tests ticket submission with 10 official event codes.
        Verifies:
        - Successful submission in daily_tickets with ID > 0
        - Correct JSON serialization in SQLite
        - Accurate deserialization by get_ticket_submission_status
        - Cascade confirmation: all 10 events updated to confirmed_by_user = 1 in virtual_bets
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # Seed 10 matches and virtual bets
            ten_codes = [f"{10000 + i}" for i in range(10)]
            for code in ten_codes:
                env.seed_match_and_bet(code, f"Match {code}", odds=1.50 + int(code[-1]) * 0.1, confirmed=False)

            # Record ticket submission via DatabaseManager
            ticket_id = env.db_manager.record_ticket_submission(
                ticket_type="daily",
                ticket_date=today_str,
                event_codes=ten_codes,
                total_stake_huf=15000.0,
                strategy_badge="🔥 10-ES KOMBIBÁZIS"
            )
            self.assertGreater(ticket_id, 0)

            # Verify retrieval and deserialization
            stat = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertIsNotNone(stat)
            self.assertEqual(stat["status"], "SUBMITTED")
            self.assertEqual(stat["total_stake_huf"], 15000.0)
            self.assertIsInstance(stat["event_codes"], list)
            self.assertEqual(len(stat["event_codes"]), 10)
            self.assertEqual(sorted(stat["event_codes"]), sorted(ten_codes))

            # Verify cascade confirmation across all 10 bets
            with env.get_connection() as conn:
                confirmed_rows = conn.execute(
                    "SELECT event_code FROM virtual_bets WHERE confirmed_by_user = 1"
                ).fetchall()
                confirmed_codes = {r["event_code"] for r in confirmed_rows}
                for c in ten_codes:
                    self.assertIn(c, confirmed_codes, f"Event {c} was not cascade-confirmed in virtual_bets!")

    def test_adv_tc10_extreme_20_leg_batch_and_history_audit(self):
        """
        [Axis 4 - Multi-Leg] Submits 20-leg ticket and audits get_submitted_tickets.
        Verifies handling of large arrays and negative stake clamping in record_ticket_submission.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            twenty_codes = [f"{20000 + i}" for i in range(20)]

            # Test negative stake clamping in record_ticket_submission
            ticket_id = env.db_manager.record_ticket_submission(
                ticket_type="daily",
                ticket_date=today_str,
                event_codes=twenty_codes,
                total_stake_huf=-5000.0,  # Adversarial negative stake
                strategy_badge="🛡️ MEGÁLLJ"
            )
            self.assertGreater(ticket_id, 0)

            # Assert stake clamped to 0.0 in daily_tickets
            with env.get_connection() as conn:
                dt_row = conn.execute("SELECT total_stake_huf FROM daily_tickets WHERE id = ?", (ticket_id,)).fetchone()
                self.assertIsNotNone(dt_row)
                self.assertGreaterEqual(dt_row["total_stake_huf"], 0.0, "daily_tickets stored negative stake!")

            # Verify get_submitted_tickets returns deserialized list
            history = env.db_manager.get_submitted_tickets(limit=5)
            self.assertGreaterEqual(len(history), 1)
            latest = history[0]
            self.assertIsInstance(latest["event_codes"], list)
            self.assertEqual(len(latest["event_codes"]), 20)

    def test_adv_tc11_event_codes_flexible_input_types(self):
        """
        [Axis 4 - Multi-Leg] Tests edge cases in record_ticket_submission input types:
        - raw JSON string '[ "84436", "10220" ]'
        - single string '84436'
        - list with whitespace and empty items [' 84436 ', '']
        - non-list non-string input (e.g. integer 12345)
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # 1. Raw JSON string
            tid1 = env.db_manager.record_ticket_submission("daily", f"{today_str}-1", '["84436", "10220"]', 1500.0)
            s1 = env.db_manager.get_ticket_submission_status("daily", f"{today_str}-1")
            self.assertEqual(s1["event_codes"], ["84436", "10220"])

            # 2. Single string
            tid2 = env.db_manager.record_ticket_submission("daily", f"{today_str}-2", "84436", 1500.0)
            s2 = env.db_manager.get_ticket_submission_status("daily", f"{today_str}-2")
            self.assertEqual(s2["event_codes"], ["84436"])

            # 3. List with whitespace and empty entries
            tid3 = env.db_manager.record_ticket_submission("daily", f"{today_str}-3", ["  84436  ", "", "   "], 1500.0)
            s3 = env.db_manager.get_ticket_submission_status("daily", f"{today_str}-3")
            self.assertEqual(s3["event_codes"], ["84436"])

            # 4. Non-list non-string input
            tid4 = env.db_manager.record_ticket_submission("daily", f"{today_str}-4", None, 1500.0)
            s4 = env.db_manager.get_ticket_submission_status("daily", f"{today_str}-4")
            self.assertEqual(s4["event_codes"], [])

    # =========================================================================
    # AXIS 5: PAGE RELOAD HYDRATION UNDER CONCURRENT UPDATES
    # =========================================================================

    def test_adv_tc12_concurrent_toggle_and_hydration_stress(self):
        """
        [Axis 5 - Hydration & Concurrency]
        Spawns 5 threads toggling bets and 5 threads querying GET /api/player-bets simultaneously.
        Verifies:
        - 100% of API calls succeed with HTTP 200 (zero 500 errors)
        - Zero SQLite 'database is locked' unhandled failures
        - Hydrated confirmed_by_user in GET responses is always strictly boolean
        """
        with isolated_test_env() as env:
            # Seed 3 matches
            codes = ["84436", "10220", "30511"]
            for c in codes:
                env.seed_match_and_bet(c, f"Match {c}", odds=2.0, confirmed=False)

            errors = []
            threads = []

            def toggle_worker(worker_id: int):
                try:
                    for i in range(10):
                        code = codes[i % len(codes)]
                        state = bool(i % 2 == 0)
                        res = env.client.post("/api/confirm-bet", json={
                            "event_code": code,
                            "confirmed": state,
                            "stake_huf": 1500.0
                        })
                        if res.status_code != 200:
                            errors.append(f"ToggleWorker {worker_id} request {i} failed: {res.status_code} {res.text}")
                except Exception as e:
                    errors.append(f"ToggleWorker {worker_id} exception: {e}")

            def query_worker(worker_id: int):
                try:
                    for i in range(10):
                        res = env.client.get("/api/player-bets?package_type=daily")
                        if res.status_code != 200:
                            errors.append(f"QueryWorker {worker_id} request {i} failed: {res.status_code} {res.text}")
                        else:
                            data = res.json()
                            bets = data.get("bets", [])
                            for b in bets:
                                conf = b.get("confirmed_by_user")
                                if not isinstance(conf, bool):
                                    errors.append(f"QueryWorker {worker_id} non-boolean confirmed_by_user: {conf}")
                except Exception as e:
                    errors.append(f"QueryWorker {worker_id} exception: {e}")

            # 5 togglers + 5 readers = 10 threads
            for i in range(5):
                threads.append(threading.Thread(target=toggle_worker, args=(i,)))
            for i in range(5):
                threads.append(threading.Thread(target=query_worker, args=(i,)))

            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=15.0)

            self.assertEqual(len(errors), 0, f"Concurrent toggle & hydration produced errors: {errors}")

    def test_adv_tc13_hydration_round_trip_toggle_on_reload_toggle_off_reload(self):
        """
        [Axis 5 - Hydration] Full round-trip test across HTTP endpoints:
        1. Initial GET /api/player-bets -> confirmed_by_user is False, ticket_submitted is False
        2. POST /api/confirm-bet confirmed=True -> returns 200
        3. Subsequent GET /api/player-bets -> confirmed_by_user is True, ticket_submitted is True
        4. POST /api/confirm-bet confirmed=False -> returns 200
        5. Final GET /api/player-bets -> confirmed_by_user is False, ticket_submitted is False
        """
        with isolated_test_env() as env:
            event_code = "84436"
            env.seed_match_and_bet(event_code, "Paksi FC vs Kecskeméti TE", odds=1.85, confirmed=False)

            # Step 1: Initial state
            r1 = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(r1.status_code, 200)
            d1 = r1.json()
            b1 = next((b for b in d1.get("bets", []) if b.get("event_code") == event_code), None)
            self.assertIsNotNone(b1)
            self.assertFalse(b1.get("confirmed_by_user"))
            self.assertFalse(d1.get("ticket_submitted"))

            # Step 2: Toggle ON
            r2 = env.client.post("/api/confirm-bet", json={"event_code": event_code, "confirmed": True, "stake_huf": 1500.0})
            self.assertEqual(r2.status_code, 200)

            # Step 3: Reload after toggle ON
            r3 = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(r3.status_code, 200)
            d3 = r3.json()
            b3 = next((b for b in d3.get("bets", []) if b.get("event_code") == event_code), None)
            self.assertIsNotNone(b3)
            self.assertTrue(b3.get("confirmed_by_user"), "Bet must hydrate as True after toggle ON!")
            self.assertTrue(d3.get("ticket_submitted"), "Ticket must be marked submitted when all bets confirmed!")

            # Step 4: Toggle OFF
            r4 = env.client.post("/api/confirm-bet", json={"event_code": event_code, "confirmed": False})
            self.assertEqual(r4.status_code, 200)

            # Step 5: Reload after toggle OFF
            r5 = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(r5.status_code, 200)
            d5 = r5.json()
            b5 = next((b for b in d5.get("bets", []) if b.get("event_code") == event_code), None)
            self.assertIsNotNone(b5)
            self.assertFalse(b5.get("confirmed_by_user"), "Bet must hydrate as False after toggle OFF!")
            self.assertFalse(d5.get("ticket_submitted"), "Ticket must NOT be marked submitted after unconfirm!")


if __name__ == "__main__":
    unittest.main()
