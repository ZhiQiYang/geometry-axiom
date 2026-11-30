"""Bounded W7 research scan, golden producer and real isolated withdrawals.

The stdout/manifest records real commands, exits and unchanged source hashes.
No CI count, cost, mutation ledger or historical golden is written here.
"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"tests"))
from r03_composition.api import evaluate
from r03_composition.beam_cases import named_cases, scan_cases

POLICY = "927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15"


def digest(value):
    return hashlib.sha256(value).hexdigest()


def source_hashes():
    paths = [ROOT/"tests/test_r03_beam_oracle.py", ROOT/"tests/test_r03_beam_native.py",
             ROOT/"tests/diagnostics/r03_beam_evidence.py",
             *(ROOT/"tests/r03_composition").glob("beam_*.py"), ROOT/"tests/r03_composition/api.py"]
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sorted(paths)}


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+"\n", encoding="utf-8")


def scan(output):
    before = source_hashes()
    results, counts = [], Counter()
    for item in scan_cases():
        result = evaluate(item["input"])
        codes = sorted({f["code"] for f in result.get("diagnostics", [])+result.get("independent_failures", [])})
        row = dict(id=item["id"], input=item["input"], status=result["status"], codes=codes,
                   count=len(result.get("members", [])), result=result)
        results.append(row)
        counts[result["status"]] += 1
        for code in codes:
            counts[code] += 1
    if len({r["id"] for r in results}) != len(results) or source_hashes() != before:
        raise AssertionError("W7_SCAN_COMPLETENESS_OR_SOURCE_CHANGED")
    output.mkdir(parents=True, exist_ok=False)
    (output/"rows.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True)+"\n" for row in results), encoding="utf-8")
    report = dict(schema="w7-research-scan/1", complete=True, cases=len(results), counts=dict(sorted(counts.items())),
                  stepMillimetres=1, product_authorized=False, native_world_validation="separate-native-suite",
                  sources=before, rows_sha256=digest((output/"rows.jsonl").read_bytes()))
    write_json(output/"manifest.json", report)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))


def golden(path):
    rows = []
    for item in named_cases():
        result = evaluate(item["input"])
        rows.append(dict(id=item["id"], input=item["input"], status=result["status"],
                         codes=sorted({f["code"] for f in result.get("diagnostics", [])+result.get("independent_failures", [])}),
                         **{k: deepcopy(result.get(k)) for k in ("members", "seams", "marks", "mark_sources", "components", "beam")}))
    write_json(path, dict(schema="w7-beam-golden/1", policyFingerprint=POLICY, producer="tests/diagnostics/r03_beam_evidence.py --golden", cases=rows))
    print(json.dumps(dict(golden=str(path), bytes=path.stat().st_size, sha256=digest(path.read_bytes()), cases=len(rows)), sort_keys=True))


WITHDRAWALS = [
    dict(id="W7_ORACLE_HALF_OPEN_LAYER", file="tests/r03_composition/beam_oracle.py",
         before='timber = max(z+t, o["bottom_z"]) < min(z+t+h, o["top_z"])',
         after='timber = max(z+t, o["bottom_z"]) <= min(z+t+h, o["top_z"])',
         test="test_09_clear_beam_and_explicit_lower_finish_do_not_rephase", marker="W7_CLEAR_BEAM_VALID"),
    dict(id="W7_ORACLE_GLOBAL_JIG", file="tests/r03_composition/beam_oracle.py",
         before='at = anchor+sign*delta\n', after='at = anchor+sign*delta+1\n',
         test="test_01_known_split_and_ordered_values", marker="W7_INDEPENDENT_SPLIT_VALID"),
    dict(id="W7_CHECKER_ANCHOR", file="tests/r03_composition/beam_checker.py",
         before='output.get("mark_sources") == [marks[s] for s in sorted(actual_marks) if s in marks]', after='True',
         test="test_06_checker_rejects_geometry_and_source_pollution", marker="W7_CHECKER_NEGATIVE_CONTROL"),
    dict(id="W7_CHECKER_BEAM_REPORT", file="tests/r03_composition/beam_checker.py",
         before='output.get("beam") == expected_beam', after='True',
         test="test_06_checker_rejects_geometry_and_source_pollution", marker="W7_CHECKER_NEGATIVE_CONTROL"),
    dict(id="W7_CHECKER_EXACT_R43", file="tests/r03_composition/beam_checker.py",
         before='ld >= threshold and rd >= threshold', after='True',
         test="test_10_exact_bearing_threshold_is_not_rounded", marker="W7_R43_RATIONAL_THRESHOLD"),
    dict(id="W7_RELATIVE_IMPORT_GUARD", file="tests/test_r03_beam_oracle.py",
         before='imports = [node.module or "", *(name.name for name in node.names)]', after='imports = [node.module or ""]',
         test="test_07_checker_import_independence_including_relative_import", marker="W7_RELATIVE_IMPORT_NEGATIVE_CONTROL"),
]


def withdrawals(output):
    before = source_hashes()
    output.mkdir(parents=True, exist_ok=False)
    records = []
    with tempfile.TemporaryDirectory(prefix="w7-oracle-withdrawals-") as directory:
        stage = Path(directory)
        shutil.copytree(ROOT/"tests/r03_composition", stage/"tests/r03_composition", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copy2(ROOT/"tests/test_r03_beam_oracle.py", stage/"tests/test_r03_beam_oracle.py")
        target = stage/"geometry-core/framing-template/oracle/framing_oracle.py"
        target.parent.mkdir(parents=True)
        shutil.copy2(ROOT/"geometry-core/framing-template/oracle/framing_oracle.py", target)
        for item in WITHDRAWALS:
            source = stage/item["file"]
            original = source.read_bytes()
            anchor = item["before"].encode()
            if original.count(anchor) != 1:
                raise AssertionError("W7_WITHDRAWAL_UNIQUE_ANCHOR: "+item["id"])
            runs = []
            try:
                for phase in ("baseline", "withdrawn", "restored"):
                    source.write_bytes(original.replace(anchor, item["after"].encode()) if phase == "withdrawn" else original)
                    command = [sys.executable, "-B", "tests/test_r03_beam_oracle.py", "BeamOracle."+item["test"], "-v"]
                    result = subprocess.run(command, cwd=stage, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
                    log_name = item["id"]+"-"+phase+".log"
                    (output/log_name).write_text(result.stdout, encoding="utf-8")
                    expected = 1 if phase == "withdrawn" else 0
                    valid = result.returncode == expected
                    if phase == "withdrawn":
                        valid = valid and re.search(r"^FAIL: "+re.escape(item["test"])+r"\b", result.stdout, re.M) is not None
                        # unittest's assertEqual can put the marker after a
                        # multi-line diff. Only the exception block counts;
                        # a matching label in traceback source cannot pass.
                        exceptions = re.findall(r"^AssertionError:[\s\S]*?(?=\n\n|\Z)", result.stdout, re.M)
                        valid = valid and any(item["marker"] in block for block in exceptions)
                        valid = valid and "ERROR:" not in result.stdout and "errors=" not in result.stdout
                    runs.append(dict(phase=phase, command=command, cwd=str(stage), exit=result.returncode,
                                     log=log_name, log_sha256=digest(result.stdout.encode()), valid=bool(valid)))
                    if not valid:
                        write_json(output/"failed.json", dict(item=item, runs=runs))
                        raise AssertionError("W7_WITHDRAWAL_NOT_NAMED: "+item["id"]+":"+phase)
            finally:
                source.write_bytes(original)
            records.append(dict(id=item["id"], file=item["file"], source_sha256=digest(original),
                                restored_sha256=digest(source.read_bytes()), test=item["test"], marker=item["marker"], runs=runs))
            print(item["id"]+" 0/1/0 "+item["marker"], flush=True)
    if source_hashes() != before:
        raise AssertionError("W7_WITHDRAWAL_REAL_TREE_CHANGED")
    write_json(output/"manifest.json", dict(schema="w7-oracle-withdrawals/1", complete=True, sources=before, records=records))


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--scan", type=Path)
    group.add_argument("--golden", type=Path)
    group.add_argument("--withdrawals", type=Path)
    args = parser.parse_args()
    if args.scan:
        scan(args.scan)
    elif args.golden:
        golden(args.golden)
    else:
        withdrawals(args.withdrawals)


if __name__ == "__main__":
    main()
