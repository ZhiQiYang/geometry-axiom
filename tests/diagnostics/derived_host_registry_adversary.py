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
        original_paths = registry._paths
        cost_name = registry.key(NODE_SUITE) + '.json'

        def during_check(root, folder):
            paths = original_paths(root, folder)
            if folder == registry.COSTS:
                assert sum(path.name == cost_name for path in paths) == 1
                return [path for path in paths if path.name != cost_name]
            return paths

        try:
            # Retain the complete unmocked replay when current receipts exist.
            replay()
        except ValueError as error:
            frames = traceback.extract_tb(error.__traceback__)
            if not (str(error) == 'R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: ' + NODE_SUITE
                    and any(
                        Path(frame.filename).resolve() == Path(registry.__file__).resolve()
                        and frame.name == '_new_receipt'
                        and frame.line == "raise ValueError('R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: ' + row['name'])"
                        for frame in frames)):
                raise
            # A changed suite cannot already own a receipt for this new source.
            # In this negative fixture only, validate every OTHER declaration
            # and current cost with the original reader. SOURCES is untouched:
            # it still validates our retained original artifact and CI identity.
            # Missing/stale/corrupt receipts of any other suite still fail here.
            accepted = [row for row in rows if row['name'] != NODE_SUITE]
            with mock.patch.object(registry, 'load_registry', return_value=accepted), \
                    mock.patch.object(registry, '_paths', side_effect=during_check):
                costs = shards.added_suite_costs()
            # This value belongs only to the deliberately rejected dictionary
            # below; it is the existing pinned fixture bound, not a new cost.
            costs = {**costs, NODE_SUITE: checks.A1V4_ADDED_COSTS[NODE_SUITE]}
        else:
            costs = shards.added_suite_costs()
        assert NODE_SUITE in costs, 'R205D_ADVERSARY_CLAIMED_COST_REQUIRED'
        with mock.patch.object(shards, 'added_suite_costs', return_value=costs), \
                mock.patch.object(registry, '_paths', side_effect=during_check):
            expect_target_rejection({NODE_SUITE})


if __name__ == '__main__':
    main()
