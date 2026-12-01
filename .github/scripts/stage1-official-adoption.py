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

target = Path(os.environ['RUNNER_TEMP']) / 'stage-one-adoption'
target.mkdir()
repo = os.environ['GITHUB_REPOSITORY']

def retrieve(run_id, artifact_name, expected_head, require_run_success):
    endpoint = f'repos/{repo}/actions/runs/{run_id}'
    meta = json.loads(subprocess.check_output(['gh','api',endpoint]))
    assert meta['head_sha'] == expected_head, (expected_head, meta['head_sha'])
    if require_run_success:
        assert meta['status'] == 'completed' and meta['conclusion'] == 'success', meta['conclusion']
    choices = json.loads(subprocess.check_output(['gh','api',endpoint+'/artifacts?per_page=100']))['artifacts']
    matches = [row for row in choices if row['name'] == artifact_name and not row['expired']]
    assert len(matches) == 1, (artifact_name, matches)
    artifact, = matches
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
    for path in sorted(arch.rglob('*')):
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
    subprocess.run(['python3','-B','.github/scripts/evidence_records.py','adopt','--root','.','--artifact-dir',str(mut)],check=True)
subprocess.run(['python3','-B','.github/scripts/evidence_records.py','check','--root','.'],check=True)
subprocess.run(['python3','-B','.github/scripts/evidence_records.py','materialize','--root','.'],check=True)
subprocess.run(['python3','-B','tests/mutate.py','--check'],check=True)
subprocess.run(['git','add','.github/evidence'],check=True)
paths=subprocess.check_output(['git','diff','--cached','--name-only','-z']).split(b'\0')
assert len(paths)>1 and all(path.startswith(b'.github/evidence/') for path in paths if path), paths
