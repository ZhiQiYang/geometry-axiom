import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import zipfile

BRANCH = 'codex/stage1-registry-archive-candidate-20261201'
ATTEMPT = 1
EXPECTED_JOBS = {'mutation (core-1)', 'Verify complete mutation evidence', 'mutation (bridge-3)', 'mutation (core-2)', 'mutation (core-4)', 'mutation (bridge-2)', 'Verify merged architecture with original commands', 'plan', 'mutation (bridge-1)', 'mutation (core-3)'}
target = Path(os.environ['RUNNER_TEMP']) / 'stage-one-adoption'
target.mkdir()
repo = os.environ['GITHUB_REPOSITORY']

def retrieve(run_id, artifact_name, expected_head, require_run_success):
    endpoint = f'repos/{repo}/actions/runs/{run_id}'
    meta = json.loads(subprocess.check_output(['gh','api',endpoint]))
    assert meta['head_sha'] == expected_head, (expected_head, meta['head_sha'])
    assert meta['status'] == 'completed' and meta['conclusion'] == 'success', meta['conclusion']
    assert meta['head_branch'] == BRANCH and meta['run_attempt'] == ATTEMPT
    assert meta['path'] == '.github/workflows/mutation-evidence.yml' and meta['event'] == 'workflow_dispatch'
    jobs = json.loads(subprocess.check_output(['gh','api',endpoint+f'/attempts/{ATTEMPT}/jobs?per_page=100']))
    assert jobs['total_count'] == len(jobs['jobs']) and all(j['conclusion'] == 'success' for j in jobs['jobs'])
    assert {j['name'] for j in jobs['jobs']} == EXPECTED_JOBS, [j['name'] for j in jobs['jobs']]

    choices = json.loads(subprocess.check_output(['gh','api',endpoint+'/artifacts?per_page=100']))['artifacts']
    matches = [row for row in choices if row['name'] == artifact_name and not row['expired']]
    assert len(matches) == 1, (artifact_name, matches)
    artifact, = matches
    assert artifact['workflow_run']['id'] == int(run_id) and artifact['workflow_run']['head_sha'] == expected_head
    assert artifact['created_at'] >= min(j['started_at'] for j in jobs['jobs'])
    assert artifact['created_at'] <= max(j['completed_at'] for j in jobs['jobs'])
    blob = subprocess.check_output(['gh','api',f'repos/{repo}/actions/artifacts/{artifact["id"]}/zip'])
    assert 'sha256:'+hashlib.sha256(blob).hexdigest() == artifact['digest'], artifact['id']
    dest = target / artifact_name
    dest.mkdir()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        seen = set()
        for row in z.infolist():
            name = PurePosixPath(row.filename)
            assert not name.is_absolute() and '..' not in name.parts and '\\' not in row.filename
            assert stat.S_IFMT(row.external_attr >> 16) != stat.S_IFLNK
            if row.is_dir():
                continue
            assert name not in seen
            seen.add(name)
            path = dest.joinpath(*name.parts)
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(z.read(row))
    print(json.dumps({'run':run_id,'id':artifact['id'],'digest':artifact['digest'],'execution_head':expected_head,'name':artifact_name}),flush=True)
    return dest

mode, mut_run, mut_head, arch_run, arch_head, arch_name = sys.argv[1:]
arch = retrieve(arch_run, arch_name, arch_head, arch_name != 'architecture-repo-evidence' or mut_run != arch_run)
subprocess.run(['git','diff','--exit-code','HEAD'],check=True)
if arch_name == 'architecture-repo-evidence':
    raw = retrieve(arch_run, 'pr357-architecture-refresh', arch_head, True)
    source_checkout = target / 'original-architecture-execution'
    regenerated = target / 'regenerated-architecture-package'
    subprocess.run(['git', 'worktree', 'add', '--detach', str(source_checkout), arch_head], check=True)
    subprocess.run(['python3', '-B', '.github/scripts/evidence_architecture.py', 'import',
                    '--root', str(source_checkout), '--artifact', str(raw), '--store', str(regenerated)],
                   cwd=source_checkout, check=True)
    original = {path.relative_to(arch):path.read_bytes() for path in arch.rglob('*') if path.is_file()}
    reimport = {path.relative_to(regenerated):path.read_bytes() for path in regenerated.rglob('*') if path.is_file()}
    assert original == reimport
    store = Path('.github/evidence/architecture')
    for path in (sorted(arch.rglob('*')) if False else []):
        if not path.is_file():
            continue
        relative = path.relative_to(arch)
        assert len(relative.parts) == 3, relative
        converted = store / relative
        if converted.exists():
            assert converted.read_bytes() == path.read_bytes(), str(converted)
        else:
            converted.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,converted)
else:
    assert arch_head == subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    subprocess.run(['python3','-B','.github/scripts/evidence_architecture.py','import','--root','.','--artifact',str(arch)],check=True)
subprocess.run(['python3','-B','.github/scripts/evidence_architecture.py','check','--root','.'],check=True)
if mode == 'both':
    mut = retrieve(mut_run,'mutation-complete-evidence',mut_head,True)
    received = json.loads(subprocess.check_output(['python3','-B','.github/scripts/evidence_records.py','adopt','--root','.','--artifact-dir',str(mut)]))
    print(json.dumps(received, sort_keys=True), flush=True)
    assert set(received['updated']) == {'M108', 'M141', 'R09A_N10_REPLACEMENT_EPOCH', 'M145', 'R09A_N05_PARAMETER_DELETE', 'M143', 'PF6_PARTIAL_SUCCESS_WRITES', 'R09A_N11_DERIVED_COVERAGE', 'M121', 'R09A_N08_LINE_NOOP_RECEIPT', 'R09A_N14_CONTINUED_MARKS', 'M70', 'M147', 'M118', 'M105', 'PF6_OWNER_FRAMING_TEMPLATE_REJECTS_ENGINEERING_CONFIRM', 'M120', 'M102', 'M67', 'R09A_N07_BATCH_SETTLEMENT', 'R09A_N06_FIELD_DELETE', 'M79', 'M83', 'M114', 'R09A_N02_EXPLICIT_DELETE', 'PF6_OMIT_DEPENDENT_REVALIDATION', 'M78', 'M115', 'R09A_N13_CHANGED_INCLUDES_MARKS', 'M61', 'R09A_N09_DRAG_NOOP_RECEIPT', 'R09A_N01_ZERO_ID_REOPEN', 'M113', 'M117', 'M111', 'M110', 'M116', 'PF6_OWNER_LOAD_COUNTER_CAPACITY', 'M80', 'PF6_UNSELECTED_CREATES', 'M81', 'M85', 'PF6_OWNER_FRAMING_TEMPLATE_REJECTS_LINE_CANCEL', 'M144', 'M146', 'M149', 'M69', 'PF6_OWNER_SHARED_LOAD_TOKEN', 'M82', 'M103', 'M65', 'M151', 'M106', 'M109', 'PF6_OWNER_LOAD_CAPACITY_RETAINS_CANDIDATE', 'M64', 'PF6_OWNER_PREVIEW_COUNTER_CAPACITY', 'R09A_N12_DERIVED_DELETE', 'M140', 'R09A_N17_DEFINITION_IMPORT_SERIAL_COMMIT', 'M84', 'M112', 'R09A_N04_PREVIEW_DELETIONS', 'M100', 'M142', 'M68', 'M66', 'M104', 'M99', 'M107', 'M150', 'M63', 'M62', 'M101', 'M148', 'R09A_N03_COUNT_REBIRTH', 'M119', 'PF6_OWNER_PF6_REJECTS_ENGINEERING_CONFIRM'} and received['strict_exit'] == 0

subprocess.run(['python3','-B','.github/scripts/evidence_records.py','check','--root','.'],check=True)
subprocess.run(['python3','-B','.github/scripts/evidence_records.py','materialize','--root','.'],check=True)
subprocess.run(['python3','-B','tests/mutate.py','--check'],check=True)
subprocess.run(['git','add','.github/evidence'],check=True)
paths=subprocess.check_output(['git','diff','--cached','--name-only','-z']).split(b'\0')
assert all(path.startswith(b'.github/evidence/mutations/') for path in paths if path), paths
