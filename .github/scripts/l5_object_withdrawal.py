"""Verify object-identity refusal by withdrawing guards in private copies.

The API is a local Git-backed mock.  This never exercises the live GitHub API.
"""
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
FILES = ("l5_continuation.py", "test_l5_object_replay.py", "evidence_train.py")
CASES = [
    ("tree-identity", "test_wrong_tree_sha_refuses_without_ref_update", "L5_OBJECT_TREE_SHA_REQUIRED",
     '            require(created.get("sha") == tree, "L5_OBJECT", "tree identity changed")\n',
     '            require(True, "L5_OBJECT", "tree identity changed")\n'),
    ("commit-identity", "test_wrong_commit_sha_refuses_without_ref_update", "L5_OBJECT_COMMIT_SHA_REQUIRED",
     '        require(created.get("sha") == commit, "L5_OBJECT", "commit identity changed")\n',
     '        require(True, "L5_OBJECT", "commit identity changed")\n'),
]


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
    summary = {"schema": "geometry-l5-object-withdrawal/1", "complete": False,
               "api": "local Git-backed mock; live GitHub API unverified",
               "sources": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in inputs.items()},
               "rows": []}
    summary_path = args.output / "summary.json"
    for name, test, marker, before, after in CASES:
        require(original.count(before.encode()) == 1, "object guard anchor drifted: " + name)
        withdrawn = original.replace(before.encode(), after.encode())
        row = {"name": name, "test": test, "marker": marker,
               "withdrawn_sha256": sha(withdrawn), "states": []}
        summary["rows"].append(row)
        with tempfile.TemporaryDirectory(prefix="l5-object-withdraw-") as temporary:
            folder = Path(temporary)
            for filename, raw in inputs.items():
                (folder / filename).write_bytes(raw)
            for phase, raw in (("green", original), ("withdrawn", withdrawn), ("restored", original)):
                (folder / "l5_continuation.py").write_bytes(raw)
                command = [sys.executable, "-B", "test_l5_object_replay.py", "ObjectReplayTests." + test]
                process = subprocess.run(command, cwd=folder, capture_output=True, timeout=60)
                state = {"phase": phase, "exit": process.returncode, "command": command, "cwd": str(folder)}
                for stream, output in (("stdout", process.stdout), ("stderr", process.stderr)):
                    path = args.output / (name + "." + phase + "." + stream)
                    path.write_bytes(output)
                    state[stream] = {"path": path.name, "bytes": len(output), "sha256": sha(output)}
                row["states"].append(state)
                summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                require(b"ERROR:" not in process.stderr and b"errors=" not in process.stderr
                        and b"skipped=" not in process.stderr, "error/skip is not a control result: " + name)
                if phase == "withdrawn":
                    require(process.returncode == 1, "withdrawal did not exit 1: " + name)
                    assertions = re.findall(rb"^AssertionError:[\s\S]*?(?=^[-=]{20,}|\Z)", process.stderr, re.M)
                    require(any(marker.encode() in message for message in assertions),
                            "wrong named AssertionError: " + name)
                    require(("FAIL: " + test + " ").encode() in process.stderr, "wrong test failed: " + name)
                    require(b"FAILED (failures=1)" in process.stderr, "not exactly one assertion failure: " + name)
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
