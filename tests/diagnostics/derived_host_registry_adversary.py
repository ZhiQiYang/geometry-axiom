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
        assert pending == NAMES, 'R205D_ADVERSARY_PARTIAL_ADOPTION'
        historical = [row for row in rows if row['name'] not in NAMES]
        with mock.patch.object(registry, 'load_registry', return_value=historical):
            costs = shards.added_suite_costs()
        # The pending census fixture is synthetic and is never written to disk.
        rows = [dict(row, expected={'mode': 'count', 'count': 1,
                                    'unit': 'node test' if row['name'] == NODE_SUITE else 'test'})
                if row['name'] in NAMES else row for row in rows]
        with mock.patch.object(registry, 'load_registry', return_value=rows), \
                mock.patch.object(shards, 'added_suite_costs',
                                  return_value={**costs, **dict.fromkeys(NAMES, 12345)}):
            expect_target_rejection(NAMES)
    else:
        original_paths = registry._paths
        cost_name = registry.key(NODE_SUITE) + '.json'

        def during_check(root, folder):
            paths = original_paths(root, folder)
            if folder == registry.COSTS:
                assert sum(path.name == cost_name for path in paths) == 1
                return [path for path in paths if path.name != cost_name]
            return paths

        try:
            replay()
        except ValueError as error:
            if str(error) != 'R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: ' + NODE_SUITE:
                raise
            # A changed suite has to pass this test before its new census can
            # exist. Validate every other declaration and receipt in isolation
            # before supplying the target's deliberately fabricated cost.
            other_rows = [row for row in rows if row['name'] != NODE_SUITE]
            with mock.patch.object(registry, 'load_registry', return_value=other_rows), \
                    mock.patch.object(registry, '_paths', side_effect=during_check):
                costs = registry.timing_profile(ROOT)['added']
            costs = {**costs, NODE_SUITE: 12345}
        else:
            costs = shards.added_suite_costs()

        with mock.patch.object(shards, 'added_suite_costs', return_value=costs), \
                mock.patch.object(registry, '_paths', side_effect=during_check):
            expect_target_rejection({NODE_SUITE})


if __name__ == '__main__':
    main()
