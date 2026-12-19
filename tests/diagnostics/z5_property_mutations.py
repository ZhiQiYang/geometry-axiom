#!/usr/bin/env python3
"""Z5 named product mutations: compile isolated sources and require exact 0/1/0.

This is a manual sensitivity tool, not a CI-time substitute for the fixed-seed
suite. It never edits the checkout or synthesizes formal mutation receipts.
Compiler errors, crashes, timeouts and different assertion codes are blocked,
not killed.

M01 changes the real C subdivision output by one millimetre; the independent
Fraction oracle must notice the numerical difference.  M02 and M03 remove a
rejection rule (I6 FREE-edge ends, I21 parallel secondary) at every site that
enforces it; the generated illegal attempts must then leave a World in which
the independent snapshot predicate of that clause is false.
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
from tests.property_geometry import rejections, scenarios  # noqa: E402
from tests.property_geometry.differential import (  # noqa: E402
    DifferentialFailure, evaluate_case, generate_cases)
from tests.property_geometry.driver import Bridge, signature  # noqa: E402
from tests.property_geometry.runner import run_case  # noqa: E402

NAME = "Z5_M01_SUBDIVISION_PLUS_ONE"
TARGET = "geometry-core/kernel/grid.c"
BEFORE = b"for(unsigned k=1;k<n;++k)out[(*count)++]=lo+k*step;"
AFTER = b"for(unsigned k=1;k<n;++k)out[(*count)++]=lo+k*step+1;"
CODE = "Z5_GRID_ALL_VALUES"
_WOOD = "geometry-templates/woodworking/native/"
# name -> expected assertion, replayable case, [(file, before, after, occurrences)]
MUTATIONS = {
    NAME: {"code": CODE,
           "case": lambda: next(c for c in generate_cases(49205, 3) if c["kind"] == "grid"),
           "edits": [(TARGET, BEFORE, AFTER, 1)]},
    # The product checks FREE ends at several layers; a single removed site is
    # still rejected by the next one, so every layer is neutralised together.
    "Z5_M02_FREE_EDGE_END_ACCEPTED": {
        "code": "Z5_I6", "case": lambda: scenarios.generate_case(49205, 10),
        "edits": [
            (_WOOD + "member_reference.c", b"stop->fixity == WOOD_STOP_FREE", b"0", 2),
            (_WOOD + "member_reference.c", b"fixities[component][i]==WOOD_STOP_FREE", b"0", 2),
            (_WOOD + "supports.c", b"if (f->fixity == WOOD_STOP_FREE) {", b"if (0) {", 1),
            (_WOOD + "supports.c", b"f->fixity != WOOD_STOP_FREE && !wood_stop_shadowed",
             b"!wood_stop_shadowed", 1),
            (_WOOD + "contact_world.c", b"||face->fixity==WOOD_STOP_FREE||face->fixed!=at",
             b"||face->fixed!=at", 1),
            (_WOOD + "contact_world.c", b"||face->fixity==WOOD_STOP_FREE||ext_end[end]",
             b"||ext_end[end]", 1)]},
    "Z5_M03_PARALLEL_SECONDARY_ACCEPTED": {
        "code": "Z5_I21", "case": lambda: scenarios.generate_case(49205, 10),
        "edits": [(_WOOD + "member_reference.c", b"if (t_axis == axis) {", b"if (0) {", 1)]},
}
MUTATIONS.update(rejections.MUTATIONS)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")


def probe(binary, case_path, code=CODE):
    """Child verdict: only the expected named failure has exit status 1."""
    case = json.loads(Path(case_path).read_text(encoding="utf-8"))
    if case.get("schema") in ("z5-scene-case/1", rejections.SCHEMA):
        try:
            result = (rejections.run_case(binary, case, seconds=25)
                      if case.get("schema") == rejections.SCHEMA
                      else run_case(binary, case, seconds=25))
        except AssertionError as error:
            found = signature(error)
            print(json.dumps({"status": "assertion", "code": found, "detail": str(error)[:2000]},
                             ensure_ascii=False))
            print("ASSERT:" + str(found), file=sys.stderr)
            return 1 if found == code else 2
        except Exception as error:
            print("INFRASTRUCTURE:" + repr(error), file=sys.stderr)
            return 2
        if result["domain_gaps"]:
            print("INFRASTRUCTURE:domain gaps " + repr(result["domain_gaps"]), file=sys.stderr)
            return 2
        print(json.dumps({"status": "passed", "result": result}, ensure_ascii=False))
        return 0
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
        return 1 if error.code == code else 2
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


def build_closure(compiler, output, targets=(TARGET,)):
    """Ask the actual preprocessor for sources instead of handwaving includes."""
    record = run_record([compiler, "-std=c11", "-MM", "geometry-web/web_bridge.c"],
                        ROOT, output, "dependencies", 30)
    if record["exit"] != 0:
        raise RuntimeError("dependency discovery failed; see dependencies.json")
    dependency_text = record["stdout"].replace("\\\n", " ").split(":", 1)[1]
    paths = sorted({(ROOT / word).resolve() for word in shlex.split(dependency_text)})
    if not paths or any((ROOT / target) not in paths for target in targets):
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


def run(output, name=NAME):
    mutation = MUTATIONS[name]
    code, edits = mutation["code"], mutation["edits"]
    targets = sorted({edit[0] for edit in edits})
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
    case = mutation["case"]()
    write_json(output / "case.json", case)
    staging, manifest = build_closure(compiler, output, targets)
    original = {target: (staging / target).read_bytes() for target in targets}
    mutated = dict(original)
    for target, before, after, occurrences in edits:
        if mutated[target].count(before) != occurrences:
            raise RuntimeError("named mutation must replace exactly the declared original expressions")
        mutated[target] = mutated[target].replace(before, after)

    def source_sha(sources):
        return sha(b"".join(sources[target] for target in targets))

    judge_paths = [Path(__file__).resolve()] + [
        ROOT / "tests/property_geometry" / (module + ".py")
        for module in ("differential", "driver", "predicates", "probes", "rejections", "runner", "scenarios", "witnesses")]
    judges = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in judge_paths}
    records = []
    for stage, data, expected_exit in (
            ("before", original, 0),
            ("mutated", mutated, 1),
            ("restored", original, 0)):
        for target in targets:
            (staging / target).write_bytes(data[target])
        binary = output / ("bridge-" + stage)
        build = run_record([compiler, "-std=c11", "-O1", "geometry-web/web_bridge.c",
                            "-lm", "-o", str(binary)], staging, output,
                           stage + "-build", 120)
        if build["exit"] != 0:
            raise RuntimeError(stage + " compiler failed; not a killed mutation")
        verdict = run_record([sys.executable, str(Path(__file__).resolve()), "--probe",
                              "--bridge", str(binary), "--case", str(output / "case.json"),
                              "--code", code],
                             ROOT, output, stage + "-probe", 30)
        if verdict["exit"] != expected_exit:
            raise RuntimeError(stage + " unexpected exit; not an accepted 0/1/0")
        if stage == "mutated" and verdict["stderr"].strip() != "ASSERT:" + code:
            raise RuntimeError("wrong assertion cannot count as killing " + name)
        records.append({"stage": stage, "compile_exit": build["exit"],
                        "probe_exit": verdict["exit"],
                        "source_sha256": source_sha(data), "binary_sha256": sha(binary.read_bytes()),
                        "compile_seconds": build["seconds"], "probe_seconds": verdict["seconds"]})
        print(json.dumps({"mutation": name, **records[-1]}, ensure_ascii=False), flush=True)
    check_unchanged(manifest)
    if judges != {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in judge_paths}:
        raise RuntimeError("judge changed during 0/1/0; rerun on stable sources")
    receipt = {"schema": "geometry-property-manual-mutation/1", "acceptance": False,
               "base": base.stdout.strip(), "mutation": name,
               "edits": [{"target": target, "before": before.decode(), "after": after.decode(),
                          "occurrences": occurrences}
                         for target, before, after, occurrences in edits],
               "expected_assertion": code,
               "case": case, "judges": judges, "stages": records,
               "status": "killed", "exits": [r["probe_exit"] for r in records],
               "checkout_unchanged": True,
               "note": "manual raw execution only; not tests/mutants_results.json or CI evidence"}
    write_json(output / "report.json", receipt)
    print(json.dumps({"mutation": name, "status": "killed", "exits": receipt["exits"],
                      "report": str(output / "report.json")}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--probe", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--bridge", help=argparse.SUPPRESS)
    parser.add_argument("--case", help=argparse.SUPPRESS)
    parser.add_argument("--code", default=CODE, help=argparse.SUPPRESS)
    parser.add_argument("--mutation", choices=sorted(MUTATIONS), default=NAME,
                        help="named product mutation (default: %(default)s)")
    args = parser.parse_args()
    if args.probe:
        if not args.bridge or not args.case:
            parser.error("probe requires --bridge and --case")
        return probe(args.bridge, args.case, args.code)
    if args.out is None:
        parser.error("--out is required")
    try:
        run(args.out, args.mutation)
        return 0
    except Exception as error:
        print("BLOCKED:" + repr(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
