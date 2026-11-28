"""H2-S1: one scoped World allocation per subgrid, with unchanged transactions.

Baseline characterization passes; the snapshot and scoped candidate reuse
budgets are red. Build/timeout/crash failures are not accepted as mutation kills.
Y4 allocation counters describe zero-initialization requests, not physical
memory traffic or page faults; fresh calloc is characterized without a budget.
"""
from __future__ import annotations

import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "tests/subgrid_snapshot_harness.c"
PRODUCT = ROOT / "geometry-core/subgrid_commands.inc"


def stack_limit(size):
    def limit():
        import resource
        _, hard = resource.getrlimit(resource.RLIMIT_STACK)
        resource.setrlimit(resource.RLIMIT_STACK, (size, hard))
    return limit


def run_case(exe, case, stack=8 * 1024 * 1024):
    options = {"preexec_fn": stack_limit(stack)} if os.name == "posix" else {}
    result = subprocess.run([str(exe), case], capture_output=True, text=True, encoding="utf-8",
                            timeout=30, **options)
    if result.returncode not in (0, 1) or (result.returncode == 1 and "ASSERT:H2_" not in result.stderr):
        raise RuntimeError("H2 execution failure is not an assertion: " + repr(result))
    return result


class Build:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.compiler = shutil.which(os.environ.get("CC", "cl" if os.name == "nt" else "cc"))
        if not self.compiler:
            raise RuntimeError("H2 requires a C compiler; no verdict")
        self.records = []

    def compile(self, label, root=ROOT, extra=()):
        exe = self.directory / (label + (".exe" if os.name == "nt" else ""))
        source = Path(root) / "tests/subgrid_snapshot_harness.c"
        if os.name == "nt":
            command = [self.compiler, "/nologo", "/utf-8", "/std:c11", "/O2", "/U_WIN32", *extra,
                       str(source), "/Fo" + str(self.directory / (label + ".obj")), "/Fe" + str(exe),
                       "/link", "/STACK:8388608"]
        else:
            command = [self.compiler, "-std=c11", "-O2", "-U_WIN32", *extra, str(source), "-lm", "-o", str(exe)]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.records.append({"label": label, "command": command, "exit": result.returncode,
                             "stdout": result.stdout, "stderr": result.stderr})
        if result.returncode:
            raise RuntimeError("H2 compile failure is not an assertion: " + result.stdout + result.stderr)
        self.records[-1]["binary_sha256"] = hashlib.sha256(exe.read_bytes()).hexdigest()
        return exe


def copy_product_closure(destination, root=ROOT):
    """Keep quoted includes and their exact bytes; never edit repository source."""
    root = Path(root).resolve()
    pending, seen = [root / "tests/subgrid_snapshot_harness.c"], set()
    while pending:
        source = pending.pop().resolve()
        if source in seen:
            continue
        relative = source.relative_to(root)
        seen.add(source)
        target = Path(destination) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        data = source.read_bytes()
        target.write_bytes(data)
        for include in re.findall(rb'^\s*#\s*include\s*"([^"]+)"', data, re.M):
            child = (source.parent / include.decode("utf-8")).resolve()
            if child.is_file():
                child.relative_to(root)
                pending.append(child)
    return sorted(str(path.relative_to(root)) for path in seen)


def withdrawals():
    """Named product withdrawals. Only assertion exit 1 is a killed control."""
    controls = [
        ("restore_trial_slot", "rollback", "H2_ROLLBACK_WORLD_BYTES",
         b"    if(index<WORLD_MAX_GRIDS)\n"
         b"        memcpy(&backup->wood.grid_applications.items[index],&world->wood.grid_applications.items[index],sizeof candidate);\n",
         b""),
        ("restore_trial_count", "rollback", "H2_NEW_ROLLBACK_UNUSED_SLOT_BYTES",
         b"    backup->wood.grid_applications.count=world->wood.grid_applications.count;\n", b""),
        ("restore_world_on_failure", "rollback", "H2_ROLLBACK_WORLD_BYTES",
         b"        *world=*backup;\n", b""),
        ("capture_rejected_trial", "rejections", "H2_INVALID_TRIAL_NOT_OLD_DEFINITION",
         b"    reference_capture_trial(backup);\n", b""),
    ]
    source = PRODUCT.read_bytes()
    results = []
    with tempfile.TemporaryDirectory(prefix="geometry-h2-withdrawals-") as directory:
        directory = Path(directory)
        copied = copy_product_closure(directory / "source")
        path = directory / "source" / PRODUCT.relative_to(ROOT)
        build = Build(directory)
        for name, case, marker, before, after in controls:
            if source.count(before) != 1:
                raise AssertionError("H2 withdrawal target changed: " + name)
            row = {"name": name, "case": case, "marker": marker, "phases": []}
            for phase, body in (("baseline", source), ("withdrawn", source.replace(before, after, 1)),
                                ("restored", source)):
                path.write_bytes(body)
                exe = build.compile(name + "-" + phase, root=directory / "source")
                run = run_case(exe, case)
                expected = int(phase == "withdrawn")
                if run.returncode != expected or (expected and "ASSERT:" + marker + "\n" not in run.stderr):
                    raise AssertionError("H2 withdrawal did not fail the named assertion: " + name + " " + repr(run))
                row["phases"].append({"phase": phase, "source_sha256": hashlib.sha256(body).hexdigest(),
                                      "exit": run.returncode, "stdout": run.stdout, "stderr": run.stderr,
                                      "build": build.records[-1]})
                print("H2_WITHDRAW " + name + " " + phase + " exit=" + str(run.returncode),
                      file=sys.stderr, flush=True)
            results.append(row)
    print(json.dumps({"schema": "h2-subgrid-withdrawals/1", "copied_files": copied, "results": results},
                     ensure_ascii=False, indent=2))


def candidate_withdrawals():
    """Y4 safety controls; app_candidate.c copies are probes, not P changes."""
    controls = [
        ("candidate_metadata_reset", "geometry-app/native/world_candidate.inc", "candidate-reuse", "H2_CANDIDATE_POOL_METADATA_RESET",
         b"    memset((unsigned char*)candidate+worlds,0,sizeof *candidate-worlds);\n", b""),
        ("candidate_before_complete_copy", "geometry-app/native/app_candidate.c", "candidate-reuse", "H2_CANDIDATE_POOL_BEFORE_BYTES",
         b"    memcpy(before,live,size);memcpy(after,live,size);\n", b"    memcpy(after,live,size);\n"),
        ("candidate_after_complete_copy", "geometry-app/native/app_candidate.c", "candidate-reuse", "H2_CANDIDATE_POOL_AFTER_BYTES",
         b"    memcpy(before,live,size);memcpy(after,live,size);\n", b"    memcpy(before,live,size);\n"),
        ("subgrid_candidate_pool_enable", "geometry-core/subgrid_commands.inc", "subgrid-pool", "H2_SUBGRID_POOL_WARM_NO_FRESH_CANDIDATE",
         b"    g_app_world_candidate_pool_enabled=true;\n", b""),
        ("subgrid_candidate_pool_restore", "geometry-core/subgrid_commands.inc", "subgrid-pool", "H2_SUBGRID_POOL_FLAG_RESTORED",
         b"    g_app_world_candidate_pool_enabled=candidate_pool_enabled;\n", b""),
    ]
    results = []
    with tempfile.TemporaryDirectory(prefix="geometry-h2-candidate-withdrawals-") as directory:
        directory = Path(directory)
        copied = copy_product_closure(directory / "source")
        build = Build(directory)
        for name, relative, case, marker, before, after in controls:
            source = (ROOT / relative).read_bytes()
            if source.count(before) != 1:
                raise AssertionError("H2 candidate withdrawal target changed: " + name)
            path = directory / "source" / relative
            row = {"name": name, "path": relative, "case": case, "marker": marker, "phases": []}
            for phase, body in (("baseline", source), ("withdrawn", source.replace(before, after, 1)),
                                ("restored", source)):
                path.write_bytes(body)
                exe = build.compile(name + "-" + phase, root=directory / "source")
                run = run_case(exe, case)
                expected = int(phase == "withdrawn")
                if run.returncode != expected or (expected and "ASSERT:" + marker + "\n" not in run.stderr):
                    raise AssertionError("H2 candidate withdrawal did not fail the named assertion: " + name + " " + repr(run))
                row["phases"].append({"phase": phase, "source_sha256": hashlib.sha256(body).hexdigest(),
                                      "exit": run.returncode, "stdout": run.stdout, "stderr": run.stderr,
                                      "build": build.records[-1]})
                print("H2_CANDIDATE_WITHDRAW " + name + " " + phase + " exit=" + str(run.returncode),
                      file=sys.stderr, flush=True)
            results.append(row)
    print(json.dumps({"schema": "h2-candidate-withdrawals/1", "copied_files": copied, "results": results},
                     ensure_ascii=False, indent=2))


class SubgridSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="geometry-h2-subgrid-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.exe = Build(cls.temp.name).compile("subgrid-snapshot")
        calibration = run_case(cls.exe, "calibration")
        if calibration.returncode:
            raise RuntimeError("H2 meter is not calibrated: " + calibration.stderr)
        print(calibration.stdout, end="", flush=True)

    def check(self, mode):
        result = run_case(self.exe, mode)
        print(result.stdout, end="", flush=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_create_uses_one_world_allocation(self):
        self.check("cost-create")

    def test_redeclare_uses_one_world_allocation(self):
        self.check("cost-redeclare")

    def test_warm_redeclare_reuses_its_snapshot(self):
        self.check("cost-warm")

    def test_cold_oom_preserves_complete_world_history_and_retry(self):
        for mode in ("oom-create", "oom-redeclare"):
            with self.subTest(mode=mode):
                self.check(mode)

    def test_nested_owners_are_isolated_on_inner_oom(self):
        self.check("oom-nested")

    def test_full_validation_failure_restores_before_bytes(self):
        self.check("rollback")

    def test_rejected_trial_does_not_masquerade_as_old_definition(self):
        self.check("rejections")

    def test_fresh_candidate_exact_bytes_and_empty_metadata(self):
        self.check("candidate-fresh")

    def test_reused_candidate_clears_poisoned_metadata_and_worlds(self):
        self.check("candidate-reuse")

    def test_candidate_allocation_failures_preserve_live_history_and_retry(self):
        self.check("candidate-oom")

    def test_subgrid_scoped_candidate_pool_cold_warm_and_snapshot_clear(self):
        self.check("subgrid-pool")

    def test_subgrid_scoped_candidate_pool_full_failure_restores_flag_and_bytes(self):
        self.check("subgrid-pool-failure")

    def test_subgrid_scoped_candidate_pool_oom_and_early_refusals_restore_flag(self):
        self.check("subgrid-pool-oom")

    def test_subgrid_scoped_candidate_pool_keeps_live_outer_and_exact_after_owner(self):
        self.check("subgrid-pool-owner")

    def test_public_preview_cancel_confirm_history_and_group_at_8mib(self):
        low = run_case(self.exe, "public")
        high = run_case(self.exe, "public", 16 * 1024 * 1024)
        print(low.stdout, end="", flush=True)
        self.assertEqual(low.returncode, 0, low.stderr)
        self.assertEqual((low.returncode, low.stdout, low.stderr),
                         (high.returncode, high.stdout, high.stderr), "H2_STACK_OUTPUT_BYTES")


if __name__ == "__main__":
    if sys.argv[1:] == ["--withdrawals"]:
        withdrawals()
    elif sys.argv[1:] == ["--candidate-withdrawals"]:
        candidate_withdrawals()
    else:
        unittest.main(verbosity=2)
