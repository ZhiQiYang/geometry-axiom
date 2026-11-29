#!/usr/bin/env python3
"""P469-1 named real-CDP withdrawals for the migrated P1284 PF4_SCOPE check.

Each variant rewrites one exact anchor in geometry-web/panel-fill-workspace.js
and must be killed by its declared P1284 assertion (exit 1, no timeout, the
named line printed with a failure mark). The source is restored and the
restored run must pass before the next variant (0／1／0).

P128 UI14 already rejects these defects while a parent candidate exists, so
variants that target the no-candidate state keep the candidate rendering
unchanged; otherwise the earlier UI14 kill would hide whether P1284 itself
observes the defect. A parent candidate always coexists with dirty=true in the
adapter, so candidate-enabled must lift both guards (a candidate-only lift is
an equivalent mutant there: first run at 7f8be90f exited 0). Lifting dirty and
candidate still survived at 720619d8 because the phase guard (editing／
committed only) also blocks it; the variant therefore returns "available"
outright whenever a grid-bearing parent candidate exists. The legacy five-action contract is not reachable from
this fixture (the real service advertises six); it stays covered by the Node
PF6_UI14_LEGACY_NO_BUILDER test.

The command after ``--`` must start its own isolated, fresh server and run
geometry-web/cdp_test.js with GEOMETRY_PANEL_FILL_ONLY=1. This tool never edits
a golden, never accepts a timeout as killed, and refuses an uncommitted tree.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_fill_ui_mutations import execute, replace_once, sha  # noqa: E402

ENTRY = (b'data-pf-action="suggest-timbers" data-pf-fill-id="${f.definition.id}"')
ENTRY_END = b">\xe9\x8b\xaa\xe6\x8e\x92 #${f.definition.id}\xef\xbc\x9a\xe5\xbb\xba\xe8\xad\xb0\xe8\xa7\x92\xe6\x9d\x90</button>`).join(''):''}"
AVAILABLE = b"if(!builderSupported(s)||s.retired||s.dirty||s.candidate||!s.snapshotFresh"
DISPATCH = b"window.PanelFillBuilderWorkspace.open(s,fillId,button);return;"


def variants(root: Path):
    workspace = root / "geometry-web/panel-fill-workspace.js"
    original = workspace.read_bytes()
    rows = [
        ("entry-disabled", "PF4_SCOPE", AVAILABLE,
         b"if(!s.candidate||!builderSupported(s)||s.retired||s.dirty||s.candidate||!s.snapshotFresh"),
        ("candidate-enabled", "PF4_IMPACT", AVAILABLE,
         b"if(s.candidate?.uiContract?.after?.fillGrids?.length)return true;" + AVAILABLE),
        ("duplicate-entry", "PF4_SCOPE", ENTRY_END,
         ENTRY_END.replace(b".join(''):''}", b".join('').repeat(s.candidate?1:2):''}")),
        ("wrong-fill", "PF4_SCOPE", ENTRY,
         b'data-pf-action="suggest-timbers" data-pf-fill-id="${s.candidate?f.definition.id:f.definition.id+1}"'),
        ("export-snapshot", "PF4_SCOPE", ENTRY_END,
         ENTRY_END + b"${s.candidate?'':'<button type=\"button\" data-pf-action=\"export-grid-snapshot\">export</button>'}"),
        ("dispatch-dropped", "PF4_SCOPE", DISPATCH, b"return;"),
    ]
    return [(identifier, assertion, workspace, original, replace_once(original, old, new))
            for identifier, assertion, old, new in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--timeout", type=int, default=2100)
    parser.add_argument("--only", action="append", default=[], help="run only these variant ids (baseline always runs)")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.output.resolve()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    selected = variants(root)
    unknown = set(args.only) - {v[0] for v in selected}
    if unknown:
        parser.error("Unknown variant: " + ", ".join(sorted(unknown)))
    if args.only:
        selected = [v for v in selected if v[0] in args.only]
    source_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    driver = root / "geometry-web/panel_fill_grid_workflow_test.js"
    print(json.dumps({"sourceCommit": source_sha, "driverSha256": sha(driver.read_bytes()),
                      "anchors": [{"id": v[0], "assertion": "P1284 " + v[1], "file": str(v[2].relative_to(root)),
                                   "originalSha256": sha(v[3]), "mutantSha256": sha(v[4])} for v in selected]},
                     ensure_ascii=False), flush=True)
    if args.preflight:
        return 0
    if not command:
        parser.error("Provide an isolated runner command after --; no test was started")
    if args.timeout <= 0 or args.timeout > 2100:
        parser.error("Timeout must stay within the original 35-minute canvas limit")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root, text=True)
    if dirty:
        raise RuntimeError("Commit the source before mutation execution; tracked changes exist: " + dirty)
    out.mkdir(parents=True, exist_ok=False)
    baseline, _ = execute(root, out, "baseline", command, args.timeout, source_sha)
    if baseline["exitCode"] != 0 or baseline["timedOut"] or baseline["captureErrors"]:
        raise RuntimeError("Baseline did not pass; no mutant was run")
    results = []
    for identifier, assertion, source, original, changed in selected:
        if source.read_bytes() != original:
            raise RuntimeError("Source changed concurrently; refusing to overwrite " + str(source))
        try:
            source.write_bytes(changed)
            receipt, text = execute(root, out, identifier, command, args.timeout, source_sha)
            failures = re.findall(r"^(P\d+[A-Z]? \S+)[^\n]*✗", text, re.MULTILINE)
            killed = receipt["exitCode"] == 1 and not receipt["timedOut"] and not receipt["captureErrors"] and bool(
                re.search(r"^P1284 " + re.escape(assertion) + r" [^\n]*✗", text, re.MULTILINE))
        finally:
            if source.read_bytes() != changed:
                raise RuntimeError("Mutation source changed concurrently; refusing overwrite " + str(source))
            source.write_bytes(original)
        restored, _ = execute(root, out, identifier + "-restored", command, args.timeout, source_sha)
        green = restored["exitCode"] == 0 and not restored["timedOut"] and not restored["captureErrors"]
        results.append({"id": identifier, "namedAssertion": "P1284 " + assertion, "firstFailures": failures[:3],
                        "baselineExit": baseline["exitCode"], "mutantExit": receipt["exitCode"],
                        "restoredExit": restored["exitCode"], "killed": killed, "restored": green})
        (out / "summary.json").write_text(json.dumps({"sourceCommit": source_sha, "results": results},
                                                     ensure_ascii=False, indent=2) + "\n")
        if not green:
            raise RuntimeError("Restored source did not pass; stop before the next mutant")
    return 0 if all(r["killed"] and r["restored"] for r in results) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print("PF4_SCOPE_WITHDRAWAL_BLOCKED: " + str(error), file=sys.stderr)
        sys.exit(2)
