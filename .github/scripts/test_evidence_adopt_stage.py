"""L2 staging orchestration; fixtures/doubles here are not formal receipts."""
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import types
import unittest
from unittest import mock
import zipfile

HERE = Path(__file__).resolve().parent


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class StageTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue((HERE / 'evidence_adopt_stage.py').is_file(), 'P536L2_STAGE_IMPLEMENTED')
        self.stage = load(HERE / 'evidence_adopt_stage.py', 'stage_under_test')
        self.core = load(HERE / 'evidence_adopt.py', 'core_for_stage_test')
        self.temporary = tempfile.TemporaryDirectory(prefix='l2-stage-fixture-')
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.root = self.folder / 'repo'
        self.root.mkdir()
        (self.root / 'README').write_text('Synthetic repo; no CI evidence.\n')
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        self.core.git(self.root, 'add', 'README')
        self.core.git(self.root, '-c', 'user.name=Synthetic', '-c', 'user.email=test@example.invalid',
                      'commit', '-qm', 'synthetic base')
        self.head = self.core.git(self.root, 'rev-parse', 'HEAD').decode().strip()
        self.context = {'schema': self.core.CONTEXT_SCHEMA, 'repository': self.core.REPOSITORY,
                        'repository_id': 1, 'node': 'synthetic-node', 'pr_number': 7,
                        'branch': 'test/l2', 'source_head': self.head, 'base_sha': self.head,
                        'trusted_sha': self.head, 'run_id': 1, 'run_attempt': 1}
        self.plan = {'schema': 'geometry-evidence-adoption-plan/1', 'context': self.context,
                     'tasks': [{'kind': 'native', 'name': 'py:test_example', 'reason': 'pending-ci-census'}],
                     'migration': False, 'mutation_ids': [],
                     'tree': self.core.git(self.root, 'rev-parse', 'HEAD^{tree}').decode().strip(),
                     'acceptance': False}
        self.item = {'kind': 'native', 'name': 'py:test_example', 'run_id': 11, 'run_attempt': 1,
                     'job_id': 21, 'artifact_id': 31, 'workflow_id': 41,
                     'run_url': self.core.REPOSITORY + '/synthetic-run'}
        self.runs = {'schema': 'geometry-evidence-adoption-runs/1', 'context': self.context,
                     'complete': True, 'runs': [self.item]}
        report = {'schema': 'geometry-native-measurement/1', 'acceptance': False,
                  'exit_code': 0, 'registry_errors': [], 'expected_problems': [], 'source_stable': True,
                  'commit_sha': self.head, 'ci_run_id': '11', 'ci_run_attempt': '1',
                  'selected': ['py:test_example'], 'rows': [{'name': 'py:test_example', 'seconds': 0.2,
                      'process_exit_code': 0, 'failed': 0, 'crashed': False, 'env_problem': False}],
                  'census_pending': True}
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            archive.writestr('report.json', self.core.canonical(report))
        raw = stream.getvalue()
        self.report, self.original_zip = report, raw
        repository = {'id': 1, 'full_name': self.core.REPOSITORY}
        self.responses = {
            '/pulls/7': {'number': 7, 'state': 'open', 'head': {'repo': repository, 'ref': 'test/l2', 'sha': self.head},
                         'base': {'repo': repository, 'ref': 'main', 'sha': self.head}},
            '/actions/runs/11/attempts/1': {'id': 11, 'workflow_id': 41, 'path': '.github/workflows/native-suite-measure.yml',
                'event': 'workflow_dispatch', 'repository': repository, 'head_sha': self.head, 'head_branch': 'test/l2',
                'run_attempt': 1, 'status': 'completed', 'conclusion': 'success'},
            '/actions/artifacts/31': {'id': 31, 'name': 'native-suite-measurement', 'expired': False,
                'digest': 'sha256:' + hashlib.sha256(raw).hexdigest(), 'workflow_run': {'id': 11, 'head_sha': self.head}},
        }
        self.jobs = [{'id': 21, 'name': 'Measure one native suite', 'run_id': 11, 'run_attempt': 1,
                      'head_sha': self.head, 'status': 'completed', 'conclusion': 'success'}]
        self.api = types.SimpleNamespace(json=lambda method, endpoint: self.responses[endpoint],
            pages=lambda endpoint, field: self.jobs, bytes=lambda method, endpoint: raw)
        load(HERE / 'test_evidence_adopt_sources_hardening.py', 'stage_control_fixture').attach_synthetic_control_sources(
            self.api, {self.head}, self.addCleanup, contents=True)
        self.logs = self.folder / 'logs'
        self.out = self.folder / 'candidate.json'
        self.calls = []

    def commands(self, argv, root, logs, label, **kwargs):
        """Record the original-tool call boundary; never issue a real receipt."""
        argv = list(map(str, argv))
        self.calls.append((label, argv))
        result = b'{}'
        if '--import-suite' in argv:
            stage = Path(argv[argv.index('--out') + 1])
            source = self.core.canonical({'synthetic': 'not a formal CI receipt',
                'report': self.report, 'archive_base64': base64.b64encode(self.original_zip).decode('ascii'),
                'run': {'id': 11, 'run_attempt': 1}, 'job': {'id': 21}, 'artifact': {'id': 31}})
            digest = self.core.sha(source)
            payloads = {
                'tests/registry-evidence/native/' + digest + '.json': source,
                'tests/native-costs.d/py__test_example.json': self.core.canonical({'source_sha256': digest, 'synthetic': True}),
                'tests/suites.d/py__test_example.json': self.core.canonical({'synthetic': True}),
            }
            rows = []
            for name, raw in payloads.items():
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
                rows.append({'path': name, 'bytes': len(raw), 'sha256': self.core.sha(raw)})
            result = self.core.canonical({'files': rows})
        return subprocess.CompletedProcess(argv, 0, result, b'')

    def execute(self):
        return self.stage.stage(self.core, self.api, self.context, self.plan, self.runs,
                                self.root, HERE.parents[1], self.logs, self.out)

    def test_original_importer_and_all_original_final_checks_precede_candidate(self):
        with mock.patch.object(self.core, 'command', side_effect=self.commands):
            candidate = self.execute()
        self.assertTrue(self.out.is_file(), 'P536L2_STAGE_SUCCESS_EXPORT')
        self.assertEqual(candidate, self.core.parse(self.out.read_bytes()))
        self.assertEqual(candidate['plan_sha256'], self.core.sha(self.core.canonical(self.plan)))
        self.assertEqual(len(candidate['files']), 3)
        for row in candidate['files']:
            raw = base64.b64decode(row['base64'], validate=True)
            self.assertEqual(row['sha256'], self.core.sha(raw), 'P536L2_EXPORT_EXACT_BYTES')
        commands = [argv for _, argv in self.calls]
        native = next(argv for argv in commands if '--import-suite' in argv)
        self.assertEqual(native[native.index('--member') + 1], 'report.json')
        self.assertEqual(native[native.index('--run-id') + 1], '11')
        self.assertTrue(any('registry-check' in label for label, _ in self.calls), 'P536L2_ORIGINAL_REGISTRY_REQUIRED')
        self.assertTrue(any('mutation-check' in label for label, _ in self.calls), 'P536L2_ORIGINAL_MUTATION_REQUIRED')
        self.assertTrue(any('architecture-check' in label for label, _ in self.calls), 'P536L2_ORIGINAL_ARCHITECTURE_REQUIRED')

    def test_final_check_failure_leaves_no_candidate_and_clean_stage(self):
        def fail(argv, root, logs, label, **kwargs):
            result = self.commands(argv, root, logs, label, **kwargs)
            if 'architecture-check' in label:
                raise self.core.Rejected('L2_SYNTHETIC_TRUE_FAILURE')
            return result
        with mock.patch.object(self.core, 'command', side_effect=fail):
            with self.assertRaisesRegex(self.core.Rejected, 'SYNTHETIC_TRUE_FAILURE'):
                self.execute()
        self.assertFalse(self.out.exists(), 'P536L2_FAILURE_ZERO_CANDIDATE')
        self.assertFalse(self.core.git(self.root, 'status', '--porcelain').strip(), 'P536L2_FAILURE_ROLLBACK')

    def test_failed_official_run_is_rejected_before_original_import(self):
        self.responses['/actions/runs/11/attempts/1']['conclusion'] = 'failure'
        with mock.patch.object(self.core, 'command', side_effect=self.commands):
            with self.assertRaisesRegex(self.core.Rejected, 'RUN_FAILED'):
                self.execute()
        self.assertEqual(self.calls, [], 'P536L2_FAILED_RUN_NO_IMPORT')
        self.assertFalse(self.out.exists(), 'P536L2_FAILED_RUN_NO_CANDIDATE')

    def test_wrong_original_digest_never_reaches_import(self):
        self.responses['/actions/artifacts/31']['digest'] = 'sha256:' + 'a' * 64
        with mock.patch.object(self.core, 'command', side_effect=self.commands):
            with self.assertRaisesRegex(self.core.Rejected, 'ARTIFACT_DIGEST'):
                self.execute()
        self.assertEqual(self.calls, [], 'P536L2_WRONG_ORIGINAL_NO_IMPORT')
        self.assertFalse(self.out.exists())

    def test_duplicate_runs_are_not_combined(self):
        self.runs['runs'].append(dict(self.item))
        with self.assertRaisesRegex(self.core.Rejected, 'EXACT_RUN_SET'):
            self.execute()
        self.assertFalse(self.out.exists(), 'P536L2_NO_PARTIAL_RUN_UNION')

    def test_migration_is_before_import_and_does_not_merge(self):
        self.plan['migration'] = True
        with mock.patch.object(self.core, 'command', side_effect=self.commands):
            self.execute()
        commands = [argv for _, argv in self.calls]
        migrate = next(i for i, argv in enumerate(commands) if 'migrate' in argv)
        native = next(i for i, argv in enumerate(commands) if '--import-suite' in argv)
        self.assertLess(migrate, native, 'P536L2_MIGRATE_BEFORE_ADOPTION')
        self.assertFalse(any('merge' in argv for argv in commands), 'P536L2_NO_MERGE_IN_ADOPTION')

    def test_native_importer_cannot_substitute_a_different_attempt(self):
        def substitute(argv, root, logs, label, **kwargs):
            self.original_zip = b'Synthetic other run bytes, not an original ZIP'
            return self.commands(argv, root, logs, label, **kwargs)
        with mock.patch.object(self.core, 'command', side_effect=substitute):
            with self.assertRaisesRegex(self.core.Rejected, 'NATIVE_IMPORT_ORIGINAL'):
                self.execute()
        self.assertFalse(self.out.exists(), 'P536L2_IMPORTED_ORIGINAL_MUST_MATCH_AUTHENTICATED_BYTES')
        self.assertFalse(self.core.git(self.root, 'status', '--porcelain').strip())

    def test_plan_exports_only_original_stale_or_unrun_mutation_ids(self):
        def outputs(argv, root, logs, label, **kwargs):
            if 'canvas-plan' in label:
                value = {'schema': 'geometry-canvas-measurement-plan/1', 'ids': [], 'sections': [], 'acceptance': False}
            elif 'mutation-plan' in label:
                value = {'integrity_ok': True, 'head': self.head, 'blocking_ids': [],
                         'rerun_ids': ['GEO_SYNTHETIC_A', 'GEO_SYNTHETIC_B'], 'strict_exit': 1}
            else:
                value = {'ok': True}
            return subprocess.CompletedProcess(argv, 0, self.core.canonical(value), b'')
        with mock.patch.object(self.stage, 'discover_native', return_value=[]), mock.patch.object(self.core, 'command', side_effect=outputs):
            plan = self.stage.plan(self.core, self.context, self.root, HERE.parents[1], self.logs)
        self.assertEqual(plan.get('mutation_ids'), ['GEO_SYNTHETIC_A', 'GEO_SYNTHETIC_B'],
                         'P536L2_MUTATION_PLAN_RERUN_IDS_PRESERVED')
        self.assertEqual(plan['tasks'], [{'kind': 'mutation', 'name': 'complete', 'reason': 'stale-or-unrun'}])

    def test_canvas_original_attempt_must_match_requested_attempt(self):
        self.item.update(kind='canvas', name='P999')
        self.plan['tasks'] = [{'kind': 'canvas', 'name': 'P999', 'reason': 'pending'}]
        manifest = {'schema': 'geometry-canvas-section-measurement/1', 'execution_sha': self.head,
                    'head_sha': self.head, 'run_id': '11', 'run_attempt': '2',
                    'acceptance': False, 'capture_verified': True, 'process_exit': 0,
                    'synthetic': 'not a formal receipt'}
        self.responses['/actions/runs/11/attempts/1']['path'] = '.github/workflows/canvas-section-measure.yml'
        self.responses['/actions/artifacts/31']['name'] = 'canvas-section-P999'
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            archive.writestr('manifest.json', self.core.canonical(manifest))
        raw = stream.getvalue()
        self.responses['/actions/artifacts/31']['digest'] = 'sha256:' + self.core.sha(raw)
        self.api.bytes = lambda method, endpoint: raw
        with mock.patch.object(self.core, 'command', side_effect=self.commands):
            with self.assertRaisesRegex(self.core.Rejected, 'CANVAS_ORIGINAL_ORIGIN'):
                self.execute()
        self.assertEqual(self.calls, [], 'P536L2_MIXED_ATTEMPT_NO_IMPORT')
        self.assertFalse(self.out.exists(), 'P536L2_MIXED_ATTEMPT_NO_CANDIDATE')

    def test_plan_classifies_only_architecture_stale_as_runnable(self):
        def outputs(argv, root, logs, label, **kwargs):
            if 'canvas-plan' in label:
                value = {'schema': 'geometry-canvas-measurement-plan/1', 'ids': [], 'sections': [], 'acceptance': False}
            elif 'mutation-plan' in label:
                value = {'integrity_ok': True, 'head': self.head, 'blocking_ids': [], 'rerun_ids': [], 'strict_exit': 0}
            else:
                return subprocess.CompletedProcess(argv, 1, b'', self.core.canonical({'error': 'INVENTORY'}))
            return subprocess.CompletedProcess(argv, 0, self.core.canonical(value), b'')
        with mock.patch.object(self.stage, 'discover_native', return_value=[]), mock.patch.object(self.core, 'command', side_effect=outputs):
            with self.assertRaisesRegex(self.core.Rejected, 'ARCHITECTURE_INVALID'):
                self.stage.plan(self.core, self.context, self.root, HERE.parents[1], self.logs)


if __name__ == '__main__':
    unittest.main()
