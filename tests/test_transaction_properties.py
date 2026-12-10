"""Fixed Y7 corpus; existing S1 seeds and timeouts remain untouched.

Known product counterexamples are ordinary failing assertions, never xfails.
The long search belongs to fuzz_transactions.py and is not a CI default.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.property_y7_transactions import make_case, evaluate_case
from tests.y7_observer import find_observer

CI_SECONDS = 70


class TransactionProperties(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deadline = time.monotonic() + CI_SECONDS
        cls.observer = find_observer()

    def run_cases(self, selections, required=None, *, first_preview_may_reject=False):
        for seed, index in selections:
            with self.subTest(seed=seed, index=index):
                remaining = self.deadline - time.monotonic()
                if remaining <= 0:
                    raise RuntimeError("Y7_CI_DEADLINE: infrastructure, not a semantic counterexample")
                with tempfile.TemporaryDirectory(prefix="y7-ci-") as temporary:
                    case = make_case(seed, index)
                    if first_preview_may_reject:
                        # Exercise the same optional-peer branch with a real,
                        # successful R03 preview. Success still requires the
                        # complete independent differential comparison.
                        case["plan"][0]["allow_rejection"] = True
                    result = evaluate_case(self.observer, case, Path(temporary), seconds=min(20, remaining))
                    receipts = os.environ.get("GEOMETRY_Y7_RECEIPTS")
                    if receipts:
                        path = Path(receipts) / self._testMethodName
                        path.mkdir(parents=True, exist_ok=True)
                        # x mode preserves the first output if accidentally run twice.
                        with (path / f"{seed}-{index}.json").open("x", encoding="utf-8") as output:
                            json.dump(result, output, ensure_ascii=False, indent=2)
                            output.write("\n")
                    if result["status"] in ("infrastructure", "invalid_plan"):
                        raise RuntimeError("Y7_HARNESS: " + result.get("error", result["status"]))
                    self.assertEqual("pass", result["status"], json.dumps({
                        "seed": seed, "index": index, "family": case["family"],
                        "failures": result["failures"]}, ensure_ascii=False, sort_keys=True))
                    if required:
                        self.assertGreater(result["counts"].get(required, 0), 0,
                                           "Y7_FIXED_CORPUS_COVERAGE: " + required)

    def test_fixed_seeds_cancel_bytes_all_three_families(self):
        self.run_cases([(7001, 0), (7002, 0), (7003, 0)], "Y7_CANCEL_HISTORY_BYTES")

    def test_fixed_seeds_save_original_file_cancel_cold_reopen(self):
        self.run_cases([(7001, 96), (7002, 6), (7003, 6)], "Y7_COLD_REOPEN_EXACT")

    def test_fixed_seeds_oracle_refusal_keeps_preview_zero_write(self):
        # These original generated cases are retained. They are oracle refusal
        # controls and do not pretend to have reached cancel/save/confirmation.
        self.run_cases([(7001, 4), (7001, 6)], "r03_documented_rejection")

    def test_fixed_seed_successful_r03_optional_preview_is_compared(self):
        self.run_cases([(7001, 0)], "Y7_R03_UNIFIED_ORACLE",
                       first_preview_may_reject=True)

    def test_fixed_seeds_confirm_one_history_undo_redo_cold(self):
        # Explicit valid controls cover both immutable R03 tuples. Rejected
        # random geometry stays in the long corpus; it cannot prove confirm.
        self.run_cases([(7002, 1), (7003, 1), (7001, 91), (7002, 111)],
                       "Y7_CONFIRM_EXACTLY_ONE_HISTORY")

    def test_fixed_seeds_edit_undo_redo_and_load_invalidate(self):
        self.run_cases([(7001, 3), (7002, 4), (7003, 5)], "Y7_REJECT_WRONG_OR_STALE_TOKEN")

    def test_fixed_seeds_rejected_commands_preserve_raw_bytes(self):
        self.run_cases([(7001, 2), (7002, 9), (7003, 2)], "Y7_REJECT_HISTORY_BYTES")

    def test_seed_7001_8_peer_candidate_keeps_owner_cancel_reachable(self):
        # Red on the pinned main: R03 -> engineering -> R02 -> old R03 cancel.
        # Product arbitration belongs to Y3; never replace this with xfail.
        self.run_cases([(7001, 8)], "Y7_OWNER_CANCEL_REACHABLE")


    def test_h4_seed_7101_67_successful_soft_replacement_retires_old_token(self):
        # Fixed upstream counterexample: R02 -> accepted engineering -> old R02 cancel.
        # Y3 rule 5 permits this replacement; judge the old token's retirement.
        self.run_cases([(7101, 67)], "Y7_SOFT_REPLACEMENT_RETIRES_OLD_CANCEL")

    def test_h4_seed_7101_28_rejected_peer_preserves_exclusive_cancel(self):
        # The same original generated plan stays fixed; only arbitration may repair it.
        self.run_cases([(7101, 28)], "Y7_OWNER_CANCEL_REACHABLE")


if __name__ == "__main__":
    unittest.main()
