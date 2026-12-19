#!/usr/bin/env python3
"""Small actual-result adversarial check for the Q withdrawal judge only."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import unittest

from r03_openings_unittest import AssertionResult, accepted, result_record

SOURCE_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
MARKER = 'Q_REAL_ASSERTION'
SIDES = ['Q_LOW_U', 'Q_HIGH_U', 'Q_40_MM']


def exercise(body, *, decorator=None):
    class Probe(unittest.TestCase):
        def test_check(self):
            body(self)
    if decorator:
        Probe.test_check = decorator(Probe.test_check)
    test = Probe('test_check')
    result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=AssertionResult).run(
        unittest.TestSuite([test]))
    requested = 'Probe.test_check'
    record = result_record(result, requested, SOURCE_SHA256)
    return {'exit': 0 if result.wasSuccessful() else 1, 'unittest': record}, requested


def main():
    checked = []

    def expect(name, result, requested, phase, markers, expected):
        actual = accepted(result, phase, requested, markers, SOURCE_SHA256)
        assert actual is expected, (name, result)
        checked.append(name)

    good, requested = exercise(lambda test: test.assertTrue(True))
    expect('baseline-pass', good, requested, 'baseline', [MARKER], True)
    expect('restored-pass', good, requested, 'restored', [MARKER], True)
    named, requested = exercise(lambda test: test.fail(MARKER))
    expect('actual-assertion', named, requested, 'withdrawn', [MARKER], True)
    wrong = deepcopy(named)
    wrong['exit'] = 2
    expect('wrong-exit', wrong, requested, 'withdrawn', [MARKER], False)
    wrong = deepcopy(named)
    wrong['unittest']['testSourceSha256'] = '0' * 64
    expect('wrong-test-source', wrong, requested, 'withdrawn', [MARKER], False)

    unrelated, requested = exercise(lambda test: test.fail('unrelated actual failure'))
    # The marker occurs only in a traceback source line, never in the actual
    # exception message. This is the false positive the former judge allowed.
    unrelated['unittest']['failures'][0]['traceback'] += '\n test.fail("' + MARKER + '")\n'
    expect('traceback-source-marker-only', unrelated, requested, 'withdrawn', [MARKER], False)

    def error(_test):
        raise RuntimeError(MARKER)
    crashed, requested = exercise(error)
    expect('runtime-error', crashed, requested, 'withdrawn', [MARKER], False)
    skipped, requested = exercise(lambda test: test.skipTest(MARKER))
    expect('skip', skipped, requested, 'baseline', [MARKER], False)
    expected, requested = exercise(lambda test: test.fail(MARKER), decorator=unittest.expectedFailure)
    expect('expected-failure', expected, requested, 'baseline', [MARKER], False)
    unexpected, requested = exercise(lambda test: None, decorator=unittest.expectedFailure)
    expect('unexpected-success', unexpected, requested, 'withdrawn', [MARKER], False)

    def both_sides(test):
        for marker in SIDES:
            with test.subTest(side=marker):
                test.fail(marker)
    all_sides, requested = exercise(both_sides)
    expect('all-three-actual-subtest-failures', all_sides, requested, 'withdrawn', SIDES, True)
    expect('unrelated-side-refused', all_sides, requested, 'withdrawn', [SIDES[0]], False)
    one_side, requested = exercise(lambda test: test.fail(SIDES[0]))
    expect('missing-side-refused', one_side, requested, 'withdrawn', SIDES, False)

    def failure_and_error(test):
        with test.subTest(kind='assertion'):
            test.fail(MARKER)
        with test.subTest(kind='runtime'):
            raise RuntimeError('broken fixture')
    mixed, requested = exercise(failure_and_error)
    expect('assertion-plus-runtime-error-refused', mixed, requested, 'withdrawn', [MARKER], False)
    print(json.dumps({'diagnostic': 'Q unittest judge selfcheck', 'passed': checked,
                      'productNativeExecuted': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
