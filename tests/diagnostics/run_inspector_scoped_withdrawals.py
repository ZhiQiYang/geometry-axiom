#!/usr/bin/env python3
"""Local, named inspector withdrawals; not an official mutation-evidence ledger.

The working tree is read only. Every execution uses copied product/test source
in a new output directory. A setup, syntax or unexpected runtime error is
blocked, never a killed mutation. Baseline must pass before any withdrawal.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time


WITHDRAWALS = [
    {
        "id": "M01_snapshot_owner",
        "reason": "Remove the snapshot pane/boundary check before any restoration.",
        "changes": [("if (!ownsInspectorState(pane, state)) return;", "if (!state) return;")],
        "required": ["CROSS_PANE_RESTORE_CANNOT_WRITE_DRAFTS_FLAGS_DETAILS_SCROLL_OR_FOCUS",
                     "SAME_PANE_DIFFERENT_BOUNDARY_REJECTS_OLD_SNAPSHOT"],
    },
    {
        "id": "M02_duplicate_preflight",
        "reason": "Let the per-pane index silently accept two elements with one id.",
        "changes": [(
            "    if (field.id === pane.id || fields.has(field.id)) throw new Error(`INSPECTOR_DUPLICATE_ID: ${pane.id} / ${field.id}`);\n",
            "",
        )],
        "required": ["CAPTURE_REJECTS_DUPLICATE_INPUT_IDS",
                     "CAPTURE_REJECTS_CHILD_REUSING_ITS_PANE_ROOT_ID",
                     "RESTORE_PREFLIGHT_REJECTS_DUPLICATE_TARGET_WITHOUT_PARTIAL_WRITE",
                     "DIRTY_EDGE_RESTORE_PREFLIGHT_REJECTS_DUPLICATES_WITHOUT_WRITES"],
    },
    {
        "id": "M03_global_field_lookup",
        "reason": "Replace the explicit pane field lookup with document.getElementById.",
        "changes": [(
            "function inspectorField(pane, id) {\n"
            "  if (!pane) return null;\n"
            "  if (pane === document || pane.nodeType === 9) throw new Error('INSPECTOR_PANE_REQUIRED');\n"
            "  const fields = pane.querySelectorAll('#' + CSS.escape(id));\n"
            "  if (fields.length > 1 || (id === pane.id && fields.length)) throw new Error(`INSPECTOR_DUPLICATE_ID: ${pane.id} / ${id}`);\n"
            "  return fields[0] || null;\n"
            "}",
            "function inspectorField(pane, id) {\n"
            "  return document.getElementById(id);\n"
            "}",
        )],
        "required": ["INSPECTOR_FIELD_CANNOT_SELECT_SAME_ID_FROM_ANOTHER_PANE",
                     "INSPECTOR_FIELD_REJECTS_AMBIGUOUS_LOCAL_ID",
                     "INSPECTOR_FIELD_REJECTS_CHILD_REUSING_ITS_PANE_ROOT_ID",
                     "INSPECTOR_FIELD_REJECTS_DOCUMENT_AS_A_PANE"],
    },
    {
        "id": "M04_dirty_id_only",
        "reason": "Withdraw both dirty-snapshot scope and the per-entry pane key; each alone is redundant for cross-pane values.",
        "changes": [(
            "if (!ownsInspectorState(pane, snap) || !snap.owner || pane.dataset.redrawOwner !== snap.owner) return;",
            "if (!pane || !snap?.owner || pane.dataset.redrawOwner !== snap.owner) return;",
        ), (
            "const input = inspectorElement(pane, edit.key, fields);",
            "const input = fields.get(edit.key.id);",
        )],
        "required": ["DIRTY_EDGE_SNAPSHOT_CANNOT_CROSS_PANES_WITH_SAME_REDRAW_OWNER",
                     "DIRTY_EDGE_SNAPSHOT_REJECTS_CHANGED_BOUNDARY_EVEN_IF_OWNER_STRING_MATCHES"],
    },
    {
        "id": "M05_submission_input_owner",
        "reason": "Accept a field from a different pane when starting a submission.",
        "changes": [(
            "  if (!pane.contains(input) || inspectorField(pane, input.id) !== input)\n"
            "    throw new Error(`INSPECTOR_FIELD_OWNER: ${pane.id} / ${input.id}`);\n",
            "",
        )],
        "required": ["EDGE_SUBMISSION_REJECTS_INPUT_OWNED_BY_ANOTHER_PANE"],
    },
    {
        "id": "M06_submission_snapshot_owner",
        "reason": "Keep only the redrawOwner string when settling an old submission.",
        "changes": [(
            "if (!ownsInspectorState(pane, submitted) || pane.dataset.redrawOwner !== owner) return false;",
            "if (pane.dataset.redrawOwner !== owner) return false;",
        )],
        "required": ["EDGE_FINISH_REJECTS_CHANGED_BOUNDARY_EVEN_IF_OWNER_STRING_MATCHES"],
    },
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(command: list[str], cwd: Path, stem: Path) -> dict:
    started = time.monotonic()
    with stem.with_suffix(".stdout").open("wb") as stdout, stem.with_suffix(".stderr").open("wb") as stderr:
        try:
            completed = subprocess.run(command, cwd=cwd, stdout=stdout, stderr=stderr, timeout=30, check=False)
            result = {"exit": completed.returncode, "timed_out": False}
        except subprocess.TimeoutExpired:
            result = {"exit": None, "timed_out": True}
    result.update({"command": command, "seconds": time.monotonic() - started})
    for key in ("stdout", "stderr"):
        file = stem.with_suffix("." + key)
        data = file.read_bytes()
        result[key] = {"file": str(file), "bytes": len(data), "sha256": sha(data)}
    return result


def read_result(result: dict) -> tuple[str, str, dict | None]:
    stdout = Path(result["stdout"]["file"]).read_text(encoding="utf-8", errors="replace")
    stderr = Path(result["stderr"]["file"]).read_text(encoding="utf-8", errors="replace")
    summary = None
    for line in stdout.splitlines():
        if line.startswith('{"suite":"inspector-scoped-restore"'):
            summary = json.loads(line)
    return stdout, stderr, summary


def exact_withdrawal(source: str, changes: list[tuple[str, str]]) -> str:
    newline = "\r\n" if "\r\n" in source else "\n"
    for old, new in changes:
        old, new = old.replace("\n", newline), new.replace("\n", newline)
        count = source.count(old)
        if count != 1:
            raise ValueError(f"withdrawal anchor occurs {count} times, expected exactly 1: {old!r}")
        source = source.replace(old, new, 1)
    return source


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=root / "geometry-web/app.js")
    parser.add_argument("--test", type=Path, default=root / "tests/test_inspector_scoped_restore.cjs")
    parser.add_argument("--out", type=Path, required=True, help="new directory; existing output is never replaced")
    parser.add_argument("--node", default="node")
    args = parser.parse_args()
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    sources = output / "sources"
    sources.mkdir()
    app_bytes = args.app.resolve().read_bytes()
    test_bytes = args.test.resolve().read_bytes()
    dependency_bytes = args.app.resolve().with_name("grid-rule-lines.js").read_bytes()
    files = {"app.js": app_bytes, "test_inspector_scoped_restore.cjs": test_bytes,
             "grid-rule-lines.js": dependency_bytes, "runner.py": Path(__file__).read_bytes()}
    for name, data in files.items():
        (sources / name).write_bytes(data)
    result = {"kind": "local-inspector-withdrawal-diagnostic", "version": 1,
              "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "sources": {name: {"file": str(sources / name), "bytes": len(data), "sha256": sha(data)}
                          for name, data in files.items()}, "withdrawals": []}

    def save() -> None:
        (output / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    test_file = sources / "test_inspector_scoped_restore.cjs"
    baseline = run([args.node, str(test_file), "--mode", "all", "--app", str(sources / "app.js")], sources, output / "baseline")
    stdout, stderr, summary = read_result(baseline)
    baseline["summary"] = summary
    result["baseline"] = baseline
    if baseline["exit"] != 0 or stderr or not summary or summary.get("mode") != "all" or summary.get("failed") != 0 or not summary.get("passed"):
        result["status"] = "blocked-baseline"
        save()
        print("BLOCKED baseline; see " + str(output / "results.json"))
        return 2
    print(f"PASS baseline {summary['passed']}/0")
    for withdrawal in WITHDRAWALS:
        case = {"id": withdrawal["id"], "reason": withdrawal["reason"], "required_failures": withdrawal["required"]}
        result["withdrawals"].append(case)
        try:
            changed = exact_withdrawal(app_bytes.decode("utf-8"), withdrawal["changes"]).encode("utf-8")
        except (UnicodeError, ValueError) as error:
            case.update(status="blocked-anchor", error=str(error))
            save()
            print("BLOCKED " + case["id"] + " anchor mismatch")
            continue
        directory = output / case["id"]
        directory.mkdir()
        mutant_file = directory / "app.js"
        mutant_file.write_bytes(changed)
        (directory / "grid-rule-lines.js").write_bytes(dependency_bytes)
        case["product"] = {"file": str(mutant_file), "bytes": len(changed), "sha256": sha(changed)}
        syntax = run([args.node, "--check", str(mutant_file)], directory, directory / "syntax")
        case["syntax"] = syntax
        if syntax["exit"] != 0:
            case["status"] = "blocked-syntax"
            save()
            print("BLOCKED " + case["id"] + " syntax")
            continue
        execution = run([args.node, str(test_file), "--mode", "all", "--app", str(mutant_file)], directory, directory / "test")
        stdout, stderr, summary = read_result(execution)
        assertion_failures = re.findall(r"^FAIL \S+ (\S+)\nAssertionError:", stdout, flags=re.MULTILINE)
        case.update(execution=execution, summary=summary, assertion_failures=assertion_failures)
        setup_error = bool(stderr or re.search(r"(?:SyntaxError|ReferenceError|TypeError|unsupported DOM test selector):?", stdout))
        if setup_error or execution["timed_out"] or not summary:
            case["status"] = "blocked-runtime"
        elif execution["exit"] == 1 and all(name in assertion_failures for name in withdrawal["required"]):
            case["status"] = "killed"
        elif execution["exit"] == 0:
            case["status"] = "survived"
        else:
            case["status"] = "blocked-unexpected-failure"
        save()
        print(case["status"].upper() + " " + case["id"] + " " + ", ".join(assertion_failures))
    states = [case["status"] for case in result["withdrawals"]]
    result["status"] = "passed" if all(state == "killed" for state in states) else "incomplete"
    result["counts"] = {"killed": states.count("killed"), "survived": states.count("survived"),
                        "blocked": sum(state.startswith("blocked") for state in states)}
    save()
    print(json.dumps({"status": result["status"], **result["counts"], "result": str(output / "results.json")}))
    return 0 if result["status"] == "passed" else 2 if result["counts"]["blocked"] else 1


if __name__ == "__main__":
    sys.exit(main())
