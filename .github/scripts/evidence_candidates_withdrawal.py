"""Run explicit Y5 guard withdrawals in isolated tool copies; never edit repo P.

Each manifest case supplies exact source edits and named test assertions.  The
driver records a separate 0/1/0 sequence and rejects syntax, import, fixture,
timeout, skipped-test, or unexpected-test errors as proof of a killed guard.
This is synthetic format/selection testing, never product mutation evidence.
"""
from __future__ import annotations

import argparse
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[2]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_tests(root, implementation, tests, folder, label):
    report = folder / (label + ".test-report.json")
    command = [sys.executable, "-B", ".github/scripts/test_evidence_candidates.py",
               "--implementation", str(implementation), "--report", str(report), *tests]
    start = time.monotonic()
    try:
        result = subprocess.run(command, cwd=root, capture_output=True, timeout=45)
        stdout, stderr, status, timed_out = result.stdout, result.stderr, result.returncode, False
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, status, timed_out = exc.stdout or b"", exc.stderr or b"", None, True
    (folder / (label + ".stdout.txt")).write_bytes(stdout)
    (folder / (label + ".stderr.txt")).write_bytes(stderr)
    record = {"command": command, "cwd": str(root), "exit_code": status,
              "elapsed_seconds": time.monotonic() - start, "timed_out": timed_out,
              "implementation_sha256": sha(implementation.read_bytes()),
              "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr)}
    write_json(folder / (label + ".command.json"), record)
    if report.is_file():
        record["test_report"] = json.loads(report.read_bytes())
    return record


def complete_run(record, expected_tests):
    report = record.get("test_report", {})
    return (not record["timed_out"] and report.get("tests_run") == len(expected_tests)
            and report.get("errors") == [] and report.get("skipped") == [])


def is_green(record, tests):
    report = record.get("test_report", {})
    return complete_run(record, tests) and record["exit_code"] == 0 and report.get("failures") == []


def is_named_red(record, tests, markers):
    report = record.get("test_report", {})
    failures = report.get("failures", [])
    if not complete_run(record, tests) or record["exit_code"] != 1 or not failures:
        return False
    if any(not any(row["test"].startswith("__main__." + name) for name in tests) for row in failures):
        return False
    return all(any(marker in row["traceback"] for row in failures) for marker in markers)


def changed_source(source, case):
    changed = source
    for edit in case["edits"]:
        old, new, count = edit["old"], edit["new"], edit.get("count", 1)
        if not old or changed.count(old) != count:
            raise ValueError("withdrawal preimage count differs: " + case["id"])
        changed = changed.replace(old, new, count)
    if changed == source:
        raise ValueError("withdrawal did not change executable source: " + case["id"])
    ast.parse(changed)
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.out.resolve()
    tool = root / ".github/scripts/evidence_records.py"
    source_raw = tool.read_bytes()
    source = source_raw.decode("utf-8")
    spec_raw = args.spec.read_bytes()
    spec = json.loads(spec_raw)
    if spec.get("schema") != "y5-candidate-withdrawals/1" or spec.get("source_sha256") != sha(source_raw):
        raise ValueError("withdrawal manifest does not bind this implementation")
    if not isinstance(spec.get("cases"), list) or not spec["cases"]:
        raise ValueError("withdrawal manifest needs nonempty explicit cases")
    ids = [case["id"] for case in spec["cases"]]
    if len(ids) != len(set(ids)) or any(not ident.replace("_", "").replace("-", "").isalnum() for ident in ids):
        raise ValueError("invalid or duplicate withdrawal case ID")
    out.mkdir(parents=True, exist_ok=False)
    (out / "spec.json").write_bytes(spec_raw)
    original = out / "original-evidence_records.py"
    original.write_bytes(source_raw)
    cases = []
    for case in spec["cases"]:
        tests, markers = case["tests"], case["markers"]
        if (not isinstance(tests, list) or not tests or not isinstance(markers, list) or not markers
                or any(not isinstance(name, str) or not name.startswith("EvidenceCandidateTests.test_") for name in tests)
                or any(not isinstance(marker, str) or not marker.startswith("Y5_") for marker in markers)):
            raise ValueError("case needs explicit test methods and Y5 assertion markers")
        folder = out / case["id"]
        folder.mkdir()
        changed = changed_source(source, case)
        variant = folder / "withdrawn-evidence_records.py"
        variant.write_text(changed, encoding="utf-8")
        diff = "".join(difflib.unified_diff(source.splitlines(keepends=True), changed.splitlines(keepends=True),
                                           fromfile="original/evidence_records.py", tofile="withdrawn/evidence_records.py"))
        (folder / "withdrawal.patch").write_text(diff, encoding="utf-8")
        before = run_tests(root, original, tests, folder, "green-before")
        withdrawn = run_tests(root, variant, tests, folder, "withdrawn")
        restored = run_tests(root, original, tests, folder, "green-after")
        unchanged = tool.read_bytes() == source_raw
        proved = is_green(before, tests) and is_named_red(withdrawn, tests, markers) and is_green(restored, tests) and unchanged
        record = {"id": case["id"], "tests": tests, "markers": markers,
                  "exit_codes": [before["exit_code"], withdrawn["exit_code"], restored["exit_code"]],
                  "proved_0_1_0": proved, "repo_implementation_unchanged": unchanged,
                  "original_sha256": sha(source_raw), "withdrawn_sha256": sha(variant.read_bytes()),
                  "runs": {"before": before, "withdrawn": withdrawn, "restored": restored}}
        write_json(folder / "case-report.json", record)
        cases.append(record)
        print(json.dumps({"id": case["id"], "exit_codes": record["exit_codes"], "proved_0_1_0": proved}), flush=True)
        if not unchanged:
            break
    report = {"schema": "y5-candidate-withdrawal-report/1", "source_sha256": sha(source_raw),
              "test_sha256": sha((root / ".github/scripts/test_evidence_candidates.py").read_bytes()),
              "synthetic_only": True, "product_execution_evidence": False, "cases": cases,
              "all_proved": len(cases) == len(spec["cases"]) and all(case["proved_0_1_0"] for case in cases)}
    write_json(out / "report.json", report)
    return 0 if report["all_proved"] else 1


if __name__ == "__main__":
    sys.exit(main())
