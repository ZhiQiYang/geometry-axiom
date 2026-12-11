"""Manual Z5 search/replay. Standard library only; no App/server is touched.

python tests/fuzz_geometry.py search --seed 49205 --cases 300 --seconds 120 --out /tmp/z5-search
python tests/fuzz_geometry.py replay /tmp/z5-search/failure.json --seconds 30
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests.property_geometry import differential, scenarios
from tests.property_geometry.driver import InfrastructureError, signature
from tests.property_geometry.runner import is_semantic, minimize_native, run_case


def write(path, value):
    """Replace a report only after its complete new JSON exists beside it."""
    path = Path(path)
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    pending = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         prefix=path.name + ".", suffix=".tmp",
                                         dir=path.parent, delete=False) as stream:
            pending = Path(stream.name)
            stream.write(text)
        os.replace(pending, path)
    finally:
        if pending is not None:
            try:
                pending.unlink(missing_ok=True)
            except OSError:
                pass  # Preserve the original write/replace failure, if any.


def executable(value):
    if value:
        path = Path(value).resolve()
        if not path.is_file():
            raise FileNotFoundError("bridge does not exist: " + str(path))
        return str(path)
    from tests._bridge import find_bridge
    return find_bridge()


def _main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    search = sub.add_parser("search")
    search.add_argument("--seed", type=int, default=49205)
    search.add_argument("--cases", type=int, default=300)
    search.add_argument("--steps", type=int, default=12)
    search.add_argument("--out", type=Path, required=True)
    search.add_argument("--shrink-seconds", type=float, default=30)
    replay = sub.add_parser("replay")
    replay.add_argument("case_file", type=Path)
    for command in (search, replay):
        command.add_argument("--bridge", help="explicit experimental binary; fingerprint is recorded")
        command.add_argument("--seconds", type=float, default=120)
    args = parser.parse_args(argv)
    if args.seconds <= 0 or (args.mode == "search" and (args.cases <= 0 or args.steps < 8 or args.shrink_seconds < 0)):
        parser.error("positive limits required; scenario steps must be at least 8")
    binary = executable(args.bridge)
    binary_hash = hashlib.sha256(Path(binary).read_bytes()).hexdigest()
    started = time.monotonic()
    if args.mode == "replay":
        value = json.loads(args.case_file.read_text(encoding="utf-8"))
        case = value.get("minimum", {}).get("case", value.get("case", value))
        try:
            result = run_case(binary, case, seconds=args.seconds)
        except (AssertionError, InfrastructureError, OSError, ValueError) as error:
            print(json.dumps({"status": "failed", "code": signature(error), "error": str(error)}, ensure_ascii=False))
            return 1 if is_semantic(signature(error)) else 2
        status = "domain-gap" if result.get("domain_gaps") else "passed"
        print(json.dumps({"status": status, "result": result, "binary_sha256": binary_hash}, ensure_ascii=False))
        return 2 if status == "domain-gap" else 0
    args.out.mkdir(parents=True, exist_ok=True)
    if (args.out / "summary.json").exists() or (args.out / "failure.json").exists():
        parser.error("output directory already contains a run; use a new directory")
    report = {"schema": "geometry-z5-search/1", "seed": args.seed, "requested": args.cases,
              "completed": 0, "seconds_limit": args.seconds, "binary_sha256": binary_hash,
              "results": [], "status": "running"}
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=3)
    report["source_head"] = git.stdout.strip() if git.returncode == 0 else None
    totals = Counter()
    # Mixed stream: one full scene sequence for every three differential cases.
    # The requested total is never silently reduced after a failure or timeout.
    cases = differential.generate_cases(args.seed, args.cases)
    for index in range(args.cases):
        remaining = args.seconds - (time.monotonic()-started)
        if remaining <= 0:
            report["status"] = "budget-exhausted"
            break
        case = scenarios.generate_case(args.seed+index, args.steps) if index % 4 == 0 else cases[index]
        trace = {}
        try:
            result = run_case(binary, case, seconds=min(25, remaining), transcript=trace)
        except (AssertionError, InfrastructureError, OSError, ValueError) as error:
            code = signature(error)
            failure = {"case": case, "code": code, "error": str(error), "trace": trace}
            # Persist the original witness BEFORE reduction, even if reduction is interrupted.
            write(args.out / "failure.json", failure)
            report["status"] = "property-failure" if is_semantic(code) else "setup-or-infrastructure-failure"
            report["failure_code"] = code
            remaining = args.seconds - (time.monotonic()-started)
            if is_semantic(code) and args.shrink_seconds and remaining > 0:
                failure["minimum"] = minimize_native(binary, case, code,
                    seconds=min(args.shrink_seconds, remaining), max_attempts=80)
                write(args.out / "failure.json", failure)
            break
        report["completed"] += 1
        report["results"].append({"index": index, "case": case, "result": result})
        for key in ("comparisons", "comparedLines", "comparedCells", "comparedTiles", "comparedMembers", "comparedSolidVertices"):
            totals[key] += result.get(key, 0)
        if result.get("domain_gaps"):
            report["status"] = "domain-gap"
            break
    if report["completed"] == args.cases and report["status"] == "running":
        report["status"] = "passed"
    report["seconds"] = round(time.monotonic()-started, 4)
    report["totals"] = dict(totals)
    write(args.out / "summary.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1 if report["status"] == "property-failure" else 2


def main(argv=None):
    try:
        return _main(argv)
    except OSError as error:
        # Includes an unavailable binary and a failed report write. Never label
        # a filesystem failure as a numerical product counterexample.
        print(json.dumps({"status": "setup-or-infrastructure-failure", "code": "Z5_IO_ERROR",
                          "error": str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
