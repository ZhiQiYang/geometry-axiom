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

    def test_h4_replacement_predicate_matches_the_y3_policy_table(self):
        decide = getattr(runner, "replacement_retires_cancel", None)
        self.assertTrue(callable(decide), "H4_Y7_REPLACEMENT_CONTRACT_REQUIRED")
        families = ("r02", "engineering", "pf6", "r03")
        for previous in families:
            for incoming in families:
                for accepted in (False, True):
                    expected = bool(accepted and previous in ("r02", "engineering")
                                    and incoming in ("r02", "engineering"))
                    with self.subTest(previous=previous, incoming=incoming, accepted=accepted):
                        self.assertEqual(expected, decide(previous, incoming_family=incoming,
                                                          accepted=accepted),
                                         "H4_Y7_EXACT_SOFT_REPLACEMENT_POLICY")

    def h4_judge_case(self, *, owner="r02", incoming="engineering", reject=False,
                      cancel_retired=False):
        """Control the judge's replies; these are not searched/native cases."""
        case = runner.make_case(7101, 67)
        case["family"] = owner
        case["plan"] = [
            {"op": "preview", "family": owner, "slot": "owner"},
            {"op": "preview", "family": incoming, "slot": "later", "allow_rejection": True},
            {"op": "cancel", "slot": "owner", "reachable": True},
            {"op": "cancel", "slot": "later", "reachable": False, "optional": True},
        ]

        class ControlledBridge:
            def __init__(self, executable, directory, **limits):
                self.directory = Path(directory)
                self.receipts = []
                self.token = 0
                self.active = None

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def command(self, command):
                if command == "engineering-read":
                    return {"ok": True, "revision": "7"}
                if command == "y7-capture":
                    return {"ok": True, "revision": "7", "undo_count": 0}
                if command == "y7-compare":
                    return dict(ok=True, **{name: True for name in (
                        "world_equal", "history_equal", "revision_equal",
                        "identity_session_equal", "identity_pending_equal")})
                if command == "y7-history":
                    return {"ok": True, "pending": self.active is not None,
                            "preview": {"ready": self.active is not None, "valid": True,
                                        "token": self.active},
                            "identity_session": {"pending_count": "0"}}
                if "-cancel " in command:
                    requested = int(command.split()[1])
                    cancelled = requested == self.active or bool(cancel_retired and requested == 1)
                    if cancelled:
                        self.active = None
                    return {"ok": True, "cancelled": cancelled}
                raise AssertionError("Unexpected judge-control command: " + command)

            def packet(self, command, value):
                if command == "pf6-suggest":
                    return {"ok": True, "valid": True, "revision": "7", "setKey": "control",
                            "generation": 1, "entries": [{"key": "only", "selectable": True,
                                                         "valid": True}]}
                if command in ("panel-fill-preview", "engineering-preview", "pf6-select"):
                    if reject and self.token:
                        return {"ok": False, "code": "PENDING"}
                    self.token += 1
                    self.active = self.token
                    return {"ok": True, "preview": {"valid": True, "token": self.token}}
                raise AssertionError("Unexpected judge-control packet: " + command)

        with tempfile.TemporaryDirectory() as directory, \
                patch.object(runner, "Bridge", ControlledBridge), \
                patch.object(runner, "prepare", return_value=None):
            result = runner.evaluate_case("not-executed", case, directory)
        self.assertNotIn(result["status"], ("infrastructure", "invalid_plan"), result.get("error"))
        return result

    def test_h4_successful_soft_replacement_retires_only_the_old_cancel(self):
        result = self.h4_judge_case()
        self.assertEqual("pass", result["status"],
                         "H4_Y7_LEGAL_SOFT_REPLACEMENT_ACCEPTED: " + repr(result["failures"]))
        self.assertEqual(1, result["counts"].get("Y7_SOFT_REPLACEMENT_RETIRES_OLD_CANCEL", 0),
                         "H4_Y7_REPLACED_CANCEL_IS_EXPLICITLY_JUDGED")
        self.assertEqual(1, result["counts"].get("Y7_SOFT_REPLACEMENT_ZERO_WRITE", 0),
                         "H4_Y7_REPLACEMENT_ZERO_WRITE_IS_REQUIRED")

    def test_h4_rejected_preview_keeps_original_cancel_obligation(self):
        result = self.h4_judge_case(reject=True)
        self.assertEqual("pass", result["status"], result["failures"])
        self.assertEqual(1, result["counts"].get("Y7_OWNER_CANCEL_REACHABLE", 0),
                         "H4_Y7_REJECTED_PREVIEW_PRESERVES_ORIGINAL_CANCEL")
        self.assertEqual(0, result["counts"].get("Y7_SOFT_REPLACEMENT_RETIRES_OLD_CANCEL", 0),
                         "H4_Y7_REJECTED_PREVIEW_IS_NOT_REPLACEMENT")

    def test_h4_accepting_exclusive_over_soft_is_not_misclassified_as_legal_replacement(self):
        result = self.h4_judge_case(incoming="pf6")
        self.assertIn("Y7_SOFT_REPLACEMENT_POLICY", [f["code"] for f in result["failures"]],
                      "H4_Y7_FORBIDDEN_REPLACEMENT_REMAINS_RED")

    def test_h4_exclusive_owner_obligation_survives_a_faulty_peer_acceptance(self):
        result = self.h4_judge_case(owner="pf6")
        self.assertIn("Y7_OWNER_CANCEL_REACHABLE", [f["code"] for f in result["failures"]],
                      "H4_Y7_EXCLUSIVE_CANCEL_OBLIGATION_IS_NOT_DERIVED_FROM_SLOT")

    def test_h4_retired_soft_token_cannot_cancel_its_replacement(self):
        result = self.h4_judge_case(cancel_retired=True)
        self.assertIn("Y7_SOFT_REPLACEMENT_RETIRES_OLD_CANCEL", [f["code"] for f in result["failures"]],
                      "H4_Y7_RETIRED_TOKEN_CANNOT_CANCEL_REPLACEMENT")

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
