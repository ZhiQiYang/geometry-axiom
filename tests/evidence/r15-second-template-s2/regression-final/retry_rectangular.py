import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path('/tmp/r15-second-template-s2-20261209')
OUT = Path('/tmp/r15-research/regression-final')
DEST = OUT / 'retry-rectangular'
DEST.mkdir(exist_ok=True)
prior = json.loads((OUT / 'final-progress.json').read_text())
pending = [(index, row) for index, row in enumerate(prior, 1) if row['data'] is None and row['returncode'] == 2]
assert len(pending) == 3
registry = {row['name']: row for path in (ROOT / 'tests/suites.d').glob('*.json')
            for row in [json.loads(path.read_text())]}
for _, row in pending:
    assert row['name'].startswith('py:test_rectangular_')
    assert registry[row['name']]['execution']['needs'] == []
shutil.copy2(OUT / 'final-summary.json', OUT / 'retry' / 'combined-summary-after-retry.json')
shutil.copy2(OUT / 'final-progress.json', OUT / 'retry' / 'combined-progress-after-retry.json')

sys.path.insert(0, str(ROOT / 'tests'))
import binaries
def snapshot(label):
    data = {'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'binaries': {}}
    for name in ('bridge', 'model-base'):
        binary = binaries.BY_NAME[name]
        fp, files, command = binaries.compute_fingerprint(binary)
        row = {'fingerprint': fp, 'files': files, 'command': command}
        if binary.path.exists():
            row['binary_sha256'] = hashlib.sha256(binary.path.read_bytes()).hexdigest()
        if binary.sidecar.exists():
            row['sidecar'] = json.loads(binary.sidecar.read_text())
        data['binaries'][name] = row
    (DEST / (label + '.json')).write_text(json.dumps(data, indent=2) + '\n')
    return data

before = snapshot('source-before')
retried = []
for index, old in pending:
    name = old['name']
    label = f'{index:02d}-' + name.replace(':', '__')
    report = DEST / (label + '.report.json')
    command = [sys.executable, '-B', 'tests/run_all.py', '--measure-suite', name, '--report', str(report)]
    (DEST / (label + '.command.json')).write_text(json.dumps({'cwd': str(ROOT), 'command': command}, indent=2) + '\n')
    start = time.monotonic()
    with (DEST / (label + '.stdout.log')).open('wb') as stdout, (DEST / (label + '.stderr.log')).open('wb') as stderr:
        process = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr)
    result = {'returncode': process.returncode, 'seconds': time.monotonic() - start}
    for stream in ('stdout', 'stderr'):
        raw = (DEST / (label + '.' + stream + '.log')).read_bytes()
        result[stream] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    (DEST / (label + '.result.json')).write_text(json.dumps(result, indent=2) + '\n')
    row = {'name': name, 'returncode': process.returncode, 'report': str(report.relative_to(OUT)),
           'data': json.loads(report.read_text()) if report.exists() else None}
    retried.append(row)
    if row['data'] is not None:
        for suffix in ('.log', '.json'):
            path = Path('/tmp/geometry-tests/run_all-logs') / (name.replace(':', '_') + suffix)
            if path.exists():
                shutil.copy2(path, OUT / 'children' / path.name)
    (DEST / 'progress.json').write_text(json.dumps(retried, indent=2) + '\n')
    print(label, json.dumps(result), flush=True)
after = snapshot('source-after')
initial_source = json.loads((OUT / 'source-before.json').read_text())
source_stable = all(initial_source['binaries'][name]['fingerprint'] == before['binaries'][name]['fingerprint'] == after['binaries'][name]['fingerprint']
                    for name in before['binaries'])
selected = {row['name']: row for row in prior}
selected.update({row['name']: row for row in retried})
chosen = [selected[row['name']] for row in prior]
rows = [row for attempt in chosen if attempt['data'] is not None for row in attempt['data']['rows']]
totals = {key: sum(row[key] for row in rows) for key in ('total', 'passed', 'failed', 'skipped')}
summary = {'mode': 'local non-acceptance --measure-suite; not formal CI',
           'suite_count': len(chosen), 'totals': totals, 'source_stable': source_stable,
           'returncodes': [row['returncode'] for row in chosen],
           'env_problems': [row['name'] for row in rows if row['env_problem']],
           'crashed': [row['name'] for row in rows if row['crashed']],
           'all_reports_non_acceptance': all(row['data'] and row['data']['acceptance'] is False for row in chosen),
           'attempts': [
               {'directory': '.', 'completed_suites': 24, 'passed_tests': 290, 'blocked_before_test': 6},
               {'directory': 'retry', 'completed_suites': 3, 'passed_tests': 30, 'blocked_before_test': 3},
               {'directory': 'retry-rectangular', 'completed_suites': len(rows) - 27, 'passed_tests': totals['passed'] - 320, 'blocked_before_test': len([r for r in retried if r['data'] is None])}],
           'retry_reason': 'original runner exit 2: concurrent build.lock; all failed command raw artifacts retained; no tests failed',
           'rectangular_build_mode': 'original registry needs=[]; omit unnecessary shared --build; original suites independently compile real isolated K/recipe',
           'selected_reports': {row['name']: row['report'] for row in chosen},
           'source_snapshots': ['source-before.json', 'source-after.json', 'retry/source-before.json', 'retry/source-after.json',
                                'retry-rectangular/source-before.json', 'retry-rectangular/source-after.json'],
           'formal_registry_block': 'formal-registry-block.* retained; pending R386_NATIVE_EXACT_EXPECTED; no census or CI acceptance claimed'}
(OUT / 'final-progress.json').write_text(json.dumps(chosen, indent=2) + '\n')
(OUT / 'final-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary), flush=True)
ok = source_stable and len(rows) == 30 and totals == {'total': 344, 'passed': 344, 'failed': 0, 'skipped': 0}
ok = ok and all(row['returncode'] == 0 for row in chosen)
sys.exit(0 if ok else 1)
