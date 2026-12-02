"""合成 Git/API 端到端接線；不是真 Actions、正式量測或產品驗收。

協調階段用實際函式。API/producer/完整原 gate 為明示 double；
native importer 與發布端資料裁判跑原碼，不手寫正式收據或成本。
"""
import base64
import copy
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import urllib.parse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO = 'ZhiQiYang/geometry-axiom'
BRANCH = 'synthetic/l2-pipeline'


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class Clock:
    def __init__(self): self.now = 0
    def __call__(self): return self.now
    def sleep(self, seconds): self.now += seconds


class GitAPI:
    """Git objects/refs are real in a private bare fixture; HTTP is a double."""
    def __init__(self, case):
        self.case, self.core = case, case.core
        self.repository = {'id': 123, 'node_id': 'R_synthetic_pipeline', 'full_name': REPO,
                           'fork': False, 'default_branch': 'main'}
        names = list(self.core.PRODUCERS.values()) + ['integration-tests.yml']
        self.workflows = {name: 10 + i for i, name in enumerate(names)}
        self.runs, self.jobs, self.artifacts, self.archives = {}, {}, {}, {}
        self.posts, self.comments, self.updates, self.commits = [], [], [], []
        self.ci_failure = self.cas_race = False
        self.racing_head = None

    def git(self, *args, raw=None, environment=None, check=True):
        env = dict(os.environ, GIT_AUTHOR_NAME='Synthetic L2', GIT_AUTHOR_EMAIL='l2@example.invalid',
                   GIT_COMMITTER_NAME='Synthetic L2', GIT_COMMITTER_EMAIL='l2@example.invalid')
        env.update(environment or {})
        process = subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '--git-dir', str(self.case.remote), *args],
                                 input=raw, capture_output=True, env=env, check=check)
        return process.stdout if check else process

    def head(self):
        return self.git('rev-parse', 'refs/heads/' + BRANCH).decode().strip()

    def commit(self, ident):
        data = self.git('cat-file', '-p', ident).decode().split('\n\n', 1)[0].splitlines()
        return {'sha': ident, 'tree': {'sha': next(x[5:] for x in data if x.startswith('tree '))},
                'parents': [{'sha': x[7:]} for x in data if x.startswith('parent ')]}

    def json(self, method, endpoint, data=None):
        self.posts.append((method, endpoint, copy.deepcopy(data)))
        if method == 'GET' and endpoint == '':
            return copy.deepcopy(self.repository)
        if method == 'GET' and endpoint == '/pulls/536':
            return {'number': 536, 'state': 'open',
                    'head': {'repo': self.repository, 'ref': BRANCH, 'sha': self.head()},
                    'base': {'repo': self.repository, 'ref': 'main', 'sha': self.case.base}}
        if method == 'GET' and endpoint == '/actions/runs/901/attempts/1':
            owner = {'login': 'ZhiQiYang', 'id': 59477728, 'type': 'User'}
            return {'id': 901, 'run_attempt': 1, 'path': '.github/workflows/evidence-adopt.yml',
                    'head_sha': self.case.base, 'head_branch': 'main', 'event': 'workflow_dispatch',
                    'actor': owner, 'triggering_actor': owner}
        if method == 'GET' and endpoint.startswith('/contents/'):
            route = urllib.parse.urlsplit(endpoint)
            ref = urllib.parse.parse_qs(route.query)['ref'][0]
            path = route.path[len('/contents/'):]
            return {'type': 'file', 'sha': self.git('rev-parse', ref + ':' + path).decode().strip()}
        if method == 'GET' and endpoint.startswith('/actions/workflows/'):
            name = endpoint.split('/')[-1]
            return {'id': self.workflows[name], 'path': '.github/workflows/' + name, 'state': 'active'}
        if method == 'POST' and endpoint.endswith('/dispatches'):
            return self.dispatch(int(endpoint.split('/')[3]), data)
        if method == 'GET' and endpoint.startswith('/actions/runs/'):
            return copy.deepcopy(self.runs[int(endpoint.split('/')[3])])
        if method == 'GET' and endpoint.startswith('/actions/jobs/'):
            return copy.deepcopy(self.jobs[int(endpoint.split('/')[3])])
        if method == 'GET' and endpoint.startswith('/actions/artifacts/'):
            return copy.deepcopy(self.artifacts[int(endpoint.split('/')[3])])
        return self.git_json(method, endpoint, data)

    def git_json(self, method, endpoint, data):
        if method == 'GET' and endpoint.startswith('/git/commits/'):
            return self.commit(endpoint.split('/')[-1])
        if method == 'GET' and endpoint.startswith('/git/trees/'):
            entries = []
            for row in self.git('ls-tree', '-z', endpoint.split('/')[-1]).split(b'\0'):
                if row:
                    meta, name = row.split(b'\t', 1)
                    mode, kind, sha = meta.decode().split()
                    entries.append({'path': name.decode(), 'mode': mode, 'type': kind, 'sha': sha})
            return {'tree': entries, 'truncated': False}
        if method == 'GET' and endpoint.startswith('/git/blobs/'):
            return {'encoding': 'base64', 'content': base64.b64encode(self.git('cat-file', 'blob', endpoint.split('/')[-1])).decode()}
        if method == 'POST' and endpoint == '/git/blobs':
            return {'sha': self.git('hash-object', '-w', '--stdin', raw=base64.b64decode(data['content'], validate=True)).decode().strip()}
        if method == 'POST' and endpoint == '/git/trees':
            with tempfile.TemporaryDirectory(prefix='l2-pipeline-index-') as folder:
                env = {'GIT_INDEX_FILE': str(Path(folder) / 'index')}
                self.git('read-tree', data['base_tree'], environment=env)
                for row in data['tree']:
                    self.git('update-index', '--add', '--cacheinfo', row['mode'] + ',' + row['sha'] + ',' + row['path'], environment=env)
                return {'sha': self.git('write-tree', environment=env).decode().strip()}
        if method == 'POST' and endpoint == '/git/commits':
            ident = self.git('commit-tree', data['tree'], *[part for parent in data['parents'] for part in ('-p', parent)],
                             raw=data['message'].encode()).decode().strip()
            self.commits.append(ident)
            return self.commit(ident)
        if method == 'POST' and endpoint == '/issues/536/comments':
            self.comments.append(data['body'])
            return {'html_url': 'https://github.com/' + REPO + '/issues/536#synthetic-comment'}
        raise AssertionError('P536L2_PIPELINE_UNEXPECTED_API: ' + method + ' ' + endpoint)

    def dispatch(self, workflow_id, data):
        name = next(key for key, value in self.workflows.items() if value == workflow_id)
        self.core.require(data.get('return_run_details') is True, 'SYNTHETIC_DISPATCH_DETAILS_REQUIRED')
        if name == 'integration-tests.yml' and self.ci_failure:
            raise self.core.Rejected('L2_SYNTHETIC_CI_UNAVAILABLE')
        ident = 101 + len(self.runs)
        head = self.case.base if data['ref'] == 'main' else self.head()
        run = {'id': ident, 'workflow_id': workflow_id, 'run_attempt': 1,
               'path': '.github/workflows/' + name, 'event': 'workflow_dispatch',
               'repository': self.repository, 'head_repository': self.repository,
               'head_sha': head, 'head_branch': data['ref'], 'status': 'completed', 'conclusion': 'success',
               'html_url': 'https://github.com/' + REPO + '/actions/runs/' + str(ident)}
        self.runs[ident] = run
        if name == 'native-suite-measure.yml':
            job_id, artifact_id = 102, 103
            job = {'id': job_id, 'name': 'Measure one native suite', 'run_id': ident, 'run_attempt': 1,
                   'head_sha': head, 'status': 'completed', 'conclusion': 'success',
                   'html_url': run['html_url'] + '/job/' + str(job_id)}
            self.jobs[job_id] = job
            raw = self.case.producer(ident, head)
            self.archives[artifact_id] = raw
            self.artifacts[artifact_id] = {'id': artifact_id, 'name': 'native-suite-measurement', 'expired': False,
                'size_in_bytes': len(raw), 'digest': 'sha256:' + self.core.sha(raw),
                'workflow_run': {'id': ident, 'head_sha': head, 'head_branch': BRANCH,
                                 'repository_id': 123, 'head_repository_id': 123}}
        return {'workflow_run_id': ident}

    def pages(self, endpoint, field):
        if field == 'workflow_runs':
            ident = int(endpoint.split('/')[3])
            branch = urllib.parse.parse_qs(urllib.parse.urlsplit(endpoint).query)['branch'][0]
            return [copy.deepcopy(row) for row in self.runs.values()
                    if row['workflow_id'] == ident and row['head_branch'] == branch]
        run_id = int(endpoint.split('/')[3])
        rows = self.jobs if field == 'jobs' else self.artifacts
        return [copy.deepcopy(row) for row in rows.values()
                if (row['run_id'] if field == 'jobs' else row['workflow_run']['id']) == run_id]

    def bytes(self, method, endpoint):
        return self.archives[int(endpoint.split('/')[3])]

    def fetch(self, endpoint):
        return self.bytes('GET', endpoint) if endpoint.endswith('/zip') else self.core.canonical(self.json('GET', endpoint))

    def graphql(self, query, variables):
        rows = variables['input']['refUpdates']
        self.core.require(len(rows) == 1 and rows[0]['force'] is False, 'SYNTHETIC_ONE_NONFORCE_REF')
        row = rows[0]
        if self.cas_race:
            old = self.head()
            tree = self.commit(old)['tree']['sha']
            self.racing_head = self.git('commit-tree', tree, '-p', old, raw=b'Concurrent synthetic owner update').decode().strip()
            self.git('update-ref', 'refs/heads/' + BRANCH, self.racing_head, old)
        result = self.git('update-ref', row['name'], row['afterOid'], row['beforeOid'], check=False)
        self.core.require(result.returncode == 0, 'SYNTHETIC_ATOMIC_HEAD_CHANGED')
        self.updates.append(copy.deepcopy(row))
        return {'data': {'updateRefs': {'clientMutationId': None}}}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        for filename in ('evidence_adopt.py', 'evidence_adopt_actions.py', 'evidence_adopt_stage.py',
                         'evidence_adopt_native_payload.py', 'evidence_adopt_canvas_payload.py', 'evidence_adopt_payload.py'):
            self.assertTrue((HERE / filename).is_file(), 'P536L2_PIPELINE_IMPLEMENTED:' + filename)
        self.core = load(HERE / 'evidence_adopt.py', 'l2_pipeline_core')
        self.actions = load(HERE / 'evidence_adopt_actions.py', 'l2_pipeline_actions')
        self.stage = load(HERE / 'evidence_adopt_stage.py', 'l2_pipeline_stage')
        self.fixtures = load(HERE / 'test_evidence_adopt_native_payload.py', 'l2_pipeline_native_fixture')
        self.temporary = tempfile.TemporaryDirectory(prefix='l2-pipeline-')
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        template = self.folder / 'template'; template.mkdir()
        fixture = self.fixtures.NativeFixture(self.core, template)
        self.name, self.record = fixture.name, fixture.record
        self.suite_path = str(fixture.suite_path)
        self.source_path = str(fixture.source_path)
        self.source = self.folder / 'source'; self.source.mkdir()
        for path in ['.github/workflows/' + name for name in self.core.PRODUCERS.values()] + ['.github/actions/install-cjk-fonts/action.yml']:
            target = self.source / path; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / path).read_bytes())
        load(HERE / 'test_evidence_adopt_sources_hardening.py', 'l2_control_fixture').seed_control_fixture(self.source)
        (self.source / 'README').write_text('Synthetic pipeline. No official evidence.\n')
        self.work_git(self.source, 'init', '-q', '--initial-branch=main')
        self.work_git(self.source, 'add', '.')
        self.work_git(self.source, 'commit', '-qm', 'synthetic main')
        self.base = self.work_git(self.source, 'rev-parse', 'HEAD').decode().strip()
        self.work_git(self.source, 'checkout', '-qb', BRANCH)
        for path, raw in fixture.prior.items():
            target = self.source / path; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
        self.work_git(self.source, 'add', '.')
        self.work_git(self.source, 'commit', '-qm', 'synthetic pending suite')
        self.head = self.work_git(self.source, 'rev-parse', 'HEAD').decode().strip()
        self.remote = self.folder / 'remote.git'
        subprocess.run(['git', 'clone', '-q', '--bare', str(self.source), str(self.remote)], check=True)
        self.target = self.folder / 'target'
        subprocess.run(['git', 'clone', '-q', str(self.remote), str(self.target)], check=True)
        self.work_git(self.target, 'checkout', '-q', '--detach', self.head)
        self.api, self.clock = GitAPI(self), Clock()
        self.gates, self.phases = [], []
        self.fail_gate = None
        self.context = self.plan_value = self.runs_value = self.candidate = self.publication = self.ci = None
        self.env = {'GITHUB_ACTOR': 'ZhiQiYang', 'GITHUB_TRIGGERING_ACTOR': 'ZhiQiYang',
                    'GITHUB_REPOSITORY': REPO, 'GITHUB_REF': 'refs/heads/main',
                    'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_SHA': self.base,
                    'GITHUB_RUN_ID': '901', 'GITHUB_RUN_ATTEMPT': '1'}

    def work_git(self, root, *args):
        return subprocess.check_output(['git', '-c', 'core.hooksPath=/dev/null',
            '-c', 'user.name=Synthetic L2', '-c', 'user.email=l2@example.invalid', '-C', str(root), *args],
            stderr=subprocess.STDOUT)

    def producer(self, run_id, head):
        self.assertEqual(run_id, 101, 'P536L2_PIPELINE_SINGLE_NATIVE_RUN')
        self.produced = self.fixtures.NativeFixture(self.core, self.target, head=head)
        self.assertFalse(self.work_git(self.target, 'status', '--porcelain').strip(),
                         'P536L2_PIPELINE_PRODUCER_LEAVES_SOURCE_CLEAN')
        return self.produced.archive

    def commands(self, argv, root, logs, label, **kwargs):
        """Original gate outputs are doubles; native import executes real code."""
        argv = list(map(str, argv)); self.gates.append(label)
        if label == 'canvas-plan':
            value = {'schema': 'geometry-canvas-measurement-plan/1', 'ids': [], 'sections': [], 'acceptance': False}
        elif label == 'mutation-plan':
            value = {'schema': 'geometry-mutation-record-plan/2', 'integrity_ok': True,
                     'head': self.head, 'blocking_ids': [], 'rerun_ids': [], 'strict_exit': 0}
        elif label == 'architecture-plan':
            value = {'ok': True}
        elif label.startswith('native-import-'):
            original = self.produced.original
            record = self.core.parse((Path(root) / self.suite_path).read_bytes())
            with mock.patch.object(original, 'load_registry', return_value=[record]):
                rows = original.import_ci_cost(root, Path(argv[argv.index('--out') + 1]),
                    name=argv[argv.index('--import-suite') + 1], run_id=int(argv[argv.index('--run-id') + 1]),
                    job_id=int(argv[argv.index('--job-id') + 1]), artifact_id=int(argv[argv.index('--artifact-id') + 1]),
                    member=argv[argv.index('--member') + 1], planning_upper_ms=int(argv[argv.index('--planning-upper-ms') + 1]),
                    fetch=self.api.fetch)
            value = {'files': rows}
        elif label in ('registry-check', 'registry-self-test', 'mutation-check', 'architecture-check'):
            if label == self.fail_gate:
                raise self.core.Rejected('L2_SYNTHETIC_FINAL_GATE_FAILED: ' + label)
            value = {'ok': True, 'synthetic_gate_double': True}
        else:
            raise AssertionError('P536L2_PIPELINE_UNEXPECTED_COMMAND: ' + label)
        return subprocess.CompletedProcess(argv, 0, self.core.canonical(value), b'')

    def pipeline(self):
        results = {key: {'result': 'skipped'} for key in ('prepare', 'plan', 'dispatch', 'stage', 'publish', 'dispatch-ci')}
        current = 'prepare'
        try:
            self.context = self.core.prepare(self.api, '536', self.env)
            results[current]['result'] = 'success'; self.phases.append(current)
            current = 'plan'
            with mock.patch.object(self.stage, 'discover_native', return_value=[{'name': self.name, 'reason': 'pending-ci-census'}]), \
                 mock.patch.object(self.core, 'command', side_effect=self.commands):
                self.plan_value = self.stage.plan(self.core, self.context, self.target, ROOT, self.folder / 'plan-logs')
            results[current]['result'] = 'success'; self.phases.append(current)
            current = 'dispatch'
            self.runs_value = self.actions.dispatch_all(self.core, self.api, self.context, self.plan_value,
                self.folder / 'runs.json', sleep=self.clock.sleep, clock=self.clock)
            results[current]['result'] = 'success'; self.phases.append(current)
            current = 'stage'
            with mock.patch.object(self.core, 'command', side_effect=self.commands):
                self.candidate = self.stage.stage(self.core, self.api, self.context, self.plan_value, self.runs_value,
                    self.target, ROOT, self.folder / 'stage-logs', self.folder / 'candidate.json')
            results[current]['result'] = 'success'; self.phases.append(current)
            current = 'publish'
            files = self.core.validate_candidate(self.api, self.context, self.plan_value, self.runs_value, self.candidate)
            self.phases.append('validate-candidate')
            publication = self.core.publish_files(self.api, self.context, files,
                journal=lambda value: self.core.save(self.folder / 'publication.json', value))
            self.assertTrue(publication.pop('published'), 'P536L2_PIPELINE_NONEMPTY_PUBLICATION')
            self.publication = publication
            self.core.save(self.folder / 'publication.json', publication)
            results[current]['result'] = 'success'; self.phases.append(current)
            current = 'dispatch-ci'
            self.ci = self.actions.dispatch_ci(self.core, self.api, self.context, self.publication,
                self.folder / 'ci.json', sleep=self.clock.sleep, clock=self.clock)
            results[current]['result'] = 'success'; self.phases.append(current)
        except Exception:
            results[current]['result'] = 'failure'
            if (self.folder / 'ci.json').is_file():
                self.ci = self.core.parse((self.folder / 'ci.json').read_bytes())
            self.actions.report_result(self.core, self.api, self.context, self.runs_value, self.publication,
                self.ci, results, self.folder / 'report.json')
            self.phases.append('report')
            raise
        self.actions.report_result(self.core, self.api, self.context, self.runs_value, self.publication,
            self.ci, results, self.folder / 'report.json')
        self.phases.append('report')
        return self.publication

    def test_complete_native_pipeline_publishes_one_real_git_child_then_ci_and_report(self):
        publication = self.pipeline()
        after = self.api.head()
        self.assertNotEqual(after, self.head, 'P536L2_PIPELINE_REAL_UPDATE')
        self.assertEqual(after, publication['adopted_head'], 'P536L2_PIPELINE_PUBLISHED_HEAD')
        self.assertEqual(self.api.commit(after)['parents'], [{'sha': self.head}], 'P536L2_PIPELINE_ONE_DIRECT_CHILD')
        self.assertEqual(len(self.api.updates), 1, 'P536L2_PIPELINE_ONE_REF_UPDATE')
        self.assertEqual(self.api.git('rev-parse', 'refs/heads/main').decode().strip(), self.base, 'P536L2_PIPELINE_MAIN_UNCHANGED')
        paths = self.api.git('diff-tree', '--no-commit-id', '--name-only', '-r', after).decode().splitlines()
        self.assertEqual(sorted(paths), sorted(row['path'] for row in self.candidate['files']), 'P536L2_PIPELINE_EXACT_FILES')
        self.assertEqual(len(paths), 3, 'P536L2_PIPELINE_ORIGINAL_NATIVE_OUTPUTS')
        for row in self.candidate['files']:
            self.assertEqual(self.api.git('show', after + ':' + row['path']), base64.b64decode(row['base64']),
                             'P536L2_PIPELINE_PUBLISHED_EXACT_BYTES')
        self.assertEqual(self.phases, ['prepare', 'plan', 'dispatch', 'stage', 'validate-candidate', 'publish', 'dispatch-ci', 'report'],
                         'P536L2_PIPELINE_ALL_PHASES')
        self.assertEqual(self.ci['status'], 'queued', 'P536L2_PIPELINE_FORMAL_CI_QUEUED')
        self.assertIn('不替代 PR required checks', self.api.comments[-1], 'P536L2_PIPELINE_HONEST_CHECK_ATTACHMENT')

    def test_final_original_gate_failure_rolls_back_and_never_reaches_publisher(self):
        self.fail_gate = 'architecture-check'
        with self.assertRaisesRegex(self.core.Rejected, 'L2_SYNTHETIC_FINAL_GATE_FAILED', msg='P536L2_PIPELINE_FINAL_GATE_BLOCKS'):
            self.pipeline()
        self.assertEqual(self.api.head(), self.head, 'P536L2_PIPELINE_FAILURE_ZERO_REMOTE_UPDATE')
        self.assertEqual(self.api.updates, [], 'P536L2_PIPELINE_FAILURE_NO_REF_CALL')
        self.assertEqual(self.api.commits, [], 'P536L2_PIPELINE_FAILURE_NO_COMMIT')
        self.assertFalse((self.folder / 'candidate.json').exists(), 'P536L2_PIPELINE_FAILURE_NO_CANDIDATE')
        self.assertFalse(self.work_git(self.target, 'status', '--porcelain').strip(), 'P536L2_PIPELINE_FAILURE_CLEAN_STAGE')
        self.assertNotIn('publish', self.phases, 'P536L2_PIPELINE_FAILED_STAGE_STOPS')
        self.assertIn('publisher 未執行', self.api.comments[-1], 'P536L2_PIPELINE_REPORTS_PREPUBLICATION_FAILURE')

    def test_race_inside_ref_update_preserves_real_concurrent_head(self):
        self.api.cas_race = True
        with self.assertRaisesRegex(self.core.Rejected, 'L2_SYNTHETIC_ATOMIC_HEAD_CHANGED', msg='P536L2_PIPELINE_CAS_RACE_REJECTED'):
            self.pipeline()
        self.assertIsNotNone(self.api.racing_head, 'P536L2_PIPELINE_RACE_REALLY_OCCURRED')
        self.assertEqual(self.api.head(), self.api.racing_head, 'P536L2_PIPELINE_CONCURRENT_HEAD_PRESERVED')
        self.assertEqual(self.api.updates, [], 'P536L2_PIPELINE_NO_FORCE_UPDATE')
        self.assertNotIn('dispatch-ci', self.phases, 'P536L2_PIPELINE_FAILED_PUBLISH_NO_CI')
        self.assertIn('發布結果未確認', self.api.comments[-1], 'P536L2_PIPELINE_UNKNOWN_PUBLISH_REPORTED')

    def test_ci_failure_keeps_published_child_and_reports_unverified(self):
        self.api.ci_failure = True
        with self.assertRaisesRegex(self.core.Rejected, 'L2_SYNTHETIC_CI_UNAVAILABLE', msg='P536L2_PIPELINE_CI_FAILURE_PROPAGATES'):
            self.pipeline()
        self.assertEqual(self.api.head(), self.publication['adopted_head'], 'P536L2_PIPELINE_PUBLISHED_NOT_ROLLED_BACK')
        self.assertEqual(len(self.api.updates), 1, 'P536L2_PIPELINE_NO_RETRY_COMMIT')
        self.assertEqual(self.api.commit(self.api.head())['parents'], [{'sha': self.head}], 'P536L2_PIPELINE_CI_FAILURE_ONE_CHILD')
        self.assertIn('已採入一個提交', self.api.comments[-1], 'P536L2_PIPELINE_REPORTS_ADOPTED')
        self.assertIn('不回退', self.api.comments[-1], 'P536L2_PIPELINE_REPORTS_NO_ROLLBACK')
        self.assertEqual(self.ci['status'], 'unconfirmed', 'P536L2_PIPELINE_CI_UNCONFIRMED')


if __name__ == '__main__':
    unittest.main(verbosity=2)
