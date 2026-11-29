"""W1/A2 native withdrawals: baseline green -> named red -> restored green.

Each withdrawal edits geometry-web/web_bridge.c in place, rebuilds the bridge
into a private directory with the official tests/binaries.py registry, runs
tests/test_w1_derived_host_projection.py and requires the named assertion.
The original bytes are restored and checked after every case (also on error).
This is an author-side diagnostic, not formal Mutation evidence.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'geometry-web' / 'web_bridge.c'
TEST = 'tests/test_w1_derived_host_projection.py'
# (name, target, declared downstream assertions, anchor, mutant). The shipping
# front-end projection test reads the same native wire, so a wrong source boundary
# or a lost side legitimately also breaks it; anything else is not a clean kill.
WITHDRAWALS = [
    ('W1_NATIVE_WRONG_SOURCE_BOUNDARY', 'W1_NATIVE_SOURCE_CHAIN_EXACT', ('W1_UI_NATIVE_SOURCE_CARD_MEMBERS',),
     '(unsigned)finish->id, (unsigned)finish->boundary_id, finish->side',
     '(unsigned)finish->id, (unsigned)p->id, finish->side'),
    ('W1_NATIVE_TRUNCATE_COMPONENTS', 'W1_NATIVE_COMPONENTS_EXACT', (),
     'for (size_t c = 0; c < p->component_count; ++c) {\n        const SpaceBoundarySurface *component',
     'for (size_t c = 0; c < (p->component_count ? 1 : 0); ++c) {\n        const SpaceBoundarySurface *component'),
    ('W1_NATIVE_IGNORE_SOURCE_SIDE', 'W1_NATIVE_SOURCE_V_SIGN', ('W1_UI_NATIVE_SOURCE_R41_SIDE',),
     'finish->side < 0 ? -1 : 1);', '1);'),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(directory):
    sys.path.insert(0, str(ROOT / 'geometry-web'))
    import start_local
    return start_local.prepare_binaries(Path(directory))['bridge']


def run(bridge, out, label):
    env = dict(os.environ, GEOMETRY_TEST_BRIDGE=bridge, LANG='C.UTF-8')
    report = out / (label + '.json')
    cmd = [sys.executable, 'tests/_unittest_runner.py', TEST, '--json-out', str(report), '--log', str(out / (label + '.log'))]
    proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    (out / (label + '.stdout')).write_text(proc.stdout)
    (out / (label + '.stderr')).write_text(proc.stderr)
    log = (out / (label + '.log')).read_text() if (out / (label + '.log')).exists() else ''
    data = json.loads(report.read_text()) if report.exists() else {}
    return {'exit': proc.returncode, 'cmd': cmd, 'passed': data.get('passed'), 'failed': data.get('failed'),
            'skipped': data.get('skipped'), 'errors': data.get('blocked_by_error'), 'log': log}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    original = SOURCE.read_bytes()
    rows, ok = [], True
    with tempfile.TemporaryDirectory(prefix='w1-withdrawal-') as scratch:
        baseline = run(build(Path(scratch) / 'green'), out, 'green')
        # Baseline: clean green, whatever the current suite size is (no hard-coded count).
        ok &= baseline['exit'] == 0 and bool(baseline['passed']) and baseline['failed'] == 0 and baseline['errors'] == 0
        for name, assertion, downstream, old, new in WITHDRAWALS:
            text = original.decode('utf-8')
            if text.count(old) != 1:
                rows.append({'name': name, 'error': 'anchor not unique'}); ok = False; continue
            try:
                SOURCE.write_bytes(text.replace(old, new).encode('utf-8'))
                mutant = run(build(Path(scratch) / name), out, name)
            finally:
                SOURCE.write_bytes(original)
            restored = run(build(Path(scratch) / (name + '-restored')), out, name + '-restored')
            # unittest prints one block per failing (sub)test; the msg may follow a
            # multi-line diff, so judge whole blocks: each FAIL names the target and
            # there is no ERROR block (setup/import/key errors are not a kill).
            blocks = re.split(r'^(?=(?:FAIL|ERROR): )', mutant['log'], flags=re.M)[1:]
            allowed = (assertion,) + downstream
            events = sum(block.startswith('FAIL: ') and assertion in block for block in blocks)
            downstreamEvents = {name: sum(block.startswith('FAIL: ') and name in block for block in blocks) for name in downstream}
            other = [block.splitlines()[0] for block in blocks
                     if not (block.startswith('FAIL: ') and any(name in block for name in allowed))]
            row = {'name': name, 'assertion': assertion, 'downstream': downstreamEvents, 'exits': [baseline['exit'], mutant['exit'], restored['exit']],
                   'mutantFailed': mutant['failed'], 'namedEvents': events, 'otherBlocks': other,
                   'restoredPassed': restored['passed'], 'restoredBytesExact': sha(SOURCE.read_bytes()) == sha(original)}
            row['ok'] = (row['exits'] == [0, 1, 0] and events > 0 and not other and mutant['errors'] == 0
                         and restored['exit'] == 0 and restored['passed'] == baseline['passed']
                         and restored['failed'] == 0 and restored['errors'] == 0 and row['restoredBytesExact'])
            ok &= row['ok']
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    report = {'ok': bool(ok), 'formalEvidence': False, 'sourceSha256': sha(original), 'baseline': {k: v for k, v in baseline.items() if k != 'log'},
              'withdrawals': rows}
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print('W1_WITHDRAWALS ' + json.dumps({'ok': report['ok'], 'count': len(rows)}))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
