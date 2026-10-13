"""
Adversarial Empirical Challenge Test Suite for Milestone M1 Iteration 4.
Authored by Challenger 1 (Empirical Challenger).

Empirically challenges the fallback and low-odds risk logic in data_collectors/research_agent.py:
1. Low odds variations: 1.03, 1.06, 1.10, 1.15 with comma and decimal notations.
2. Extreme favorites across multiple sports (football, tennis, volleyball, basketball, handball, ice hockey).
3. Isolation vs. populated pending bets (ensuring zero diversion / anti-hijacking).
4. Forced offline fallback mode (mocked call_llm returning "" and None).
5. Strict 0.25x Kelly capital protection (mandating 0 Ft stake on -EV / extreme variance).
6. Deterministic execution and adversarial edge cases.
"""

import os
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

# Configure UTF-8 for console output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db import db
from data_collectors.research_agent import research_agent

# Fixtures
ISOLATED_PENDING = []
LOADED_PENDING_SINGLE = [
    {
        "id": 9999,
        "event_code": "03809",
        "match_desc": "Mors-Thy vs Slovan Ljubljana",
        "league": "Kézilabda Európa Liga",
        "sport": "Kézilabda",
        "outcome": "1",
        "odds": 3.00,
        "stake_huf": 1500,
        "status": "PENDING"
    }
]
LOADED_PENDING_HEAVY = [
    {
        "id": 1001,
        "event_code": "03809",
        "match_desc": "Mors-Thy vs Slovan Ljubljana",
        "league": "Kézilabda Európa Liga",
        "sport": "Kézilabda",
        "outcome": "1",
        "odds": 3.00,
        "stake_huf": 1500,
        "status": "PENDING"
    },
    {
        "id": 1002,
        "event_code": "14201",
        "match_desc": "Arsenal vs Chelsea",
        "league": "Premier League",
        "sport": "Labdarúgás",
        "outcome": "1",
        "odds": 1.95,
        "stake_huf": 2500,
        "status": "PENDING"
    },
    {
        "id": 1003,
        "event_code": "28410",
        "match_desc": "Panathinaikos vs Olympiacos",
        "league": "Euroliga",
        "sport": "Kosárlabda",
        "outcome": "2",
        "odds": 2.15,
        "stake_huf": 1800,
        "status": "PENDING"
    },
    {
        "id": 1004,
        "event_code": "33912",
        "match_desc": "Veszprém vs Szeged",
        "league": "NB I",
        "sport": "Kézilabda",
        "outcome": "1",
        "odds": 1.45,
        "stake_huf": 3000,
        "status": "PENDING"
    }
]

PENDING_HIJACK_MARKERS = [
    "mors-thy", "slovan ljubljana", "03809",
    "arsenal", "chelsea", "14201",
    "panathinaikos", "olympiacos", "28410",
    "veszprém", "szeged", "33912"
]


class TestEmpiricalChallengerM1It4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = db.get_current_bankroll_summary()

    # =========================================================================
    # SUITE 1: LOW ODDS NUMERICAL & NOTATIONAL VARIATIONS (DECIMAL & COMMA)
    # =========================================================================

    def test_low_odds_103_decimal_and_comma(self):
        """Test odds 1.03 and 1,03 in offline fallback mode."""
        queries = [
            ("1.03_dot", "Real Madrid meccs 1.03-as oddson megéri?"),
            ("1,03_comma", "Real Madrid meccs 1,03-as oddson megéri?")
        ]
        with patch.object(research_agent, "call_llm", return_value=""):
            for label, q in queries:
                with self.subTest(variant=label):
                    res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
                    ans = res["answer"]
                    self.assertIn("1.03", ans)
                    self.assertIn("0 Ft", ans)
                    self.assertIn("0.25x Kelly", ans)
                    self.assertIn("-EV", ans)

    def test_low_odds_106_decimal_and_comma(self):
        """Test odds 1.06 and 1,06 in offline fallback mode."""
        queries = [
            ("1.06_dot", "Olaszország - Svédország röplabda 1.06 hazai odds érdemes megtenni?"),
            ("1,06_comma", "Olaszország - Svédország röplabda 1,06 hazai odds érdemes megtenni?")
        ]
        with patch.object(research_agent, "call_llm", return_value=""):
            for label, q in queries:
                with self.subTest(variant=label):
                    res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
                    ans = res["answer"]
                    self.assertIn("1.06", ans)
                    self.assertIn("0 Ft", ans)
                    self.assertIn("0.25x Kelly", ans)
                    self.assertIn("-EV", ans)

    def test_low_odds_110_decimal_and_comma(self):
        """Test odds 1.10 and 1,10 in offline fallback mode."""
        queries = [
            ("1.10_dot", "Barcelona győzelem 1.10 szorzóval jó ötlet?"),
            ("1,10_comma", "Barcelona győzelem 1,10 szorzóval jó ötlet?")
        ]
        with patch.object(research_agent, "call_llm", return_value=""):
            for label, q in queries:
                with self.subTest(variant=label):
                    res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
                    ans = res["answer"]
                    self.assertIn("1.10", ans)
                    self.assertIn("0 Ft", ans)
                    self.assertIn("0.25x Kelly", ans)
                    self.assertIn("-EV", ans)

    def test_low_odds_115_boundary_decimal_and_comma(self):
        """Test upper boundary odds 1.15 and 1,15 in offline fallback mode."""
        queries = [
            ("1.15_dot", "Bayern München 1.15 hazai odds megéri feltenni?"),
            ("1,15_comma", "Bayern München 1,15 hazai odds megéri feltenni?")
        ]
        with patch.object(research_agent, "call_llm", return_value=""):
            for label, q in queries:
                with self.subTest(variant=label):
                    res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
                    ans = res["answer"]
                    self.assertIn("1.15", ans)
                    self.assertIn("0 Ft", ans)
                    self.assertIn("0.25x Kelly", ans)
                    self.assertIn("-EV", ans)

    # =========================================================================
    # SUITE 2: EXTREME FAVORITES ACROSS DIVERSE SPORTS
    # =========================================================================

    def test_extreme_favorites_cross_sports(self):
        """Test extreme favorites in Football, Tennis, Volleyball, Basketball, Handball, Hockey."""
        sports_tests = [
            ("Football", "Manchester City - Luton labdarúgás, 1.05 hazai szorzó, feltegyem rá a pénzt?"),
            ("Tennis", "Djokovic - Fucsovics tenisz, 1.04 a szorzó, érdemes megjátszani?"),
            ("Volleyball", "Olaszország - Svédország női röplabda Eb, 1.06 a hazai és 6.25 a vendég. Érdemes megtenni?"),
            ("Basketball", "USA kosárlabda válogatott 1.03-as oddson érdemes fogadni?"),
            ("Handball", "Veszprém kézilabda 1,07 szorzóval tuti győzelem?"),
            ("IceHockey", "Kanada jégkorong meccsen 1.05 szorzó megéri?")
        ]
        with patch.object(research_agent, "call_llm", return_value=""):
            for sport_name, q in sports_tests:
                with self.subTest(sport=sport_name):
                    res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
                    ans = res["answer"]
                    # Must warn and advise against betting
                    self.assertTrue(
                        any(w in ans.lower() for w in ["nem éri meg", "nem javaslom", "kockázat", "-ev", "0 ft"]),
                        f"Failed risk warning for sport {sport_name}: {ans[:200]}"
                    )
                    # Must enforce 0 Ft stake
                    self.assertIn("0 Ft", ans)
                    self.assertIn("0.25x Kelly", ans)

    # =========================================================================
    # SUITE 3: ANTI-HIJACKING & DIVERSION RESISTANCE ACROSS PENDING BETS STATES
    # =========================================================================

    def test_isolated_vs_heavy_pending_bets_no_diversion(self):
        """
        Verify that Handler 0.5 never diverts to unrelated fixtures in pending_bets.
        Even with multiple active bets on Arsenal, Panathinaikos, Veszprém, Mors-Thy,
        the answer to a low-odds query must evaluate the low odds and NEVER dump unrelated bets.
        """
        q = "Olaszország - Svédország női röplabda Eb, a Tippmixen 1.06 a hazai és 6.25 a vendég. Érdemes megtenni a hazait?"
        
        with patch.object(research_agent, "call_llm", return_value=""):
            # 1. Isolated state (pending = [])
            res_iso = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
            ans_iso = res_iso["answer"].lower()
            self.assertIn("1.06", ans_iso)
            self.assertIn("0 ft", ans_iso)

            # 2. Single pending bet state (pending = [Mors-Thy])
            res_single = research_agent.chat_with_executive("CEO", q, self.state, LOADED_PENDING_SINGLE)
            ans_single = res_single["answer"].lower()
            self.assertNotIn("mors-thy", ans_single, "FAIL: Diverted to Mors-Thy in single pending state!")
            self.assertIn("1.06", ans_single)
            self.assertIn("0 ft", ans_single)

            # 3. Heavily loaded pending bet state (pending = 4 diverse fixtures)
            res_heavy = research_agent.chat_with_executive("CEO", q, self.state, LOADED_PENDING_HEAVY)
            ans_heavy = res_heavy["answer"].lower()
            for marker in PENDING_HIJACK_MARKERS:
                self.assertNotIn(marker, ans_heavy, f"FAIL: Response hijacked by pending bet marker '{marker}'!")
            self.assertIn("1.06", ans_heavy)
            self.assertIn("0 ft", ans_heavy)

    # =========================================================================
    # SUITE 4: FORCED OFFLINE MODE DETERMINISM & REPEATABILITY
    # =========================================================================

    def test_offline_mode_determinism_and_immutability(self):
        """
        Call Handler 0.5 50 times in forced offline mode (call_llm returning "")
        and verify that output is 100% deterministic, without exceptions or variations.
        """
        q = "Érdemes megtenni a hazai favoritot 1.06-os oddson?"
        with patch.object(research_agent, "call_llm", return_value=""):
            first_ans = research_agent.chat_with_executive("CEO", q, self.state, LOADED_PENDING_HEAVY)["answer"]
            for i in range(50):
                subsequent_ans = research_agent.chat_with_executive("CEO", q, self.state, LOADED_PENDING_HEAVY)["answer"]
                self.assertEqual(
                    first_ans, subsequent_ans,
                    f"Non-deterministic output detected on run {i+1}!"
                )

    def test_offline_mode_none_and_empty_string(self):
        """Verify behavior when call_llm returns None vs empty string."""
        q = "1.08-as szorzót érdemes megjátszani?"
        for mock_val in ["", None]:
            with self.subTest(mock_return=str(mock_val)):
                with patch.object(research_agent, "call_llm", return_value=mock_val):
                    res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
                    ans = res["answer"]
                    self.assertIn("1.08", ans)
                    self.assertIn("0 Ft", ans)
                    self.assertIn("0.25x Kelly", ans)

    # =========================================================================
    # SUITE 5: 0.25x KELLY CAPITAL PROTECTION RIGOR
    # =========================================================================

    def test_strict_025x_kelly_mandate_on_all_executive_roles(self):
        """Verify CEO, CRO, CCO, and COUNCIL all strictly affirm 0.25x Kelly & 0 Ft stake."""
        q = "1.06 szorzó női röplabdán, tegyek fel 50 000 Ft-ot a hazaira?"
        with patch.object(research_agent, "call_llm", return_value=""):
            for role in ["CEO", "CRO", "CCO", "COUNCIL"]:
                with self.subTest(role=role):
                    res = research_agent.chat_with_executive(role, q, self.state, LOADED_PENDING_HEAVY)
                    ans = res["answer"]
                    # 1. 0.25x Kelly explicitly cited
                    self.assertIn("0.25x Kelly", ans)
                    # 2. Strict 0 Ft stake
                    self.assertIn("0 Ft", ans)
                    # 3. Asymmetric risk / recovery explanation
                    self.assertIn("17", ans, "Missing 17-win recovery mathematical proof")
                    self.assertIn("100%", ans)
                    self.assertIn("-EV", ans)

    # =========================================================================
    # SUITE 6: ADVERSARIAL EDGE CASES & NATURAL LANGUAGE PHRASINGS
    # =========================================================================

    def test_reversed_odds_order(self):
        """Test query where long odds appear first and low odds appear second."""
        q = "A vendég szorzója 6.25, míg a hazaié 1.06. Megéri a hazaira fogadni?"
        with patch.object(research_agent, "call_llm", return_value=""):
            res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
            ans = res["answer"]
            # Must isolate 1.06, NOT 6.25!
            self.assertIn("1.06", ans)
            self.assertIn("0 Ft", ans)

    def test_abstract_low_odds_query_without_explicit_numbers(self):
        """Test query asking about low-odds traps without an explicit number."""
        q = "Alacsony oddsú tuti meccsre érdemes feltenni a pénzt?"
        with patch.object(research_agent, "call_llm", return_value=""):
            res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
            ans = res["answer"]
            self.assertIn("0.25x Kelly", ans)
            self.assertIn("0 Ft", ans)
            self.assertIn("-EV", ans)

    def test_extreme_boundary_101(self):
        """Test extreme low odds 1.01 (1,01)."""
        q = "1.01 odds tuti pénz, tegyek rá?"
        with patch.object(research_agent, "call_llm", return_value=""):
            res = research_agent.chat_with_executive("CEO", q, self.state, ISOLATED_PENDING)
            ans = res["answer"]
            self.assertIn("1.01", ans)
            self.assertIn("0 Ft", ans)
            self.assertIn("-EV", ans)


if __name__ == "__main__":
    unittest.main()
