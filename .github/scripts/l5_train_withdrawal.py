"""Replay named L5 train withdrawals in isolated copies."""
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
SOURCE = HERE
FILES = ("evidence_train.py", "test_evidence_train.py", "test_evidence_train_l5.py")
CASES = [
    ("late-hunk", "test_conflict_after_preview_limit_still_reports_its_hunk",
     'for number, line in enumerate(io.BytesIO(raw), 1):',
     'for number, line in enumerate(io.BytesIO(raw[:65536]), 1):',
     "L5_LATE_CONFLICT_BLOCK"),
    ("conflict-report", "test_source_conflict_exception_carries_report",
     '        error = TrainError("SOURCE_CONFLICT: " + ", ".join(source))\n        error.inspection = inspection',
     '        error = TrainError("SOURCE_CONFLICT: " + ", ".join(source))\n        error.inspection = None',
     "L5_CONFLICT_EXCEPTION_REPORT"),
    ("three-side-blobs", "test_conflict_report_keeps_three_blob_ids_and_hunk",
     '        row[sides[stage]] = {"mode": mode, "oid": oid}',
     '        row[sides[stage]] = {"mode": mode, "oid": "0" * 40}',
     "L5_THREE_SIDE_BLOB_IDS"),
    ("path-union", "test_trace_preserves_each_member_head_and_path_union",
     '"member_path_union": sorted(expected)', '"member_path_union": []',
     "L5_MEMBER_PATH_TRACE"),
    ("pending-native", "test_pending_native_and_canvas_are_data_only_work_list",
     'return {"native_suites": native, "canvas_sections": canvas,',
     'return {"native_suites": [], "canvas_sections": canvas,',
     "L5_PENDING_NATIVE_REPORTED"),
    ("legacy-canvas", "test_pending_native_and_canvas_are_data_only_work_list",
     '                if kind == "legacy":\n                    continue',
     '                if kind == "legacy":\n                    pass',
     "L5_PENDING_CANVAS_NOT_LEGACY"),
    ("original-parent", "test_migrated_heads_keep_original_as_direct_merge_parent",
     'parents = list(dict.fromkeys((previous, originals[pr], head)))',
     'parents = list(dict.fromkeys((previous, head)))',
     "L5_ORIGINAL_HEAD_DIRECT_PARENT"),
    ("migration-scope", "test_migration_commit_cannot_change_source",
     'require(all(path.startswith(MUTATIONS) for path in paths), "MIGRATION_SCOPE",',
     'require(True, "MIGRATION_SCOPE",',
     "L5_MIGRATION_SCOPE_REQUIRED"),
    ("strict-refs", "test_strict_mode_refuses_even_evidence_only_git_conflict",
     '            if strict_clean:\n                inspection = inspect_merge(work, previous, head)',
     '            if False:\n                inspection = inspect_merge(work, previous, head)',
     "L5_STRICT_REFS_NEVER_PICK_SIDE"),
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
    inputs = {name: (SOURCE / name).read_bytes() for name in FILES}
    original = inputs["evidence_train.py"]
    text = original.decode("utf-8")
    summary = {"schema": "geometry-l5-train-withdrawal/1", "complete": False,
               "sources": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in inputs.items()},
               "rows": []}
    summary_path = args.output / "summary.json"
    for name, test, before, after, marker in CASES:
        require(text.count(before) == 1, "withdrawal anchor not unique: " + name)
        mutated = text.replace(before, after).encode("utf-8")
        row = {"name": name, "test": test, "marker": marker,
               "withdrawn_sha256": sha(mutated), "states": []}
        summary["rows"].append(row)
        with tempfile.TemporaryDirectory(prefix="l5-train-withdraw-") as temporary:
            folder = Path(temporary)
            for filename in ("test_evidence_train.py", "test_evidence_train_l5.py"):
                (folder / filename).write_bytes(inputs[filename])
            for phase, raw in (("green", original), ("withdrawn", mutated), ("restored", original)):
                (folder / "evidence_train.py").write_bytes(raw)
                command = [sys.executable, "-B", "test_evidence_train_l5.py", "TrainL5Tests." + test]
                process = subprocess.run(command, cwd=folder, capture_output=True, timeout=90)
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
                            "not the named AssertionError: " + name)
                    require(("FAIL: " + test + " ").encode() in process.stderr,
                            "wrong test failed: " + name)
                else:
                    require(process.returncode == 0 and process.stderr.rstrip().endswith(b"OK"),
                            "control not green: " + name)
            row["exit_codes"] = [state["exit"] for state in row["states"]]
            require(row["exit_codes"] == [0, 1, 0], "wrong exit sequence: " + name)
    require(all((SOURCE / name).read_bytes() == raw for name, raw in inputs.items()),
            "source changed during verification; rerun against final files")
    summary["complete"] = True
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "rows": len(summary["rows"]),
                      "exits": [row["exit_codes"] for row in summary["rows"]],
                      "summary": str(summary_path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
