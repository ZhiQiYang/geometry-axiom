#!/usr/bin/env python3
"""Bounded named withdrawals of X4 guards; local observations, not CI receipts.

Each change is applied to an isolated copy. A kill requires a completed
unittest assertion with the named diagnostic, never an import/crash/timeout.
The judge runs under a small structured runner: only the selected test may run,
every failure must be an AssertionError of that test, and the assertion's own
message (the msg argument, not text copied from a child's stderr/stdout or a
traceback) must begin with the named marker.

X4-D10A-FLOOR-TO-CEIL rebuilds the real core in all three phases and uses the
registered odd-gap scene's exact endpoints. --selftest also checks compiler and
run_one infrastructure failures; these local diagnostics do not alter CI census.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
TOOL = "geometry-guide/axiom_traceability.py"
MATRIX = "geometry-guide/axiom_matrix.py"
TEST = "tests/test_axiom_traceability.py"
GEOMETRY_TEST = "tests/diagnostics/x4_geometry_judge.py"
GEOMETRY_CASE = "X4-D10A-FLOOR-TO-CEIL"
GEOMETRY_JUDGE = "X4GeometryEndpointContracts.test_d10a_odd_gap_endpoints"
C = "AxiomTraceabilityContracts."
P = "AxiomMatrixClauseParsingTests."

# ID, source, unique old/new bytes, actual judge, required assertion marker.
CASES = [
    ("X4-PARSER-BOLD-IR", MATRIX, r'\*\*([DIR]\d+[a-z]?)\s', r'\*\*(D\d+[a-z]?)\s',
     P + "test_current_ssot_keeps_five_bold_ir_clauses_separate", "X4_PARSER_CURRENT_FIVE_BOLD_IR"),
    ("X4-PARSER-SUFFIX", MATRIX, r'\*\*([DIR]\d+[a-z]?)\s', r'\*\*([DIR]\d+)\s',
     P + "test_heading_forms_suffixes_and_plain_d_references", "X4_PARSER_HEADING_FORMS_AND_SUFFIXES"),
    ("X4-PARSER-PLAIN-D-BODY", MATRIX, r'^([IR]\d+[a-z]?)\s', r'^([DIR]\d+[a-z]?)\s',
     P + "test_heading_forms_suffixes_and_plain_d_references", "X4_PARSER_HEADING_FORMS_AND_SUFFIXES"),
    ("X4-PARSER-SECTION-BOUNDARY", MATRIX, 'elif re.match(r"^## ", ln) and marks:', 'elif False:',
     P + "test_bodies_stop_at_next_clause_or_section", "X4_PARSER_SECTION_BOUNDARY"),
    ("X4-STATUS-MISSING", TOOL, '    if missing:\n', '    if False and missing:\n',
     C + "test_new_clause_without_marker_is_rejected", "X4_STATUS_MISSING"),
    ("X4-STATUS-DUPLICATE", TOOL, '            if cid in result:\n', '            if False and cid in result:\n',
     C + "test_duplicate_marker_is_rejected_across_fragments", "X4_STATUS_DUPLICATE"),
    ("X4-STATUS-STALE-CLAUSE", TOOL, '            if item["body_sha256"] != ax[cid]["body_sha256"]:',
     '            if False and item["body_sha256"] != ax[cid]["body_sha256"]:',
     C + "test_changed_clause_body_invalidates_old_marker", "X4_STATUS_STALE_CLAUSE"),
    ("X4-STATUS-UNKNOWN", TOOL, '            if cid not in ax:\n                reject("X4_STATUS_UNKNOWN_CLAUSE", cid)',
     '            if cid not in ax:\n                continue',
     C + "test_marker_for_unknown_clause_is_rejected", "X4_STATUS_UNKNOWN_CLAUSE"),
    ("X4-STATUS-ENUM", TOOL, 'or item["status"] not in STATES', 'or False',
     C + "test_invalid_status_schema_keys_and_state_are_rejected", "X4_STATUS_SCHEMA"),
    ("X4-STATUS-IMPLEMENTATION-EVIDENCE", TOOL,
     'if item["status"] in {"implemented", "partial"} and "implementation" not in kinds:',
     'if False and item["status"] in {"implemented", "partial"} and "implementation" not in kinds:',
     C + "test_implemented_and_partial_require_reviewed_implementation", "X4_STATUS_SCHEMA"),
    ("X4-STATUS-ABSENCE-EVIDENCE", TOOL, 'if item["status"] == "unimplemented" and (',
     'if False and item["status"] == "unimplemented" and (',
     C + "test_unimplemented_needs_scoped_absence_evidence_and_rejects_implementation", "X4_STATUS_SCHEMA"),
    ("X4-REVIEW-FRESHNESS", TOOL, 'effective = marker["status"] if fresh else "unreviewed"',
     'effective = marker["status"]',
     C + "test_changed_evidence_downgrades_effective_status_without_rejecting_guard", "X4_STALE_REVIEW_CANNOT_ASSERT_IMPLEMENTED"),
    ("X4-FINDING-FRESHNESS", TOOL, 'state=row["state"] if current else "review_required"',
     'state=row["state"]',
     C + "test_findings_with_stale_sources_require_review", "X4_STALE_FINDING_CANNOT_REMAIN_FIXED"),
    ("X4-EVIDENCE-HASH-CLOSURE", TOOL, 'input_hashes[link["path"]] = link["current_source_sha256"]',
     'pass  # withdrawn evidence hash inclusion',
     C + "test_reviewed_evidence_outside_inventory_changes_source_digest", "X4_INCLUDE_REVIEWED_STATUS_SOURCE"),
    ("X4-TEXT-CANNOT-PROMOTE", TOOL, 'effective = marker["status"] if fresh else "unreviewed"',
     'effective = "implemented" if any(hits[cid].values()) else marker["status"]',
     C + "test_cross_layer_candidates_keep_named_judges_and_do_not_promote_status", "X4_REFERENCE_AND_REVIEW_LABEL_DO_NOT_PROMOTE"),
    ("X4-CANVAS-TEST-ROLE", TOOL, ' or "canvas_sections" in parts', '',
     C + "test_cross_layer_candidates_keep_named_judges_and_do_not_promote_status", "X4_ALL_IMPLEMENTATION_LAYERS_AND_NO_TEST_MISCLASSIFICATION"),
    ("X4-BROWSER-TEST-ROLE", TOOL, ', "_browser_check.js", "_browser_test.py"', '',
     C + "test_browser_judges_are_test_candidates", "X4_BROWSER_JUDGES_STAY_IN_TEST_COLUMN"),
    ("X4-MUTATOR-NOT-JUDGE", TOOL, '\n            or name == "mutate.py" or name.startswith("mutate_")', '',
     C + "test_mutation_definition_is_named_but_not_an_execution_receipt", "X4_MUTATOR_IS_NOT_TEST_JUDGE"),
    ("X4-EXACT-TOKEN", TOOL,
     'pattern = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(map(re.escape, ids)) + r")(?![A-Za-z0-9_])")',
     'pattern = re.compile("|".join(map(re.escape, ids)))',
     C + "test_clause_tokens_do_not_match_prefixes_or_identifier_substrings", "X4_EXACT_CLAUSE_TOKEN_BOUNDARY"),
    ("X4-NAMED-MUTATION", TOOL, 'and ("old" in item or "retired" in item)):', 'and False):',
     C + "test_mutation_definition_is_named_but_not_an_execution_receipt", "X4_SINGLE_QUOTED_NAMED_MUTATION_DEFINITION"),
    ("X4-SYMLINK-EVIDENCE", TOOL, '        if path.is_symlink():', '        if False and path.is_symlink():',
     C + "test_symlink_evidence_is_rejected", "X4_PATH_UNSAFE"),
    ("X4-ACCEPT-NO-DEAD-ERROR", "tests/run_tests.py",
     "{'scene': '_edge_grid_panel_odd_gap.scene', 'expect': 'accept', 'lengths': [],",
     "{'scene': '_edge_grid_panel_odd_gap.scene', 'expect': 'accept', 'error': '縫寬必須是偶數', 'lengths': [],",
     C + "test_accepted_scene_specs_do_not_carry_ignored_rejection_fields", "X4_ACCEPT_HAS_NO_REJECTION_ERROR"),
    ("X4-FINDING-CLAUSE-VERSION", TOOL,
     'clause_fresh = all(row["clause_sha256"][cid] == ax[cid]["body_sha256"] for cid in row["clauses"])',
     'clause_fresh = True',
     C + "test_findings_track_clause_versions", "X4_CHANGED_CLAUSE_CANNOT_KEEP_OLD_FINDING_FIXED"),
    ("X4-SCENE-JUDGE-LINK", TOOL, 'kinds["test"].extend(scene_owners[item["path"]])',
     'pass  # withdrawn registered scene judge link',
     C + "test_scene_reference_links_to_the_registered_judge_without_claiming_execution", "X4_SCENE_LINKS_TO_ITS_REAL_JUDGE"),
    ("X4-EXPORT-GIT-ROOT", TOOL, 'if top.returncode == 0 and checkout_root == root.resolve():',
     'if top.returncode == 0:',
     C + "test_ignored_export_beneath_ancestor_git_keeps_its_own_inventory", "X4_NESTED_EXPORT_USES_FILESYSTEM"),
    ("X4-CHECKOUT-GIT-INVENTORY", TOOL, 'if top.returncode == 0 and checkout_root == root.resolve():',
     'if False and top.returncode == 0 and checkout_root == root.resolve():',
     C + "test_exact_checkout_keeps_tracked_and_unignored_new_source_inventory", "X4_CHECKOUT_USES_GIT_INVENTORY"),
    (GEOMETRY_CASE, "geometry-core/kernel/grid.c",
     '{ return geo_period_body(anchor,body,gap,k)+body+gap/2; }',
     '{ return geo_period_body(anchor,body,gap,k)+body+(gap+1)/2; }',
     GEOMETRY_JUDGE, "X4_D10A_ODD_GAP_ENDPOINTS"),
]


RESULT_PREFIX = "X4_WITHDRAWAL_RESULT "

# Runs exactly one judge and reports each failure's exception type and the raw msg
# argument that the failing assertion formatted (captured before unittest joins it
# with the standard message), so a marker copied from elsewhere cannot qualify.
RUNNER = r'''import importlib.util
import json
from pathlib import Path
import sys
import unittest

root, judge = Path(sys.argv[1]), sys.argv[2]
_format = unittest.TestCase._formatMessage


def _capture(self, msg, standard):
    self._x4_assertion_msg = msg
    return _format(self, msg, standard)


unittest.TestCase._formatMessage = _capture


class Result(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started, self.rows = [], []

    def startTest(self, test):
        self.started.append(test.id())
        super().startTest(test)

    def _row(self, test, err):
        case = getattr(test, "test_case", test)
        msg = getattr(case, "_x4_assertion_msg", None)
        case._x4_assertion_msg = None
        kind = err[0]
        return {"id": test.id(), "exceptionType": kind.__module__ + "." + kind.__qualname__,
                "assertionMsg": msg if isinstance(msg, str) else None}

    def addFailure(self, test, err):
        self.rows.append(("failures", self._row(test, err)))
        super().addFailure(test, err)

    def addError(self, test, err):
        self.rows.append(("errors", self._row(test, err)))
        super().addError(test, err)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            failure = issubclass(err[0], test.failureException)
            self.rows.append(("failures" if failure else "errors", self._row(subtest, err)))
        super().addSubTest(test, subtest, err)


test_file = sys.argv[3] if len(sys.argv) > 3 else "tests/test_axiom_traceability.py"
spec = importlib.util.spec_from_file_location(Path(test_file).stem, root / test_file)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
suite = unittest.defaultTestLoader.loadTestsFromName(judge, module)
outcome = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=Result).run(suite)
receipt = {"run": outcome.testsRun, "tests": outcome.started,
           "failures": [row for kind, row in outcome.rows if kind == "failures"],
           "errors": [row for kind, row in outcome.rows if kind == "errors"],
           "skips": [{"id": test.id(), "reason": reason} for test, reason in outcome.skipped],
           "unexpectedSuccesses": len(outcome.unexpectedSuccesses)}
print("X4_WITHDRAWAL_RESULT " + json.dumps(receipt, ensure_ascii=False, sort_keys=True), flush=True)
if outcome.wasSuccessful():
    sys.exit(0)
sys.exit(1 if outcome.failures and not outcome.errors else 2)
'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def judge_file(judge):
    return GEOMETRY_TEST if judge == GEOMETRY_JUDGE else TEST


def run(root, judge, output, core=None):
    command = [sys.executable, "-B", str(root / "x4_withdrawal_runner.py"), str(root), judge, judge_file(judge)]
    started = time.monotonic()
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    if core is not None:
        environment["GEOMETRY_TEST_CORE"] = str(core)
    receipt = None
    try:
        result = subprocess.run(command, cwd=root, capture_output=True, timeout=90, env=environment)
        raw, code, timed_out = result.stdout + result.stderr, result.returncode, False
        lines = [line[len(RESULT_PREFIX):] for line in result.stdout.decode("utf-8", "replace").splitlines()
                 if line.startswith(RESULT_PREFIX)]
        if len(lines) == 1:
            try:
                receipt = json.loads(lines[0])
            except ValueError:
                receipt = None
    except subprocess.TimeoutExpired as error:
        raw, code, timed_out = (error.stdout or b"") + (error.stderr or b"") + b"\nX4_WITHDRAWAL_TIMEOUT\n", 124, True
    output.write_bytes(raw)
    return {"command": command, "cwd": str(root), "exit": code, "timeout": timed_out,
            "seconds": round(time.monotonic() - started, 6), "log": output.name,
            "bytes": len(raw), "sha256": sha(raw), "receipt": receipt}, raw.decode("utf-8", "replace")


def marker_leads(message, marker):
    return (isinstance(message, str) and message.startswith(marker)
            and re.match(r"[A-Za-z0-9_]", message[len(marker):len(marker) + 1]) is None)


def check_run(execution, judge, marker, red):
    """Classify one phase from the structured receipt only; text in the log never qualifies."""
    receipt = execution.get("receipt")
    expected_id = Path(judge_file(judge)).stem + "." + judge
    if (execution.get("timeout") is not False or not isinstance(receipt, dict)
            or receipt.get("run") != 1 or receipt.get("tests") != [expected_id]
            or receipt.get("errors") != [] or receipt.get("skips") != []
            or receipt.get("unexpectedSuccesses") != 0 or type(receipt.get("failures")) is not list):
        return False
    failures = receipt["failures"]
    if not red:
        return execution.get("exit") == 0 and failures == []
    return (execution.get("exit") == 1 and bool(failures)
            and all(isinstance(row, dict)
                    and (row.get("id") == expected_id
                         or isinstance(row.get("id"), str) and row["id"].startswith(expected_id + " (")
                         and row["id"].endswith(")"))
                    and row.get("exceptionType") == "builtins.AssertionError"
                    and marker_leads(row.get("assertionMsg"), marker)
                    for row in failures))


def load_script(root, relative, name):
    spec = importlib.util.spec_from_file_location(name, root / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def build_geometry(root, output, build_dir):
    """Use the existing registry/flags/timeouts; force a new binary in private temp space."""
    binaries = load_script(root, "tests/binaries.py", "x4_geometry_build")
    binaries.OUT_DIR = build_dir
    commands, raw = [], []
    execute = subprocess.run

    def log(message):
        raw.append(str(message) + "\n")

    def observe(command, **kwargs):
        record = {"command": [str(part) for part in command],
                  "cwd": str(kwargs.get("cwd", root)), "timeout": kwargs.get("timeout")}
        commands.append(record)
        log("X4_GEOMETRY_BUILD_COMMAND " + json.dumps(record, ensure_ascii=False))
        try:
            result = execute(command, **kwargs)
        except (OSError, subprocess.TimeoutExpired) as error:
            record.update(exit=None, error=type(error).__name__)
            log(str(error))
            raise
        record["exit"] = result.returncode
        log("X4_GEOMETRY_BUILD_EXIT " + str(result.returncode))
        for value in (result.stdout, result.stderr):
            if value:
                raw.append(value.decode("utf-8", "replace") if isinstance(value, bytes) else value)
        return result

    started = time.monotonic()
    with patch.object(binaries.subprocess, "run", side_effect=observe):
        result = binaries.build(["core"], log=log, force=True)["core"]
    core = binaries.BY_NAME["core"]
    info = binaries.inspect_one(core)
    okay = result.status == "built" and info.state == "fresh"
    log("X4_GEOMETRY_BUILD_RESULT " + result.status + ": " + result.detail)
    data = "".join(raw).encode("utf-8")
    output.write_bytes(data)
    record = {"state": result.status, "exit": 0 if okay else 2, "commands": commands,
              "seconds": round(time.monotonic() - started, 6), "log": output.name,
              "bytes": len(data), "sha256": sha(data), "fingerprint": info.fingerprint,
              "binary_sha256": sha(core.path.read_bytes()) if okay else None}
    return record, core.path


def run_geometry(root, judge, output, build_dir):
    build, core = build_geometry(root, output.with_name(output.stem + "-build.log"), build_dir)
    if build["exit"] != 0:
        raw = "X4_GEOMETRY_BUILD_BLOCKED: " + build["state"] + "\n"
        output.write_text(raw, encoding="utf-8")
        execution = {"command": None, "cwd": str(root), "exit": 2, "timeout": False,
                     "seconds": 0, "log": output.name, "bytes": len(raw.encode("utf-8")),
                     "sha256": sha(raw.encode("utf-8")), "receipt": None}
    else:
        execution, raw = run(root, judge, output, core=core)
    execution["build"] = build
    return execution, raw


def selftest(out):
    """Full-repository geometry/negative probes; diagnostic only, no native census edits."""
    with tempfile.TemporaryDirectory(prefix="x4-geometry-selftest-build-") as folder:
        build, core = build_geometry(ROOT, out / "selftest-build.log", Path(folder))
        if build["exit"] != 0:
            print("X4_GEOMETRY_SELFTEST_BUILD_BLOCKED: " + build["state"])
            return 2
        module = load_script(ROOT, GEOMETRY_TEST, "x4_geometry_selftest")
        module.ARTIFACT_ROOT = out
        suite = unittest.defaultTestLoader.loadTestsFromModule(module)
        stream = io.StringIO()
        with patch.dict(os.environ, GEOMETRY_TEST_CORE=str(core), PYTHONDONTWRITEBYTECODE="1"):
            result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
        raw = stream.getvalue()
        (out / "selftest.log").write_text(raw, encoding="utf-8")
        print(raw, end="")
        return 0 if result.wasSuccessful() else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--only", choices=[row[0] for row in CASES])
    selection.add_argument("--selftest", action="store_true", help="run real geometry and false-kill probes")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    if args.selftest:
        return selftest(args.out)
    cases = [row for row in CASES if not args.only or row[0] == args.only]
    results = []
    with tempfile.TemporaryDirectory(prefix="x4-withdrawals-") as temporary:
        isolated = Path(temporary)
        inputs = {}
        relatives = {TOOL, MATRIX, TEST, "tests/run_tests.py", "公理層.md",
                     "tests/diagnostics/x4_axiom_withdrawals.py"}
        if any(row[0] == GEOMETRY_CASE for row in cases):
            binaries = load_script(ROOT, "tests/binaries.py", "x4_geometry_inputs")
            relatives.update(path.relative_to(ROOT).as_posix() for path in binaries._scan_shared() if path.is_file())
            relatives.update({GEOMETRY_TEST, "tests/binaries.py", "_edge_grid_panel_odd_gap.scene"})
        for relative in sorted(relatives):
            original = (ROOT / relative).read_bytes()
            target = isolated / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(original)
            inputs[relative] = sha(original)
        (isolated / "x4_withdrawal_runner.py").write_text(RUNNER, encoding="utf-8", newline="\n")
        inputs["x4_withdrawal_runner.py"] = sha(RUNNER.encode("utf-8"))
        for identifier, relative, old, new, judge, marker in cases:
            target = isolated / relative
            original = target.read_bytes()
            before = original.decode("utf-8")
            if before.count(old) != 1:
                raise ValueError("X4_WITHDRAWAL_ANCHOR_NOT_UNIQUE: " + identifier)
            phases = []
            source_hashes = []
            def execute(output):
                source_hashes.append(sha(target.read_bytes()))
                if identifier == GEOMETRY_CASE:
                    return run_geometry(isolated, judge, output, isolated / "build")
                return run(isolated, judge, output)
            try:
                first, _ = execute(args.out / (identifier + "-before.log"))
                phases.append(first)
                target.write_text(before.replace(old, new, 1), encoding="utf-8", newline="")
                second, red = execute(args.out / (identifier + "-withdrawn.log"))
                phases.append(second)
            finally:
                target.write_bytes(original)
            third, _ = execute(args.out / (identifier + "-restored.log"))
            phases.append(third)
            exits = [row["exit"] for row in phases]
            killed = (exits == [0, 1, 0] and target.read_bytes() == original
                      and all(check_run(phase, judge, marker, red=index == 1)
                              for index, phase in enumerate(phases)))
            row = {"id": identifier, "source": relative, "judge": judge, "assertion": marker,
                   "old": old, "new": new, "source_sha256": source_hashes,
                   "phases": phases, "exits": exits, "killed": killed}
            results.append(row)
            print(identifier + ": " + str(exits) + " " + ("killed" if killed else "BLOCKED"), flush=True)
    value = {"schema": "geometry-x4-local-withdrawals/1", "acceptance": False,
             "not_mutation_workflow_receipt": True, "inputs": inputs, "results": results,
             "source_unchanged": all(sha((ROOT / relative).read_bytes()) == digest
                                     for relative, digest in inputs.items()
                                     if relative != "x4_withdrawal_runner.py")}
    (args.out / "results.json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if value["source_unchanged"] and results and all(row["killed"] for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())
