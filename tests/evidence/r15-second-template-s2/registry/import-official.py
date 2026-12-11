"""Transport the unmodified, authenticated CI bytes to the original importer."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path('/tmp/r15-second-template-s2-20261209')
BASE = Path('/tmp/r15-research/ci')
sys.path.insert(0, str(ROOT / 'tests'))
import native_registry


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


results = []
for kind, name, run_id, job_id, artifact_id, upper in (
        ('direction', 'py:test_r15_second_template_direction',
         48031438572, 147357171507, 16154383668, 10000),
        ('native', 'py:test_r15_suspended_ceiling_native',
         48031570251, 147357639196, 16155345959, 5000)):
    source = BASE / kind
    originals = {key: (source / (key + '.json')).read_bytes()
                 for key in ('run', 'job', 'artifact', 'checkout')}
    run = json.loads(originals['run'])
    checkout = json.loads(originals['checkout'])
    endpoints = {
        '/actions/runs/%d/attempts/%d' % (run_id, run['run_attempt']): originals['run'],
        '/actions/jobs/%d' % job_id: originals['job'],
        '/actions/artifacts/%d' % artifact_id: originals['artifact'],
        '/git/commits/' + checkout['sha']: originals['checkout'],
        '/actions/artifacts/%d/zip' % artifact_id: (source / 'artifact.zip').read_bytes(),
    }
    for record in json.loads((source / 'api-retrieval.json').read_text()):
        raw = originals[record['name']]
        assert sha(raw) == record['sha256'] and len(raw) == record['bytes']
    requests = []

    def fetch(endpoint):
        raw = endpoints[endpoint]
        requests.append({'endpoint': endpoint, 'bytes': len(raw), 'sha256': sha(raw)})
        return raw

    stage = source / 'import-stage'
    assert not stage.exists(), 'Original importer stage must be new and empty'
    files = native_registry.import_ci_cost(
        ROOT, stage, name=name, run_id=run_id, job_id=job_id,
        artifact_id=artifact_id, member='report.json',
        planning_upper_ms=upper, fetch=fetch)
    result = {'suite': name, 'run_id': run_id, 'job_id': job_id,
              'artifact_id': artifact_id, 'member': 'report.json',
              'planning_upper_ms': upper,
              'planning_upper_is_measured_duration': False,
              'api_retrieval': str(source / 'api-retrieval.json'),
              'importer_source_sha256': sha((ROOT / 'tests/native_registry.py').read_bytes()),
              'importer': 'native_registry.import_ci_cost',
              'transport': 'exact pre-fetched official API JSON and original artifact ZIP bytes',
              'requests': requests, 'stage': str(stage), 'files': files}
    (source / 'import-result.json').write_text(json.dumps(result, indent=2) + '\n')
    results.append(result)
print(json.dumps(results, indent=2))
