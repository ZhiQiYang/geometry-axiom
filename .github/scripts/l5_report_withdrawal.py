"""Withdraw only the report-only object-store path in private copies."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
FILES = ("l5_continuation.py", "test_l5_continuation.py", "evidence_train.py", "test_evidence_train.py")
CASES = [
    ("read-only-objects", "test_report_borrows_objects_without_fetching_or_changing_source",
     "L5_REPORT_READ_ONLY_OBJECTS"),
    ("per-pr-isolation", "test_one_unsupported_pr_does_not_hide_other_report_rows",
     "L5_REPORT_FAILURE_ISOLATION"),
]
BEFORE = "        new_repository(source, work, revisions, report_only=True)\n"
AFTER = "        new_repository(source, work, revisions, report_only=False)\n"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new raw-output directory")
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=False)
    inputs = {name: (HERE / name).read_bytes() for name in FILES}
    original = inputs["l5_continuation.py"]
    source = original.decode("utf-8")
    require(source.count(BEFORE) == 1, "report-only source anchor drifted")
    withdrawn = source.replace(BEFORE, AFTER).encode("utf-8")
    summary = {"schema": "geometry-l5-report-withdrawal/1", "complete": False,
               "sources": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in inputs.items()},
               "withdrawn_sha256": sha(withdrawn), "rows": []}
    summary_path = args.output / "summary.json"
    for name, test, marker in CASES:
        row = {"name": name, "test": test, "marker": marker, "states": []}
        summary["rows"].append(row)
        with tempfile.TemporaryDirectory(prefix="l5-report-withdraw-") as temporary:
            folder = Path(temporary)
            for filename, raw in inputs.items():
                (folder / filename).write_bytes(raw)
            for phase, raw in (("green", original), ("withdrawn", withdrawn), ("restored", original)):
                (folder / "l5_continuation.py").write_bytes(raw)
                command = [sys.executable, "-B", "test_l5_continuation.py", "ContinuationTests." + test]
                process = subprocess.run(command, cwd=folder, capture_output=True, timeout=60)
                state = {"phase": phase, "exit": process.returncode, "command": command, "cwd": str(folder)}
                for stream, output in (("stdout", process.stdout), ("stderr", process.stderr)):
                    path = args.output / (name + "." + phase + "." + stream)
                    path.write_bytes(output)
                    state[stream] = {"path": path.name, "bytes": len(output), "sha256": sha(output)}
                row["states"].append(state)
                summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                if phase == "withdrawn":
                    require(process.returncode == 1, "withdrawal did not exit 1: " + name)
                    require(b"ERROR:" not in process.stderr and b"errors=" not in process.stderr
                            and b"skipped=" not in process.stderr, "error/skip is not assertion red: " + name)
                    assertions = re.findall(rb"^AssertionError:[\s\S]*?(?=^[-=]{20,}|\Z)", process.stderr, re.M)
                    require(any(marker.encode() in message for message in assertions),
                            "wrong named AssertionError: " + name)
                    require(("FAIL: " + test + " ").encode() in process.stderr, "wrong test failed: " + name)
                else:
                    require(process.returncode == 0 and process.stderr.rstrip().endswith(b"OK"),
                            "control not green: " + name)
            row["exit_codes"] = [state["exit"] for state in row["states"]]
            require(row["exit_codes"] == [0, 1, 0], "wrong exit sequence: " + name)
    require(all((HERE / name).read_bytes() == raw for name, raw in inputs.items()),
            "source changed during verification; rerun against final files")
    summary["complete"] = True
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "rows": len(summary["rows"]),
                      "exits": [row["exit_codes"] for row in summary["rows"]],
                      "summary": str(summary_path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
