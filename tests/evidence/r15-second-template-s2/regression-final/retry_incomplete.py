import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path('/tmp/r15-second-template-s2-20261209')
OUT = Path('/tmp/r15-research/regression-final')
RETRY = OUT / 'retry'
RETRY.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / 'tests'))
import binaries

original = json.loads((OUT / 'progress.json').read_text())
pending = [(i, row) for i, row in enumerate(original, 1) if row['data'] is None and row['returncode'] == 2]
assert len(pending) == 6, pending
for index, row in pending:
    label = f'{index:02d}-' + row['name'].replace(':', '__')
    assert 'build.lock' in (OUT / (label + '.stdout.log')).read_text()

def snapshot(label):
    result = {'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'binaries': {}}
    for binary in binaries.REGISTRY:
        if binary.name in ('bridge', 'model-base'):
            fingerprint, files, command = binaries.compute_fingerprint(binary)
            row = {'fingerprint': fingerprint, 'files': files, 'command': command}
            if binary.path.exists():
                row['binary_sha256'] = hashlib.sha256(binary.path.read_bytes()).hexdigest()
            if binary.sidecar.exists():
                row['sidecar'] = json.loads(binary.sidecar.read_text())
            result['binaries'][binary.name] = row
    (RETRY / (label + '.json')).write_text(json.dumps(result, indent=2) + '\n')
    return result

before = snapshot('source-before')
retry_rows = []
for index, prior in pending:
    name = prior['name']
    label = f'{index:02d}-' + name.replace(':', '__')
    report = RETRY / (label + '.report.json')
    command = [sys.executable, '-B', 'tests/run_all.py', '--build', '--measure-suite', name, '--report', str(report)]
    (RETRY / (label + '.command.json')).write_text(json.dumps({'cwd': str(ROOT), 'command': command}, indent=2) + '\n')
    start = time.monotonic()
    with (RETRY / (label + '.stdout.log')).open('wb') as stdout, (RETRY / (label + '.stderr.log')).open('wb') as stderr:
        process = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr)
    result = {'returncode': process.returncode, 'seconds': time.monotonic() - start}
    for stream in ('stdout', 'stderr'):
        raw = (RETRY / (label + '.' + stream + '.log')).read_bytes()
        result[stream] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    (RETRY / (label + '.result.json')).write_text(json.dumps(result, indent=2) + '\n')
    row = {'name': name, 'returncode': process.returncode, 'report': str(report.relative_to(OUT)),
           'data': json.loads(report.read_text()) if report.exists() else None}
    retry_rows.append(row)
    if row['data'] is not None:
        for suffix in ('.log', '.json'):
            path = Path('/tmp/geometry-tests/run_all-logs') / (name.replace(':', '_') + suffix)
            if path.exists():
                shutil.copy2(path, OUT / 'children' / path.name)
    (RETRY / 'progress.json').write_text(json.dumps(retry_rows, indent=2) + '\n')
    print(label, json.dumps(result), flush=True)

after = snapshot('source-after')
initial_source = json.loads((OUT / 'source-before.json').read_text())
source_stable = all(initial_source['binaries'][name]['fingerprint'] == before['binaries'][name]['fingerprint'] == after['binaries'][name]['fingerprint']
                    for name in before['binaries'])
by_name = {row['name']: row for row in original}
by_name.update({row['name']: row for row in retry_rows})
chosen = [by_name[row['name']] for row in original]
suite_rows = [row for attempt in chosen if attempt['data'] is not None for row in attempt['data']['rows']]
totals = {key: sum(row[key] for row in suite_rows) for key in ('total', 'passed', 'failed', 'skipped')}
binary_verification = {}
for name, current in after['binaries'].items():
    sidecar = current.get('sidecar') or {}
    binary_verification[name] = {'fingerprint_matches_sidecar': current['fingerprint'] == sidecar.get('fingerprint'),
                                 'sha256_matches_sidecar': current.get('binary_sha256') == sidecar.get('exe_sha256')}
summary = {'mode': 'local non-acceptance --measure-suite; not formal CI',
           'suite_count': len(chosen), 'totals': totals, 'source_stable': source_stable,
           'returncodes': [row['returncode'] for row in chosen],
           'env_problems': [row['name'] for row in suite_rows if row['env_problem']],
           'crashed': [row['name'] for row in suite_rows if row['crashed']],
           'all_reports_non_acceptance': all(row['data'] and row['data']['acceptance'] is False for row in chosen),
           'initial_attempt': {'completed_suites': 24, 'passed_tests': 290,
                               'blocked_before_test_suites': [row['name'] for _, row in pending],
                               'reason': 'original runner exit 2: concurrent build.lock; original raw artifacts retained'},
           'retry_attempt_count': len(retry_rows),
           'selected_reports': {row['name']: row['report'] for row in chosen},
           'binary_verification': binary_verification}
(OUT / 'final-progress.json').write_text(json.dumps(chosen, indent=2) + '\n')
(OUT / 'final-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary), flush=True)
ok = source_stable and len(suite_rows) == 30 and totals == {'total': 344, 'passed': 344, 'failed': 0, 'skipped': 0}
ok = ok and all(row['returncode'] == 0 for row in chosen)
ok = ok and all(all(row.values()) for row in binary_verification.values())
sys.exit(0 if ok else 1)
