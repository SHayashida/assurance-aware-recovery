import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protocol"))
from targeted_replay_02 import HARNESS, assess, candidates_for, check_gp_witness

GUARD = '''Check 1: ptr::align_offset::mod_inv::{closure#3}.assertion.2
     - Status: SUCCESS
     - Description: "m == 1 || x % 2 != 0"
     - Location: library/core/src/ptr/mod.rs:2246:5 in function mod_inv
'''
UNWIND = '''Check 2: example.unwind.1
     - Status: SUCCESS
     - Description: "unwinding assertion loop 0"
     - Location: example.rs:1:1
'''
SLICE_POST = '''Check 3: slice::<impl [u16]>::align_to::<u8>::{closure#2}.assertion.1
     - Status: SUCCESS
     - Description: "|(prefix, _, suffix): expression spanning
a second line"
     - Location: library/core/src/slice/mod.rs:4097:5
'''


def log(*parts):
    return f"Checking harness {HARNESS}...\n" + "\n".join(parts) + (
        "\nVERIFICATION:- SUCCESSFUL\nComplete - 1 successfully verified harnesses, "
        "0 failures, 1 total.\n[replay exit=0 timeout=False]\n")


def measured():
    return [{"variant_id": name, "mode": "A", "targeted_verdict": verdict}
            for name, verdict in (("O", "FAIL"), ("P", "FAIL"), ("G", "PASS"), ("GP", "PASS"))]


class TargetedReplayTests(unittest.TestCase):
    def test_exact_reachable_guard_with_unwinding_is_a_pass(self):
        result = assess(log(GUARD, UNWIND), "GP", "A", 2246, 0, "EXITED", True)
        self.assertEqual(result["targeted_verdict"], "PASS")
        self.assertTrue(result["dependency_guard_checked"])

    def test_unreachable_guard_is_not_a_pass(self):
        result = assess(log(GUARD.replace("SUCCESS", "UNREACHABLE"), UNWIND),
                        "GP", "A", 2246, 0, "EXITED", True)
        self.assertEqual(result["targeted_verdict"], "UNKNOWN")

    def test_missing_unwind_or_unverified_input_is_unknown(self):
        self.assertEqual(assess(log(GUARD), "GP", "A", 2246, 0, "EXITED", True)["targeted_verdict"],
                         "UNKNOWN")
        self.assertEqual(assess(log(GUARD, UNWIND), "GP", "A", 2246, 0, "EXITED", False)["targeted_verdict"],
                         "UNKNOWN")

    def test_suppression_pass_checks_multiline_slice_post_only(self):
        result = assess(log(UNWIND, SLICE_POST), "GP", "B", 2246, 0, "EXITED", True)
        self.assertEqual(result["targeted_verdict"], "PASS")
        self.assertTrue(result["relevant_property_checked"])
        self.assertFalse(result["dependency_guard_checked"])

    def test_gp_certificate_excludes_unmeasured_candidates_without_dropping_them(self):
        result = check_gp_witness(candidates_for(measured(), "A", "internal", False))
        self.assertEqual(result["verdict_for_gp_label"], "SUPPORTED")
        self.assertEqual(result["raw_minima_certified_full_pool"], ["G"])
        reasons = result["candidate_certificate"]
        self.assertIn("GPE", result["unknown_local_eligibility"])
        self.assertIn("PASSING_PROPER_SUBSET", reasons["GPE"]["rule_out_reasons"])
        self.assertIn("FOOTPRINT_NOT_SUBSET", reasons["I"]["rule_out_reasons"])
        self.assertIn("DEFINITE_LOSS_OUTSIDE_GP_UPPER_BOUND", reasons["DP"]["rule_out_reasons"])

    def test_public_policy_keeps_implementation_assurance_open(self):
        public = check_gp_witness(candidates_for(measured(), "A", "public", False))
        evidence = check_gp_witness(candidates_for(measured(), "A", "public", True))
        self.assertEqual(public["confirmed_weak_dominators"], ["G"])
        self.assertEqual(public["verdict_for_gp_label"], "REFUTED")
        self.assertEqual(evidence["verdict_for_gp_label"], "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
