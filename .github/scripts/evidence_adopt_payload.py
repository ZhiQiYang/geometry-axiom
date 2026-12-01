"""Writer-only correspondence checks; stdlib data operations, never PR imports.

The original importers/judges run before publication without write credentials.
These checks bind proposed bytes to API-authenticated artifacts and prior Git
blobs. They do not replace the original test/freshness judges.
"""
import gzip
import hashlib
import io
import json
import re

MP = '.github/evidence/mutations/'
AP = '.github/evidence/architecture/'
GOOD = {'killed', 'crashed', 'equivalent', 'retired'}
COUNTERS = GOOD | {'survived', 'invalid', 'blocked', 'stale', 'unrun'}
SHARDS = {'core-1', 'core-2', 'core-3', 'core-4', 'bridge-1', 'bridge-2', 'bridge-3'}
MAX_BYTES = 64000000
RAW_FILES = {'product-architecture-receipt.json', 'product-architecture-scan.json',
             'PRODUCT-ARCHITECTURE.md', 'architecture-cli.stdout', 'architecture-cli.stderr',
             'architecture-unit.stdout', 'architecture-unit.stderr',
             'architecture-product.stdout', 'architecture-product.stderr'}


class PayloadRejected(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise PayloadRejected('P536L2_PAYLOAD_' + code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2,
                       allow_nan=False) + '\n').encode('utf-8')


def parsed(raw):
    require(type(raw) is bytes and len(raw) <= MAX_BYTES, 'BYTES')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    def bad_constant(value):
        raise PayloadRejected('P536L2_PAYLOAD_NONFINITE_JSON')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)


def encoded_gzip(raw):
    output = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=output, mtime=0) as stream:
        stream.write(raw)
    return output.getvalue()


def hex_value(value, length=64):
    return type(value) is str and re.fullmatch('[0-9a-f]{%d}' % length, value) is not None


def file_map(files, prefix):
    require(type(files) is list, 'OUTPUT_FILES')
    result = {}
    for row in files:
        require(type(row) is dict and type(row.get('path')) is str, 'OUTPUT_ROW')
        path = row['path']
        if not path.startswith(prefix):
            continue
        require(row.get('mode') == '100644' and type(row.get('content')) is bytes, 'REGULAR_BYTES')
        require(path not in result and len(row['content']) <= MAX_BYTES, 'UNIQUE_BOUNDED_OUTPUT')
        require('\\' not in path and not any(ord(c) < 32 for c in path)
                and all(p not in ('', '.', '..') for p in path.split('/')), 'SAFE_PATH')
        result[path] = row['content']
    return result


def prior_reader(lookup):
    cache = {}
    def read(path):
        if path not in cache:
            value = lookup(path)
            require(value is None or type(value) is bytes and len(value) <= MAX_BYTES, 'PRIOR_BYTES')
            cache[path] = value
        return cache[path]
    return read


def identity(record):
    # Exact data protocol of evidence_records.input_identity; no source import.
    fields = ('source_file', 'source_sha256', 'closure_sha256', 'oracle_sha256', 'mutant_sha256')
    value = {'schema': 'geometry-mutation-input-identity/1',
             'definition_description': record.get('desc'),
             'record_inputs': {k: record[k] for k in fields if k in record}}
    if (record.get('stale_from') or record.get('verdict')) in ('equivalent', 'retired'):
        value['definition_proof'] = record.get('why')
    execution = record.get('execution', {})
    require(type(execution) is dict, 'EXECUTION_OBJECT')
    names = ('schema', 'platform', 'tool_sha256', 'compile_sha256', 'compile_command',
             'test_command', 'methods', 'restored_methods', 'oracle_sha256')
    value['execution_inputs'] = {k: execution[k] for k in names if k in execution}
    builds = {}
    for name in ('baseline_identity', 'mutant_identity', 'restored_identity'):
        item = execution.get(name, {})
        require(type(item) is dict and type(item.get('sidecar', {})) is dict, 'SIDECAR_OBJECT')
        sidecar = item.get('sidecar', {})
        builds[name] = {k: sidecar[k] for k in ('fingerprint', 'files', 'command') if k in sidecar}
    if any(builds.values()):
        value['build_inputs'] = builds
    return value


def candidate_path(rid, record, ref_raw):
    return MP + 'candidates/' + rid + '/' + sha(canonical(identity(record))) + '/' + sha(ref_raw) + '.json'


def official_mutation(context, members):
    require(type(members) is dict and set(members) == {'summary.json', 'mutants_results.json'},
            'COMPLETE_OFFICIAL_MUTATION')
    summary_raw, ledger_raw = members['summary.json'], members['mutants_results.json']
    summary, ledger = parsed(summary_raw), parsed(ledger_raw)
    require(type(summary) is dict and summary.get('schema') == 'geometry-mutation-ci-summary/1'
            and summary.get('head') == context['source_head'] and type(ledger) is dict and ledger,
            'OFFICIAL_MUTATION_HEAD')
    require(summary.get('ledger_sha256') == sha(ledger_raw)
            and summary.get('binary_bytes_verified') is True
            and type(summary.get('full_table_strict_exit')) is int
            and summary['full_table_strict_exit'] == 0, 'OFFICIAL_FULL_STRICT')
    shards = summary.get('shards')
    require(type(shards) is list and len(shards) == 7, 'COMPLETE_SHARDS')
    names, ids, origins, tools, supervisors = set(), {}, set(), set(), set()
    for shard in shards:
        require(type(shard) is dict and shard.get('schema') == 'geometry-mutation-ci-shard/1', 'SHARD_SCHEMA')
        name = shard.get('shard')
        require(name in SHARDS and name not in names and shard.get('head') == context['source_head'],
                'SHARD_HEAD_NAME')
        names.add(name)
        require(all(type(shard.get(k)) is str and re.fullmatch('[1-9][0-9]*', shard[k])
                    for k in ('run_id', 'run_attempt')), 'SHARD_ORIGIN')
        origins.add((shard['run_id'], shard['run_attempt']))
        require(hex_value(shard.get('tool_sha256')) and hex_value(shard.get('supervisor_sha256')), 'SHARD_TOOL')
        tools.add(shard['tool_sha256'])
        supervisors.add(shard['supervisor_sha256'])
        require(type(shard.get('ids')) is list and shard['ids'], 'SHARD_IDS')
        for rid in shard['ids']:
            require(type(rid) is str and re.fullmatch('[A-Za-z0-9_-]+', rid)
                    and rid not in ids and rid in ledger, 'EXACT_ID_COVERAGE')
            ids[rid] = shard
    require(names == SHARDS and set(ids) == set(ledger)
            and len(origins) == len(tools) == len(supervisors) == 1, 'ONE_COMPLETE_ORIGIN')
    counts = dict.fromkeys(COUNTERS, 0)
    for rid, record in ledger.items():
        require(type(record) is dict and record.get('verdict') in GOOD, 'OFFICIAL_BAD_VERDICT')
        counts[record['verdict']] += 1
        if record['verdict'] != 'retired':
            execution = record.get('execution')
            require(type(execution) is dict and execution.get('head') == context['source_head']
                    and execution.get('tool_sha256') == ids[rid]['tool_sha256']
                    and execution.get('platform') == ids[rid].get('platform'), 'EXECUTION_ORIGIN')
    require(summary.get('counts') == counts and summary.get('table_size') == len(ledger)
            and summary.get('active') == len(ledger) - counts['retired'], 'OFFICIAL_COUNTS')
    return summary_raw, ledger_raw, ledger


def verify_mutation_outputs(context, plan, official_members, output_files, prior_lookup):
    """Verify exact original importer transformations, including lossless v1 migration.

    The caller authenticates the complete ZIP against GitHub and binds its
    run/attempt with verify_origin_parts before calling this function.
    mutation_ids is the original judge's rerun_ids from the frozen plan.
    For migration, the writer derives migration_ids from the prior Git tree;
    never accept that complete v1 inventory from the untrusted staging process.
    """
    require(hex_value(context.get('source_head'), 40), 'CONTEXT_HEAD')
    output, prior = file_map(output_files, MP), prior_reader(prior_lookup)
    tasks = {task.get('kind') for task in plan.get('tasks', [])}
    migration = plan.get('migration', False)
    require(type(migration) is bool, 'MIGRATION_PLAN')
    migration_ids = plan.get('migration_ids', [])
    if migration:
        require(type(migration_ids) is list and migration_ids
                and all(type(rid) is str and re.fullmatch('[A-Za-z0-9_-]+', rid)
                        and rid != 'format' for rid in migration_ids)
                and len(set(migration_ids)) == len(migration_ids), 'TRUSTED_MIGRATION_IDS')
    else:
        migration_ids = []
    require(not output or 'mutation' in tasks or migration, 'UNPLANNED_MUTATION')
    expected, needed = {}, {}
    def allow(path, raw, required=False):
        require(path not in expected or expected[path] == raw, 'MAPPING_COLLISION')
        expected[path] = raw
        if required:
            needed[path] = raw
    format_path = MP + 'refs/format.json'
    format_raw = canonical({'schema': 'geometry-mutation-record-store/2'})
    prior_format = prior(format_path)
    if migration:
        allow(format_path, format_raw, True)
    if official_members:
        require('mutation' in tasks, 'UNPLANNED_OFFICIAL_MUTATION')
        summary_raw, ledger_raw, records = official_mutation(context, official_members)
        selected = plan.get('mutation_ids')
        require(type(selected) is list and selected and len(set(selected)) == len(selected)
                and all(type(rid) is str and rid in records for rid in selected), 'PLANNED_RERUN_IDS')
        origin_path = MP + 'origins/' + sha(summary_raw) + '.json'
        ledger_path = MP + 'ledgers/' + sha(ledger_raw) + '.json.gz'
        allow(origin_path, summary_raw, True)
        allow(ledger_path, encoded_gzip(ledger_raw), True)
        for rid in selected:
            record = records[rid]
            obj = canonical({'schema': 'geometry-mutation-record-object/1', 'id': rid, 'record': record})
            obj_path = MP + 'objects/' + sha(obj) + '.json'
            allow(obj_path, obj, True)
            ref = canonical({'schema': 'geometry-mutation-record-ref/1', 'id': rid,
                             'object_sha256': sha(obj), 'origin_summary_sha256': sha(summary_raw),
                             'origin_ledger_sha256': sha(ledger_raw)})
            ref_path = MP + 'refs/' + rid + '.json'
            before = prior(ref_path)
            selector_before = before is not None and parsed(before).get('schema') == 'geometry-mutation-record-selector/2'
            if migration or prior_format is not None or selector_before:
                allow(candidate_path(rid, record, ref), ref, True)
                allow(ref_path, canonical({'schema': 'geometry-mutation-record-selector/2', 'id': rid}), True)
            else:
                allow(ref_path, ref, True)
    else:
        require('mutation' not in tasks, 'MISSING_OFFICIAL_MUTATION')

    # Only original v1 refs may become migration candidates. A changed selector
    # must retain those exact original bytes, including original formatting.
    ids = set(migration_ids)
    for path in output:
        relative = path[len(MP):]
        match = re.fullmatch(r'refs/([A-Za-z0-9_-]+)\.json', relative)
        if match and match[1] != 'format':
            ids.add(match[1])
        match = re.fullmatch(r'candidates/([A-Za-z0-9_-]+)/[0-9a-f]{64}/[0-9a-f]{64}\.json', relative)
        if match:
            ids.add(match[1])
    for rid in ids:
        ref_path = MP + 'refs/' + rid + '.json'
        old_raw = prior(ref_path)
        if old_raw is None:
            require(rid not in migration_ids, 'MIGRATION_REFERENCE_REQUIRED')
            continue
        old_ref = parsed(old_raw)
        require(type(old_ref) is dict, 'PRIOR_REFERENCE_OBJECT')
        if old_ref.get('schema') != 'geometry-mutation-record-ref/1':
            require(rid not in migration_ids, 'MIGRATION_REFERENCE_SCHEMA')
            continue
        require(migration and rid in migration_ids, 'LEGACY_REQUIRES_MIGRATION')
        require(set(old_ref) == {'schema', 'id', 'object_sha256', 'origin_summary_sha256',
                                'origin_ledger_sha256'} and old_ref['id'] == rid
                and all(hex_value(old_ref[k]) for k in ('object_sha256', 'origin_summary_sha256',
                                                       'origin_ledger_sha256')), 'PRIOR_REFERENCE')
        obj_raw = prior(MP + 'objects/' + old_ref['object_sha256'] + '.json')
        require(obj_raw is not None and sha(obj_raw) == old_ref['object_sha256'], 'PRIOR_OBJECT')
        obj = parsed(obj_raw)
        require(type(obj) is dict and set(obj) == {'schema', 'id', 'record'}
                and obj['schema'] == 'geometry-mutation-record-object/1' and obj['id'] == rid
                and type(obj['record']) is dict, 'PRIOR_OBJECT_ID')
        allow(candidate_path(rid, obj['record'], old_raw), old_raw, True)
        allow(ref_path, canonical({'schema': 'geometry-mutation-record-selector/2', 'id': rid}), True)

    for path, raw in output.items():
        require(path in expected and raw == expected[path], 'EXACT_MUTATION_MAPPING')
        before = prior(path)
        if before is not None and '/refs/' not in path:
            require(before == raw, 'IMMUTABLE_MUTATION')
        if path == format_path and before is not None:
            require(before == raw, 'IMMUTABLE_FORMAT')
    for path, raw in needed.items():
        require((output[path] if path in output else prior(path)) == raw, 'COMPLETE_MUTATION_CHAIN')
    return {'verified': True, 'files': len(output), 'rewrote_execution': False}


def verify_architecture_outputs(context, plan, official_members, output_files, prior_lookup):
    """Map a complete official architecture-repo-evidence ZIP byte for byte."""
    require(hex_value(context.get('source_head'), 40), 'CONTEXT_HEAD')
    output, prior = file_map(output_files, AP), prior_reader(prior_lookup)
    planned = any(task.get('kind') == 'architecture' for task in plan.get('tasks', []))
    require(not output or planned, 'UNPLANNED_ARCHITECTURE')
    if not official_members:
        require(not output and not planned, 'MISSING_OFFICIAL_ARCHITECTURE')
        return {'verified': True, 'files': 0}
    require(planned and type(official_members) is dict, 'UNPLANNED_OFFICIAL_ARCHITECTURE')
    groups, expected = {}, {}
    for path, raw in official_members.items():
        require(type(path) is str and type(raw) is bytes and len(raw) <= MAX_BYTES, 'ARCHIVE_MEMBER')
        match = re.fullmatch(r'([0-9a-f]{64})/([0-9a-f]{64})/([^/]+)', path)
        require(match is not None and match[3] in RAW_FILES | {'bundle.json'}, 'ARCHIVE_BUNDLE_PATH')
        group = groups.setdefault((match[1], match[2]), {})
        require(match[3] not in group, 'DUPLICATE_BUNDLE_MEMBER')
        group[match[3]] = raw
        expected[AP + path] = raw
    for (key, receipt_sha), files in groups.items():
        require(set(files) == RAW_FILES | {'bundle.json'}, 'COMPLETE_OFFICIAL_BUNDLE')
        receipt_raw = files['product-architecture-receipt.json']
        receipt, bundle = parsed(receipt_raw), parsed(files['bundle.json'])
        require(type(receipt) is dict and type(bundle) is dict
                and receipt.get('schema') == 'geometry-architecture-ci-receipt/1'
                and receipt.get('complete') is True and receipt.get('sourceHead') == context['source_head']
                and sha(receipt_raw) == receipt_sha, 'ARCHITECTURE_EXECUTION_ORIGIN')
        require(bundle.get('schema') == 'geometry-architecture-bundle/1'
                and set(bundle) == {'schema', 'inputKey', 'context', 'origin', 'files'}
                and bundle['inputKey'] == key, 'ARCHITECTURE_ENVELOPE')
        compact = json.dumps(bundle['context'], ensure_ascii=False, sort_keys=True,
                             separators=(',', ':'), allow_nan=False).encode('utf-8')
        require(sha(compact) == key, 'ARCHITECTURE_INPUT_KEY')
        require(bundle['files'] == {name: {'bytes': len(files[name]), 'sha256': sha(files[name])}
                                    for name in RAW_FILES}, 'ARCHITECTURE_RAW_MANIFEST')
        require(bundle['origin'] == {k: receipt[k] for k in ('sourceHead', 'runId', 'runAttempt', 'adoptedMain')},
                'ARCHITECTURE_ORIGINAL_ORIGIN')
        require(all(type(receipt[k]) is str and re.fullmatch('[1-9][0-9]*', receipt[k])
                    for k in ('runId', 'runAttempt')), 'ARCHITECTURE_RUN_ATTEMPT')
    for path, raw in output.items():
        require(path in expected and raw == expected[path], 'EXACT_ARCHITECTURE_MAPPING')
        before = prior(path)
        require(before is None or before == raw, 'IMMUTABLE_ARCHITECTURE')
    for path, raw in expected.items():
        require((output[path] if path in output else prior(path)) == raw, 'COMPLETE_ARCHITECTURE_CHAIN')
    return {'verified': True, 'files': len(output), 'bundles': len(groups), 'rewrote_execution': False}
