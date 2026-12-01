#!/usr/bin/env python3
"""Trusted-main Actions coordination; no PR program is executed here."""
from __future__ import annotations
import os
import re
import time
import urllib.parse

RUNS_SCHEMA = 'geometry-evidence-adoption-runs/1'
POLL_SECONDS = 10
DEADLINE_SECONDS = 7200


def _url(run_id, attempt=1):
    return f'https://github.com/ZhiQiYang/geometry-axiom/actions/runs/{run_id}/attempts/{attempt}'


def _pr(core, api, context, head=None):
    expected = dict(context)
    if head is not None:
        expected['source_head'] = head
    return core.validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), expected)


def _workflow(core, api, filename):
    workflow = api.json('GET', '/actions/workflows/' + filename)
    core.require(type(workflow.get('id')) is int and workflow['id'] > 0
                 and workflow.get('path') == '.github/workflows/' + filename
                 and workflow.get('state') == 'active', 'ACTIVE_WORKFLOW', filename)
    return workflow['id']


def verify_producer_sources(core, api, context):
    paths = ['.github/workflows/' + x for x in core.PRODUCERS.values()]
    paths.append('.github/actions/install-cjk-fonts/action.yml')
    for path in paths:
        values = []
        for ref in (context['source_head'], context['trusted_sha']):
            item = api.json('GET', '/contents/' + path + '?ref=' + ref)
            core.require(item.get('type') == 'file' and core.full_sha(item.get('sha')),
                         'PRODUCER_SOURCE_TYPE', path)
            values.append(item['sha'])
        core.require(values[0] == values[1], 'PRODUCER_SOURCE_DRIFT', path)


def _runs(api, workflow_id, branch):
    return api.pages('/actions/workflows/' + str(workflow_id) + '/runs?branch='
                     + urllib.parse.quote(branch, safe='') + '&event=workflow_dispatch', 'workflow_runs')


def _dispatch(core, api, workflow_id, branch, inputs, before):
    # The pinned 2022-11-28 REST API returns the exact run when requested.
    # Do not infer the result of a POST from a coincidentally new list entry.
    response = api.json('POST', f'/actions/workflows/{workflow_id}/dispatches',
                        {'ref': branch, 'inputs': inputs, 'return_run_details': True})
    ident = response.get('workflow_run_id') if isinstance(response, dict) else None
    core.require(type(ident) is int and ident > 0 and ident not in before, 'DISPATCH_RESPONSE_RUN')
    return ident


def _new_run(core, api, workflow_id, branch, before, head, deadline, *, expected_id, sleep, clock):
    while clock() < deadline:
        found = [r for r in _runs(api, workflow_id, branch) if r.get('id') not in before]
        core.require(len(found) <= 1, 'AMBIGUOUS_DISPATCH_RUN', workflow_id)
        if found:
            run = found[0]
            core.require(type(run.get('id')) is int and run['id'] > 0
                         and run['id'] == expected_id
                         and type(run.get('run_attempt')) is int and run['run_attempt'] > 0
                         and run.get('workflow_id') == workflow_id and run.get('head_sha') == head
                         and run.get('head_branch') == branch and run.get('event') == 'workflow_dispatch',
                         'DISPATCH_RUN_IDENTITY')
            return run
        sleep(POLL_SECONDS)
    raise core.Rejected('L2_DISPATCH_RUN_NOT_OBSERVED')


def _task(core, item):
    kind, name = item.get('kind'), item.get('name')
    core.require(kind in core.PRODUCERS and isinstance(name, str), 'TASK_KIND')
    if kind == 'native':
        core.require(re.fullmatch(r'[A-Za-z0-9_.:-]{1,180}', name) is not None, 'TASK_NAME')
        return kind, name, {'suite': name}
    if kind == 'canvas':
        core.require(re.fullmatch(r'[A-Z][A-Z0-9_]{0,100}', name) is not None, 'TASK_NAME')
        return kind, name, {'section': name, 'r16_withdrawals': 'false'}
    core.require(name == 'complete', 'TASK_NAME')
    return kind, name, {}


def dispatch_all(core, api, context, plan, out, *, sleep=time.sleep, clock=time.monotonic):
    # Validate every entry before creating any remote run. The publisher uses
    # this same canonical contract; a malformed later task must have no effect.
    core.validate_plan(plan, context)
    tasks = [_task(core, item) for item in plan['tasks']]
    document = {'schema': RUNS_SCHEMA, 'context': context, 'runs': [], 'complete': False}
    core.save(out, document)
    deadline, current = clock() + DEADLINE_SECONDS, None
    try:
        _pr(core, api, context)
        verify_producer_sources(core, api, context)
        # Register each exact new run before dispatching another suite on the
        # same workflow. Measurements can then execute in parallel.
        for kind, name, inputs in tasks:
            _pr(core, api, context)
            workflow_id = _workflow(core, api, core.PRODUCERS[kind])
            before = {r['id'] for r in _runs(api, workflow_id, context['branch'])}
            current = {'kind': kind, 'name': name, 'workflow_id': workflow_id, 'stage': 'dispatch'}
            document['runs'].append(current)
            core.save(out, document)
            ident = _dispatch(core, api, workflow_id, context['branch'], inputs, before)
            run = _new_run(core, api, workflow_id, context['branch'], before, context['source_head'],
                           deadline, expected_id=ident, sleep=sleep, clock=clock)
            current.update(run_id=run['id'], run_attempt=run['run_attempt'],
                           run_url=_url(run['id'], run['run_attempt']), stage='waiting')
            core.save(out, document)
        pending = list(document['runs'])
        while pending:
            core.require(clock() < deadline, 'PRODUCER_DEADLINE')
            _pr(core, api, context)
            remaining = []
            for current in pending:
                run = api.json('GET', '/actions/runs/' + str(current['run_id']))
                core.require(run.get('id') == current['run_id']
                             and run.get('workflow_id') == current['workflow_id']
                             and run.get('run_attempt') == current['run_attempt'], 'PRODUCER_RUN_CHANGED')
                if run.get('status') != 'completed':
                    remaining.append(current)
                    continue
                current['stage'] = 'verify-original-run'
                core.save(out, document)
                jobs = api.pages('/actions/runs/%d/attempts/%d/jobs' % (run['id'], run['run_attempt']), 'jobs')
                artifacts = api.pages('/actions/runs/%d/artifacts' % run['id'], 'artifacts')
                expected = core.artifact_name(current['kind'], current['name'])
                matches = [a for a in artifacts if a.get('name') == expected]
                core.require(len(matches) == 1, 'UNIQUE_ORIGINAL_ARTIFACT', expected)
                artifact = matches[0]
                successful = core.verify_run(context, current['kind'], run, jobs, artifact, expected)
                raw = api.bytes('GET', '/actions/artifacts/%d/zip' % artifact['id'])
                core.require(artifact['digest'] == 'sha256:' + core.sha(raw), 'ARTIFACT_DIGEST')
                current.update(job_id=successful[-1]['id'], artifact_id=artifact['id'], stage='verified')
                core.save(out, document)
            pending = remaining
            if pending:
                sleep(POLL_SECONDS)
        _pr(core, api, context)
        document['complete'] = True
        for row in document['runs']:
            row.pop('stage', None)
        core.save(out, document)
        return document
    except Exception as error:
        document['failure'] = {'stage': current.get('stage') if current else 'preflight',
                               'kind': current.get('kind') if current else None,
                               'name': current.get('name') if current else None, 'error': str(error)}
        core.save(out, document)
        raise


def dispatch_ci(core, api, context, publication, out, *, sleep=time.sleep, clock=time.monotonic):
    head = publication.get('adopted_head')
    core.require(publication.get('schema') == 'geometry-evidence-publication/1'
                 and set(publication) == {'schema', 'pr_number', 'source_head', 'adopted_head',
                                          'branch', 'base_sha', 'run_id', 'run_attempt'}
                 and core.full_sha(head) and head != context['source_head']
                 and all(publication.get(k) == context[k] for k in
                         ('pr_number', 'source_head', 'branch', 'base_sha', 'run_id', 'run_attempt')),
                 'PUBLICATION_CONTEXT')
    result = {'schema': 'geometry-evidence-integration-dispatch/1', 'context': context,
              'adopted_head': head, 'status': 'not-dispatched', 'required_checks_replaced': False}
    core.save(out, result)
    try:
        _pr(core, api, context, head)
        commit = api.json('GET', '/git/commits/' + head)
        core.require(commit.get('sha') == head
                     and [p.get('sha') for p in commit.get('parents', [])] == [context['source_head']],
                     'CI_DIRECT_ADOPTION_CHILD')
        workflow_id = _workflow(core, api, 'integration-tests.yml')
        before = {r['id'] for r in _runs(api, workflow_id, 'main')}
        result.update(status='dispatch-requested', workflow_id=workflow_id)
        core.save(out, result)
        ident = _dispatch(core, api, workflow_id, 'main', {
            'pr_number': str(context['pr_number']), 'expected_head': head,
            'parent_run_id': str(context['run_id']), 'parent_run_attempt': str(context['run_attempt'])}, before)
        run = _new_run(core, api, workflow_id, 'main', before, context['base_sha'], clock() + 180,
                       expected_id=ident, sleep=sleep, clock=clock)
        result.update(status='queued', run_id=run['id'], run_attempt=run['run_attempt'],
                      run_url=_url(run['id'], run['run_attempt']))
        core.save(out, result)
        return result
    except Exception as error:
        result.update(status='unconfirmed', error=str(error))
        core.save(out, result)
        raise


def report_result(core, api, context, runs, publication, ci, jobs, out):
    if context is None:
        requested = os.environ.get('L2_REQUESTED_PR', '')
        core.require(re.fullmatch(r'[1-9][0-9]{0,9}', requested) is not None, 'REPORT_PR_NUMBER')
        number = int(requested)
        current = api.json('GET', '/pulls/' + requested)
        core.require(current.get('number') == number, 'REPORT_PR_NUMBER')
        run_id, attempt = int(os.environ['GITHUB_RUN_ID']), int(os.environ['GITHUB_RUN_ATTEMPT'])
    else:
        number, run_id, attempt = context['pr_number'], context['run_id'], context['run_attempt']
    lines = [f'【L2 自動採入】PR #{number}（run {run_id}/{attempt}）', '',
             f'本次原始輸出：[總控 run]({_url(run_id, attempt)})。']
    if context:
        lines += ['', f'被測 head：`{context["source_head"]}`；main：`{context["base_sha"]}`。']
    valid_publication = bool(context and isinstance(publication, dict)
                             and publication.get('schema') == 'geometry-evidence-publication/1'
                             and core.full_sha(publication.get('adopted_head'))
                             and all(publication.get(k) == context[k] for k in
                                     ('pr_number', 'source_head', 'branch', 'base_sha', 'run_id', 'run_attempt')))
    published = valid_publication and publication['adopted_head'] != context['source_head']
    pub_result = (jobs.get('publish') or {}).get('result')
    if published:
        lines += ['', f'已採入一個提交：`{publication["adopted_head"]}`。']
        if ci and ci.get('status') == 'queued':
            lines += [f'原正式 CI jobs 已排入：[run]({ci["run_url"]})；執行結果未驗。']
        else:
            lines += ['正式 CI 啟動失敗或結果未確認；已採入的提交不回退、不自動重送。']
        lines += ['此 main dispatch 驗真實 PR 合流樹，但 GitHub 的 check suite 綁在 main；不替代 PR required checks。']
    elif valid_publication and pub_result == 'success':
        lines += ['', '原工具沒有產生需要採入的變動；未建立空提交，未重複啟動 CI。']
    elif pub_result in ('success', 'failure', 'cancelled'):
        lines += ['', '發布結果未確認；請核對此 run 的 publisher 原始輸出與 PR 現行 head。未自動重送。']
    else:
        lines += ['', '採入前的步驟未全數通過，publisher 未執行；本 run 未更新 PR 分支。']
    lines += ['', '| 步驟 | 結果 |', '|---|---|']
    for key in ('prepare', 'plan', 'dispatch', 'stage', 'publish', 'dispatch-ci'):
        value = (jobs.get(key) or {}).get('result', '未驗')
        lines.append(f'| {key} | {value if value in ("success", "failure", "cancelled", "skipped") else "未驗"} |')
    if runs and runs.get('runs'):
        lines += ['', '| 原始量測／證據 | run |', '|---|---|']
        for row in runs['runs']:
            kind, name = row.get('kind', ''), row.get('name', '')
            if kind not in core.PRODUCERS or not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_.:-]+', name):
                continue
            ident, rattempt = row.get('run_id'), row.get('run_attempt')
            link = f'[原始輸出]({_url(ident, rattempt)})' if type(ident) is int and type(rattempt) is int else '尚未確認 run'
            lines.append(f'| {kind} `{name}` | {link} |')
    if runs and runs.get('failure'):
        codes = re.findall(r'\bL2_[A-Z0-9_]+\b', str(runs['failure'].get('error', '')))
        lines += ['', '拒絕標記：' + ('、'.join('`' + x + '`' for x in sorted(set(codes))) or '見原始輸出') + '。']
    body = '\n'.join(lines)
    core.require(len(body) < 60000, 'REPORT_SIZE')
    response = api.json('POST', f'/issues/{number}/comments', {'body': body})
    result = {'schema': 'geometry-evidence-adoption-report/1', 'comment_url': response.get('html_url'),
              'pr_number': number, 'run_id': run_id, 'run_attempt': attempt}
    core.save(out, result)
    return result
