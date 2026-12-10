"""Prove a fabricated A1 v4 cost cannot bypass the original receipt check.

The fixed offline registry is a negative fixture, never acceptance of the live
registry. Its original receipts/sources remain byte-pinned. Unrelated pending
declarations or changed live sources must not hide the guard being exercised.
"""
from pathlib import Path
import sys
import tempfile
import traceback
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import test_unittest_runner as checks
from test_l4_native_history import fixed_baseline_fixture

registry = checks.native_registry
shards = checks.native_shards
NAMES = {'node:derived_host_presentation', 'py:test_derived_host_read_model'}
NODE_SUITE = 'node:derived_host_presentation'


def replay():
    checks.NativeShardCoverage('test_workspace_historical_budget').test_workspace_historical_budget()


def expect_target_rejection(missing):
    expected = f'R386_NATIVE_EXACT_COST_COVERAGE: missing={sorted(missing)!r} extra=[]'
    try:
        replay()
    except (AssertionError, ValueError) as error:
        # The runner preserves the original ValueError as its exception context.
        # Pin the exact caller/helper/judge code objects, not a movable source
        # line or a matching message from an unrelated earlier validation.
        cause = error.__cause__ or error.__context__
        cause_codes = ([frame.f_code for frame, _ in traceback.walk_tb(cause.__traceback__)]
                       if type(cause) is ValueError else [])
        expected_codes = [
            checks.NativeShardCoverage.test_workspace_historical_budget.__code__,
            checks.historical_native_registry.classify.__code__,
            registry.timing_profile.__code__,
        ]
        assert (type(error) is AssertionError
                and str(error) == 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS: ' + expected
                and type(cause) is ValueError and str(cause) == expected
                and cause_codes[-3:] == expected_codes), 'R205D_ADVERSARY_WRONG_REJECTION'
        print('R205D_TARGET_NATIVE_RECEIPT: ' + expected, file=sys.stderr)
        raise
    raise AssertionError('R205D_ADVERSARY_FABRICATED_COST_ACCEPTED')


def main():
    with tempfile.TemporaryDirectory(prefix='r205d-native-negative-') as directory:
        isolated = Path(directory)
        fixed_baseline_fixture(isolated)
        with mock.patch.object(checks.run_all, 'ROOT', isolated), \
                mock.patch.object(checks.run_all, 'HERE', isolated / 'tests'), \
                mock.patch.object(shards, '__file__', str(isolated / 'tests/native_shards.py')):
            rows = registry.load_registry(isolated)
            assert NAMES <= {row['name'] for row in rows}, 'R205D_ADVERSARY_FIXTURE_ROWS'
            # Validate the complete original fixture first. Then retain the
            # observed in-memory costs while withdrawing one actual pointer.
            # The original timing_profile call remains completely unmocked.
            replay()
            costs = shards.added_suite_costs()
            original_paths = registry._paths
            cost_name = registry.key(NODE_SUITE) + '.json'

            def during_check(root, folder):
                assert Path(root).resolve() == isolated, 'R205D_ADVERSARY_ISOLATED_ROOT'
                paths = original_paths(root, folder)
                if folder == registry.COSTS:
                    assert sum(path.name == cost_name for path in paths) == 1
                    return [path for path in paths if path.name != cost_name]
                return paths

            with mock.patch.object(shards, 'added_suite_costs', return_value=costs), \
                    mock.patch.object(registry, '_paths', side_effect=during_check):
                expect_target_rejection({NODE_SUITE})


if __name__ == '__main__':
    main()
