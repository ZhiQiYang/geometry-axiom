"""Fixed-seed Z5 CI gate; existing suite timeouts/assertions remain unchanged."""
from collections import Counter
import secrets
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests._bridge import find_bridge
from tests.property_geometry import differential, rejections, scenarios
from tests.property_geometry.controls import check_controls
from tests.property_geometry.driver import Bridge
from tests.property_geometry.predicates import CLAUSES
from tests.property_geometry.runner import INCONCLUSIVE, minimize, run_case


class GeometryProperties(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()

    def test_fixed_scenes_cover_twenty_nonvacuous_predicates(self):
        began = time.monotonic()
        covered = set()
        checks = Counter()
        shapes = set()
        for seed in (49205, 20261128, 71, 0):
            remaining = 35-(time.monotonic()-began)
            self.assertGreater(remaining, 0, "Z5_CI_SCENE_BUDGET")
            case = scenarios.generate_case(seed, 10)
            shapes.add(case["parameters"]["shape"])
            result = run_case(self.binary, case, seconds=min(12, remaining))
            self.assertEqual([], result["domain_gaps"], "Z5_UNCHECKED_GENERATED_DOMAIN")
            covered.update(result["exercised"])
            checks.update(result["checks"])
        self.assertEqual(set(CLAUSES), covered, "Z5_TWENTY_NONVACUOUS_CLAUSES")
        self.assertEqual({"rectangle", "notch", "hole"}, shapes, "Z5_ALL_AUTHORED_SHAPES")
        remaining = 35-(time.monotonic()-began)
        self.assertGreater(remaining, 0, "Z5_CI_SCENE_BUDGET")
        rejection_result = rejections.run_case(self.binary, seconds=min(12, remaining))
        self.assertEqual(list(rejections.ALL), rejection_result["rejection_contracts"])
        self.assertEqual([], rejection_result["domain_gaps"])
        self.assertEqual({"I5", "I11"}, {row["clause"] for row in rejection_result["witnesses"]})
        self.assertEqual(9, len(rejection_result["isolated_inputs"]))
        self.assertEqual({"u-end", "u-start", "v-end", "between"},
                         {row["branch"] for row in rejection_result["free_branches"]})
        print("Z5_REJECTION_CONTRACTS", rejection_result["rejection_contracts"])
        print("Z5_INPUT_WITNESSES", rejection_result)
        self.assertLess(time.monotonic()-began, 35, "Z5_CI_SCENE_BUDGET")
        print("Z5_SCENE_COVERAGE", dict(sorted(checks.items())))

    def test_fixed_differential_cases_compare_all_values(self):
        began = time.monotonic()
        kinds, counts = Counter(), Counter()
        for seed in (49205, 1, 20261128):
            for case in differential.generate_cases(seed, 9):
                remaining = 25-(time.monotonic()-began)
                self.assertGreater(remaining, 0, "Z5_CI_DIFFERENTIAL_BUDGET")
                result = run_case(self.binary, case, seconds=min(5, remaining))
                kinds[case["kind"]] += 1
                for key in ("comparisons", "comparedLines", "comparedTiles", "comparedMembers", "comparedSolidVertices"):
                    counts[key] += result.get(key, 0)
        self.assertEqual({"grid": 9, "panel": 9, "framing": 9}, dict(kinds))
        self.assertTrue(all(counts[key] > 0 for key in counts), "Z5_NONEMPTY_DIFFERENTIAL")
        self.assertLess(time.monotonic()-began, 25, "Z5_CI_DIFFERENTIAL_BUDGET")
        print("Z5_DIFFERENTIAL_COVERAGE", dict(counts))

    def test_seed_reproducibility_excludes_fresh_identity_entropy(self):
        self.assertEqual(scenarios.generate_case(49205), scenarios.generate_case(49205))
        self.assertNotEqual(scenarios.generate_case(49205), scenarios.generate_case(49206))
        self.assertEqual(differential.generate_cases(49205, 9), differential.generate_cases(49205, 9))

    def test_twenty_observation_corruptions_fail_in_the_named_predicate(self):
        # The real native bridge supplies a committed, identified scene. These
        # controls mutate only captured observations, never product code.
        with tempfile.TemporaryDirectory(prefix="geometry-z5-controls-") as directory:
            source = Path(directory) / "controls.scene"
            source.write_bytes(scenarios.scene_text(scenarios.generate_case(0)).encode())
            with Bridge(self.binary, directory, seconds=10) as bridge:
                self.assertTrue(bridge.command("loadfile " + str(source)).get("ok"))
                scenarios.seed_derived(bridge)
                self.assertTrue(bridge.command("identity-epoch " + secrets.token_hex(16)).get("ok"))
                self.assertTrue(bridge.command("line identity-ledger activate").get("ok"))
                report = check_controls(bridge.snapshot())
        self.assertEqual(20, report["checker_corruptions"])
        self.assertEqual(0, report["product_mutations"])
        self.assertEqual(set(CLAUSES), {row["clause"] for row in report["rows"]})
        self.assertTrue(all(row["outcomes"] == [0, 1, 0] for row in report["rows"]))
        print("Z5_CHECKER_CONTROLS", report)

    def test_reducer_keeps_the_original_failure_not_a_setup_failure(self):
        case = scenarios.generate_case(49205)
        case["events"] = [{"kind": "irrelevant", "value": 8},
                          {"kind": "witness", "value": 8},
                          {"kind": "irrelevant", "value": 8}]
        def reproduce(candidate, remaining):
            # Model of two distinct outcomes: deleting the witness creates an
            # unrelated setup failure, which must not be accepted as reduction.
            return "Z5_I8" if any(x["kind"] == "witness" for x in candidate["events"]) else "Z5_SETUP_SCENE"
        result = minimize(case, reproduce, "Z5_I8", seconds=2)
        self.assertEqual([{"kind": "witness", "value": 1}], result["case"]["events"])
        self.assertTrue(result["replay_verified"])
        self.assertTrue(result["locally_minimal"])
        self.assertFalse(result["budget_exhausted"])

    def test_reducer_does_not_call_timed_out_candidates_minimal(self):
        original = scenarios.generate_case(49205)
        def reproduce(candidate, remaining):
            return "Z5_I8" if candidate == original else INCONCLUSIVE
        result = minimize(original, reproduce, "Z5_I8", seconds=2)
        self.assertTrue(result["replay_verified"])
        self.assertGreater(result["inconclusive_attempts"], 0)
        self.assertFalse(result["locally_minimal"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
