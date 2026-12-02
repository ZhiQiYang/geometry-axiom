#!/usr/bin/env python3
"""Fixed L1 command profiles and strict result adjudication (stdlib only).

This module never executes a shell or trusts an ok:true field supplied by a test.
The outer supervisor must run every argv with its separate candidate UID, an
allowlisted environment, timeouts, bounded captured output and process cleanup.
It must also validate the command's registry binding and immutable judge source.
An assertion reporter is evidence of what tests reported, not proof that a
malicious test cannot lie or monkeypatch its own language runtime.
"""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
import re
import sys


class RunnerError(ValueError):
    def __init__(self, code, detail=''):
        self.code = code
        super().__init__(code + (': ' + str(detail) if detail else ''))


def require(value, code, detail=''):
    if not value:
        raise RunnerError(code, detail)


def strict_json(value):
    def pairs(rows):
        result = {}
        for key, item in rows:
            require(key not in result, 'L1_RESULT_DUPLICATE_KEY', key)
            result[key] = item
        return result
    try:
        return json.loads(value, object_pairs_hook=pairs,
                          parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except (ValueError, TypeError) as exc:
        if isinstance(exc, RunnerError):
            raise
        raise RunnerError('L1_RESULT_JSON', exc) from exc


def count(value, key):
    item = value.get(key)
    require(type(item) is int and item >= 0, 'L1_RESULT_COUNT', key)
    return item


TARGETS = {
    'python-unittest': re.compile(r'tests/(?:[A-Za-z0-9_-]+/)*test_[A-Za-z0-9_]+\.py\Z'),
    'node-test': re.compile(r'tests/(?:[A-Za-z0-9_-]+/)*test_[A-Za-z0-9_-]+\.(?:js|cjs|mjs)\Z'),
    'canvas-module': re.compile(r'P[0-9]+[A-Za-z0-9]*\Z'),
}
TIMEOUTS = {'python-unittest': 1200, 'node-test': 300, 'canvas-module': 1200}
BUILD_NEEDS = frozenset({'core', 'bridge', 'model-base', 'integrity', 'gdi', 'engjson', 'pf3-algorithm'})


def build_command(profile, target, root, judge_dir, *, binary_env=None, chrome=None):
    """Return only trusted argv/cwd/environment additions; callers supply clean HOME.

    binary_env is supervisor-computed (never read from a manifest). Fixed build
    requirements are obtained from verified registry fragments by the caller.
    The caller may shorten, but must not extend, these profile deadlines.
    """
    require(profile in TARGETS and type(target) is str and TARGETS[profile].fullmatch(target),
            'L1_COMMAND_PROFILE_TARGET')
    root, judge_dir = Path(root).resolve(), Path(judge_dir).resolve()
    require(judge_dir != root and root not in judge_dir.parents, 'L1_JUDGE_IN_CANDIDATE')
    env = {'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1'}
    allowed = {'GEOMETRY_TEST_BRIDGE', 'GEOMETRY_BRIDGE', 'GEOMETRY_MODEL_BASE',
               'GEOMETRY_TEST_CORE', 'GEOMETRY_TEST_INTEGRITY', 'GEOMETRY_ENGINEERING_BRIDGE',
               'GEOMETRY_TEST_GDI_HARNESS', 'GEOMETRY_TEST_ENGINEERING_JSON',
               'GEOMETRY_TEST_PF3_ALGORITHM'}
    for key, value in (binary_env or {}).items():
        require(key in allowed and type(value) is str and Path(value).is_absolute(),
                'L1_BINARY_ENV', key)
        env[key] = value
    if profile != 'canvas-module':
        path = root / target
        require(path.is_file() and not path.is_symlink() and path.resolve() == path,
                'L1_COMMAND_TARGET_PATH', target)
    if profile == 'python-unittest':
        argv = [sys.executable, '-I', '-B', str(judge_dir / 'intake_python_runner.py'), str(root), str(root / target)]
    elif profile == 'node-test':
        argv = ['node', '--test', '--test-reporter', str(judge_dir / 'intake_node_reporter.cjs'), str(root / target)]
    else:
        require(chrome is not None and Path(chrome).is_absolute(), 'L1_CHROMIUM_REQUIRED')
        env.update({'GEOMETRY_CANVAS_MODULE_ONLY': '1', 'GEOMETRY_CANVAS_MODULE': target,
                    'GEOMETRY_TEST_URL': 'http://127.0.0.1:18839/', 'GEOMETRY_CHROME': str(chrome),
                    'GEOMETRY_CHROME_FLAGS': '--no-sandbox', 'GEOMETRY_CDP_PORT': '9333'})
        argv = [sys.executable, '-I', '-B', str(judge_dir / 'intake_canvas_runner.py'), str(root)]
    return {'argv': argv, 'cwd': str(root), 'env': env, 'timeout': TIMEOUTS[profile],
            'profile': profile, 'target': target}


def verify_invocation(record, driver, command):
    """Cross-check supervisor argv, driver argv and deadline without any I/O.

    The root-owned outer command is the authority for workspace, interpreter and
    judge directory. Replay may run on another host, so these Linux paths are
    checked lexically, never resolved or opened. The caller must separately bind
    needs and timeout to the reconstructed immutable registry for this step.
    This proves consistency of the captured invocation, not honesty of tests.
    """
    require(type(record) is dict and type(driver) is dict and type(command) is dict
            and set(command) == {'profile', 'target'}, 'L1_INVOCATION_SHAPE')
    profile, target = command['profile'], command['target']
    require(type(profile) is str and profile in TARGETS and type(target) is str
            and TARGETS[profile].fullmatch(target), 'L1_INVOCATION_PROFILE_TARGET')
    outer = record.get('command')
    require(type(outer) is list and len(outer) == 9
            and all(type(value) is str and value and not re.search(r'[\x00-\x1f\x7f]', value)
                    for value in outer), 'L1_INVOCATION_OUTER_ARGV')
    require(outer[1:3] == ['-I', '-B'] and outer[4:6] == [profile, target]
            and driver.get('profile') == profile and driver.get('target') == target,
            'L1_INVOCATION_OUTER_ARGV')

    def absolute_path(value):
        path = PurePosixPath(value)
        require(path.is_absolute() and not value.startswith('//') and '\\' not in value
                and '..' not in path.parts and str(path) == value, 'L1_INVOCATION_PATH', value)
        return path

    python = absolute_path(outer[0])
    driver_path = absolute_path(outer[3])
    workspace = absolute_path(outer[6])
    judge_dir = driver_path.parent
    require(re.fullmatch(r'python(?:3(?:\.[0-9]+)?)?', python.name)
            and driver_path.name == 'intake_test_driver.py', 'L1_INVOCATION_OUTER_ARGV')
    require(str(workspace) != '/' and judge_dir != workspace and workspace not in judge_dir.parents
            and python != workspace and workspace not in python.parents, 'L1_INVOCATION_PATH')

    needs = record.get('needs')
    require(type(needs) is list and all(type(value) is str for value in needs)
            and len(needs) == len(set(needs)) and set(needs) <= BUILD_NEEDS
            and strict_json(outer[7]) == needs and driver.get('needs') == needs,
            'L1_INVOCATION_NEEDS')
    timeout = record.get('timeout')
    require(type(timeout) is int and 0 < timeout <= TIMEOUTS[profile]
            and type(driver.get('timeout')) is int and driver['timeout'] == timeout
            and outer[8] == str(timeout), 'L1_INVOCATION_TIMEOUT')
    if profile == 'python-unittest':
        expected = [str(python), '-I', '-B', str(judge_dir / 'intake_python_runner.py'),
                    str(workspace), str(workspace / target)]
    elif profile == 'node-test':
        expected = ['node', '--test', '--test-reporter', str(judge_dir / 'intake_node_reporter.cjs'),
                    str(workspace / target)]
    else:
        expected = [str(python), '-I', '-B', str(judge_dir / 'intake_canvas_runner.py'), str(workspace)]
    require(type(driver.get('argv')) is list and driver['argv'] == expected
            and record.get('executed') == driver['argv'], 'L1_INVOCATION_EXECUTED')
    return {'matched': True, 'workspace': str(workspace), 'judge_dir': str(judge_dir),
            'timeout': timeout, 'needs': list(needs)}


def _normalize_counts(report, exit_code, failures, *, total=None, passed=None, failed=None, skipped=None):
    total = count(report, 'total') if total is None else total
    passed = count(report, 'passed') if passed is None else passed
    failed = count(report, 'failed') if failed is None else failed
    skipped = count(report, 'skipped') if skipped is None else skipped
    run = count(report, 'run') if 'run' in report else total
    require(total > 0 and run == total and passed + failed + skipped == total,
            'L1_RESULT_COUNTS_INCONSISTENT')
    require(skipped == 0, 'L1_RESULT_SKIP')
    require(exit_code == (1 if failed else 0), 'L1_RESULT_EXIT_CODE')
    require(failed == len(failures), 'L1_RESULT_FAILURE_COUNT')
    return {'completed': True, 'exit_code': exit_code, 'total': total, 'run': run,
            'passed': passed, 'failed': failed, 'skipped': skipped, 'failures': failures}


def parse_python(report, raw_log, exit_code):
    """Bind markers to the same unittest FAIL block's actual exception text."""
    if isinstance(report, str):
        report = strict_json(report)
    require(type(report) is dict and type(raw_log) is str, 'L1_PYTHON_RESULT_SHAPE')
    require(not report.get('import_error') and not report.get('no_tests'), 'L1_PYTHON_IMPORT_OR_EMPTY')
    for key in ('blocked_by_error', 'extra_errors', 'expected_failed', 'explicit_skipped', 'unrun_skipped'):
        require(count(report, key) == 0, 'L1_PYTHON_SETUP_SKIP_OR_ERROR', key)
    for key in ('expected_failures', 'skip_items'):
        require(report.get(key) == [], 'L1_PYTHON_SETUP_SKIP_OR_ERROR', key)
    require(report.get('skip_reasons') == {}, 'L1_PYTHON_SETUP_SKIP_OR_ERROR', 'skip_reasons')
    rows = report.get('failures')
    require(type(rows) is list, 'L1_PYTHON_FAILURE_ROWS')
    # TextTestRunner inserts the first docstring line between the identity and
    # separator. It is a description, never part of the assertion exception.
    blocks = {}
    headers = list(re.finditer(r'^={70}\n(FAIL|ERROR): ([^\n]+)\n(?:[^\n]*\n)?-{70}\n', raw_log, re.M))
    for i, header in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(raw_log)
        block = raw_log[header.end():end]
        block = re.split(r'^-{70}\nRan \d+ tests? in ', block, maxsplit=1, flags=re.M)[0]
        identity = re.fullmatch(r'\S+ \(([^)]+)\)(.*)', header.group(2))
        require(identity is not None, 'L1_PYTHON_FAIL_ID', header.group(2))
        test_id = identity.group(1) + identity.group(2)
        require(test_id not in blocks, 'L1_PYTHON_DUPLICATE_FAIL', test_id)
        blocks[test_id] = (header.group(1), block)
    failures = []
    seen = set()
    for row in rows:
        require(type(row) is dict and row.get('kind') == 'failure', 'L1_PYTHON_NOT_ASSERTION', row)
        test_id = row.get('test')
        require(type(test_id) is str and test_id not in seen and test_id in blocks,
                'L1_PYTHON_FAIL_BINDING', test_id)
        seen.add(test_id)
        kind, trace = blocks[test_id]
        require(kind == 'FAIL', 'L1_PYTHON_NOT_ASSERTION', test_id)
        require(not re.search(r' in (?:setUp|tearDown|setUpClass|tearDownClass|setUpModule|tearDownModule|_callSetUp|_callTearDown)\b', trace),
                'L1_PYTHON_SETUP_ASSERTION', test_id)
        exception = re.search(r'^AssertionError(?::[^\n]*)?(?:\n|$)', trace, re.M)
        require(exception is not None, 'L1_PYTHON_NOT_ASSERTION', test_id)
        failures.append({'test': test_id, 'kind': 'assertion', 'trace': trace[exception.start():].strip()})
    require(set(blocks) == seen, 'L1_PYTHON_UNREPORTED_FAIL')
    return _normalize_counts(report, exit_code, failures)


def parse_node(ndjson, exit_code):
    """Support flat tests and describe suites; reject t.test parent failure propagation.

    A parent's subtestsFailed event is not an independent named assertion.
    Supporting that structure needs an explicit counting contract of its own.
    """
    require(type(ndjson) is str, 'L1_NODE_RESULT_SHAPE')
    lines = ndjson.splitlines()
    require(lines and lines[-1] == 'INTAKE_NODE_END' and lines.count('INTAKE_NODE_END') == 1,
            'L1_NODE_INCOMPLETE')
    events = []
    for line in lines[:-1]:
        require(line.startswith('INTAKE_NODE_EVENT '), 'L1_NODE_UNFRAMED_OUTPUT')
        row = strict_json(line[len('INTAKE_NODE_EVENT '):])
        require(type(row) is dict and set(row) == {'type', 'data'} and type(row['data']) is dict,
                'L1_NODE_EVENT_SHAPE')
        events.append(row)
    summaries = [row['data'] for row in events if row['type'] == 'test:summary' and row['data'].get('file') is None]
    require(len(summaries) == 1, 'L1_NODE_SUMMARY')
    summary = summaries[0]
    counts = summary.get('counts')
    require(type(counts) is dict, 'L1_NODE_SUMMARY')
    file_summaries = [row['data'] for row in events if row['type'] == 'test:summary'
                      and row['data'].get('file') is not None]
    # Node counts an empty input file itself as a passing test. It is not a
    # discovered node:test case and must not satisfy a manifest's total of 1.
    require(len(file_summaries) == 1 and type(file_summaries[0].get('counts')) is dict,
            'L1_NODE_FILE_SUMMARY')
    file_counts = file_summaries[0]['counts']
    require(count(file_counts, 'tests') > 0, 'L1_NODE_NO_TESTS')
    for key in ('tests', 'failed', 'passed', 'cancelled', 'skipped', 'todo'):
        require(count(file_counts, key) == count(counts, key), 'L1_NODE_FILE_COUNTS')
    for key in ('cancelled', 'skipped', 'todo'):
        require(count(counts, key) == 0, 'L1_NODE_SKIP_OR_CANCEL', key)
    require(type(summary.get('success')) is bool, 'L1_NODE_SUMMARY')
    identities = {row['data']['testId']: (row['data'].get('parentId', 0), row['data'].get('name'))
                  for row in events if row['type'] == 'test:enqueue'
                  and row['data'].get('entryFile') is not None and type(row['data'].get('testId')) is int}

    def test_name(data):
        name = data.get('name')
        if not data.get('nesting'):
            return name
        parts, parent, seen_parents = [name], data.get('parentId'), set()
        while parent:
            require(parent not in seen_parents and parent in identities, 'L1_NODE_PARENT_ID')
            seen_parents.add(parent)
            parent, ancestor = identities[parent]
            parts.append(ancestor)
        require(all(type(part) is str and part for part in parts), 'L1_NODE_PARENT_ID')
        return ' > '.join(reversed(parts))

    rows = [row for row in events if row['type'] in ('test:pass', 'test:fail')]
    failures, passed, seen = [], 0, set()
    for row in rows:
        data = row['data']; details = data.get('details')
        require(type(details) is dict, 'L1_NODE_EVENT_SHAPE')
        require(not data.get('skip') and not data.get('todo'), 'L1_NODE_SKIP_OR_CANCEL')
        if details.get('type') == 'suite':
            if row['type'] == 'test:fail':
                require(details.get('error', {}).get('failureType') == 'subtestsFailed', 'L1_NODE_HOOK_OR_SETUP')
            continue
        require(details.get('type') == 'test', 'L1_NODE_EVENT_SHAPE')
        name = test_name(data)
        require(type(name) is str and name and name not in seen, 'L1_NODE_DUPLICATE_TEST_NAME', name)
        seen.add(name)
        if row['type'] == 'test:pass':
            passed += 1
            continue
        error = details.get('error')
        require(type(error) is dict and error.get('failureType') == 'testCodeFailure',
                'L1_NODE_NOT_ASSERTION', name)
        cause = error.get('cause')
        require(type(cause) is dict and cause.get('code') == 'ERR_ASSERTION'
                and cause.get('name') == 'AssertionError' and type(cause.get('message')) is str,
                'L1_NODE_NOT_ASSERTION', name)
        # Do not match a name printed by console.log or a string in a stack frame.
        failures.append({'test': name, 'kind': 'assertion', 'trace': cause['message']})
    total, failed = count(counts, 'tests'), count(counts, 'failed')
    require(count(counts, 'passed') == passed and failed == len(failures), 'L1_NODE_COUNTS_INCONSISTENT')
    require(summary['success'] == (failed == 0), 'L1_NODE_COUNTS_INCONSISTENT')
    return _normalize_counts({}, exit_code, failures, total=total, passed=passed, failed=failed, skipped=0)


def parse_canvas(stdout, exit_code, section):
    require(type(stdout) is str and TARGETS['canvas-module'].fullmatch(section), 'L1_CANVAS_INPUT')
    lines = stdout.splitlines()
    results = [strict_json(line[len('CDP_RESULT '):]) for line in lines if line.startswith('CDP_RESULT ')]
    require(len(results) == 1, 'L1_CANVAS_RESULT_COUNT')
    result = results[0]
    require(type(result) is dict and result.get('schema') == 'geometry-cdp-result/1'
            and result.get('completed') is True and 'fatal' not in result, 'L1_CANVAS_INCOMPLETE')
    scope = result.get('scope')
    require(type(scope) is dict and scope.get('mode') == 'partial' and scope.get('module') == section
            and scope.get('filters') == ['GEOMETRY_CANVAS_MODULE_ONLY'] and scope.get('modifiers') == []
            and scope.get('acceptance') is False, 'L1_CANVAS_SCOPE')
    require(result.get('goldenCompare') == 'not compared (partial mode)', 'L1_CANVAS_SCOPE')
    require(result.get('skipped') == [] and count(result, 'unexpectedBrowserExceptions') == 0,
            'L1_CANVAS_SKIP_OR_EXCEPTION')
    require(result.get('sectionOrder') == [section], 'L1_CANVAS_SECTION_ORDER')
    passed, failed = count(result, 'passedAssertions'), count(result, 'failedAssertions')
    require(result.get('sections') == {section: passed}, 'L1_CANVAS_SECTION_COUNTS')
    require(result.get('sectionsFailed', {}) == ({section: failed} if failed else {}),
            'L1_CANVAS_SECTION_COUNTS')
    require(result.get('apiTransportTraceComplete') is True, 'L1_CANVAS_TRANSPORT_TRACE')
    failures, pass_names, seen = [], [], set()
    for line in lines:
        if not line.startswith(section + ' '):
            continue
        match = re.fullmatch(r'(.+?) ([✓✗])(?: (.*))?', line)
        if not match:
            continue
        name, verdict, detail = match.groups()
        require(name not in seen, 'L1_CANVAS_DUPLICATE_ASSERTION', name)
        seen.add(name)
        if verdict == '✓':
            pass_names.append(name)
        else:
            failures.append({'test': name, 'kind': 'assertion', 'trace': name + (' ' + detail if detail else '')})
    require(passed == len(pass_names) and failed == len(failures), 'L1_CANVAS_NAMED_COUNTS')
    return _normalize_counts({}, exit_code, failures, total=passed + failed, passed=passed, failed=failed, skipped=0)


def parse_output(profile, stdout, stderr, exit_code, target):
    require(type(stdout) is str and type(stderr) is str, 'L1_CAPTURE_ENCODING')
    if profile == 'python-unittest':
        rows = [line[len('INTAKE_PYTHON_RESULT '):] for line in stdout.splitlines()
                if line.startswith('INTAKE_PYTHON_RESULT ')]
        require(len(rows) == 1, 'L1_PYTHON_RESULT_COUNT')
        data = strict_json(rows[0])
        require(type(data) is dict and set(data) == {'report', 'log'}, 'L1_PYTHON_RESULT_SHAPE')
        require(type(data['report']) is dict and data['report'].get('file') == target,
                'L1_PYTHON_TARGET_BINDING')
        return parse_python(data['report'], data['log'], exit_code)
    if profile == 'node-test':
        require(not stderr.strip(), 'L1_NODE_RUNNER_STDERR')
        return parse_node(stdout, exit_code)
    if profile == 'canvas-module':
        return parse_canvas(stdout, exit_code, target)
    raise RunnerError('L1_COMMAND_PROFILE_TARGET')


def adjudicate(result, expected):
    require(type(expected) is dict and type(expected.get('total')) is int and expected['total'] > 0,
            'L1_EXPECTED_TOTAL')
    require(result.get('completed') is True and result.get('total') == expected['total']
            and result.get('run') == expected['total'] and result.get('skipped') == 0,
            'L1_EXPECTED_TOTAL_OR_COMPLETION')
    outcome = expected.get('outcome')
    if outcome == 'pass':
        require(set(expected) == {'outcome', 'total'}, 'L1_EXPECTED_SHAPE')
        require(result['exit_code'] == 0 and result['failed'] == 0 and result['failures'] == []
                and result['passed'] == expected['total'], 'L1_EXPECTED_GREEN')
    else:
        require(outcome == 'assertion-failure' and set(expected) == {'outcome', 'total', 'failures'},
                'L1_EXPECTED_SHAPE')
        rows = expected['failures']
        require(type(rows) is list and rows, 'L1_EXPECTED_FAILURES')
        want = {}
        for row in rows:
            require(type(row) is dict and set(row) == {'test', 'marker'} and type(row['test']) is str
                    and row['test'] and type(row['marker']) is str and row['marker']
                    and row['test'] not in want, 'L1_EXPECTED_FAILURES')
            want[row['test']] = row['marker']
        actual = result.get('failures')
        require(type(actual) is list and len(actual) == len(want), 'L1_WRONG_FAILURE_SET')
        require(result['exit_code'] == 1 and result['failed'] == len(want)
                and result['passed'] == expected['total'] - len(want), 'L1_WRONG_FAILURE_COUNTS')
        require({row.get('test') for row in actual} == set(want), 'L1_WRONG_FAILURE_SET')
        for row in actual:
            require(row.get('kind') == 'assertion' and type(row.get('trace')) is str
                    and re.search(r'(?<![A-Za-z0-9_])' + re.escape(want[row['test']]) + r'(?![A-Za-z0-9_])', row['trace']),
                    'L1_WRONG_ASSERTION_MARKER', row.get('test'))
    return {'matched': True, 'total': result['total'], 'passed': result['passed'], 'failed': result['failed'],
            'failures': [row['test'] for row in result['failures']]}
