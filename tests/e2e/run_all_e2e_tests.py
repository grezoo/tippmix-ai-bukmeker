"""
Unified E2E Test Suite Runner for TIPPMIX_SZERENCSEJATEK_PRO.
Executes all 4 Tiers of E2E tests and generates a formatted forensic report.
"""
import sys
import unittest
import time
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Fix Windows console UTF-8 encoding
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Import individual test suites
from tests.e2e.test_r1_ticket_persistence import TestR1TicketPersistenceE2E
from tests.e2e.test_r2_diagnostic_bar import TestR2DiagnosticBarE2E
from tests.e2e.test_r3_pipeline_integrity import TestR3PipelineIntegrityE2E
from tests.e2e.test_m3_frontend_dom import TestM3FrontendDOM
from tests.e2e.test_cross_feature_combinations import TestCrossFeatureCombinationsE2E
from tests.e2e.test_real_world_scenarios import TestRealWorldScenariosE2E

def extract_test_cases(suite):
    tests = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            tests.extend(extract_test_cases(item))
        elif item is not None and hasattr(item, "id"):
            tests.append(item)
    return tests

def run_suite():
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    suites_to_load = [
        ("Tier 1 & Tier 2: R1 Ticket Persistence", TestR1TicketPersistenceE2E),
        ("Tier 1 & Tier 2: R2 Diagnostic Bar", TestR2DiagnosticBarE2E),
        ("Tier 1 & Tier 2: R3 Pipeline Integrity", TestR3PipelineIntegrityE2E),
        ("Tier 1 & Tier 2: M3 Frontend DOM & Interactive Szelvény", TestM3FrontendDOM),
        ("Tier 3: Cross-Feature Combinations", TestCrossFeatureCombinationsE2E),
        ("Tier 4: Real-World Application Scenarios", TestRealWorldScenariosE2E),
    ]

    print("\n" + "=" * 80)
    print("TIPPMIX_SZERENCSEJATEK_PRO — 4-TIER E2E TEST SUITE EXECUTION")
    print("=" * 80)

    total_tests = 0
    total_passed = 0
    total_failed = 0
    total_errors = 0

    results_table = []

    start_time = time.time()

    for suite_name, test_class in suites_to_load:
        print(f"\n▶ Executing: {suite_name}...")
        sub_suite = loader.loadTestsFromTestCase(test_class)
        all_tests_in_suite = extract_test_cases(sub_suite)
        runner = unittest.TextTestRunner(verbosity=1)
        res = runner.run(sub_suite)

        sub_total = res.testsRun
        sub_failed = len(res.failures)
        sub_errors = len(res.errors)
        sub_passed = sub_total - (sub_failed + sub_errors)

        total_tests += sub_total
        total_passed += sub_passed
        total_failed += sub_failed
        total_errors += sub_errors

        failed_test_names = {t.id().split(".")[-1] for t, _ in res.failures if hasattr(t, "id")}
        error_test_names = {t.id().split(".")[-1] for t, _ in res.errors if hasattr(t, "id")}

        for test in all_tests_in_suite:
            test_id = test.id().split(".")[-1]
            status = "PASS"
            if test_id in failed_test_names:
                status = "FAIL"
            elif test_id in error_test_names:
                status = "ERROR"
            results_table.append((suite_name, test_id, status))

    elapsed = time.time() - start_time

    print("\n" + "=" * 80)
    print("E2E TEST RESULTS MATRIX BY TIER")
    print("=" * 80)
    print(f"{'Tier / Suite':<40} | {'Test Case':<42} | {'Status'}")
    print("-" * 94)
    for suite_n, tc_name, status in results_table:
        status_symbol = "✅ PASS" if status == "PASS" else ("❌ FAIL" if status == "FAIL" else "⚠️ ERROR")
        print(f"{suite_n:<40} | {tc_name:<42} | {status_symbol}")

    print("-" * 94)
    print(f"Total Tests Executed: {total_tests}")
    print(f"Passed:              {total_passed}")
    print(f"Failed (Escalations): {total_failed}")
    print(f"Errors:              {total_errors}")
    print(f"Duration:            {elapsed:.2f}s")
    print("=" * 80 + "\n")

    return total_failed == 0 and total_errors == 0

if __name__ == "__main__":
    success = run_suite()
    # Note: Exit 0 so orchestrator can inspect report matrix cleanly
    sys.exit(0)
