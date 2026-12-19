#!/usr/bin/env python3
"""Isolated native withdrawals for the H1/main merge; never official evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests/diagnostics'), str(ROOT / 'tests')]
import h1_capacity_withdrawals as replay
import binaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline-bridge', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        raise SystemExit('Output must be empty; retain previous raw runs')
    baseline = Path(binaries.require_fresh('bridge', args.baseline_bridge))
    source_path = ROOT / 'geometry-web/framing_template_bridge.inc'
    original = source_path.read_bytes()
    bridge = (ROOT / 'geometry-web/web_bridge.c').read_bytes()
    closure = replay.native_inputs()
    three = 'WholeHouseGuides.test_H1_reconnected_three_existing_fills_keep_ids_oracle_and_history'
    capacity = 'WholeHouseGuides.test_H1_third_existing_face_capacity_refusal_names_face_and_recovers'
    mutations = [
        ('H1_RECONNECT_NAMED_CAPACITY', '位置：面 #%u 的下角材輔助線。'.encode(),
         '位置：編號 #%u 的下角材輔助線。'.encode(), capacity,
         'H1_RECONNECT_THIRD_FACE_NAMED_CHINESE_DIAGNOSTIC'),
        ('H1_RECONNECT_REUSE_CHAIN', b'if(!c->reuse){ /* X1_REUSE_CHAIN:',
         b'if(true){ /* X1_REUSE_CHAIN:', three, 'H1_RECONNECT_EXPLICIT_CHAIN_RETAINED'),
        ('H1_RECONNECT_MARKS_FOR_REUSED_CHAIN', b'    if(!(ok=framing_template_marks(w,c)))goto done;',
         b'    if(!c->reuse&&!(ok=framing_template_marks(w,c)))goto done;', three,
         'H1_RECONNECT_EXISTING_FACE_101_ACCEPTED'),
        ('H1_RECONNECT_CAPACITY_CODE',
         b'if(!c->profile->beam&&!strcmp(c->failure_code,"CAPACITY"))eng_bridge_capacity_error(message);',
         b'if(!c->profile->beam&&!strcmp(c->failure_code,"CAPACITY"))eng_bridge_error("NATIVE_INVALID",message);',
         capacity, 'H1_RECONNECT_THIRD_FACE_CAPACITY_CODE'),
    ]
    report = {'schema': 'h1-main-reconnect-withdrawals/1', 'acceptance': False,
              'native_inputs': closure, 'results': []}
    for name, old, new, case, marker in mutations:
        if original.count(old) != 1:
            raise RuntimeError(name + ': expected one exact source anchor')
        folder = args.out / name
        folder.mkdir()
        row = {'name': name, 'case': case, 'marker': marker, 'phases': []}
        for phase, want in [('before', 0), ('withdrawn', 1), ('restored', 0)]:
            directory = folder / phase
            directory.mkdir()
            binary = baseline
            if phase == 'withdrawn':
                altered = directory / 'framing_template_bridge.inc'
                altered.write_bytes(original.replace(old, new, 1))
                translation = directory / 'web_bridge.c'
                include = b'#include "framing_template_bridge.inc"'
                if bridge.count(include) != 1:
                    raise RuntimeError('Expected one real bridge include')
                translation.write_bytes(bridge.replace(include,
                    b'#include "' + str(altered.resolve()).encode() + b'"', 1))
                binary = directory / ('bridge.exe' if os.name == 'nt' else 'bridge')
                command = [*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-O2',
                           '-I', str(ROOT / 'geometry-web'), str(translation), '-lm', '-o', str(binary)]
                # Queue the unmodified compiler command outside its timeout.
                # Concurrent full translation units can exhaust a shared worker.
                if os.name == 'nt':
                    build = replay.call(command, directory, 'build')
                else:
                    import fcntl
                    lock_path = Path(os.environ.get('GEOMETRY_RECONNECT_COMPILE_LOCK',
                                                   '/tmp/geo-reconnect-fa63/compile.lock'))
                    lock_path.parent.mkdir(parents=True, exist_ok=True)
                    with lock_path.open('a') as lock:
                        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
                        build = replay.call(command, directory, 'build')
                if build['exit']:
                    raise RuntimeError('Compilation is not a product red: ' + str(directory))
            result = replay.run_phase(directory, 'test_v1_guide_capacity', case, marker, want, binary=binary)
            result.update(phase=phase, binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
            row['phases'].append(result)
        report['results'].append(row)
        (args.out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        print(name, [phase['exit'] for phase in row['phases']], flush=True)
    if source_path.read_bytes() != original or replay.native_inputs() != closure:
        raise RuntimeError('Real sources changed during the diagnostic')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
