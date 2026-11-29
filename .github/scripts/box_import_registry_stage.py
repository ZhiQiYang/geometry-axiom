import hashlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

def gh(endpoint):
    return subprocess.check_output(['gh', 'api', 'repos/' + os.environ['GITHUB_REPOSITORY'] + '/' + endpoint])

def metadata(endpoint):
    return json.loads(gh(endpoint))

head = os.environ['SOURCE_HEAD']
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() == head
out = Path(os.environ['RUNNER_TEMP']) / 'registry-stage'
out.mkdir()
source_runs = []

def artifact(run_id, name):
    run = metadata(f'actions/runs/{run_id}')
    assert run['head_sha'] == head and run['conclusion'] == 'success', (run_id, run['head_sha'], run['conclusion'])
    matches = [item for item in metadata(f'actions/runs/{run_id}/artifacts')['artifacts'] if item['name'] == name and not item['expired']]
    assert len(matches) == 1, (run_id, name)
    item = matches[0]
    raw = gh(f'actions/artifacts/{item["id"]}/zip')
    assert item['digest'] == 'sha256:' + hashlib.sha256(raw).hexdigest(), item['id']
    assert item['workflow_run']['head_sha'] == head, item['id']
    return item['id'], raw

for run_id in os.environ['NATIVE_RUNS'].split():
    aid, raw = artifact(run_id, 'native-suite-measurement')
    jobs = [job for job in metadata(f'actions/runs/{run_id}/jobs')['jobs']
            if job['name'] == 'Measure one native suite' and job['conclusion'] == 'success']
    assert len(jobs) == 1, run_id
    with zipfile.ZipFile(io.BytesIO(raw)) as zip_file:
        report = json.loads(zip_file.read('report.json'))
    assert report['commit_sha'] == head and report['exit_code'] == 0 and report['acceptance'] is False
    assert len(report['selected']) == len(report['rows']) == 1
    suite = report['selected'][0]
    row = report['rows'][0]
    assert row['name'] == suite and row['process_exit_code'] == 0 and row['failed'] == row['skipped'] == 0
    old_cost = Path('tests/native-costs.d') / (suite.replace(':', '__') + '.json')
    margin = json.loads(old_cost.read_bytes())['planning_upper_ms'] if old_cost.is_file() else max(5000, math.ceil(2 * row['seconds'] + 1) * 1000)
    if suite == 'node:derived_host_presentation':
        margin = max(margin, 30000)  # adopted judge also validates the complete receipt set
    assert row['seconds'] * 1000 < margin < 1200000
    staging = Path(tempfile.mkdtemp(dir=os.environ['RUNNER_TEMP']))
    subprocess.run(['python3', '-B', 'tests/native_registry.py', '--import-suite', suite,
        '--run-id', run_id, '--job-id', str(jobs[0]['id']), '--artifact-id', str(aid),
        '--member', 'report.json', '--planning-upper-ms', str(margin), '--out', str(staging)], check=True)
    for path in staging.rglob('*'):
        if path.is_file():
            target = path.relative_to(staging)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    source_runs.append({'suite': suite, 'run': int(run_id), 'artifact': aid, 'count': row['total'], 'cost_ms': margin})

canvas_pairs = [pair.split(':') for pair in os.environ['CANVAS_RUNS'].split()]
for index, (section, run_id) in enumerate(canvas_pairs):
    aid, raw = artifact(run_id, f'canvas-section-{section}')
    path = Path(os.environ['RUNNER_TEMP']) / f'{section}.zip'
    path.write_bytes(raw)
    result = subprocess.run(['node', 'geometry-web/canvas_registry.js', 'import-cost',
        '--id', section, '--artifact-id', str(aid), '--artifact', str(path)],
        text=True, capture_output=True, check=False)
    print(result.stdout, end='')
    print(result.stderr, end='')
    fragment = json.loads((Path('geometry-web/cdp_sections.d') / f'{section}.json').read_bytes())
    receipt = Path(fragment['cost']['receipt'])
    target = Path('geometry-web/canvas-registry/costs') / section / str(aid)
    assert receipt == target / 'receipt.json'
    assert fragment['provenance']['kind'] == 'ci-capture' and fragment['assertions'] > 0
    receipt_bytes = receipt.read_bytes()
    assert hashlib.sha256(receipt_bytes).hexdigest() == fragment['cost']['sha256']
    assert (target / 'artifact.zip').read_bytes() == raw
    assert json.loads(receipt_bytes)['artifact']['id'] == aid
    if result.returncode:
        # import-cost writes the verified section before running the entire
        # registry. Only the remaining measured candidates may be pending here.
        remaining = {f'R386_CANVAS_COST_RECEIPT_REQUIRED: {pending}'
                     for pending, _ in canvas_pairs[index + 1:]}
        assert result.returncode == 1 and result.stderr.strip() in remaining, result.stderr
    source_runs.append({'section': section, 'run': int(run_id), 'artifact': aid, 'count': fragment['assertions']})

changed = []
for item in subprocess.check_output(['git', 'status', '--porcelain=v1', '-z', '-uall']).split(b'\0'):
    if not item:
        continue
    path = item[3:].decode()
    assert item[:3] in (b' M ', b'?? ') and path.startswith(
        ('tests/suites.d/', 'tests/native-costs.d/', 'tests/registry-evidence/native/',
         'geometry-web/cdp_sections.d/', 'geometry-web/canvas-registry/costs/')), item
    changed.append(path)
assert changed
with zipfile.ZipFile(out / 'changes.zip', 'w', compression=zipfile.ZIP_DEFLATED) as bundle:
    for path in sorted(changed):
        bundle.write(path, path)
(out / 'source-runs.json').write_text(json.dumps({'source_sha': head, 'changed': sorted(changed), 'measurements': source_runs}, indent=2) + '\n')
