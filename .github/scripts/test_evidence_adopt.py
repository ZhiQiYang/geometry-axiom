"""P536 L2: 合成原件與真 Git repo 的拒絕／原子採入裁判；不造正式收據。"""
import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / '.github/scripts/evidence_adopt.py'
WORKFLOW = ROOT / '.github/workflows/evidence-adopt.yml'
REPO = 'ZhiQiYang/geometry-axiom'
HEAD, BASE, NEXT = 'b' * 40, 'a' * 40, 'c' * 40
NAME = 'py:test_l2_fixture'
_MODULE = None


def context():
    return dict(schema='geometry-evidence-adoption-context/1', repository=REPO,
                repository_id=123, node='R_l2_fixture', pr_number=536,
                branch='claude/l2-fixture', source_head=HEAD, base_sha=BASE,
                trusted_sha=BASE, run_id=91, run_attempt=1)


def pr():
    repo = dict(full_name=REPO, id=123, fork=False)
    return dict(number=536, state='open', merged=False, draft=False,
                head=dict(sha=HEAD, ref='claude/l2-fixture', repo=copy.deepcopy(repo)),
                base=dict(sha=BASE, ref='main', repo=copy.deepcopy(repo)))


def originals():
    run = dict(id=101, run_attempt=1, workflow_id=7, event='workflow_dispatch',
               path='.github/workflows/native-suite-measure.yml',
               status='completed', conclusion='success', head_sha=HEAD,
               head_branch='claude/l2-fixture', repository=dict(id=123, full_name=REPO),
               head_repository=dict(id=123, full_name=REPO),
               actor=dict(login='ZhiQiYang'), triggering_actor=dict(login='ZhiQiYang'))
    jobs = [dict(id=102, run_id=101, run_attempt=1, head_sha=HEAD,
                 status='completed', conclusion='success', name='Measure one native suite',
                 steps=[dict(name='Run exact suite', status='completed', conclusion='success')])]
    artifact = dict(id=103, name='native-suite-measurement', expired=False,
                    size_in_bytes=128, digest='sha256:' + 'd' * 64,
                    workflow_run=dict(id=101, head_sha=HEAD, head_branch='claude/l2-fixture',
                                      repository_id=123, head_repository_id=123))
    return run, jobs, artifact


def native_report():
    row = dict(name=NAME, total=3, passed=3, failed=0, skipped=0, allowed_skips=0,
               counted=True, ran=True, crashed=False, env_problem=False,
               process_exit_code=0, expected_problem='', seconds=1.25)
    return dict(schema='geometry-native-measurement/1', acceptance=False,
                source_stable=True, commit_sha=HEAD, ci_run_id='101', ci_run_attempt='1',
                exit_code=0, registry_errors=[], expected_problems=[], selected=[NAME],
                rows=[row], seconds=1.25, census_pending=True,
                expected_candidate=dict(mode='count', count=3, unit='test'),
                suite_binding=dict(name=NAME, declaration_sha256='e' * 64,
                                   files={'tests/test_l2_fixture.py': dict(bytes=16,
                                       sha256='f' * 64, lf_sha256='f' * 64)}))


def plan(verdict='killed'):
    rerun = ['M1'] if verdict in ('stale', 'unrun') else []
    blocked = ['M1'] if verdict not in ('killed', 'crashed', 'retired', 'equivalent', 'stale', 'unrun') else []
    counts = {name: 0 for name in ('killed', 'crashed', 'retired', 'equivalent',
                                  'stale', 'unrun', 'survived', 'invalid', 'blocked')}
    counts[verdict] = 1
    return dict(schema='geometry-mutation-record-plan/2', head=HEAD, tree='d' * 40,
                integrity_ok=True, strict_exit=2 if verdict == 'blocked' else int(bool(rerun or blocked)),
                current_ids=['M1'], records={'M1': dict(id='M1', verdict=verdict)},
                counts=counts, rerun_ids=rerun, blocking_ids=blocked,
                binary_bytes_reverified=False)


class FakeAPI:
    """只模擬 API 合約；遠端 ref 更新有 beforeOid 的比較語意。"""
    def __init__(self, error, race=False):
        self.error, self.race, self.remote = error, race, HEAD
        self.calls, self.updates = [], []

    def json(self, method, endpoint, data=None):
        self.calls.append((method, endpoint, copy.deepcopy(data)))
        if method == 'GET' and '/pulls/' in endpoint:
            value = pr()
            value['head']['sha'] = self.remote
            return value
        if method == 'GET' and ('/git/ref/' in endpoint or '/git/refs/' in endpoint):
            return dict(ref='refs/heads/claude/l2-fixture', node_id='REF_l2',
                        object=dict(type='commit', sha=self.remote))
        if method == 'GET' and ('/git/commits/' in endpoint or '/commits/' in endpoint):
            return dict(sha=HEAD, tree=dict(sha='d' * 40),
                        commit=dict(tree=dict(sha='d' * 40)), parents=[dict(sha=BASE)])
        if method == 'GET' and endpoint.rstrip('/').endswith(REPO):
            return dict(id=123, node_id='R_l2_fixture', full_name=REPO, default_branch='main')
        if method == 'POST' and endpoint.endswith('/git/blobs'):
            return dict(sha=hashlib.sha1(json.dumps(data, sort_keys=True).encode()).hexdigest())
        if method == 'POST' and endpoint.endswith('/git/trees'):
            return dict(sha='e' * 40)
        if method == 'POST' and endpoint.endswith('/git/commits'):
            if self.race is True:
                self.remote = NEXT
            return dict(sha='f' * 40, parents=[dict(sha=value) for value in data['parents']])
        raise self.error('P536L2_FAKE_API_UNEXPECTED: ' + method + ' ' + endpoint)

    def graphql(self, query, variables):
        self.calls.append(('GRAPHQL', query, copy.deepcopy(variables)))
        if self.race == 'at-cas':
            self.remote = NEXT
        changes = variables['input']['refUpdates']
        if len(changes) != 1:
            raise self.error('P536L2_SINGLE_REF_UPDATE')
        row = changes[0]
        if row['beforeOid'] != self.remote or row.get('force') is not False:
            raise self.error('P536L2_COMPARE_AND_SWAP_REJECTED')
        self.remote = row['afterOid']
        self.updates.append(copy.deepcopy(row))
        return {'data': {'updateRefs': {'clientMutationId': None}}}


class AdoptionTests(unittest.TestCase):
    def product(self, marker):
        # T-only 在具名斷言紅，不讓缺檔成為 import/setup error。
        self.assertTrue(SCRIPT.is_file(), marker + ': 需要實作協調器')
        global _MODULE
        if _MODULE is None:
            spec = importlib.util.spec_from_file_location('evidence_adopt_l2_test', SCRIPT)
            _MODULE = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = _MODULE
            spec.loader.exec_module(_MODULE)
        return _MODULE

    def refused(self, module, marker, function, *args):
        with self.assertRaises(module.Rejected, msg=marker):
            function(*args)

    def test_only_owner_can_trigger_or_rerun(self):
        marker = 'P536L2_OWNER_AND_RERUN_OWNER'
        m = self.product(marker)
        valid = dict(actor='ZhiQiYang', triggering_actor='ZhiQiYang', repository=REPO,
                     ref='refs/heads/main', event_name='workflow_dispatch')
        m.guard_trigger(valid)
        for key in ('actor', 'triggering_actor'):
            with self.subTest(key=key):
                self.refused(m, marker, m.guard_trigger, dict(valid, **{key: 'somebody-else'}))

    def test_trigger_must_be_trusted_main_dispatch(self):
        marker = 'P536L2_TRUSTED_MAIN_DISPATCH'
        m = self.product(marker)
        valid = dict(actor='ZhiQiYang', triggering_actor='ZhiQiYang', repository=REPO,
                     ref='refs/heads/main', event_name='workflow_dispatch')
        for change in ({'ref': 'refs/heads/untrusted'}, {'event_name': 'push'},
                       {'event_name': 'issue_comment'}, {'repository': 'elsewhere/repo'}):
            with self.subTest(change=change):
                self.refused(m, marker, m.guard_trigger, dict(valid, **change))

    def test_pr_identity_positive_control(self):
        m = self.product('P536L2_PR_VALID_CONTROL')
        m.validate_pr(pr(), context())

    def test_fork_and_foreign_repository_are_rejected(self):
        marker = 'P536L2_NO_FORK'
        m = self.product(marker)
        for change in ({'full_name': 'attacker/geometry-axiom'}, {'fork': True}, {'id': 124}):
            value = pr()
            value['head']['repo'].update(change)
            with self.subTest(change=change):
                self.refused(m, marker, m.validate_pr, value, context())

    def test_closed_pr_and_main_head_are_rejected(self):
        marker = 'P536L2_OPEN_NON_MAIN_PR'
        m = self.product(marker)
        closed = pr()
        closed['state'] = 'closed'
        self.refused(m, marker, m.validate_pr, closed, context())
        main_pr, main_context = pr(), context()
        main_pr['head']['ref'] = main_context['branch'] = 'main'
        self.refused(m, marker, m.validate_pr, main_pr, main_context)

    def test_head_and_base_drift_are_rejected(self):
        marker = 'P536L2_PIN_HEAD_AND_BASE'
        m = self.product(marker)
        for field in ('head', 'base'):
            changed = pr()
            changed[field]['sha'] = NEXT
            with self.subTest(field=field):
                self.refused(m, marker, m.validate_pr, changed, context())

    def test_official_run_positive_control(self):
        m = self.product('P536L2_RUN_VALID_CONTROL')
        m.verify_run(context(), 'native', *originals(), 'native-suite-measurement')

    def test_failed_or_unfinished_run_is_not_receipt_success(self):
        marker = 'P536L2_RUN_MUST_SUCCEED'
        m = self.product(marker)
        for change in ({'conclusion': 'failure'}, {'conclusion': 'cancelled'},
                       {'status': 'in_progress', 'conclusion': None}, {'event': 'pull_request'},
                       {'path': '.github/workflows/untrusted.yml'}):
            run, jobs, artifact = originals()
            run.update(change)
            with self.subTest(change=change):
                self.refused(m, marker, m.verify_run, context(), 'native', run, jobs,
                             artifact, 'native-suite-measurement')

    def test_failed_job_even_with_success_run_is_rejected(self):
        marker = 'P536L2_JOB_MUST_SUCCEED'
        m = self.product(marker)
        for conclusion in ('failure', 'cancelled', 'skipped', None):
            run, jobs, artifact = originals()
            jobs[0]['conclusion'] = conclusion
            with self.subTest(conclusion=conclusion):
                self.refused(m, marker, m.verify_run, context(), 'native', run, jobs,
                             artifact, 'native-suite-measurement')

    def test_expired_wrong_name_or_wrong_origin_artifact_is_rejected(self):
        marker = 'P536L2_ARTIFACT_ORIGIN'
        m = self.product(marker)
        for change in ({'expired': True}, {'name': 'other-artifact'},
                       {'workflow_run': dict(id=999, head_sha=HEAD)}):
            run, jobs, artifact = originals()
            artifact.update(change)
            with self.subTest(change=change):
                self.refused(m, marker, m.verify_run, context(), 'native', run, jobs,
                             artifact, 'native-suite-measurement')

    def test_run_head_and_job_attempt_must_match(self):
        marker = 'P536L2_RUN_HEAD_ATTEMPT'
        m = self.product(marker)
        run, jobs, artifact = originals()
        run['head_sha'] = NEXT
        self.refused(m, marker, m.verify_run, context(), 'native', run, jobs, artifact,
                     'native-suite-measurement')
        run, jobs, artifact = originals()
        jobs[0]['run_attempt'] = 2
        self.refused(m, marker, m.verify_run, context(), 'native', run, jobs, artifact,
                     'native-suite-measurement')

    def test_native_report_positive_control(self):
        m = self.product('P536L2_NATIVE_VALID_CONTROL')
        m.verify_native_report(native_report(), NAME, HEAD, 101, 1)

    def test_native_true_failure_cannot_be_imported(self):
        marker = 'P536L2_NATIVE_TRUE_FAILURE'
        m = self.product(marker)
        for key, value in (('exit_code', 1), ('registry_errors', ['bad registry']),
                           ('expected_problems', ['count mismatch'])):
            report = native_report()
            report[key] = value
            with self.subTest(key=key):
                self.refused(m, marker, m.verify_native_report, report, NAME, HEAD, 101, 1)
        report = native_report()
        report['rows'][0]['process_exit_code'] = 1
        self.refused(m, marker, m.verify_native_report, report, NAME, HEAD, 101, 1)

    def test_native_head_attempt_and_source_stability_are_bound(self):
        marker = 'P536L2_NATIVE_EXECUTION_BINDING'
        m = self.product(marker)
        for key, value in (('commit_sha', NEXT), ('ci_run_attempt', '2'),
                           ('ci_run_id', '999'), ('source_stable', False), ('acceptance', True)):
            report = native_report()
            report[key] = value
            with self.subTest(key=key):
                self.refused(m, marker, m.verify_native_report, report, NAME, HEAD, 101, 1)

    def test_cost_margin_comes_from_measurement_without_capping(self):
        marker = 'P536L2_COST_DERIVED_NO_CAP'
        m = self.product(marker)
        self.assertEqual(m.planning_upper(1.25), math.ceil(1.25 * 1500), marker)
        self.assertEqual(m.planning_upper(0.001), 2, marker)
        for value in (0, -1, True, float('nan'), float('inf'), 800, 1200):
            with self.subTest(seconds=value):
                self.refused(m, marker, m.planning_upper, value)

    def test_only_stale_or_unrun_requests_complete_mutation_family(self):
        marker = 'P536L2_MUTATION_WHOLE_FAMILY'
        m = self.product(marker)
        self.assertFalse(m.mutation_needed(plan(), HEAD), marker)
        for verdict in ('stale', 'unrun'):
            self.assertTrue(m.mutation_needed(plan(verdict), HEAD), marker + ':' + verdict)

    def test_survived_invalid_blocked_are_not_rerun_permission(self):
        marker = 'P536L2_MUTATION_BAD_REJECTED'
        m = self.product(marker)
        for verdict in ('survived', 'invalid', 'blocked'):
            with self.subTest(verdict=verdict):
                self.refused(m, marker, m.mutation_needed, plan(verdict), HEAD)

    def test_mutation_plan_cannot_hide_bad_record_or_wrong_head(self):
        marker = 'P536L2_MUTATION_PLAN_BINDING'
        m = self.product(marker)
        value = plan('blocked')
        value['blocking_ids'], value['strict_exit'] = [], 0
        self.refused(m, marker, m.mutation_needed, value, HEAD)
        value = plan()
        value['head'] = NEXT
        self.refused(m, marker, m.mutation_needed, value, HEAD)

    def test_origin_parts_keep_single_head_run_and_attempt(self):
        marker = 'P536L2_SINGLE_ORIGIN'
        m = self.product(marker)
        parts = [dict(head=HEAD, run_id='101', run_attempt='1') for _ in range(7)]
        m.verify_origin_parts(parts, HEAD, 101, 1)
        for key, value in (('head', NEXT), ('run_id', '102'), ('run_attempt', '2')):
            changed = copy.deepcopy(parts)
            changed[-1][key] = value
            with self.subTest(key=key):
                self.refused(m, marker, m.verify_origin_parts, changed, HEAD, 101, 1)

    def test_output_path_allowlist_and_protected_paths(self):
        marker = 'P536L2_PROTECTED_PATHS'
        m = self.product(marker)
        m.output_path('tests/native-costs.d/py__test_l2_fixture.json')
        m.output_path('tests/suites.d/py__test_l2_fixture.json')
        m.output_path('geometry-web/cdp_sections.d/L2.json')
        m.output_path('.github/evidence/mutations/objects/' + 'd' * 64 + '.json')
        for path in ('公理層.md', 'docs/公理層.md', '.github/workflows/x.yml',
                     '.github/actions/x/action.yml', '.github/prompts/x.md',
                     '.github/scripts/x.py', 'tests/test_changed.py',
                     '../outside', '/tmp/outside', 'tests/native-costs.d/../test_changed.py',
                     'tests\\native-costs.d\\bad.json', 'tests/native-costs.d/x.json\nother'):
            with self.subTest(path=path):
                self.refused(m, marker, m.output_path, path)

    def test_publish_creates_one_direct_child_and_atomic_nonforce_update(self):
        marker = 'P536L2_ONE_COMMIT_ATOMIC_UPDATE'
        m = self.product(marker)
        api = FakeAPI(m.Rejected)
        files = [dict(path='tests/native-costs.d/py__test_l2_fixture.json',
                      mode='100644', content=b'{"synthetic":true}\n')]
        m.publish_files(api, context(), files)
        commits = [r for r in api.calls if r[0] == 'POST' and r[1].endswith('/git/commits')]
        self.assertEqual(len(commits), 1, marker)
        self.assertEqual(commits[0][2]['parents'], [HEAD], marker)
        self.assertEqual(len(api.updates), 1, marker)
        self.assertEqual(api.updates[0]['beforeOid'], HEAD, marker)
        self.assertIs(api.updates[0]['force'], False, marker)
        self.assertEqual(api.remote, 'f' * 40, marker)

    def test_publish_noop_does_not_create_empty_commit(self):
        marker = 'P536L2_NO_EMPTY_COMMIT'
        m = self.product(marker)
        api = FakeAPI(m.Rejected)
        m.publish_files(api, context(), [])
        self.assertFalse([r for r in api.calls if r[0] in ('POST', 'GRAPHQL')], marker)
        self.assertEqual(api.remote, HEAD, marker)

    def test_head_race_after_validation_cannot_overwrite_remote(self):
        marker = 'P536L2_HEAD_ATOMIC_RACE'
        m = self.product(marker)
        api = FakeAPI(m.Rejected, race=True)
        files = [dict(path='tests/native-costs.d/py__test_l2_fixture.json',
                      mode='100644', content=b'{"synthetic":true}\n')]
        self.refused(m, marker, m.publish_files, api, context(), files)
        self.assertEqual(api.remote, NEXT, marker)
        self.assertEqual(api.updates, [], marker)

    def test_race_inside_server_compare_and_swap_cannot_overwrite_remote(self):
        marker = 'P536L2_SERVER_COMPARE_AND_SWAP'
        m = self.product(marker)
        api = FakeAPI(m.Rejected, race='at-cas')
        files = [dict(path='tests/native-costs.d/py__test_l2_fixture.json',
                      mode='100644', content=b'{"synthetic":true}\n')]
        self.refused(m, marker, m.publish_files, api, context(), files)
        self.assertTrue(any(row[0] == 'GRAPHQL' for row in api.calls), marker)
        self.assertEqual(api.remote, NEXT, marker)
        self.assertEqual(api.updates, [], marker)

    def test_publish_rejects_protected_symlink_and_gitlink_entries(self):
        marker = 'P536L2_NO_LINKED_OR_PROTECTED_PUBLISH'
        m = self.product(marker)
        for path, mode in (('.github/scripts/injected.py', '100644'),
                           ('tests/native-costs.d/link.json', '120000'),
                           ('tests/native-costs.d/module.json', '160000')):
            api = FakeAPI(m.Rejected)
            with self.subTest(path=path, mode=mode):
                self.refused(m, marker, m.publish_files, api, context(),
                             [dict(path=path, mode=mode, content=b'synthetic')])
                self.assertEqual(api.remote, HEAD, marker)
                self.assertEqual(api.updates, [], marker)

    def git(self, root, *args):
        return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.STDOUT)

    def fixture_repo(self, root):
        self.git(root, 'init', '-q')
        path = root / 'tests/native-costs.d/fixture.json'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'{"before":true}\n')
        self.git(root, 'add', '.')
        self.git(root, '-c', 'user.name=L2 Fixture', '-c', 'user.email=l2@example.invalid',
                 'commit', '-qm', 'synthetic baseline')
        return self.git(root, 'rev-parse', 'HEAD').decode().strip()

    def test_transaction_two_imports_then_failure_restores_real_repo(self):
        marker = 'P536L2_TRANSACTION_ROLLBACK'
        m = self.product(marker)
        with tempfile.TemporaryDirectory(prefix='l2-transaction-') as temporary:
            root = Path(temporary)
            head = self.fixture_repo(root)
            def first(work):
                (work / 'tests/native-costs.d/fixture.json').write_bytes(b'{"after":true}\n')
            def second(work):
                (work / 'tests/native-costs.d/new.json').write_bytes(b'{"new":true}\n')
            def failure(work):
                raise m.Rejected('synthetic second family failed')
            self.refused(m, marker, m.stage_transaction, root, [first, second], [failure], head)
            self.assertEqual((root / 'tests/native-costs.d/fixture.json').read_bytes(),
                             b'{"before":true}\n', marker)
            self.assertFalse((root / 'tests/native-costs.d/new.json').exists(), marker)
            self.assertEqual(self.git(root, 'status', '--porcelain'), b'', marker)
            self.assertEqual(self.git(root, 'rev-parse', 'HEAD').decode().strip(), head, marker)

    def test_transaction_success_exports_exact_regular_bytes(self):
        marker = 'P536L2_TRANSACTION_EXPORT'
        m = self.product(marker)
        with tempfile.TemporaryDirectory(prefix='l2-transaction-') as temporary:
            root = Path(temporary)
            head = self.fixture_repo(root)
            payload = b'{"after":true}\n'
            def write(work):
                (work / 'tests/native-costs.d/fixture.json').write_bytes(payload)
            files = m.stage_transaction(root, [write], [], head)
            self.assertEqual(files, [dict(path='tests/native-costs.d/fixture.json',
                                         mode='100644', content=payload)], marker)
            self.assertEqual(self.git(root, 'rev-parse', 'HEAD').decode().strip(), head, marker)

    def test_transaction_symlink_is_rejected_and_removed(self):
        marker = 'P536L2_TRANSACTION_NO_SYMLINK'
        m = self.product(marker)
        with tempfile.TemporaryDirectory(prefix='l2-transaction-') as temporary:
            root = Path(temporary)
            head = self.fixture_repo(root)
            def linked(work):
                (work / 'tests/native-costs.d/link.json').symlink_to('fixture.json')
            self.refused(m, marker, m.stage_transaction, root, [linked], [], head)
            self.assertFalse((root / 'tests/native-costs.d/link.json').is_symlink(), marker)
            self.assertEqual(self.git(root, 'status', '--porcelain'), b'', marker)

    def test_transaction_gitlink_is_rejected_without_changing_head(self):
        marker = 'P536L2_TRANSACTION_NO_GITLINK'
        m = self.product(marker)
        with tempfile.TemporaryDirectory(prefix='l2-transaction-') as temporary:
            root = Path(temporary)
            head = self.fixture_repo(root)
            def linked(work):
                self.git(work, 'update-index', '--add', '--cacheinfo',
                         '160000,' + head + ',tests/native-costs.d/module.json')
            self.refused(m, marker, m.stage_transaction, root, [linked], [], head)
            self.assertEqual(self.git(root, 'status', '--porcelain'), b'', marker)
            self.assertEqual(self.git(root, 'rev-parse', 'HEAD').decode().strip(), head, marker)

    def test_migration_enumerates_complete_source_tree_instead_of_candidate_claims(self):
        import base64
        marker = 'P536L2_MIGRATION_IDS_FROM_IMMUTABLE_TREE'
        m = self.product(marker)
        old = dict(schema='geometry-mutation-record-ref/1', id='M1')
        current = dict(schema='geometry-mutation-record-selector/2', id='M2')
        entries = [dict(path=name + '.json', mode='100644', type='blob', sha=name)
                   for name in ('M1', 'M2', 'format')]
        responses = {'/git/trees/refs-tree': dict(truncated=False, tree=entries)}
        for key, value in (('M1', old), ('M2', current)):
            responses['/git/blobs/' + key] = dict(encoding='base64',
                content=base64.b64encode(m.canonical(value)).decode())
        class API:
            def json(self, method, path):
                self_outer.assertEqual(method, 'GET', marker)
                return responses[path]
        self_outer = self
        lookup = lambda path: dict(mode='040000', type='tree', sha='refs-tree')
        self.assertEqual(m.legacy_migration_ids(API(), lookup), ['M1'], marker)
        self.assertEqual(m.legacy_migration_ids(API(), lambda path: None), [], marker)
        responses['/git/trees/refs-tree']['truncated'] = True
        self.refused(m, marker, m.legacy_migration_ids, API(), lookup)
        responses['/git/trees/refs-tree']['truncated'] = False
        entries[0]['mode'] = '120000'
        self.refused(m, marker, m.legacy_migration_ids, API(), lookup)

    def test_artifact_context_cannot_change_trusted_prepare_pr_head_or_base(self):
        marker = 'P536L2_CONTEXT_BOUND_TO_PREPARE_OUTPUTS'
        m = self.product(marker)
        env = dict(GITHUB_REPOSITORY=REPO, GITHUB_RUN_ID='91', GITHUB_RUN_ATTEMPT='1',
                   GITHUB_SHA=BASE, L2_PREPARED_PR='536', L2_PREPARED_HEAD=HEAD, L2_PREPARED_BASE=BASE)
        m.validate_context(context(), env)
        for key, value in (('pr_number', 537), ('source_head', NEXT), ('base_sha', NEXT)):
            with self.subTest(key=key):
                self.refused(m, marker, m.validate_context, dict(context(), **{key: value}), env)
        self.assertEqual(WORKFLOW.read_text().count('L2_PREPARED_HEAD:'), 6, marker)
        self.assertEqual(WORKFLOW.read_text().count('L2_PREPARED_PR:'), 6, marker)
        self.assertEqual(WORKFLOW.read_text().count('L2_PREPARED_BASE:'), 6, marker)

    def test_workflow_does_not_retrigger_on_its_own_push(self):
        marker = 'P536L2_WORKFLOW_NO_SELF_LOOP'
        self.assertTrue(WORKFLOW.is_file(), marker + ': 需要 workflow')
        source = WORKFLOW.read_text(encoding='utf-8')
        header = source.partition('\njobs:')[0]
        self.assertRegex(header, r'(?m)^  workflow_dispatch:', marker)
        self.assertNotRegex(header, r'(?m)^  (push|pull_request|pull_request_target|workflow_run|issue_comment):', marker)
        self.assertIn('concurrency:', header, marker)
        self.assertIn('github.triggering_actor', source, marker)
        self.assertNotIn('secrets.OPENAI', source, marker)


if __name__ == '__main__':
    unittest.main()
