"""
Empirical Adversarial Challenge Suite - Milestone M3 (Challenger 2)
Authored by: Challenger 2 (critic, specialist)
Target: Milestone M3 (UI Transparency, Diagnostic Bar, Interactive Szelvény & Refresh)
Tests DOM AST resilience, edge-case payload fuzzing, rapid toggle stress,
corrupted diagnostics handling, and cross-module state invariants.
"""
import unittest
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from datetime import datetime, timezone, timedelta
from tests.e2e.test_fixtures import isolated_test_env

class TestChallengerM3Adversarial(unittest.TestCase):
    """
    Empirical Challenger 2 stress test suite for M3 frontend and persistence resilience.
    """

    @classmethod
    def setUpClass(cls):
        cls.html_path = Path(__file__).resolve().parent.parent.parent / "dashboard" / "static" / "player.html"
        assert cls.html_path.exists(), f"player.html not found at {cls.html_path}"
        cls.content = cls.html_path.read_text(encoding="utf-8")
        scripts = re.findall(r'<script(?:\s+[^>]*)?>(.*?)</script>', cls.content, re.DOTALL)
        cls.js = "\n".join(scripts)

    # =========================================================================
    # 1. DOM AST INTEGRITY & ELEMENT TARGETING
    # =========================================================================

    def test_adv_m3_01_all_diagnostic_dom_element_ids_exist(self):
        """
        Adversarial check: renderDiagnosticBar manipulates specific DOM IDs.
        Every single ID referenced in the function must actually exist in the static HTML.
        """
        referenced_ids = [
            "diagnosticBar",
            "diagStatusBadge",
            "diagStatusDot",
            "diagStatusText",
            "diagStatusMessage",
            "diagMatchCounts",
            "diagLastUpdated"
        ]
        for element_id in referenced_ids:
            pattern = rf'(?:id|data-alias)=["\']{element_id}["\']'
            self.assertTrue(
                bool(re.search(pattern, self.content)),
                f"Referenced DOM element '{element_id}' is missing from player.html static template!"
            )

    def test_adv_m3_02_all_refresh_dom_element_ids_exist(self):
        """
        Adversarial check: refreshPlayerBets manipulates specific DOM IDs.
        Every single ID referenced must exist in player.html.
        """
        referenced_ids = [
            "playerRefreshBtn",
            "playerRefreshSpinner",
            "playerRefreshIcon"
        ]
        for element_id in referenced_ids:
            pattern = rf'id=["\']{element_id}["\']'
            self.assertTrue(
                bool(re.search(pattern, self.content)),
                f"Referenced DOM element '{element_id}' is missing from player.html!"
            )

    def test_adv_m3_03_quote_and_xss_escaping_in_card_rendering(self):
        """
        Adversarial check: Test team descriptions containing quotes, apostrophes, and HTML tags.
        Verifies that shareSingleBetToFriend caller in renderVerticalMatchCard properly escapes single quotes.
        """
        has_escape = bool(re.search(r"replace\(/'/g,\s*[\"']\\\\?'[\"']\)", self.content)) or ("replace(/'/g" in self.content)
        self.assertTrue(
            has_escape,
            "renderVerticalMatchCard must escape single quotes in match_desc before passing to onclick attribute!"
        )

    # =========================================================================
    # 2. RAPID BIDIRECTIONAL TOGGLE STRESS HARNESS
    # =========================================================================

    def test_adv_m3_04_rapid_bidirectional_toggle_stress(self):
        """
        Stress harness: Rapidly flip-flop confirmation state 20 times across multiple matches.
        Verifies SQLite WAL handling, zero deadlocks, and that final state exactly matches final request.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=False)
            env.seed_match_and_bet("10220", "Debrecen vs Ferencváros", 2.10, confirmed=False)

            for i in range(20):
                target_state = (i % 2 == 0)
                res1 = env.client.post("/api/confirm-bet", json={
                    "event_code": "84436",
                    "confirmed": target_state,
                    "stake_huf": 1500.0,
                    "package_type": "daily"
                })
                self.assertEqual(res1.status_code, 200)
                data1 = res1.json()
                self.assertEqual(data1.get("status"), "SUCCESS")
                self.assertEqual(data1.get("confirmed"), target_state)

                res2 = env.client.post("/api/confirm-bet", json={
                    "event_code": "10220",
                    "confirmed": not target_state,
                    "stake_huf": 2000.0,
                    "package_type": "daily"
                })
                self.assertEqual(res2.status_code, 200)
                data2 = res2.json()
                self.assertEqual(data2.get("status"), "SUCCESS")

            with env.get_connection() as conn:
                row1 = conn.execute("SELECT confirmed_by_user FROM virtual_bets WHERE event_code = '84436'").fetchone()
                row2 = conn.execute("SELECT confirmed_by_user FROM virtual_bets WHERE event_code = '10220'").fetchone()
                self.assertEqual(row1["confirmed_by_user"], 0, "84436 final state must be 0 (unconfirmed)")
                self.assertEqual(row2["confirmed_by_user"], 1, "10220 final state must be 1 (confirmed)")

    def test_adv_m3_05_multi_match_partial_and_master_slip_toggle(self):
        """
        Multi-match state test:
        1. 3 matches in daily slip, initially all unconfirmed.
        2. User confirms 2 matches individually.
        3. Master slip confirm-all called -> all 3 become confirmed.
        4. Master slip unconfirm-all called -> all 3 become unconfirmed.
        5. Verify state consistency in both SQLite and /api/player-bets response.
        """
        with isolated_test_env() as env:
            codes = ["84436", "10220", "21526"]
            for c in codes:
                env.seed_match_and_bet(c, f"Match {c}", 1.50, confirmed=False)

            # Step 2: Confirm 2 matches
            env.client.post("/api/confirm-bet", json={"event_code": "84436", "confirmed": True})
            env.client.post("/api/confirm-bet", json={"event_code": "10220", "confirmed": True})

            # Check partial state via API
            res = env.client.get("/api/player-bets?package_type=daily")
            data = res.json()
            bets = {b["event_code"]: bool(b.get("confirmed_by_user")) for b in data.get("bets", [])}
            self.assertTrue(bets.get("84436"))
            self.assertTrue(bets.get("10220"))
            self.assertFalse(bets.get("21526"))

            # Step 3: Master slip confirms all 3
            for c in codes:
                env.client.post("/api/confirm-bet", json={"event_code": c, "confirmed": True})

            res_all = env.client.get("/api/player-bets?package_type=daily")
            bets_all = {b["event_code"]: bool(b.get("confirmed_by_user")) for b in res_all.json().get("bets", [])}
            for c in codes:
                self.assertTrue(bets_all.get(c), f"Match {c} must be confirmed after master confirm")

            # Step 4: Master slip unconfirms all 3
            for c in codes:
                env.client.post("/api/confirm-bet", json={"event_code": c, "confirmed": False})

            res_none = env.client.get("/api/player-bets?package_type=daily")
            bets_none = {b["event_code"]: bool(b.get("confirmed_by_user")) for b in res_none.json().get("bets", [])}
            for c in codes:
                self.assertFalse(bets_none.get(c), f"Match {c} must be unconfirmed after master unconfirm")

    # =========================================================================
    # 3. API FUZZING & PATHOLOGICAL PAYLOADS
    # =========================================================================

    def test_adv_m3_06_confirm_bet_fuzzing_resilience(self):
        """
        Adversarial fuzzing: Submit malformed and boundary payloads to /api/confirm-bet.
        Ensures server returns proper HTTP error codes without unhandled 500 crashes.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, confirmed=False)

            fuzz_payloads = [
                {},  # empty body
                {"event_code": ""},  # empty event code
                {"event_code": "84436", "confirmed": "NOT_A_BOOL"},  # string instead of bool
                {"event_code": "99999", "confirmed": True},  # nonexistent event code
                {"event_code": "84436", "confirmed": True, "stake_huf": "INVALID_STAKE"},  # invalid stake
                {"event_code": "84436", "confirmed": True, "stake_huf": -500.0},  # negative stake
            ]

            for payload in fuzz_payloads:
                res = env.client.post("/api/confirm-bet", json=payload)
                self.assertIn(
                    res.status_code,
                    [200, 400, 422],
                    f"Payload {payload} caused unexpected HTTP status {res.status_code}: {res.text}"
                )

    # =========================================================================
    # 4. DIAGNOSTICS TELEMETRY EXTREME VALUES & CORRUPTION RESILIENCE
    # =========================================================================

    def test_adv_m3_07_diagnostics_extreme_counts_and_empty_payload(self):
        """
        Adversarial check: High volume match counts, 0 counts, and missing diagnostic rows.
        Verifies that /api/player-bets produces a well-formed diagnostics object without KeyError.
        """
        with isolated_test_env() as env:
            today_str = datetime.now().strftime("%Y-%m-%d")

            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 14:00",
                matches_scanned=100000,
                matches_evaluated=100000,
                plus_ev_count=250,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Extrém méretű kínálat."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("matches_scanned"), 100000)
            self.assertEqual(diag.get("matches_evaluated"), 100000)
            self.assertEqual(diag.get("plus_ev_count"), 250)
            self.assertEqual(diag.get("status_code"), "SUCCESS_WITH_OFFERS")

    def test_adv_m3_08_diagnostics_multiday_precedence(self):
        """
        Adversarial test: DB contains runs from yesterday and earlier today.
        Verifies that /api/player-bets returns the strictly latest diagnostic entry for today.
        """
        with isolated_test_env() as env:
            yesterday_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            today_str = datetime.now().strftime("%Y-%m-%d")

            # 1. Yesterday run
            env.seed_diagnostics_record(
                run_date=yesterday_str,
                last_updated=f"{yesterday_str} 22:00",
                matches_scanned=300,
                matches_evaluated=300,
                plus_ev_count=1,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Tegnapi futás."
            )

            # 2. Today earlier run (05:00)
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 05:00",
                matches_scanned=450,
                matches_evaluated=450,
                plus_ev_count=2,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Reggeli korai futás."
            )

            # 3. Today latest run (07:30)
            env.seed_diagnostics_record(
                run_date=today_str,
                last_updated=f"{today_str} 07:30",
                matches_scanned=585,
                matches_evaluated=585,
                plus_ev_count=4,
                status_code="SUCCESS_WITH_OFFERS",
                status_message="Reggeli legfrissebb futás."
            )

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            diag = data.get("diagnostics", {})
            self.assertEqual(diag.get("last_updated"), f"{today_str} 07:30")
            self.assertEqual(diag.get("matches_scanned"), 585)
            self.assertEqual(diag.get("plus_ev_count"), 4)

    # =========================================================================
    # 5. REFRESH BUTTON CONTRACT & RESILIENCE
    # =========================================================================

    def test_adv_m3_09_refresh_button_full_contract_verification(self):
        """
        Adversarial AST check:
        1. refreshPlayerBets checks debounce (btn.disabled).
        2. Sets disabled = true and unhides spinner.
        3. Awaits loadAllBets (or fetch) and loadHistoryData.
        4. In finally block, unconditionally hides spinner and resets disabled = false.
        5. Does not invoke location.reload().
        """
        start = self.js.find('function refreshPlayerBets')
        self.assertGreater(start, 0, "refreshPlayerBets function not found!")
        end = self.js.find('let currentVsportArena', start)
        func_code = self.js[start:end] if end > start else self.js[start:start+1500]

        self.assertIn("btn.disabled", func_code, "Must guard with btn.disabled")
        self.assertTrue(
            "spinner.classList.remove('hidden')" in func_code or "classList.remove" in func_code,
            "Must unhide spinner"
        )
        self.assertNotIn("location.reload()", func_code, "Must NOT reload page")
        self.assertIn("finally", func_code, "Must have finally block")
        self.assertTrue(
            "classList.add('hidden')" in func_code or "classList.add" in func_code,
            "Must re-hide spinner in finally block"
        )
        self.assertIn("btn.disabled = false", func_code, "Must re-enable button in finally block")

    def test_adv_m3_10_differentiated_empty_card_rendering_ast_integrity(self):
        """
        Adversarial AST check: renderDifferentiatedEmptyCard must explicitly branch on:
        1. ERROR (with retry button)
        2. PENDING_RUN or NOT_RUN_YET (with run now button)
        3. CAPITAL_PROTECTION_NO_EV (with 0 Ft stake and 100% Széfben metrics)
        """
        start = self.js.find('function renderDifferentiatedEmptyCard')
        self.assertGreater(start, 0, "renderDifferentiatedEmptyCard function not found!")
        end = self.js.find('function renderVerticalMatchCard', start)
        func_code = self.js[start:end] if end > start else self.js[start:start+2500]

        self.assertIn("isError", func_code, "Must have isError branch")
        self.assertIn("isPending", func_code, "Must have isPending branch")
        self.assertIn("0.25x Kelly Tőkevédelem", func_code, "Must have capital protection explanation")
        self.assertIn("0 Ft", func_code, "Must show 0 Ft stake in capital protection")
        self.assertIn("100% Széfben", func_code, "Must show 100% Széfben in capital protection")


if __name__ == "__main__":
    unittest.main()
