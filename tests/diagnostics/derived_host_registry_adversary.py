"""Prove a fabricated A1 v4 cost cannot bypass the original receipt check.

The fixed offline registry is a negative fixture, never acceptance of the live
registry. Its original receipts/sources remain byte-pinned. Unrelated pending
declarations or changed live sources must not hide the guard being exercised.
"""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import traceback
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import test_unittest_runner as checks

registry = checks.native_registry
shards = checks.native_shards
NAMES = {'node:derived_host_presentation', 'py:test_derived_host_read_model'}
NODE_SUITE = 'node:derived_host_presentation'


# Fixed replay inputs and loader from #539 (eacda85d).
HERE = ROOT / 'tests'
BASE = '43d7e01f98515d894cbd3a539391efcb0cc51e7c'
FIXTURE_SHA256 = '25d6e1e2148d4d548473347e0e822b7941780634f5de418e0244f23a078329ea'


def fixed_baseline_fixture(destination):
    """Unpack fixed test data offline, including in a depth-one CI checkout.

    The snapshot builder reads BASE's exact original registry/receipt bytes
    and every receipt-bound source. Historical source files used solely for
    existence checks get explicit, never-executed placeholders. This fixture
    is not a measurement, census, or replacement for live receipt validation.
    """
    destination = Path(destination).resolve()
    if destination == ROOT.resolve() or destination.exists() and any(destination.iterdir()):
        raise AssertionError('L4_NATIVE_FIXTURE_REQUIRES_EMPTY_TEMPORARY_TREE')
    raw = (HERE / 'fixtures/l4_native_history.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != FIXTURE_SHA256:
        raise AssertionError('L4_NATIVE_OFFLINE_FIXTURE_BYTES')
    snapshot = json.loads(raw)
    if (snapshot['schema'] != 'geometry-l4-native-replay-fixture/1'
            or snapshot['base_sha'] != BASE or snapshot['acceptance'] is not False):
        raise AssertionError('L4_NATIVE_OFFLINE_FIXTURE_PROVENANCE')
    payload = gzip.decompress(base64.b64decode(''.join(snapshot['payload_gzip_base64']), validate=True))
    if hashlib.sha256(payload).hexdigest() != snapshot['payload_sha256']:
        raise AssertionError('L4_NATIVE_OFFLINE_FIXTURE_PAYLOAD_BYTES')
    contents = json.loads(payload)
    originals, existence_only = contents['originals'], contents['existence_only']
    if originals.keys() & existence_only.keys():
        raise AssertionError('L4_NATIVE_OFFLINE_FIXTURE_DISJOINT_PATHS')
    for relative in [*originals, *existence_only]:
        if not registry._relative(relative):
            raise AssertionError('L4_NATIVE_OFFLINE_FIXTURE_RELATIVE_PATH: ' + relative)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(originals[relative].encode('utf-8') if relative in originals else
                           b'L4 synthetic existence-only placeholder; never executed.\n')

    # Preserve the original fixture and pin; apply only the fixed #533 delta.
    from l4_main_fixture_overlay import apply_main_overlay
    apply_main_overlay(destination)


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
