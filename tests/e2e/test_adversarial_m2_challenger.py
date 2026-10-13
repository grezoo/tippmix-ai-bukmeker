"""
Empirical Adversarial Challenge Suite - Milestone M2 (Challenger 2)
Authored by: Challenger 2 (critic, specialist)
Target: Worker M2 State Persistence, Ticket Operations, and Reload Hydration.
Tests concurrency, extreme values, pathological inputs, API fuzzing, hydration matrix,
and schema invariants to empirically challenge Worker M2's implementation.
"""
import unittest
import json
import threading
from datetime import datetime, timezone, timedelta
from tests.e2e.test_fixtures import isolated_test_env

class TestChallengerM2Adversarial(unittest.TestCase):
    """
    Empirical Challenger 2 stress test suite for M2 persistence & hydration.
    """

    # -------------------------------------------------------------------------
    # 1. CONCURRENCY & RACE CONDITIONS
    # -------------------------------------------------------------------------
    def test_adv_01_concurrent_ticket_submissions(self):
        """
        Adversarial test: 10 concurrent threads calling record_ticket_submission
        on the same ticket_type and ticket_date with competing stakes and event codes.
        Verifies SQLite WAL handling, thread safety, and valid serialization.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85)
            env.seed_match_and_bet("10220", "Debrecen vs Ferencváros", 2.10)
            env.seed_match_and_bet("21526", "LASK vs Liverpool", 1.26)

            results = []
            errors = []

            def worker_submit(idx):
                try:
                    t_id = env.db_manager.record_ticket_submission(
                        ticket_type="daily",
                        ticket_date=today_str,
                        event_codes=["84436", "10220"] if idx % 2 == 0 else ["21526"],
                        total_stake_huf=1000.0 * (idx + 1),
                        strategy_badge=f"THREAD_TEST_{idx}"
                    )
                    results.append(t_id)
                except Exception as e:
                    errors.append((idx, str(e)))

            threads = [threading.Thread(target=worker_submit, args=(i,)) for i in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=5.0)

            self.assertEqual(len(errors), 0, f"Concurrent submissions raised errors: {errors}")
            self.assertEqual(len(results), 10, "All 10 threads must complete successfully")
            for r in results:
                self.assertGreater(r, 0, "Ticket ID must be positive integer")

            # Final state must be a valid, readable record
            stat = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertIsNotNone(stat, "Ticket status must exist after concurrent submissions")
            self.assertEqual(stat.get("status"), "SUBMITTED")
            self.assertIsInstance(stat.get("event_codes"), list)
            self.assertGreater(stat.get("total_stake_huf"), 0.0)

    def test_adv_02_concurrent_confirm_unconfirm(self):
        """
        Adversarial test: 10 concurrent threads toggling confirm_bet on the same bet
        with alternating confirmed=True and confirmed=False.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85)

            errors = []
            def toggle_worker(idx):
                try:
                    conf = (idx % 2 == 0)
                    ok = env.db_manager.confirm_bet(
                        event_code="84436",
                        confirmed=conf,
                        stake_huf=1500.0
                    )
                    if not ok:
                        errors.append((idx, "confirm_bet returned False"))
                except Exception as e:
                    errors.append((idx, str(e)))

            threads = [threading.Thread(target=toggle_worker, args=(i,)) for i in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=5.0)

            self.assertEqual(len(errors), 0, f"Concurrent toggle errors: {errors}")

            # Verify virtual_bets row is consistent (either 0 or 1, not null or corrupted)
            with env.get_connection() as conn:
                row = conn.execute("SELECT confirmed_by_user, stake_huf FROM virtual_bets WHERE event_code = '84436'").fetchone()
                self.assertIsNotNone(row)
                self.assertIn(row["confirmed_by_user"], (0, 1))
                self.assertGreaterEqual(row["stake_huf"], 0.0)

    # -------------------------------------------------------------------------
    # 2. EXTREME VALUES & PATHOLOGICAL STAKES
    # -------------------------------------------------------------------------
    def test_adv_03_extreme_and_pathological_stakes(self):
        """
        Adversarial test: negative stakes, zero stakes, massive stakes,
        string representations, None, and garbage types.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85)

            # Test A: Negative stakes clamped to 0.0
            env.db_manager.record_ticket_submission("daily", today_str, ["84436"], total_stake_huf=-999999.0)
            st = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertEqual(st["total_stake_huf"], 0.0)

            # Test B: Zero stake
            env.db_manager.record_ticket_submission("daily", today_str, ["84436"], total_stake_huf=0.0)
            st = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertEqual(st["total_stake_huf"], 0.0)

            # Test C: Massive stake (100 million HUF)
            env.db_manager.record_ticket_submission("daily", today_str, ["84436"], total_stake_huf=100_000_000.0)
            st = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertEqual(st["total_stake_huf"], 100_000_000.0)

            # Test D: confirm_bet with negative stake
            env.db_manager.confirm_bet(event_code="84436", confirmed=True, stake_huf=-500.0)
            with env.get_connection() as conn:
                r = conn.execute("SELECT stake_huf FROM virtual_bets WHERE event_code = '84436'").fetchone()
                self.assertEqual(r["stake_huf"], 0.0)

            # Test E: confirm_bet with string numeric stake
            env.db_manager.confirm_bet(event_code="84436", confirmed=True, stake_huf="2500.50")
            with env.get_connection() as conn:
                r = conn.execute("SELECT stake_huf FROM virtual_bets WHERE event_code = '84436'").fetchone()
                self.assertEqual(r["stake_huf"], 2500.50)

    # -------------------------------------------------------------------------
    # 3. PATHOLOGICAL EVENT CODES & MALFORMED INPUTS
    # -------------------------------------------------------------------------
    def test_adv_04_pathological_event_codes_handling(self):
        """
        Adversarial test: empty codes, mixed-type codes, invalid JSON strings.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # A: Empty list
            t_id = env.db_manager.record_ticket_submission("daily", today_str, [], total_stake_huf=1500.0)
            self.assertGreater(t_id, 0)
            st = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertEqual(st["event_codes"], [])

            # B: Whitespace and mixed empty strings
            t_id = env.db_manager.record_ticket_submission("daily", today_str, ["84436", "   ", "", "10220"], 1500.0)
            st = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertEqual(set(st["event_codes"]), {"84436", "10220"})

            # C: String JSON format passed as event_codes
            t_id = env.db_manager.record_ticket_submission("daily", today_str, '["84436", "21526"]', 1500.0)
            st = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertEqual(set(st["event_codes"]), {"84436", "21526"})

            # D: Broken JSON string passed as event_codes
            t_id = env.db_manager.record_ticket_submission("daily", today_str, '{broken json', 1500.0)
            st = env.db_manager.get_ticket_submission_status("daily", today_str)
            self.assertEqual(st["event_codes"], ['{broken json'])

    # -------------------------------------------------------------------------
    # 4. API FUZZING & BOUNDARY TESTS (/api/confirm-bet)
    # -------------------------------------------------------------------------
    def test_adv_05_api_confirm_bet_fuzzing(self):
        """
        Adversarial API tests: missing bodies, unknown matches, string flags, idempotency.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85)

            # A: Empty payload -> 400
            res = env.client.post("/api/confirm-bet", json={})
            self.assertEqual(res.status_code, 400)
            self.assertEqual(res.json().get("status"), "ERROR")

            # B: Non-existent match -> 400
            res = env.client.post("/api/confirm-bet", json={"event_code": "99999", "confirmed": True})
            self.assertEqual(res.status_code, 400)
            self.assertEqual(res.json().get("status"), "ERROR")

            # C: Short code with padding: "436" should NOT match unless "00436" exists
            res = env.client.post("/api/confirm-bet", json={"event_code": "436", "confirmed": True})
            self.assertEqual(res.status_code, 400)

            # D: Event code with whitespace: "  84436  " -> trimmed and matched
            res = env.client.post("/api/confirm-bet", json={"event_code": "  84436  ", "confirmed": True, "stake_huf": 2000.0})
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json().get("confirmed"))

            # E: Idempotent confirm: calling confirm twice returns 200
            res2 = env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": True})
            self.assertEqual(res2.status_code, 200)

            # F: Idempotent unconfirm: calling unconfirm twice returns 200
            res_u1 = env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": False})
            self.assertEqual(res_u1.status_code, 200)
            self.assertFalse(res_u1.json().get("confirmed"))

            res_u2 = env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": False})
            self.assertEqual(res_u2.status_code, 200)
            self.assertFalse(res_u2.json().get("confirmed"))

    # -------------------------------------------------------------------------
    # 5. HYDRATION MATRIX & SLIP SUBMISSION LOGIC (/api/player-bets)
    # -------------------------------------------------------------------------
    def test_adv_06_hydration_matrix_and_ticket_submitted_flag(self):
        """
        Adversarial test: checks the exact conditions under which ticket_submitted
        evaluates to True or False across multiple matches.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=False)
            env.seed_match_and_bet("10220", "Debrecen vs Ferencváros", 2.10, confirmed=False)

            # Stage 1: Neither bet confirmed -> ticket_submitted = False
            res1 = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res1.status_code, 200)
            d1 = res1.json()
            self.assertFalse(d1.get("ticket_submitted"))
            for b in d1.get("bets", []):
                self.assertFalse(b.get("confirmed_by_user"))

            # Stage 2: Confirm only 1 of 2 bets -> ticket_submitted remains False
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": True})
            res2 = env.client.get("/api/player-bets?package_type=daily")
            d2 = res2.json()
            self.assertFalse(d2.get("ticket_submitted"), "Partial confirmation must NOT mark ticket_submitted=True")
            b_84436 = next(b for b in d2.get("bets", []) if b.get("event_code") == "84436")
            b_10220 = next(b for b in d2.get("bets", []) if b.get("event_code") == "10220")
            self.assertTrue(b_84436.get("confirmed_by_user"))
            self.assertFalse(b_10220.get("confirmed_by_user"))

            # Stage 3: Confirm the second bet -> all bets confirmed -> ticket_submitted = True
            env.client.post("/api/confirm-bet", json={"event_code": "10220", "confirmed": True})
            res3 = env.client.get("/api/player-bets?package_type=daily")
            d3 = res3.json()
            self.assertTrue(d3.get("ticket_submitted"), "All confirmed bets must mark ticket_submitted=True")

            # Stage 4: Unconfirm 1 bet -> ticket_submitted reverts to False
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": False})
            res4 = env.client.get("/api/player-bets?package_type=daily")
            d4 = res4.json()
            self.assertFalse(d4.get("ticket_submitted"), "Unconfirming one bet must revert ticket_submitted to False")

            # Stage 5: Explicit daily_tickets record overrides and sets ticket_submitted = True
            env.db_manager.record_ticket_submission("daily", today_str, ["84436", "10220"], 3000.0)
            res5 = env.client.get("/api/player-bets?package_type=daily")
            d5 = res5.json()
            self.assertTrue(d5.get("ticket_submitted"), "Record in daily_tickets must enforce ticket_submitted=True")

    # -------------------------------------------------------------------------
    # 6. CAPITAL PROTECTION COEXISTENCE
    # -------------------------------------------------------------------------
    def test_adv_07_capital_protection_and_user_active_slip_coexistence(self):
        """
        Adversarial test: Engine reports CAPITAL_PROTECTION_NO_EV (0 +EV in market),
        but user previously confirmed a bet.
        Verifies:
        - Diagnostics reports CAPITAL_PROTECTION_NO_EV
        - Strategy decision displays USER_ACTIVE_SLIP
        - Selected bets contains the user's active bet
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # Record engine diagnostics as CAPITAL_PROTECTION_NO_EV
            env.db_manager.record_engine_run_diagnostics({
                "run_date": today_str,
                "matches_scanned": 450,
                "matches_evaluated": 450,
                "plus_ev_count": 0,
                "status_code": "CAPITAL_PROTECTION_NO_EV",
                "status_message": "🛡️ TŐKEVÉDELEM: 0 db +EV lehetőség a mai piacon."
            })

            # Seed a match and confirm it
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=True)

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()

            # Strategy decision must reflect active user slip
            strat = data.get("strategy_decision", {})
            self.assertEqual(strat.get("strategy_type"), "USER_ACTIVE_SLIP")
            self.assertIn("AKTÍV SZELVÉNY", strat.get("badge", ""))

            # Diagnostics must preserve CAPITAL_PROTECTION_NO_EV
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("status_code"), "CAPITAL_PROTECTION_NO_EV")
            self.assertEqual(diag.get("plus_ev_count"), 0)

            # Bets list must contain the confirmed bet
            bets = data.get("bets", [])
            self.assertEqual(len(bets), 1)
            self.assertEqual(bets[0].get("event_code"), "84436")
            self.assertTrue(bets[0].get("confirmed_by_user"))

    # -------------------------------------------------------------------------
    # 7. DATABASE INTEGRITY & CLEAN AUDIT
    # -------------------------------------------------------------------------
    def test_adv_08_schema_integrity_and_pragmas(self):
        """
        Adversarial test: runs PRAGMA integrity_check and PRAGMA foreign_key_check.
        """
        with isolated_test_env() as env:
            with env.get_connection() as conn:
                ic = conn.execute("PRAGMA integrity_check").fetchall()
                self.assertEqual(len(ic), 1)
                self.assertEqual(ic[0][0], "ok", f"SQLite integrity check failed: {ic}")

                fk = conn.execute("PRAGMA foreign_key_check").fetchall()
                self.assertEqual(len(fk), 0, f"SQLite foreign key check failed: {fk}")

if __name__ == "__main__":
    unittest.main()
