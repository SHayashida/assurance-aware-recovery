import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protocol"))
from analyze import assess, frontier_bounds, subset_minima
from replay import PRIMARY, classification

HARNESS = PRIMARY[0]


def log(status, *, description="assertion", prop="sample.assertion.1"):
    passed = status == "SUCCESS"
    return (
        f"Checking harness {HARNESS}...\n"
        f"Check 1: {prop}\n\t - Status: {status}\n\t - Description: \"{description}\"\n"
        f"VERIFICATION:- {'SUCCESSFUL' if passed else 'FAILED'}\n"
        f"Complete - {int(passed)} successfully verified harnesses, {int(not passed)} failures, 1 total.\n"
    )


class ReplayTests(unittest.TestCase):
    def test_zero_harness(self):
        self.assertEqual(classification("VERIFICATION:- SUCCESSFUL", HARNESS, 0)[0], "UNKNOWN")

    def test_timeout_wins(self):
        self.assertEqual(classification(log("SUCCESS"), HARNESS, 0, True)[0], "TIMEOUT")

    def test_failure_with_property_id(self):
        verdict, _, details = classification(log("FAILURE"), HARNESS, 1)
        self.assertEqual(verdict, "FAIL")
        self.assertEqual(details["failed_property_ids"], "sample.assertion.1")

    def test_unwind_failure_is_unknown(self):
        self.assertEqual(classification(log("FAILURE", description="unwinding assertion loop"),
                                        HARNESS, 1)[0], "UNKNOWN")

    def test_exact_pass(self):
        self.assertEqual(classification(log("SUCCESS"), HARNESS, 0)[0], "PASS")
        self.assertEqual(classification(log("SUCCESS"), "another::name", 0)[0], "UNKNOWN")

    def test_tied_candidate_ids(self):
        empty = frozenset()
        bounds = (empty, empty), (empty, empty)
        self.assertEqual(frontier_bounds({"one": bounds, "two": bounds}),
                         (["one", "two"], ["one", "two"]))

    def test_nonmonotone_minimum_checks_all_subsets(self):
        self.assertEqual(subset_minima({"a": frozenset("a"), "abc": frozenset("abc")}), ["a"])

    def test_exact_gp_subset_and_incomplete_pool(self):
        def row(variant, verdict, target=False):
            return dict(case_id="622", mode="A", harness_scope="primary", harness_id=HARNESS,
                        variant_id=variant, verdict=verdict, target_fail=target)
        result = assess([row("O", "FAIL", True), row("G", "PASS"), row("GP", "PASS")],
                        "A", (HARNESS,))
        self.assertEqual(result["raw_minimal_known_pass_ids"], ["G"])
        self.assertEqual(result["certified_pool_minimal_ids"], ["G"])
        self.assertEqual(result["comparison"], "SUPPORTED_CASE_SPECIFIC_SUBSUMPTION")
        self.assertFalse(result["complete_local_pool"])
        self.assertEqual(result["semantic"]["certain_ids"], ["G", "GP"])
        self.assertEqual(result["semantic_raw_minimal_only"]["certain_ids"], ["G"])


if __name__ == "__main__":
    unittest.main()
