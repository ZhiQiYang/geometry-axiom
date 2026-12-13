#!/usr/bin/env python3
"""Pure-W product comparison against byte-pinned original G construction/check.

The product is compiled C. Expected rows come only from the separately pinned
G constructor and checker. Every enumerated case is recorded, including bounded
product refusals; acceptance is never established by filtering oracle results.
This executable is local evidence, not official CI cost or World validation.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from r03_rc_column_oracle.reference_adapter import evaluate, frozen_cases, verify_sources

POLICY = '0d996e5ee5f0ff98faa8d57120bc6a434e122d03948408c08b2d075c642cfe53'
HEADER = 'geometry-templates/woodworking/native/flat_ceiling_rc_column.h'
PROBE = 'tests/fixtures/framing_template_rc_column_w.c'


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def compile_probe(directory, root=ROOT):
    target = Path(directory) / 'rc-column-w'
    command = [os.environ.get('CC', 'cc'), '-std=c11', '-O2', '-Wall', '-Wextra',
               '-I', str(root), str(ROOT / PROBE), '-o', str(target)]
    environment = dict(os.environ); begin = time.monotonic()
    result = subprocess.run(command, capture_output=True, text=True, timeout=60, env=environment)
    (Path(directory) / 'compile.stdout').write_text(result.stdout)
    (Path(directory) / 'compile.stderr').write_text(result.stderr)
    (Path(directory) / 'compile.json').write_text(json.dumps(dict(
        command=command, cwd=os.getcwd(), env={key:environment[key] for key in ('PATH','CC','PYTHON','PYTHONDONTWRITEBYTECODE','TMPDIR') if key in environment}, exit=result.returncode,
        timeoutSeconds=60, seconds=time.monotonic()-begin,
        stdoutFile='compile.stdout', stderrFile='compile.stderr',
        stdoutSha256=hashlib.sha256(result.stdout.encode()).hexdigest(),
        stderrSha256=hashlib.sha256(result.stderr.encode()).hexdigest()), indent=2)+'\n')
    if result.returncode:
        raise RuntimeError('X5_W_BUILD_INFRA_FAILURE: ' + result.stderr)
    return target


def probe(binary, case):
    p = case['params']; layout = case['layout']
    a = 0 if layout['A'] == 'x' else 1; b = 1-a
    bounds = [min(q[axis] for q in case['outer']) for axis in (0, 1)]
    bounds += [max(q[axis] for q in case['outer']) for axis in (0, 1)]
    panel = [0, 0]; panel[a] = p['P']; panel[b] = p['L']
    starts = [0, 0]; starts[a] = int(layout['a_start'] == 'max'); starts[b] = int(layout['b_start'] == 'max')
    # Every column-typed obstacle is one explicitly selected independent column
    # (W-C1); panel_cut is whether it reaches the board layer (R41).
    columns = [o for o in case['obstacles'] if o['type'] == 'column']
    z0 = case['ceiling_z']
    args = bounds + panel + [p['gap'], p['w'], p['h'], p['M'], b] + starts + [p.get('X', 8), len(columns)]
    for index, column in enumerate(columns, 1):
        args += [index, *column['rect'], int(column['bottom_z'] < z0 + p['t'] and column['top_z'] > z0)]
    command = [str(binary), *map(str, args)]
    environment = dict(os.environ); begin = time.monotonic()
    result = subprocess.run(command, capture_output=True, text=True, timeout=10, env=environment)
    with (Path(binary).parent / 'probe-executions.jsonl').open('a') as stream:
        stream.write(json.dumps(dict(command=command, cwd=os.getcwd(), env={key:environment[key] for key in ('PATH','CC','PYTHON','PYTHONDONTWRITEBYTECODE','TMPDIR') if key in environment},
            exit=result.returncode, timeoutSeconds=10, seconds=time.monotonic()-begin,
            stdout=result.stdout, stderr=result.stderr), ensure_ascii=False)+'\n')
    if result.returncode:
        raise RuntimeError('X5_W_PROBE_INFRA_FAILURE: ' + result.stderr)
    value = json.loads(result.stdout)
    if type(value.get('ok')) is not bool:
        raise RuntimeError('X5_W_PROBE_SCHEMA_FAILURE')
    return value


def product_rows(actual, case):
    p = case['params']; z0 = case['ceiling_z'] + p['t']; z1 = z0+p['h']
    rows = []
    for member in actual['members']:
        kind = member['kind']
        # Product categories 5/6 preserve the original G's RC-face category;
        # role separates its hole-facing cap from an outer-wall boundary.
        g_kind = {0:'boundary', 1:'main', 2:'rc_parallel', 3:'secondary',
                  4:'secondary', 5:'rc_parallel', 6:'boundary'}[kind]
        role = 'boundary' if kind == 0 else 'primary' if kind in (1, 2, 5) else 'secondary'
        row = dict(kind=g_kind, role=role, priority={'boundary':1,'primary':2,'secondary':3}[role],
                   axis='xy'[member['axis']], rect=member['rect'], length=member['length'], z0=z0, z1=z1)
        if kind in (3, 4):
            row['mark_role'] = 'mark' if kind == 3 else 'seam'; row['at'] = member['center']
        rows.append(row)
    return sorted(rows, key=canonical)


def expected_rows(expected):
    fields = ('kind', 'role', 'priority', 'axis', 'rect', 'length', 'z0', 'z1', 'mark_role', 'at')
    return sorted([{key:member[key] for key in fields if key in member}
                   for member in expected['members']], key=canonical)


def assert_same(actual, expected, case):
    if not actual['ok']:
        raise AssertionError('X5_W_COMPLETE_COLUMN_AVAILABLE: ' + canonical(actual))
    if actual.get('policy') != POLICY:
        raise AssertionError('X5_W_IMMUTABLE_POLICY_IDENTITY')
    if expected['status'] != 'geometry_ok':
        raise AssertionError('X5_W_ACCEPTED_ORIGINAL_G_REJECTED: ' + canonical({
            'diagnostics':expected['diagnostics'], 'checks':expected['independent_failures']}))
    got, want = product_rows(actual, case), expected_rows(expected)
    if got != want:
        a = {canonical(row) for row in got}; b = {canonical(row) for row in want}
        raise AssertionError('X5_W_G_EVERY_MEMBER: ' + canonical({'extra':sorted(a-b), 'missing':sorted(b-a)}))
    axis = 0 if case['layout']['A'] == 'x' else 1
    if actual['seams'][axis] != sorted(expected['seams_a']) or actual['seams'][1-axis] != sorted(expected['seams_b']):
        raise AssertionError('X5_W_G_GLOBAL_SEAMS')
    marks = sorted({row['at'] for row in expected['members'] if row.get('mark_role') == 'mark'})
    if actual['marks'] != marks:
        raise AssertionError('X5_W_G_FIXED_MARKS')
    if expected['moved_a'] or expected['moved_b']:
        raise AssertionError('X5_W_NO_SEAM_RETREAT')
    main_axis = 1-axis
    low = min(q[main_axis] for q in case['outer']) + case['params']['w']
    high = max(q[main_axis] for q in case['outer']) - case['params']['w']
    for member in actual['members']:
        if member['kind'] in (1, 5) and (member['rect'][main_axis], member['rect'][main_axis+2]) != (low, high):
            raise AssertionError('X5_W_UNINTERRUPTED_MAIN_AND_SIDE')


def oriented(case, axis='x', a_start='min', b_start='min', shift=(0, 0)):
    result = deepcopy(case)
    if axis == 'y':
        result['outer'] = [[p[1], p[0]] for p in result['outer']]
        r = result['obstacles'][0]['rect']; result['obstacles'][0]['rect'] = [r[1], r[0], r[3], r[2]]
    result['layout'] = dict(A=axis, a_start=a_start, b_start=b_start)
    result['outer'] = [[p[0]+shift[0], p[1]+shift[1]] for p in result['outer']]
    result['obstacles'][0]['rect'] = [n+shift[i%2] for i, n in enumerate(result['obstacles'][0]['rect'])]
    return result


def sweep_cases():
    base = frozen_cases()['column_independent']
    # Complete cartesian domains; no accepted-case feedback chooses inputs.
    for room in ((3740, 3301), (3850, 3400), (4500, 4100)):
        for a0, width in ((1100, 100), (1200, 300), (1200, 450)):
            for b0 in (450, 600, 900, 1400, 1800):
                for height in (100, 250, 450):
                    case = deepcopy(base); case['outer'] = [[0,0],[room[0],0],list(room),[0,room[1]]]
                    case['obstacles'][0]['rect'] = [a0,b0,a0+width,b0+height]
                    for axis, start in (('x','min'), ('x','max'), ('y','min'), ('y','max')):
                        yield f'grid-{room[0]}-{room[1]}-{a0}-{width}-{b0}-{height}-{axis}-{start}', oriented(case, axis, start, 'min')
    # One-mm boundaries across a seam/main, a cap/mark, and min-piece clearance.
    for name, index, values in (
            ('main-contact', 0, range(901, 932)),
            ('min-piece-side', 0, range(979, 988)),
            ('cap-mark', 3, range(1054, 1115)),
            ('min-piece-cap', 2, range(1224, 1231))):
        for value in values:
            case = deepcopy(base); case['obstacles'][0]['rect'][index] = value
            yield f'one-mm-{name}-{value}', case
    for gap in (0, 1, 2, 3):
        for axis in ('x', 'y'):
            for a_start in ('min', 'max'):
                for b_start in ('min', 'max'):
                    case = deepcopy(base); case['params']['gap'] = gap
                    yield f'gap-{gap}-{axis}-{a_start}-{b_start}', oriented(case, axis, a_start, b_start, (-4000, 5000))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--probe', type=Path)
    args = parser.parse_args(); args.out.mkdir(parents=True, exist_ok=True)
    source_pins = verify_sources(); binary = args.probe or compile_probe(args.out)
    counter = Counter(); differences = []; begin = time.monotonic()
    with (args.out / 'cases.jsonl').open('w') as stream:
        for name, case in sweep_cases():
            actual = probe(binary, case); expected = evaluate(case)
            mismatch = None
            if actual['ok']:
                try:
                    assert_same(actual, expected, case)
                except AssertionError as error:
                    mismatch = str(error); differences.append(dict(name=name, input=case, error=mismatch))
            outcome = 'accepted' if actual['ok'] else 'refused'
            counter[outcome] += 1; counter['g_' + expected['status']] += 1
            if not actual['ok']:
                counter['refusal:' + actual['reason'].split(':')[0]] += 1
            row = dict(name=name, input=case, product=outcome, productCode=actual['code'],
                       productReason=actual['reason'], productCount=len(actual['members']) if actual['ok'] else None,
                       gStatus=expected['status'], gCount=len(expected['members']),
                       gDiagnostics=[d['code'] for d in expected['diagnostics']],
                       gChecks=[d['code'] for d in expected['independent_failures']],
                       productRowsSha256=hashlib.sha256(canonical(product_rows(actual,case)).encode()).hexdigest() if actual['ok'] else None,
                       gRowsSha256=hashlib.sha256(canonical(expected_rows(expected)).encode()).hexdigest(), mismatch=mismatch)
            stream.write(canonical(row)+'\n'); stream.flush()
    report = dict(schema='x5-column-w-g-scan/1', product='compiled pure W; no World validation',
                  sourcePins=source_pins, productHeaderSha256=hashlib.sha256((ROOT/HEADER).read_bytes()).hexdigest(),
                  cases=counter['accepted']+counter['refused'], counts=dict(sorted(counter.items())),
                  differences=differences, elapsedSeconds=round(time.monotonic()-begin,3),
                  acceptance=False, officialCiCost=False)
    (args.out/'summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(canonical(report)); return 1 if differences or not counter['accepted'] or not counter['refused'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
