"""Named L5 controller guard withdrawals in independent temporary copies.

No real GitHub operation is performed: the selected tests use synthetic Git
repositories or MockGitHub calls.  Workflow withdrawal tests check wiring;
they are not proof that a GitHub runner enforced container isolation.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PRODUCT = ".github/scripts/l5_continuation.py"
TEST = ".github/scripts/test_l5_continuation.py"
WORKFLOW = ".github/workflows/l5-continuation.yml"
FILES = [PRODUCT, TEST, WORKFLOW, ".github/scripts/evidence_train.py",
         ".github/scripts/evidence_records.py", ".github/scripts/evidence_architecture.py",
         ".github/scripts/test_evidence_train.py"]

# Exact source anchors reject drift instead of silently mutating another guard.
# The snapshot entry replaces one named function body through the AST.
CASES = [
    ("advanced-base", PRODUCT, "test_current_main_does_not_hide_advanced_base_pr", "L5_CURRENT_MAIN_ADVANCED_BASE",
     '                    and not row["stale_dependencies"]):\n',
     '                    and True):\n', 1),
    ("owner", PRODUCT, "test_owner_and_rerun_actor_are_both_required", "L5_OWNER_AND_RERUN",
     '            and environment.get("GITHUB_ACTOR") == OWNER\n', "", 1),
    ("rerun-actor", PRODUCT, "test_owner_and_rerun_actor_are_both_required", "L5_OWNER_AND_RERUN",
     '            and environment.get("GITHUB_TRIGGERING_ACTOR") == OWNER\n', "", 1),
    ("main-target", PRODUCT, "test_main_and_unsafe_branch_names_are_rejected", "L5_NO_MAIN_TARGET",
     '            and value.casefold() != "main", "L5_TARGET", "unsafe/main target branch")\n',
     '            , "L5_TARGET", "unsafe/main target branch")\n', 1),
    ("force-false", PRODUCT, "test_resume_api_explicitly_disables_force", "L5_NO_FORCE_UPDATE",
     '            "beforeOid": package["old"], "afterOid": package["new"], "force": False}]}',
     '            "beforeOid": package["old"], "afterOid": package["new"], "force": True}]}', 1),
    ("protected-path", PRODUCT, "test_changed_protected_main_file_blocks_resume", "L5_PROTECTED_MAIN_IMPORT",
     '        require(not paths, "L5_PROTECTED", ", ".join(paths))\n',
     '        require(True, "L5_PROTECTED", ", ".join(paths))\n', 1),
    ("snapshot-drift", PRODUCT, "test_main_head_and_complete_census_drift_reject", "L5_SNAPSHOT_DRIFT",
     "@function:snapshot_matches", "    return None\n", 1),
    ("artifact-tree", PRODUCT, "test_artifact_forged_tree_head_parents_or_target_reject", "L5_ARTIFACT_REPLAY",
     '    for key in ("new", "tree", "target", "old", "migrations"):\n',
     '    for key in ("new", "target", "old", "migrations"):\n', 1),
    ("unknown-outcome", PRODUCT, "test_publication_network_loss_is_unknown", "L5_UNKNOWN_PUBLICATION",
     '"published": None, "outcome": "unknown", "error": str(error)',
     '"published": False, "outcome": "unknown", "error": str(error)', 1),
    ("collect-symlink", PRODUCT, "test_symlink_collection_refuses_before_output_exists", "L5_COLLECT_REGULAR_ONLY",
     '        path = train.no_symlinks(input_root / name)\n',
     '        path = input_root / name\n', 1),
    ("credential-stripping", PRODUCT, "test_without_credentials_restores_parent_only_after_exit", "L5_NO_CREDENTIALS",
     '    try:\n        os.environ.clear()\n        os.environ.update(clean)\n        yield\n',
     '    try:\n        os.environ.update(clean)\n        yield\n', 1),
    ("workflow-network", WORKFLOW, "test_workflow_retains_owner_isolation_and_last_step_token", "L5_WORKFLOW_ISOLATION",
     "docker run --rm --network none --cap-drop ALL", "docker run --rm --network host --cap-drop ALL", 1),
    ("index-coverage", PRODUCT, "test_empty_index_cannot_silently_omit_selected_prs", "L5_REVIEW_INDEX_COVERAGE",
     '    require(covered == set(numbers), "L5_INDEX", "selected PR coverage differs")\n',
     '    require(True, "L5_INDEX", "selected PR coverage differs")\n', 1),
    ("all-refused-status", PRODUCT, "test_all_refused_is_not_complete_publication_success", "L5_REVIEW_ALL_REFUSED_VISIBLE",
     '    return {"ok": not refused, "published": published, "merge_ready": False,\n',
     '    return {"ok": True, "published": published, "merge_ready": False,\n', 1),
    ("mixed-refusal-status", PRODUCT, "test_mixed_publication_keeps_refusal_and_partial_status", "L5_REVIEW_PARTIAL_REFUSAL_VISIBLE",
     '    return {"ok": not refused, "published": published, "merge_ready": False,\n',
     '    return {"ok": True, "published": published, "merge_ready": False,\n', 1),
    ("refusal-shape", PRODUCT, "test_index_refusals_reject_wrong_groups_types_and_overlap", "L5_INDEX_REFUSAL_SHAPE",
     '                require(set(row) in ({"numbers", "error"}, {"numbers", "error", "inspection"})\n',
     '                require(True or set(row) in ({"numbers", "error"}, {"numbers", "error", "inspection"})\n', 1),
    ("prefix-type", PRODUCT, "test_non_object_prefix_is_a_named_rejection", "L5_PREFIX_TYPE_REJECTION",
     '        require(isinstance(supplied, dict)\n                and all(supplied.get(key) == actual[key] for key in ("head", "tree", "parents")),\n',
     '        require(all(supplied.get(key) == actual[key] for key in ("head", "tree", "parents")),\n', 1),
    ("partial-shape", PRODUCT, "test_malformed_prefix_preserves_prior_publication_and_unattempted_groups", "L5_PARTIAL_MALFORMED_ARTIFACT",
     '        require(isinstance(supplied, dict)\n                and all(supplied.get(key) == actual[key] for key in ("head", "tree", "parents")),\n',
     '        require(all(supplied.get(key) == actual[key] for key in ("head", "tree", "parents")),\n', 1),
    ("publication-shape", PRODUCT, "test_malformed_publication_response_has_unknown_outcome", "L5_MALFORMED_PUBLICATION_UNKNOWN",
     '    returned_object = result.get("object") if isinstance(result, dict) else None\n    confirmed = isinstance(returned_object, dict) and returned_object.get("sha") == package["new"]\n',
     '    confirmed = isinstance(result, dict) and result.get("object", {}).get("sha") == package["new"]\n', 1),
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def mutate(source, old, new, count):
    if old.startswith("@function:"):
        name = old.split(":", 1)[1]
        matches = [node for node in ast.parse(source).body
                   if isinstance(node, ast.FunctionDef) and node.name == name]
        require(len(matches) == count == 1, "function anchor drifted: " + name)
        node = matches[0]
        lines = source.splitlines(keepends=True)
        return "".join(lines[:node.body[0].lineno - 1]) + new + "".join(lines[node.end_lineno:])
    require(source.count(old) == count, "exact source anchor drifted: " + repr(old))
    return source.replace(old, new)


def execute(root, output, label, test):
    command = [sys.executable, "-B", str(root / TEST), "ContinuationTests." + test]
    result = subprocess.run(command, cwd=root, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=60)
    paths = {}
    for stream, raw in (("stdout", result.stdout), ("stderr", result.stderr)):
        path = output / ("continuation-" + label + "." + stream + ".log")
        path.write_bytes(raw)
        paths[stream] = {"path": path.name, "bytes": len(raw), "sha256": sha(raw)}
    return {"command": command, "cwd": str(root), "exit": result.returncode, **paths}, result.stderr


def save_report(output, report):
    path = output / "continuation-withdrawal-summary.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--only", choices=[case[0] for case in CASES], action="append")
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    sources = {name: (ROOT / name).read_bytes() for name in FILES}
    require(all(b"\r" not in raw for raw in sources.values()), "sources must use LF")
    report = {"schema": "geometry-l5-continuation-withdrawal/1",
              "sources": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in sources.items()},
              "scope": "synthetic Git/MockGitHub; workflow wiring only; no remote publication",
              "withdrawals": [], "complete": False}
    with tempfile.TemporaryDirectory(prefix="l5-continuation-withdrawal-") as folder:
        root = Path(folder)
        for name, raw in sources.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        for name, file, test, marker, old, new, count in CASES:
            if args.only and name not in args.only:
                continue
            original = sources[file].decode("utf-8")
            withdrawn = mutate(original, old, new, count)
            if file.endswith(".py"):
                ast.parse(withdrawn)
            record = {"name": name, "file": file, "test": test, "marker": marker,
                      "withdrawn_sha256": sha(withdrawn.encode("utf-8")), "states": []}
            report["withdrawals"].append(record)
            try:
                for state, source in (("green", original), ("red", withdrawn), ("restored", original)):
                    (root / file).write_text(source, encoding="utf-8", newline="\n")
                    row, error = execute(root, args.output, name + "-" + state, test)
                    row["state"] = state
                    record["states"].append(row)
                    save_report(args.output, report)
                    if state == "red":
                        require(row["exit"] == 1, name + ": withdrawal did not exit 1")
                        require(b"ERROR:" not in error and b"errors=" not in error
                                and b"skipped=" not in error,
                                name + ": error/skip is not an assertion red")
                        assertions = re.findall(rb"^AssertionError:[\s\S]*?(?=^[-=]{20,}|\Z)", error, re.M)
                        require(any(marker.encode() in assertion for assertion in assertions),
                                name + ": wrong named assertion")
                        require(("FAIL: " + test + " ").encode() in error,
                                name + ": wrong test failed")
                    else:
                        require(row["exit"] == 0 and error.rstrip().endswith(b"OK"),
                                name + ": green/restored run failed")
            finally:
                (root / file).write_bytes(sources[file])
    require(all((ROOT / name).read_bytes() == raw for name, raw in sources.items()),
            "real inputs moved during verification; rerun against the final files")
    report["complete"] = True
    save_report(args.output, report)
    print(json.dumps({"ok": True, "withdrawals": len(report["withdrawals"]),
                      "exits": [[row["exit"] for row in item["states"]] for item in report["withdrawals"]],
                      "summary": str(args.output / "continuation-withdrawal-summary.json")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
