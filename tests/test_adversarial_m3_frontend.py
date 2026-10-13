"""
Adversarial Stress Test Suite - Milestone M3 (UI Transparency & Interactive Szelvény)
Author: Challenger 1 (Empirical Challenger)

Attack Vectors:
1. Axis 1 - Onclick Integrity:
   Scans ALL static and dynamic template onclick handlers in `dashboard/static/player.html`.
   Verifies that 100% of onclick handlers resolve to defined JavaScript functions in scripts
   or standard browser environment globals.

2. Axis 2 - Diagnostic Data Fuzzing:
   Executes `renderDiagnosticBar` and `renderDifferentiatedEmptyCard` inside a real Chromium engine
   (Microsoft Edge Headless) with extreme, malformed, null, undefined, negative, and non-numeric inputs.
   Verifies resilience against crashes and identifies whether invalid data produces "NaN".

3. Axis 3 - Rapid Toggle Flapping & State Rollback:
   Tests `toggleBetConfirmation` and `confirmAllDailyBets` under rapid alternating clicks and
   simulated network rejections (HTTP 500 and network drop).
   Verifies optimistic UI updates and clean rollback to previous state upon failure.

4. Axis 4 - Debounce & Re-entrance Protection:
   Tests `refreshPlayerBets()` against rapid consecutive invocations while in-flight.
   Verifies that double-firing is blocked by the button disabled guard, the loading spinner is shown,
   and the finally block cleans up properly even when the underlying fetch throws.
"""

import sys
import os
import re
import json
import html
import tempfile
import unittest
import subprocess
from pathlib import Path
from bs4 import BeautifulSoup

# Ensure UTF-8 console output on Windows
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = PROJECT_ROOT / "dashboard" / "static" / "player.html"
EDGE_EXECUTABLE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class TestAdversarialM3Frontend(unittest.TestCase):
    """
    Adversarial verification of frontend resilience, state consistency,
    and AST integrity in `dashboard/static/player.html`.
    """

    @classmethod
    def setUpClass(cls):
        assert HTML_PATH.exists(), f"player.html not found at {HTML_PATH}"
        cls.html_content = HTML_PATH.read_text(encoding="utf-8")

        # Extract all scripts
        cls.script_blocks = re.findall(r'<script(?:\s+[^>]*)?>(.*?)</script>', cls.html_content, re.DOTALL)
        cls.main_js = cls.script_blocks[-1] if cls.script_blocks else ""

        # Extract defined function identifiers
        cls.defined_functions = set()
        for m in re.finditer(r'(?:async\s+)?function\s+([a-zA-Z0-9_$]+)\s*\(', cls.main_js):
            cls.defined_functions.add(m.group(1))
        for m in re.finditer(r'(?:const|let|var)\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[a-zA-Z0-9_$]+)?\s*=>', cls.main_js):
            cls.defined_functions.add(m.group(1))
        for m in re.finditer(r'(?:const|let|var)\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s+)?function', cls.main_js):
            cls.defined_functions.add(m.group(1))
        for m in re.finditer(r'window\.([a-zA-Z0-9_$]+)\s*=', cls.main_js):
            cls.defined_functions.add(m.group(1))

        cls.browser_globals = {
            'alert', 'confirm', 'prompt', 'console', 'window', 'document',
            'history', 'location', 'event', 'close', 'open', 'print',
            'setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'
        }

    def run_in_edge(self, js_test_code: str, html_body: str = "") -> dict:
        """
        Executes JavaScript within Microsoft Edge headless and extracts JSON results.
        """
        assert os.path.exists(EDGE_EXECUTABLE), f"Microsoft Edge not found at {EDGE_EXECUTABLE}"

        test_page = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body>
<div id="diagnosticBar">
    <div id="diagStatusBadge"></div>
    <div id="diagStatusDot"></div>
    <div id="diagStatusText"></div>
    <div id="diagStatusMessage"></div>
    <div id="diagMatchCounts"></div>
    <div id="diagLastUpdated"></div>
</div>
<button id="playerRefreshBtn">
    <span id="playerRefreshIcon">🔄</span>
    <span id="playerRefreshSpinner" class="hidden">⌛</span>
</button>
<div id="napiMatchesGrid"></div>
<div id="hetiMatchesGrid"></div>
<div id="napiMasterSlipBtn"></div>
{html_body}

<script>
// Mock runtime environment
window.dailyBetsData = [];
window.weeklyBetsData = [];
window.dailyStrategyData = {{}};
window.showToast = function(msg) {{ /* silent mock */ }};
window.loadHistoryData = async function() {{ /* silent mock */ }};

{self.main_js}

// Test harness execution wrapper
(async function() {{
    const __testResults = {{}};
    try {{
        {js_test_code}
    }} catch (__fatal) {{
        __testResults.__fatalError = __fatal.toString();
    }}

    const __out = document.createElement('script');
    __out.id = '__TEST_RESULT_OUTPUT__';
    __out.type = 'application/json';
    __out.textContent = JSON.stringify(__testResults);
    document.body.appendChild(__out);
}})();
</script>
</body>
</html>
"""
        with tempfile.NamedTemporaryFile('w', suffix='.html', delete=False, encoding='utf-8') as f:
            f.write(test_page)
            tmp_path = f.name

        try:
            cmd = [
                EDGE_EXECUTABLE,
                "--headless=new",
                "--disable-gpu",
                "--dump-dom",
                f"file:///{tmp_path.replace(os.sep, '/')}"
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
            m = re.search(r'<script id="__TEST_RESULT_OUTPUT__" type="application/json">(.*?)</script>', proc.stdout, re.DOTALL)
            if not m:
                raise RuntimeError(f"Edge execution failed to produce output! Output snippet: {proc.stdout[:400]}")
            raw_json = html.unescape(m.group(1))
            return json.loads(raw_json)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    # =========================================================================
    # AXIS 1: ONCLICK INTEGRITY & AST RESOLUTION
    # =========================================================================

    def test_adv_axis1_tc01_scan_all_static_and_dynamic_onclick_handlers(self):
        """
        [Axis 1 - TC01] Onclick integrity: Scan ALL onclick handlers in player.html
        (both static HTML and dynamic JS string template literals) and verify
        that 100% of them resolve to defined JavaScript functions.
        """
        # 1. Static HTML onclick attributes via BeautifulSoup
        soup = BeautifulSoup(self.html_content, 'html.parser')
        static_onclicks = []
        for tag in soup.find_all(True):
            if tag.has_attr('onclick'):
                static_onclicks.append((tag.name, tag.get('id', ''), tag['onclick']))

        # 2. Dynamic onclicks inside string templates in JavaScript
        dynamic_onclicks = re.findall(r'onclick=(?:\\?["\'])(.*?)(?:\\?["\'])', self.main_js)

        all_onclick_expressions = [expr for _, _, expr in static_onclicks] + dynamic_onclicks
        self.assertGreaterEqual(len(all_onclick_expressions), 50, "Should have 50+ total onclick attributes in player.html")

        unresolved = []
        resolved_count = 0

        for expr in all_onclick_expressions:
            expr_clean = expr.strip()
            # Extract function call names
            calls = re.findall(r'([a-zA-Z0-9_$]+)\s*\(', expr_clean)
            if not calls:
                # Property/method invocation on 'this' or event e.g. this.select()
                calls = re.findall(r'\.([a-zA-Z0-9_$]+)\s*\(', expr_clean)

            for call in calls:
                if call in self.defined_functions or call in self.browser_globals:
                    resolved_count += 1
                else:
                    unresolved.append((call, expr_clean))

        self.assertEqual(
            len(unresolved), 0,
            f"Found unresolved onclick handlers in player.html: {unresolved}"
        )
        self.assertGreater(resolved_count, 0)
        print(f"\n[Axis 1 - TC01] PASSED: 100% ({resolved_count}/{resolved_count}) of onclick handlers resolve to defined functions.")

    def test_adv_axis1_tc02_refresh_button_onclick_points_to_async_function(self):
        """
        [Axis 1 - TC02] Verify #playerRefreshBtn specifically binds to `refreshPlayerBets()`
        and `window.refreshPlayerBets` is an async function.
        """
        self.assertIn('onclick="refreshPlayerBets()"', self.html_content)
        self.assertIn('id="playerRefreshBtn"', self.html_content)
        self.assertIn('refreshPlayerBets', self.defined_functions)
        
        js_code = """
        __testResults.type = typeof window.refreshPlayerBets;
        __testResults.isAsync = window.refreshPlayerBets.constructor.name === 'AsyncFunction';
        """
        res = self.run_in_edge(js_code)
        self.assertEqual(res.get('type'), 'function')
        self.assertTrue(res.get('isAsync'))

    # =========================================================================
    # AXIS 2: DIAGNOSTIC DATA FUZZING (NO CRASHES, NAN DETECTION)
    # =========================================================================

    def test_adv_axis2_tc01_render_diagnostic_bar_fuzz_never_crashes(self):
        """
        [Axis 2 - TC01] Diagnostic fuzzing: Test renderDiagnosticBar with malformed,
        null, undefined, negative, or missing diagnostic fields.
        Must NEVER throw an uncaught exception.
        """
        js_code = """
        const fuzzInputs = [
            null,
            undefined,
            {},
            { status_code: null },
            { status_code: "NONEXISTENT_STATUS" },
            { status_code: "CAPITAL_PROTECTION_NO_EV", matches_scanned: null, matches_evaluated: null },
            { status_code: "CAPITAL_PROTECTION_NO_EV", matches_scanned: -10, matches_evaluated: -5 },
            { status_code: "SUCCESS_WITH_OFFERS", matches_scanned: 100, matches_evaluated: 100, plus_ev_count: null },
            { status_code: "ERROR", status_message: null },
            { last_updated: null, matches_scanned: {}, matches_evaluated: [] },
            { status_code: "CAPITAL_PROTECTION_NO_EV", matches_scanned: "580", matches_evaluated: "580" }
        ];

        __testResults.errors = [];
        __testResults.passCount = 0;

        fuzzInputs.forEach((input, i) => {
            try {
                renderDiagnosticBar(input);
                __testResults.passCount++;
            } catch (e) {
                __testResults.errors.push({ index: i, error: e.toString() });
            }
        });
        """
        res = self.run_in_edge(js_code)
        self.assertIsNone(res.get('__fatalError'))
        self.assertEqual(len(res.get('errors', [])), 0, f"renderDiagnosticBar crashed on fuzz inputs: {res.get('errors')}")
        self.assertEqual(res.get('passCount'), 11)

    def test_adv_axis2_tc02_render_differentiated_empty_card_fuzz_never_crashes(self):
        """
        [Axis 2 - TC02] Empty card fuzzing: Test renderDifferentiatedEmptyCard with malformed,
        null, undefined, negative, or missing diagnostic fields.
        Must NEVER throw an uncaught exception.
        """
        js_code = """
        const fuzzInputs = [
            null,
            undefined,
            {},
            { status_code: "PENDING_RUN" },
            { status_code: "ERROR" },
            { status_code: "CAPITAL_PROTECTION_NO_EV", matches_scanned: null },
            { status_code: "CAPITAL_PROTECTION_NO_EV", last_updated: "2026-10-13 16:30", matches_scanned: -50 },
            { status_code: "CAPITAL_PROTECTION_NO_EV", last_updated: "2026-10-13 16:30", matches_scanned: 580, matches_evaluated: 580 },
            { status_code: "UNKNOWN", last_updated: "2026-10-13 16:30" }
        ];

        __testResults.errors = [];
        __testResults.renderedOutputs = [];

        fuzzInputs.forEach((input, i) => {
            try {
                const html = renderDifferentiatedEmptyCard(input);
                if (typeof html !== 'string' || html.length < 50) {
                    __testResults.errors.push({ index: i, error: "Empty or invalid HTML string returned" });
                } else {
                    __testResults.renderedOutputs.push(i);
                }
            } catch (e) {
                __testResults.errors.push({ index: i, error: e.toString() });
            }
        });
        """
        res = self.run_in_edge(js_code)
        self.assertIsNone(res.get('__fatalError'))
        self.assertEqual(len(res.get('errors', [])), 0, f"renderDifferentiatedEmptyCard crashed: {res.get('errors')}")
        self.assertEqual(len(res.get('renderedOutputs', [])), 9)

    def test_adv_axis2_tc03_nan_inspection_under_non_numeric_fuzzing(self):
        """
        [Axis 2 - TC03] Empirical challenger check: When non-numeric string values
        (e.g. 'not_a_number') are passed as matches_scanned, does the DOM render 'NaN'?
        Documents exact behavior for report.
        """
        js_code = """
        const badDiag = {
            status_code: "CAPITAL_PROTECTION_NO_EV",
            last_updated: "2026-10-13 16:30",
            matches_scanned: "invalid_string",
            matches_evaluated: "bad_val"
        };

        renderDiagnosticBar(badDiag);
        const barText = document.getElementById('diagMatchCounts').innerText;

        const cardHtml = renderDifferentiatedEmptyCard(badDiag);

        __testResults.barText = barText;
        __testResults.barHasNaN = barText.includes('NaN');
        __testResults.cardHasNaN = cardHtml.includes('NaN');
        """
        res = self.run_in_edge(js_code)
        # Note for adversarial review: Documenting whether 'NaN' is rendered
        print(f"\n[Axis 2 - TC03] Non-numeric input results: barText='{res.get('barText')}', barHasNaN={res.get('barHasNaN')}, cardHasNaN={res.get('cardHasNaN')}")
        self.assertIsInstance(res.get('barHasNaN'), bool)

    # =========================================================================
    # AXIS 3: RAPID TOGGLE FLAPPING & STATE ROLLBACK
    # =========================================================================

    def test_adv_axis3_tc01_toggle_optimistic_update_and_success_flow(self):
        """
        [Axis 3 - TC01] Verify toggleBetConfirmation applies optimistic UI update,
        sends correct POST payload to /api/confirm-bet, and retains confirmed state on SUCCESS.
        """
        js_code = """
        // Seed match data
        dailyBetsData = [
            { event_code: "84436", match_id: "m_84436", id: "b_1", confirmed_by_user: false, stake_huf: 1500 }
        ];

        // Mock fetch with SUCCESS
        let postedPayload = null;
        window.fetch = async function(url, options) {
            postedPayload = JSON.parse(options.body);
            return {
                ok: true,
                json: async () => ({ status: "SUCCESS", confirmed: true, event_code: "84436" })
            };
        };

        // Call toggle
        await toggleBetConfirmation("84436", false);

        __testResults.finalConfirmed = dailyBetsData[0].confirmed_by_user;
        __testResults.payload = postedPayload;
        """
        res = self.run_in_edge(js_code)
        self.assertIsNone(res.get('__fatalError'))
        self.assertTrue(res.get('finalConfirmed'), "Bet must be confirmed after success")
        payload = res.get('payload', {})
        self.assertEqual(payload.get('event_code'), "84436")
        self.assertTrue(payload.get('confirmed'))
        self.assertEqual(payload.get('package_type'), "daily")

    def test_adv_axis3_tc02_toggle_rollback_on_network_failure(self):
        """
        [Axis 3 - TC02] Verify toggleBetConfirmation rolls back cleanly to previous state
        when server responds with HTTP 500 error or network exception.
        """
        js_code = """
        dailyBetsData = [
            { event_code: "84436", match_id: "m_84436", id: "b_1", confirmed_by_user: false, stake_huf: 1500 }
        ];

        // Mock fetch throwing network error
        window.fetch = async function(url, options) {
            throw new Error("Network offline: ERR_CONNECTION_REFUSED");
        };

        await toggleBetConfirmation("84436", false);

        __testResults.stateAfterNetworkFail = dailyBetsData[0].confirmed_by_user;

        // Now test server 500 rejection with error payload
        window.fetch = async function(url, options) {
            return {
                ok: false,
                json: async () => ({ status: "ERROR", message: "Database lock timeout" })
            };
        };

        // Try toggling again
        await toggleBetConfirmation("84436", false);
        __testResults.stateAfterServerReject = dailyBetsData[0].confirmed_by_user;
        """
        res = self.run_in_edge(js_code)
        self.assertIsNone(res.get('__fatalError'))
        self.assertFalse(res.get('stateAfterNetworkFail'), "Must roll back to false after network error")
        self.assertFalse(res.get('stateAfterServerReject'), "Must roll back to false after server rejection")

    def test_adv_axis3_tc03_rapid_toggle_flapping_sequence(self):
        """
        [Axis 3 - TC03] Rapidly flaps toggleBetConfirmation 10 consecutive times.
        Verifies state alternates deterministically and ends in original state (false)
        when all 10 calls succeed.
        """
        js_code = """
        dailyBetsData = [
            { event_code: "84436", match_id: "m_84436", id: "b_1", confirmed_by_user: false, stake_huf: 1500 }
        ];

        window.fetch = async function(url, options) {
            const body = JSON.parse(options.body);
            return {
                ok: true,
                json: async () => ({ status: "SUCCESS", confirmed: body.confirmed, event_code: body.event_code })
            };
        };

        const stateTrace = [];
        for (let i = 0; i < 10; i++) {
            await toggleBetConfirmation("84436", false);
            stateTrace.push(dailyBetsData[0].confirmed_by_user);
        }

        __testResults.stateTrace = stateTrace;
        __testResults.finalState = dailyBetsData[0].confirmed_by_user;
        """
        res = self.run_in_edge(js_code)
        self.assertIsNone(res.get('__fatalError'))
        trace = res.get('stateTrace', [])
        self.assertEqual(len(trace), 10)
        # Expected alternating: True, False, True, False, True, False, True, False, True, False
        expected = [i % 2 == 0 for i in range(10)]
        self.assertEqual(trace, expected)
        self.assertFalse(res.get('finalState'), "10th toggle must end in False (unconfirmed)")

    def test_adv_axis3_tc04_master_slip_toggle_daily_and_weekly(self):
        """
        [Axis 3 - TC04] Verify confirmAllDailyBets toggles all matches in the ticket
        simultaneously and synchronizes their confirmed state.
        """
        js_code = """
        dailyBetsData = [
            { event_code: "84436", match_id: "m_1", id: "b_1", confirmed_by_user: false },
            { event_code: "84437", match_id: "m_2", id: "b_2", confirmed_by_user: false },
            { event_code: "84438", match_id: "m_3", id: "b_3", confirmed_by_user: false }
        ];

        window.fetch = async function(url, options) {
            return {
                ok: true,
                json: async () => ({ status: "SUCCESS" })
            };
        };

        // 1. Confirm all
        await confirmAllDailyBets(true);
        const allConfirmed = dailyBetsData.every(b => b.confirmed_by_user === true);

        // 2. Unconfirm all
        await confirmAllDailyBets(false);
        const allUnconfirmed = dailyBetsData.every(b => b.confirmed_by_user === false);

        __testResults.allConfirmed = allConfirmed;
        __testResults.allUnconfirmed = allUnconfirmed;
        """
        res = self.run_in_edge(js_code)
        self.assertIsNone(res.get('__fatalError'))
        self.assertTrue(res.get('allConfirmed'), "All bets should be confirmed")
        self.assertTrue(res.get('allUnconfirmed'), "All bets should be unconfirmed")

    # =========================================================================
    # AXIS 4: DEBOUNCE & RE-ENTRANCE STRESS
    # =========================================================================

    def test_adv_axis4_tc01_refresh_button_debounce_blocks_duplicate_inflight_calls(self):
        """
        [Axis 4 - TC01] Debounce stress: Rapidly trigger refreshPlayerBets() 5 times
        concurrently while the first request is in flight.
        Verify that only 1 loadAllBets() call executes and duplicate invocations are suppressed.
        """
        js_code = """
        let loadCount = 0;
        let resolveLoad = null;

        // Mock loadAllBets that takes time to resolve (in-flight state)
        window.loadAllBets = function() {
            loadCount++;
            return new Promise((resolve) => {
                resolveLoad = resolve;
            });
        };

        const btn = document.getElementById('playerRefreshBtn');
        const spinner = document.getElementById('playerRefreshSpinner');

        // Launch first invocation
        const p1 = refreshPlayerBets();

        // While p1 is in flight:
        const wasDisabledInFlight = btn.disabled;
        const spinnerShownInFlight = !spinner.classList.contains('hidden');

        // Rapidly invoke 4 more times concurrently
        const p2 = refreshPlayerBets();
        const p3 = refreshPlayerBets();
        const p4 = refreshPlayerBets();
        const p5 = refreshPlayerBets();

        const loadCountWhileInFlight = loadCount;

        // Complete the in-flight request
        resolveLoad();
        await Promise.all([p1, p2, p3, p4, p5]);

        const isDisabledAfter = btn.disabled;
        const spinnerHiddenAfter = spinner.classList.contains('hidden');

        __testResults.loadCountInitial = loadCountWhileInFlight;
        __testResults.loadCountFinal = loadCount;
        __testResults.wasDisabledInFlight = wasDisabledInFlight;
        __testResults.spinnerShownInFlight = spinnerShownInFlight;
        __testResults.isDisabledAfter = isDisabledAfter;
        __testResults.spinnerHiddenAfter = spinnerHiddenAfter;
        """
        res = self.run_in_edge(js_code)
        self.assertIsNone(res.get('__fatalError'))
        self.assertEqual(res.get('loadCountInitial'), 1, "Only 1 load call should run while in flight")
        self.assertEqual(res.get('loadCountFinal'), 1, "Total load calls must remain strictly 1")
        self.assertTrue(res.get('wasDisabledInFlight'), "Button must be disabled during in-flight call")
        self.assertTrue(res.get('spinnerShownInFlight'), "Spinner must be unhidden during in-flight call")
        self.assertFalse(res.get('isDisabledAfter'), "Button must be re-enabled after completion")
        self.assertTrue(res.get('spinnerHiddenAfter'), "Spinner must be hidden after completion")

    def test_adv_axis4_tc02_refresh_button_finally_cleanup_on_error(self):
        """
        [Axis 4 - TC02] Verify that when loadAllBets() throws an unhandled error,
        refreshPlayerBets() catches it and the finally block ALWAYS cleans up:
        re-enabling the button and hiding the spinner.
        """
        js_code = """
        window.loadAllBets = async function() {
            throw new Error("HTTP 502 Bad Gateway / Upstream Timeout");
        };

        const btn = document.getElementById('playerRefreshBtn');
        const spinner = document.getElementById('playerRefreshSpinner');

        await refreshPlayerBets();

        __testResults.btnDisabledAfterError = btn.disabled;
        __testResults.spinnerHiddenAfterError = spinner.classList.contains('hidden');
        __testResults.cursorWaitRemoved = !btn.classList.contains('cursor-wait');
        """
        res = self.run_in_edge(js_code)
        self.assertIsNone(res.get('__fatalError'))
        self.assertFalse(res.get('btnDisabledAfterError'), "Button must be re-enabled after error")
        self.assertTrue(res.get('spinnerHiddenAfterError'), "Spinner must be hidden after error")
        self.assertTrue(res.get('cursorWaitRemoved'), "cursor-wait class must be removed after error")


if __name__ == '__main__':
    unittest.main()
