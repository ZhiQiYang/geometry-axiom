"""Temporary PR #531 census diagnostic; no native suite is executed."""
from __future__ import annotations
import argparse
import ast
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
import importlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

p = argparse.ArgumentParser()
p.add_argument("--root", type=Path, required=True)
p.add_argument("--patched-runner", type=Path, required=True)
p.add_argument("--out", type=Path, required=True)
args = p.parse_args()
root, out = args.root.resolve(), args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
target = root / "tests/test_unittest_runner.py"
original = target.read_bytes()
patched = args.patched_runner.read_bytes()
sys.path.insert(0, str(root / "tests"))
import test_unittest_runner as checks

NAME = "py:test_boundary_pair_host"
METHOD = "test_partition_covers_actual_suite_registry_once"
MARKER = "R17_COMPLETE_EXPECTED_REGISTRY"
source = ast.parse((root / "tests/test_boundary_pair_host.py").read_text(encoding="utf-8"))
declared = [n.name for c in source.body if isinstance(c, ast.ClassDef)
            for n in c.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
assert len(declared) == 20
assert "test_H02b_dsl_route_settles_host_built_pair_by_token" in declared
rows = []

def run(label, expected_exit):
    stream = io.StringIO()
    with redirect_stdout(stream), redirect_stderr(stream):
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
            unittest.TestSuite([checks.NativeShardCoverage(METHOD)]))
    raw = stream.getvalue()
    path = out / (label + ".raw.txt")
    path.write_text(raw, encoding="utf-8")
    failures = [detail for _, detail in result.failures]
    actual_exit = int(not result.wasSuccessful())
    row = {"phase": label, "testsRun": result.testsRun,
           "failures": len(failures), "errors": len(result.errors),
           "skipped": len(result.skipped), "expected_exit": expected_exit,
           "actual_exit": actual_exit, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    rows.append(row)
    (out / "proof.json").write_text(json.dumps({
        "acceptance": False, "head": "47addb859c7604d8b8a741ad44ac2ce4b7662401",
        "original_runner_sha256": hashlib.sha256(original).hexdigest(),
        "patched_runner_sha256": hashlib.sha256(patched).hexdigest(),
        "declared_host_test_count": len(declared),
        "added_test": "test_H02b_dsl_route_settles_host_built_pair_by_token",
        "marker": MARKER, "rows": rows,
        "native_binaries_executed": False,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert result.testsRun == 1 and not result.errors and not result.skipped, raw
    assert actual_exit == expected_exit and len(failures) == expected_exit, raw
    if expected_exit:
        assert MARKER in failures[0], raw
    print(label + ": exit=" + str(actual_exit) + "; testsRun=1; errors=0; skipped=0", flush=True)

expected, error = checks.run_all.load_expected()
assert not error
assert expected["suites"][NAME] == {"mode": "count", "count": 20, "unit": "test"}
run("original-count20-red", 1)

target.write_bytes(patched)
importlib.invalidate_caches()
checks = importlib.reload(checks)
run("patched-count20-green", 0)
real_expected = checks.run_all.load_expected
for count in (19, 21):
    injected = []
    def altered_expected(*a, **kw):
        data, error = real_expected(*a, **kw)
        assert not error
        data = deepcopy(data)
        assert data["suites"][NAME]["count"] == 20
        data["suites"][NAME]["count"] = count
        injected.append(True)
        return data, error
    with mock.patch.object(checks.run_all, "load_expected", new=altered_expected):
        run("withdrawn-count" + str(count) + "-red", 1)
    assert injected == [True], injected
    run("restored-count20-after" + str(count) + "-green", 0)
assert target.read_bytes() == patched
print("PR531_CURRENT_CENSUS_EXACT_20: original 1 -> patched 0; 19/21 reject; restore 0", flush=True)
