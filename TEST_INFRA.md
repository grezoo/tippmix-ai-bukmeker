# TEST_INFRA.md — E2E Test Suite Architecture & Methodology

**Project:** TIPPMIX_SZERENCSEJATEK_PRO  
**Author:** test_writer_e2e (Specialist & QA Agent)  
**Date:** 2026-10-13  
**Status:** PUBLISHED & READY FOR VERIFICATION

---

## 1. Test Architecture Overview

The End-to-End (E2E) Test Suite for `TIPPMIX_SZERENCSEJATEK_PRO` provides opaque-box verification derived strictly from user requirements in `ORIGINAL_REQUEST.md` and interface contracts in `PROJECT.md`. The suite is entirely independent of internal module implementation details.

```
c:\GOOGLE PROJEKTEK\TIPPMIX_SZERENCSEJATEK_PRO\tests\e2e\
├── __init__.py
├── test_fixtures.py                  # Isolated SQLite test environment harness & seeders
├── test_r1_ticket_persistence.py     # Tier 1 & Tier 2: Ticket persistence, hydration, toggle
├── test_r2_diagnostic_bar.py         # Tier 1 & Tier 2: Diagnostic bar, statuses, schema contracts
├── test_r3_pipeline_integrity.py     # Tier 1 & Tier 2: EV math, 0.25x Kelly, 5-digit codes, UTF-8
├── test_cross_feature_combinations.py# Tier 3: Pairwise cross-feature interactions
├── test_real_world_scenarios.py      # Tier 4: Realistic user & Alíz workflows
└── run_all_e2e_tests.py              # Unified runner with ASCII summary report matrix
```

---

## 2. Methodology: 4-Tier Test Structure

| Tier | Name | Target Scope | Minimum Requirement | Implemented Tests |
|---|---|---|---|---|
| **Tier 1** | Feature Coverage | Primary happy-path behaviors for R1, R2, R3 | $\ge 5$ test cases / feature | 15 test cases |
| **Tier 2** | Boundary & Corner Cases | Empty states, un-run fallback, toggles, edge stakes, code padding, UTF-8 | $\ge 5$ test cases / feature | 15 test cases |
| **Tier 3** | Cross-Feature Combinations | Pairwise feature interactions across R1 $\leftrightarrow$ R2 $\leftrightarrow$ R3 | Comprehensive pairwise matrix | 6 test cases |
| **Tier 4** | Real-World Application Scenarios | Realistic user journeys (Alíz morning, cashier shop, 0 +EV day, unrun recovery) | $\ge 5$ realistic workflows | 5 test cases |
| **Total** | | | | **41 test cases** |

---

## 3. Test Isolation & Safety Principles

1. **Zero Database Pollution**:
   - Every test runs inside `isolated_test_env()`, which provisions a dedicated temporary SQLite database (`tempfile.NamedTemporaryFile(suffix=".db")`).
   - The production database (`database/betting_auditor.db`) is never written to or modified during testing.
   - Temporary databases are cleanly deleted upon test completion.
2. **Deterministic & Fast Execution**:
   - Starlette `TestClient` is used for in-process HTTP dispatch, avoiding slow external network calls and port collisions.
   - External web scraping in `/api/player-bets` is bypassed in unit isolation, allowing the full 41-test suite to execute in **< 5 seconds**.
3. **No Facade Tests**:
   - Tests make genuine assertions against HTTP responses, status codes, and actual SQLite table rows (`virtual_bets`, `daily_tickets`, `engine_run_diagnostics`, `shadow_matches`, `system_state`).

---

## 4. Requirements & Interface Coverage Mapping

### Requirement 1 (R1): Szelvény-feladási státusz és állapotperzisztencia
- **Files**: `tests/e2e/test_r1_ticket_persistence.py`
- **Interface Contracts**:
  - `POST /api/confirm-bet` with payload `{"event_code", "confirmed", "stake_huf", "package_type"}`
  - Table `virtual_bets.confirmed_by_user`
  - Table `daily_tickets` (`ticket_type`, `ticket_date`, `status`, `event_codes`, `total_stake_huf`)
  - Reload hydration via `GET /api/player-bets`

### Requirement 2 (R2): Napi motor lefutás és diagnosztikai sáv (UI Transzparencia)
- **Files**: `tests/e2e/test_r2_diagnostic_bar.py`
- **Interface Contracts**:
  - `GET /api/player-bets` top-level `diagnostics` object:
    `last_updated`, `run_date`, `matches_scanned`, `matches_evaluated`, `plus_ev_count`, `status_code`, `status_message`
  - Distinct status codes:
    - `SUCCESS_WITH_OFFERS`: Analysis complete with $\ge 1$ value bets.
    - `CAPITAL_PROTECTION_NO_EV`: Analysis ran, 0 +EV matches, capital safe in vault.
    - `PENDING_RUN`: Daily analysis not yet run.
    - `ERROR`: Upstream network / scraper failure.
  - Tables `engine_run_diagnostics` and `system_state (last_engine_diagnostics)`
  - UI DOM elements in `dashboard/static/player.html`

### Requirement 3 (R3): Adatgyűjtő és kiértékelő pipeline integritás
- **Files**: `tests/e2e/test_r3_pipeline_integrity.py`
- **Core Principles**:
  - EV Formula: `(model_prob * odds) - 1.0` (model edge over bookmaker odds, never inverted margin).
  - 0.25x Fractional Kelly stake sizing and capital protection.
  - Retention of official 5-digit Szerencsejáték Zrt. terminal codes.
  - Zero hallucination (strictly real matches matching shadow catalog).
  - Windows UTF-8 text safety (Hungarian accents & emojis).

### Cross-Feature & Real-World Scenarios
- **Files**: `tests/e2e/test_cross_feature_combinations.py`, `tests/e2e/test_real_world_scenarios.py`
- Validates multi-feature interaction safety (e.g. ticket confirmed while engine refreshes, reload after toggle off, capital protection transition preserving user slips, morning Alíz workflow).

---

## 5. Execution Commands

### Standard Unified Runner (Recommended)
```powershell
python tests/e2e/run_all_e2e_tests.py
```

### Standard Python Unittest Discovery
```powershell
python -m unittest discover -s tests/e2e -p "test_*.py"
```

### Individual Suite Execution
```powershell
python -m unittest tests/e2e/test_r1_ticket_persistence.py
python -m unittest tests/e2e/test_r2_diagnostic_bar.py
python -m unittest tests/e2e/test_r3_pipeline_integrity.py
python -m unittest tests/e2e/test_cross_feature_combinations.py
python -m unittest tests/e2e/test_real_world_scenarios.py
```
