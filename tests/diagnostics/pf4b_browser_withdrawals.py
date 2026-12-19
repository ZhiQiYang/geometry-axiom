#!/usr/bin/env python3
"""Local W3 Chromium 0/1/0 diagnostics; never a formal canvas receipt.

The source copy is isolated from the working checkout. Only a shipping entry or
one displayed native value is withdrawn. Browser test assertions, fixture,
timeouts, registry, native binary and driver command stay byte-identical.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--copy", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--bridge", type=Path, required=True)
    parser.add_argument("--chrome", type=Path, required=True)
    parser.add_argument("--node", default="node")
    args = parser.parse_args()
    root, source, evidence = args.root.resolve(), args.copy.resolve(), args.evidence.resolve()
    if root == source or source.exists():
        parser.error("--copy must be a new isolated source directory")
    if not args.bridge.is_file() or not args.chrome.is_file():
        parser.error("Explicit existing native bridge and Chrome are required")
    evidence.mkdir(parents=True, exist_ok=True)
    shutil.copytree(root, source, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
    command = [args.node, "geometry-web/pf4b_app_diagnostic.js"]
    test_files = ["geometry-web/canvas_sections/P5073.js", "geometry-web/pf4b_app_diagnostic.js",
                  "geometry-web/pf4b_app_cold_diagnostic.js"]
    fixed = {name: digest((source / name).read_bytes()) for name in test_files}
    records: list[dict] = []

    def run(label: str, expected: str | None) -> dict:
        if any(digest((source / name).read_bytes()) != value for name, value in fixed.items()):
            raise RuntimeError("A fixed test/driver byte changed during withdrawals")
        directory = evidence / label
        directory.mkdir()
        env = dict(os.environ)
        env.pop("GEOMETRY_TEST_URL", None)
        env.pop("GEOMETRY_PF4B_COLD", None)
        env.update(GEOMETRY_TEST_BRIDGE=str(args.bridge.resolve()), GEOMETRY_CHROME=str(args.chrome.resolve()),
                   GEOMETRY_PF4B_EVIDENCE_DIR=str(directory),
                   GEOMETRY_PF4B_PROFILE_ROOT=str(source.parent / "pf4b-withdrawal-profiles"))
        with (directory / "stdout.log").open("wb") as stdout, (directory / "stderr.log").open("wb") as stderr:
            result = subprocess.run(command, cwd=source, env=env, stdout=stdout, stderr=stderr, check=False)
        report_path = directory / "result.json"
        report = json.loads(report_path.read_text()) if report_path.is_file() else {}
        lines = (directory / "stdout.log").read_text().splitlines()
        suites = [json.loads(line.split(" ", 1)[1]) for line in lines if line.startswith("P5073_SUITE_RESULT ")]
        killed = (result.returncode == 1 and report.get("completed") is True
                  and report.get("failedAssertions") == 1 and not report.get("errors")
                  and len(suites) == 1 and suites[0].get("failures") == [{"kind": "assertion", "name": expected}])
        green = (result.returncode == 0 and report.get("completed") is True
                 and report.get("failedAssertions") == 0 and not report.get("errors")
                 and len(suites) == 1 and suites[0].get("status") == "passed")
        row = {"label": label, "command": command, "expectedAssertion": expected,
               "exitCode": result.returncode, "completed": report.get("completed"),
               "passedAssertions": report.get("passedAssertions"), "failedAssertions": report.get("failedAssertions"),
               "semanticResult": "killed" if killed else "green" if green else "blocked",
               "acceptance": False, "runtime": report.get("source"), "browser": report.get("browser"),
               "suite": suites, "directory": str(directory)}
        records.append(row)
        (evidence / "runs.json").write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps({key: row[key] for key in ("label", "exitCode", "semanticResult", "completed", "passedAssertions", "failedAssertions")}), flush=True)
        if not (killed if expected else green):
            raise RuntimeError(f"{label} did not produce the required completed semantic result")
        return row

    baseline = run("before", None)
    mutations = [
        ("entry", "geometry-web/panel-fill-workspace.js",
         """<button type="button" data-pf-action="grid-snapshot" data-pf-fill-id="${f.definition.id}"${snapshotAvailable(s)?'':' disabled'}>取獨立網格快照</button>""",
         "", "PF4B_DOM_ENTRY"),
        ("display-value", "geometry-web/panel-fill-snapshot-workspace.js",
         "grid[axis+'Definition']?.[key]",
         "(axis==='u'&&key==='panel'?999:grid[axis+'Definition']?.[key])", "PF4B_DOM_READABLE_PREVIEW"),
    ]
    triplets = []
    for name, relative, old, replacement, assertion in mutations:
        target = source / relative
        original = target.read_bytes()
        if original.count(old.encode()) != 1:
            raise RuntimeError(f"{name} mutation source must match exactly once")
        changed = original.replace(old.encode(), replacement.encode())
        try:
            target.write_bytes(changed)
            mutant = run(name + "-withdrawn", assertion)
        finally:
            target.write_bytes(original)
        restored = run(name + "-restored", None)
        triplets.append({"mutation": name, "file": relative, "beforeSha256": digest(original),
                         "withdrawnSha256": digest(changed), "restoredSha256": digest(target.read_bytes()),
                         "before": baseline["label"], "withdrawn": mutant["label"], "after": restored["label"],
                         "assertion": assertion, "observedExitSequence": [baseline["exitCode"], mutant["exitCode"], restored["exitCode"]]})
        baseline = restored
    report = {"schema": "pf4b-browser-withdrawals/1", "acceptance": False, "source": str(source),
              "command": command, "fixedTests": fixed, "bridgeSha256": digest(args.bridge.read_bytes()),
              "chromeSha256": digest(args.chrome.read_bytes()), "triplets": triplets, "runs": records}
    (evidence / "withdrawals.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("PF4B_BROWSER_WITHDRAWALS " + json.dumps({"acceptance": False, "triplets": triplets}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"PF4B browser withdrawals blocked: {error}", file=sys.stderr)
        raise SystemExit(1)
