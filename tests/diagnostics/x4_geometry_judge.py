#!/usr/bin/env python3
"""D10a's real CLI judge and the X4 geometry-withdrawal honesty contracts."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
IDENT = "X4-D10A-FLOOR-TO-CEIL"
MARKER = "X4_D10A_ODD_GAP_ENDPOINTS"
SOURCE = "geometry-core/kernel/grid.c"
SCENE = "_edge_grid_panel_odd_gap.scene"
JUDGE = "X4GeometryEndpointContracts.test_d10a_odd_gap_endpoints"
ARTIFACT_ROOT = None


def load(relative, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


scene_judge = load("tests/run_tests.py", "x4_geometry_run_tests")
binaries = load("tests/binaries.py", "x4_geometry_binaries")


def assert_endpoint_verdict(case, verdict, spec):
    # Only run_one's exact missing-endpoint verdict may reach the named assertion.
    # INFRA, rejection, wrong lengths and other failures remain unittest errors,
    # even when their text contains MARKER. Never relabel them as a geometry kill.
    endpoint_failures = {"FAIL 輸出缺少「" + line + "」" for line in spec["contains"]}
    if verdict != "ok" and verdict not in endpoint_failures:
        raise RuntimeError("X4_GEOMETRY_NON_ENDPOINT_FAILURE: " + str(verdict))
    case.assertEqual(verdict, "ok", MARKER)


class X4GeometryEndpointContracts(unittest.TestCase):
    def test_d10a_odd_gap_endpoints(self):
        exe = os.environ.get("GEOMETRY_TEST_CORE")
        if not exe:
            raise RuntimeError("X4_GEOMETRY_CORE_REQUIRED")
        binaries.require_fresh("core", exe)
        specs = [row for row in scene_judge.TESTS if row["scene"] == SCENE]
        if len(specs) != 1 or specs[0]["expect"] != "accept":
            raise RuntimeError("X4_GEOMETRY_REGISTERED_ACCEPT_SCENE_REQUIRED")
        spec = specs[0]
        # D10a: a=0, P=400, g=21; k>=0 and a+(k+1)*(P+g)<3600.
        centers = [k * (400 + 21) + 400 + 21 // 2
                   for k in range(3600 // (400 + 21)) if (k + 1) * (400 + 21) < 3600]
        expected = [f"參考線 {i + 1}：({x}, 0) -> ({x}, 3000)" for i, x in enumerate(centers)]
        if spec.get("contains") != expected or spec.get("lengths") != []:
            raise RuntimeError("X4_GEOMETRY_REGISTERED_ENDPOINT_ORACLE_CHANGED")
        repo_svg = ROOT / "current_geometry.svg"
        svg_before = repo_svg.read_bytes() if repo_svg.exists() else None
        execute = subprocess.run

        def observe(command, **kwargs):
            kwargs.setdefault("cwd", working)
            # The core's default SVG path is beside __FILE__, not its cwd.
            # Keep the existing run_one judge and explicitly isolate this output.
            command = [*command, "--out", str(Path(working) / "current_geometry.svg")]
            result = execute(command, **kwargs)
            print("X4_GEOMETRY_EXECUTION " + json.dumps({"command": command,
                  "cwd": str(kwargs["cwd"]), "exit": result.returncode}, ensure_ascii=False), flush=True)
            print(result.stdout, end="", flush=True)
            print(result.stderr, end="", file=sys.stderr, flush=True)
            return result

        with tempfile.TemporaryDirectory(prefix="x4-geometry-cli-") as working, \
                patch.object(scene_judge.subprocess, "run", side_effect=observe):
            verdict = scene_judge.run_one(str(exe), spec)
        svg_after = repo_svg.read_bytes() if repo_svg.exists() else None
        self.assertEqual(svg_after, svg_before, "X4_GEOMETRY_REPO_SVG_UNCHANGED")
        print("X4_GEOMETRY_REPO_SVG_UNCHANGED " + json.dumps({"exists": svg_after is not None,
              "sha256": hashlib.sha256(svg_after).hexdigest() if svg_after is not None else None}), flush=True)
        print("X4_GEOMETRY_VERDICT " + verdict, flush=True)
        assert_endpoint_verdict(self, verdict, spec)


class X4GeometryWithdrawalSelfTest(unittest.TestCase):
    def tool(self):
        module = load("tests/diagnostics/x4_axiom_withdrawals.py", "x4_geometry_withdrawals")
        rows = [row for row in module.CASES if row[0] == IDENT]
        self.assertEqual(len(rows), 1, "X4_GEOMETRY_WITHDRAWAL_REGISTERED")
        self.assertEqual(rows[0][1], SOURCE, "X4_GEOMETRY_MUTATES_REAL_KERNEL")
        self.assertEqual(rows[0][4:], (JUDGE, MARKER), "X4_GEOMETRY_USES_ENDPOINT_JUDGE")
        return module

    def exercise(self, replacement=None):
        module = self.tool()
        if replacement is not None:
            module.CASES = [(row[0], row[1], row[2], replacement, *row[4:])
                            if row[0] == IDENT else row for row in module.CASES]
        original = (ROOT / SOURCE).read_bytes()
        with tempfile.TemporaryDirectory(prefix="x4-geometry-selftest-") as folder:
            out = Path(folder) / "out"
            with patch.object(sys, "argv", ["x4_axiom_withdrawals.py", "--out", str(out), "--only", IDENT]):
                with contextlib.redirect_stdout(io.StringIO()):
                    code = module.main()
            data = json.loads((out / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(len(data["results"]), 1, "X4_GEOMETRY_ONE_WITHDRAWAL")
            logs = {path.name: path.read_text(encoding="utf-8") for path in out.glob("*.log")}
            if ARTIFACT_ROOT is not None:
                shutil.copytree(out, ARTIFACT_ROOT / ("compiler-error" if replacement is not None else "geometry"))
        self.assertEqual((ROOT / SOURCE).read_bytes(), original, "X4_GEOMETRY_REPO_BYTES_UNCHANGED")
        self.assertIs(data["source_unchanged"], True, "X4_GEOMETRY_SOURCE_CLOSURE_UNCHANGED")
        return code, data, logs

    def test_floor_to_ceil_rebuilds_and_kills_only_the_endpoint_assertion(self):
        code, data, logs = self.exercise()
        row = data["results"][0]
        self.assertEqual(code, 0, "X4_GEOMETRY_REAL_WITHDRAWAL_SUCCEEDS")
        self.assertEqual(row["exits"], [0, 1, 0], "X4_GEOMETRY_REAL_ZERO_ONE_ZERO")
        self.assertIs(row["killed"], True, "X4_GEOMETRY_REAL_WITHDRAWAL_IS_KILLED")
        self.assertEqual(row["source_sha256"][0], row["source_sha256"][2], "X4_GEOMETRY_RESTORES_EXACT_BYTES")
        self.assertNotEqual(row["source_sha256"][0], row["source_sha256"][1], "X4_GEOMETRY_REAL_SOURCE_CHANGE")
        for phase in row["phases"]:
            self.assertEqual(phase["build"]["state"], "built", "X4_GEOMETRY_EVERY_PHASE_REBUILDS")
            self.assertEqual(phase["build"]["exit"], 0, "X4_GEOMETRY_EVERY_PHASE_COMPILES")
            self.assertRegex(phase["build"]["binary_sha256"], r"^[0-9a-f]{64}$", "X4_GEOMETRY_BINARY_BYTES_RECORDED")
        failures = row["phases"][1]["receipt"]["failures"]
        self.assertEqual(failures, [{"id": "x4_geometry_judge." + JUDGE,
                         "exceptionType": "builtins.AssertionError", "assertionMsg": MARKER}],
                         "X4_GEOMETRY_EXACTLY_ONE_NAMED_ENDPOINT_FAILURE")
        self.assertIn("參考線 1：(410, 0) -> (410, 3000)", logs[IDENT + "-before.log"])
        self.assertIn("參考線 1：(411, 0) -> (411, 3000)", logs[IDENT + "-withdrawn.log"])
        self.assertIn("參考線 1：(410, 0) -> (410, 3000)", logs[IDENT + "-restored.log"])

    def test_compiler_error_carrying_marker_is_not_a_kill(self):
        code, data, logs = self.exercise("#error " + MARKER + "\n{ return 0; }")
        row = data["results"][0]
        self.assertEqual(row["exits"], [0, 2, 0], "X4_GEOMETRY_COMPILER_ERROR_PRECONDITION")
        self.assertIsNone(row["phases"][1]["receipt"], "X4_GEOMETRY_COMPILER_ERROR_HAS_NO_TEST_RECEIPT")
        self.assertIn(MARKER, logs[IDENT + "-withdrawn-build.log"], "X4_GEOMETRY_COMPILER_MARKER_PRECONDITION")
        self.assertFalse(row["killed"], "X4_GEOMETRY_REJECTS_COMPILER_ERROR")
        self.assertNotEqual(code, 0, "X4_GEOMETRY_REJECTS_COMPILER_ERROR")

    def test_run_one_infrastructure_and_other_failures_cannot_be_named_kills(self):
        module = self.tool()
        # Run the real structured runner and judge; replace only run_one's return
        # in that child process. These are adversarial probes, not geometry evidence.
        for index, verdict in enumerate(("INFRA missing fixture: " + MARKER,
                        "INFRA abnormal executable exit -11: " + MARKER,
                        "FAIL 應接受但拒絕: " + MARKER,
                        "FAIL 長度不符: " + MARKER)):
            with self.subTest(verdict=verdict), tempfile.TemporaryDirectory(prefix="x4-geometry-spoof-") as folder:
                injected = "\nmodule.scene_judge.run_one = lambda *args, **kwargs: " + repr(verdict)
                anchor = "spec.loader.exec_module(module)"
                self.assertEqual(module.RUNNER.count(anchor), 1, "X4_GEOMETRY_RUNNER_INJECTION_ANCHOR")
                runner = Path(folder) / "probe.py"
                runner.write_text(module.RUNNER.replace(anchor, anchor + injected, 1), encoding="utf-8")
                command = [sys.executable, "-B", str(runner), str(ROOT), JUDGE,
                           "tests/diagnostics/x4_geometry_judge.py"]
                result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=90)
                if ARTIFACT_ROOT is not None:
                    raw = json.dumps({"command": command, "exit": result.returncode}, ensure_ascii=False) + "\n"
                    (ARTIFACT_ROOT / f"run-one-probe-{index + 1}.log").write_text(
                        raw + result.stdout + result.stderr, encoding="utf-8")
                receipts = [json.loads(line[len(module.RESULT_PREFIX):]) for line in result.stdout.splitlines()
                            if line.startswith(module.RESULT_PREFIX)]
                self.assertEqual(len(receipts), 1, "X4_GEOMETRY_INFRA_RECEIPT_REQUIRED")
                receipt = receipts[0]
                self.assertEqual(result.returncode, 2, "X4_GEOMETRY_INFRA_IS_ERROR_NOT_ASSERTION")
                self.assertEqual(receipt["failures"], [], "X4_GEOMETRY_INFRA_HAS_NO_ASSERTION")
                self.assertEqual([item["exceptionType"] for item in receipt["errors"]], ["builtins.RuntimeError"],
                                 "X4_GEOMETRY_INFRA_TYPED_ERROR")
                self.assertIn(verdict, result.stderr, "X4_GEOMETRY_INFRA_MARKER_PRECONDITION")
                execution = {"exit": result.returncode, "timeout": False, "receipt": receipt}
                self.assertFalse(module.check_run(execution, JUDGE, MARKER, red=True),
                                 "X4_GEOMETRY_REJECTS_RUN_ONE_INFRA_AND_UNRELATED_FAILURE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
