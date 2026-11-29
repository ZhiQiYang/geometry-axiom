#!/usr/bin/env python3
"""Z5 named product mutation: compile isolated sources and require exact 0/1/0.

This is a manual sensitivity tool, not a CI-time substitute for the fixed-seed
suite. It never edits the checkout or synthesizes formal mutation receipts.
Compiler errors, crashes, timeouts and different assertion codes are blocked,
not killed. The real C subdivision output is changed by one millimetre; the
independent Fraction oracle must notice the numerical difference.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tests.property_geometry.differential import (  # noqa: E402
    DifferentialFailure, evaluate_case, generate_cases)
from tests.property_geometry.driver import Bridge  # noqa: E402

NAME = "Z5_M01_SUBDIVISION_PLUS_ONE"
TARGET = "geometry-core/kernel/grid.c"
BEFORE = b"for(unsigned k=1;k<n;++k)out[(*count)++]=lo+k*step;"
AFTER = b"for(unsigned k=1;k<n;++k)out[(*count)++]=lo+k*step+1;"
CODE = "Z5_GRID_ALL_VALUES"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")


def probe(binary, case_path):
    """Child verdict: only the expected numerical failure has exit status 1."""
    case = json.loads(Path(case_path).read_text(encoding="utf-8"))
    try:
        with tempfile.TemporaryDirectory(prefix="z5-mutation-probe-") as directory:
            with Bridge(binary, directory, seconds=20, command_seconds=5) as bridge:
                result = evaluate_case(bridge.command, case, Path(directory))
        print(json.dumps({"status": "passed", "result": result}, ensure_ascii=False))
        return 0
    except DifferentialFailure as error:
        print(json.dumps({"status": "assertion", "code": error.code,
                          "expected": error.expected, "actual": error.actual},
                         ensure_ascii=False))
        print("ASSERT:" + error.code, file=sys.stderr)
        return 1 if error.code == CODE else 2
    except Exception as error:
        print("INFRASTRUCTURE:" + repr(error), file=sys.stderr)
        return 2


def run_record(command, directory, output, label, timeout):
    start = time.monotonic()
    try:
        result = subprocess.run(command, cwd=directory, capture_output=True,
                                text=True, encoding="utf-8", timeout=timeout)
        record = {"command": list(map(str, command)), "cwd": str(directory),
                  "exit": result.returncode, "seconds": time.monotonic() - start,
                  "stdout": result.stdout, "stderr": result.stderr}
    except subprocess.TimeoutExpired as error:
        record = {"command": list(map(str, command)), "cwd": str(directory),
                  "exit": None, "seconds": time.monotonic() - start,
                  "timeout": timeout, "stdout": str(error.stdout or ""),
                  "stderr": str(error.stderr or "")}
    write_json(output / (label + ".json"), record)
    return record


def build_closure(compiler, output):
    """Ask the actual preprocessor for sources instead of handwaving includes."""
    record = run_record([compiler, "-std=c11", "-MM", "geometry-web/web_bridge.c"],
                        ROOT, output, "dependencies", 30)
    if record["exit"] != 0:
        raise RuntimeError("dependency discovery failed; see dependencies.json")
    dependency_text = record["stdout"].replace("\\\n", " ").split(":", 1)[1]
    paths = sorted({(ROOT / word).resolve() for word in shlex.split(dependency_text)})
    if not paths or (ROOT / TARGET) not in paths:
        raise RuntimeError("the target is absent from the real include closure")
    staging = output / "source"
    manifest = {}
    for path in paths:
        relative = path.relative_to(ROOT)
        data = path.read_bytes()
        manifest[relative.as_posix()] = {"bytes": len(data), "sha256": sha(data)}
        destination = staging / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    write_json(output / "source-closure.json", manifest)
    return staging, manifest


def check_unchanged(manifest):
    for name, details in manifest.items():
        if sha((ROOT / name).read_bytes()) != details["sha256"]:
            raise RuntimeError("checkout changed during mutation: " + name)


def run(output):
    output = output.resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError("--out must be outside the checkout")
    output.mkdir(parents=True, exist_ok=False)
    compiler = shutil.which(os.environ.get("CC", "cc"))
    if not compiler:
        raise RuntimeError("a C compiler is required; missing compiler is not a kill")
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                          capture_output=True, text=True, timeout=10)
    if base.returncode:
        raise RuntimeError("cannot identify the source checkout")
    case = next(c for c in generate_cases(49205, 3) if c["kind"] == "grid")
    write_json(output / "case.json", case)
    staging, manifest = build_closure(compiler, output)
    original = (staging / TARGET).read_bytes()
    if original.count(BEFORE) != 1 or AFTER in original:
        raise RuntimeError("named mutation must replace exactly one original expression")
    judge_paths = [Path(__file__).resolve(), ROOT / "tests/property_geometry/differential.py",
                   ROOT / "tests/property_geometry/driver.py"]
    judges = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in judge_paths}
    records = []
    for stage, data, expected_exit in (
            ("before", original, 0),
            ("mutated", original.replace(BEFORE, AFTER), 1),
            ("restored", original, 0)):
        (staging / TARGET).write_bytes(data)
        binary = output / ("bridge-" + stage)
        build = run_record([compiler, "-std=c11", "-O1", "geometry-web/web_bridge.c",
                            "-lm", "-o", str(binary)], staging, output,
                           stage + "-build", 120)
        if build["exit"] != 0:
            raise RuntimeError(stage + " compiler failed; not a killed mutation")
        verdict = run_record([sys.executable, str(Path(__file__).resolve()), "--probe",
                              "--bridge", str(binary), "--case", str(output / "case.json")],
                             ROOT, output, stage + "-probe", 30)
        if verdict["exit"] != expected_exit:
            raise RuntimeError(stage + " unexpected exit; not an accepted 0/1/0")
        if stage == "mutated" and verdict["stderr"].strip() != "ASSERT:" + CODE:
            raise RuntimeError("wrong assertion cannot count as killing " + NAME)
        records.append({"stage": stage, "compile_exit": build["exit"],
                        "probe_exit": verdict["exit"],
                        "source_sha256": sha(data), "binary_sha256": sha(binary.read_bytes()),
                        "compile_seconds": build["seconds"], "probe_seconds": verdict["seconds"]})
        print(json.dumps({"mutation": NAME, **records[-1]}, ensure_ascii=False), flush=True)
    check_unchanged(manifest)
    if judges != {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in judge_paths}:
        raise RuntimeError("judge changed during 0/1/0; rerun on stable sources")
    receipt = {"schema": "geometry-property-manual-mutation/1", "acceptance": False,
               "base": base.stdout.strip(), "mutation": NAME, "target": TARGET,
               "before": BEFORE.decode(), "after": AFTER.decode(), "expected_assertion": CODE,
               "case": case, "judges": judges, "stages": records,
               "status": "killed", "exits": [r["probe_exit"] for r in records],
               "checkout_unchanged": True,
               "note": "manual raw execution only; not tests/mutants_results.json or CI evidence"}
    write_json(output / "report.json", receipt)
    print(json.dumps({"mutation": NAME, "status": "killed", "exits": receipt["exits"],
                      "report": str(output / "report.json")}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--probe", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--bridge", help=argparse.SUPPRESS)
    parser.add_argument("--case", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.probe:
        if not args.bridge or not args.case:
            parser.error("probe requires --bridge and --case")
        return probe(args.bridge, args.case)
    if args.out is None:
        parser.error("--out is required")
    try:
        run(args.out)
        return 0
    except Exception as error:
        print("BLOCKED:" + repr(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
