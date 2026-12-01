"""Real source withdrawals in disposable copies, with named 0/1/0 evidence.

Only temporary trees are mutated. Each child has a fixed 60-second timeout;
syntax/import errors, exceptions in adversarial checkers, signals and timeouts
are blocked or harness failures, never kills. These are local diagnostics, not
handwritten Mutation evidence workflow receipts.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "tests/r03_composition"
REFERENCE = "geometry-core/framing-template/oracle/framing_oracle.py"
TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class Withdrawal:
    name: str
    path: str
    before: str
    after: str
    test: str
    marker: str
    adversarial: bool = False


def catalog():
    checker = PACKAGE + "/checker.py"
    capacity = "        if value>limit: fail('Z2_CAPACITY_'+label,count=value,limit=limit)"
    return [
        Withdrawal("W_API_INDEPENDENT_GATE", PACKAGE + "/api.py",
            'and not result.get("diagnostics") and not failures else "rejected")',
            'and not result.get("diagnostics") else "rejected")',
            "test_01_spacing_candidate_is_not_approval", "Z2_UNCHECKED_SPACING_MUST_REJECT"),
        Withdrawal("W_COLLISION", checker,
            "        if _intersection(a['rect'], b['rect']):",
            "        if False and _intersection(a['rect'], b['rect']):",
            "test_07_checker_does_not_call_constructor_or_trust_diagnostics", "Z2_COLLISION_TOOTH"),
        Withdrawal("W_OUTER_CONTAINMENT", checker,
            "        if _has_area_outside_polygon(r, polygon):",
            "        if False and _has_area_outside_polygon(r, polygon):",
            "test_08_wall_and_obstacle_containment", "Z2_WALL_TOOTH"),
        Withdrawal("W_RC_CONTAINMENT", checker,
            "            if _intersection(r, o['rect']):",
            "            if False and _intersection(r, o['rect']):",
            "test_08_wall_and_obstacle_containment", "Z2_RC_TOOTH"),
        Withdrawal("W_MAIN_CONTINUITY", checker,
            "            if [rect[b],rect[b+2]] not in expected:",
            "            if False and [rect[b],rect[b+2]] not in expected:",
            "test_09_hole_cannot_cut_a_main", "Z2_MAIN_CONTINUITY_TOOTH"),
        Withdrawal("W_MARK_SOURCE", checker,
            "                if m.get('at') not in marks or rect[b]!=m.get('at',0)-p['w']//2:",
            "                if False and (m.get('at') not in marks or rect[b]!=m.get('at',0)-p['w']//2):",
            "test_02_floating_member_has_no_source", "Z2_MARK_NOT_ON_INPUT_JIG"),
        Withdrawal("W_SPACING", checker,
            "    for violation in _spacing_failures(polygon, panel_obstacles, members, main_index, M - w, min_piece):",
            "    for violation in []:  # source withdrawal: spacing obligation",
            "test_01_spacing_candidate_is_not_approval", "G_SECONDARY_SPACING"),
        Withdrawal("W_R43", checker,
            "            failures.extend(_r43(source,view,derived))",
            "            pass  # source withdrawal: complete independent R43 stage",
            "test_10_bearing_is_exact_and_from_real_members", "Z2_BEARING_TOOTH"),
        Withdrawal("W_MEMBER_CAPACITY", checker, capacity,
            "        if label!='MEMBERS' and value>limit: fail('Z2_CAPACITY_'+label,count=value,limit=limit)",
            "test_16_all_member_and_panel_limits_are_independent", "Z2_MEMBER_CAPACITY_TOOTH"),
        Withdrawal("W_PANEL_CAPACITY", checker, capacity,
            "        if label!='PANELS' and value>limit: fail('Z2_CAPACITY_'+label,count=value,limit=limit)",
            "test_16_all_member_and_panel_limits_are_independent", "Z2_PANEL_CAPACITY_TOOTH"),
        Withdrawal("W_SEAM_CAPACITY", checker,
            "        if len(got)>limits['seams_per_axis']:",
            "        if False and len(got)>limits['seams_per_axis']:",
            "test_16_all_member_and_panel_limits_are_independent", "Z2_SEAM_CAPACITY_TOOTH"),
        Withdrawal("W_NONE_P182_ROUTE", PACKAGE + "/generator.py",
            '        switches.update(("no_sliver", "no_seam_retreat", "no_main_band_depth"))',
            '        switches.update(("no_sliver", "no_seam_retreat"))',
            "test_19_none_disables_all_three_retreat_routes", "Z2_P182_ROUTE_DISABLED"),
        Withdrawal("W_P182_PREFERENCE_REFUSAL", checker,
            "                fail('Z2_P182_PREFERENCE_UNVERIFIED',category='unsupported',\n"
            "                     detail='Candidate belongs to the independently derived set; earlier candidate feasibility remains unproved.')",
            "                pass  # source withdrawal: conservative P182 refusal",
            "test_21_unverified_p182_preference_must_reject", "Z2_P182_PREFERENCE_REFUSAL_CODE"),
        Withdrawal("W_ORDERED_ORIGINAL_VALUE", PACKAGE + "/generator.py",
            "        members=members, policy_a_members=baseline, panels=panels,",
            "        members=([dict(members[0], rect=[members[0]['rect'][0]+1, *members[0]['rect'][1:]]),\n"
            "                  *members[1:]] if members else members),\n"
            "        policy_a_members=baseline, panels=panels,",
            "test_04_all_original_oracles_are_ordered_special_cases", "Z2_ORDERED_ORIGINAL_SPECIAL_CASE"),
        Withdrawal("W_CHECKER_BARE_RELATIVE_IMPORT", "tests/test_r03_composition.py",
            '                modules = [node.module or ""]\n'
            "                if node.level and node.module is None:\n"
            '                    modules = ["." * node.level + name.name for name in node.names]\n',
            '                modules = [node.module or ""]\n',
            "test_22_checker_independence_checks_bare_relative_imports", "Z2_CHECKER_INDEPENDENCE"),
        Withdrawal("W_SOURCE_KIND", checker,
            "        elif m['kind'] not in ('boundary','opening_header','opening_trimmer'):\n            fail('Z2_MEMBER_SOURCE_KIND',member=m['id'],kind=m['kind'])",
            "        elif m['kind'] not in ('boundary','opening_header','opening_trimmer'):\n            pass  # source withdrawal: undocumented generation kind",
            "off-jig-as-doubling", "Z2_ADVERSARIAL_off-jig-as-doubling", True),
        Withdrawal("W_MAIN_POSITION", checker,
            "        if actual_shift!=expected_shift:",
            "        if False and actual_shift!=expected_shift:",
            "arbitrary-main-shift", "Z2_ADVERSARIAL_arbitrary-main-shift", True),
        Withdrawal("W_PANEL_IDENTITY", checker,
            "        failures.extend(_panel_keys(source,view,derived))",
            "        pass  # source withdrawal: panel identity obligations",
            "panel-key-spoof", "Z2_ADVERSARIAL_panel-key-spoof", True),
        Withdrawal("W_EXACT_MEMBER_SCHEMA", checker,
            "                    or any(key in member and type(member[key]) is not int for key in integers)",
            "                    or False  # source withdrawal: exact integer member fields",
            "boolean-member-id", "Z2_ADVERSARIAL_boolean-member-id", True),
        Withdrawal("W_MOVED_REPORT", checker,
            "            fail('Z2_MOVED_REPORT',axis=name,expected=expected_move,got=got_move)",
            "            pass  # source withdrawal: exact retreat record",
            "fake-moved-marker", "Z2_ADVERSARIAL_fake-moved-marker", True),
        Withdrawal("W_BOUNDARY_EXTENSION_COVERAGE", checker,
            "                fixed_parts.append(rect)",
            "                pass  # restore the fixed-segment-only false positive",
            "test_20_true_boundary_extension_is_coverage_not_a_main_end_stop", "Z2_TRUE_EXTENSION_COVERAGE"),
        Withdrawal("W_ROLE_POLICY", checker,
            "            failures.extend(_role_policy(source,view,derived,columns))",
            "            pass  # source withdrawal: construction role provenance",
            "custom5-jig-role", "Z2_ADVERSARIAL_custom5-jig-role", True),
    ]


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _copy_tree(destination):
    (destination / "tests").mkdir(parents=True)
    shutil.copytree(ROOT / PACKAGE, destination / PACKAGE,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
    shutil.copyfile(ROOT / "tests/test_r03_composition.py", destination / "tests/test_r03_composition.py")
    reference = destination / REFERENCE
    reference.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / REFERENCE, reference)


def _text(value):
    if value is None:
        return ""
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value


def _child(item, root, evidence, phase):
    attack_report = evidence / (phase + ".attack.json")
    if item.adversarial:
        command = [sys.executable, "-B", "-m", "r03_composition.adversarial",
                   "--case", item.test, "--out", str(attack_report)]
    else:
        command = [sys.executable, "-B", "-m", "unittest", "-v",
                   "test_r03_composition.R03CompositionTests." + item.test]
    environment = dict(os.environ, PYTHONPATH=str(root / "tests"), PYTHONDONTWRITEBYTECODE="1")
    record = dict(phase=phase, command=command, command_text=shlex.join(command), cwd=str(root),
                  environment={key: environment[key] for key in ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE")},
                  timeout_seconds=TIMEOUT_SECONDS, source_sha256=_sha((root / item.path).read_bytes()),
                  returncode=None, timed_out=False)
    try:
        process = subprocess.run(command, cwd=root, env=environment, text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT_SECONDS)
        record.update(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr)
    except subprocess.TimeoutExpired as exc:
        record.update(timed_out=True, stdout=_text(exc.stdout), stderr=_text(exc.stderr))
    if attack_report.exists():
        record["adversarial_report"] = json.loads(attack_report.read_text(encoding="utf-8"))
    (evidence / (phase + ".stdout.txt")).write_text(record["stdout"], encoding="utf-8")
    (evidence / (phase + ".stderr.txt")).write_text(record["stderr"], encoding="utf-8")
    (evidence / (phase + ".json")).write_text(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return record


def _is_expected_red(item, record):
    output = record["stdout"] + "\n" + record["stderr"]
    infrastructure = ("SyntaxError:", "ImportError:", "ModuleNotFoundError:", "_FailedTest", "IndentationError:")
    if (record["timed_out"] or record["returncode"] != 1 or "AssertionError" not in output
            or item.marker not in output or any(marker in output for marker in infrastructure)):
        return False
    if item.adversarial:
        # adversarial.py converts checker exceptions to an assertion to print
        # useful diagnostics; that path must still never qualify as a kill.
        report = record.get("adversarial_report", {})
        return report.get("status") == "missed" and report.get("baseline") == [] and report.get("caught") is False
    return True


def run_one(item, output):
    evidence = output / item.name
    evidence.mkdir()
    report = dict(name=item.name, source_path=item.path, marker=item.marker, test=item.test,
                  adversarial=item.adversarial, official_receipt=False,
                  replacement={"before": item.before, "after": item.after}, phases=[], status="blocked")
    with tempfile.TemporaryDirectory(prefix="r03-z2-withdrawal-") as temporary:
        root = Path(temporary)
        _copy_tree(root)
        source = root / item.path
        before = source.read_bytes()
        anchor, replacement = item.before.encode(), item.after.encode()
        report["source_before_sha256"] = _sha(before)
        if before.count(anchor) != 1:
            report.update(reason="exact_source_anchor_not_unique", occurrences=before.count(anchor))
        else:
            mutant = before.replace(anchor, replacement, 1)
            report["source_after_sha256"] = _sha(mutant)
            try:
                compile(mutant, str(source), "exec")
            except (SyntaxError, ValueError) as exc:
                report.update(reason="mutation_did_not_compile", detail=str(exc))
            else:
                baseline = _child(item, root, evidence, "before")
                report["phases"].append(baseline)
                if baseline["timed_out"] or baseline["returncode"] != 0:
                    report["reason"] = "baseline_not_green"
                else:
                    source.write_bytes(mutant)
                    try:
                        red = _child(item, root, evidence, "withdrawn")
                        report["phases"].append(red)
                    finally:
                        source.write_bytes(before)
                    restored = _child(item, root, evidence, "restored")
                    report["phases"].append(restored)
                    report["source_restored_sha256"] = _sha(source.read_bytes())
                    report["triplet"] = [baseline["returncode"], red["returncode"], restored["returncode"]]
                    if red["timed_out"] or restored["timed_out"]:
                        report.update(status="blocked", reason="child_timeout")
                    elif restored["returncode"] != 0 or report["source_restored_sha256"] != report["source_before_sha256"]:
                        report.update(status="harness_failure", reason="restore_not_identical_green")
                    elif _is_expected_red(item, red):
                        report.update(status="killed", reason="exact_assertion_0_1_0")
                    else:
                        report.update(status="survived" if red["returncode"] == 0 else "harness_failure",
                                      reason="missing_exact_expected_assertion")
    (evidence / "record.json").write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new output directory; existing evidence is never overwritten")
    parser.add_argument("--case", action="append", choices=[row.name for row in catalog()])
    options = parser.parse_args(argv)
    output = options.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    selected = [row for row in catalog() if not options.case or row.name in options.case]
    rows = []
    for item in selected:
        row = run_one(item, output)
        rows.append(row)
        print(json.dumps({key: row.get(key) for key in ("name", "status", "reason", "triplet")}, ensure_ascii=False), flush=True)
    summary = dict(schema="r03-composition-source-withdrawals/1", official_receipt=False,
                   receipt_producer="Mutation evidence workflow only; this file is a local diagnostic",
                   timeout_seconds_per_child=TIMEOUT_SECONDS, count=len(rows),
                   ok=bool(rows) and all(row["status"] == "killed" and row["triplet"] == [0, 1, 0] for row in rows),
                   results=[{key: row.get(key) for key in ("name", "status", "reason", "triplet",
                            "source_path", "source_before_sha256", "source_after_sha256", "source_restored_sha256")} for row in rows])
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(ok=summary["ok"], count=summary["count"], summary=str(output / "summary.json")), ensure_ascii=False), flush=True)
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
