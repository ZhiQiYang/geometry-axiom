#!/usr/bin/env python3
"""Capture actual unittest result objects for the Q source withdrawals.

The judge reads exception messages produced by unittest callbacks. Traceback
source text, incidental stderr, setup errors and skipped tests cannot be kills.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = 'r03-q-unittest-assertions/1'


class AssertionResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.assertions = []
        self.error_records = []

    @staticmethod
    def record(test, err, subtest=None):
        return {'test': test.id(), 'subtest': str(subtest) if subtest is not None else None,
                'exceptionType': err[0].__module__ + '.' + err[0].__qualname__,
                'assertionError': issubclass(err[0], AssertionError),
                'message': str(err[1]),
                'traceback': ''.join(traceback.format_exception(*err))}

    def addFailure(self, test, err):
        self.assertions.append(self.record(test, err))
        super().addFailure(test, err)

    def addError(self, test, err):
        self.error_records.append(self.record(test, err))
        super().addError(test, err)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            target = self.assertions if issubclass(err[0], test.failureException) else self.error_records
            target.append(self.record(test, err, subtest))
        super().addSubTest(test, subtest, err)


def accepted(result, phase, requested_test, killers, source_sha256):
    if phase not in ('baseline', 'withdrawn', 'restored'):
        return False
    record = result.get('unittest')
    if not isinstance(record, dict) or record.get('schema') != SCHEMA:
        return False
    if (record.get('requestedTest') != requested_test or record.get('testSourceSha256') != source_sha256
            or record.get('testsRun') != 1 or record.get('errors') != []
            or record.get('skips') != [] or record.get('expectedFailures') != []
            or record.get('unexpectedSuccesses') != []):
        return False
    failures = record.get('failures')
    if not isinstance(failures, list):
        return False
    if phase != 'withdrawn':
        return result['exit'] == 0 and record.get('successful') is True and not failures
    if result['exit'] != 1 or record.get('successful') is not False or not failures:
        return False
    expected = set(killers)
    found = set()
    for failure in failures:
        if (failure.get('assertionError') is not True
                or not failure.get('test', '').endswith('.' + requested_test)
                or not isinstance(failure.get('message'), str)):
            return False
        # Only the actual exception message is eligible. A marker present
        # solely in the captured traceback source is deliberately ignored.
        matches = {marker for marker in expected if marker in failure['message']}
        if len(matches) != 1:
            return False
        found.update(matches)
    return found == expected


def result_record(result, requested_test, source_sha256):
    return {'schema': SCHEMA, 'requestedTest': requested_test,
            'testSourceSha256': source_sha256,
            'testsRun': result.testsRun, 'successful': result.wasSuccessful(),
            'failures': result.assertions, 'errors': result.error_records,
            'skips': [str(value) for value in result.skipped],
            'expectedFailures': [str(value) for value in result.expectedFailures],
            'unexpectedSuccesses': [str(value) for value in result.unexpectedSuccesses]}


def run_case(requested_test, output):
    path = ROOT / 'tests/test_framing_openings.py'
    spec = importlib.util.spec_from_file_location('r03_q_withdrawal_case', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    source = path.read_bytes()
    exec(compile(source, str(path), 'exec'), module.__dict__)
    suite = unittest.defaultTestLoader.loadTestsFromName(requested_test, module)
    result = unittest.TextTestRunner(verbosity=2, resultclass=AssertionResult).run(suite)
    record = result_record(result, requested_test, hashlib.sha256(source).hexdigest())
    output.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return 0 if result.wasSuccessful() else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--test', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    return run_case(args.test, args.out)


if __name__ == '__main__':
    raise SystemExit(main())
