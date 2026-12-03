"""P536 L2：以原 native 匯入器生成的合成原件，驗發布端純資料守門。"""
import copy
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

from test_evidence_adopt import HEAD, NAME, context, native_report, originals

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCRIPT = HERE / 'evidence_adopt_native_payload.py'


class NativeFixture:
    """只合成 GitHub 原件；收據、count 與 cost 皆由既有 importer 生成。"""
    def __init__(self, core, root, head=HEAD, pending=True):
        self.core, self.root = core, Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.context = dict(context(), source_head=head)
        self.name, self.key = NAME, NAME.replace(':', '__')
        self.suite_path = 'tests/suites.d/' + self.key + '.json'
        self.cost_path = 'tests/native-costs.d/' + self.key + '.json'
        self.source_path = 'tests/test_l2_fixture.py'
        source = (b'import unittest\n\nclass L2Fixture(unittest.TestCase):\n'
                  b'    def test_one(self): self.assertEqual(1 + 1, 2)\n'
                  b'    def test_two(self): self.assertEqual(2 + 2, 4)\n'
                  b'    def test_three(self): self.assertEqual(3 + 3, 6)\n')
        self.record = {
            'schema': 'geometry-native-suite/1', 'name': self.name,
            'order': 'l2/000001', 'files': [self.source_path],
            'execution': {'kind': 'unittest',
                'cmd': ['{python}', '{root}/tests/_unittest_runner.py',
                        '{root}/' + self.source_path],
                'extra_env': {}, 'label': self.source_path,
                'needs': [], 'needs_node': False, 'timeout': 1200},
            'expected': {'mode': 'pending-ci-census'} if pending else
                        {'mode': 'count', 'count': 3, 'unit': 'test'}}
        self.original = core.module(ROOT / 'tests/native_registry.py',
                                    'l2_native_fixture_original')
        self.prior = {self.source_path: source,
                      self.suite_path: self.original.canonical_bytes(self.record)}
        for path, raw in self.prior.items():
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
        self.report = native_report()
        self.report.update(commit_sha=head, census_pending=pending,
                           suite_binding=self.original.measurement_binding(self.root, self.record))
        if not pending:
            self.report['expected_candidate'] = None
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as bundle:
            entry = zipfile.ZipInfo('report.json', date_time=(2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(entry, self.original.canonical_bytes(self.report))
        self.archive = stream.getvalue()
        self.run, self.jobs, self.artifact = originals()
        self.run.update(head_sha=head,
            html_url='https://github.com/ZhiQiYang/geometry-axiom/actions/runs/101')
        self.jobs[0].update(head_sha=head, html_url=self.run['html_url'] + '/job/102')
        self.artifact.update(size_in_bytes=len(self.archive),
                             digest='sha256:' + core.sha(self.archive))
        self.artifact['workflow_run']['head_sha'] = head
        self.commit = {'sha': head, 'parents': [{'sha': self.context['base_sha']}]}
        self.item = {'kind': 'native', 'name': self.name, 'run_id': 101,
                     'run_attempt': 1, 'job_id': 102, 'artifact_id': 103,
                     'artifact_name': self.artifact['name']}
        self.api_data = {
            '/actions/runs/101/attempts/1': self.run,
            '/actions/jobs/102': self.jobs[0],
            '/actions/artifacts/103': self.artifact,
            '/git/commits/' + head: self.commit}
        # importer 自身執行既有 row/binding/ZIP/API 驗證；只替換 registry 枚舉。
        sys.path.insert(0, str(ROOT / 'tests'))
        try:
            with tempfile.TemporaryDirectory(prefix='l2-native-original-import-') as staging:
                with mock.patch.object(self.original, 'load_registry', return_value=[self.record]):
                    imported = self.original.import_ci_cost(
                        self.root, Path(staging), name=self.name, run_id=101,
                        job_id=102, artifact_id=103, member='report.json',
                        planning_upper_ms=core.planning_upper(self.report['rows'][0]['seconds']),
                        fetch=self.fetch)
                self.files = [{'path': row['path'], 'mode': '100644',
                               'content': (Path(staging) / row['path']).read_bytes()}
                              for row in imported]
        finally:
            sys.path.pop(0)
        self.native = {self.key: (self.item, self.archive, self.report)}

    def fetch(self, endpoint):
        if endpoint == '/actions/artifacts/103/zip':
            return self.archive
        return self.original.canonical_bytes(self.api_data[endpoint])

    def json(self, method, endpoint, data=None):
        if method != 'GET' or data is not None:
            raise AssertionError('P536L2_NATIVE_FIXTURE_READ_ONLY_API')
        return copy.deepcopy(self.api_data[endpoint])


class NativePayloadTests(unittest.TestCase):
    def product(self, marker):
        self.assertTrue(SCRIPT.is_file(), marker + ': 需要發布端原件核對實作')
        import importlib.util
        spec = importlib.util.spec_from_file_location('l2_native_payload_test_core', HERE / 'evidence_adopt.py')
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        return core, core.module(SCRIPT, 'l2_native_payload_test_product')

    def fixture(self, marker, pending=True):
        core, product = self.product(marker)
        temporary = tempfile.TemporaryDirectory(prefix='l2-native-payload-test-')
        self.addCleanup(temporary.cleanup)
        return core, product, NativeFixture(core, temporary.name, pending=pending)

    def verify(self, product, core, fixture, files=None):
        return product.verify_native_outputs(core, fixture, fixture.context,
            fixture.native, fixture.files if files is None else files, fixture.prior.get)

    def replace_json(self, core, files, path, modify):
        result = copy.deepcopy(files)
        row = next(row for row in result if row['path'] == path)
        value = core.parse(row['content'])
        modify(value)
        row['content'] = core.canonical(value)
        return result

    def test_original_importer_positive_control(self):
        marker = 'P536L2_NATIVE_ORIGINAL_IMPORTER_CONTROL'
        core, product, fixture = self.fixture(marker)
        result = self.verify(product, core, fixture)
        self.assertEqual(result, {'verified': True, 'suites': 1}, marker)
        outputs = {row['path']: row['content'] for row in fixture.files}
        declaration = core.parse(outputs[fixture.suite_path])
        cost = core.parse(outputs[fixture.cost_path])
        self.assertEqual(declaration['expected']['count'], fixture.report['rows'][0]['total'], marker)
        self.assertEqual(cost['planning_upper_ms'], 1875, marker)
        self.assertFalse((fixture.root / fixture.cost_path).exists(), marker)
        self.assertEqual((fixture.root / fixture.suite_path).read_bytes(),
                         fixture.prior[fixture.suite_path], marker)

    def test_pending_count_must_equal_original_report(self):
        marker = 'P536L2_NATIVE_CENSUS_DERIVED'
        core, product, fixture = self.fixture(marker)
        changed = self.replace_json(core, fixture.files, fixture.suite_path,
                                    lambda value: value['expected'].update(count=4))
        with self.assertRaises(core.Rejected, msg=marker):
            self.verify(product, core, fixture, changed)

    def test_cost_must_equal_fixed_measured_formula(self):
        marker = 'P536L2_NATIVE_EXACT_COST_FORMULA'
        core, product, fixture = self.fixture(marker)
        for upper in (1874, 1876):
            with self.subTest(upper=upper):
                changed = self.replace_json(core, fixture.files, fixture.cost_path,
                                            lambda value: value.update(planning_upper_ms=upper))
                with self.assertRaises(core.Rejected, msg=marker):
                    self.verify(product, core, fixture, changed)

    def test_existing_count_cannot_be_rewritten(self):
        marker = 'P536L2_NATIVE_EXISTING_COUNT_IMMUTABLE'
        core, product, fixture = self.fixture(marker, pending=False)
        self.assertEqual(self.verify(product, core, fixture)['suites'], 1, marker)
        declaration = copy.deepcopy(fixture.record)
        declaration['expected']['count'] = 4
        changed = fixture.files + [{'path': fixture.suite_path, 'mode': '100644',
                                   'content': core.canonical(declaration)}]
        with self.assertRaises(core.Rejected, msg=marker):
            self.verify(product, core, fixture, changed)

    def test_binding_uses_actual_head_source_bytes(self):
        marker = 'P536L2_NATIVE_ACTUAL_SOURCE_BYTES'
        core, product, fixture = self.fixture(marker)
        fixture.prior[fixture.source_path] += b'\n# changed after measurement\n'
        with self.assertRaises(core.Rejected, msg=marker):
            self.verify(product, core, fixture)

    def test_live_api_attempt_must_match_receipt(self):
        marker = 'P536L2_NATIVE_LIVE_API_ATTEMPT'
        core, product, fixture = self.fixture(marker)
        fixture.api_data['/actions/runs/101/attempts/1']['run_attempt'] = 2
        with self.assertRaises(core.Rejected, msg=marker):
            self.verify(product, core, fixture)

    def test_historical_cost_cannot_be_relabelled(self):
        marker = 'P536L2_NATIVE_HISTORICAL_COST_IMMUTABLE'
        core, product, fixture = self.fixture(marker)
        fixture.prior[fixture.cost_path] = core.canonical(
            {'schema': 'geometry-native-cost/1', 'name': fixture.name,
             'kind': 'historical-timings', 'source_sha256': 'a' * 64})
        with self.assertRaises(core.Rejected, msg=marker):
            self.verify(product, core, fixture)

    def test_missing_or_extra_outputs_are_rejected(self):
        marker = 'P536L2_NATIVE_EXACT_OUTPUT_SET'
        core, product, fixture = self.fixture(marker)
        for omitted in fixture.files:
            with self.subTest(omitted=omitted['path']):
                changed = [row for row in fixture.files if row['path'] != omitted['path']]
                with self.assertRaises(core.Rejected, msg=marker):
                    self.verify(product, core, fixture, changed)
        extra = {'path': 'tests/registry-evidence/native/' + 'f' * 64 + '.json',
                 'mode': '100644', 'content': b'{}\n'}
        with self.assertRaises(core.Rejected, msg=marker):
            self.verify(product, core, fixture, fixture.files + [extra])

    def test_archive_must_be_the_official_download(self):
        marker = 'P536L2_NATIVE_OFFICIAL_ARCHIVE_BYTES'
        core, product, fixture = self.fixture(marker)
        fixture.native[fixture.key] = (fixture.item, fixture.archive + b'changed', fixture.report)
        with self.assertRaises(core.Rejected, msg=marker):
            self.verify(product, core, fixture)


if __name__ == '__main__':
    unittest.main()
