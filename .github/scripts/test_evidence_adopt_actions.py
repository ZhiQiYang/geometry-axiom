#!/usr/bin/env python3
"""Synthetic API controls for the main-only L2 dispatcher and reporter."""
import copy
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
MAIN, HEAD, ADOPTED = (x * 40 for x in 'abc')
REPO = 'ZhiQiYang/geometry-axiom'
TASK_CAP = 8  # Dispatch bound in the permission design; changing it is a permission change.


def load(name):
    spec = importlib.util.spec_from_file_location('l2_actions_test_' + name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


class Clock:
    def __init__(self): self.now = 0
    def __call__(self): return self.now
    def sleep(self, seconds): self.now += seconds


class API:
    def __init__(self, core, context):
        self.core, self.context = core, context
        self.repo = {'id': 27, 'full_name': REPO}
        self.pr = {'number': 536, 'state': 'open',
                   'head': {'repo': self.repo, 'ref': context['branch'], 'sha': HEAD},
                   'base': {'repo': self.repo, 'ref': 'main', 'sha': MAIN}}
        names = list(core.PRODUCERS.values()) + ['integration-tests.yml']
        self.workflows = {name: i + 11 for i, name in enumerate(names)}
        self.runs = {v: [] for v in self.workflows.values()}
        self.original = b'synthetic original artifact bytes'
        self.posts, self.comments = [], []
        self.drift = self.ambiguous = self.failed = self.bad_digest = self.change_head = False
        self.attempt_change = self.missing_artifact = False
        self.missing_response = self.unrelated_response = False

    def json(self, method, endpoint, data=None):
        if endpoint == '/pulls/536':
            if self.change_head and self.posts:
                self.pr['head']['sha'] = ADOPTED
            return copy.deepcopy(self.pr)
        if endpoint.startswith('/contents/'):
            digest = 'e' * 40 if self.drift and endpoint.endswith(HEAD) else 'f' * 40
            return {'type': 'file', 'sha': digest}
        if endpoint == '/git/commits/' + ADOPTED:
            return {'sha': ADOPTED, 'parents': [{'sha': HEAD}]}
        if method == 'GET' and endpoint.startswith('/actions/workflows/'):
            name = endpoint.split('/')[-1]
            return {'id': self.workflows[name], 'path': '.github/workflows/' + name, 'state': 'active'}
        if method == 'POST' and endpoint.endswith('/dispatches'):
            wid = int(endpoint.split('/')[3]); self.posts.append(copy.deepcopy(data))
            filename = next(name for name, value in self.workflows.items() if value == wid)
            expected_id = 100 + sum(len(r) for r in self.runs.values())
            for _ in range(2 if self.ambiguous else 1):
                ident = 100 + sum(len(r) for r in self.runs.values())
                self.runs[wid].append({'id': ident, 'workflow_id': wid, 'run_attempt': 1,
                    'path': '.github/workflows/' + filename, 'event': 'workflow_dispatch',
                    'repository': self.repo, 'head_branch': data['ref'],
                    'head_sha': MAIN if data['ref'] == 'main' else HEAD,
                    'status': 'completed', 'conclusion': 'failure' if self.failed else 'success',
                    '_inputs': data['inputs']})
            return None if self.missing_response else {'workflow_run_id': expected_id + (999 if self.unrelated_response else 0)}
        if method == 'GET' and endpoint.startswith('/actions/runs/'):
            ident = int(endpoint.split('/')[3]); row = self.find(ident)
            if self.attempt_change: row['run_attempt'] = 2
            return row
        if method == 'POST' and endpoint == '/issues/536/comments':
            self.comments.append(data['body'])
            return {'html_url': 'https://github.com/' + REPO + '/issues/536#issuecomment-1'}
        raise AssertionError((method, endpoint))

    def find(self, ident):
        return copy.deepcopy(next(row for rows in self.runs.values() for row in rows if row['id'] == ident))

    def pages(self, endpoint, field):
        if endpoint.startswith('/actions/workflows/'):
            return copy.deepcopy(self.runs[int(endpoint.split('/')[3])])
        ident = int(endpoint.split('/')[3]); row = self.find(ident)
        if field == 'jobs':
            return [{'id': 300 + ident, 'run_id': ident, 'run_attempt': 1, 'head_sha': HEAD,
                     'name': 'measure', 'status': 'completed', 'conclusion': row['conclusion']}]
        if field == 'artifacts':
            if self.missing_artifact: return []
            filename = row['path'].split('/')[-1]
            kind = next(k for k, value in self.core.PRODUCERS.items() if value == filename)
            name = row['_inputs'].get('suite', row['_inputs'].get('section', 'complete'))
            return [{'id': 500 + ident, 'name': self.core.artifact_name(kind, name), 'expired': False,
                     'workflow_run': {'id': ident, 'head_sha': HEAD},
                     'digest': 'sha256:' + ('0' * 64 if self.bad_digest else self.core.sha(self.original))}]
        raise AssertionError((endpoint, field))

    def bytes(self, method, endpoint):
        return self.original


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue((HERE / 'evidence_adopt_actions.py').is_file(), 'P536L2_ACTIONS_IMPLEMENTED')
        self.assertTrue((HERE / 'evidence_adopt.py').is_file(), 'P536L2_ACTIONS_CORE_IMPLEMENTED')
        self.core, self.actions = load('evidence_adopt'), load('evidence_adopt_actions')
        self.context = {'schema': self.core.CONTEXT_SCHEMA, 'repository': REPO, 'repository_id': 27,
                        'node': 'R_synthetic', 'pr_number': 536, 'branch': 'feature/l2',
                        'source_head': HEAD, 'base_sha': MAIN, 'trusted_sha': MAIN, 'run_id': 901, 'run_attempt': 1}
        self.plan = {'schema': 'geometry-evidence-adoption-plan/1', 'context': self.context,
                     'migration': False,
                     'acceptance': False, 'tasks': [{'kind': 'native', 'name': 'py:one'}, {'kind': 'native', 'name': 'py:two'}]}
        self.api = API(self.core, self.context)
        self.directory = tempfile.TemporaryDirectory(prefix='l2-action-test-')
        self.addCleanup(self.directory.cleanup)
        self.out = Path(self.directory.name) / 'result.json'
        self.clock = Clock()

    def dispatch(self):
        load('test_evidence_adopt_sources_hardening').attach_synthetic_control_sources(
            self.api, {MAIN, HEAD}, self.addCleanup)
        return self.actions.dispatch_all(self.core, self.api, self.context, self.plan, self.out,
                                         sleep=self.clock.sleep, clock=self.clock)

    def test_unique_new_run_for_each_exact_suite_and_complete_origin(self):
        result = self.dispatch()
        self.assertTrue(result['complete'], 'P536L2_ACTIONS_COMPLETE')
        self.assertEqual([r['run_id'] for r in result['runs']], [100, 101], 'P536L2_ACTIONS_UNIQUE_RUNS')
        self.assertEqual([r['name'] for r in result['runs']], ['py:one', 'py:two'], 'P536L2_ACTIONS_SUITE_BINDING')
        self.assertTrue(all(r['run_attempt'] == 1 for r in result['runs']), 'P536L2_ACTIONS_ATTEMPT')
        self.assertEqual([p['inputs'] for p in self.api.posts], [{'suite': 'py:one'}, {'suite': 'py:two'}], 'P536L2_ACTIONS_EXACT_INPUTS')

    def test_producer_workflow_drift_is_rejected_before_dispatch(self):
        self.api.drift = True
        with self.assertRaisesRegex(self.core.Rejected, 'L2_PRODUCER_SOURCE_DRIFT', msg='P536L2_ACTIONS_TRUSTED_PRODUCER'):
            self.dispatch()
        self.assertEqual(self.api.posts, [], 'P536L2_ACTIONS_DRIFT_ZERO_DISPATCH')

    def test_ambiguous_new_runs_are_not_guessed(self):
        self.api.ambiguous = True
        with self.assertRaisesRegex(self.core.Rejected, 'L2_AMBIGUOUS_DISPATCH_RUN', msg='P536L2_ACTIONS_NO_LATEST_GUESS'):
            self.dispatch()
        self.assertFalse(json.loads(self.out.read_text())['complete'], 'P536L2_ACTIONS_INCOMPLETE_ON_AMBIGUITY')

    def test_dispatch_requires_direct_response_and_matching_run(self):
        for flag, code in [('missing_response', 'L2_DISPATCH_RESPONSE_RUN'),
                           ('unrelated_response', 'L2_DISPATCH_RUN_IDENTITY')]:
            with self.subTest(flag=flag):
                self.api = API(self.core, self.context); setattr(self.api, flag, True)
                with self.assertRaisesRegex(self.core.Rejected, code, msg='P536L2_ACTIONS_DIRECT_DISPATCH_ID'):
                    self.dispatch()
                self.assertFalse(json.loads(self.out.read_text())['complete'], 'P536L2_ACTIONS_DIRECT_RESPONSE_REQUIRED')

    def test_real_failed_run_attempt_change_missing_artifact_and_bad_digest_reject(self):
        for flag, marker in [('failed', 'L2_RUN_FAILED'), ('attempt_change', 'L2_PRODUCER_RUN_CHANGED'),
                             ('missing_artifact', 'L2_UNIQUE_ORIGINAL_ARTIFACT'), ('bad_digest', 'L2_ARTIFACT_DIGEST')]:
            with self.subTest(flag=flag):
                self.api = API(self.core, self.context); setattr(self.api, flag, True)
                with self.assertRaisesRegex(self.core.Rejected, marker, msg='P536L2_ACTIONS_' + flag.upper()):
                    self.dispatch()
                self.assertFalse(json.loads(self.out.read_text())['complete'], 'P536L2_ACTIONS_FAILURE_NOT_COMPLETE')

    def test_head_drift_stops_other_dispatches(self):
        self.api.change_head = True
        with self.assertRaisesRegex(self.core.Rejected, 'L2_HEAD_CHANGED', msg='P536L2_ACTIONS_HEAD_DRIFT'):
            self.dispatch()
        self.assertEqual(len(self.api.posts), 1, 'P536L2_ACTIONS_HEAD_DRIFT_STOPS')

    def test_empty_plan_does_not_dispatch(self):
        self.plan['tasks'] = []
        self.assertTrue(self.dispatch()['complete'], 'P536L2_ACTIONS_EMPTY_VERIFIED')
        self.assertEqual(self.api.posts, [], 'P536L2_ACTIONS_EMPTY_NO_DISPATCH')

    def test_invalid_later_tasks_reject_before_any_dispatch(self):
        for task, code in [({'kind': 'native', 'name': 'py:one'}, 'L2_DUPLICATE_TASK'),
                           ({'kind': 'native', 'name': 'unsafe/path'}, 'L2_TASK_NAME'),
                           ({'kind': 'unknown', 'name': 'complete'}, 'L2_TASK_KIND')]:
            with self.subTest(task=task):
                self.plan['tasks'] = [{'kind': 'native', 'name': 'py:one'}, task]
                with self.assertRaisesRegex(self.core.Rejected, code, msg='P536L2_ACTIONS_FULL_PLAN_PREFLIGHT'):
                    self.dispatch()
                self.assertEqual(self.api.posts, [], 'P536L2_ACTIONS_INVALID_PLAN_NO_DISPATCH')

    def test_plan_over_task_cap_rejects_before_any_dispatch(self):
        self.plan['tasks'] = [{'kind': 'native', 'name': 'py:s%d' % i} for i in range(TASK_CAP + 1)]
        with self.assertRaisesRegex(self.core.Rejected, 'L2_PLAN_TASKS', msg='P536L2_ACTIONS_TASK_CAP'):
            self.dispatch()
        self.assertEqual(self.api.posts, [], 'P536L2_ACTIONS_TASK_CAP_NO_DISPATCH')

    def test_plan_at_task_cap_dispatches_every_task(self):
        self.assertEqual(getattr(self.core, 'MAX_PLAN_TASKS', None), TASK_CAP, 'P536L2_ACTIONS_TASK_CAP_VALUE')
        self.plan['tasks'] = [{'kind': 'native', 'name': 'py:s%d' % i} for i in range(TASK_CAP)]
        result = self.dispatch()
        self.assertTrue(result['complete'], 'P536L2_ACTIONS_TASK_CAP_POSITIVE')
        self.assertEqual(len(self.api.posts), TASK_CAP, 'P536L2_ACTIONS_TASK_CAP_POSITIVE')

    def test_ci_uses_publication_and_keeps_check_attachment_limit(self):
        self.api.pr['head']['sha'] = ADOPTED
        publication = {'schema': 'geometry-evidence-publication/1', 'adopted_head': ADOPTED,
                       **{k: self.context[k] for k in ('pr_number', 'source_head', 'branch', 'base_sha', 'run_id', 'run_attempt')}}
        result = self.actions.dispatch_ci(self.core, self.api, self.context, publication, self.out,
                                          sleep=self.clock.sleep, clock=self.clock)
        self.assertEqual(result['status'], 'queued', 'P536L2_ACTIONS_CI_QUEUED')
        self.assertFalse(result['required_checks_replaced'], 'P536L2_ACTIONS_NO_REQUIRED_CHECK_SUBSTITUTION')
        self.assertEqual(self.api.posts[0]['inputs']['expected_head'], ADOPTED, 'P536L2_ACTIONS_CI_ACTUAL_HEAD')
        self.assertEqual(self.api.posts[0]['inputs']['parent_run_attempt'], '1', 'P536L2_ACTIONS_CI_ATTEMPT')

    def test_uncertain_publish_is_not_reported_as_zero_write(self):
        for status in ('success', 'failure', 'cancelled'):
            with self.subTest(publisher_result=status):
                self.actions.report_result(self.core, self.api, self.context, None, None, None,
                                           {'publish': {'result': status}}, self.out)
                body = self.api.comments[-1]
                self.assertIn('發布結果未確認', body, 'P536L2_ACTIONS_UNKNOWN_PUBLICATION')
                self.assertNotIn('本 run 未更新 PR 分支', body, 'P536L2_ACTIONS_NO_FALSE_ZERO_WRITE')

    def test_all_four_original_workflow_inputs_are_preserved(self):
        self.plan['tasks'] = [{'kind': 'native', 'name': 'py:one'}, {'kind': 'canvas', 'name': 'PA1'},
                              {'kind': 'mutation', 'name': 'complete'}, {'kind': 'architecture', 'name': 'complete'}]
        result = self.dispatch()
        self.assertTrue(result['complete'], 'P536L2_ACTIONS_ALL_ORIGINAL_PRODUCERS')
        self.assertEqual([r['kind'] for r in result['runs']], list(self.core.PRODUCERS), 'P536L2_ACTIONS_FOUR_PRODUCERS')
        self.assertEqual([p['inputs'] for p in self.api.posts],
                         [{'suite': 'py:one'}, {'section': 'PA1', 'r16_withdrawals': 'false'}, {}, {}],
                         'P536L2_ACTIONS_ORIGINAL_INPUTS')

    def test_ci_dispatch_failure_is_reported_after_adoption_without_rollback(self):
        self.api.pr['head']['sha'] = ADOPTED
        self.api.ambiguous = True
        publication = {'schema': 'geometry-evidence-publication/1', 'adopted_head': ADOPTED,
                       **{k: self.context[k] for k in ('pr_number', 'source_head', 'branch', 'base_sha', 'run_id', 'run_attempt')}}
        with self.assertRaisesRegex(self.core.Rejected, 'L2_AMBIGUOUS_DISPATCH_RUN', msg='P536L2_ACTIONS_CI_NO_RUN_GUESS'):
            self.actions.dispatch_ci(self.core, self.api, self.context, publication, self.out,
                                     sleep=self.clock.sleep, clock=self.clock)
        ci = json.loads(self.out.read_text())
        self.assertEqual(ci['status'], 'unconfirmed', 'P536L2_ACTIONS_CI_UNCONFIRMED')
        self.actions.report_result(self.core, self.api, self.context, None, publication, ci,
                                   {'publish': {'result': 'success'}, 'dispatch-ci': {'result': 'failure'}}, self.out)
        body = self.api.comments[-1]
        self.assertIn('已採入一個提交', body, 'P536L2_ACTIONS_ALREADY_ADOPTED')
        self.assertIn('不回退', body, 'P536L2_ACTIONS_NO_ROLLBACK')
        self.assertNotIn('本 run 未更新 PR 分支', body, 'P536L2_ACTIONS_ADOPTION_NOT_DENIED')

    def test_runner_temp_is_scoped_to_each_adoption_command(self):
        workflow = (HERE.parent / 'workflows/evidence-adopt.yml').read_text()
        state = 'L2_STATE_DIR: ${{ runner.temp }}/l2'
        self.assertNotIn(state, workflow.partition('\njobs:\n')[0], 'L2_STATE_RUNNER_CONTEXT')
        commands = [step for step in re.split(r'(?m)^      - ', workflow)
                    if 'trusted/.github/scripts/evidence_adopt.py ' in step]
        self.assertEqual(len(commands), 7, 'L2_STATE_COMMANDS')
        for step in commands:
            self.assertIn('\n          ' + state + '\n', step, 'L2_STATE_STEP_SCOPE')

    def test_workflow_separates_write_jobs_from_pr_execution(self):
        text = (HERE.parent / 'workflows/evidence-adopt.yml').read_text()
        self.assertIn('permissions: {}', text, 'P536L2_ACTIONS_NO_GLOBAL_WRITE')
        self.assertNotIn('  pull_request:', text, 'P536L2_ACTIONS_NO_UNTRUSTED_TRIGGER')
        self.assertNotIn('  push:', text, 'P536L2_ACTIONS_NO_PUSH_LOOP')
        self.assertIn('cancel-in-progress: false', text, 'P536L2_ACTIONS_PR_CONCURRENCY')
        for name in ('dispatch', 'publish', 'dispatch-ci', 'report'):
            block = re.search(r'(?ms)^  ' + re.escape(name) + r':\n(.*?)(?=^  [a-z-]+:|\Z)', text).group(1)
            self.assertNotIn('path: target', block, 'P536L2_ACTIONS_WRITE_JOB_NO_PR_CODE:' + name)
            self.assertIn("github.triggering_actor == 'ZhiQiYang'", block, 'P536L2_ACTIONS_OWNER_RERUN:' + name)
        for name in ('plan', 'stage'):
            block = re.search(r'(?ms)^  ' + name + r':\n(.*?)(?=^  [a-z-]+:|\Z)', text).group(1)
            self.assertNotIn(': write', block, 'P536L2_ACTIONS_PR_JOB_READ_ONLY:' + name)


def withdrawals(output):
    """Prove each guard with the real file, restoring exact bytes in finally."""
    output.mkdir(parents=True, exist_ok=True)
    cases = [
        ('producer-source', 'values[0] == values[1]', 'True',
         'test_producer_workflow_drift_is_rejected_before_dispatch', 'P536L2_ACTIONS_TRUSTED_PRODUCER'),
        ('unique-run', 'len(found) <= 1', 'True',
         'test_ambiguous_new_runs_are_not_guessed', 'P536L2_ACTIONS_NO_LATEST_GUESS'),
        ('direct-response', "run['id'] == expected_id", 'True',
         'test_dispatch_requires_direct_response_and_matching_run', 'P536L2_ACTIONS_DIRECT_DISPATCH_ID'),
        ('artifact-digest', "artifact['digest'] == 'sha256:' + core.sha(raw)", 'True',
         'test_real_failed_run_attempt_change_missing_artifact_and_bad_digest_reject', 'P536L2_ACTIONS_BAD_DIGEST'),
        ('head-drift', "core.validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), expected)",
         "api.json('GET', '/pulls/' + str(context['pr_number']))",
         'test_head_drift_stops_other_dispatches', 'P536L2_ACTIONS_HEAD_DRIFT'),
        ('complete-plan', 'core.validate_plan(plan, context)', 'None',
         'test_invalid_later_tasks_reject_before_any_dispatch', 'P536L2_ACTIONS_FULL_PLAN_PREFLIGHT'),
        ('publication-unknown', "pub_result in ('success', 'failure', 'cancelled')", "pub_result in ('failure', 'cancelled')",
         'test_uncertain_publish_is_not_reported_as_zero_write', 'P536L2_ACTIONS_UNKNOWN_PUBLICATION'),
        ('task-cap', "len(plan['tasks']) <= MAX_PLAN_TASKS", "len(plan['tasks']) <= 256",
         'test_plan_over_task_cap_rejects_before_any_dispatch', 'P536L2_ACTIONS_TASK_CAP', 'evidence_adopt.py'),
    ]
    summary = []
    for case in cases:
        name, old, new, test, marker = case[:5]
        source = HERE / (case[5] if len(case) > 5 else 'evidence_adopt_actions.py')
        original = source.read_bytes()
        text = original.decode()
        if text.count(old) != 1:
            raise AssertionError('P536L2_ACTIONS_WITHDRAWAL_ANCHOR: ' + name)
        command = [sys.executable, '-B', str(Path(__file__).resolve()), 'ActionTests.' + test]

        def run(stage):
            process = subprocess.run(command, capture_output=True, text=True, check=False, timeout=30)
            raw = process.stdout + process.stderr
            (output / (name + '-' + stage + '.log')).write_text(raw)
            return process.returncode, raw

        before, _ = run('before')
        try:
            source.write_text(text.replace(old, new), newline='\n')
            withdrawn, raw = run('withdrawn')
        finally:
            source.write_bytes(original)
        restored, _ = run('restored')
        if [before, withdrawn, restored] != [0, 1, 0] or marker not in raw or 'FAIL:' not in raw or 'ERROR:' in raw:
            raise AssertionError('P536L2_ACTIONS_WITHDRAWAL_JUDGE: ' + name)
        summary.append({'name': name, 'command': command, 'exit_codes': [before, withdrawn, restored], 'assertion': marker})
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--withdrawals':
        withdrawals(Path(sys.argv[2]).resolve())
    else:
        unittest.main(verbosity=2)
