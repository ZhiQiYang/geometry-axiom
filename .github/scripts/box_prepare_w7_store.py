import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import shutil
import subprocess
import zipfile

RUN_ID = '46279645067'
ORIGIN = '2296dc69f99bab50b32006d40e749e7ac07967aa'
TARGET = '88370a5716e0a1dbc9da22bb8aa611a35f6b999f'
PREFIX = '.github/evidence/'
base = Path(os.environ['RUNNER_TEMP'])
out = base / 'mutation-stage'
out.mkdir()
repo = os.environ['GITHUB_REPOSITORY']


def gh(endpoint):
    return subprocess.check_output(['gh', 'api', f'repos/{repo}/{endpoint}'])


def result(filename, *args):
    raw = subprocess.check_output(['python3', '-B', *args])
    (out / filename).write_bytes(raw)
    return json.loads(raw)


assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() == TARGET
run = json.loads(gh(f'actions/runs/{RUN_ID}'))
assert run['head_sha'] == ORIGIN and run['conclusion'] == 'success'
items = json.loads(gh(f'actions/runs/{RUN_ID}/artifacts'))['artifacts']
ids = {}


def download(name):
    matches = [item for item in items if item['name'] == name and not item['expired']]
    assert len(matches) == 1
    item = matches[0]
    assert item['workflow_run']['head_sha'] == ORIGIN
    aid = item['id']
    raw = gh(f'actions/artifacts/{aid}/zip')
    assert item['digest'] == 'sha256:' + hashlib.sha256(raw).hexdigest()
    directory = base / name
    directory.mkdir()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            assert not path.is_absolute() and '..' not in path.parts
            assert not stat.S_ISLNK(entry.external_attr >> 16)
        archive.extractall(directory)
    ids[name] = aid
    return str(directory)


original_mutation = download('mutation-complete-evidence')
prepared_arch = Path(download('architecture-repo-evidence'))
adopt = result('adopt.json', '.github/scripts/evidence_records.py', 'adopt',
               '--root', '.', '--artifact-dir', original_mutation)
assert adopt['head'] == TARGET and adopt['origin_head'] == ORIGIN and adopt['strict_exit'] == 0
mutation = result('mutation-check.json', '.github/scripts/evidence_records.py', 'check', '--root', '.')
assert mutation['strict_exit'] == 0 and mutation['counts']['stale'] == 0
for item in prepared_arch.rglob('*'):
    if item.is_file():
        target = Path('.github/evidence/architecture') / item.relative_to(prepared_arch)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert target.read_bytes() == item.read_bytes(), item
        else:
            shutil.copyfile(item, target)
architecture = result('architecture-check.json', '.github/scripts/evidence_architecture.py',
                      'check', '--root', '.')
assert architecture['ok'] is True and any(
    item['sourceHead'] == ORIGIN and item['runId'] == RUN_ID for item in architecture['origins']
)
paths = []
for item in subprocess.check_output(['git','status','--porcelain=v1','-z','-uall']).split(b'\0'):
    if item:
        path = item[3:].decode()
        assert item[:3] in (b' M ', b'?? ') and path.startswith(
            (PREFIX + 'mutations/', PREFIX + 'architecture/')), item
        paths.append(path)
assert paths
with zipfile.ZipFile(out / 'changes.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(paths):
        archive.write(path, path)
(out / 'stage.json').write_text(json.dumps({'head': TARGET, 'origin': ORIGIN, 'source_run': RUN_ID,
                                          'artifacts': ids, 'changed': sorted(paths)}, indent=2) + '\n')
