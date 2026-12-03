"""L4 historical replay contracts; synthetic CI is confined to temporary trees."""
from contextlib import ExitStack
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = '43d7e01f98515d894cbd3a539391efcb0cc51e7c'
FIXTURE_SHA256 = '25d6e1e2148d4d548473347e0e822b7941780634f5de418e0244f23a078329ea'
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'diagnostics'))
import native_registry as registry
import native_shards
import run_all
import test_unittest_runner as runner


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


def install_synthetic_suite(root, name, ordinal):
    """Use the real initializer/importer with explicitly synthetic API bytes."""
    file = 'tests/' + name.split(':', 1)[1] + '.py'
    (root / file).write_text('import unittest\nclass Example(unittest.TestCase):\n'
                             ' def test_one(self): self.assertEqual(1, 1)\n', encoding='utf-8')
    registry.init_suite(root, name=name, file=file, kind='unittest')
    record = next(row for row in registry.load_registry(root, allow_pending=True)
                  if row['name'] == name)
    head, checkout = 'a' * 40, 'b' * 40
    run_id, job_id, artifact_id = 91000 + ordinal, 92000 + ordinal, 93000 + ordinal
    run = {'id': run_id, 'head_sha': head, 'run_attempt': 1, 'status': 'completed',
           'html_url': registry.RUN_URL + str(run_id)}
    job = {'id': job_id, 'run_id': run_id, 'head_sha': head, 'run_attempt': 1,
           'status': 'completed', 'html_url': registry.RUN_URL + str(run_id) + '/job/' + str(job_id)}
    row = run_all.report_row(run_all.Row(name))
    row.update(ran=True, total=1, passed=1, seconds=0.2, process_exit_code=0)
    report = {'schema': 'geometry-native-measurement/1', 'acceptance': False,
              'commit_sha': checkout, 'selected': [name], 'rows': [row],
              'ci_run_id': str(run_id), 'ci_run_attempt': '1', 'census_pending': True,
              'expected_candidate': {'mode': 'count', 'count': 1, 'unit': 'test'},
              'suite_binding': registry.measurement_binding(root, record), 'source_stable': True}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr(zipfile.ZipInfo('report.json', (2000, 1, 1, 0, 0, 0)),
                         registry.canonical_bytes(report))
    raw_zip = stream.getvalue()
    artifact = {'id': artifact_id, 'name': 'l4-synthetic-only',
                'workflow_run': {'id': run_id, 'head_sha': head},
                'size_in_bytes': len(raw_zip), 'digest': 'sha256:' + hashlib.sha256(raw_zip).hexdigest()}
    responses = {'/actions/runs/%d' % run_id: registry.canonical_bytes(run),
                 '/actions/runs/%d/attempts/1' % run_id: registry.canonical_bytes(run),
                 '/actions/jobs/%d' % job_id: registry.canonical_bytes(job),
                 '/actions/artifacts/%d' % artifact_id: registry.canonical_bytes(artifact),
                 '/actions/artifacts/%d/zip' % artifact_id: raw_zip,
                 '/git/commits/' + checkout: registry.canonical_bytes(
                     {'sha': checkout, 'parents': [{'sha': head}]})}
    registry.import_ci_cost(root, root, name=name, run_id=run_id, job_id=job_id,
                            artifact_id=artifact_id, member='report.json', planning_upper_ms=1000,
                            fetch=responses.__getitem__)


class NativeHistoryContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='geometry-l4-native-')
        cls.directory = Path(cls.temporary.name)
        cls.template = cls.directory / 'template'
        fixed_baseline_fixture(cls.template)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.root = self.directory / self._testMethodName
        shutil.copytree(self.template, self.root)

    def tearDown(self):
        shutil.rmtree(self.root)

    def replay(self):
        with mock.patch.object(run_all, 'ROOT', self.root), \
                mock.patch.object(run_all, 'HERE', self.root / 'tests'), \
                mock.patch.object(native_shards, '__file__', str(self.root / 'tests/native_shards.py')):
            runner.NativeShardCoverage('test_workspace_historical_budget').test_workspace_historical_budget()

    def write(self, path, value):
        path.write_bytes(registry.canonical_bytes(value))

    def test_new_suite_with_own_receipt_does_not_change_historical_replay(self):
        before = {path.relative_to(self.root): path.read_bytes()
                  for path in (self.root / registry.SUITES).glob('*.json')}
        install_synthetic_suite(self.root, 'py:test_l4_independent_a', 1)
        try:
            self.replay()
        except (AssertionError, ValueError) as exc:
            self.fail('L4_NATIVE_NEW_RECEIPTED_SUITE_IS_NOT_HISTORY: ' + str(exc))
        self.assertTrue(all((self.root / path).read_bytes() == raw for path, raw in before.items()),
                        'L4_NATIVE_OLD_DECLARATIONS_UNCHANGED')

    def test_two_independent_additions_need_no_shared_allowlist_edit(self):
        install_synthetic_suite(self.root, 'py:test_l4_independent_b', 2)
        install_synthetic_suite(self.root, 'py:test_l4_independent_a', 1)
        try:
            self.replay()
        except (AssertionError, ValueError) as exc:
            self.fail('L4_NATIVE_TWO_ADDITIONS_AUTOMATIC: ' + str(exc))

    def test_historical_count_cannot_be_changed(self):
        path = self.root / registry.SUITES / 'py__test_serve.json'
        row = json.loads(path.read_bytes())
        row['expected']['count'] -= 1
        self.write(path, row)
        with self.assertRaisesRegex((AssertionError, ValueError), 'LEGACY_EXECUTION_PIN',
                                    msg='L4_NATIVE_HISTORICAL_COUNT_PIN'):
            self.replay()

    def test_historical_cost_cannot_be_changed(self):
        path = self.root / registry.COSTS / 'node__workspace_view_state.json'
        row = json.loads(path.read_bytes())
        row['planning_upper_ms'] = 999
        self.write(path, row)
        with self.assertRaisesRegex((AssertionError, ValueError), 'ADDED_NAMED_OBSERVATION',
                                    msg='L4_NATIVE_HISTORICAL_COST_PIN'):
            self.replay()

    def test_historical_suite_cannot_disappear(self):
        (self.root / registry.SUITES / 'py__test_serve.json').unlink()
        with self.assertRaisesRegex((AssertionError, ValueError), 'LEGACY_EXECUTION_PIN',
                                    msg='L4_NATIVE_HISTORICAL_SUITE_REQUIRED'):
            self.replay()

    def test_same_name_cannot_escape_to_new_order(self):
        path = self.root / registry.SUITES / 'py__test_serve.json'
        row = json.loads(path.read_bytes())
        row['order'] = 'new/py__test_serve'
        self.write(path, row)
        with self.assertRaisesRegex((AssertionError, ValueError), 'LEGACY_EXECUTION_PIN',
                                    msg='L4_NATIVE_SAME_NAME_REPLACEMENT_REJECTED'):
            self.replay()

    def test_new_suite_without_receipt_remains_rejected(self):
        install_synthetic_suite(self.root, 'py:test_l4_independent_a', 1)
        (self.root / registry.COSTS / 'py__test_l4_independent_a.json').unlink()
        with self.assertRaisesRegex((AssertionError, ValueError), 'EXACT_COST_COVERAGE',
                                    msg='L4_NATIVE_NEW_SUITE_RECEIPT_REQUIRED'):
            self.replay()

    def test_same_name_and_count_do_not_license_changed_source(self):
        install_synthetic_suite(self.root, 'py:test_l4_independent_a', 1)
        path = self.root / 'tests/test_l4_independent_a.py'
        path.write_bytes(path.read_bytes() + b'# changed after measurement\n')
        with self.assertRaisesRegex((AssertionError, ValueError), 'STALE_SUITE_SOURCE_OR_EXECUTION',
                                    msg='L4_NATIVE_NEW_SUITE_SOURCE_BOUND'):
            self.replay()

    def test_catalog_cannot_reclassify_history_by_self_consistent_edit(self):
        path = self.root / registry.LEGACY
        catalog = json.loads(path.read_bytes())
        catalog['base_sha'] = 'f' * 40
        self.write(path, catalog)
        with self.assertRaisesRegex((AssertionError, ValueError), 'L4_NATIVE_HISTORY_CATALOG_PIN',
                                    msg='L4_NATIVE_HISTORY_CATALOG_CANNOT_MOVE'):
            self.replay()

    def test_execution_catalog_cannot_be_rewritten_with_fragments(self):
        path = self.root / registry.EXECUTION_CATALOG
        catalog = json.loads(path.read_bytes())
        catalog['base_sha'] = 'e' * 40
        self.write(path, catalog)
        with self.assertRaisesRegex((AssertionError, ValueError), 'L4_NATIVE_EXECUTION_CATALOG_PIN',
                                    msg='L4_NATIVE_EXECUTION_CATALOG_CANNOT_MOVE'):
            self.replay()

    def test_matching_in_memory_row_and_cost_are_not_a_receipt(self):
        rows = registry.load_registry(self.root)
        costs = registry.timing_profile(self.root)['added']
        extra = 'py:test_l4_forged_added_cost'
        template = next(row for row in rows if row['name'] == 'py:test_panel_fill_builder')
        forged = dict(template, name=extra, order='new/py__test_l4_forged_added_cost')
        profiles = registry.timing_profile(self.root)['profiles']
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(registry, 'load_registry', return_value=[*rows, forged]))
            stack.enter_context(mock.patch.object(native_shards, 'added_suite_costs',
                                                   return_value={**costs, extra: 1000}))
            stack.enter_context(mock.patch.object(native_shards, 'measured_profiles',
                                                   return_value=[{**p, extra: 1000} for p in profiles]))
            with self.assertRaisesRegex((AssertionError, ValueError),
                                        'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS|EXACT_COST_COVERAGE',
                                        msg='L4_NATIVE_PROJECT_ONLY_AFTER_RECEIPT_VALIDATION'):
                self.replay()

    def test_reconnected_main_cohorts_have_original_positive_contracts(self):
        expected = {
            'node:w1_skeleton_presentation', 'py:test_w1_derived_host_projection',
            'node:source_schedule_app', 'node:source_timber_schedule',
            'py:test_source_timber_schedule', 'node:x1_existing_fill_session',
            'py:test_x1_existing_fill',
        }
        rows = registry.load_registry(self.root)
        self.assertEqual(expected, expected & {row['name'] for row in rows},
                         'L4_MAIN_RECONNECT_NEW_COHORTS')
        self.replay()

    def _check_positive_main_contract(self, name, change, expected_marker, marker):
        # First validate the full immutable main fixture using the real guards.
        # Then alter only the runner's in-memory accounting input so this test
        # precisely verifies preservation of #533's positive assertions.
        rows = registry.load_registry(self.root)
        costs = registry.timing_profile(self.root)['added']
        profiles = registry.timing_profile(self.root)['profiles']
        self.assertIn(name, {row['name'] for row in rows}, marker + '_FIXTURE')
        changed = json.loads(json.dumps(rows))
        if change == 'remove':
            changed = [row for row in changed if row['name'] != name]
        elif change == 'order':
            next(row for row in changed if row['name'] == name)['order'] += '_changed'
        elif change == 'count':
            next(row for row in changed if row['name'] == name)['expected']['count'] += 1
        else:
            raise AssertionError('L4_MAIN_RECONNECT_UNKNOWN_NEGATIVE_CONTROL')
        with mock.patch.object(registry, 'load_registry', return_value=changed), \
                mock.patch.object(native_shards, 'added_suite_costs', return_value=costs), \
                mock.patch.object(native_shards, 'measured_profiles', return_value=profiles):
            with self.assertRaisesRegex(AssertionError, expected_marker, msg=marker):
                self.replay()

    def test_reconnected_w1_positive_count_still_guards(self):
        self._check_positive_main_contract(
            'node:w1_skeleton_presentation', 'remove',
            'W1_NEW_SUITES_REGISTERED_ONCE', 'L4_MAIN_W1_ACCOUNTING_RETAINED')

    def test_reconnected_u1_positive_order_still_guards(self):
        self._check_positive_main_contract(
            'node:source_schedule_app', 'order',
            'U1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT', 'L4_MAIN_U1_ACCOUNTING_RETAINED')

    def test_reconnected_x1_exact_census_still_guards(self):
        self._check_positive_main_contract(
            'node:x1_existing_fill_session', 'count',
            'X1_NEW_SUITES_EXACT_CENSUS', 'L4_MAIN_X1_ACCOUNTING_RETAINED')



if __name__ == '__main__':
    unittest.main(verbosity=2)
