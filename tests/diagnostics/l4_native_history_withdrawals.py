"""Named L4 guard withdrawals: actual regression tests must fail, then restore."""
import argparse
import inspect
import json
from pathlib import Path
import subprocess
import sys
import textwrap
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import historical_native_registry as history
import native_registry
import test_l4_native_history as tests
import test_unittest_runner as runner

CASES = {
    'L4_NATIVE_RESTORE_MANUAL_ADDITIONS': (
        'test_new_suite_with_own_receipt_does_not_change_historical_replay',
        'L4_NATIVE_NEW_RECEIPTED_SUITE_IS_NOT_HISTORY'),
    'L4_NATIVE_DROP_HISTORY_CATALOG_PIN': (
        'test_catalog_cannot_reclassify_history_by_self_consistent_edit',
        'L4_NATIVE_HISTORY_CATALOG_CANNOT_MOVE'),
    'L4_NATIVE_DROP_EXECUTION_CATALOG_PIN': (
        'test_execution_catalog_cannot_be_rewritten_with_fragments',
        'L4_NATIVE_EXECUTION_CATALOG_CANNOT_MOVE'),
    'L4_NATIVE_SKIP_RECEIPT_VALIDATION': (
        'test_matching_in_memory_row_and_cost_are_not_a_receipt',
        'L4_NATIVE_PROJECT_ONLY_AFTER_RECEIPT_VALIDATION'),
}


def withdraw(name):
    if name == 'L4_NATIVE_RESTORE_MANUAL_ADDITIONS':
        original = history.classify
        def manual(root, rows, added):
            result = original(root, rows, added)
            result['new'] = (runner.PF6_ADDED_SUITES | runner.R443_ADDED_SUITES
                             | runner.Z2_ADDED_SUITES | runner.W7_ADDED_SUITES
                             | runner.A1V4_ADDED_SUITES | runner.W1_ADDED_SUITES
                             | runner.U1_ADDED_SUITES | runner.X1_ADDED_SUITES)
            return result
        history.classify = manual
    elif name in ('L4_NATIVE_DROP_HISTORY_CATALOG_PIN', 'L4_NATIVE_DROP_EXECUTION_CATALOG_PIN'):
        target = (native_registry.LEGACY if name == 'L4_NATIVE_DROP_HISTORY_CATALOG_PIN'
                  else native_registry.EXECUTION_CATALOG)
        original = history._pinned_catalog
        def unpinned(root, path):
            return json.loads((Path(root) / path).read_bytes()) if path == target else original(root, path)
        history._pinned_catalog = unpinned
    elif name == 'L4_NATIVE_SKIP_RECEIPT_VALIDATION':
        source = textwrap.dedent(inspect.getsource(history.classify))
        before = "verified = native_registry.timing_profile(root)['added']"
        if source.count(before) != 1:
            raise AssertionError('L4_NATIVE_RECEIPT_WITHDRAWAL_SITE')
        namespace = dict(vars(history))
        exec(compile(source.replace(before, 'verified = dict(added)', 1),
                     '<L4_NATIVE_SKIP_RECEIPT_VALIDATION>', 'exec'), namespace)
        history.classify = namespace['classify']
    else:
        raise ValueError(name)


def probe(name, withdrawn):
    if withdrawn:
        withdraw(name)
    test, marker = CASES[name]
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromName('NativeHistoryContracts.' + test, tests))
    diagnostics = '\n'.join(detail for _, detail in result.failures)
    if result.testsRun != 1 or result.errors or result.skipped:
        return 2
    if result.failures and marker not in diagnostics:
        return 2
    return 1 if result.failures else 0


def legacy_baselines():
    """Execute existing guards against fixed-main data, before CI remeasurement."""
    import r447_pf6_historical_budget as old_checks
    tests.NativeHistoryContracts.setUpClass()
    try:
        root = tests.NativeHistoryContracts.template
        with mock.patch.object(runner.run_all, 'ROOT', root), \
                mock.patch.object(runner.run_all, 'HERE', root / 'tests'), \
                mock.patch.object(runner.native_shards, '__file__', str(root / 'tests/native_shards.py')):
            suite = unittest.TestSuite([
                runner.NativeShardCoverage(name) for name in (
                    'test_profile_balances_measured_work', 'test_r14_historical_budget',
                    'test_workspace_historical_budget', 'test_r03_workspace_cost_provenance')])
            suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(old_checks.PF6HistoricalBudget))
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            return 0 if result.wasSuccessful() else 1
    finally:
        tests.NativeHistoryContracts.tearDownClass()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', choices=CASES)
    parser.add_argument('--withdrawn', action='store_true')
    parser.add_argument('--legacy-baselines', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.legacy_baselines:
        return legacy_baselines()
    if args.probe:
        return probe(args.probe, args.withdrawn)
    if args.output is None:
        parser.error('--output is required for complete 0/1/0 replay')
    args.output.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, (test, marker) in CASES.items():
        exits = []
        for phase, withdrawn in (('before', False), ('withdrawn', True), ('restored', False)):
            cmd = [sys.executable, '-B', str(Path(__file__).resolve()), '--probe', name]
            if withdrawn:
                cmd.append('--withdrawn')
            result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=60)
            (args.output / (name + '-' + phase + '.stdout')).write_text(result.stdout, encoding='utf-8')
            (args.output / (name + '-' + phase + '.stderr')).write_text(result.stderr, encoding='utf-8')
            exits.append(result.returncode)
            rows.append({'name': name, 'phase': phase, 'command': cmd, 'exit': result.returncode,
                         'test': test, 'marker': marker})
            if result.returncode != int(withdrawn):
                (args.output / 'withdrawals.json').write_text(json.dumps(rows, indent=2) + '\n')
                raise AssertionError(name + ': wrong ' + phase + ' exit: ' + str(result.returncode))
        if exits != [0, 1, 0]:
            raise AssertionError(name + ': ' + repr(exits))
    (args.output / 'withdrawals.json').write_text(json.dumps(rows, indent=2) + '\n')
    print(json.dumps({'acceptance': False, 'withdrawals': [
        {'name': name, 'marker': marker, 'exits': [0, 1, 0]} for name, (_, marker) in CASES.items()
    ]}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
