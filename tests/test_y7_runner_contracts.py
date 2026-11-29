"""Y7 judge controls: bounded reduction and lossless CLI failure handling.

Mock evaluators model the judge's outcomes; they are not native executions,
product mutations, confirmed product defects or additional searched cases.
The CLI controls execute the real command-line entry point. The malformed
observer receipt control mocks only compiler dependency discovery, so this
suite stays pure Python and does not compile or execute a native binary.
"""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests import property_y7_transactions as runner
from tests import property_y7_oracle as oracle
from tests.y7_observer import SUFFIX

CODE = "Y7_JUDGE_CONTROL"
CASE = {"schema": "y7-transaction-case/1", "plan": [
    {"op": "preview", "family": "r02", "slot": "owner"},
    {"op": "cancel", "slot": "owner", "reachable": True}]}


class Y7RunnerContracts(unittest.TestCase):
    def test_oracle_source_binding_is_exact_and_infrastructure_on_mismatch(self):
        case = runner.make_case(7001, 0)["geometry"]
        evaluation = dict(schema="y7-r03-evaluation/1", case_id=case["id"],
                          main=oracle.MAIN, oracle_source=oracle.Z2_INDEX,
                          input=oracle.oracle_input(case))
        oracle.assert_evaluation_source(case, evaluation)
        for field, value in (("schema", "wrong"), ("case_id", "different"),
                             ("main", "0" * 40), ("oracle_source", "different")):
            with self.subTest(field=field):
                changed = deepcopy(evaluation)
                changed[field] = value
                with self.assertRaisesRegex(oracle.OracleInfrastructureError, "Y7_ORACLE_SOURCE_BINDING"):
                    oracle.assert_evaluation_source(case, changed)
        changed = deepcopy(evaluation)
        changed["input"]["parameters"]["gap"] = float(changed["input"]["parameters"]["gap"])
        with self.assertRaisesRegex(oracle.OracleInfrastructureError, "Y7_ORACLE_SOURCE_BINDING"):
            oracle.assert_evaluation_source(case, changed)

    def reduce_control(self, directory, baseline, trial, final, *, final_code=CODE):
        calls = []

        def evaluate(executable, case, target, **limits):
            self.assertGreater(limits["seconds"], 0)
            self.assertLessEqual(limits["seconds"], 1)
            target = Path(target)
            target.mkdir(parents=True, exist_ok=True)
            phase = target.name
            calls.append(phase)
            status = baseline if phase == "baseline" else final if phase == "final" else trial
            if callable(status):
                status = status(phase)
            marker = final_code if phase == "final" else CODE
            return {"status": status, "case": case,
                    "failures": [{"code": marker}] if status == "fail" else [],
                    "error": "controlled judge outcome" if status == "infrastructure" else None}

        with patch.object(runner, "evaluate_case", side_effect=evaluate):
            result = runner.minimize("not-an-executable", deepcopy(CASE), CODE, directory,
                                     max_trials=6, seconds=1)
        return result, calls

    def test_missing_baseline_failure_never_claims_minimal(self):
        for status in ("pass", "infrastructure", "invalid_plan"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                result, calls = self.reduce_control(directory, status, "pass", "fail")
                self.assertFalse(result["operation_1_minimal"])
                self.assertFalse(result["baseline_reproduced"])
                self.assertEqual(status, result["baseline_status"])
                self.assertEqual(["baseline"], calls)
                self.assertEqual([], result["trials"])

    def test_inconclusive_deletion_prevents_minimal_despite_final_reproduction(self):
        with tempfile.TemporaryDirectory() as directory:
            outcomes = iter(("infrastructure", "pass"))
            result, calls = self.reduce_control(directory, "fail", lambda _: next(outcomes), "fail")
            self.assertTrue(result["baseline_reproduced"])
            self.assertTrue(result["final_reproduced"])
            self.assertTrue(result["inconclusive"])
            self.assertFalse(result["operation_1_minimal"])
            self.assertEqual("baseline", calls[0])
            self.assertEqual("final", calls[-1])
            self.assertTrue(result["trials"])
            self.assertEqual(["infrastructure", "pass"], [row["status"] for row in result["trials"]])

    def test_final_replay_must_preserve_the_original_marker(self):
        for final_status, final_code in (("pass", CODE), ("fail", "Y7_DIFFERENT_CONTROL")):
            with self.subTest(status=final_status), tempfile.TemporaryDirectory() as directory:
                result, calls = self.reduce_control(directory, "fail", "pass", final_status,
                                                    final_code=final_code)
                self.assertTrue(result["baseline_reproduced"])
                self.assertFalse(result["final_reproduced"])
                self.assertFalse(result["operation_1_minimal"])
                self.assertEqual("final", calls[-1])

    def test_complete_reproduced_deletion_pass_keeps_all_trial_receipts(self):
        with tempfile.TemporaryDirectory() as directory:
            result, calls = self.reduce_control(directory, "fail", "pass", "fail")
            self.assertTrue(result["operation_1_minimal"])
            self.assertTrue(result["baseline_reproduced"])
            self.assertTrue(result["final_reproduced"])
            self.assertFalse(result["inconclusive"])
            self.assertFalse(result["geometry_global_minimum"])
            self.assertEqual(len(CASE["plan"]), len(result["trials"]))
            for phase in calls:
                saved = json.loads((Path(directory) / phase / "result.json").read_text())
                self.assertEqual("fail" if phase in ("baseline", "final") else "pass", saved["status"])

    def test_reduction_cannot_remove_the_stale_confirmation_precondition(self):
        for mutation in ("edit", "undo-redo", "warm-reopen"):
            case = {"plan": [{"op": "preview", "family": "r02", "slot": "owner"},
                             {"op": mutation, "value": 43},
                             {"op": "stale-confirm", "slot": "owner"}]}
            with self.subTest(mutation=mutation):
                runner.validate_plan(case)
                reduced = deepcopy(case)
                del reduced["plan"][1]
                with self.assertRaisesRegex(runner.InvalidPlan, "stale-confirm"):
                    runner.validate_plan(reduced)

    def cli(self, arguments, *, mock_dependency_discovery=False):
        path = ROOT / "tests/fuzz_transactions.py"
        if mock_dependency_discovery:
            bootstrap = (
                "import runpy,sys\n"
                "from unittest.mock import patch\n"
                "sys.path.insert(0,sys.argv.pop(1))\n"
                "import tests.y7_observer as observer\n"
                "entry=sys.argv[1]\n"
                "sys.argv=sys.argv[1:]\n"
                "with patch.object(observer,'source_identity',return_value=({},'unused')):\n"
                "    runpy.run_path(entry,run_name='__main__')\n"
            )
            command = [sys.executable, "-c", bootstrap, str(ROOT), str(path), *arguments]
        else:
            command = [sys.executable, str(path), *arguments]
        return subprocess.run(command, cwd=ROOT, text=True, encoding="utf-8",
                              capture_output=True, timeout=5)

    def test_cli_refuses_existing_output_without_overwriting_original_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "run"
            out.mkdir()
            original = b'{"retained":"original execution bytes"}\n'
            receipt = out / "summary.json"
            receipt.write_bytes(original)
            result = self.cli(["--out", str(out), "--cases", "1"])
            self.assertEqual(2, result.returncode, (result.stdout, result.stderr))
            self.assertIn("original receipts cannot be overwritten", result.stderr)
            self.assertEqual(original, receipt.read_bytes())
            self.assertEqual(["summary.json"], sorted(p.name for p in out.iterdir()))

    def test_cli_refuses_duplicate_seed_before_creating_case_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "run"
            result = self.cli(["--out", str(out), "--seed", "7001", "--seed", "7001",
                               "--cases", "1"])
            self.assertEqual(2, result.returncode, (result.stdout, result.stderr))
            self.assertIn("duplicate seeds", result.stderr)
            self.assertFalse(out.exists())

    def test_cli_classifies_bad_observer_sidecar_as_infrastructure_exit_two(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary, out = root / "observer", root / "run"
            sidecar = binary.with_name(binary.name + SUFFIX)
            original_binary, original_sidecar = b"not executed by this control", b"{invalid JSON\n"
            binary.write_bytes(original_binary)
            sidecar.write_bytes(original_sidecar)
            result = self.cli(["--out", str(out), "--observer", str(binary), "--cases", "1"],
                               mock_dependency_discovery=True)
            self.assertEqual(2, result.returncode, (result.stdout, result.stderr))
            diagnostic = json.loads(result.stderr)
            self.assertEqual("infrastructure", diagnostic["status"])
            self.assertIn("Y7_OBSERVER_RECEIPT", diagnostic["error"])
            self.assertEqual(original_binary, binary.read_bytes())
            self.assertEqual(original_sidecar, sidecar.read_bytes())
            self.assertFalse((out / "summary.json").exists())
            self.assertFalse((out / "result.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
