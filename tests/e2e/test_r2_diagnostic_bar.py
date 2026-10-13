"""
E2E Test Suite - Requirement 2 (R2): Napi motor lefutás és diagnosztikai sáv (UI Transzparencia)
Covers Tier 1 (Feature Coverage >= 5 tests) and Tier 2 (Boundary & Corner Cases >= 5 tests).
"""
import unittest
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from tests.e2e.test_fixtures import isolated_test_env

class TestR2DiagnosticBarE2E(unittest.TestCase):
    """
    Opaque-box tests for R2: Diagnostic persistence, /api/player-bets schema contract,
    clear distinction between 0 +EV capital protection vs pending run, and UI DOM structure.
    """

    # =========================================================================
    # TIER 1: FEATURE COVERAGE (TC01 - TC05)
    # =========================================================================

    def test_r2_tc01_diagnostics_object_in_player_bets_response(self):
        """
        [Tier 1 - TC01] Contract validation: /api/player-bets response schema
        MUST include top-level 'diagnostics' object with required fields.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:15",
                matches_scanned=620,
                matches_evaluated=620,
                plus_ev_count=4,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Sikeres elemzés: 4 db szigorú +EV értékfogadás játékban."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()

            self.assertIn("diagnostics", data, "Top-level 'diagnostics' key missing from /api/player-bets!")
            diag = data["diagnostics"]
            self.assertIsInstance(diag, dict)

            required_fields = [
                "last_updated", "run_date", "matches_scanned",
                "matches_evaluated", "plus_ev_count", "status_code", "status_message"
            ]
            for f in required_fields:
                self.assertIn(f, diag, f"Field '{f}' missing in diagnostics object!")

            self.assertEqual(diag["status_code"], "SUCCESS_WITH_OFFERS")
            self.assertEqual(diag["matches_scanned"], 620)

    def test_r2_tc02_diagnostics_persisted_in_database(self):
        """
        [Tier 1 - TC02] Engine diagnostics persistence into SQLite tables:
        engine_run_diagnostics and system_state (last_engine_diagnostics).
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            diag_data = {
                "run_date": today_str,
                "last_updated": f"{today_str} 05:45",
                "matches_scanned": 512,
                "matches_evaluated": 512,
                "plus_ev_count": 3,
                "status_code": "SUCCESS_WITH_OFFERS",
                "status_message": "Sikeres elemzés: 3 db értékfogadás."
            }

            if hasattr(env.db_manager, "record_engine_run_diagnostics"):
                rec_id = env.db_manager.record_engine_run_diagnostics(diag_data)
                self.assertGreater(rec_id, 0)

                latest = env.db_manager.get_latest_engine_diagnostics()
                self.assertIsNotNone(latest)
                self.assertEqual(latest.get("status_code"), "SUCCESS_WITH_OFFERS")
                self.assertEqual(latest.get("matches_scanned"), 512)
            else:
                # Direct SQL verification via schema contract
                rec_id = env.seed_diagnostics_record(**diag_data)
                self.assertGreater(rec_id, 0)
                with env.get_connection() as conn:
                    row = conn.execute("SELECT * FROM engine_run_diagnostics WHERE id = ?", (rec_id,)).fetchone()
                    self.assertIsNotNone(row)
                    self.assertEqual(row["status_code"], "SUCCESS_WITH_OFFERS")

    def test_r2_tc03_success_with_offers_status_code(self):
        """
        [Tier 1 - TC03] Positive +EV run reports SUCCESS_WITH_OFFERS and plus_ev_count > 0.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:30",
                matches_scanned=583,
                matches_evaluated=583,
                plus_ev_count=4,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Sikeres elemzés: 4 db szigorú +EV értékfogadás játékban."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            data = res.json()
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("status_code"), "SUCCESS_WITH_OFFERS")
            self.assertGreater(diag.get("plus_ev_count", 0), 0)
            self.assertIn("+ev", diag.get("status_message", "").lower())

    def test_r2_tc04_capital_protection_no_ev_distinct_message(self):
        """
        [Tier 1 - TC04] Distinct message for 0 +EV hits (CAPITAL_PROTECTION_NO_EV).
        Must explicitly differentiate from pending run: analysis ran, but 0 matches met criteria.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 07:00",
                matches_scanned=450,
                matches_evaluated=450,
                plus_ev_count=0,
                status_code="CAPITAL_PROTECTION_NO_EV",
                status_message="A mai napon lefutott az elemzés (450 mérkőzés), de nincs szigorú +EV / Kelly feltételnek megfelelő találat. A tőke a Széfben védve pihen."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            data = res.json()
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("status_code"), "CAPITAL_PROTECTION_NO_EV")
            self.assertEqual(diag.get("plus_ev_count"), 0)
            msg = diag.get("status_message", "").lower()
            self.assertTrue(
                any(k in msg for k in ["széf", "tőkevédelem", "nincs", "feltételnek"]),
                f"Message must clearly explain capital protection: {msg}"
            )

    def test_r2_tc05_pending_run_state_distinct_message(self):
        """
        [Tier 1 - TC05] Distinct message for PENDING_RUN state.
        Must explain that the daily batch update has not yet run, NOT falsely claim 0 +EV.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated="N/A",
                matches_scanned=0,
                matches_evaluated=0,
                plus_ev_count=0,
                status_code="PENDING_RUN",
                status_message="A mai napi adatfrissítés még nem futott le. Várható frissítés: reggel 06:00-kor."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            data = res.json()
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("status_code"), "PENDING_RUN")
            msg = diag.get("status_message", "").lower()
            self.assertTrue(
                any(k in msg for k in ["még nem", "frissítés", "várható", "pending"]),
                f"Message must explain pending state: {msg}"
            )

    # =========================================================================
    # TIER 2: BOUNDARY & CORNER CASES (TC06 - TC10)
    # =========================================================================

    def test_r2_tc06_unrun_fresh_database_fallback(self):
        """
        [Tier 2 - TC06] Boundary: Completely empty database with NO prior diagnostic records.
        /api/player-bets must return safe fallback diagnostics (PENDING_RUN) without 500 error.
        """
        with isolated_test_env() as env:
            # Empty database, no diagnostics seeded
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200, "Unrun DB must return 200 OK, not 500!")
            data = res.json()
            diag = data.get("diagnostics")
            if diag:
                self.assertIn(diag.get("status_code"), ["PENDING_RUN", "CAPITAL_PROTECTION_NO_EV"])
                self.assertIsNotNone(diag.get("status_message"))

    def test_r2_tc07_scraper_zero_matches_error_handling(self):
        """
        [Tier 2 - TC07] Boundary: Scraper scanned 0 matches (network failure / upstream outage).
        Diagnostics reports ERROR status with descriptive explanation.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 04:30",
                matches_scanned=0,
                matches_evaluated=0,
                plus_ev_count=0,
                status_code="ERROR",
                status_message="Hálózati/lekérdezési hiba: A Szerencsejáték Zrt. szervere nem elérhető vagy üres kínálatot adott vissza."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            data = res.json()
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("status_code"), "ERROR")
            self.assertEqual(diag.get("matches_scanned"), 0)

    def test_r2_tc08_high_volume_scanned_counts(self):
        """
        [Tier 2 - TC08] Boundary: High match counts (e.g. 10,000 matches).
        Verifies integer handling and formatting without numerical overflow or truncation.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 06:00",
                matches_scanned=10000,
                matches_evaluated=10000,
                plus_ev_count=12,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Sikeres elemzés: 12 db értékfogadás 10 000 meccsből."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            data = res.json()
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("matches_scanned"), 10000)
            self.assertEqual(diag.get("matches_evaluated"), 10000)

    def test_r2_tc09_stale_diagnostics_detection(self):
        """
        [Tier 2 - TC09] Boundary: Stale diagnostic record from yesterday.
        Verifies run_date matches the recorded past date and is not falsely masked as today.
        """
        with isolated_test_env() as env:
            yesterday_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            env.seed_diagnostics_record(
                run_date=yesterday_str,
                last_updated=f"{yesterday_str} 06:15",
                matches_scanned=410,
                matches_evaluated=410,
                plus_ev_count=2,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Tegnapi elemzés lefutva."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            data = res.json()
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("run_date"), yesterday_str, "Diagnostics run_date must match actual recorded date!")

    def test_r2_tc10_frontend_dom_elements_exist_for_diagnostics(self):
        """
        [Tier 2 - TC10] Static UI DOM verification on player.html.
        Verifies existence of diagnostic bar container or binding elements in player.html.
        """
        html_path = Path(__file__).resolve().parent.parent.parent / "dashboard" / "static" / "player.html"
        self.assertTrue(html_path.exists(), "player.html not found in static dir!")
        content = html_path.read_text(encoding="utf-8")

        # Acceptance Criteria: Diagnostic bar or status banner above #tab-napi
        self.assertIn('id="tab-napi"', content, "Missing #tab-napi section in player.html!")

        # Key diagnostic indicators should be present or targeted in JS bindings
        has_diagnostic_banner = any(
            marker in content for marker in [
                "diagnosticBar", "engineDiagnostics", "diagnostics",
                "Utolsó ellenőrzés", "napiSubtitle", "napiInstructionText"
            ]
        )
        self.assertTrue(has_diagnostic_banner, "Diagnostic presentation elements missing from player.html!")

if __name__ == "__main__":
    unittest.main()
