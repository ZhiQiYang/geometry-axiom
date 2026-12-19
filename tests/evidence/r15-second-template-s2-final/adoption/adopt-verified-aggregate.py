"""Run the unchanged repository adoption/check commands on the authenticated CI aggregate."""
from pathlib import Path
import hashlib
import json
import subprocess
import time

ROOT = Path('/home/agent/r15-evidence-adoption-20261209')
LOGS = Path('/home/agent/r15-evidence-adoption-logs')
ARTIFACT = LOGS / 'aggregate/unpacked'
HEAD = '499d0c6af98f4998a04889106cf4bcef1d8a18fd'
ORIGIN = '725ba1c7621fae67cf10c535ff1550dba11ad5fa'
STORE = '.github/evidence/mutations/'
SEED = 'tests/mutants_results.json'
results = []


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def command(label, args):
    print('Starting ' + label, flush=True)
    start = time.time()
    with (LOGS / (label + '.stdout')).open('wb') as out, (LOGS / (label + '.stderr')).open('wb') as err:
        result = subprocess.run(args, cwd=ROOT, stdout=out, stderr=err, timeout=600)
    record = {'label': label, 'command': args, 'cwd': str(ROOT),
              'returncode': result.returncode, 'elapsed_seconds': time.time() - start,
              'stdout_sha256': sha((LOGS / (label + '.stdout')).read_bytes()),
              'stderr_sha256': sha((LOGS / (label + '.stderr')).read_bytes())}
    results.append(record)
    (LOGS / 'adoption-command-results.json').write_text(json.dumps(results, indent=2) + '\n')
    print(json.dumps(record), flush=True)
    assert result.returncode == 0, label + ': original command refused; inspect raw logs'
    return record


assert git('rev-parse', 'HEAD').decode().strip() == HEAD
assert git('status', '--porcelain') == b'', 'Independent checkout must start clean'
assert json.loads((LOGS / 'aggregate/download-verification.json').read_text())['zip_digest_matches']
validated = json.loads((LOGS / 'aggregate/summary-validation.json').read_text())
assert validated['source_run_artifact_job_match'] and validated['source_head'] == ORIGIN
assert validated['run_id'] == 48034578420 and validated['full_table_strict_exit'] == 0
identity = json.loads((LOGS / 'source-identity.json').read_text())
assert identity['head'] == HEAD and identity['execution_head'] == ORIGIN
assert identity['architecture_inputs_identical_E_F'] and identity['mutation_inputs_identical_E_F']
expected = json.loads((LOGS / 'expected-tree.json').read_text())
old_store = {p: value for p, value in expected.items() if p.startswith(STORE)}
seed = git('show', HEAD + ':' + SEED)
assert (ROOT / SEED).read_bytes() == seed
seed_sha = sha(seed)
try:
    command('adopt', ['python3', '-B', '.github/scripts/evidence_records.py',
                      'adopt', '--root', '.', '--artifact', str(ARTIFACT)])
    command('check', ['python3', '-B', '.github/scripts/evidence_records.py', 'check', '--root', '.'])
    command('materialize', ['python3', '-B', '.github/scripts/evidence_records.py', 'materialize', '--root', '.'])
    materialized = (ROOT / SEED).read_bytes()
    (LOGS / 'materialized-view-identity.json').write_text(json.dumps({
        'bytes': len(materialized), 'sha256': sha(materialized),
        'committed': False, 'fixed_seed_sha256': seed_sha}, indent=2) + '\n')
    command('mutate-check', ['python3', '-B', 'tests/mutate.py', '--check'])
finally:
    # Restore exact committed bytes even if any validation refuses. The view is never staged.
    (ROOT / SEED).write_bytes(seed)
    restored = (ROOT / SEED).read_bytes()
    (LOGS / 'seed-restoration.json').write_text(json.dumps({
        'path': SEED, 'source': HEAD + ':' + SEED, 'bytes': len(restored),
        'sha256': sha(restored), 'matches_fixed_seed': restored == seed}, indent=2) + '\n')
    assert restored == seed

adoption = json.loads((LOGS / 'adopt.stdout').read_text())
assert adoption['head'] == HEAD and adoption['origin_head'] == ORIGIN
assert adoption['strict_exit'] == 0 and adoption['binary_bytes_reverified'] is False
after, changes = {}, []
for path in sorted((ROOT / STORE).rglob('*')):
    if not path.is_file():
        continue
    assert not path.is_symlink(), str(path)
    relative = path.relative_to(ROOT).as_posix()
    raw = path.read_bytes()
    oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    after[relative] = {'oid': oid, 'bytes': len(raw), 'sha256': sha(raw)}
    before = old_store.get(relative)
    if before is None or before['oid'] != oid:
        status = 'A' if before is None else 'M'
        if status == 'M':
            assert relative.startswith(STORE + 'refs/'), 'Immutable old content changed: ' + relative
            assert Path(relative).stem in adoption['updated'], 'Retained reference changed: ' + relative
        changes.append({'status': status, 'path': relative, 'absolute_path': str(path),
                        **after[relative], 'before_oid': None if before is None else before['oid'],
                        'before_bytes': None if before is None else before['bytes']})
assert set(old_store) <= set(after), 'Historical evidence was removed'
for rid in adoption['retained']:
    reference = STORE + 'refs/' + rid + '.json'
    if reference in old_store:
        assert old_store[reference]['oid'] == after[reference]['oid'], reference
assert git('diff', '--name-only', '--', SEED) == b''
assert git('rev-parse', 'HEAD').decode().strip() == HEAD
assert all(path.decode().startswith(STORE) for path in git('diff', '--name-only', '-z').split(b'\0') if path)
assert all(path.decode().startswith(STORE) for path in git('ls-files', '--others', '--exclude-standard', '-z').split(b'\0') if path)

# Stage only the approved evidence so git diff includes every new CAS object and reference.
git('add', '--', STORE)
staged = git('diff', '--cached', '--name-status', '-z').split(b'\0')
staged_pairs = [(staged[i].decode(), staged[i + 1].decode())
                for i in range(0, len(staged) - 1, 2)]
assert sorted(staged_pairs) == sorted((entry['status'], entry['path']) for entry in changes)
(LOGS / 'store-diff-name-status.txt').write_bytes(git('diff', '--cached', '--name-status', '--', STORE))
(LOGS / 'store-diff-stat.txt').write_bytes(git('diff', '--cached', '--stat', '--', STORE))
summary = {'head': HEAD, 'origin_head': ORIGIN, 'source_run_id': 48034578420,
           'artifact_id': validated['artifact_id'], 'store': str(ROOT / STORE),
           'updated_id_count': len(adoption['updated']), 'retained_id_count': len(adoption['retained']),
           'fixed_seed_restored': True, 'old_immutable_files_unchanged': True,
           'retained_references_unchanged': True, 'staged_only_store': True,
           'committed': False, 'pushed': False,
           'added_file_count': sum(entry['status'] == 'A' for entry in changes),
           'modified_file_count': sum(entry['status'] == 'M' for entry in changes),
           'added_content_bytes': sum(entry['bytes'] for entry in changes if entry['status'] == 'A'),
           'replacement_content_bytes': sum(entry['bytes'] for entry in changes if entry['status'] == 'M'),
           'total_content_bytes': sum(entry['bytes'] for entry in changes), 'files': changes}
(LOGS / 'store-diff-manifest.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps({k: v for k, v in summary.items() if k != 'files'}, indent=2), flush=True)
