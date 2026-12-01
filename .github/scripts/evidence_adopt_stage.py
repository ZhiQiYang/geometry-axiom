"""Read-only-job planning and isolated adoption through the original tools.

This module does not publish refs and does not manufacture measurement records.
Its only exported candidate is the exact allowlisted output of successful
original importers followed by all original registry and freshness gates.
"""
from __future__ import annotations

import base64
import importlib.util
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


def _module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def discover_native(core, root, trusted):
    """Only absent measurements or intact but stale CI originals are runnable."""
    root, trusted = Path(root), Path(trusted)
    # Import validation dependencies from the trusted checkout. Suite execution
    # remains in the source-head producer, never this discovery process.
    saved_path = list(sys.path)
    sys.path.insert(0, str(trusted / 'tests'))
    try:
        native = _module(trusted / 'tests/native_registry.py', 'l2_discovery_native')
        records = {row['name']: row for row in native.load_registry(root, allow_pending=True)}
        legacy = native._legacy_catalog(root)
        allowed = {row['sha256']: row for row in legacy['sources']}
        historical = {name for source in legacy['sources'] for name in source['suites']}
        costs = {}
        for path in native._paths(root, native.COSTS):
            cost = native._read(path)
            core.require(type(cost) is dict and cost.get('schema') == native.COST_SCHEMA
                         and set(cost) in ({'schema', 'name', 'kind', 'source_sha256'},
                                           {'schema', 'name', 'kind', 'source_sha256', 'planning_upper_ms'})
                         and cost.get('name') in records and cost['name'] not in costs
                         and path.name == native.key(cost['name']) + '.json', 'NATIVE_COST_STRUCTURE')
            costs[cost['name']] = cost

        # Validate even retired originals. A new measurement must not repair a
        # malformed old receipt, unknown source, or rewritten historical pin.
        sources, bounds, histories = {}, {}, {}
        for path in native._paths(root, native.SOURCES):
            digest = path.stem
            value = native._source(root, digest)
            sources[digest] = value
            schema = value.get('schema')
            if schema == 'geometry-native-ci-receipt/1':
                native._receipt_original(value)
                continue
            core.require(digest in allowed, 'NATIVE_HISTORICAL_SOURCE')
            if schema == 'native-ci-timings/1':
                _, profiles = native._historical(value)
                histories[digest] = profiles[0]
                bounds[digest] = profiles[0]
            elif schema == 'native-shard-added-suite-evidence/1':
                bounds[digest] = native._added(value)
            elif schema == 'native-shard-added-receipts/1':
                bounds[digest] = native._added_receipts(value)
            elif schema == native.WORKSPACE_SCHEMA:
                bounds[digest] = native._added_workspace(path.read_bytes(), native._tree_artifact(root))
            else:
                core.require(False, 'NATIVE_UNKNOWN_SOURCE_SCHEMA', schema)

        needed, historical_timing_names, historical_hashes = [], set(), set()
        for name, record in records.items():
            cost = costs.get(name)
            pending = record['expected'] == {'mode': 'pending-ci-census'}
            if pending or cost is None:
                core.require(name not in historical, 'HISTORICAL_COST_OR_CENSUS_CHANGE', name)
                core.require(cost is None, 'PENDING_HAS_COST', name)
                needed.append({'name': name, 'reason': 'pending-ci-census' if pending else 'missing-cost'})
                continue
            digest, kind = cost['source_sha256'], cost['kind']
            core.require(digest in sources, 'NATIVE_COST_RECEIPT_REQUIRED', name)
            if kind in native.HISTORICAL_KINDS:
                core.require(name in historical and digest in allowed and allowed[digest]['kind'] == kind
                             and name in allowed[digest]['suites'] and name in bounds.get(digest, {})
                             and 'planning_upper_ms' not in cost, 'HISTORICAL_COST_IDENTITY', name)
                if kind == 'historical-timings':
                    historical_timing_names.add(name)
                    historical_hashes.add(digest)
                continue
            core.require(kind == 'ci-report' and name not in historical, 'HISTORICAL_COST_REWRITE', name)
            report = native._receipt_original(sources[digest])
            core.require(report['selected'] == [name] and report['suite_binding']['name'] == name,
                         'NATIVE_COST_NAMED_SUITE', name)
            seconds, upper = report['rows'][0]['seconds'], cost.get('planning_upper_ms')
            core.require(type(upper) is int and seconds * 1000 < upper < 1200000,
                         'NATIVE_EXISTING_MARGIN', name)
            if report['suite_binding'] != native.measurement_binding(root, record):
                needed.append({'name': name, 'reason': 'stale-source'})
            else:
                # An old count disagreement is not permission to change an
                # already declared assertion. The original validator rejects it.
                native._new_receipt(sources[digest], cost, record['expected'], root=root, record=record)
        core.require(len(historical_hashes) == 1, 'HISTORICAL_SCENARIOS_REQUIRED')
        history = next(iter(historical_hashes))
        core.require(historical_timing_names == set(histories[history]), 'HISTORICAL_UNIVERSE')
        if not needed:
            native.timing_profile(root)
        return needed
    finally:
        sys.path[:] = saved_path


def _clean_source(core, root, context):
    core.require(core.git(root, 'rev-parse', 'HEAD').decode().strip() == context['source_head']
                 and not core.git(root, 'status', '--porcelain', '--untracked-files=all').strip(),
                 'CLEAN_EXECUTION_HEAD')
    return core.git(root, 'rev-parse', 'HEAD^{tree}').decode().strip()


def plan(core, context, root, trusted, logs):
    root, trusted = Path(root).resolve(), Path(trusted).resolve()
    tree = _clean_source(core, root, context)
    natives = discover_native(core, root, trusted)
    canvas = core.parse(core.command(
        ['node', trusted / 'geometry-web/canvas_registry.js', 'measurement-plan', '--root', root],
        root, logs, 'canvas-plan').stdout)
    core.require(canvas.get('schema') == 'geometry-canvas-measurement-plan/1'
                 and canvas.get('acceptance') is False and type(canvas.get('sections')) is list
                 and canvas.get('ids') == [row.get('id') for row in canvas['sections']]
                 and all(row.get('reason') in ('pending', 'stale-source') for row in canvas['sections']),
                 'CANVAS_PLAN')
    mutations = core.parse(core.command(
        [sys.executable, '-B', trusted / '.github/scripts/evidence_records.py', 'plan', '--root', root],
        root, logs, 'mutation-plan').stdout)
    mutation = core.mutation_needed(mutations, context['source_head'])
    architecture = core.command(
        [sys.executable, '-B', trusted / '.github/scripts/evidence_architecture.py', 'check', '--root', root],
        root, logs, 'architecture-plan', allow_failure=True)
    if architecture.returncode:
        error = core.parse(architecture.stderr)
        core.require(architecture.returncode == 1 and error.get('error') == 'STALE',
                     'ARCHITECTURE_INVALID', error)
        stale_architecture = True
    else:
        core.require(core.parse(architecture.stdout).get('ok') is True, 'ARCHITECTURE_RESULT')
        stale_architecture = False
    refs = root / '.github/evidence/mutations/refs'
    migration = any(core.parse(path.read_bytes()).get('schema') != 'geometry-mutation-record-selector/2'
                    for path in refs.glob('*.json') if path.name != 'format.json')
    tasks = [{'kind': 'native', **row} for row in natives]
    tasks += [{'kind': 'canvas', 'name': row['id'], 'reason': row['reason']} for row in canvas['sections']]
    if mutation:
        tasks.append({'kind': 'mutation', 'name': 'complete', 'reason': 'stale-or-unrun'})
    if stale_architecture:
        tasks.append({'kind': 'architecture', 'name': 'complete', 'reason': 'stale'})
    result = {'schema': 'geometry-evidence-adoption-plan/1', 'context': context, 'tasks': tasks,
              'migration': migration, 'mutation_ids': mutations['rerun_ids'],
              'tree': tree, 'acceptance': False}
    core.validate_plan(result, context)
    _clean_source(core, root, context)
    return result


def _safe_destination(core, root, name):
    core.output_path(name)
    current = root
    pieces = Path(name).parts
    for index, piece in enumerate(pieces):
        current = current / piece
        if current.exists() or current.is_symlink():
            mode = current.lstat().st_mode
            core.require(stat.S_ISREG(mode) if index == len(pieces) - 1 else stat.S_ISDIR(mode),
                         'OUTPUT_DESTINATION_TYPE', name)
    return current


def _copy(core, root, name, raw, *, mutable=False):
    target = _safe_destination(core, root, name)
    core.require(mutable or not target.exists() or target.read_bytes() == raw,
                 'IMMUTABLE_ORIGINAL', name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    target.chmod(0o644)


def _extract(core, folder, members):
    for name, raw in members.items():
        # Names have already passed core.zip_members; this is a new, private
        # external directory with no preexisting filesystem entries.
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)


def _native_operation(core, item, raw, members, trusted, logs, temporary, context):
    core.require(len(raw) <= 32000000 and 'report.json' in members
                 and len(members['report.json']) <= 16000000, 'NATIVE_ORIGINAL_SIZE')
    report = core.parse(members['report.json'])
    core.verify_native_report(report, item['name'], context['source_head'], item['run_id'], item['run_attempt'])
    upper = core.planning_upper(report['rows'][0].get('seconds'))
    key = item['name'].replace(':', '__')
    cost_path = 'tests/native-costs.d/' + key + '.json'
    suite_path = 'tests/suites.d/' + key + '.json'
    imported = temporary / ('native-import-' + key)
    imported.mkdir()

    def operation(root):
        existing = _safe_destination(core, root, cost_path)
        if existing.exists():
            core.require(core.parse(existing.read_bytes()).get('kind') == 'ci-report',
                         'HISTORICAL_COST_REWRITE', item['name'])
        result = core.parse(core.command(
            [sys.executable, '-B', trusted / 'tests/native_registry.py', '--root', root,
             '--import-suite', item['name'], '--run-id', item['run_id'], '--job-id', item['job_id'],
             '--artifact-id', item['artifact_id'], '--member', 'report.json',
             '--planning-upper-ms', upper, '--out', imported],
            root, logs, 'native-import-' + key).stdout)
        rows = result.get('files')
        core.require(type(rows) is list and len(rows) in (2, 3), 'NATIVE_IMPORT_MANIFEST')
        names = [row.get('path') for row in rows]
        source_names = [name for name in names if isinstance(name, str)
                        and re.fullmatch(r'tests/registry-evidence/native/[0-9a-f]{64}\.json', name)]
        core.require(len(source_names) == 1 and len(set(names)) == len(names)
                     and set(names) == {cost_path, *source_names, *([suite_path] if len(rows) == 3 else [])},
                     'NATIVE_IMPORT_PATHS')
        actual = {p.relative_to(imported).as_posix() for p in imported.rglob('*') if p.is_file()}
        core.require(actual == set(names), 'NATIVE_IMPORT_EXACT_FILES')
        payloads = {}
        for row in rows:
            source = imported / row['path']
            core.require(source.is_file() and not source.is_symlink(), 'NATIVE_IMPORT_REGULAR')
            payload = source.read_bytes()
            core.require(row.get('bytes') == len(payload) and row.get('sha256') == core.sha(payload),
                         'NATIVE_IMPORT_BYTES')
            payloads[row['path']] = payload
        original = core.parse(payloads[source_names[0]])
        core.require(original.get('report') == report
                     and original.get('archive_base64') == base64.b64encode(raw).decode('ascii')
                     and original.get('run', {}).get('id') == item['run_id']
                     and original['run'].get('run_attempt') == item['run_attempt']
                     and original.get('job', {}).get('id') == item['job_id']
                     and original.get('artifact', {}).get('id') == item['artifact_id'], 'NATIVE_IMPORT_ORIGINAL')
        for name, payload in payloads.items():
            _copy(core, root, name, payload, mutable=name in (cost_path, suite_path))
    return operation


def _architecture_operation(core, item, members, trusted, logs, temporary, context):
    names = {'bundle.json', 'product-architecture-receipt.json', 'product-architecture-scan.json',
             'PRODUCT-ARCHITECTURE.md', 'architecture-cli.stdout', 'architecture-cli.stderr',
             'architecture-unit.stdout', 'architecture-unit.stderr',
             'architecture-product.stdout', 'architecture-product.stderr'}
    prefixes = set()
    for name in members:
        pieces = name.split('/')
        core.require(len(pieces) == 3 and all(re.fullmatch('[0-9a-f]{64}', p) for p in pieces[:2])
                     and pieces[2] in names, 'ARCHITECTURE_ARTIFACT_LAYOUT')
        prefixes.add('/'.join(pieces[:2]))
    core.require(len(prefixes) == 1, 'ARCHITECTURE_ONE_ORIGIN')
    prefix = next(iter(prefixes))
    core.require(set(members) == {prefix + '/' + name for name in names}, 'ARCHITECTURE_COMPLETE_ORIGINAL')
    receipt = core.parse(members[prefix + '/product-architecture-receipt.json'])
    core.require(receipt.get('schema') == 'geometry-architecture-ci-receipt/1' and receipt.get('complete') is True
                 and receipt.get('sourceHead') == context['source_head']
                 and str(receipt.get('runId')) == str(item['run_id'])
                 and str(receipt.get('runAttempt')) == str(item['run_attempt']), 'ARCHITECTURE_ORIGIN')
    store = temporary / 'architecture-store'
    store.mkdir()
    _extract(core, store, members)

    def operation(root):
        # This is the producer's already prepared clean-head bundle. Importing
        # raw architecture outputs on this now-dirty adoption tree is forbidden.
        core.command([sys.executable, '-B', trusted / '.github/scripts/evidence_architecture.py',
                      'check', '--root', root, '--store', store], root, logs, 'architecture-original-check')
        for name, raw in members.items():
            _copy(core, root, '.github/evidence/architecture/' + name, raw)
    return operation


def _mutation_operation(core, item, members, trusted, logs, temporary, context):
    core.require(set(members) == {'summary.json', 'mutants_results.json'}, 'MUTATION_COMPLETE_ARTIFACT')
    summary = core.parse(members['summary.json'])
    core.require(summary.get('schema') == 'geometry-mutation-ci-summary/1'
                 and summary.get('head') == context['source_head'], 'MUTATION_SUMMARY_ORIGIN')
    core.verify_origin_parts(summary.get('shards'), context['source_head'], item['run_id'], item['run_attempt'])
    artifact = temporary / 'mutation-complete'
    artifact.mkdir()
    _extract(core, artifact, members)

    def operation(root):
        core.command([sys.executable, '-B', trusted / '.github/scripts/evidence_records.py',
                      'adopt', '--root', root, '--artifact-dir', artifact], root, logs, 'mutation-adopt')
    return operation


def _registry_check(core, context, trusted, logs):
    # The independently fetched PR base is the trust anchor. The API is the
    # original checker; no event/SHA environment variables are fabricated.
    program = (
        'import json,sys;from pathlib import Path;'
        'sys.path.insert(0,sys.argv[1]);import registry_migrate;'
        "result=registry_migrate.check(Path(sys.argv[2]),{'sha':sys.argv[3],"
        "'source':'verified-owner-adoption-api-base'});print(json.dumps(result,sort_keys=True))")

    def check(root):
        core.command([sys.executable, '-B', '-c', program, trusted / 'tests', root, context['base_sha']],
                     root, logs, 'registry-check')
        core.command([sys.executable, '-B', trusted / 'tests/registry_migrate.py', 'self-test', '--root', root],
                     root, logs, 'registry-self-test')
    return check


def stage(core, api, context, plan, runs, root, trusted, logs, out):
    root, trusted, logs, out = map(lambda value: Path(value).resolve(), (root, trusted, logs, out))
    core.validate_runs(runs, context, plan)
    core.require(not out.exists() and not out.is_relative_to(root) and not logs.is_relative_to(root),
                 'EXTERNAL_NEW_CANDIDATE')
    tree = _clean_source(core, root, context)
    core.require(tree == plan.get('tree'), 'PLAN_TREE_CHANGED')
    core.validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), context)
    logs.mkdir(parents=True, exist_ok=True)
    operations, canvas = [], []
    with tempfile.TemporaryDirectory(prefix='l2-adopt-originals-') as temp:
        temporary = Path(temp)
        # Authenticate every requested original before making any tree change.
        for index, item in enumerate(runs['runs']):
            raw, members = core.checked_original(api, context, item)
            label = '%03d-%s-%s' % (index, item['kind'], item['name'].replace(':', '__'))
            archived = logs / ('original-' + label + '.zip')
            archived.write_bytes(raw)
            core.save(logs / ('original-' + label + '.json'),
                      {'identity': item, 'sha256': core.sha(raw), 'bytes': len(raw)})
            if item['kind'] == 'native':
                operations.append(_native_operation(core, item, raw, members, trusted, logs, temporary, context))
            elif item['kind'] == 'canvas':
                core.require('manifest.json' in members, 'CANVAS_ORIGINAL_MANIFEST')
                manifest = core.parse(members['manifest.json'])
                core.require(manifest.get('schema') in ('geometry-canvas-section-measurement/1',
                             'geometry-canvas-driver-measurement/2')
                             and manifest.get('execution_sha') == context['source_head']
                             and manifest.get('head_sha') == context['source_head']
                             and manifest.get('run_id') == str(item['run_id'])
                             and manifest.get('run_attempt') == str(item['run_attempt'])
                             and manifest.get('acceptance') is False and manifest.get('capture_verified') is True
                             and type(manifest.get('process_exit')) is int and manifest['process_exit'] == 0,
                             'CANVAS_ORIGINAL_ORIGIN')
                canvas.append({'id': item['name'], 'artifactId': item['artifact_id'], 'artifactFile': str(archived)})
            elif item['kind'] == 'mutation':
                operations.append(_mutation_operation(core, item, members, trusted, logs, temporary, context))
            elif item['kind'] == 'architecture':
                operations.append(_architecture_operation(core, item, members, trusted, logs, temporary, context))
        if canvas:
            manifest = temporary / 'canvas-imports.json'
            core.save(manifest, canvas)
            operations.append(lambda target: core.command(
                ['node', trusted / 'geometry-web/canvas_registry.js', 'import-costs', '--root', target,
                 '--manifest', manifest], target, logs, 'canvas-batch-import'))
        if plan['migration']:
            operations.insert(0, lambda target: core.command(
                [sys.executable, '-B', trusted / '.github/scripts/evidence_records.py', 'migrate', '--root', target],
                target, logs, 'mutation-migrate'))

        def mutation_check(target):
            core.command([sys.executable, '-B', trusted / '.github/scripts/evidence_records.py', 'check', '--root', target],
                         target, logs, 'mutation-check')

        def architecture_check(target):
            core.command([sys.executable, '-B', trusted / '.github/scripts/evidence_architecture.py', 'check', '--root', target],
                         target, logs, 'architecture-check')

        def head_check(target):
            core.validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), context)

        checks = [_registry_check(core, context, trusted, logs), mutation_check, architecture_check, head_check]
        files = core.stage_transaction(root, operations, checks, context['source_head'])

    candidate = {'context': context, 'plan_sha256': core.sha(core.canonical(plan)),
                 'runs_sha256': core.sha(core.canonical(runs)), 'files': []}
    for row in files:
        raw = row['content']
        candidate['files'].append({'path': row['path'], 'mode': row['mode'],
                                  'base64': base64.b64encode(raw).decode('ascii'),
                                  'bytes': len(raw), 'sha256': core.sha(raw)})
    # A failed serialization/write cannot leave a partially valid candidate.
    out.parent.mkdir(parents=True, exist_ok=True)
    descriptor, pending = tempfile.mkstemp(prefix='.' + out.name + '-', dir=out.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(core.canonical(candidate))
            stream.flush()
            os.fsync(stream.fileno())
        os.link(pending, out)
    finally:
        Path(pending).unlink(missing_ok=True)
    return candidate
