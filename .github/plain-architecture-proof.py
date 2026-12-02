from pathlib import Path
import hashlib
import json
import shutil
import os
import subprocess


def run(*args):
    return subprocess.check_output(args, text=True).strip()


source = Path.cwd()
temp = Path(os.environ['RUNNER_TEMP'])
incoming = temp / 'plain-architecture'
out = temp / 'plain-architecture-proof'
out.mkdir()
manifest = json.loads((temp / 'plain-ae-index.json').read_text())
assert run('git', 'rev-parse', 'HEAD') == manifest['head']
assert not run('git', 'status', '--porcelain')
files = {f.relative_to(incoming).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in incoming.rglob('*') if f.is_file()}
assert files == manifest['files']


def check(name, *extra):
    args = ['python3', '-B', '.github/scripts/evidence_architecture.py', 'check', '--root', '.', *extra]
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (out / name).write_bytes(result.stdout)
    print(result.stdout.decode(), flush=True)
    result.check_returncode()
    assert json.loads(result.stdout)['inputKey'] == manifest['inputKey']


check('original.json', '--store', str(incoming))
for name in files:
    original = incoming / name
    dest = source / '.github/evidence/architecture' / name
    if dest.exists():
        assert dest.read_bytes() == original.read_bytes()
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, dest)
check('adopted.json')
run('git', 'add', '--', '.github/evidence/architecture')
added = subprocess.check_output(['git', 'diff', '--cached', '--name-status', '-z']).decode().rstrip('\x00').split('\x00')
assert added and all(status == 'A' for status in added[::2])
assert set(added[1::2]) == {'.github/evidence/architecture/' + n for n in files}
manifest['tree'] = run('git', 'write-tree')
(out / 'verified.json').write_text(json.dumps(manifest, sort_keys=True, indent=2) + '\n')
print('verified execution head', manifest['head'], 'raw source', manifest['run'], 'tree', manifest['tree'], len(files), 'new files')
