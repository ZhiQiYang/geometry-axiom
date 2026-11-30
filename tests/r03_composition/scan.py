"""Deterministic bounded enumeration with complete raw rows and witnesses.

Run from the repository root:
  python3 -B tests/r03_composition/scan.py --out /tmp/z2-scan --jobs 4
The full scan is a manual research tool. CI has a separate small fixed suite;
this tool never edits expected counts, costs, golden files or CI receipts.
"""
from __future__ import annotations
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, TimeoutError
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from r03_composition.api import evaluate
from r03_composition.cases import scan_cases


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def observe(row):
    start = time.monotonic()
    try:
        out = evaluate(row["case"])
    except Exception as exc:
        # A crashed research implementation is a failed scan, never rejection.
        return {**row, "status": "internal_error", "error_type": type(exc).__name__,
                "error": str(exc), "seconds": time.monotonic()-start}, None
    raw = {**row, "status": out["status"], "members": len(out.get("members", [])),
           "construction_status": out.get("construction_status", "input_rejected"),
           "independent_check_status": out.get("independent_check_status", "not_constructed"),
           "panels": len(out.get("panels", [])), "diagnostics": out.get("diagnostics", []),
           "independent_failures": out.get("independent_failures", []),
           "result_sha256": digest(out), "members_sha256": digest(out.get("members", [])),
           "seconds": time.monotonic()-start}
    return raw, out


def codes(row):
    return sorted({v["code"] for key in ("diagnostics", "independent_failures")
                   for v in row.get(key, [])})


def measure(row):
    c = row["case"]; p = c["room"]["outer"]
    # Explicit finite ordering, not a claim of a continuous/global minimum.
    area = abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(p,p[1:]+p[:1])))
    return (len(c["obstacles"]), len(p), area, canonical(c), row["name"])


def run(args):
    out = args.out.resolve(); out.mkdir(parents=True, exist_ok=False)
    witnesses = out / "counterexamples"; witnesses.mkdir()
    inputs = scan_cases(args.profile)
    # Bind the actual scan/import closure, not unrelated conformance witnesses
    # or the source-withdrawal runner. The engine is isolated and pinned below.
    package = ROOT / "r03_composition"
    source_paths = sorted({Path(module.__file__).resolve() for module in tuple(sys.modules.values())
                           if getattr(module, "__file__", None)
                           and Path(module.__file__).resolve().is_relative_to(package)
                           and Path(module.__file__).suffix == ".py"} | {Path(__file__).resolve()})
    source_paths.append(ROOT.parent / "geometry-core/framing-template/oracle/framing_oracle.py")
    fingerprints = lambda: {str(p.relative_to(ROOT.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in source_paths}
    before_sources = fingerprints()
    states, failures, minima, seen_factors = Counter(), Counter(), {}, Counter()
    t0 = time.monotonic(); completed = 0
    executor = ProcessPoolExecutor(max_workers=args.jobs)
    results = executor.map(observe, inputs, timeout=args.deadline_seconds, chunksize=1)
    exhausted = False
    try:
        with (out / "rows.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
            for row, candidate in results:
                stream.write(canonical(row) + "\n"); stream.flush()
                completed += 1; states[row["status"]] += 1
                seen_factors[canonical(row["factors"])] += 1
                for code in codes(row):
                    failures[code] += 1
                    if code not in minima or measure(row) < measure(minima[code][0]):
                        minima[code] = (row, candidate)
                if completed % 100 == 0:
                    print(canonical({"completed": completed, "total": len(inputs),
                                     "seconds": round(time.monotonic()-t0, 3)}), flush=True)
        exhausted = True
    except TimeoutError:
        states["deadline_exceeded"] += 1
    finally:
        # Per-input dimensions/line counts are bounded before geometry. A timed
        # out process is killed so an incomplete scan cannot masquerade as done.
        if not exhausted:
            for process in list(executor._processes.values()):
                process.terminate()
        executor.shutdown(wait=True, cancel_futures=True)
    minima_index = []
    for i, (code, (row, candidate)) in enumerate(sorted(minima.items())):
        name = "%03d.json" % i
        payload = {"failure_code": code, "minimality": "least under declared ordering in this finite scan",
                   "ordering": ["obstacle_count", "vertex_count", "twice_polygon_area", "canonical_input", "name"],
                   "observation": row, "candidate": candidate}
        (witnesses / name).write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2)+"\n")
        minima_index.append({"code": code, "path": "counterexamples/"+name,
                             "case_name": row["name"], "case_sha256": digest(row["case"])})
    manifest = []
    for path in sorted(out.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            manifest.append({"path": str(path.relative_to(out)), "bytes": len(data),
                             "sha256": hashlib.sha256(data).hexdigest()})
    after_sources = fingerprints()
    summary = {"schema": "r03-composition-scan/1", "profile": args.profile,
               "base": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT.parent, text=True).strip(),
               "expected_inputs": len(inputs), "completed": completed,
               "unique_factor_rows": len(seen_factors), "states": dict(sorted(states.items())),
               "failure_codes": dict(sorted(failures.items())), "counterexamples": minima_index,
               "input_sha256": digest(inputs), "raw_files": manifest,
               "sources": before_sources, "sources_unchanged": before_sources == after_sources,
               "seconds": time.monotonic()-t0, "deadline_seconds": args.deadline_seconds,
               "product_acceptance": False,
               "python": sys.version,
               "complete": exhausted and completed == len(inputs) and not states["internal_error"]
                           and before_sources == after_sources}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2)+"\n")
    print(canonical(summary), flush=True)
    return 0 if summary["complete"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--profile", choices=("full", "ci"), default="full")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--deadline-seconds", type=int, default=1200)
    args = parser.parse_args()
    if not 1 <= args.deadline_seconds <= 1200:
        parser.error("deadline must be 1..1200; existing test limits are not changed")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
