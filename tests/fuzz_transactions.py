#!/usr/bin/env python3
"""Manual bounded Y7 search/replay; nonzero means a real red or infrastructure.

No failing seed is removed. Summary is atomically checkpointed each case and
each case retains the full plan, oracle result and exact observed transcript.
"""
from __future__ import annotations
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.property_y7_transactions import make_case, evaluate_case, minimize
from tests.y7_observer import find_observer, verify_observer, SUFFIX


def write_json(path, data):
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


def sources():
    paths = set((ROOT / "tests").glob("property_y7*.py"))
    paths.update(p for p in (ROOT / "tests/property_y7_vendor").rglob("*") if p.is_file())
    paths.update(ROOT / p for p in ("tests/fuzz_transactions.py", "tests/y7_observer.py",
                 "tests/y7_transaction_bridge.c", "tests/property_geometry/driver.py"))
    return [{"path": p.relative_to(ROOT).as_posix(), "bytes": len(p.read_bytes()),
             "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(paths)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, action="append")
    parser.add_argument("--cases", type=int, default=30, help="cases per seed")
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--seconds", type=float, default=600)
    parser.add_argument("--case-seconds", type=float, default=20)
    parser.add_argument("--observer", type=Path)
    parser.add_argument("--oracle-root", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--minimize-code")
    args = parser.parse_args()
    if args.cases < 1 or args.start_index < 0 or not 0 < args.case_seconds <= 30 or not 0 < args.seconds <= 7200:
        parser.error("positive cases; per-case <= 30 s; search <= 7200 s")
    if args.seed and len(args.seed) != len(set(args.seed)):
        parser.error("duplicate seeds would count identical cases twice")
    if args.out.exists() and any(args.out.iterdir()):
        parser.error("--out must be new or empty; original receipts cannot be overwritten")
    args.out.mkdir(parents=True, exist_ok=True)
    executable = verify_observer(args.observer) if args.observer else find_observer()
    sidecar = Path(executable).with_name(Path(executable).name + SUFFIX)
    write_json(args.out / "observer-build.json", json.loads(sidecar.read_text(encoding="utf-8")))
    source_manifest = sources()
    write_json(args.out / "sources.json", source_manifest)
    if args.replay:
        case = json.loads(args.replay.read_text(encoding="utf-8"))
        case = case.get("case", case)
        if args.minimize_code:
            result = minimize(executable, case, args.minimize_code, args.out / "trials",
                              oracle_root=args.oracle_root, seconds=min(args.seconds, 90))
            write_json(args.out / "minimal.json", result)
            print(json.dumps(result, ensure_ascii=False))
            return 0 if result["operation_1_minimal"] else 2
        result = evaluate_case(executable, case, args.out, oracle_root=args.oracle_root, seconds=args.case_seconds)
        write_json(args.out / "result.json", result)
        print(json.dumps({"status": result["status"], "failures": result["failures"], "error": result.get("error")}))
        return 0 if result["status"] == "pass" else 1 if result["status"] == "fail" else 2
    started = time.monotonic()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip()
    counts, outcomes, failures, families, modes = Counter(), Counter(), Counter(), Counter(), Counter()
    summary = {"schema": "y7-search/1", "head": head, "seeds": args.seed or [7001],
               "cases_per_seed": args.cases, "start_index": args.start_index,
               "binary_sha256": hashlib.sha256(Path(executable).read_bytes()).hexdigest(),
               "case_seconds": args.case_seconds, "search_seconds": args.seconds,
               "argv": sys.argv, "cases": [], "completed": False}
    for seed in summary["seeds"]:
        for index in range(args.start_index, args.start_index + args.cases):
            if time.monotonic() - started >= args.seconds:
                summary["stop_reason"] = "Y7_SEARCH_DEADLINE"
                break
            case = make_case(seed, index)
            directory = args.out / f"seed-{seed}-case-{index:04d}"
            result = evaluate_case(executable, case, directory, oracle_root=args.oracle_root,
                                  seconds=min(args.case_seconds, args.seconds - (time.monotonic() - started)))
            write_json(directory / "result.json", result)
            counts.update(result["counts"])
            outcomes[result["status"]] += 1
            families[case["family"]] += 1
            modes[case["mode"]] += 1
            codes = sorted({failure["code"] for failure in result["failures"]})
            if result["status"] == "fail":
                failures.update(codes)
            summary["cases"].append({"seed": seed, "index": index, "status": result["status"],
                "failure_codes": codes, "seconds": result["seconds"], "error": result.get("error"),
                "result": str((directory / "result.json").relative_to(args.out)),
                "transcript_sha256": result["transcript_sha256"]})
            summary.update(outcomes=dict(outcomes), failures=dict(failures), counts=dict(counts),
                           families=dict(families), modes=dict(modes), seconds=time.monotonic() - started)
            write_json(args.out / "summary.json", summary)
            if len(summary["cases"]) % 25 == 0:
                print(json.dumps({"completed_cases": len(summary["cases"]), "outcomes": dict(outcomes),
                                  "seconds": round(time.monotonic() - started, 3)}), flush=True)
        else:
            continue
        break
    summary["sources_unchanged"] = source_manifest == sources()
    summary["completed"] = len(summary["cases"]) == args.cases * len(summary["seeds"]) and summary["sources_unchanged"]
    summary["seconds"] = time.monotonic() - started
    write_json(args.out / "summary.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, ensure_ascii=False), flush=True)
    return 2 if not summary["completed"] or outcomes["infrastructure"] or outcomes["invalid_plan"] else 1 if outcomes["fail"] else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        # A failed build, malformed replay, storage fault or harness exception
        # must never masquerade as the exit=1 semantic counterexample channel.
        print(json.dumps({"status": "infrastructure", "error": f"{type(error).__name__}: {error}"}), file=sys.stderr)
        raise SystemExit(2)
