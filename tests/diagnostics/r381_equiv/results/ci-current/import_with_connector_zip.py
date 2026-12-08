#!/usr/bin/env python3
"""Use the original importer; replace only the authenticated ZIP transport."""
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback
import zipfile

sys.dont_write_bytecode = True
ROOT = Path('/tmp/geometry381-equiv-repo')
EVIDENCE = Path('/home/agent/r381-equiv-evidence/ci-native-current')
STAGE = Path('/home/agent/r381-equiv-evidence/ci-import-stage-current')
ARCHIVE = EVIDENCE / 'native-suite-measurement-48034518962.zip'
EXPECTED_DIGEST = 'dd25aaf4fc14a19cf8f36d2d77d232ce7dfb383e21891dbbe26171990e714756'
RUN_ID, JOB_ID, ARTIFACT_ID = 48034518962, 147367752021, 16155568265
HEAD = '41e0a8e4de2f817e3e93a218c7fd9432a17fd4ab'
sys.path.insert(0, str(ROOT / 'tests'))
import native_registry as registry


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    if STAGE.exists():
        raise RuntimeError('Import stage must not already exist')
    raw_zip = ARCHIVE.read_bytes()
    if digest(raw_zip) != EXPECTED_DIGEST:
        raise RuntimeError('Downloaded archive differs from the expected official digest')
    with zipfile.ZipFile(ARCHIVE) as bundle:
        report = json.loads(bundle.read('report.json'))
    if report['commit_sha'] != HEAD or report['selected'] != ['py:test_geo381_key_exact']:
        raise RuntimeError('Unexpected original measurement identity')
    seconds = report['rows'][0]['seconds']
    upper = math.ceil(seconds + 30) * 1000
    if not seconds * 1000 < upper < 1200000:
        raise RuntimeError('Planning upper bound is outside original importer limits')
    api_names = {
        f'/actions/jobs/{JOB_ID}': 'job.json',
        f'/actions/artifacts/{ARTIFACT_ID}': 'artifact.json',
        f'/actions/runs/{RUN_ID}/attempts/{report["ci_run_attempt"]}': 'run.json',
        f'/git/commits/{HEAD}': 'checkout.json',
    }
    zip_endpoint = f'/actions/artifacts/{ARTIFACT_ID}/zip'
    api_dir = EVIDENCE / 'official-api-originals'
    api_dir.mkdir()
    log = {
        'schema': 'r381-native-import-transport/1',
        'success': False,
        'run_id': RUN_ID, 'job_id': JOB_ID, 'artifact_id': ARTIFACT_ID,
        'measurement_head': HEAD,
        'transport_precondition': {'previous_direct_cli_run_id': 48030274002,
                                   'previous_direct_cli_exit_code': 1,
                                   'previous_failure': 'HTTP 401 at artifact ZIP endpoint',
                                   'direct_cli_retried_for_current_run': False,
                                   'zip_only_callback_authorized_for_current_run': True},
        'archive': {'path': ARCHIVE.name, 'bytes': len(raw_zip), 'sha256': digest(raw_zip),
                    'transport': 'GitHub connector download_workflow_artifact; returned file reference fetched with urllib',
                    'official_digest_verified': False},
        'planning': {'measured_seconds': seconds, 'margin_policy': 'ceil(measured_seconds + 30) * 1000',
                     'planning_upper_ms': upper},
        'api_calls': [],
        'importer': 'unmodified tests/native_registry.py::import_ci_cost, with ZIP-only transport callback',
        'importer_sha256': digest((ROOT / 'tests/native_registry.py').read_bytes()),
        'stage': str(STAGE),
        'measurement_is_full_product_acceptance': False,
    }
    originals = {}

    def fetch(endpoint):
        if endpoint == zip_endpoint:
            artifact = json.loads(originals[f'/actions/artifacts/{ARTIFACT_ID}'])
            if artifact.get('digest') != 'sha256:' + digest(raw_zip):
                raise RuntimeError('Connector ZIP does not match the official artifact API digest')
            log['archive']['official_digest_verified'] = True
            log['api_calls'].append({'endpoint': endpoint, 'transport': 'verified original connector ZIP',
                                     'bytes': len(raw_zip), 'sha256': digest(raw_zip)})
            return raw_zip
        if endpoint not in api_names:
            raise RuntimeError('Unexpected importer API endpoint: ' + endpoint)
        raw = registry._github_bytes(endpoint)
        originals[endpoint] = raw
        path = api_dir / api_names[endpoint]
        with path.open('xb') as handle:
            handle.write(raw)
        log['api_calls'].append({'endpoint': endpoint, 'transport': 'original native_registry._github_bytes',
                                 'path': str(path.relative_to(EVIDENCE)), 'bytes': len(raw), 'sha256': digest(raw)})
        return raw

    try:
        result = registry.import_ci_cost(
            ROOT, STAGE, name='py:test_geo381_key_exact', run_id=RUN_ID, job_id=JOB_ID,
            artifact_id=ARTIFACT_ID, member='report.json', planning_upper_ms=upper, fetch=fetch)
        log['generated_files'] = result
        log['success'] = True
        print(json.dumps({'success': True, 'planning_upper_ms': upper, 'files': result}, indent=2))
    except BaseException as error:
        log['error'] = type(error).__name__ + ': ' + str(error)
        traceback.print_exc()
    finally:
        (EVIDENCE / 'transport.json').write_text(json.dumps(log, indent=2) + '\n')
    return 0 if log['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
