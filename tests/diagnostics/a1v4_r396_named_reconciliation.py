"""A1 v4 (PR #504, L504-3): R396 historical replay keeps a named allowlist.

The 321-suite replay may only let explicitly listed later suites leave its
scope.  This control replays the original test in an "adopted" registry and
proves that a new/ row with a verified cost but no named group is rejected.

While the two A1 v4 suites are still `pending-ci-census`, the adopted registry
is an in-memory structural fixture: the pending rows get a stand-in count and
a stand-in cost.  Nothing is written, and no stand-in value is a measurement.
Once the formal receipts are adopted the same checks run on the real registry.
"""
from pathlib import Path
import json
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_unittest_runner as runner

ROOT = runner.run_all.ROOT
A1V4_NAMES = frozenset({'node:derived_host_presentation',
                        'py:test_derived_host_read_model'})
A1V4_ORDERS = {
    'node:derived_host_presentation': 'new/node__derived_host_presentation',
    'py:test_derived_host_read_model': 'new/py__test_derived_host_read_model',
}
PENDING = {'mode': 'pending-ci-census'}
STAND_IN_COST_MS = 1000  # fixture only; never a receipt or a planning bound


def adopted_registry():
    """Return (rows, costs, simulated) for a registry where A1 v4 is adopted."""
    rows = runner.native_registry.load_registry(ROOT, allow_pending=True)
    pending = {row['name'] for row in rows if row['expected'] == PENDING}
    if not pending:
        return rows, dict(runner.native_shards.added_suite_costs()), False
    if pending != A1V4_NAMES:
        raise AssertionError('A1V4_FIXTURE_ONLY_OWN_PENDING_ROWS ' + repr(sorted(pending)))
    measured = [row for row in rows if row['name'] not in A1V4_NAMES]
    with mock.patch.object(runner.native_registry, 'load_registry', return_value=measured):
        costs = dict(runner.native_shards.added_suite_costs())
    adopted = [dict(row, expected={'mode': 'count', 'count': 1,
                                   'unit': 'test' if row['name'].startswith('py:') else 'node test'})
               if row['name'] in A1V4_NAMES else row for row in rows]
    costs.update({name: STAND_IN_COST_MS for name in A1V4_NAMES})
    return adopted, costs, True


def replay(rows, costs):
    """Run the original R396 replay; registry, costs and verifier all agree."""
    registry, shards = runner.native_registry, runner.native_shards
    with mock.patch.object(registry, 'load_registry', return_value=list(rows)), \
            mock.patch.object(shards, 'added_suite_costs', return_value=dict(costs)), \
            mock.patch.object(registry, 'timing_profile', return_value={'added': dict(costs)}):
        runner.NativeShardCoverage('test_workspace_historical_budget').test_workspace_historical_budget()


def variant(name):
    rows, costs, _ = adopted_registry()
    if name == 'baseline':
        return rows, costs
    if name == 'A1V4_UNLISTED_NEW_ROW_WITH_VERIFIED_COST':
        extra = 'py:test_a1v4_unlisted_control'
        assert extra not in costs and all(row['name'] != extra for row in rows)
        template = next(row for row in rows if row['name'] == 'py:test_derived_host_read_model')
        forged = dict(template, name=extra, order='new/py__test_a1v4_unlisted_control')
        return [*rows, forged], {**costs, extra: STAND_IN_COST_MS}
    if name == 'A1V4_WRONG_ORDER':
        return [dict(row, order='new/node__wrong') if row['name'] == 'node:derived_host_presentation'
                else row for row in rows], costs
    if name == 'A1V4_MISSING_ROW':
        return [row for row in rows if row['name'] != 'node:derived_host_presentation'], costs
    if name == 'A1V4_MISSING_COST':
        return rows, {key: value for key, value in costs.items()
                      if key != 'py:test_derived_host_read_model'}
    raise ValueError('unknown variant: ' + name)


REJECTIONS = {
    'A1V4_UNLISTED_NEW_ROW_WITH_VERIFIED_COST': 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS',
    'A1V4_WRONG_ORDER': 'A1V4_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT',
    'A1V4_MISSING_ROW': 'A1V4_NEW_SUITES_REGISTERED_ONCE',
    'A1V4_MISSING_COST': 'A1V4_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS',
}


class A1V4NamedReconciliation(unittest.TestCase):
    def test_A1V4_NAMED_GROUP_IS_EXACT(self):
        self.assertEqual(A1V4_NAMES, getattr(runner, 'A1V4_ADDED_SUITES', frozenset()),
                         'A1V4_NAMED_GROUP_SUITES')
        self.assertEqual(A1V4_ORDERS, getattr(runner, 'A1V4_ADDED_ORDERS', {}),
                         'A1V4_NAMED_GROUP_ORDERS')

    def test_A1V4_ADOPTED_REGISTRY_REPLAYS(self):
        replay(*variant('baseline'))

    def test_A1V4_REJECTIONS_FAIL_ON_THEIR_OWN_ASSERTION(self):
        for name, marker in REJECTIONS.items():
            with self.subTest(variant=name):
                with self.assertRaisesRegex(AssertionError, marker):
                    replay(*variant(name))

    def test_A1V4_FAKE_COST_STILL_NEEDS_THE_ORIGINAL_RECEIPT(self):
        # Naming the group is not a cost exemption: when only the cost
        # dictionary is invented, the original verifier must still disagree.
        rows, costs, simulated = adopted_registry()
        if not simulated:
            costs = {**costs, 'py:test_derived_host_read_model':
                     costs['py:test_derived_host_read_model'] + 1}
        with mock.patch.object(runner.native_registry, 'load_registry', return_value=list(rows)), \
                mock.patch.object(runner.native_shards, 'added_suite_costs', return_value=dict(costs)):
            with self.assertRaisesRegex(
                    (AssertionError, ValueError),
                    'R386_NATIVE_EXACT_COST_COVERAGE|R396_CURRENT_COSTS_MATCH_VERIFIED_REGISTRY'):
                runner.NativeShardCoverage(
                    'test_workspace_historical_budget').test_workspace_historical_budget()


def withdraw_checks():
    out = []
    for name, marker in REJECTIONS.items():
        cmd = [sys.executable, '-B', str(Path(__file__).resolve()), '--probe']
        calls = [subprocess.run([*cmd, item], capture_output=True, text=True)
                 for item in ('baseline', name, 'baseline')]
        exits = [call.returncode for call in calls]
        if exits != [0, 1, 0]:
            raise AssertionError(name + ' exits ' + repr(exits) + '\n' + calls[1].stderr[-2000:])
        if marker not in calls[1].stderr or 'AssertionError:' not in calls[1].stderr:
            raise AssertionError(name + ' wrong failure: ' + calls[1].stderr[-2000:])
        out.append({'name': name, 'marker': marker, 'exits': exits})
    print(json.dumps({'simulated': adopted_registry()[2], 'withdrawals': out},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    if '--probe' in sys.argv:
        replay(*variant(sys.argv[sys.argv.index('--probe') + 1]))
    elif '--withdraw-checks' in sys.argv:
        withdraw_checks()
    else:
        unittest.main()
