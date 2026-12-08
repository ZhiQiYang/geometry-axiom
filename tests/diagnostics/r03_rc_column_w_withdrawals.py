#!/usr/bin/env python3
"""Named 0/1/0 checks of actual C W source in isolated include trees.

Each withdrawn executable must compile and run, then fail the independent-G
member assertion. Import, compile, timeout, signal and non-target failures do
not count as kills. No working-tree source or frozen oracle is modified.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from r03_rc_column_w import (
    ROOT, HEADER, assert_same, canonical, compile_probe, evaluate, frozen_cases, probe,
)

PARENT = 'geometry-templates/woodworking/native/'
MUTANTS = (
    ('X5_W_DROP_LOWER_CAP',
     '!wood_flat_add_ab(p,WOOD_FLAT_RC_COLUMN_CAP,a,a,column[a],column[b]-w,column[a+2],column[b],column[b])',
     '!true'),
    ('X5_W_SHORTEN_LEFT_SIDE',
     'wood_flat_add_ab(p,WOOD_FLAT_RC_COLUMN_SIDE,b,a,column[a]-w,bounds[b]+w,column[a],bounds[b+2]-w,column[a])',
     'wood_flat_add_ab(p,WOOD_FLAT_RC_COLUMN_SIDE,b,a,column[a]-w,bounds[b]+w,column[a],bounds[b+2]-w-1,column[a])'),
    ('X5_W_SHIFT_SECONDARY_ROW',
     'wood_flat_add_ab(p,source?4:3,a,a,low,bottom,high,top,center)',
     'wood_flat_add_ab(p,source?4:3,a,a,low,bottom+1,high,top+1,center+1)'),
)


def verify(binary):
    case = frozen_cases()['column_independent']
    assert_same(probe(binary, case), evaluate(case), case)
    print('X5_W_G_EVERY_MEMBER_PASS')


def run_one(directory, header):
    include = directory/'include'
    for name in ('flat_ceiling.h', 'flat_ceiling_jig.h'):
        target = include/PARENT/name; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/PARENT/name).read_bytes())
    if header is not None:
        (include/HEADER).write_text(header)
    binary = compile_probe(directory, include)
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--verify', str(binary)]
    environment = dict(os.environ)
    result = subprocess.run(command, capture_output=True, text=True, timeout=30, env=environment)
    (directory/'stdout').write_text(result.stdout); (directory/'stderr').write_text(result.stderr)
    return dict(command=command, cwd=os.getcwd(), env={key:environment[key] for key in ('PATH','CC','PYTHON','PYTHONDONTWRITEBYTECODE','TMPDIR','GEOMETRY_TEST_BRIDGE','GEOMETRY_FRAMING_RECEIPTS') if key in environment}, timeoutSeconds=30,
                exit=result.returncode, stdout=result.stdout, stderr=result.stderr,
                binarySha256=hashlib.sha256(binary.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        try:
            verify(args.verify); return 0
        except AssertionError as error:
            print(str(error), file=sys.stderr); return 1
    if args.out is None:
        parser.error('--out is required')
    args.out.mkdir(parents=True, exist_ok=True)
    source = (ROOT/HEADER).read_text(); before = hashlib.sha256((ROOT/HEADER).read_bytes()).hexdigest()
    results = []
    old = args.out/'T-without-product'; old.mkdir()
    old_result = run_one(old, None)
    if old_result['exit'] != 1 or 'X5_W_COMPLETE_COLUMN_AVAILABLE' not in old_result['stderr']:
        raise AssertionError('X5_W_T_NOT_TARGET_RED: '+canonical(old_result))
    for name, needle, replacement in MUTANTS:
        if source.count(needle) != 1:
            raise AssertionError('X5_W_WITHDRAWAL_TARGET_NOT_UNIQUE: '+name)
        phases = []
        for phase, text in (('baseline', source), ('withdrawn', source.replace(needle,replacement)), ('restored',source)):
            directory = args.out/name/phase; directory.mkdir(parents=True)
            result = run_one(directory,text); result['phase']=phase; phases.append(result)
        exits = [item['exit'] for item in phases]
        if exits != [0,1,0] or 'X5_W_G_EVERY_MEMBER:' not in phases[1]['stderr']:
            raise AssertionError('X5_W_WITHDRAWAL_NOT_TARGET_010: '+canonical(dict(name=name, phases=phases)))
        results.append(dict(name=name, exits=exits, assertion='X5_W_G_EVERY_MEMBER', phases=phases))
    if hashlib.sha256((ROOT/HEADER).read_bytes()).hexdigest() != before:
        raise AssertionError('X5_W_WORKTREE_SOURCE_CHANGED')
    report = dict(schema='x5-column-w-withdrawals/1', productHeaderSha256=before,
                  targetRed=old_result, withdrawals=results, acceptance=False,
                  limitations=['pure W only; native World lifecycle and browser require separate tests'])
    (args.out/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(canonical(dict(targetRed=old_result['exit'], withdrawals=[dict(name=r['name'], exits=r['exits'], assertion=r['assertion']) for r in results])))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
