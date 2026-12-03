"""L6 readiness negative controls; never synthesizes acceptance receipts."""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".github/scripts/ci_preflight.py"


def imported(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def job(text, name):
    return imported(ROOT / ".github/scripts/test_evidence_workflow.py", "l6_workflow_test").job(text, name)


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT.is_file(), "L6_PREFLIGHT_INSTALLED")
        self.p = imported(SCRIPT, "l6_preflight_test")
        self.temp = tempfile.TemporaryDirectory(prefix="l6-readiness-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for path in ("tests/suites.d", "geometry-web/cdp_sections.d"):
            (self.root / path).mkdir(parents=True)

    def write(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value) + "\n", encoding="utf-8")
        return path

    def ready(self):
        return [self.p.row(name, "ready") for name in self.p.NAMES]

    def test_01_all_pending_ids_and_legacy_cost(self):
        for name in ("alpha", "bravo"):
            self.write("tests/suites.d/" + name + ".json", {"name": name, "expected": {"mode": "pending-ci-census"}})
        self.write("geometry-web/cdp_sections.d/a.json", {"id": "P900", "execution": {"kind": "module"}, "cost": None})
        self.write("geometry-web/cdp_sections.d/b.json", {"id": "P901", "execution": {"kind": "driver"}, "cost": None})
        self.write("geometry-web/cdp_sections.d/c.json", {"id": "P1", "execution": {"kind": "legacy"}, "cost": None})
        hints = self.p.declared_pending(self.root)
        self.assertEqual(hints, {"native": ["alpha", "bravo"], "canvas": ["P900", "P901"], "errors": []}, "L6_ALL_DECLARED_PENDING_IDS")

    def test_02_same_size_same_mtime_reads_changed_bytes(self):
        path = self.write("tests/suites.d/a.json", {"name": "alpha", "expected": {"mode": "pending-ci-census"}})
        before, info = self.p.declared_pending(self.root), path.stat()
        path.write_bytes(path.read_bytes().replace(b"alpha", b"bravo"))
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
        after = self.p.declared_pending(self.root)
        self.assertEqual(path.stat().st_size, info.st_size)
        self.assertEqual(before["native"], ["alpha"])
        self.assertEqual(after["native"], ["bravo"], "L6_DECLARATIONS_CONTENT_CHANGED")

    def test_03_invalid_json_duplicate_key_and_symlink_unknown(self):
        path = self.root / "tests/suites.d/a.json"
        for value in ('{', '{"name":"a","name":"b"}'):
            path.write_text(value, encoding="utf-8")
            self.assertTrue(self.p.declared_pending(self.root)["errors"], "L6_MALFORMED_DECLARATION_NOT_READY")
        path.unlink()
        path.symlink_to(self.root / "absent")
        self.assertTrue(self.p.declared_pending(self.root)["errors"], "L6_SYMLINK_DECLARATION_NOT_READY")

    def test_04_stale_hints_and_next_steps_preserve_formal_gates(self):
        rows = self.ready()
        rows[2] = self.p.row("mutation", "stale", ["M2"])
        rows[3] = self.p.row("architecture", "stale", message="no matching bundle")
        result = self.p.summarize(rows, {"native": ["py:new"], "canvas": ["P900"], "errors": []})
        self.assertTrue(result["blocked"], "L6_CONFIRMED_STALE_BLOCKS_FANOUT")
        self.assertFalse(result["acceptance"])
        self.assertTrue(result["original_gates_required"])
        report = self.p.render(result)
        for token in ("py:new", "P900", "M2", "Native suite measurement", "Canvas section measurement", "Mutation evidence", "Architecture evidence"):
            self.assertIn(token, report)

    def test_05_unknown_is_not_acceptance_or_a_false_block(self):
        result = self.p.summarize([self.p.row(name, "unknown", message="I/O") for name in self.p.NAMES], {})
        self.assertEqual(result["status"], "unconfirmed", "L6_UNKNOWN_IS_NOT_READY")
        self.assertFalse(result["blocked"])
        self.assertFalse(result["acceptance"])
        self.assertTrue(result["original_gates_required"])
        report = self.p.render(self.p.summarize([self.p.row("native", "unknown", message="<script>`\n")], {}))
        self.assertNotIn("<script>", report)

    def test_06_parallel_shared_deadline_and_raw_retention(self):
        commands = {"native": [sys.executable, "-c",
                               "import sys,time; sys.stdout.buffer.write(b'started\\n'); sys.stdout.buffer.flush(); time.sleep(3)"],
                    "canvas": [sys.executable, "-c", "print(" + repr(json.dumps(self.p.row("canvas", "ready"))) + ")"]}
        start = time.monotonic()
        result = {value["name"]: value for value in self.p.run_checks(self.root, self.root / "raw", commands, budget=.3)}
        self.assertLess(time.monotonic() - start, 2, "L6_SHARED_DEADLINE_NO_SERIAL_WAIT")
        self.assertEqual(result["native"]["state"], "unknown")
        self.assertEqual(result["canvas"]["state"], "ready")
        self.assertEqual((self.root / "raw/native.stdout").read_bytes(), b"started\n")
        self.assertTrue(json.loads((self.root / "raw/native.process.json").read_text())["timed_out"])

    def test_07_nonzero_and_malformed_worker_unknown(self):
        commands = {"native": [sys.executable, "-c", "raise SystemExit(2)"],
                    "canvas": [sys.executable, "-c", "print('{}')"]}
        result = self.p.run_checks(self.root, self.root / "raw", commands)
        self.assertEqual([x["state"] for x in result], ["unknown", "unknown"], "L6_WORKER_FAILURE_NOT_READY")

    def test_08_ready_is_only_a_hint(self):
        result = self.p.summarize(self.ready(), {})
        self.assertEqual(result["status"], "ready-for-formal-checks")
        self.assertFalse(result["acceptance"])
        self.assertTrue(result["original_gates_required"], "L6_FORMAL_GATES_REQUIRED")

    def test_09_actual_workflow_blocks_fanout_keeps_original_commands(self):
        text = (ROOT / ".github/workflows/integration-tests.yml").read_text(encoding="utf-8")
        readiness = job(text, "readiness")
        self.assertIn("ci_preflight.py --root .", readiness, "L6_PREFLIGHT_REQUIRED_JOB")
        for path in (".github/scripts/test_ci_preflight.py", "tests/diagnostics/l6_producer_walk_check.py",
                     "tests/diagnostics/l6_reader_trace_speed_check.py", "tests/diagnostics/ci_history_check.py",
                     "tests/diagnostics/l6_chrome_startup_check.cjs"):
            self.assertIn(path, readiness, "L6_NEW_SELFCHECKS_REQUIRED")
            self.assertNotIn(path, job(text, "evidence-store"), "L6_EXISTING_EVIDENCE_JOB_BUDGET_UNCHANGED")
        for name in ("native", "registry-contract"):
            self.assertIn("    needs: readiness\n", job(text, name), "L6_NO_PENDING_JOB_FANOUT")
        self.assertIn("needs: [path-scope, readiness]", job(text, "browser"), "L6_NO_PENDING_JOB_FANOUT")
        evidence = job(text, "evidence-store")
        self.assertNotRegex(evidence, r"(?m)^    (?:needs|if):")
        self.assertNotIn("continue-on-error", text)
        for command in ("python3 tests/run_all.py --build", "tests/registry_migrate.py check --self-test",
                        "tests/native_shard_receipts.py --input", ".github/scripts/canvas_evidence.py verify",
                        "tests/native_sharding_mutation_check.py --output", "run_archive_mutations.py --output",
                        "evidence_records.py check --root .", "evidence_architecture.py check --root ."):
            self.assertIn(command, text, "L6_ORIGINAL_GATES_RETAINED")
        for name in ("native-complete", "browser-canvas-complete"):
            self.assertIn("if: always()", job(text, name))
            self.assertIn("readiness, evidence-store", job(text, name))

    def test_10_plan_strict_exit_not_process_exit(self):
        for code, rerun, blocking, state in ((0, [], [], "ready"), (1, ["M1"], [], "stale"),
                                           (2, [], ["M2"], "invalid"), (1, [], [], "unknown")):
            with self.subTest(code=code, state=state):
                result = self.p.mutation_result({"integrity_ok": True, "strict_exit": code,
                                                 "rerun_ids": rerun, "blocking_ids": blocking})
                self.assertEqual(result["state"], state, "L6_PLAN_STRICT_EXIT_NOT_PROCESS_EXIT")
        for value in ({}, {"integrity_ok": True, "strict_exit": False, "rerun_ids": [], "blocking_ids": []}):
            self.assertEqual(self.p.mutation_result(value)["state"], "unknown")

    def test_11_missing_duplicate_or_bad_worker_never_ready(self):
        ready = self.ready()
        for rows in (ready[:-1], ready + [ready[0]], ready + [self.p.row("alien", "ready")],
                     [{**ready[0], "state": "magic"}, *ready[1:]]):
            self.assertEqual(self.p.summarize(rows, {})["status"], "unconfirmed", "L6_COMPLETE_WORKER_CENSUS")

    def test_12_declarations_are_supervised_workers(self):
        calls = []
        class Child:
            returncode = 0
            def __init__(self, argv, **kwargs):
                calls.append(argv)
                self.name = argv[-1]
            def communicate(self, timeout=None):
                return json.dumps({"name": self.name, "state": "ready", "ids": [], "message": ""}).encode(), b""
        with mock.patch.object(self.p.subprocess, "Popen", Child):
            self.p.run_checks(self.root, self.root / "default")
        self.assertEqual(sorted(x[-1] for x in calls), sorted(self.p.WORKERS), "L6_DECLARATIONS_USE_SUPERVISED_WORKER")
        result = self.p.run_checks(self.root, self.root / "slow", {"declarations": [sys.executable, "-c", "import time;time.sleep(3)"]}, budget=.3)
        summary = self.p.summarize_workers([*self.ready(), *result])
        self.assertEqual(summary["status"], "unconfirmed")
        self.assertFalse(summary["blocked"])

    def test_13_wrapped_io_and_git_error_are_unknown(self):
        reader = self.p.module(ROOT, "tests/native_registry.py")
        for underlying in (OSError("disk"), PermissionError("read"), subprocess.CalledProcessError(128, ["git", "show"])):
            try:
                raise ValueError("R386_NATIVE_FRAGMENT_READ") from underlying
            except ValueError as error:
                with mock.patch.object(self.p, "module", return_value=reader), mock.patch.object(reader, "load_registry", side_effect=error):
                    self.assertEqual(self.p.probe(ROOT, "native")["state"], "unknown", "L6_WRAPPED_IO_NOT_INVALID")
        with mock.patch.object(Path, "read_bytes", side_effect=OSError("read failed")):
            try:
                reader._read(Path("dummy.json"))
            except ValueError as error:
                self.assertTrue(self.p.unconfirmed_cause(error), "L6_REAL_READER_CAUSE_CHAIN")

    def test_14_canvas_prefix_does_not_prove_bad_evidence(self):
        path = self.root / "geometry-web/canvas_registry.js"
        for message in ("R386_ARCHIVE_READ: ENOENT underlying Python zip reader", "R386_CANVAS_RECEIPT_HASH"):
            path.write_text("module.exports={load(){throw Error(" + json.dumps(message) + ");}};\n", encoding="utf-8")
            self.assertEqual(self.p.probe(self.root, "canvas")["state"], "unknown", "L6_CANVAS_PREFIX_IS_NOT_EVIDENCE")
        path.write_text("module.exports={load(){return {drivers:[{id:'P901',cost:null}],extensions:[{id:'P902',cost:{}}]};}};\n", encoding="utf-8")
        self.assertEqual(self.p.probe(self.root, "canvas")["ids"], ["P901"])
        result = self.p.summarize([self.p.row("canvas", "unknown")], {"canvas": ["P900"]})
        self.assertTrue(result["blocked"])

    def test_15_actual_join_shell_rejects_upstream_nonsuccess(self):
        text = (ROOT / ".github/workflows/integration-tests.yml").read_text(encoding="utf-8")
        for name, variables in (("native-complete", ("READINESS_RESULT", "EVIDENCE_RESULT", "NATIVE_RESULT")),
                                ("browser-canvas-complete", ("READINESS_RESULT", "EVIDENCE_RESULT"))):
            value = job(text, name)
            match = re.search(r"      - name: Require readiness and evidence success\n(.*?)      - ", value, re.S)
            self.assertIsNotNone(match, "L6_JOIN_UPSTREAM_GUARD_PRESENT")
            body = match.group(1).split("        run: |\n", 1)[1]
            command = "\n".join(line[10:] for line in body.splitlines())
            env = {**os.environ, **{key: "success" for key in variables}}
            self.assertEqual(subprocess.run(["bash", "-e", "-c", command], env=env, capture_output=True).returncode, 0)
            for variable in variables:
                for state in ("failure", "cancelled", "skipped", ""):
                    with self.subTest(job=name, variable=variable, state=state):
                        code = subprocess.run(["bash", "-e", "-c", command], env={**env, variable: state}, capture_output=True).returncode
                        self.assertNotEqual(code, 0, "L6_JOIN_UPSTREAM_RESULT_MUST_SUCCEED")


if __name__ == "__main__":
    unittest.main()
