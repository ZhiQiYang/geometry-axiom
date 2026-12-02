#!/usr/bin/env python3
"""Trusted-main Actions coordination; no PR program is executed here."""
from __future__ import annotations
import ast
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import sys
import time
import urllib.parse

RUNS_SCHEMA = 'geometry-evidence-adoption-runs/1'
POLL_SECONDS = 10
DEADLINE_SECONDS = 7200

# These produce or interpret measurement evidence. Product implementations,
# per-suite tests and new canvas modules remain variable measurement inputs.
# A controller change needs its own review before this automated entry is used.
PRODUCER_CONTROLS = (
    'package.json',
    '.github/scripts/mutation_evidence.py',
    '.github/scripts/architecture_evidence.py',
    '.github/scripts/evidence_records.py',
    '.github/scripts/evidence_architecture.py',
    '.github/scripts/canvas_section_measure.py',
    '.github/scripts/canvas_evidence.py',
    'tests/run_all.py', 'tests/_unittest_runner.py', 'tests/native_registry.py',
    'tests/native_shards.py', 'tests/native_shard_workspace.py',
    'tests/native_shard_receipts.py', 'tests/binaries.py', 'tests/mutate.py',
    'tests/mutation_bridge.py', 'tests/run_tests.py',
    'tests/architecture_contract.py', 'tests/test_architecture_contract.py',
    'tests/test_product_architecture.py',
    'geometry-web/canvas_registry.js', 'geometry-web/cdp_floor.js',
    'geometry-web/canvas_shards.js', 'geometry-web/cdp_test.js',
    'geometry-web/start_local.py', 'geometry-web/runtime_version.py',
)
PRODUCER_PYTHON_ROOTS = ('', 'tests', '.github/scripts', 'geometry-web')
_JS_BUILTINS = frozenset(('assert', 'assert/strict', 'async_hooks', 'buffer', 'child_process',
    'cluster', 'console', 'constants', 'crypto', 'dgram', 'diagnostics_channel', 'dns', 'dns/promises',
    'domain', 'events', 'fs', 'fs/promises', 'http', 'http2', 'https', 'inspector', 'module', 'net',
    'os', 'path', 'path/posix', 'path/win32', 'perf_hooks', 'process', 'punycode', 'querystring',
    'readline', 'readline/promises', 'repl', 'stream', 'stream/consumers', 'stream/promises',
    'stream/web', 'string_decoder', 'sys', 'timers', 'timers/promises', 'tls', 'trace_events',
    'tty', 'url', 'util', 'util/types', 'v8', 'vm', 'wasi', 'worker_threads', 'zlib', 'test', 'test/reporters'))


def _producer_closure(core, api, context):
    """Inspect immutable Git data, never import or execute candidate code.

    Compare presence as well as bytes: an added module can intercept an import
    even when the previously selected file remains identical. The lexer itself
    is our checked-out trusted controller, checked against trusted_sha first.
    """
    old_lookup = core.base_lookup(api, context['trusted_sha'])
    new_lookup = core.base_lookup(api, context['source_head'])
    compared, directories, pending, parsed, blobs = {}, set(), [], set(), {}
    listings = {}

    def entry(lookup, path):
        try:
            return lookup(path)
        except core.Rejected as error:
            raise core.Rejected('L2_PRODUCER_CONTROL_PARENT: ' + path) from error

    def same(path, *, required=False, directory=False, seal=False):
        core.require(isinstance(path, str) and path and not path.startswith('/')
                     and '\\' not in path and posixpath.normpath(path) == path
                     and '..' not in PurePosixPath(path).parts, 'PRODUCER_CONTROL_PATH', path)
        key = (path, directory, seal)
        if key in compared:
            value = compared[key]
            core.require(not required or value is not None, 'PRODUCER_CONTROL_MISSING', path)
            return value
        before, after = entry(old_lookup, path), entry(new_lookup, path)
        if before is None:
            core.require(after is None, 'PRODUCER_SHADOW_ADDED', path)
            core.require(not required, 'PRODUCER_CONTROL_MISSING', path)
            compared[key] = None
            return None
        if directory and before.get('type') == 'tree':
            core.require(before.get('mode') == '040000' and after is not None
                         and after.get('type') == 'tree' and after.get('mode') == '040000',
                         'PRODUCER_CONTROL_DIRECTORY', path)
            core.require(not seal or before.get('sha') == after.get('sha'), 'PRODUCER_CONTROL_DRIFT', path)
            directories.add(path)
        else:
            core.require(before.get('type') == 'blob' and before.get('mode') in ('100644', '100755')
                         and core.full_sha(before.get('sha')), 'PRODUCER_CONTROL_TYPE', path)
            core.require(after is not None and all(after.get(k) == before.get(k) for k in ('type', 'mode', 'sha')),
                         'PRODUCER_CONTROL_DRIFT', path)
            if path.endswith(('.py', '.js', '.cjs', '.mjs')):
                pending.append(path)
        compared[key] = before
        return before

    def raw(path):
        item = same(path, required=True)
        if item['sha'] not in blobs:
            value = api.json('GET', '/git/blobs/' + item['sha'])
            core.require(value.get('encoding') == 'base64' and isinstance(value.get('content'), str),
                         'PRODUCER_BLOB_ENCODING', path)
            try:
                content = base64.b64decode(''.join(value['content'].split()), validate=True)
            except (ValueError, TypeError) as error:
                raise core.Rejected('L2_PRODUCER_BLOB_ENCODING: ' + path) from error
            digest = hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()
            core.require(digest == item['sha'], 'PRODUCER_BLOB_IDENTITY', path)
            blobs[item['sha']] = content
        return blobs[item['sha']]

    def python_module(name, owner, level=0):
        if not name:
            return
        core.require(re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*', name) is not None,
                     'PRODUCER_CONTROL_IMPORT', owner)
        roots = {str(PurePosixPath(owner).parent), *PRODUCER_PYTHON_ROOTS}
        if level:
            parent = PurePosixPath(owner).parent
            for _ in range(level - 1):
                parent = parent.parent
            roots = {str(parent)}
        parts = name.split('.')
        for root in roots:
            prefix = '' if root in ('', '.') else root + '/'
            same(prefix + '__pycache__', directory=True, seal=True)
            for count in range(1, len(parts) + 1):
                module = prefix + '/'.join(parts[:count])
                same(module + '.py')
                same(module + '.pyc')
                # CPython extension suffixes include the platform and ABI;
                # inspect names instead of assuming this verifier's ABI.
                folder, stem = posixpath.split(module)
                extensions = set()
                for ref, lookup in ((context['trusted_sha'], old_lookup), (context['source_head'], new_lookup)):
                    key = (ref, folder)
                    if key not in listings:
                        container = entry(lookup, folder) if folder else api.json('GET', '/git/commits/' + ref)['tree']
                        if container is None:
                            listings[key] = []
                        else:
                            tree = api.json('GET', '/git/trees/' + container['sha'])
                            core.require(tree.get('truncated') is not True and isinstance(tree.get('tree'), list),
                                         'PRODUCER_CONTROL_TREE', folder)
                            listings[key] = [row['path'] for row in tree['tree']]
                    extensions.update(value for value in listings[key] if value.startswith(stem + '.')
                                      and value.endswith(('.so', '.pyd')))
                for filename in extensions:
                    same(posixpath.join(folder, filename))
                same(module, directory=True)
                same(module + '/__init__.py')
                same(module + '/__init__.pyc')
                same(module + '/__pycache__', directory=True, seal=True)

    lexer = None

    def javascript_imports(path, text):
        nonlocal lexer
        if lexer is None:
            scanner = Path(__file__).resolve().parents[2] / 'tests/architecture_contract.py'
            expected = raw('tests/architecture_contract.py')
            core.require(scanner.is_file() and not scanner.is_symlink() and scanner.read_bytes() == expected,
                         'PRODUCER_CONTROL_LEXER', str(scanner))
            name = '_l2_trusted_producer_lexer'
            spec = importlib.util.spec_from_file_location(name, scanner)
            lexer = importlib.util.module_from_spec(spec)
            sys.modules[name] = lexer
            spec.loader.exec_module(lexer)
        try:
            _, _, tokens = lexer.lex_javascript(text, path)
        except Exception as error:
            raise core.Rejected('L2_PRODUCER_CONTROL_JAVASCRIPT: ' + path) from error
        names = []
        for index, token in enumerate(tokens):
            if token.kind == 'identifier' and token.value in ('require', 'import'):
                following = tokens[index + 1:index + 4]
                if len(following) == 3 and following[0].value == '(' and following[1].kind == 'string' and following[2].value == ')':
                    names.append(following[1].value)
            if token.value in ('import', 'from') and index + 1 < len(tokens) and tokens[index + 1].kind == 'string':
                names.append(tokens[index + 1].value)
        return names

    def javascript_module(name, owner):
        if name.startswith('node:') or name in _JS_BUILTINS:
            return
        if not name.startswith('.'):
            # There are no floating runtime packages in the reviewed controls.
            # Preserve absence too; a new node_modules directory can shadow one.
            parts = PurePosixPath(owner).parent.parts
            for count in range(len(parts), -1, -1):
                folder = '/'.join((*parts[:count], 'node_modules'))
                same(folder, directory=True, seal=True)
            return
        base = posixpath.normpath(posixpath.join(posixpath.dirname(owner), name))
        core.require(not base.startswith('../') and not base.startswith('/'), 'PRODUCER_CONTROL_IMPORT', owner)
        # Explicit test drivers are variable payloads behind the fixed CDP
        # controller. They do not choose the measuring/reporting implementation.
        if base.startswith('geometry-web/') and base.endswith('_test.js') and base not in PRODUCER_CONTROLS:
            return
        exact = same(base, directory=True)
        if exact is not None and exact.get('type') == 'blob':
            return
        for suffix in ('.js', '.json', '.node', '/index.js', '/index.json', '/index.node'):
            same(base + suffix)
        package = same(base + '/package.json')
        if package is not None:
            data = json.loads(raw(base + '/package.json'))
            if data.get('main'):
                core.require(isinstance(data['main'], str) and data['main'] not in ('.', './'),
                             'PRODUCER_CONTROL_PACKAGE_MAIN', base)
                javascript_module('./' + data['main'], base + '/package.json')

    for directory in ('.github/scripts', '.github/actions'):
        same(directory, required=True, directory=True, seal=True)
    for path in PRODUCER_CONTROLS:
        same(path, required=True)
    for root in PRODUCER_PYTHON_ROOTS:
        for name in ('sitecustomize.py', 'usercustomize.py', 'sitecustomize.pyc', 'usercustomize.pyc'):
            same(posixpath.join(root, name))
    for path in ('.npmrc', 'package-lock.json', 'npm-shrinkwrap.json', 'node_modules'):
        same(path, directory=(path == 'node_modules'), seal=(path == 'node_modules'))
    while pending:
        path = pending.pop()
        if path in parsed:
            continue
        parsed.add(path)
        core.require(len(parsed) <= 512, 'PRODUCER_CONTROL_CLOSURE_LIMIT')
        text = raw(path).decode('utf-8')
        if path.endswith('.py'):
            tree = ast.parse(text, filename=path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        python_module(alias.name, path)
                elif isinstance(node, ast.ImportFrom) and node.module != '__future__':
                    python_module(node.module, path, node.level)
                    for alias in node.names:
                        if alias.name != '*':
                            python_module(((node.module + '.') if node.module else '') + alias.name, path, node.level)
                elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    function = node.func
                    if isinstance(function, ast.Name) and function.id == '__import__' or isinstance(function, ast.Attribute) and function.attr == 'import_module':
                        python_module(node.args[0].value, path)
        else:
            for name in javascript_imports(path, text):
                javascript_module(name, path)
    return {'schema': 'geometry-producer-control-closure/1', 'trusted_sha': context['trusted_sha'],
            'source_head': context['source_head'], 'files': sorted(parsed),
            'checked_paths': len(compared)}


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
    # Git object identities are immutable. Cache only a successful source pair
    # inside this trusted API process; current PR/ref checks are never cached.
    key = (context.get('repository_id'), context['trusted_sha'], context['source_head'])
    cache = getattr(api, '_l2_verified_producer_sources', {})
    if key in cache:
        return dict(cache[key])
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
    result = _producer_closure(core, api, context)
    cache[key] = dict(result)
    api._l2_verified_producer_sources = cache
    return result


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
            verify_producer_sources(core, api, context)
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
