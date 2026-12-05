#!/usr/bin/env python3
"""Owner-dispatched adoption. Original tools certify; this tool coordinates.

PR code and original importers run without write permission. A separate
main-only publisher receives files as data and uses an atomic expected head.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile

REPOSITORY = 'ZhiQiYang/geometry-axiom'
OWNER = 'ZhiQiYang'
WORKFLOW = '.github/workflows/evidence-adopt.yml'
PRODUCERS = {'native': 'native-suite-measure.yml', 'canvas': 'canvas-section-measure.yml',
             'mutation': 'mutation-evidence.yml', 'architecture': 'architecture-evidence.yml'}
CONTEXT_SCHEMA = 'geometry-evidence-adoption-context/1'
MAX_ARCHIVE = 256 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
# The plan comes from the isolated planner, which reads PR data and may run PR
# code, so its size is untrusted. Each task starts one original producer run
# (up to 35 minutes; mutation is 7 shards of 45) that keeps running even if this
# controller stops. Past adoptions needed at most 4 measurements plus mutation
# and architecture. A larger plan is refused before any dispatch; use the
# manual flow for it. Raising this bound is a permission change.
MAX_PLAN_TASKS = 8


class Rejected(ValueError):
    pass


def require(condition, code, detail=''):
    if not condition:
        raise Rejected('L2_' + code + (': ' + str(detail) if detail else ''))


def sha(value):
    return hashlib.sha256(value).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'DUPLICATE_JSON_KEY', key)
        result[key] = value
    return result


def parse(raw):
    def reject(value):
        raise Rejected('L2_NONFINITE_JSON')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def canonical(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(data))


def full_sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{40}', value) is not None


def guard_trigger(context):
    require(context.get('actor') == OWNER and context.get('triggering_actor') == OWNER,
            'OWNER_ONLY')  # P536L2_OWNER_ONLY
    require(context.get('repository') == REPOSITORY and context.get('ref') == 'refs/heads/main'
            and context.get('event_name') == 'workflow_dispatch', 'TRUSTED_ENTRY')


def validate_pr(pr, context):
    require(type(pr.get('number')) is int and pr['number'] == context['pr_number'] and pr.get('state') == 'open', 'OPEN_PR')
    head, base = pr.get('head', {}), pr.get('base', {})
    for side in (head, base):
        require(side.get('repo', {}).get('full_name') == REPOSITORY
                and side['repo'].get('id') == context['repository_id'] and side['repo'].get('fork') is not True, 'SAME_REPOSITORY')
    branch = head.get('ref', '')
    require(base.get('ref') == 'main' and branch != 'main' and branch == context['branch']
            and re.fullmatch(r'[A-Za-z0-9._/-]{1,200}', branch) is not None
            and not any(x in branch for x in ('..', '//', '@{', '\\'))
            and all(p and not p.startswith('.') and not p.endswith('.lock') for p in branch.split('/')), 'BRANCH_SCOPE')
    require(full_sha(head.get('sha')) and head['sha'] == context['source_head']
            and full_sha(base.get('sha')) and base['sha'] == context['base_sha'], 'HEAD_CHANGED')
    return pr


def artifact_name(kind, name):
    return {'native': 'native-suite-measurement', 'canvas': 'canvas-section-' + name,
            'mutation': 'mutation-complete-evidence', 'architecture': 'architecture-repo-evidence'}[kind]


def verify_run(context, kind, run, jobs, artifact, name):
    require(kind in PRODUCERS and run.get('path') == '.github/workflows/' + PRODUCERS[kind]
            and run.get('event') == 'workflow_dispatch', 'PRODUCER_WORKFLOW')
    require(run.get('repository', {}).get('id') == context['repository_id']
            and run.get('repository', {}).get('full_name') == REPOSITORY
            and run.get('head_sha') == context['source_head']
            and run.get('head_branch') == context['branch'], 'EXECUTION_HEAD')
    require(run.get('status') == 'completed' and run.get('conclusion') == 'success'
            and type(run.get('run_attempt')) is int and run['run_attempt'] > 0, 'RUN_FAILED')
    require(bool(jobs), 'JOBS_MISSING')
    success = []
    for job in jobs:
        require(job.get('run_id') == run['id'] and job.get('run_attempt') == run['run_attempt']
                and job.get('head_sha') == context['source_head'], 'JOB_ORIGIN')
        optional = kind == 'canvas' and job.get('name') == 'r16-withdrawals' and job.get('conclusion') == 'skipped'
        require(job.get('status') == 'completed' and (job.get('conclusion') == 'success' or optional),
                'JOB_FAILED', job.get('name'))
        if not optional:
            success.append(job)
    require(bool(success), 'NO_SUCCESSFUL_JOB')
    require(artifact.get('name') == name and artifact.get('expired') is False
            and artifact.get('workflow_run', {}).get('id') == run['id']
            and artifact['workflow_run'].get('head_sha') == context['source_head']
            and re.fullmatch('sha256:[0-9a-f]{64}', artifact.get('digest', '')) is not None, 'ORIGINAL_ARTIFACT')
    if kind in ('native', 'canvas'):
        require(len(success) == 1, 'MEASUREMENT_JOB_SET')
    return success


def verify_native_report(report, name, head, run_id, attempt):
    require(report.get('schema') == 'geometry-native-measurement/1' and report.get('acceptance') is False
            and type(report.get('exit_code')) is int and report['exit_code'] == 0
            and report.get('registry_errors') == [] and report.get('expected_problems') == []
            and report.get('source_stable') is True, 'NATIVE_TRUE_FAILURE')
    require(report.get('commit_sha') == head and report.get('ci_run_id') == str(run_id)
            and report.get('ci_run_attempt') == str(attempt) and report.get('selected') == [name]
            and type(report.get('rows')) is list and len(report['rows']) == 1
            and report['rows'][0].get('name') == name, 'NATIVE_REPORT_ORIGIN')
    row = report['rows'][0]
    require(row.get('process_exit_code') == 0 and row.get('failed') == 0
            and row.get('crashed') is False and row.get('env_problem') is False, 'NATIVE_CHILD_FAILED')


def planning_upper(seconds):
    require(type(seconds) in (int, float) and math.isfinite(seconds) and seconds > 0, 'MEASURED_MARGIN')
    upper = math.ceil(seconds * 1500)
    require(seconds * 1000 < upper < 1200000, 'MEASURED_MARGIN')
    return upper


def mutation_needed(plan, head):
    require(plan.get('integrity_ok') is True and plan.get('head') == head, 'MUTATION_PLAN_IDENTITY')
    require(plan.get('blocking_ids') == [] and not any(plan.get('counts', {}).get(k, 0)
            for k in ('survived', 'invalid', 'blocked')), 'MUTATION_BLOCKING', plan.get('blocking_ids'))
    require(type(plan.get('rerun_ids')) is list, 'MUTATION_PLAN')
    require(plan.get('strict_exit') == (1 if plan['rerun_ids'] else 0), 'MUTATION_PLAN_VERDICT')
    return bool(plan['rerun_ids'])


def verify_origin_parts(parts, head, run_id, attempt):
    require(type(parts) is list and bool(parts), 'COMPLETE_ORIGIN')
    names = set()
    for item in parts:
        require(item.get('head') == head and str(item.get('run_id')) == str(run_id)
                and str(item.get('run_attempt')) == str(attempt), 'MIXED_RUN_ATTEMPT')
        if 'shard' in item:
            require(isinstance(item['shard'], str) and item['shard'] not in names, 'DUPLICATE_SHARD')
            names.add(item['shard'])


def output_path(path):
    require(isinstance(path, str) and path and '\\' not in path and '\x00' not in path
            and not path.startswith('/') and all(p not in ('', '.', '..', '.git', '公理層.md')
                                                for p in path.split('/')), 'OUTPUT_PATH')
    patterns = (
        r'\.github/evidence/mutations/(?:refs/[A-Za-z0-9_-]+\.json|candidates/[A-Za-z0-9_-]+/[0-9a-f]{64}/[0-9a-f]{64}\.json|objects/[0-9a-f]{64}\.json|origins/[0-9a-f]{64}\.json|ledgers/[0-9a-f]{64}\.json\.gz)',
        r'\.github/evidence/architecture/[0-9a-f]{64}/[0-9a-f]{64}/(?:bundle\.json|product-architecture-(?:receipt|scan)\.json|PRODUCT-ARCHITECTURE\.md|architecture-(?:cli|unit|product)\.(?:stdout|stderr))',
        r'tests/(?:suites\.d|native-costs\.d)/[A-Za-z0-9_-]+\.json',
        r'tests/registry-evidence/native/[0-9a-f]{64}\.json',
        r'geometry-web/cdp_sections\.d/[A-Z][A-Z0-9_]*\.json',
        r'geometry-web/canvas-registry/costs/[A-Z][A-Z0-9_]*/[1-9][0-9]*/(?:artifact\.zip|receipt\.json)',
    )
    require(any(re.fullmatch(p, path) for p in patterns), 'OUTPUT_ALLOWLIST', path)
    return True


def zip_members(raw):
    require(len(raw) <= MAX_ARCHIVE, 'ARCHIVE_SIZE')
    result, size = {}, 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for entry in archive.infolist():
            name = entry.filename
            require(name and '\\' not in name and not name.startswith('/')
                    and all(x not in ('', '.', '..') for x in name.rstrip('/').split('/')), 'ARCHIVE_PATH')
            require(name not in result, 'ARCHIVE_DUPLICATE')
            mode = (entry.external_attr >> 16) & 0o170000
            require(mode in (0, stat.S_IFREG, stat.S_IFDIR) and not entry.flag_bits & 1, 'ARCHIVE_MODE')
            size += entry.file_size
            require(size <= MAX_EXPANDED, 'ARCHIVE_EXPANDED_SIZE')
            result[name] = None if entry.is_dir() else archive.read(entry)
    return {k: v for k, v in result.items() if v is not None}


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, target):
        url = urllib.parse.urlparse(target)
        require(url.scheme == 'https', 'REDIRECT_HTTPS')
        result = super().redirect_request(request, fp, code, msg, headers, target)
        if result is not None and (url.hostname != 'api.github.com' or url.port not in (None, 443)):
            result.remove_header('Authorization')
        return result

class GitHub:
    def __init__(self, token=None):
        self.token = token or os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
        require(bool(self.token), 'TOKEN_REQUIRED')

    def bytes(self, method, endpoint, data=None, *, graphql=False):
        require((endpoint == '' and method == 'GET' or endpoint.startswith('/')) and '..' not in endpoint and '\n' not in endpoint, 'API_ENDPOINT')
        url = 'https://api.github.com' + (endpoint if graphql else '/repos/' + REPOSITORY + endpoint)
        headers = {'Authorization': 'Bearer ' + self.token, 'Accept': 'application/vnd.github+json',
                   'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'geometry-evidence-adopt'}
        payload = canonical(data) if data is not None else None
        if payload is not None:
            headers['Content-Type'] = 'application/json'
        request = urllib.request.Request(url, data=payload, headers=headers, method=method)
        with urllib.request.build_opener(Redirect()).open(request, timeout=60) as response:
            raw = response.read(MAX_ARCHIVE + 1)
        require(len(raw) <= MAX_ARCHIVE, 'API_RESPONSE_SIZE')
        return raw

    def json(self, method, endpoint, data=None):
        raw = self.bytes(method, endpoint, data)
        return parse(raw) if raw else None

    def graphql(self, query, variables):
        result = parse(self.bytes('POST', '/graphql', {'query': query, 'variables': variables}, graphql=True))
        require(not result.get('errors'), 'ATOMIC_REF_REJECTED', result.get('errors'))
        require(type(result.get('data', {}).get('updateRefs')) is dict, 'ATOMIC_REF_UNCONFIRMED')
        return result

    def pages(self, endpoint, field):
        rows = []
        for page in range(1, 101):
            result = self.json('GET', endpoint + ('&' if '?' in endpoint else '?') + 'per_page=100&page=' + str(page))
            values = result[field]
            require(type(values) is list, 'API_PAGE')
            rows.extend(values)
            if len(values) < 100:
                return rows
        raise Rejected('L2_API_PAGINATION_LIMIT')


def git(root, *args):
    return subprocess.check_output(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false',
                                    '-C', str(root), *args], timeout=120)

def publish_files(api, context, files, journal=None):
    validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), context)
    seen = set()
    for row in files:
        output_path(row['path'])
        require(row.get('mode') == '100644' and isinstance(row.get('content'), bytes), 'REGULAR_OUTPUT_ONLY')
        require(row['path'] not in seen, 'DUPLICATE_OUTPUT')
        seen.add(row['path'])
    result = {'schema': 'geometry-evidence-publication/1', **{k: context[k] for k in
              ('pr_number', 'source_head', 'branch', 'base_sha', 'run_id', 'run_attempt')},
              'published': False, 'adopted_head': context['source_head']}
    if not files:
        return result
    parent = api.json('GET', '/git/commits/' + context['source_head'])
    tree = []
    for row in sorted(files, key=lambda x: x['path']):
        blob = api.json('POST', '/git/blobs', {'encoding': 'base64', 'content': base64.b64encode(row['content']).decode()})
        tree.append({'path': row['path'], 'mode': '100644', 'type': 'blob', 'sha': blob['sha']})
    created_tree = api.json('POST', '/git/trees', {'base_tree': parent['tree']['sha'], 'tree': tree})
    commit = api.json('POST', '/git/commits', {'message': 'Adopt verified evidence for PR #%d (L2 run %d/%d)' %
                     (context['pr_number'], context['run_id'], context['run_attempt']),
                     'tree': created_tree['sha'], 'parents': [context['source_head']]})
    require(full_sha(commit.get('sha')) and [p['sha'] for p in commit.get('parents', [])] == [context['source_head']],
            'DIRECT_CHILD_REQUIRED')
    validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), context)
    variables = {'input': {'repositoryId': context['node'], 'refUpdates': [{
        'name': 'refs/heads/' + context['branch'], 'beforeOid': context['source_head'],
        'afterOid': commit['sha'], 'force': False}]}}
    # One server-side expected-old-value comparison. Never force, never main.
    if journal:
        journal({**result, 'candidate_head': commit['sha'], 'publication_state': 'unconfirmed'})
    api.graphql('mutation($input: UpdateRefsInput!) { updateRefs(input:$input) { clientMutationId } }', variables)
    result.update(published=True, adopted_head=commit['sha'])
    return result

def export_files(root, head):
    require(not git(root, 'diff', '--cached', '--name-only', head).strip(), 'UNEXPECTED_INDEX')
    changed = git(root, 'diff', '--name-only', '-z', head).split(b'\0')
    untracked = git(root, 'ls-files', '--others', '--exclude-standard', '-z').split(b'\0')
    result = []
    for raw in sorted(set(changed + untracked) - {b''}):
        name = raw.decode('utf-8')
        output_path(name)
        target = Path(root) / name
        require(target.is_file() and not target.is_symlink() and not target.stat().st_mode & 0o111,
                'REGULAR_OUTPUT_ONLY', name)
        relative = target.relative_to(root)
        require(all(not (Path(root) / p).is_symlink() for p in relative.parents), 'LINKED_OUTPUT', name)
        result.append({'path': name, 'mode': '100644', 'content': target.read_bytes()})
    return result


def stage_transaction(root, operations, checks, expected_head):
    root = Path(root).resolve()
    require(git(root, 'rev-parse', 'HEAD').decode().strip() == expected_head
            and not git(root, 'status', '--porcelain', '--untracked-files=all').strip(), 'CLEAN_STAGE')
    try:
        for operation in operations:
            operation(root)
        for check in checks:
            check(root)
        require(git(root, 'rev-parse', 'HEAD').decode().strip() == expected_head, 'STAGE_HEAD_CHANGED')
        return export_files(root, expected_head)
    except Exception:
        # Only the dedicated clean staging checkout is accepted by this API.
        git(root, 'reset', '--hard', expected_head)
        git(root, 'clean', '-fd', '--', '.github/evidence', 'tests/registry-evidence/native',
            'tests/native-costs.d', 'tests/suites.d', 'geometry-web/canvas-registry/costs', 'geometry-web/cdp_sections.d')
        raise


def command(argv, root, logs, label, *, allow_failure=False, env=None):
    import l2_execution as execution
    logs = Path(logs)
    logs.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run([str(x) for x in argv], cwd=root, capture_output=True, timeout=1200,
                               env=execution.clean_environment(os.environ if env is None else env))
    (logs / (label + '.stdout')).write_bytes(completed.stdout)
    (logs / (label + '.stderr')).write_bytes(completed.stderr)
    save(logs / (label + '.command.json'), {'argv': [str(x) for x in argv], 'cwd': str(root),
         'exit_code': completed.returncode, 'stdout_sha256': sha(completed.stdout), 'stderr_sha256': sha(completed.stderr)})
    if not allow_failure:
        require(completed.returncode == 0, 'ORIGINAL_TOOL_FAILED', label + ': ' + completed.stderr.decode('utf-8', 'replace')[-2000:])
    return completed


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def prepare(api, number, env):
    guard_trigger({k: env.get('GITHUB_' + k.upper()) for k in
                   ('actor', 'triggering_actor', 'repository', 'ref', 'event_name')})
    require(re.fullmatch('[1-9][0-9]*', str(number)) is not None, 'PR_NUMBER')
    repo = api.json('GET', '')
    current = api.json('GET', '/pulls/' + str(number))
    context = {'schema': CONTEXT_SCHEMA, 'repository': REPOSITORY, 'repository_id': repo['id'], 'node': repo['node_id'],
               'pr_number': int(number), 'branch': current['head']['ref'], 'source_head': current['head']['sha'],
               'base_sha': current['base']['sha'], 'trusted_sha': env['GITHUB_SHA'],
               'run_id': int(env['GITHUB_RUN_ID']), 'run_attempt': int(env['GITHUB_RUN_ATTEMPT'])}
    validate_pr(current, context)
    run = api.json('GET', '/actions/runs/%d/attempts/%d' % (context['run_id'], context['run_attempt']))
    require(all(run.get(field, {}).get('login') == OWNER
                and run[field].get('id') == 59477728 and run[field].get('type') == 'User'
                for field in ('actor', 'triggering_actor'))
            and run.get('path') == WORKFLOW and run.get('head_sha') == context['trusted_sha']
            and run.get('head_branch') == 'main' and run.get('event') == 'workflow_dispatch', 'OWNER_RUN')
    return context

def validate_plan(plan, context):
    require(plan.get('schema') == 'geometry-evidence-adoption-plan/1' and plan.get('context') == context
            and plan.get('acceptance') is False and type(plan.get('migration')) is bool, 'PLAN_BINDING')
    require(type(plan.get('tasks')) is list and len(plan['tasks']) <= MAX_PLAN_TASKS, 'PLAN_TASKS')
    seen = set()
    for task in plan['tasks']:
        kind, name = task.get('kind'), task.get('name')
        require(kind in PRODUCERS and isinstance(name, str), 'TASK_KIND')
        pattern = r'[a-z][a-z0-9-]*:[A-Za-z0-9_-]+' if kind == 'native' else r'[A-Z][A-Z0-9_]*'
        require(name == 'complete' if kind in ('mutation', 'architecture') else re.fullmatch(pattern, name), 'TASK_NAME')
        require((kind, name) not in seen, 'DUPLICATE_TASK')
        seen.add((kind, name))


def validate_runs(runs, context, plan):
    validate_plan(plan, context)
    require(runs.get('schema') == 'geometry-evidence-adoption-runs/1' and runs.get('context') == context
            and runs.get('complete') is True and type(runs.get('runs')) is list, 'RUN_SET')
    expected = {(t['kind'], t['name']) for t in plan['tasks']}
    actual = [(t.get('kind'), t.get('name')) for t in runs['runs']]
    require(len(actual) == len(set(actual)) and set(actual) == expected, 'EXACT_RUN_SET')
    for row in runs['runs']:
        require(all(type(row.get(k)) is int and row[k] > 0
                    for k in ('run_id', 'run_attempt', 'job_id', 'artifact_id', 'workflow_id')), 'RUN_IDENTIFIERS')


def verify_sources(api, context):
    import evidence_adopt_actions as actions
    from types import SimpleNamespace
    controller = SimpleNamespace(PRODUCERS=PRODUCERS, require=require, full_sha=full_sha,
                                 Rejected=Rejected, base_lookup=base_lookup)
    return actions.verify_producer_sources(controller, api, context)


def checked_original(api, context, item):
    verify_sources(api, context)
    run = api.json('GET', '/actions/runs/%d/attempts/%d' % (item['run_id'], item['run_attempt']))
    require(run.get('workflow_id') == item['workflow_id'], 'WORKFLOW_IDENTITY')
    jobs = api.pages('/actions/runs/%d/attempts/%d/jobs' % (item['run_id'], item['run_attempt']), 'jobs')
    artifact = api.json('GET', '/actions/artifacts/' + str(item['artifact_id']))
    good = verify_run(context, item['kind'], run, jobs, artifact, artifact_name(item['kind'], item['name']))
    require(item['job_id'] in {j['id'] for j in good}, 'JOB_SELECTION')
    raw = api.bytes('GET', '/actions/artifacts/%d/zip' % item['artifact_id'])
    require('sha256:' + sha(raw) == artifact['digest'], 'ARTIFACT_DIGEST')
    return raw, zip_members(raw)

def base_lookup(api, head):
    commit = api.json('GET', '/git/commits/' + head)
    cache = {}
    def lookup(path):
        tree = commit['tree']['sha']
        pieces = path.split('/')
        for index, part in enumerate(pieces):
            if tree not in cache:
                value = api.json('GET', '/git/trees/' + tree)
                require(value.get('truncated') is not True, 'BASE_TREE_TRUNCATED')
                cache[tree] = {e['path']: e for e in value['tree']}
            entry = cache[tree].get(part)
            if entry is None:
                return None
            if index == len(pieces) - 1:
                return entry
            require(entry.get('mode') == '040000' and entry.get('type') == 'tree', 'BASE_PARENT_NOT_DIRECTORY', path)
            tree = entry['sha']
        raise Rejected('L2_EMPTY_PATH')
    return lookup


def blob_data(api, entry):
    require(entry.get('mode') == '100644' and entry.get('type') == 'blob', 'BASE_REGULAR_FILE')
    value = api.json('GET', '/git/blobs/' + entry['sha'])
    require(value.get('encoding') == 'base64', 'BASE_BLOB_ENCODING')
    return base64.b64decode(value['content'], validate=False)


def legacy_migration_ids(api, lookup):
    """Enumerate the immutable source tree; candidate plans cannot omit old refs."""
    entry = lookup('.github/evidence/mutations/refs')
    if entry is None:
        return []
    require(entry.get('mode') == '040000' and entry.get('type') == 'tree', 'MIGRATION_REF_DIRECTORY')
    tree = api.json('GET', '/git/trees/' + entry['sha'])
    require(tree.get('truncated') is not True and type(tree.get('tree')) is list, 'MIGRATION_COMPLETE_TREE')
    result = []
    for child in tree['tree']:
        name = child.get('path', '')
        require(re.fullmatch(r'[A-Za-z0-9_-]+\.json', name) is not None
                and child.get('type') == 'blob' and child.get('mode') == '100644', 'MIGRATION_REGULAR_REF')
        if name == 'format.json':
            continue
        row = parse(blob_data(api, child))
        require(row.get('id') == name[:-5] and row.get('schema') in
                ('geometry-mutation-record-ref/1', 'geometry-mutation-record-selector/2'), 'MIGRATION_REF_IDENTITY')
        if row['schema'] == 'geometry-mutation-record-ref/1':
            result.append(row['id'])
    require(len(result) == len(set(result)), 'MIGRATION_UNIQUE_REFS')
    return sorted(result)


def validate_candidate(api, context, plan, runs, candidate):
    validate_runs(runs, context, plan)
    require(candidate.get('context') == context
            and candidate.get('plan_sha256') == sha(canonical(plan))
            and candidate.get('runs_sha256') == sha(canonical(runs)), 'CANDIDATE_BINDING')
    require(type(candidate.get('files')) is list and len(candidate['files']) <= 20000, 'CANDIDATE_FILES')
    names, files = set(), []
    for row in candidate['files']:
        output_path(row['path'])
        require(row.get('mode') == '100644' and row['path'] not in names, 'REGULAR_UNIQUE_OUTPUT')
        raw = base64.b64decode(row['base64'], validate=True)
        require(row.get('bytes') == len(raw) and row.get('sha256') == sha(raw), 'CANDIDATE_BYTES')
        names.add(row['path'])
        files.append({'path': row['path'], 'mode': '100644', 'content': raw})
    native, canvas, mutation, architecture = {}, {}, {}, {}
    for item in runs['runs']:
        raw, members = checked_original(api, context, item)
        if item['kind'] == 'native':
            require('report.json' in members, 'NATIVE_REPORT_MEMBER')
            report = parse(members['report.json'])
            verify_native_report(report, item['name'], context['source_head'], item['run_id'], item['run_attempt'])
            native[item['name'].replace(':', '__')] = (item, raw, report)
        if item['kind'] == 'canvas':
            canvas[item['name']] = (item, raw)
        if item['kind'] == 'mutation':
            require('summary.json' in members, 'MUTATION_SUMMARY_MEMBER')
            summary = parse(members['summary.json'])
            verify_origin_parts(summary.get('shards'), context['source_head'], item['run_id'], item['run_attempt'])
            mutation = members
        if item['kind'] == 'architecture':
            receipts = [parse(value) for path, value in members.items()
                        if path.endswith('/product-architecture-receipt.json')]
            require(len(receipts) == 1 and receipts[0].get('sourceHead') == context['source_head']
                    and receipts[0].get('runId') == str(item['run_id'])
                    and receipts[0].get('runAttempt') == str(item['run_attempt']), 'ARCHITECTURE_RUN_ORIGIN')
            architecture = members
    lookup = base_lookup(api, context['source_head'])
    prior_cache = {}
    def prior_bytes(path):
        if path not in prior_cache:
            entry = lookup(path)
            prior_cache[path] = (blob_data(api, entry) if entry and entry.get('mode') != '040000' else None)
        return prior_cache[path]
    by_path = {r['path']: r['content'] for r in files}
    kinds = {t['kind'] for t in plan['tasks']}
    for row in files:
        path, raw = row['path'], row['content']
        prior = lookup(path)
        if prior:
            require(prior.get('mode') == '100644', 'BASE_OUTPUT_MODE', path)
        if path.startswith('.github/evidence/'):
            family = 'mutation' if '/mutations/' in path else 'architecture'
            require(family in kinds or family == 'mutation' and plan['migration'], 'UNPLANNED_EVIDENCE')
            if '/refs/' not in path and prior:
                require(blob_data(api, prior) == raw, 'IMMUTABLE_EVIDENCE', path)
            if '/objects/' in path or '/origins/' in path or '/candidates/' in path:
                require(Path(path).stem == sha(raw), 'EVIDENCE_CONTENT_ADDRESS', path)
            continue
        check_registry_output(api, path, raw, prior, native, canvas, by_path)
    import evidence_adopt_payload as payload
    migration_ids = legacy_migration_ids(api, lookup)
    require(plan['migration'] == bool(migration_ids), 'MIGRATION_PLAN_MATCHES_SOURCE')
    payload.verify_mutation_outputs(context, {**plan, 'migration_ids': migration_ids}, mutation, files, prior_bytes)
    payload.verify_architecture_outputs(context, plan, architecture, files, prior_bytes)
    import evidence_adopt_native_payload as native_payload
    native_payload.verify_native_outputs(sys.modules[__name__], api, context, native, files, prior_bytes)
    import evidence_adopt_canvas_payload as canvas_payload
    canvas_payload.verify_canvas_outputs(sys.modules[__name__], context, canvas, files, prior_bytes)
    return files

def check_registry_output(api, path, raw, prior, native, canvas, outputs):
    key = Path(path).stem
    if path.startswith('tests/registry-evidence/native/'):
        require(key == sha(raw), 'NATIVE_RECEIPT_ADDRESS')
        receipt = parse(raw)
        selected = receipt.get('report', {}).get('selected')
        require(type(selected) is list and len(selected) == 1, 'NATIVE_RECEIPT_SELECTION')
        name = selected[0]
        require(isinstance(name, str) and name.replace(':', '__') in native, 'UNPLANNED_NATIVE_RECEIPT')
        item, archive, report = native[name.replace(':', '__')]
        require(receipt.get('schema') == 'geometry-native-ci-receipt/1' and receipt.get('report') == report
                and base64.b64decode(receipt.get('archive_base64', ''), validate=True) == archive
                and receipt.get('run', {}).get('id') == item['run_id']
                and receipt.get('job', {}).get('id') == item['job_id']
                and receipt.get('artifact', {}).get('id') == item['artifact_id'], 'NATIVE_ORIGINAL_BYTES')
        if prior:
            require(blob_data(api, prior) == raw, 'IMMUTABLE_NATIVE_RECEIPT')
        return
    if path.startswith('tests/'):
        require(key in native, 'UNPLANNED_NATIVE_OUTPUT')
        item, archive, report = native[key]
        value = parse(raw)
        before = parse(blob_data(api, prior)) if prior else None
        if path.startswith('tests/suites.d/'):
            require(before is not None and before.get('expected') == {'mode': 'pending-ci-census'},
                    'EXISTING_NATIVE_ASSERTION_IMMUTABLE')
            expected = report.get('expected_candidate')
            require(value == {**before, 'expected': expected} and report.get('census_pending') is True
                    and expected.get('count') == report['rows'][0].get('total'), 'CENSUS_ONLY_EXPECTED')
        else:
            require(before is None or before.get('kind') == 'ci-report', 'HISTORICAL_COST_IMMUTABLE')
            require(value.get('schema') == 'geometry-native-cost/1' and value.get('name') == item['name']
                    and value.get('kind') == 'ci-report'
                    and value.get('planning_upper_ms') == planning_upper(report['rows'][0]['seconds']),
                    'OFFICIAL_COST_ONLY')
            receipt_path = 'tests/registry-evidence/native/' + value['source_sha256'] + '.json'
            require(receipt_path in outputs and sha(outputs[receipt_path]) == value['source_sha256'], 'COST_RECEIPT_REQUIRED')
        return
    check_canvas_output(api, path, raw, prior, canvas, outputs)

def check_canvas_output(api, path, raw, prior, canvas, outputs):
    key = Path(path).stem
    if path.startswith('geometry-web/cdp_sections.d/'):
        require(key in canvas and prior is not None, 'UNPLANNED_CANVAS_DECLARATION')
        item, archive = canvas[key]
        members = zip_members(archive)
        manifest = parse(members['manifest.json'])
        results = [x[11:] for x in members['stdout.log'].decode().splitlines() if x.startswith('CDP_RESULT ')]
        require(len(results) == 1, 'CANVAS_ORIGINAL_RESULT')
        actual = parse(results[0])
        before, value = parse(blob_data(api, prior)), parse(raw)
        immutable = lambda row: {k: v for k, v in row.items() if k not in ('assertions', 'provenance', 'cost')}
        require(immutable(before) == immutable(value) and value['assertions'] == actual['sections'][key],
                'CANVAS_ASSERTIONS_FROM_ORIGINAL')
        require(value['provenance'] == {'kind': 'ci-capture', 'executionSha': manifest['execution_sha'],
                'headSha': manifest['head_sha'], 'runId': str(item['run_id']), 'attempt': str(item['run_attempt'])},
                'CANVAS_ORIGINAL_PROVENANCE')
        prefix = 'geometry-web/canvas-registry/costs/%s/%d/' % (key, item['artifact_id'])
        require(value['cost'] == {'receipt': prefix + 'receipt.json', 'sha256': sha(outputs[prefix + 'receipt.json'])}
                and outputs[prefix + 'artifact.zip'] == archive, 'CANVAS_ORIGINAL_COST')
        return
    pieces = path.split('/')
    require(len(pieces) == 6 and pieces[3] in canvas, 'UNPLANNED_CANVAS_COST')
    item, archive = canvas[pieces[3]]
    require(pieces[4] == str(item['artifact_id']), 'CANVAS_ARTIFACT_PATH')
    if pieces[5] == 'artifact.zip':
        require(raw == archive, 'CANVAS_ARCHIVE_BYTES')
    else:
        value = parse(raw)
        require(value.get('schema') == 'geometry-canvas-section-cost/1'
                and value.get('artifact', {}).get('id') == item['artifact_id']
                and value['artifact'].get('sha256') == sha(archive)
                and value.get('measured', {}).get('runId') == str(item['run_id'])
                and value['measured'].get('attempt') == str(item['run_attempt']), 'CANVAS_RECEIPT_ORIGIN')
    if prior:
        require(blob_data(api, prior) == raw, 'IMMUTABLE_CANVAS_COST')

def workflow_outputs(values):
    destination = os.environ.get('GITHUB_OUTPUT')
    if destination:
        with open(destination, 'a', encoding='utf-8') as stream:
            for key, value in values.items():
                require(re.fullmatch('[a-z_]+', key) and '\n' not in str(value), 'OUTPUT_VALUE')
                stream.write('%s=%s\n' % (key, str(value).lower() if isinstance(value, bool) else value))


def validate_context(context, env):
    require(context is not None and context.get('schema') == CONTEXT_SCHEMA, 'CONTEXT_REQUIRED')
    require(context['repository'] == env.get('GITHUB_REPOSITORY')
            and context['run_id'] == int(env.get('GITHUB_RUN_ID', '0'))
            and context['run_attempt'] == int(env.get('GITHUB_RUN_ATTEMPT', '0'))
            and context['trusted_sha'] == env.get('GITHUB_SHA'), 'CONTEXT_WORKFLOW_BINDING')
    # These values are outputs of the isolated trusted prepare job. They do
    # not come from the downloaded staging/candidate artifact.
    require(str(context['pr_number']) == env.get('L2_PREPARED_PR')
            and context['source_head'] == env.get('L2_PREPARED_HEAD')
            and context['base_sha'] == env.get('L2_PREPARED_BASE'), 'CONTEXT_PREPARE_BINDING')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'plan', 'dispatch', 'stage', 'publish', 'dispatch-ci', 'report'])
    for option in ('pr', 'context', 'plan', 'runs', 'root', 'trusted', 'logs', 'candidate', 'publication', 'ci', 'jobs'):
        parser.add_argument('--' + option)
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    api = GitHub()
    context = parse(Path(args.context).read_bytes()) if args.context and Path(args.context).exists() else None
    current = sys.modules[__name__]
    def read(path):
        require(path is not None and Path(path).is_file(), 'INPUT_FILE', path)
        return parse(Path(path).read_bytes())
    def optional(path):
        return read(path) if path and Path(path).exists() else None
    if args.action == 'prepare':
        result = prepare(api, args.pr, os.environ)
        save(args.out, result)
        workflow_outputs({key: result[key] for key in ('source_head', 'pr_number', 'base_sha', 'trusted_sha')})
        return 0
    if args.action == 'report':
        import evidence_adopt_actions as actions
        if context is not None:
            try:
                validate_context(context, os.environ)
            except Rejected:
                context = None
        actions.report_result(current, api, context, optional(args.runs), optional(args.publication),
                              optional(args.ci), parse(args.jobs or '{}'), args.out)
        return 0
    validate_context(context, os.environ)
    if args.action != 'dispatch-ci':
        validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), context)
    if args.action == 'plan':
        import l2_execution as execution
        result = execution.run_action(current, api, 'plan', context, args.root, args.trusted,
                                      args.logs, args.out)
        validate_plan(result, context)
        return 0
    if args.action == 'dispatch-ci':
        import evidence_adopt_actions as actions
        actions.dispatch_ci(current, api, context, read(args.publication), args.out)
        return 0
    plan = read(args.plan)
    validate_plan(plan, context)
    if args.action == 'dispatch':
        import evidence_adopt_actions as actions
        actions.dispatch_all(current, api, context, plan, args.out)
        return 0
    runs = read(args.runs)
    validate_runs(runs, context, plan)
    if args.action == 'stage':
        import l2_execution as execution
        execution.run_action(current, api, 'stage', context, args.root, args.trusted,
                             args.logs, args.out, plan=plan, runs=runs)
        return 0
    files = validate_candidate(api, context, plan, runs, read(args.candidate))
    result = publish_files(api, context, files, journal=lambda value: save(args.out, value))
    published = result.pop('published')
    save(args.out, result)
    workflow_outputs({'published': published, 'adopted_head': result['adopted_head']})
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({'ok': False, 'error': str(error)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
