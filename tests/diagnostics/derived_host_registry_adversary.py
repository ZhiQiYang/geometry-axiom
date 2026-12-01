"""Prove a fabricated A1 v4 cost cannot bypass the original receipt check."""
from pathlib import Path
import sys
import traceback
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import test_unittest_runner as checks

registry = checks.native_registry
shards = checks.native_shards
NAMES = {'node:derived_host_presentation', 'py:test_derived_host_read_model'}
NODE_SUITE = 'node:derived_host_presentation'
PENDING = {'mode': 'pending-ci-census'}


def replay():
    checks.NativeShardCoverage('test_workspace_historical_budget').test_workspace_historical_budget()


def expect_target_rejection(missing):
    expected = f'R386_NATIVE_EXACT_COST_COVERAGE: missing={sorted(missing)!r} extra=[]'
    try:
        replay()
    except ValueError as error:
        frames = traceback.extract_tb(error.__traceback__)
        assert str(error) == expected and any(
            Path(frame.filename).resolve() == Path(checks.__file__).resolve()
            and frame.name == 'test_workspace_historical_budget'
            and frame.line == "verified = native_registry.timing_profile(run_all.ROOT)['added']"
            for frame in frames
        ), 'R205D_ADVERSARY_WRONG_REJECTION'
        print('R205D_TARGET_NATIVE_RECEIPT: ' + expected, file=sys.stderr)
        raise
    raise AssertionError('R205D_ADVERSARY_FABRICATED_COST_ACCEPTED')


def main():
    rows = registry.load_registry(ROOT, allow_pending=True)
    declared = {row['name']: row for row in rows if row['name'] in NAMES}
    assert set(declared) == NAMES, 'R205D_ADVERSARY_FIXTURE_ROWS'
    pending = {name for name, row in declared.items() if row['expected'] == PENDING}
    if pending:
        # The suite being measured deliberately has no current count. In this
        # test fixture only, hide its old cost pointer and verify every other
        # declaration against its real receipts before attempting a fake cost.
        declared_costs = {registry.key(name) + '.json' for name in pending}
        original_paths = registry._paths

        def without_pending_costs(root, folder):
            paths = original_paths(root, folder)
            if folder == registry.COSTS:
                return [path for path in paths if path.name not in declared_costs]
            return paths

        accepted = [row for row in rows if row['name'] not in pending]
        with mock.patch.object(registry, 'load_registry', return_value=accepted), \
                mock.patch.object(registry, '_paths', side_effect=without_pending_costs):
            costs = shards.added_suite_costs()
        # Fictional counts and fabricated costs stay within the negative fixture.
        rows = [dict(row, expected={'mode': 'count', 'count': 1,
                                    'unit': 'node test' if row['name'] == NODE_SUITE else 'test'})
                if row['name'] in pending else row for row in rows]
        with mock.patch.object(registry, 'load_registry', return_value=rows), \
                mock.patch.object(shards, 'added_suite_costs',
                                  return_value={**costs, **dict.fromkeys(pending, 12345)}), \
                mock.patch.object(registry, '_paths', side_effect=without_pending_costs):
            expect_target_rejection(pending)
    else:
        # Start from a fully validated registry. Remove one actual cost only
        # during the explicit check under test, after the unmocked baseline.
        replay()
        costs = shards.added_suite_costs()
        original_paths = registry._paths
        cost_name = registry.key(NODE_SUITE) + '.json'

        def during_check(root, folder):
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
