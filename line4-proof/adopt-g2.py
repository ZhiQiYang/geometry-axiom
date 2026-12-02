"""Run the repository's original importers on their measured sources in Actions."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

OLD = '70fa1ded1d1111c340afa6ae2348e7015700999e'
CURRENT = '6a0a90e10b176a97ffec7817437cc3f639304c1f'
ROOT = Path.cwd()
OUT = Path(os.environ['RUNNER_TEMP']) / 'g2-adopted'
OUT.mkdir(exist_ok=True)
REPO = 'repos/ZhiQiYang/geometry-axiom'

def api(endpoint):
    return subprocess.check_output(['gh', 'api', REPO + endpoint])

def metadata(run_id, sha, artifact_name):
    jobs = json.loads(api(f'/actions/runs/{run_id}/jobs'))['jobs']
    artifacts = json.loads(api(f'/actions/runs/{run_id}/artifacts'))['artifacts']
    job_name = 'measure' if artifact_name.startswith('canvas-section-') else 'Measure one native suite'
    job, = [item for item in jobs if item['name'] == job_name]
    for item in jobs:
        if item['id'] != job['id']:
            assert item['name'] == 'r16-withdrawals' and item['conclusion'] == 'skipped', item['name']
    artifact, = artifacts
    if job['head_sha'] != sha or job['conclusion'] != 'success':
        raise ValueError(f'Wrong measurement job for {artifact_name}: {job["id"]}')
    if artifact['name'] != artifact_name or artifact['expired']:
        raise ValueError(f'Wrong original artifact for {artifact_name}')
    return job['id'], artifact['id']

def checkout(sha):
    subprocess.run(['git', 'switch', '--detach', sha], check=True)
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD']).decode().strip() == sha

checkout(OLD)
sys.path.insert(0, str(ROOT / 'tests'))
from native_registry import import_ci_cost

for name, run in [('node:g2_cutting_reopen', 46915081743), ('node:g2_w1_followup', 46915131641),
                  ('py:test_g2_existing_host_timber', 46915145763)]:
    job, aid = metadata(run, OLD, 'native-suite-measurement')
    archive = api(f'/actions/artifacts/{aid}/zip')
    report = json.loads(zipfile.ZipFile(io.BytesIO(archive)).read('report.json'))
    row, = report['rows']
    assert row['name'] == name and report['commit_sha'] == OLD
    ceiling = math.ceil(row['seconds'] * 1.5 + 1) * 1000
    def originals(endpoint):
        return archive if endpoint == f'/actions/artifacts/{aid}/zip' else api(endpoint)
    outputs = import_ci_cost(ROOT, OUT, name=name, run_id=run, job_id=job, artifact_id=aid,
                             member='report.json', planning_upper_ms=ceiling, fetch=originals)
    print(name, 'assertions', row['total'], 'measured', row['seconds'], 'planning ms', ceiling, outputs, flush=True)

def canvas(section, run, sha, pending):
    _, aid = metadata(run, sha, f'canvas-section-{section}')
    raw = api(f'/actions/artifacts/{aid}/zip')
    artifact = OUT.parent / f'{section}-{aid}.zip'
    artifact.write_bytes(raw)
    cmd = ['node','geometry-web/canvas_registry.js','import-cost','--id',section,
           '--artifact',str(artifact),'--artifact-id',str(aid)]
    result = subprocess.run(cmd, text=True, capture_output=True)
    print(' '.join(cmd), result.returncode, result.stdout, result.stderr, flush=True)
    if result.returncode:
        if not pending or result.stderr.strip() != 'R386_CANVAS_COST_RECEIPT_REQUIRED: ' + pending:
            raise RuntimeError(f'{section} importer refused source')
    directory = f'geometry-web/canvas-registry/costs/{section}/{aid}'
    receipt = json.loads((ROOT / directory / 'receipt.json').read_bytes())
    assert receipt['measured']['headSha'] == sha and int(receipt['measured']['runId']) == run
    assert receipt['artifact']['sha256'] == hashlib.sha256(raw).hexdigest()
    assert (ROOT / directory / 'artifact.zip').read_bytes() == raw
    for rel in [directory + '/receipt.json', directory + '/artifact.zip', f'geometry-web/cdp_sections.d/{section}.json']:
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest)
    print(section, receipt['measured'], flush=True)

# The historical single-section importer writes its checked row, then performs a
# strict whole-registry load. Only an explicitly named, still-pending sibling is expected.
canvas('P5121', 46915155558, OLD, 'P5341')
checkout(CURRENT)
canvas('P5341', 46922376677, CURRENT, 'P5344')
canvas('P5344', 46922392298, CURRENT, None)
subprocess.run(['node','geometry-web/canvas_registry.js','check','--verify-ci','--trusted-ref',OLD], check=True)
assert len([f for f in OUT.rglob('*') if f.is_file()]) == 18
