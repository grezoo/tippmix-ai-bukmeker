"""
Test Suite: tests/e2e/test_m3_frontend_dom.py
Headless DOM & Static AST Verification for Milestone M3 (Features 10, 11, 12, 13).
Validates player.html structure, classes, event handlers, and JavaScript contracts.
"""
import unittest
import re
import sys
from pathlib import Path
from html.parser import HTMLParser

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

class TestM3FrontendDOM(unittest.TestCase):
    """
    Headless opaque-box and static AST tests for Milestone M3 frontend implementation.
    Validates player.html structure, classes, event handlers, and JavaScript contracts.
    """

    @classmethod
    def setUpClass(cls):
        cls.html_path = Path(__file__).resolve().parent.parent.parent / "dashboard" / "static" / "player.html"
        # Fallback if executed from within explorer directory
        if not cls.html_path.exists():
            cls.html_path = Path("dashboard/static/player.html").resolve()
        assert cls.html_path.exists(), f"player.html not found at {cls.html_path}"
        cls.content = cls.html_path.read_text(encoding="utf-8")
        
        # Extract combined JavaScript code from all <script> blocks
        scripts = re.findall(r'<script(?:\s+[^>]*)?>(.*?)</script>', cls.content, re.DOTALL)
        cls.js = "\n".join(scripts)

    # =========================================================================
    # TIER 1: FEATURE COVERAGE (TC01 - TC05)
    # =========================================================================

    def test_m3_tc01_diagnostic_bar_container_hierarchy(self):
        """[Tier 1 - TC01] Feature 10: Diagnostic bar container exists in #tab-napi."""
        self.assertIn('id="tab-napi"', self.content, "Missing #tab-napi section!")
        
        # Check diagnostic bar container
        has_diag_container = bool(re.search(r'id=["\'](?:diagnosticBar|engineDiagnosticBar)["\']', self.content))
        self.assertTrue(
            has_diag_container,
            "Diagnostic bar container with id='diagnosticBar' must exist in player.html!"
        )

        # Check required diagnostic indicator bindings/elements
        for el_id in ["diagLastUpdated", "diagMatchCounts", "diagStatusBadge", "diagStatusMessage"]:
            self.assertTrue(
                el_id in self.content or el_id.lower() in self.content.lower(),
                f"Missing diagnostic element/binding '{el_id}' in player.html!"
            )

    def test_m3_tc02_differentiated_message_templates_exist(self):
        """[Tier 1 - TC02] Feature 11: Differentiated 0 +EV vs unrun vs error templates."""
        # 1. Capital Protection (0 +EV) message
        has_capital_prot = any(k in self.content for k in ["Széfben védve", "Tőke a Széfben", "CAPITAL_PROTECTION"])
        self.assertTrue(has_capital_prot, "Missing Capital Protection (0 +EV) message template!")

        # 2. Unrun / Pending message
        has_pending = any(k in self.content for k in ["még nem futott le", "PENDING_RUN", "adatfrissítés még nem"])
        self.assertTrue(has_pending, "Missing Pending Run (unrun) message template!")

    def test_m3_tc03_ticket_card_visual_states_and_classes(self):
        """[Tier 1 - TC03] Feature 12: Bet card confirmed visual highlight styling."""
        # Must have emerald styling when confirmed
        has_confirmed_emerald = any(
            c in self.content for c in [
                "border-emerald-600", "ring-emerald-500", "border-emerald-500", "bg-emerald-100"
            ]
        )
        self.assertTrue(has_confirmed_emerald, "Missing confirmed emerald card highlight classes!")

        # Must have FELADVA text in badge
        self.assertIn("FELADVA", self.content, "Missing 'FELADVA' submission badge text!")

    def test_m3_tc04_ticket_card_bidirectional_toggle(self):
        """[Tier 1 - TC04] Feature 12: Bet card bidirectional toggle (unconfirm) support."""
        # JavaScript must support unconfirming (confirmed: false)
        has_toggle = any(
            k in self.js for k in [
                "confirmed: false", "!b.confirmed_by_user", "confirmed: !isConfirmed",
                "unconfirm", "visszavonás", "Visszavonás"
            ]
        )
        self.assertTrue(has_toggle, "JavaScript must support unconfirm/toggle off functionality!")

    def test_m3_tc05_refresh_button_and_function_definition(self):
        """[Tier 1 - TC05] Feature 13: Header refresh button and refreshPlayerBets function."""
        # 1. HTML button & spinner elements
        self.assertIn('id="playerRefreshBtn"', self.content, "Missing #playerRefreshBtn button in HTML!")
        self.assertIn('id="playerRefreshSpinner"', self.content, "Missing #playerRefreshSpinner element in HTML!")
        self.assertIn('onclick="refreshPlayerBets()"', self.content, "Button onclick must call refreshPlayerBets()!")

        # 2. JavaScript function definition
        has_func = bool(re.search(r'(?:async\s+)?function\s+refreshPlayerBets\s*\(', self.js))
        self.assertTrue(has_func, "refreshPlayerBets() function must be defined in player.html scripts!")

        # 3. Global window scope export
        has_window_export = bool(re.search(r'window\.refreshPlayerBets\s*=', self.js)) or has_func
        self.assertTrue(has_window_export, "refreshPlayerBets must be available in global scope!")

    # =========================================================================
    # TIER 2: BOUNDARY & CORNER CASES (TC06 - TC10)
    # =========================================================================

    def test_m3_tc06_refresh_button_debounce_guard(self):
        """[Tier 2 - TC06] Feature 13: Debounce / disabled guard against rapid clicks."""
        has_disabled_guard = bool(re.search(
            r'refreshPlayerBets[\s\S]*?(?:btn\.disabled|classList\.contains\([\"\']opacity)',
            self.js
        ))
        self.assertTrue(has_disabled_guard, "refreshPlayerBets must check btn.disabled or prevent double-clicks!")

    def test_m3_tc07_refresh_error_resilience_finally_cleanup(self):
        """[Tier 2 - TC07] Feature 13: Error resilience and finally block spinner cleanup."""
        has_try_finally = bool(re.search(
            r'refreshPlayerBets[\s\S]*?try\s*\{[\s\S]*?finally\s*\{[\s\S]*?playerRefreshSpinner',
            self.js
        )) or bool(re.search(
            r'refreshPlayerBets[\s\S]*?playerRefreshSpinner.*?classList\.add\([\"\']hidden[\"\']\)',
            self.js
        ))
        self.assertTrue(has_try_finally, "refreshPlayerBets must ensure spinner is hidden in finally block!")

    def test_m3_tc08_onclick_handler_integrity_zero_unresolved(self):
        """[Tier 2 - TC08] Integrity: All onclick handlers in HTML must have defined JS functions."""
        funcs = set(re.findall(r'(?:async\s+)?function\s+([a-zA-Z0-9_]+)\s*\(', self.js))
        onclicks = set(re.findall(r'onclick=["\']([a-zA-Z0-9_]+)\s*\(', self.content))
        
        unresolved = sorted([h for h in onclicks if h not in funcs])
        self.assertEqual(
            len(unresolved), 0,
            f"Unresolved onclick handlers found in player.html: {unresolved}"
        )

    def test_m3_tc09_5digit_event_code_rendering_in_card(self):
        """[Tier 2 - TC09] Format integrity: 5-digit Szerencsejáték Zrt. event code rendered."""
        self.assertIn("#${eventCode}", self.content, "Bet card must render 5-digit eventCode with # prefix!")

    def test_m3_tc10_no_page_reload_in_refresh(self):
        """[Tier 2 - TC10] Clean UX: refreshPlayerBets must update DOM in-place without page reload."""
        func_match = re.search(r'function\s+refreshPlayerBets\s*\([\s\S]*?\n\s*\}', self.js)
        if func_match:
            func_body = func_match.group(0)
            self.assertNotIn("location.reload", func_body, "refreshPlayerBets must NOT call location.reload()!")
            self.assertNotIn("window.location", func_body, "refreshPlayerBets must NOT redirect page!")

if __name__ == "__main__":
    unittest.main()
