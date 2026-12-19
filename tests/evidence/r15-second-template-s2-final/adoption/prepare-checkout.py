from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess

SOURCE = Path('/tmp/r15-second-template-s2-20261209')
TARGET = Path('/home/agent/r15-evidence-adoption-20261209')
LOGS = Path('/home/agent/r15-evidence-adoption-logs')
HEAD = '499d0c6af98f4998a04889106cf4bcef1d8a18fd'
EXECUTION = '725ba1c7621fae67cf10c535ff1550dba11ad5fa'
EXCLUDED = ('evidence/', 'tests/evidence/', 'geometry-guide/witness/')
LOGS.mkdir(parents=True, exist_ok=True)
commands = []


def git(root, *args):
    command = ['git', '-c', 'core.hooksPath=/dev/null',
               '-c', 'core.autocrlf=false', *args]
    result = subprocess.run(command, cwd=root, capture_output=True, timeout=180)
    commands.append({'cwd': str(root), 'command': command,
                     'returncode': result.returncode,
                     'stderr': result.stderr.decode('utf-8', 'replace')})
    (LOGS / 'prepare-commands.json').write_text(json.dumps(commands, indent=2) + '\n')
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', 'replace'))
    return result.stdout


assert not TARGET.exists(), 'Refuse replacing an existing checkout'
assert git(SOURCE, 'rev-parse', 'HEAD').decode().strip() == HEAD
assert git(SOURCE, 'status', '--porcelain') == b''
assert SOURCE.stat().st_dev != TARGET.parent.stat().st_dev
assert shutil.disk_usage(TARGET.parent).free > 1_500_000_000
expected = {}
for item in git(SOURCE, 'ls-tree', '-r', '-z', '-l', HEAD).split(b'\0'):
    if not item:
        continue
    metadata, raw_path = item.split(b'\t', 1)
    mode, kind, oid, size = metadata.decode().split()
    path = raw_path.decode('utf-8')
    if kind == 'blob' and not path.startswith(EXCLUDED):
        expected[path] = {'mode': mode, 'oid': oid, 'bytes': int(size)}
(LOGS / 'expected-tree.json').write_text(json.dumps(expected, indent=2, ensure_ascii=False) + '\n')
TARGET.mkdir()
git(TARGET, 'init', '--quiet')
git(TARGET, 'config', 'core.autocrlf', 'false')
git(TARGET, 'config', 'core.sparseCheckout', 'true')
git(TARGET, 'config', 'core.sparseCheckoutCone', 'false')
git(TARGET, 'config', 'advice.detachedHead', 'false')
(TARGET / '.git/objects/info/alternates').write_text(str(SOURCE / '.git/objects') + '\n')
(TARGET / '.git/info/sparse-checkout').write_text('/*\n' + ''.join('!/' + x + '\n' for x in EXCLUDED))
print('Checking out exact F with both complete historical stores', flush=True)
git(TARGET, 'checkout', '--detach', HEAD)
assert git(TARGET, 'rev-parse', 'HEAD').decode().strip() == HEAD
assert git(TARGET, 'status', '--porcelain') == b''
counts = {prefix: {'files': 0, 'bytes': 0}
          for prefix in ('.github/evidence/mutations/', '.github/evidence/architecture/')}
for path, entry in expected.items():
    full = TARGET / path
    if entry['mode'] == '120000':
        raw = os.readlink(full).encode('utf-8')
    else:
        assert full.is_file() and not full.is_symlink(), path
        raw = full.read_bytes()
    assert len(raw) == entry['bytes'], path + ': size mismatch'
    oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    assert oid == entry['oid'], path + ': Git blob mismatch'
    for prefix in counts:
        if path.startswith(prefix):
            counts[prefix]['files'] += 1
            counts[prefix]['bytes'] += len(raw)
assert all(not (TARGET / path).exists() for path in EXCLUDED)
assert git(SOURCE, 'rev-parse', 'HEAD').decode().strip() == HEAD
assert git(SOURCE, 'status', '--porcelain') == b''
result = {'target': str(TARGET), 'head': HEAD, 'execution_head': EXECUTION,
          'expected_materialized_files': len(expected),
          'all_materialized_files_match_git_blob': True,
          'complete_stores': counts, 'excluded': list(EXCLUDED),
          'original_checkout_unchanged': True,
          'alternates': str(SOURCE / '.git/objects'),
          'free_bytes': shutil.disk_usage(TARGET).free}
(LOGS / 'prepared-checkout.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2), flush=True)
