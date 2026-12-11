import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protocol"))
from analyze_addendum_01 import execution_status, postcondition_evidence, scope_frontier
from replay import PRIMARY


def prop(name, status, description):
    return {"id": name, "status": status, "description": description}


ENTRY = prop("local_caller.cover.1", "SATISFIED", "modulus-one caller reached")
RETURN = prop("local_caller.cover.2", "SATISFIED", "modulus-one caller returned")
OLD_POST = "|result| wrapping_mul(*result, x) % m == 1"


class AddendumTests(unittest.TestCase):
    def test_source_enablement_without_measurement_is_unknown(self):
        result = postcondition_evidence("GE", "A", "PASS", [ENTRY, RETURN], "synthetic_caller")
        self.assertEqual(result["post_source"], "ENABLED")
        self.assertEqual(result["post_treatment"], "UNKNOWN")
        self.assertEqual(result["post_obligation"], "UNKNOWN")

    def test_ge_failure_on_different_property_is_not_refutation(self):
        unknown = prop("mod_inv.assertion.1", "FAILURE", "x < m")
        result = postcondition_evidence("GE", "A", "FAIL", [ENTRY, unknown], "synthetic_caller")
        self.assertEqual(result["post_obligation"], "UNKNOWN")

    def test_ge_target_failure_keeps_the_unsatisfied_return_cover(self):
        target = prop("mod_inv.assertion.3", "FAILURE", OLD_POST)
        not_returned = {**RETURN, "status": "UNSATISFIABLE"}
        result = postcondition_evidence("GE", "A", "FAIL",
                                        [ENTRY, target, not_returned], "synthetic_caller")
        self.assertEqual(result["post_treatment"], "ASSERTED")
        self.assertEqual(result["post_obligation"], "REFUTED")
        self.assertTrue(result["required_stratum_reachability"].startswith("UNIT_ENTRY_ONLY"))

    def test_identified_success_still_requires_nonvacuity(self):
        target = prop("mod_inv.assertion.3", "SUCCESS", OLD_POST + " % m")
        for properties, expected in (([target], "UNKNOWN"), ([target, ENTRY, RETURN], "PROVED")):
            result = postcondition_evidence("GPE", "A", "PASS", properties, "synthetic_caller")
            self.assertEqual(result["post_obligation"], expected)

    def test_compiled_out_and_suppression_are_distinct(self):
        result = postcondition_evidence("GP", "B", "PASS", [ENTRY], "synthetic_caller")
        self.assertEqual(result["post_treatment"], "COMPILED_OUT")
        result = postcondition_evidence("GPE", "B", "PASS", [ENTRY], "synthetic_caller")
        self.assertEqual(result["post_treatment"], "SUPPRESSED")

    def test_resource_outcomes_stay_separate(self):
        self.assertEqual(execution_status("UNKNOWN", "", -9), "INTERRUPTED")
        self.assertEqual(execution_status("UNKNOWN", "worker marked OOMKilled", -9), "OOM")
        self.assertEqual(execution_status("TIMEOUT", "", -9), "TIMEOUT")
        self.assertEqual(execution_status("BUILD_ERROR", "unrecognized feature", 1), "BUILD_ERROR")
        self.assertEqual(execution_status("FAIL", "assertion failure", 1), "COMPLETED")

    def test_client_only_candidate_has_separate_open_eligibility(self):
        row = {"suite": "author_pin", "mode": "A", "harness_id": PRIMARY[0],
               "variant_id": "O", "verdict": "BUILD_ERROR"}
        internal = scope_frontier([row], "author_pin", "A", "internal_contract")
        public = scope_frontier([row], "author_pin", "A", "client_facing")
        self.assertEqual(internal["candidates"]["I"]["obligations"]["REQUIRED_DOMAIN"], "REFUTED")
        self.assertEqual(public["candidates"]["I"]["obligations"]["REQUIRED_DOMAIN"], "PROVED")
        self.assertEqual(public["candidates"]["I"]["obligations"]["IMPLEMENTATION_REFERENCE"], "UNKNOWN")
        self.assertIn("I", public["locally_undecided_candidates"])
        self.assertFalse(public["complete_local_pool"])


if __name__ == "__main__":
    unittest.main()
