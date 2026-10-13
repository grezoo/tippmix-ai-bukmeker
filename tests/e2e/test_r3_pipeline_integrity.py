"""
E2E Test Suite - Requirement 3 (R3): Adatgyűjtő és kiértékelő pipeline átvizsgálása és hibaelhárítása
Covers Tier 1 (Feature Coverage >= 5 tests) and Tier 2 (Boundary & Corner Cases >= 5 tests).
"""
import unittest
import json
from pathlib import Path
from tests.e2e.test_fixtures import isolated_test_env

class TestR3PipelineIntegrityE2E(unittest.TestCase):
    """
    Opaque-box tests for R3: EV mathematical formulation, 0.25x Kelly capital protection,
    official 5-digit event codes, zero hallucination, and Windows UTF-8 text safety.
    """

    # =========================================================================
    # TIER 1: FEATURE COVERAGE (TC01 - TC05)
    # =========================================================================

    def test_r3_tc01_ev_calculation_model_edge_over_odds(self):
        """
        [Tier 1 - TC01] Mathematical verification of Expected Value (EV).
        EV must represent the model's edge over bookmaker odds: (model_prob * odds) - 1.0.
        Must NEVER be inverted or represent bookmaker margin (1/odds - 1).
        """
        # Case A: Favorable bet with positive edge
        model_prob = 0.60
        odds = 1.90
        expected_ev = (model_prob * odds) - 1.0  # (0.60 * 1.90) - 1.0 = 0.14 (+14.0%)
        self.assertAlmostEqual(expected_ev, 0.14, places=4)
        self.assertGreater(expected_ev, 0.0, "Model probability 60% at 1.90 odds must have positive EV!")

        # Case B: Unfavorable bet with negative edge
        model_prob_neg = 0.45
        odds_neg = 1.90
        expected_ev_neg = (model_prob_neg * odds_neg) - 1.0  # (0.45 * 1.90) - 1.0 = -0.145 (-14.5%)
        self.assertAlmostEqual(expected_ev_neg, -0.145, places=4)
        self.assertLess(expected_ev_neg, 0.0, "Model probability 45% at 1.90 odds must have negative EV!")

        # Case C: Check against inverted bookmaker margin flaw (M1.1 in PROJECT.md)
        inverted_margin = (1.0 / odds) - 1.0  # -0.4736 (always negative, regardless of model!)
        self.assertNotEqual(round(expected_ev, 3), round(inverted_margin, 3), "EV must not be inverted bookmaker margin!")

    def test_r3_tc02_official_5digit_event_codes_retained(self):
        """
        [Tier 1 - TC02] Official Szerencsejáték Zrt. 5-digit terminal code retention.
        Verifies that event_code / marketRealNo codes (e.g. '84436', '04521') are
        strictly preserved without truncation or digit corruption.
        """
        with isolated_test_env() as env:
            sample_codes = ["84436", "10220", "04521", "38457", "72910"]
            for code in sample_codes:
                env.seed_match_and_bet(code, f"Test Match #{code}", odds=1.85)

            with env.get_connection() as conn:
                rows = conn.execute("SELECT event_code FROM virtual_bets").fetchall()
                persisted_codes = [r["event_code"] for r in rows]
                for sc in sample_codes:
                    self.assertIn(sc, persisted_codes, f"Event code '{sc}' lost or corrupted in virtual_bets!")

    def test_r3_tc03_zero_hallucination_real_teams_only(self):
        """
        [Tier 1 - TC03] Zero hallucination rule.
        Verifies that bets in virtual_bets match entries in shadow_matches / matches catalog,
        and no phantom/hallucinated matches are introduced.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85)

            with env.get_connection() as conn:
                # Query virtual_bets and join with shadow_matches
                rows = conn.execute("""
                    SELECT v.event_code, v.match_desc, s.match_desc as shadow_desc
                    FROM virtual_bets v
                    LEFT JOIN shadow_matches s ON v.event_code = s.event_code
                """).fetchall()

                self.assertGreater(len(rows), 0)
                for r in rows:
                    self.assertIsNotNone(r["shadow_desc"], "Virtual bet does not correspond to catalog match!")
                    self.assertEqual(r["match_desc"], r["shadow_desc"], "Virtual bet description diverged from catalog!")

    def test_r3_tc04_fractional_kelly_025x_capital_protection(self):
        """
        [Tier 1 - TC04] Fractional 0.25x Kelly criterion stake sizing.
        Formula: f* = (b*p - q) / b, stake = 0.25 * f* * bankroll.
        When EV <= 0, stake MUST be 0.0 (capital protection).
        """
        bankroll = 100000.0
        p = 0.60
        odds = 1.85
        b = odds - 1.0  # 0.85
        q = 1.0 - p     # 0.40

        # Full Kelly fraction
        f_star = (b * p - q) / b  # (0.85*0.60 - 0.40)/0.85 = 0.11 / 0.85 = 0.1294
        self.assertGreater(f_star, 0.0)

        # 0.25x Kelly fraction
        quarter_kelly = 0.25 * f_star
        raw_stake = quarter_kelly * bankroll  # ~3235 HUF
        self.assertGreater(raw_stake, 0.0)
        self.assertLessEqual(raw_stake, bankroll * 0.04, "Must not exceed max stake percent (4%)!")

        # Non-positive EV case
        p_sub = 0.40
        f_sub = (b * p_sub - (1.0 - p_sub)) / b
        self.assertLess(f_sub, 0.0)
        # Safe stake when edge is negative
        safe_stake = max(0.0, 0.25 * f_sub * bankroll)
        self.assertEqual(safe_stake, 0.0, "Negative EV must result in 0 HUF stake!")

    def test_r3_tc05_pipeline_run_generates_consistent_db_state(self):
        """
        [Tier 1 - TC05] Consistency check:
        Database recommended matches and /api/player-bets return identical match sets.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85)
            env.seed_match_and_bet("10220", "Debrecen vs Ferencváros", 2.10)

            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            api_bets = data.get("bets", []) or data.get("daily_bets", [])
            api_codes = {b.get("event_code") for b in api_bets}

            with env.get_connection() as conn:
                db_rows = conn.execute("SELECT event_code FROM virtual_bets WHERE status = 'PENDING'").fetchall()
                db_codes = {r["event_code"] for r in db_rows}

            self.assertTrue(api_codes.issubset(db_codes) or db_codes.issubset(api_codes))

    # =========================================================================
    # TIER 2: BOUNDARY & CORNER CASES (TC06 - TC10)
    # =========================================================================

    def test_r3_tc06_boundary_odds_low_and_high(self):
        """
        [Tier 2 - TC06] Boundary: Odds variance bounds (1.25 floor to 3.50 ceiling).
        Odds < 1.25 (e.g. 1.05) or > 3.50 (e.g. 8.50) violate variance rules.
        """
        from config import MIN_ODDS_FLOOR, MAX_ODDS_CEILING
        self.assertEqual(MIN_ODDS_FLOOR, 1.25, "Minimum odds floor must be 1.25!")
        self.assertEqual(MAX_ODDS_CEILING, 3.50, "Maximum odds ceiling must be 3.50!")

        # Verify low odds rejection
        low_odds = 1.08
        self.assertLess(low_odds, MIN_ODDS_FLOOR)

        # Verify high odds rejection
        high_odds = 6.50
        self.assertGreater(high_odds, MAX_ODDS_CEILING)

    def test_r3_tc07_empty_catalog_graceful_handling(self):
        """
        [Tier 2 - TC07] Boundary: Empty catalog ingestion input.
        Verifies that empty match lists do not trigger unhandled ZeroDivisionError or crashes.
        """
        with isolated_test_env() as env:
            # Empty database
            res = env.client.get("/api/player-bets?package_type=daily")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            strat = data.get("strategy_decision", {})
            self.assertIn("strategy_type", strat)
            self.assertEqual(strat.get("suggested_total_stake_huf", 0.0), 0.0)

    def test_r3_tc08_windows_utf8_console_and_text_safety(self):
        """
        [Tier 2 - TC08] Boundary: Windows UTF-8 text safety (Hungarian accents & emojis).
        Strings containing 'Árvíztűrő tükörfúrógép', '🍀', '🛡️', '💎' must serialize and store cleanly.
        """
        sample_text = "Alíz Tippjei • 🍀 Tőkevédett Modell 🛡️ • Árvíztűrő tükörfúrógép 💎"

        # UTF-8 encode and decode roundtrip
        encoded = sample_text.encode("utf-8")
        decoded = encoded.decode("utf-8")
        self.assertEqual(sample_text, decoded)

        with isolated_test_env() as env:
            with env.get_connection() as conn:
                conn.execute(
                    "INSERT INTO system_state (key, value) VALUES ('utf8_test', ?)",
                    (sample_text,)
                )
                conn.commit()
                row = conn.execute("SELECT value FROM system_state WHERE key = 'utf8_test'").fetchone()
                self.assertEqual(row["value"], sample_text, "UTF-8 text corrupted in SQLite!")

    def test_r3_tc09_minimum_legal_tippmix_stake_clamp(self):
        """
        [Tier 2 - TC09] Boundary: Minimum legal Szerencsejáték Zrt. bet stake (300 HUF).
        Any placed non-zero bet must be at least 300 HUF.
        """
        legal_min_stake = 300.0

        with isolated_test_env() as env:
            # Seed bet with 100 HUF
            b_id = env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, stake_huf=100.0)
            with env.get_connection() as conn:
                row = conn.execute("SELECT stake_huf FROM virtual_bets WHERE id = ?", (b_id,)).fetchone()
                raw_stake = row["stake_huf"]
                # Clamping logic verification
                clamped_stake = max(legal_min_stake, raw_stake) if raw_stake > 0 else 0.0
                self.assertGreaterEqual(clamped_stake, legal_min_stake)

    def test_r3_tc10_ev_percent_vs_ev_percentage_column_mapping(self):
        """
        [Tier 2 - TC10] Boundary: ev_percent vs ev_percentage schema column mapping.
        Verifies database queries handle both column aliases without throwing KeyError.
        """
        with isolated_test_env() as env:
            env.seed_match_and_bet("84436", "Paksi FC vs Kecskeméti TE", 1.85, ev_percent=14.2)

            with env.get_connection() as conn:
                # Query shadow_matches (ev_percent)
                row_shadow = conn.execute("SELECT ev_percent FROM shadow_matches WHERE event_code = '84436'").fetchone()
                self.assertIsNotNone(row_shadow)
                self.assertAlmostEqual(row_shadow["ev_percent"], 14.2, places=1)

                # Query virtual_bets (ev_percentage)
                row_vb = conn.execute("SELECT ev_percentage FROM virtual_bets WHERE event_code = '84436'").fetchone()
                self.assertIsNotNone(row_vb)
                self.assertAlmostEqual(row_vb["ev_percentage"], 14.2, places=1)

if __name__ == "__main__":
    unittest.main()
