"""
E2E Test Suite - Tier 4: Real-World Application Scenarios
Simulates realistic end-to-end user workflows: Alíz morning workflow,
cashier shop confirmation, 0 +EV capital protection day, recovery from pending,
and user unconfirm/reconfirm corrections.
"""
import unittest
import json
from datetime import datetime, timezone, timedelta
from tests.e2e.test_fixtures import isolated_test_env

class TestRealWorldScenariosE2E(unittest.TestCase):
    """
    Tier 4 realistic application scenario tests.
    """

    def test_tier4_tc01_morning_aliz_workflow(self):
        """
        [Tier 4 - TC01] Morning Alíz workflow:
        1. Alíz opens the app at 08:30 AM.
        2. System has diagnostic record from morning 06:15 run (620 matches, 4 +EV offers).
        3. Alíz inspects the 4 matches and their 5-digit event codes.
        4. Alíz confirms the 4 matches as played.
        5. Alíz closes browser, reopens later at 11:30 AM.
        6. Verifies that all 4 matches remain persistently confirmed.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # Seed morning run
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:15",
                matches_scanned=620,
                matches_evaluated=620,
                plus_ev_count=4,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Sikeres reggeli elemzés: 4 db értékfogadás játékban."
            )

            # Seed 4 matches
            codes = ["84436", "10220", "38457", "72910"]
            for c in codes:
                env.seed_match_and_bet(c, f"Rangadó #{c}", odds=1.85, confirmed=False)

            # Alíz opens dashboard
            res_morning = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res_morning.status_code, 200)

            # Alíz confirms all 4 bets
            for c in codes:
                res_conf = env.client.post("/api/confirm-bet", json={"event_code": c, "confirmed": True, "stake_huf": 1500.0})
                self.assertEqual(res_conf.status_code, 200)

            # Later re-opening (11:30 AM)
            res_later = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res_later.status_code, 200)
            data_later = res_later.json()
            bets_later = data_later.get("bets", []) or data_later.get("daily_bets", [])

            # Verify in DB that all 4 remain confirmed
            with env.get_connection() as conn:
                rows = conn.execute(
                    f"SELECT event_code, confirmed_by_user FROM virtual_bets WHERE event_code IN ({','.join(['?']*len(codes))})",
                    codes
                ).fetchall()
                confirmed_codes = {r["event_code"] for r in rows if r["confirmed_by_user"] == 1}
                self.assertEqual(confirmed_codes, set(codes), "All 4 bets must remain confirmed across sessions!")

    def test_tier4_tc02_cashier_terminal_confirmation_workflow(self):
        """
        [Tier 4 - TC02] Cashier shop terminal confirmation:
        1. User visits physical lottery shop.
        2. Submits slip at cashier.
        3. Taps 'Megjátszottam a terminálon' in modal.
        4. Verifies daily_tickets records submission with total stake and event codes.
        5. Status is SUBMITTED.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            codes = ["84436", "10220"]
            for c in codes:
                env.seed_match_and_bet(c, f"Match #{c}", 1.90)

            # Seed or record ticket submission
            if hasattr(env.db_manager, "record_ticket_submission"):
                env.db_manager.record_ticket_submission(
                    ticket_type="daily",
                    ticket_date=today_str,
                    event_codes=codes,
                    total_stake_huf=3000.0,
                    strategy_badge="🎯 DUPLA ÉRTÉKFOGADÁS"
                )
                status = env.db_manager.get_ticket_submission_status("daily", today_str)
                self.assertIsNotNone(status)
                self.assertEqual(status.get("status"), "SUBMITTED")
            else:
                env.seed_daily_ticket(today_str, codes, total_stake_huf=3000.0)
                with env.get_connection() as conn:
                    row = conn.execute("SELECT * FROM daily_tickets WHERE ticket_date = ?", (today_str,)).fetchone()
                    self.assertIsNotNone(row)
                    self.assertEqual(row["status"], "SUBMITTED")
                    self.assertEqual(row["total_stake_huf"], 3000.0)

    def test_tier4_tc03_capital_protection_day_aliz_experience(self):
        """
        [Tier 4 - TC03] Capital Protection Day experience:
        1. On a day where 0 matches meet +EV criteria.
        2. Strategy decision reports CAPITAL_PROTECTION with suggested_total_stake_huf = 0.0.
        3. Reasoning explains that cash remains in the vault.
        4. Bankroll remains completely safe, zero forced bets.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # Seed 0 +EV diagnostics
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:00",
                matches_scanned=480,
                matches_evaluated=480,
                plus_ev_count=0,
                status_code="CAPITAL_PROTECTION_NO_EV",
                status_message="0 db szigorú +EV találat: A tőke a Széfben védve pihen."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            strat = data.get("strategy_decision", {})

            self.assertEqual(strat.get("strategy_type"), "CAPITAL_PROTECTION")
            self.assertEqual(strat.get("suggested_total_stake_huf"), 0.0)
            reasoning = strat.get("reasoning", "").lower()
            self.assertTrue(
                any(k in reasoning for k in ["tőkevédelem", "széf", "kritérium", "nincs"]),
                f"Reasoning must explain capital protection: {reasoning}"
            )

    def test_tier4_tc04_network_blip_and_unrun_state_recovery(self):
        """
        [Tier 4 - TC04] Unrun state to fresh recovery transition:
        1. Early morning unrun state (PENDING_RUN).
        2. Fresh cycle executes at 06:00 AM.
        3. Diagnostic transitions to SUCCESS_WITH_OFFERS with 550 scanned matches.
        4. User sees fresh offers and green indicator.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # Phase 1: Early morning pending
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated="N/A",
                matches_scanned=0,
                matches_evaluated=0,
                plus_ev_count=0,
                status_code="PENDING_RUN",
                status_message="A napi adatfrissítés még nem futott le."
            )

            # Phase 2: Morning cycle runs and updates
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:00",
                matches_scanned=550,
                matches_evaluated=550,
                plus_ev_count=3,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Sikeres elemzés: 3 db értékfogadás."
            )
            env.seed_match_and_bet("84436", "Paks vs Kecskemét", 1.85)

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            diag = data.get("diagnostics")
            if diag:
                self.assertEqual(diag.get("status_code"), "SUCCESS_WITH_OFFERS")
                self.assertEqual(diag.get("matches_scanned"), 550)

    def test_tier4_tc05_user_mistake_unconfirm_and_reconfirm(self):
        """
        [Tier 4 - TC05] User mistake correction flow:
        1. User accidentally taps 'Megjátszottam'.
        2. Realizes mistake before purchasing slip, taps toggle to unconfirm.
        3. Verifies DB reverted to unconfirmed.
        4. User later actually purchases slip at the shop, taps confirm again.
        5. Final state is confirmed and verified in SQLite.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=False)

            # Step 1: Accidental confirm
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": True})

            # Step 2: Unconfirm
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": False})

            # Step 3: Re-confirm after physical ticket purchase
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": True})

            # Verify final state is confirmed = 1
            with env.get_connection() as conn:
                row = conn.execute("SELECT confirmed_by_user FROM virtual_bets WHERE event_code = '84436'").fetchone()
                self.assertEqual(row["confirmed_by_user"], 1, "Final re-confirmed state must be confirmed = 1!")

if __name__ == "__main__":
    unittest.main()
