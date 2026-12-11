#!/usr/bin/env python3
"""G2 F3: remove exactly the duplicate-source guard, then restore its bytes.

Runs the actual source-face Node suite and the native-to-Node pipeline.
The output is raw diagnostic evidence, not a formal CI/registry receipt.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
GUARD = b'if(seen.has(source))return false;'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bridge', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(ROOT / 'tests'))
    import binaries
    bridge = binaries.require_fresh('bridge', args.bridge)
    target = ROOT / 'geometry-web/timber-supports.js'
    original = target.read_bytes()
    if original.count(GUARD) != 1:
        raise RuntimeError('G2_F3_WITHDRAWAL_REQUIRES_EXACTLY_ONE_GUARD')
    env = dict(os.environ, GEOMETRY_TEST_BRIDGE=bridge, LANG='C.UTF-8')
    commands = {
        'node': [os.environ.get('NODE', 'node'), '--test', '--test-reporter=spec',
                 'tests/test_source_timber_schedule.js'],
        'native-node': [sys.executable, '-B', 'tests/test_source_timber_schedule.py', '-v',
                       'SourceTimberScheduleNative.test_U1_07_real_native_rows_reach_cutting_procurement_csv'],
    }
    markers = {'node': 'G2_F3_SOURCE_REJECTS_DUPLICATE_EDGE_SOURCE',
               'native-node': 'G2_F3_REAL_NATIVE_DUPLICATE_EDGE_SOURCE_REJECTED'}
    results = []
    try:
        for phase in ('baseline', 'withdrawn', 'restored'):
            target.write_bytes(original.replace(GUARD, b'/* G2 F3 withdrawal */')
                               if phase == 'withdrawn' else original)
            for label, command in commands.items():
                stem = args.out / (phase + '-' + label)
                with stem.with_suffix('.stdout').open('wb') as stdout, stem.with_suffix('.stderr').open('wb') as stderr:
                    run = subprocess.run(command, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                                         timeout=300 if label == 'node' else 1200)
                output = stem.with_suffix('.stdout').read_text(encoding='utf-8', errors='replace') + \
                    stem.with_suffix('.stderr').read_text(encoding='utf-8', errors='replace')
                row = {'phase': phase, 'test': label, 'command': command, 'exit': run.returncode,
                       'named_failure': phase == 'withdrawn' and markers[label] in output}
                stem.with_suffix('.json').write_text(json.dumps(row, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                results.append(row)
                print(f'{phase} {label}: exit={run.returncode}; named_failure={row["named_failure"]}', flush=True)
    finally:
        target.write_bytes(original)
    restored = target.read_bytes() == original
    summary = {'schema': 'g2-source-diagnostic/1', 'formalAcceptance': False,
               'base': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
               'guard_sha256': hashlib.sha256(original).hexdigest(), 'bytes_restored': restored,
               'bridge': bridge, 'bridge_sha256': hashlib.sha256(Path(bridge).read_bytes()).hexdigest(),
               'results': results}
    args.out.joinpath('summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    passed = restored and all([row['exit'] for row in results if row['test'] == label] == [0, 1, 0]
                              for label in commands)
    passed = passed and all(row['named_failure'] for row in results if row['phase'] == 'withdrawn')
    print('G2_F3_DUPLICATE_SOURCE_GUARD: ' + ('0/1/0; both named; restored' if passed else 'FAILED'), flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
