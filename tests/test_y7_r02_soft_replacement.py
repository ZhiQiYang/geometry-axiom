"""Y7 owner-cancel counterexample that remains on PR #516 (Y3 arbitration) head e4e9d412.

Seed 7101 case 67, reduced by fuzz_transactions.py --minimize-code Y7_OWNER_CANCEL_REACHABLE
on #516: R02 panel-fill preview (owner) -> engineering preview -> R02 cancel.

#516 makes R03 / PF-6 / timber-edit / boundary-pair exclusive, but keeps engineering and
R02 as "soft" candidates that may replace each other (tests/Y3-SHARED-SLOT-MODEL.md rows 44-46;
geometry-core/transactions.inc reference_preview_exclusive_owner()).  The later engineering
preview is therefore accepted and the R02 owner's exact cancel answers
{"ok":true,"cancelled":false}: the owner can no longer cancel what it started.

This is a native-layer named red, not an xfail.  Either arbitration answer satisfies it:
the later preview is refused with zero writes, or the original owner can still cancel.
Which one is correct for engineering/R02 is a Y3 design question, not decided here.
"""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.property_y7_transactions import make_case, evaluate_case
from tests.y7_observer import find_observer

SEED, INDEX = 7101, 67


class Y7R02SoftReplacement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observer = find_observer()

    def test_seed_7101_67_r02_owner_cancel_survives_engineering_preview(self):
        case = make_case(SEED, INDEX)
        families = [step.get("family") for step in case["plan"] if step["op"] == "preview"]
        self.assertEqual(["r02", "engineering"], families, "Y7_R02_FIXTURE_SHAPE")
        minimal = copy.deepcopy(case)
        # Reducer result on #516: the trailing optional cancel of the later preview is not needed.
        minimal["plan"] = [step for step in case["plan"]
                           if not (step["op"] == "cancel" and step.get("slot") == "later0")]
        self.assertEqual(3, len(minimal["plan"]))
        with tempfile.TemporaryDirectory(prefix="y7-r02-") as temporary:
            result = evaluate_case(self.observer, minimal, Path(temporary), seconds=20)
        if result["status"] in ("infrastructure", "invalid_plan"):
            raise RuntimeError("Y7_HARNESS: " + str(result.get("error", result["status"])))
        self.assertGreater(result["counts"].get("Y7_OWNER_CANCEL_REACHABLE", 0), 0,
                           "Y7_FIXED_CORPUS_COVERAGE: owner cancel must actually be exercised")
        self.assertEqual("pass", result["status"], "Y7_R02_OWNER_CANCEL_REACHABLE: " + json.dumps(
            result["failures"], ensure_ascii=False, sort_keys=True)[:4000])


if __name__ == "__main__":
    unittest.main()
