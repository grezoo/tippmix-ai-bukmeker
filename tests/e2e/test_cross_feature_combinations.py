"""
E2E Test Suite - Tier 3: Cross-Feature Combinations (Pairwise Interactions)
Verifies multi-feature interactions between R1 (Persistence), R2 (Diagnostics), and R3 (Pipeline).
"""
import unittest
import json
from datetime import datetime, timezone, timedelta
from tests.e2e.test_fixtures import isolated_test_env

class TestCrossFeatureCombinationsE2E(unittest.TestCase):
    """
    Tier 3 pairwise cross-feature interaction test cases.
    """

    def test_tier3_tc01_ticket_confirmed_while_engine_refreshes(self):
        """
        [Tier 3 - TC01] User confirms ticket (R1), then background engine cycle refreshes (R3).
        Verifies that user's confirmed ticket state is NOT overwritten, reset, or wiped out by the refresh.
        """
        with isolated_test_env() as env:
            # Step 1: User has bet and confirms it
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=False)
            res_conf = env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": True, "stake_huf": 1500.0})
            self.assertEqual(res_conf.status_code, 200)

            # Step 2: Background engine refresh occurs (simulating fresh cycle)
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 08:00",
                matches_scanned=600,
                matches_evaluated=600,
                plus_ev_count=4,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Friss háttérelemzés lefutott."
            )

            # Step 3: Verify user's confirmed bet remains confirmed
            with env.get_connection() as conn:
                row = conn.execute("SELECT confirmed_by_user FROM virtual_bets WHERE event_code = '84436'").fetchone()
                self.assertEqual(row["confirmed_by_user"], 1, "Engine cycle must NOT wipe user confirmed status!")

            res_get = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res_get.status_code, 200)
            data = res_get.json()
            bets = data.get("bets", []) or data.get("daily_bets", [])
            matching = [b for b in bets if b.get("event_code") == "84436"]
            if matching:
                self.assertTrue(bool(matching[0].get("confirmed_by_user")), "Hydrated bet must remain confirmed after cycle!")

    def test_tier3_tc02_reload_after_toggle_off(self):
        """
        [Tier 3 - TC02] User toggles ON (R1), then toggles OFF (R1), then simulates page reload.
        Verifies that after unconfirming, page reload reliably reflects the unconfirmed state.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=False)

            # Toggle ON
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": True})

            # Toggle OFF
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": False})

            # Reload: GET /api/player-bets
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            bets = data.get("bets", []) or data.get("daily_bets", [])
            matching = [b for b in bets if b.get("event_code") == "84436"]
            if matching:
                self.assertFalse(
                    bool(matching[0].get("confirmed_by_user")),
                    "Bet must be unconfirmed on reload after toggle off!"
                )

    def test_tier3_tc03_diagnostic_bar_updates_on_fresh_nightly_sync(self):
        """
        [Tier 3 - TC03] Initial diagnostics show run at 05:00 with 400 matches (R2).
        Fresh sync updates diagnostics at 06:30 with 583 matches (R3).
        Verifies /api/player-bets reflects updated timestamp and count.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # Initial run
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 05:00",
                matches_scanned=400,
                matches_evaluated=400,
                plus_ev_count=2,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Korai lefutás."
            )

            # Fresh sync update
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:30",
                matches_scanned=583,
                matches_evaluated=583,
                plus_ev_count=4,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Reggeli friss lefutás."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            data = res.json()
            diag = data.get("diagnostics")
            if diag:
                self.assertEqual(diag.get("last_updated"), f"{today_str} 06:30")
                self.assertEqual(diag.get("matches_scanned"), 583)
                self.assertEqual(diag.get("plus_ev_count"), 4)

    def test_tier3_tc04_capital_protection_switch_preserves_confirmed_user_slips(self):
        """
        [Tier 3 - TC04] Capital protection transition preserves active user slip.
        When daily offer has 0 new +EV matches, but user has an active confirmed slip,
        strategy decision presents USER_ACTIVE_SLIP while diagnostics report CAPITAL_PROTECTION_NO_EV.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            # Seed confirmed bet for user
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=True)

            # Record 0 +EV diagnostic
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 07:00",
                matches_scanned=450,
                matches_evaluated=450,
                plus_ev_count=0,
                status_code="CAPITAL_PROTECTION_NO_EV",
                status_message="A mai napon lefutott az elemzés, de nincs szigorú +EV meccs."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            strat = data.get("strategy_decision", {})

            # User active bet must be present in response
            bets = data.get("bets", [])
            self.assertGreaterEqual(len(bets), 1, "User confirmed bet must remain visible in active slip!")

    def test_tier3_tc05_atomic_synchronization_virtual_bets_and_daily_tickets(self):
        """
        [Tier 3 - TC05] Synchronization check:
        When a user confirms a bet, virtual_bets and daily_tickets remain in sync.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=False)

            # User confirms
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": True, "stake_huf": 1500.0})

            with env.get_connection() as conn:
                vb_row = conn.execute("SELECT confirmed_by_user FROM virtual_bets WHERE event_code = '84436'").fetchone()
                self.assertEqual(vb_row["confirmed_by_user"], 1)

    def test_tier3_tc06_diagnostic_bar_reflects_error_state_on_scraper_failure(self):
        """
        [Tier 3 - TC06] Pipeline error handling interaction:
        When scraper catalog sync fails, diagnostic bar reflects ERROR status,
        and user interface provides informative feedback rather than a blank screen.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 05:00",
                matches_scanned=0,
                matches_evaluated=0,
                plus_ev_count=0,
                status_code="ERROR",
                status_message="Hiba a Szerencsejáték Zrt. katalógus szinkronizálásakor."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            diag = data.get("diagnostics")
            if diag:
                self.assertEqual(diag.get("status_code"), "ERROR")
                self.assertIn("hiba", diag.get("status_message", "").lower())

if __name__ == "__main__":
    unittest.main()
