"""Supplemental clause audit using exact source mutations and existing assertions.

Compile a private complete include closure at -O0, run the stated existing test
selection before/after/restoration, and retain raw subprocess output. A red
result means a completed assertion failure; compile/import/crash/skip/timeout
are blocked. A green selection is NOT a claim about unexecuted tests. This
separate diagnostic does not replace or update the official 78 receipts.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import mutate
import mutation_bridge
import run_tests


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def command(argv, folder, phase, timeout=300):
    started = time.monotonic()
    try:
        p = subprocess.run([str(x) for x in argv], cwd=ROOT, capture_output=True,
                           timeout=timeout, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        stdout, stderr, code, error = p.stdout, p.stderr, p.returncode, None
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, code, error = exc.stdout or b'', exc.stderr or b'', 124, 'timeout'
    except OSError as exc:
        stdout, stderr, code, error = b'', str(exc).encode(), 127, str(exc)
    (folder / (phase + '.stdout')).write_bytes(stdout)
    (folder / (phase + '.stderr')).write_bytes(stderr)
    receipt = dict(command=[str(x) for x in argv], cwd=str(ROOT), exit_code=code,
                   seconds=time.monotonic()-started, error=error,
                   stdout=phase+'.stdout', stderr=phase+'.stderr',
                   stdout_sha256=sha(stdout), stderr_sha256=sha(stderr))
    write(folder / (phase + '.command.json'), receipt)
    return receipt, stdout.decode('utf-8', 'replace')


def judge(receipt, output, kind, selection):
    prefix = 'GEOMETRY_BRIDGE_MUTATION_RESULT ' if kind == 'bridge' else 'GEOMETRY_TEST_RESULT '
    rows = [line[len(prefix):] for line in output.splitlines() if line.startswith(prefix)]
    if len(rows) != 1 or receipt['error']:
        return 'blocked', []
    try:
        value = json.loads(rows[0])
    except ValueError:
        return 'blocked', []
    receipt['result'] = value
    if kind == 'bridge':
        status = mutation_bridge.classify(receipt, selection)
        return status, [x['test'] for x in value.get('failures', [])]
    cases = value.get('cases', [])
    counts = value.get('counts', {})
    if ([x.get('scene') for x in cases] != selection or value.get('total') != len(selection)
            or not selection or counts.get('infrastructure') != 0):
        return 'blocked', []
    failed = [x['scene'] for x in cases if x.get('status') == 'fail']
    if len(failed) != counts.get('fail'):
        return 'blocked', []
    if receipt['exit_code'] == 0 and counts.get('pass') == len(selection) and not failed:
        return 'survived', []
    if receipt['exit_code'] == 1 and failed and counts.get('pass') + len(failed) == len(selection):
        return 'killed', failed
    return 'blocked', []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--only', nargs='*')
    args = parser.parse_args()
    rows = json.loads(args.manifest.read_text())
    if args.only:
        unknown = set(args.only) - {r['id'] for r in rows}
        if unknown:
            parser.error('unknown mutations: ' + str(unknown))
        rows = [r for r in rows if r['id'] in args.only]
    if not rows:
        parser.error('empty selection')
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    src = mutate.Sources(ROOT)
    write(out / 'source-closure.json', src.hashes)
    write(out / 'definitions.json', rows)
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    results = []
    baselines = {}
    with tempfile.TemporaryDirectory(prefix='axiom-scoped-native-') as temporary:
        tree = Path(temporary)
        for name, text in src.texts.items():
            target = tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        for row in rows:
            folder = out / row['id']
            folder.mkdir()
            kind = row.get('binary', 'core')
            selection = row.get('tests') or [s['scene'] for s in run_tests.TESTS]
            write(folder / 'selection.json', selection)
            record = {**row, 'head': head, 'optimization': '-O0', 'source_closure_sha256': src.closure,
                      'tests': selection, 'scope': 'explicit existing tests only'}
            patches = row.get('patches', [[row['file'], row['old'], row['new']]])
            record['source_patches'] = []
            valid = True
            for file, old, new in patches:
                text = src.texts.get(file, '')
                if text.count(old) != 1:
                    valid = False
                record['source_patches'].append(dict(file=file, old=old, new=new,
                    line=text[:text.find(old)].count('\n')+1 if old in text else None,
                    source_sha256=sha(text.encode()), mutant_sha256=sha(text.replace(old,new,1).encode())))
            source_main = 'geometry-web/web_bridge.c' if kind == 'bridge' else 'current_geometry.c'

            def build(binary, phase):
                return command(['cc', '-std=c11', '-O0', '-pipe', tree/source_main, '-lm', '-o', binary], folder, phase)[0]

            def test(binary, phase):
                receipt, raw = command([sys.executable, '-B', HERE/'scoped_native_child.py', kind,
                    binary, sha(binary.read_bytes()), folder/'selection.json'], folder, phase, row.get('timeout',300))
                verdict, failed = judge(receipt, raw, kind, selection)
                receipt.update(verdict=verdict, failed=failed)
                write(folder/(phase+'.receipt.json'), receipt)
                return receipt

            try:
                if not valid:
                    record.update(verdict='invalid', reason='source anchor absent or not unique')
                else:
                    if kind not in baselines:
                        base = tree/('baseline-'+kind)
                        compiled = build(base, 'baseline-build')
                        baselines[kind] = (base, compiled)
                    base, compiled = baselines[kind]
                    record['baseline_build'] = compiled
                    if compiled['exit_code'] != 0:
                        record.update(verdict='blocked', reason='baseline compilation failed')
                    else:
                        record['baseline_binary_sha256'] = sha(base.read_bytes())
                        record['baseline'] = test(base, 'baseline')
                        if record['baseline']['verdict'] != 'survived':
                            record.update(verdict='blocked', reason='baseline not green')
                        else:
                            for file, old, new in patches:
                                target = tree/file
                                target.write_text(target.read_text().replace(old,new,1))
                            binary = tree/('mutant-'+kind)
                            record['mutant_build'] = build(binary, 'mutant-build')
                            if record['mutant_build']['exit_code'] == 0:
                                record['mutant_binary_sha256'] = sha(binary.read_bytes())
                                record['mutant'] = test(binary, 'mutant')
                            for file, _, _ in patches:
                                (tree/file).write_text(src.texts[file])
                            record['restored'] = test(base, 'restored')
                            record['restored_source_closure_sha256'] = mutate.Sources(tree).closure
                            record['verdict'] = record.get('mutant',{}).get('verdict','blocked')
                            if (record['restored']['verdict'] != 'survived'
                                    or record['restored_source_closure_sha256'] != src.closure
                                    or record.get('mutant_binary_sha256') == record['baseline_binary_sha256']):
                                record.update(verdict='blocked', reason='restoration or mutation identity failed')
            finally:
                for file, _, _ in patches:
                    if file in src.texts:
                        (tree/file).write_text(src.texts[file])
            write(folder/'result.json', record)
            results.append(record)
            write(out/'results.json', results)
            print(row['id'], record['verdict'], flush=True)
    if mutate.Sources(ROOT).closure != src.closure:
        raise RuntimeError('checkout source changed during audit')
    return 0 if all(r['verdict'] in ('killed','survived') for r in results) else 2


if __name__ == '__main__':
    raise SystemExit(main())
