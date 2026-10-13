# TEST_READY.md — E2E Test Suite Readiness & Verification Checklist

**Project:** TIPPMIX_SZERENCSEJATEK_PRO  
**Author:** test_writer_e2e (Specialist & QA Agent)  
**Date:** 2026-10-13  
**Status:** PUBLISHED & READY FOR PROGRESSIVE VERIFICATION  

---

## 1. Quick Runner Commands

### Execute All E2E Tests (with Matrix Report)
```powershell
python tests/e2e/run_all_e2e_tests.py
```

### Run via Standard Unittest Discovery
```powershell
python -m unittest discover -s tests/e2e -p "test_*.py"
```

---

## 2. Test Execution Baseline Summary

- **Total Tests Written**: 41
- **Currently Passing**: 31 (75.6%)
- **Legitimate Implementation Escalations**: 10 (24.4%)
- **Errors / Flakiness**: 0
- **Execution Time**: ~4.8 seconds

---

## 3. Comprehensive 4-Tier Coverage Checklist

### Tier 1 & Tier 2: R1 Ticket Persistence (`tests/e2e/test_r1_ticket_persistence.py`)
- [x] **test_r1_tc01_confirm_single_bet_persists_to_db**: Confirmed bet updates `virtual_bets.confirmed_by_user = 1` in SQLite. *(PASS)*
- [x] **test_r1_tc02_ticket_submission_persists_in_daily_tickets**: Slip submission saves to `daily_tickets` table with SUBMITTED status and event codes. *(PASS)*
- [x] **test_r1_tc03_hydration_on_page_reload**: Subsequent `/api/player-bets` call hydrates `confirmed_by_user = True` across reload. *(PASS)*
- [ ] **test_r1_tc04_bidirectional_toggle_unconfirm**: Toggle `confirmed: false` unconfirms bet in SQLite and API. *(FAIL — Escalated: M2.4 Bidirectional Toggle needed)*
- [x] **test_r1_tc05_multi_match_slip_batch_confirmation**: Batch confirmation of all 4 slip matches persists to DB. *(PASS)*
- [ ] **test_r1_tc06_confirm_with_edge_stake_values**: Negative stakes sanitized/clamped to legal bounds. *(FAIL — Escalated: Stake clamping validation needed)*
- [x] **test_r1_tc07_confirm_nonexistent_event_code**: Non-existent event code returns 400 error without 500 crash. *(PASS)*
- [x] **test_r1_tc08_rapid_toggle_flapping_consistency**: Rapid state toggling deterministically maintains final state. *(PASS)*
- [x] **test_r1_tc09_event_code_format_variations_padding**: Leading-zero codes ('04521') resolve correctly. *(PASS)*
- [x] **test_r1_tc10_slate_file_vs_db_hydration_precedence**: User's SQLite confirmed state takes precedence over static slate file. *(PASS)*

### Tier 1 & Tier 2: R2 Diagnostic Bar (`tests/e2e/test_r2_diagnostic_bar.py`)
- [ ] **test_r2_tc01_diagnostics_object_in_player_bets_response**: `/api/player-bets` returns top-level `diagnostics` object. *(FAIL — Escalated: M2.3 API Hydration needed)*
- [x] **test_r2_tc02_diagnostics_persisted_in_database**: Diagnostics record writes to `engine_run_diagnostics` and `system_state`. *(PASS)*
- [ ] **test_r2_tc03_success_with_offers_status_code**: Status `SUCCESS_WITH_OFFERS` on positive +EV run. *(FAIL — Escalated: M2.3 API Hydration needed)*
- [ ] **test_r2_tc04_capital_protection_no_ev_distinct_message**: Distinct message for 0 +EV hits (`CAPITAL_PROTECTION_NO_EV`). *(FAIL — Escalated: M2.3 API Hydration needed)*
- [ ] **test_r2_tc05_pending_run_state_distinct_message**: Distinct message for `PENDING_RUN` state. *(FAIL — Escalated: M2.3 API Hydration needed)*
- [x] **test_r2_tc06_unrun_fresh_database_fallback**: Empty DB fallback returns safe diagnostics without 500. *(PASS)*
- [ ] **test_r2_tc07_scraper_zero_matches_error_handling**: Diagnostics status `ERROR` when scraper returns 0 matches. *(FAIL — Escalated: M2.3 API Hydration needed)*
- [ ] **test_r2_tc08_high_volume_scanned_counts**: High match volume (10 000) formats without overflow. *(FAIL — Escalated: M2.3 API Hydration needed)*
- [ ] **test_r2_tc09_stale_diagnostics_detection**: Diagnostics from previous day identified as stale. *(FAIL — Escalated: M2.3 API Hydration needed)*
- [x] **test_r2_tc10_frontend_dom_elements_exist_for_diagnostics**: `player.html` static DOM inspection verifies diagnostic elements. *(PASS)*

### Tier 1 & Tier 2: R3 Pipeline Integrity (`tests/e2e/test_r3_pipeline_integrity.py`)
- [x] **test_r3_tc01_ev_calculation_model_edge_over_odds**: EV represents model edge `(p * odds) - 1.0`, never inverted margin. *(PASS)*
- [x] **test_r3_tc02_official_5digit_event_codes_retained**: Official Szerencsejáték Zrt. 5-digit terminal codes preserved intact. *(PASS)*
- [x] **test_r3_tc03_zero_hallucination_real_teams_only**: Only real catalog matches pass; unknown matches rejected. *(PASS)*
- [x] **test_r3_tc04_fractional_kelly_025x_capital_protection**: 0.25x Fractional Kelly sizing; 0 stake if EV <= 0. *(PASS)*
- [x] **test_r3_tc05_pipeline_run_generates_consistent_db_state**: Database recommended matches match `/api/player-bets` response. *(PASS)*
- [x] **test_r3_tc06_boundary_odds_low_and_high**: Variance protection rules enforce 1.25 floor and 3.50 ceiling. *(PASS)*
- [x] **test_r3_tc07_empty_catalog_graceful_handling**: Empty catalog handled safely without unhandled exception. *(PASS)*
- [x] **test_r3_tc08_windows_utf8_console_and_text_safety**: Hungarian accented characters and emojis serialize without encoding error. *(PASS)*
- [x] **test_r3_tc09_minimum_legal_tippmix_stake_clamp**: Placed stakes clamp to legal minimum (300 HUF) or 0 HUF. *(PASS)*
- [x] **test_r3_tc10_ev_percent_vs_ev_percentage_column_mapping**: Database queries handle both column aliases without KeyError. *(PASS)*

### Tier 3: Cross-Feature Combinations (`tests/e2e/test_cross_feature_combinations.py`)
- [x] **test_tier3_tc01_ticket_confirmed_while_engine_refreshes**: Confirmed ticket state preserved during background engine refresh. *(PASS)*
- [ ] **test_tier3_tc02_reload_after_toggle_off**: Unconfirming ticket persists across reload. *(FAIL — Escalated: M2.4 Bidirectional Toggle needed)*
- [x] **test_tier3_tc03_diagnostic_bar_updates_on_fresh_nightly_sync**: Nightly sync updates diagnostic timestamp and match counts. *(PASS)*
- [x] **test_tier3_tc04_capital_protection_switch_preserves_confirmed_user_slips**: Active user slip preserved when engine transitions to capital protection. *(PASS)*
- [x] **test_tier3_tc05_atomic_synchronization_virtual_bets_and_daily_tickets**: Confirmation synchronizes DB tables consistently. *(PASS)*
- [x] **test_tier3_tc06_diagnostic_bar_reflects_error_state_on_scraper_failure**: Scraper failure reflected in diagnostic bar. *(PASS)*

### Tier 4: Real-World Application Scenarios (`tests/e2e/test_real_world_scenarios.py`)
- [x] **test_tier4_tc01_morning_aliz_workflow**: Alíz opens app, checks diagnostics, confirms 4 matches, reopens later; confirmed state intact. *(PASS)*
- [x] **test_tier4_tc02_cashier_terminal_confirmation_workflow**: User presents slip at lottery shop, confirms via modal, records to `daily_tickets`. *(PASS)*
- [x] **test_tier4_tc03_capital_protection_day_aliz_experience**: Day with 0 +EV matches safely protects capital, explains safe in vault, 0 stake. *(PASS)*
- [x] **test_tier4_tc04_network_blip_and_unrun_state_recovery**: Early pending run safely transitions to success when batch runs. *(PASS)*
- [x] **test_tier4_tc05_user_mistake_unconfirm_and_reconfirm**: User corrects accidental confirm, later purchases slip, re-confirms. *(PASS)*

---

## 4. Implementation Bugs & Escalation Details

As per our QA role (*modify test code only, escalate implementation defects*), the following 3 specific implementation gaps are escalated to the implementing agents:

1. **M2.4 / Feature 8 — Bidirectional `/api/confirm-bet` Toggle**:
   - *Failing Tests*: `test_r1_tc04_bidirectional_toggle_unconfirm`, `test_tier3_tc02_reload_after_toggle_off`.
   - *Location*: `dashboard/server.py` line 674 and `database/db.py`.
   - *Defect*: Calling `/api/confirm-bet` with `{"confirmed": false}` currently executes `confirm_bet_by_event_code` which unconditionally sets `confirmed_by_user = 1`. Unconfirming (`confirmed = 0`) is not supported.
2. **Input Validation — Negative Stake Sanitization**:
   - *Failing Test*: `test_r1_tc06_confirm_with_edge_stake_values`.
   - *Location*: `dashboard/server.py` line 656 and `database/db.py`.
   - *Defect*: Stake of `-500.0 HUF` is accepted and written directly to `virtual_bets.stake_huf`. Stakes should be clamped $\ge 0.0$ or rejected with HTTP 400.
3. **M2.3 / Feature 7 & 10 — Hydration of `diagnostics` in `/api/player-bets`**:
   - *Failing Tests*: `test_r2_tc01`, `test_r2_tc03`, `test_r2_tc04`, `test_r2_tc05`, `test_r2_tc07`, `test_r2_tc08`, `test_r2_tc09`.
   - *Location*: `dashboard/server.py` line 635.
   - *Defect*: Response dictionary currently returns `{'package_type', 'strategy_decision', 'daily_bets', 'weekly_bets', 'bets'}`. The top-level `diagnostics` key specified in Interface Contract 2 is not yet included in the returned dictionary.
