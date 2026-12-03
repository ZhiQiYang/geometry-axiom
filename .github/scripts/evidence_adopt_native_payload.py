"""在發布端以可信 main 原裁判驗 native 原件；不執行 PR 程式碼。"""
from pathlib import Path
import sys


def verify_native_outputs(core, api, context, native, files, prior_lookup):
    trusted_tests = Path(__file__).resolve().parents[2] / 'tests'
    sys.path.insert(0, str(trusted_tests))
    try:
        original = core.module(trusted_tests / 'native_registry.py', 'l2_native_writer_original')
        from native_shard_receipts import validate_rows
        outputs = {row['path']: row['content'] for row in files}
        expected_paths = set()
        for key, (item, archive, report) in native.items():
            name = item['name']
            suite_path = 'tests/suites.d/' + key + '.json'
            cost_path = 'tests/native-costs.d/' + key + '.json'
            before_raw = prior_lookup(suite_path)
            core.require(before_raw is not None, 'NATIVE_REGISTERED_SOURCE')
            before = core.parse(before_raw)
            core.require(before.get('name') == name, 'NATIVE_SOURCE_NAME')
            pending = before.get('expected') == {'mode': 'pending-ci-census'}
            declaration = before
            if pending:
                count = report['rows'][0]['total']
                expected = {'mode': 'count', 'count': count,
                            'unit': 'test' if before['execution']['kind'] == 'unittest' else 'node test'}
                core.require(type(count) is int and count > 0 and report.get('census_pending') is True
                             and report.get('expected_candidate') == expected, 'NATIVE_OFFICIAL_CENSUS')
                declaration = {**before, 'expected': expected}
                core.require(outputs.get(suite_path) == original.canonical_bytes(declaration),
                             'NATIVE_DECLARATION_EXACT_BYTES')
                expected_paths.add(suite_path)
            else:
                core.require(suite_path not in outputs, 'EXISTING_NATIVE_ASSERTION_IMMUTABLE')
            validate_rows([name], report['rows'], {name: declaration['expected']})
            bound_files = {}
            for path in declaration['files']:
                core.require(isinstance(path, str) and path and not path.startswith('/')
                             and '\\' not in path and all(part not in ('', '.', '..', '.git')
                                                        for part in path.split('/')), 'NATIVE_SOURCE_PATH')
                source = prior_lookup(path)
                core.require(source is not None, 'NATIVE_SOURCE_MISSING', path)
                bound_files[path] = {'bytes': len(source), 'sha256': core.sha(source),
                                     'lf_sha256': core.sha(source.replace(b'\r\n', b'\n'))}
            identity = {field: declaration[field] for field in ('name', 'execution', 'files')}
            binding = {'name': name, 'declaration_sha256': core.sha(original.canonical_bytes(identity)),
                       'files': bound_files}
            core.require(report.get('suite_binding') == binding, 'NATIVE_ACTUAL_HEAD_SOURCE_BINDING')
            core.require(cost_path in outputs, 'NATIVE_COST_OUTPUT_REQUIRED')
            cost = core.parse(outputs[cost_path])
            digest = cost.get('source_sha256', '')
            receipt_path = 'tests/registry-evidence/native/' + digest + '.json'
            core.require(receipt_path in outputs and core.sha(outputs[receipt_path]) == digest,
                         'NATIVE_RECEIPT_OUTPUT_REQUIRED')
            receipt = core.parse(outputs[receipt_path])
            core.require(original._receipt_original(receipt) == report
                         and outputs[receipt_path] == original.canonical_bytes(receipt),
                         'NATIVE_ORIGINAL_RECEIPT_STRUCTURE')
            import base64
            core.require(receipt['member'] == 'report.json'
                         and base64.b64decode(receipt['archive_base64'], validate=True) == archive,
                         'NATIVE_OFFICIAL_ARCHIVE_ONLY')
            endpoints = {
                'run': '/actions/runs/%d/attempts/%d' % (item['run_id'], item['run_attempt']),
                'job': '/actions/jobs/%d' % item['job_id'],
                'artifact': '/actions/artifacts/%d' % item['artifact_id'],
                'checkout': '/git/commits/' + context['source_head'],
            }
            fields = {
                'run': ('id', 'head_sha', 'run_attempt', 'html_url', 'status', 'conclusion', 'path', 'event'),
                'job': ('id', 'run_id', 'run_attempt', 'head_sha', 'html_url', 'status', 'conclusion'),
                'artifact': ('id', 'name', 'workflow_run', 'size_in_bytes', 'digest'),
                'checkout': ('sha', 'parents'),
            }
            for field, endpoint in endpoints.items():
                actual = api.json('GET', endpoint)
                core.require(all(receipt[field].get(key) == actual.get(key) for key in fields[field]),
                             'NATIVE_LIVE_ORIGINAL_IDENTITY', field)
            expected_cost = {'schema': original.COST_SCHEMA, 'name': name, 'kind': 'ci-report',
                             'planning_upper_ms': core.planning_upper(report['rows'][0]['seconds']),
                             'source_sha256': digest}
            core.require(outputs[cost_path] == original.canonical_bytes(expected_cost),
                         'NATIVE_COST_EXACT_DERIVATION')
            old_cost = prior_lookup(cost_path)
            core.require(old_cost is None or core.parse(old_cost).get('kind') == 'ci-report',
                         'HISTORICAL_COST_IMMUTABLE')
            expected_paths.update((cost_path, receipt_path))
        actual_paths = {path for path in outputs if path.startswith(('tests/suites.d/',
                        'tests/native-costs.d/', 'tests/registry-evidence/native/'))}
        core.require(actual_paths == expected_paths, 'NATIVE_EXACT_OUTPUT_SET')
    finally:
        sys.path.pop(0)
    return {'verified': True, 'suites': len(native)}
