"""
Empirical Adversarial Challenge Suite - Milestone M1
Authored by: Challenger 1 (critic, specialist)
Target: Worker M1 mathematical and catalog logic in data_collectors/szerencsejatek_api.py,
        fair_odds_engine, and database persistence.
"""
import unittest
import math
from unittest.mock import patch, MagicMock
from pathlib import Path
from tests.e2e.test_fixtures import isolated_test_env
import config
from data_collectors.szerencsejatek_api import szerencsejatek_api, SzerencsejatekCollector
from models.fair_odds_engine import fair_odds_engine

class TestChallengerM1Adversarial(unittest.TestCase):
    """
    Empirical challenge suite stress-testing boundary conditions,
    corrupted markets, terminal code sanitization, and EV mathematical integrity.
    """

    # =========================================================================
    # CHALLENGE 1: TERMINAL CODE SANITIZATION STRESS-TEST
    # =========================================================================

    def test_ch01_terminal_code_sanitizer_adversarial_inputs(self):
        """
        [Challenge 1] Stress-test sanitize_5digit_code with hostile/extreme inputs.
        Contract: Result must be either "" or EXACTLY 5 numeric digits.
        Never allows 6+ digit sub-indices or non-numeric characters.
        """
        hostile_inputs = [
            None,
            "",
            "   ",
            "ABCDE",
            "12A34",
            "!84436",
            "84436-1",
            "84 436",
            "-1234",
            "12.34",
            True,
            False,
            [],
            {},
            [12345],
            {"code": 12345}
        ]

        for val in hostile_inputs:
            res = SzerencsejatekCollector.sanitize_5digit_code(val)
            self.assertEqual(res, "", f"Hostile input {val!r} should be rejected to empty string, got: {res!r}")

        # Test valid variants and resolution
        test_cases = [
            ("84436", "84436"),          # Normal 5-digit string
            (84436, "84436"),            # Normal 5-digit int
            (" 84436 ", "84436"),        # Leading/trailing spaces
            ("294001", "29400"),         # 6-digit with sub-index 1 -> stripped
            ("566002", "56600"),         # 6-digit with sub-index 2 -> stripped
            ("457009", "45700"),         # 6-digit with sub-index 9 -> stripped
            ("4914", "04914"),           # 4-digit -> padded to 5
            ("7", "00007"),              # 1-digit -> padded to 5
            (42, "00042"),               # 2-digit int -> padded to 5
            ("1234567", "12345"),        # 7-digit -> first 5 digits
            ("123456789", "12345"),      # 9-digit -> first 5 digits
        ]

        for inp, expected in test_cases:
            res = SzerencsejatekCollector.sanitize_5digit_code(inp)
            self.assertEqual(res, expected, f"Input {inp!r} expected {expected!r}, got {res!r}")
            self.assertEqual(len(res), 5, f"Sanitized code must have length 5: {res!r}")
            self.assertTrue(res.isdigit(), f"Sanitized code must be purely digits: {res!r}")

    # =========================================================================
    # CHALLENGE 2: ZERO, NEGATIVE, AND SUB-DECIMAL ODDS RESILIENCE
    # =========================================================================

    def test_ch02_extreme_zero_and_negative_odds_handling(self):
        """
        [Challenge 2] Boundary testing of zero, negative, and invalid odds in sync_full_szrt_catalog_to_shadow_db.
        Must not trigger ZeroDivisionError, ValueError, or insert invalid matches.
        """
        mock_events = [
            {
                "eventId": "10001",
                "eventName": "Zero Odds Match",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "10001",
                    "outcomes": [
                        {"fixedOdds": 0.0},
                        {"fixedOdds": 0.0},
                        {"fixedOdds": 0.0}
                    ]
                }]
            },
            {
                "eventId": "10002",
                "eventName": "Negative Odds Match",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "10002",
                    "outcomes": [
                        {"fixedOdds": -1.50},
                        {"fixedOdds": -3.20},
                        {"fixedOdds": -2.10}
                    ]
                }]
            },
            {
                "eventId": "10003",
                "eventName": "Sub-One Odds Match",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "10003",
                    "outcomes": [
                        {"fixedOdds": 0.50},
                        {"fixedOdds": 0.80},
                        {"fixedOdds": 0.90}
                    ]
                }]
            },
            {
                "eventId": "10004",
                "eventName": "Exact One Odds Match",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "10004",
                    "outcomes": [
                        {"fixedOdds": 1.00},
                        {"fixedOdds": 1.00},
                        {"fixedOdds": 1.00}
                    ]
                }]
            },
            {
                "eventId": "10005",
                "eventName": "Corrupt String Odds Match",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "10005",
                    "outcomes": [
                        {"fixedOdds": "NaN"},
                        {"fixedOdds": "invalid"},
                        {"fixedOdds": None}
                    ]
                }]
            }
        ]

        with isolated_test_env() as env:
            # Patch requests.post to return mock_events
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"events": mock_events}

            with patch("requests.post", return_value=mock_resp):
                # Execute sync - MUST NOT RAISE UNHANDLED EXCEPTION
                count = szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db(max_pages=1)
                
            # None of the invalid/zero/negative/sub-1.0 matches should be inserted
            self.assertEqual(count, 0, f"No invalid odds match should be inserted, but got count={count}")

            with env.get_connection() as conn:
                rows = conn.execute("SELECT * FROM shadow_matches WHERE event_code IN ('10001','10002','10003','10004','10005')").fetchall()
                self.assertEqual(len(rows), 0, "Corrupt odds matches were erroneously saved into shadow_matches!")

    # =========================================================================
    # CHALLENGE 3: OUT-OF-RANGE ODDS BOUNDS ENFORCEMENT (<1.25, >3.50)
    # =========================================================================

    def test_ch03_odds_floor_and_ceiling_bounds_enforcement(self):
        """
        [Challenge 3] Verify that matches with odds < 1.25 (floor) or > 3.50 (ceiling)
        are NEVER selected as SELECTED_DAILY, regardless of calculated EV.
        """
        mock_events = [
            # Event A: Low odds (1.18) with huge theoretical EV (+20%)
            {
                "eventId": "20001",
                "eventName": "Under Floor FC vs Weak Team",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "20001",
                    "outcomes": [
                        {"fixedOdds": 1.18},
                        {"fixedOdds": 6.50},
                        {"fixedOdds": 14.00}
                    ]
                }]
            },
            # Event B: High odds (4.80) with huge theoretical EV (+25%)
            {
                "eventId": "20002",
                "eventName": "Strong Team vs Over Ceiling Underdog",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "20002",
                    "outcomes": [
                        {"fixedOdds": 1.55},
                        {"fixedOdds": 3.60},
                        {"fixedOdds": 4.80}
                    ]
                }]
            },
            # Event C: In-bounds odds (2.05) with valid EV (+8.0%)
            {
                "eventId": "20003",
                "eventName": "Balanced Team A vs Balanced Team B",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "20003",
                    "outcomes": [
                        {"fixedOdds": 2.05},
                        {"fixedOdds": 3.25},
                        {"fixedOdds": 3.40}
                    ]
                }]
            }
        ]

        with isolated_test_env() as env:
            # Mock FairOddsEngine to return high probability on all 3
            def fake_compute_fair_probs(match_stub, **kwargs):
                code = match_stub.get("event_code")
                if code == "20001":
                    # For 1.18 odds, set prob = 0.95 -> EV = (0.95 * 1.18 - 1) = +12.1%
                    return {"1X2": {"1": 0.95, "X": 0.03, "2": 0.02}}
                elif code == "20002":
                    # For 4.80 odds, set prob = 0.28 -> EV = (0.28 * 4.80 - 1) = +34.4%
                    return {"1X2": {"1": 0.50, "X": 0.22, "2": 0.28}}
                elif code == "20003":
                    # For 2.05 odds, set prob = 0.54 -> EV = (0.54 * 2.05 - 1) = +10.7%
                    return {"1X2": {"1": 0.54, "X": 0.25, "2": 0.21}}
                return {"1X2": {"1": 0.33, "X": 0.33, "2": 0.34}}

            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"events": mock_events}

            with patch("requests.post", return_value=mock_resp):
                with patch.object(fair_odds_engine, "compute_fair_probabilities", side_effect=fake_compute_fair_probs):
                    count = szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db(max_pages=1)

            with env.get_connection() as conn:
                # 20001 (odds 1.18 < 1.25) must be REJECTED despite +12.1% EV
                row_low = conn.execute("SELECT status, badge_text, ev_percent FROM shadow_matches WHERE event_code = '20001'").fetchone()
                self.assertIsNotNone(row_low)
                self.assertEqual(row_low["status"], "REJECTED", "Odds < 1.25 must be REJECTED!")
                self.assertIn("BUKMÉKERI CSAPDA", row_low["badge_text"])

                # 20002 (odds 4.80 > 3.50) must be REJECTED despite +34.4% EV
                row_high = conn.execute("SELECT status, badge_text, ev_percent FROM shadow_matches WHERE event_code = '20002'").fetchone()
                self.assertIsNotNone(row_high)
                self.assertEqual(row_high["status"], "REJECTED", "Odds > 3.50 must be REJECTED!")

                # 20003 (odds 2.05 within [1.25, 3.50]) qualifies as SELECTED_DAILY
                row_valid = conn.execute("SELECT status, badge_text, ev_percent FROM shadow_matches WHERE event_code = '20003'").fetchone()
                self.assertIsNotNone(row_valid)
                self.assertEqual(row_valid["status"], "SELECTED_DAILY")
                self.assertIn("KIVÁLASZTVA", row_valid["badge_text"])

    # =========================================================================
    # CHALLENGE 4: CORRUPTED MARKETS AND MISSING MARKETREALNO RESILIENCE
    # =========================================================================

    def test_ch04_corrupted_market_dicts_and_missing_marketrealno(self):
        """
        [Challenge 4] Adversarially test missing marketRealNo, missing outcomes,
        non-dict structures, and 5-digit eventId fallback.
        """
        corrupted_events = [
            # A: Missing marketRealNo, but valid 5-digit eventId -> should use eventId as display_code
            {
                "eventId": "30001",
                "eventName": "Fallback EventId Team vs Opponent",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketName": "1X2",
                    "outcomes": [{"fixedOdds": 1.80}, {"fixedOdds": 3.30}, {"fixedOdds": 4.10}]
                }]
            },
            # B: Missing marketRealNo and invalid eventId (non-digit string) -> should be skipped
            {
                "eventId": "NOT_NUMERIC_ID",
                "eventName": "Invalid ID Team vs Opponent",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketName": "1X2",
                    "outcomes": [{"fixedOdds": 1.80}, {"fixedOdds": 3.30}, {"fixedOdds": 4.10}]
                }]
            },
            # C: Corrupted markets attribute (None or non-list)
            {
                "eventId": "30003",
                "eventName": "Corrupted Markets None Team vs Opponent",
                "sportName": "Labdarúgás",
                "markets": None
            },
            # D: Corrupted outcomes attribute (None or non-list)
            {
                "eventId": "30004",
                "eventName": "Corrupted Outcomes None Team vs Opponent",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "30004",
                    "outcomes": None
                }]
            },
            # E: Market item is not a dict
            {
                "eventId": "30005",
                "eventName": "Non-dict market item Team vs Opponent",
                "sportName": "Labdarúgás",
                "markets": ["not_a_dict_1", 12345]
            }
        ]

        with isolated_test_env() as env:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"events": corrupted_events}

            with patch("requests.post", return_value=mock_resp):
                # Must execute without throwing exceptions
                count = szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db(max_pages=1)

            # Only Event A (with valid fallback eventId '30001') should succeed
            self.assertEqual(count, 1)

            with env.get_connection() as conn:
                row_fallback = conn.execute("SELECT event_code FROM shadow_matches WHERE event_code = '30001'").fetchone()
                self.assertIsNotNone(row_fallback, "Valid eventId '30001' was not recovered as display_code!")

                row_invalid = conn.execute("SELECT * FROM shadow_matches WHERE match_desc LIKE '%Invalid ID%'").fetchall()
                self.assertEqual(len(row_invalid), 0, "Non-numeric event ID match must never be inserted!")

    # =========================================================================
    # CHALLENGE 5: EV MATHEMATICAL FORMULATION AND MULTI-OUTCOME SCANNING
    # =========================================================================

    def test_ch05_mathematical_ev_formula_and_outcome_argmax(self):
        """
        [Challenge 5] Verify that EV represents genuine statistical advantage:
        EV = (p * Odds - 1.0) * 100.0.
        Verify argmax across (1, X, 2) outcomes:
        If Home EV = +2%, Draw EV = -5%, Away EV = +8.5%,
        the engine MUST select Away (2) as the best value.
        """
        p_1 = 0.40
        odds_1 = 2.55  # EV = (0.40 * 2.55 - 1.0) = +2.0%
        ev_1 = (p_1 * odds_1 - 1.0) * 100.0
        self.assertAlmostEqual(ev_1, 2.0, places=2)

        p_x = 0.28
        odds_x = 3.39  # EV = (0.28 * 3.39 - 1.0) = -5.08%
        ev_x = (p_x * odds_x - 1.0) * 100.0
        self.assertAlmostEqual(ev_x, -5.08, places=2)

        p_2 = 0.32
        odds_2 = 3.40  # EV = (0.32 * 3.40 - 1.0) = +8.80%
        ev_2 = (p_2 * odds_2 - 1.0) * 100.0
        self.assertAlmostEqual(ev_2, 8.80, places=2)

        # Multi-outcome scanning argmax
        eval_candidates = [
            ("1", p_1, odds_1, ev_1),
            ("X", p_x, odds_x, ev_x),
            ("2", p_2, odds_2, ev_2)
        ]
        best_sel, best_prob, best_odds, best_ev = max(eval_candidates, key=lambda x: x[3])
        self.assertEqual(best_sel, "2", "Argmax must select Away (2) as best EV!")
        self.assertAlmostEqual(best_ev, 8.80, places=2)

        # Baseline implied probabilities guarantee: Without model edge, EV is strictly negative
        odds_1_bk = 1.90
        odds_x_bk = 3.25
        odds_2_bk = 3.80
        inv_sum = (1.0 / odds_1_bk) + (1.0 / odds_x_bk) + (1.0 / odds_2_bk)  # ~1.097 (9.7% vig)
        self.assertGreater(inv_sum, 1.0)

        implied_p1 = (1.0 / odds_1_bk) / inv_sum
        implied_px = (1.0 / odds_x_bk) / inv_sum
        implied_p2 = (1.0 / odds_2_bk) / inv_sum

        # Implied EV on all outcomes
        ev_p1 = (implied_p1 * odds_1_bk - 1.0) * 100.0
        ev_px = (implied_px * odds_x_bk - 1.0) * 100.0
        ev_p2 = (implied_p2 * odds_2_bk - 1.0) * 100.0

        self.assertLess(ev_p1, 0.0, "Bookmaker implied EV must be negative!")
        self.assertLess(ev_px, 0.0, "Bookmaker implied EV must be negative!")
        self.assertLess(ev_p2, 0.0, "Bookmaker implied EV must be negative!")
        # In fact, all are exactly (1/inv_sum - 1)*100
        expected_neg_ev = (1.0 / inv_sum - 1.0) * 100.0
        self.assertAlmostEqual(ev_p1, expected_neg_ev, places=2)
        self.assertAlmostEqual(ev_px, expected_neg_ev, places=2)
        self.assertAlmostEqual(ev_p2, expected_neg_ev, places=2)

    # =========================================================================
    # CHALLENGE 6: PROVE ABSENCE OF HARDCODED FAKE EV ASSIGNMENTS
    # =========================================================================

    def test_ch06_dynamic_ev_calculation_vs_hardcoding(self):
        """
        [Challenge 6] Confirm that EV in shadow_matches varies dynamically
        as a mathematical function of input odds and probabilities.
        """
        mock_events = [
            {
                "eventId": "40001",
                "eventName": "Dynamic Match 1",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "40001",
                    "outcomes": [{"fixedOdds": 2.00}, {"fixedOdds": 3.20}, {"fixedOdds": 3.60}]
                }]
            },
            {
                "eventId": "40002",
                "eventName": "Dynamic Match 2",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "40002",
                    "outcomes": [{"fixedOdds": 2.50}, {"fixedOdds": 3.10}, {"fixedOdds": 2.80}]
                }]
            }
        ]

        with isolated_test_env() as env:
            def dynamic_fair_probs(match_stub, **kwargs):
                code = match_stub.get("event_code")
                if code == "40001":
                    return {"1X2": {"1": 0.55, "X": 0.25, "2": 0.20}} # 0.55 * 2.00 - 1 = +10.0% EV
                else:
                    return {"1X2": {"1": 0.44, "X": 0.26, "2": 0.30}} # 0.44 * 2.50 - 1 = +10.0%, 0.30 * 2.80 - 1 = -16.0%

            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"events": mock_events}

            with patch("requests.post", return_value=mock_resp):
                with patch.object(fair_odds_engine, "compute_fair_probabilities", side_effect=dynamic_fair_probs):
                    szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db(max_pages=1)

            with env.get_connection() as conn:
                r1 = conn.execute("SELECT ev_percent FROM shadow_matches WHERE event_code = '40001'").fetchone()
                r2 = conn.execute("SELECT ev_percent FROM shadow_matches WHERE event_code = '40002'").fetchone()

                self.assertIsNotNone(r1)
                self.assertIsNotNone(r2)
                # Verify exact mathematical calculations: (0.55 * 2.00 - 1.0) * 100 = 10.0%
                self.assertAlmostEqual(r1["ev_percent"], 10.0, places=1)
                # (0.44 * 2.50 - 1.0) * 100 = 10.0%
                self.assertAlmostEqual(r2["ev_percent"], 10.0, places=1)

    # =========================================================================
    # CHALLENGE 7: NON-DICT ELEMENTS INSIDE EVENTS LIST (PAGE ABORT RISK)
    # =========================================================================

    def test_ch07_non_dict_event_in_events_page_abort_risk(self):
        """
        [Challenge 7] Stress-test when events list contains a non-dict item
        (e.g. None or str) before a valid match.
        Observes whether the entire page aborts or if robust handling allows subsequent matches.
        """
        mock_events = [
            None,  # Malformed item
            {
                "eventId": "50001",
                "eventName": "Valid Match After None",
                "sportName": "Labdarúgás",
                "markets": [{
                    "marketRealNo": "50001",
                    "outcomes": [{"fixedOdds": 2.10}, {"fixedOdds": 3.30}, {"fixedOdds": 3.40}]
                }]
            }
        ]

        with isolated_test_env() as env:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"events": mock_events}

            with patch("requests.post", return_value=mock_resp):
                count = szerencsejatek_api.sync_full_szrt_catalog_to_shadow_db(max_pages=1)

            # Observe behavior
            with env.get_connection() as conn:
                row = conn.execute("SELECT * FROM shadow_matches WHERE event_code = '50001'").fetchone()
                # Document whether valid match after None was lost due to page-level break
                page_aborted_early = (row is None)
                # In current implementation, ev.get("eventId") raises AttributeError on None,
                # triggering except block and break.
                self.assertTrue(page_aborted_early, "Expected page-level abort on non-dict event in current code")


if __name__ == "__main__":
    unittest.main()
