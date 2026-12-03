#!/usr/bin/env python3
"""Replay five L4 inventory withdrawals with one named unittest per phase.

Use an isolated checkout and a new --out directory. This diagnostic temporarily
changes only the scanner, restores its exact bytes, and creates no CI receipt.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'tests/diagnostics/l4_fixture_inventory.py'
TEST = 'tests/test_l4_fixture_inventory.py'
WITHDRAWALS = (
    ('L4_INVENTORY_NATIVE_DEPENDENCY_NOT_FOUND',
     "return 'mutable_native_subtraction'", "return 'fixed_named_native_cohort'",
     'FixtureInventory.test_native_canvas_and_mutation_dependencies_are_found',
     'L4_INVENTORY_ALL_THREE_DEPENDENCY_KINDS', "(path='test_native.py')"),
    ('L4_INVENTORY_MISSING_BLOB_MISREPORTED_ZERO',
     'return None if unavailable else changed', 'return changed',
     'FixtureInventory.test_missing_historical_blob_is_unknown_instead_of_unchanged',
     'L4_INVENTORY_MISSING_BLOB_IS_NOT_ZERO', ''),
    ('L4_INVENTORY_SHALLOW_MISREPORTED_ZERO',
     "'file_changes': None, 'commits': None", "'file_changes': 0, 'commits': None",
     'FixtureInventory.test_shallow_history_is_unknown_instead_of_zero',
     'L4_INVENTORY_SHALLOW_IS_NOT_ZERO', ''),
    ('L4_INVENTORY_UNTOUCHED_SCOPE_OVERCOUNTED',
     "if body(commit) != body(commit + '^'):", 'if True:',
     'FixtureInventory.test_history_counts_only_the_function_that_changed',
     'L4_INVENTORY_UNTOUCHED_SCOPE_NOT_OVERCOUNTED', ''),
    ('L4_INVENTORY_PARTIAL_RESULT_ACCEPTED',
     "    return (not report['read_failures']\n"
     "            and all(h['status'] == 'complete' for h in report['file_histories'].values())\n"
     "            and all(pr['status'] == 'read' for pr in report['pull_requests']))",
     "    return not report['read_failures']",
     'FixtureInventory.test_partial_inventory_never_reports_success',
     'L4_INVENTORY_SHALLOW_IS_NOT_SUCCESS', ''),
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run(output, label, case):
    command = [sys.executable, '-B', TEST, case]
    result = subprocess.run(command, cwd=ROOT, capture_output=True)
    raw = {}
    for name, data in (('stdout', result.stdout), ('stderr', result.stderr)):
        filename = label + '.' + name + '.log'
        (output / filename).write_bytes(data)
        raw[name] = filename
        raw[name + '_sha256'] = sha256(data)
    text = (result.stdout + result.stderr).decode('utf-8', 'replace')
    failures = []
    for method, namespace, detail in re.findall(r'^FAIL: (\w+) \(([^)\n]+)\)([^\n]*)$', text, re.M):
        # unittest before Python 3.11 printed the class, newer versions include
        # the method in the qualified name. Both identify the same exact case.
        identity = namespace if namespace.endswith('.' + method) else namespace + '.' + method
        failures.append({'method': method, 'identity': identity, 'detail': detail.strip()})
    return {
        'command': command, 'cwd': str(ROOT), 'exit': result.returncode,
        'tests': [int(n) for n in re.findall(r'^Ran (\d+) tests? in ', text, re.M)],
        'failures': failures, 'errors': re.findall(r'^ERROR: (.+)$', text, re.M),
        'summaries': re.findall(r'^(?:OK|FAILED)(?: \([^\n]*\))?$', text, re.M),
        'skipped': bool(re.search(r'\bskipped(?:=|\s)', text)),
        'source_sha256': sha256((ROOT / SOURCE).read_bytes()), **raw,
    }, text


def assert_green(record, identity, phase):
    require(record['exit'] == 0 and record['tests'] == [1], identity + ': ' + phase + ' must run one test and exit 0')
    require(not record['failures'] and not record['errors'] and not record['skipped'],
            identity + ': ' + phase + ' has failures, errors or skips')
    require(record['summaries'] == ['OK'], identity + ': ' + phase + ' is not an unconditional green')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='new output directory; existing paths are rejected')
    parser.add_argument('--only', choices=[row[0] for row in WITHDRAWALS])
    args = parser.parse_args()
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    path = ROOT / SOURCE
    original = path.read_bytes()
    tests = (ROOT / TEST).read_bytes()
    (output / 'scanner.original.py').write_bytes(original)
    report = {
        'schema': 'geometry-l4-inventory-withdrawals/1', 'formal_acceptance': False,
        'root': str(ROOT), 'source': SOURCE, 'source_sha256': sha256(original),
        'test': TEST, 'test_sha256': sha256(tests),
        'runner_sha256': sha256(Path(__file__).read_bytes()), 'rows': [],
    }
    try:
        for identity, anchor, replacement, case, marker, detail in WITHDRAWALS:
            if args.only and args.only != identity:
                continue
            require(path.read_bytes() == original, identity + ': source changed before withdrawal')
            source = original.decode('utf-8')
            require(source.count(anchor) == 1, identity + ': exact anchor must occur once')
            changed = source.replace(anchor, replacement, 1)
            patch = ''.join(difflib.unified_diff(source.splitlines(True), changed.splitlines(True),
                                                fromfile='a/' + SOURCE, tofile='b/' + SOURCE))
            patch_name = identity + '.patch'
            (output / patch_name).write_bytes(patch.encode('utf-8'))
            row = {'id': identity, 'path': SOURCE, 'case': case, 'marker': marker,
                   'expected_failure': {'method': case.rsplit('.', 1)[1],
                                        'identity': '__main__.' + case, 'detail': detail},
                   'anchor': anchor, 'replacement': replacement, 'patch': patch_name,
                   'patch_sha256': sha256(patch.encode('utf-8')),
                   'withdrawn_sha256': sha256(changed.encode('utf-8')), 'runs': []}
            report['rows'].append(row)
            try:
                before, _ = run(output, identity + '-before', case)
                row['runs'].append(before)
                assert_green(before, identity, 'before')
                path.write_bytes(changed.encode('utf-8'))
                bad, text = run(output, identity + '-withdrawn', case)
                row['runs'].append(bad)
                require(bad['exit'] == 1 and bad['tests'] == [1], identity + ': withdrawal must run one test and exit 1')
                require(not bad['errors'] and not bad['skipped'], identity + ': withdrawal has errors or skips')
                require(bad['summaries'] == ['FAILED (failures=1)'], identity + ': withdrawal has an unexpected outcome')
                require(bad['failures'] == [row['expected_failure']], identity + ': wrong or multiple failing cases')
                require('AssertionError:' in text and marker in text.rsplit('AssertionError:', 1)[1],
                        identity + ': intended assertion marker missing')
                require(not re.search(r'ImportError|ModuleNotFoundError|SyntaxError|FileNotFoundError', text),
                        identity + ': setup red')
            finally:
                path.write_bytes(original)
            restored, _ = run(output, identity + '-restored', case)
            row['runs'].append(restored)
            assert_green(restored, identity, 'restored')
            require(path.read_bytes() == original, identity + ': restored bytes differ')
            row['restored_sha256'] = sha256(path.read_bytes())
            row['exits'] = [record['exit'] for record in row['runs']]
            require(row['exits'] == [0, 1, 0], identity + ': expected 0/1/0')
        require((ROOT / TEST).read_bytes() == tests, 'L4_INVENTORY_WITHDRAWALS_TEST_BYTES_CHANGED')
        report['passed'] = True
    except BaseException as error:
        report.update(passed=False, error=type(error).__name__ + ': ' + str(error))
        raise
    finally:
        path.write_bytes(original)
        report['restored_sha256'] = sha256(path.read_bytes())
        (output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': report['passed'], 'report': str(output / 'report.json'),
                      'rows': [{'id': row['id'], 'exits': row['exits']} for row in report['rows']]}))


if __name__ == '__main__':
    main()
