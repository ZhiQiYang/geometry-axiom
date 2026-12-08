#!/usr/bin/env python3
"""W8 bounded native measurements and work-count probe, independent of X7.

The official binary supplies timing. A separately compiled observer supplies
actual full-validator counts only; its timings are never used as samples.
All output directories must be new. No shared binary cache is written.

Reproduce with --bridge <fresh official bridge> --out <new directory>
--repeats 5. Use --observer-only and --skip-observer for separate serial runs.
The observer invariant is <= 3 full validations for one batch preview and
exactly 1 for confirm, independent of N = 1, 2, 4, 8. Fixed-total cases keep
56 members but change the number of hosts and seam topology; they bound the
observed partitioning cost, rather than isolating a mathematically identical
validation workload. Per-face cases retain 7 members and grow the final World.
Their timings include the pre-existing whole-World validation cost V(M).
Neither a batch/serial speed ratio nor 5 noisy samples prove V(M) is linear.
The 8 x 64 capacity fixture has complete placed members, not unplaced padding,
and is a diagnostic strip layout, not X7's representative five-room house.
One extra observer-only 2 x 33 rectangular case covers the nonempty mark path.
Proposed budgets are calibration output for a later independent run only.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import selectors
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
PARAMETERS = {'panelWidth': 915, 'panelLength': 1830, 'gap': 2,
              'timberWidth': 27, 'timberDepth': 33, 'maxSecondarySpacing': 367}


def require(value, marker, detail=None):
    if not value:
        error = AssertionError(marker + (': ' + str(detail) if detail is not None else ''))
        error.w8_assertion = marker
        raise error


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def ensure_stack():
    if sys.platform.startswith('linux'):
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        if soft != resource.RLIM_INFINITY and soft < 16 * 1024 * 1024:
            resource.setrlimit(resource.RLIMIT_STACK, (16 * 1024 * 1024, hard))


class Dialogue:
    def __init__(self, bridge, directory):
        directory.mkdir(parents=True, exist_ok=False)
        self.directory = directory
        self.rows = []
        self.buffer = b''
        self.stderr = (directory / 'bridge.stderr').open('xb')
        self.stdout = (directory / 'bridge.stdout').open('xb')
        self.stdin = (directory / 'bridge.stdin').open('xb')
        ensure_stack()
        self.process = subprocess.Popen([str(bridge)], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=self.stderr, bufsize=0)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        try:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
            self.stderr.close()
            self.stdout.close()
            self.stdin.close()
            self.selector.close()
            self.process.stdout.close()
            write_json(self.directory / 'dialogue.json', {
                'exitCode': self.process.returncode,
                'stderrBytes': (self.directory / 'bridge.stderr').stat().st_size,
                'rows': self.rows})
            if kind is None:
                require(self.process.returncode == 0, 'W8_CHILD_EXIT', self.process.returncode)
                require((self.directory / 'bridge.stderr').stat().st_size == 0,
                        'W8_STDERR_EMPTY', self.directory)
        finally:
            if self.process.poll() is None:
                self.process.kill()

    def command(self, text, operation=None):
        require('\n' not in text and '\r' not in text, 'W8_ONE_COMMAND_LINE')
        request = (text + '\n').encode()
        self.stdin.write(request)
        self.stdin.flush()
        started = time.perf_counter_ns()
        self.process.stdin.write(request)
        self.process.stdin.flush()
        deadline = time.monotonic() + 30
        while b'\n' not in self.buffer:
            remaining = deadline - time.monotonic()
            require(remaining > 0 and self.selector.select(remaining), 'W8_COMMAND_DEADLINE', text)
            block = os.read(self.process.stdout.fileno(), 65536)
            require(bool(block), 'W8_CHILD_PROTOCOL_EOF', text)
            self.buffer += block
        line, self.buffer = self.buffer.split(b'\n', 1)
        ended = time.perf_counter_ns()
        self.stdout.write(line + b'\n')
        self.stdout.flush()
        parsed = time.perf_counter_ns()
        value = json.loads(line)
        finished = time.perf_counter_ns()
        row = {'command': text, 'operation': operation,
               'wireMs': (ended - started) / 1e6, 'jsonParseMs': (finished - parsed) / 1e6,
               'replyBytes': len(line) + 1, 'replySha256': digest(line + b'\n')}
        self.rows.append(row)
        return value

    def ok(self, text, operation=None):
        result = self.command(text, operation)
        require(result.get('ok') is True, 'W8_NATIVE_ACCEPTED', {'command': text, 'reply': result})
        return result

    def packet(self, command, value, operation=None):
        path = self.directory / ('request-%04d.json' % len(self.rows))
        write_json(path, value)
        return self.ok(command + ' ' + str(path), operation)


def seed(d, count, members, rectangle=None):
    """Complete low-mark rectangles, not X7's representative house fixture.

    For a 200 mm short axis, k main seams + four intact perimeter members
    give k+4 members. The maximum long-axis seam count remains below 64.
    """
    require(1 <= count <= 8 and 4 <= members <= 64, 'W8_FIXTURE_BOUNDS')
    d.ok('reset')
    ids = d.ok('newid ' + str(count))['surfaces']
    require(len(ids) == count and len(set(ids)) == count, 'W8_NATIVE_SURFACE_IDS')
    width, height = rectangle or (917 * (members - 4) + 200, 200)
    for index, identifier in enumerate(ids):
        d.ok(f'line surface {identifier} origin {index * 100000} 0 2500 u +x v +y '
             f'outline 0,0 {width},0 {width},{height} 0,{height}')
    revision = d.ok('engineering-read')['revision']
    result = d.packet('engineering-preview', {
        'schema': 'engineering-transaction/1', 'expectedRevision': revision,
        'operations': [
            {'op': 'publish-material', 'value': {
                'id': 'w8-board', 'version': 1, 'name': 'W8 explicit panel',
                'kind': 'panel', 'width': 915, 'length': 1830, 'thickness': '6'}},
            {'op': 'put-parameter', 'value': {
                'id': 90, 'name': 'W8 explicit support',
                'fields': [{'id': 1, 'name': 'X', 'type': 'dimension', 'input': '8'}]}}
        ]})
    require(result['preview']['valid'], 'W8_FIXTURE_SOURCE_VALID')
    d.ok('engineering-confirm ' + str(result['preview']['token']))
    return ids


def read_face(d, identifier):
    r = d.packet('framing-template-read', {'schema': 'framing-template-read/1',
                                          'boundaryId': identifier})
    return r, {'boundaryId': identifier, 'on': identifier,
               'template': {key: r['generator'][key] for key in ('id', 'version', 'policyFingerprint')},
               'parameters': deepcopy(PARAMETERS),
               'layout': {'corner': 'min-min', 'lengthAlong': 'v'},
               'material': {'boundary': 'rc', 'timber': 'literal'},
               'sources': {'panel': {'id': 'w8-board', 'version': 1},
                           'threshold': {'parameterId': 90, 'fieldId': 1}}}


def envelope(read):
    return {'expectedRevision': read['revision'], 'contextKey': read['contextKey'],
            'definitionFingerprint': read['definitionFingerprint']}


def canonical_members(preview):
    result = []
    for member in preview['members']:
        value = {key: deepcopy(member[key]) for key in ('kind', 'role', 'rect', 'length', 'A', 'B', 'geometry')}
        # The value comparison is independent of the candidate-local host id.
        # Origin, three axes, dimensions, direction and local footprint stay.
        del value['geometry']['surface']
        result.append(value)
    return result


def sample(bridge, directory, n, members, batch, observer=False, rectangle=None):
    with Dialogue(bridge, directory) as d:
        ids = seed(d, n, members, rectangle)
        before = d.ok('dump')['text']
        work = None
        if batch:
            faces = []
            for identifier in ids:
                r, face = read_face(d, identifier)
                faces.append(face)
            request = {'schema': 'framing-template-batch-generate/1', **envelope(r), 'faces': faces}
            if observer:
                d.ok('w8-work-reset')
            result = d.packet('framing-template-batch-preview', request, 'preview')
            require(result['preview']['valid'], 'W8_BATCH_VALID', result)
            require([row['memberCount'] for row in result['preview']['faces']] == [members] * n,
                    'W8_COMPLETE_FACE_COUNTS', result['preview'])
            require(result['preview']['totalMembers'] == n * members, 'W8_COMPLETE_TOTAL_COUNT')
            if observer:
                work = {'preview': d.ok('w8-work')['full']}
                require(1 <= work['preview'] <= 3, 'W8_PREVIEW_FULL_VALIDATIONS_BOUNDED', work)
            require(d.ok('dump')['text'] == before, 'W8_MEASURE_PREVIEW_ZERO_WRITE')
            if observer:
                d.ok('w8-work-reset')
            committed = d.ok(f'framing-template-batch-confirm {result["preview"]["token"]} {result["ownerKey"]}', 'confirm')
            require(committed['history_changed'], 'W8_MEASURE_ONE_HISTORY')
            if observer:
                work['confirm'] = d.ok('w8-work')['full']
                require(work['confirm'] == 1, 'W8_CONFIRM_FULL_VALIDATION_RETAINED', work)
            previews = [row['preview'] for row in result['preview']['faces']]
        else:
            previews = []
            for identifier in ids:
                r, face = read_face(d, identifier)
                result = d.packet('framing-template-preview', {
                    'schema': 'framing-template-generate/1', **envelope(r), **face}, 'preview')
                require(result['preview']['valid'] and len(result['preview']['members']) == members,
                        'W8_SERIAL_COMPLETE_FACE_COUNT', result)
                previews.append(result['preview'])
                d.ok(f'framing-template-confirm {result["preview"]["token"]} {result["ownerKey"]}', 'confirm')
        after = d.ok('dump')['text']
        require(after != before, 'W8_MEASURE_COMMITTED')
        if batch:
            d.ok('line undo', 'undo')
            require(d.ok('dump')['text'] == before, 'W8_MEASURE_ONE_UNDO_ALL_FACES')
            d.ok('line redo', 'redo')
            require(d.ok('dump')['text'] == after, 'W8_MEASURE_ONE_REDO_ALL_FACES')
        (directory / 'before.scene').write_text(before, encoding='utf-8', newline='\n')
        (directory / 'after.scene').write_text(after, encoding='utf-8', newline='\n')
        operations = {op: sum(row['wireMs'] for row in d.rows if row['operation'] == op)
                      for op in ('preview', 'confirm')}
        return {'directory': str(directory), 'n': n, 'perFaceMembers': members,
                'totalMembers': n * members, 'mode': 'batch' if batch else 'serial',
                'markCount': sum(len(p['marks']) for p in previews),
                'operationsMs': operations, 'work': work,
                'beforeSha256': digest(before.encode()), 'afterSha256': digest(after.encode()),
                'previews': [canonical_members(p) for p in previews]}


def replace_once(path, old, new):
    data = path.read_bytes()
    require(data.count(old) == 1, 'W8_OBSERVER_EXACT_SOURCE_SITE', path)
    path.write_bytes(data.replace(old, new))


def build_observer(directory):
    sys.path.insert(0, str(ROOT))
    from tests.test_geo261_wood_world_validation import copy_product_closure
    source = copy_product_closure(ROOT / 'geometry-web/web_bridge.c', directory)
    source.write_bytes(b'static unsigned long long g_w8_full;\n' + source.read_bytes())
    replace_once(directory / 'current_geometry.c',
                 b"    (void)world;\r\n    g_revalidate_error[0] = '\\0';",
                 b"    (void)world;\r\n    ++g_w8_full;\r\n    g_revalidate_error[0] = '\\0';")
    replace_once(source, b'        } else if (strcmp(line, "dump") == 0) {',
                 b'        } else if (strcmp(line, "w8-work-reset") == 0) {\n'
                 b'            g_w8_full=0; puts("{\\"ok\\":true}");\n'
                 b'        } else if (strcmp(line, "w8-work") == 0) {\n'
                 b'            printf("{\\"ok\\":true,\\"full\\":%llu}\\n",g_w8_full);\n'
                 b'        } else if (strcmp(line, "dump") == 0) {')
    executable = directory / 'observer-bridge'
    command = [os.environ.get('CC', 'cc'), '-std=c11', '-O2', str(source), '-lm', '-o', str(executable)]
    compiled = subprocess.run(command, capture_output=True, timeout=180)
    (directory / 'compile.stdout').write_bytes(compiled.stdout)
    (directory / 'compile.stderr').write_bytes(compiled.stderr)
    write_json(directory / 'compile.json', {'argv': command, 'exitCode': compiled.returncode})
    require(compiled.returncode == 0, 'W8_OBSERVER_COMPILES', compiled.stderr.decode(errors='replace'))
    return executable


def inspect_binary(bridge):
    sys.path.insert(0, str(ROOT / 'tests'))
    import binaries
    result = binaries.inspect_one(binaries.BY_NAME['bridge'], path=bridge).as_dict()
    require(result['state'] == 'fresh', 'W8_OFFICIAL_BINARY_FRESH', result)
    return result


def stats(values):
    require(all(math.isfinite(x) and x >= 0 for x in values), 'W8_FINITE_TIMES')
    return {'samples': values, 'minMs': min(values), 'medianMs': statistics.median(values),
            'p95NearestRankMs': sorted(values)[math.ceil(len(values) * .95) - 1], 'maxMs': max(values),
            'proposedUpperMs': max(25, math.ceil((max(values) * 3 + 5) / 5) * 5)}


def cpu_model():
    source = Path('/proc/cpuinfo')
    if source.is_file():
        return next((line.partition(':')[2].strip() for line in source.read_text().splitlines()
                     if line.startswith('model name')), 'unconfirmed')
    return platform.processor() or 'unconfirmed'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bridge', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--observer-only', action='store_true')
    parser.add_argument('--skip-observer', action='store_true')
    args = parser.parse_args()
    require(1 <= args.repeats <= 5, 'W8_BOUNDED_REPEATS')
    require(not args.out.exists(), 'W8_NEW_OUTPUT_DIRECTORY')
    args.out.mkdir(parents=True)
    cases = [('scaled-%d' % n, n, 7) for n in (1, 2, 4, 8)] + [
        ('fixed56-%d' % n, n, 56 // n) for n in (1, 2, 4, 8)] + [('capacity512', 8, 64)]
    report = {'schema': 'w8-native-measurement/1', 'acceptance': False, 'status': 'running',
              'argv': sys.argv, 'platform': platform.platform(), 'cpu': cpu_model(), 'repeats': args.repeats,
              'method': {'clock': 'perf_counter_ns',
                         'wire': 'write+flush through complete JSON line; parse separately recorded',
                         'cold': 'fresh bridge per sample; first and slow samples retained',
                         'serial': 'same initial World, same ordered faces, existing single-face preview+confirm',
                         'fixtures': 'complete low-mark strip rectangles; not the X7 representative house',
                         'budget': 'proposal only: max(25,ceil((maxMs*3+5)/5)*5); not an acceptance claim',
                         'observer': 'separate binary; full-validator entry count; no observer timing included'},
              'binary': None, 'cases': [], 'observer': [], 'failure': None}
    try:
        args.bridge = args.bridge.resolve()
        report['binary'] = inspect_binary(args.bridge)
        report['binarySha256'] = digest(args.bridge.read_bytes())
        if not args.skip_observer:
            observer = build_observer(args.out / 'observer-source')
            for label, n, members in cases:
                result = sample(observer, args.out / 'observer-raw' / label, n, members, True, True)
                report['observer'].append({'key': label, 'n': n, 'totalMembers': n * members, 'work': result['work']})
                print('W8_WORK', label, json.dumps(result['work']), flush=True)
            marked = sample(observer, args.out / 'observer-raw' / 'marked66', 2, 33, True,
                            True, rectangle=(3740, 2000))
            require(marked['markCount'] > 0, 'W8_MARKED_OBSERVER_EXERCISES_MARKS')
            report['observer'].append({'key': 'marked66', 'n': 2, 'totalMembers': 66,
                                       'markCount': marked['markCount'], 'work': marked['work']})
            print('W8_WORK marked66', json.dumps(report['observer'][-1]), flush=True)
        if not args.observer_only:
            for label, n, members in cases:
                case = {'key': label, 'n': n, 'perFaceMembers': members, 'totalMembers': n * members,
                        'samples': [], 'operations': {}}
                report['cases'].append(case)
                for iteration in range(args.repeats):
                    pair = {}
                    # Alternate order; neither variant always follows a warm baseline.
                    for batch in ((False, True) if iteration % 2 == 0 else (True, False)):
                        mode = 'batch' if batch else 'serial'
                        pair[mode] = sample(args.bridge, args.out / 'raw' / f'{label}-{iteration}-{mode}', n, members, batch)
                    require(pair['batch']['beforeSha256'] == pair['serial']['beforeSha256'], 'W8_SAME_INITIAL_WORLD')
                    require(pair['batch']['previews'] == pair['serial']['previews'], 'W8_MEASURE_PER_FACE_EQUALS_SINGLE')
                    require(pair['batch']['afterSha256'] == pair['serial']['afterSha256'], 'W8_MEASURE_FINAL_DEFINITIONS_EQUAL')
                    for value in pair.values():
                        del value['previews']
                    case['samples'].append(pair)
                    write_json(args.out / 'partial-report.json', report)
                    print('W8_SAMPLE', label, iteration, 'geometry=PASS bytes=PASS children=0', flush=True)
                for mode in ('batch', 'serial'):
                    case['operations'][mode] = {operation: stats([p[mode]['operationsMs'][operation] for p in case['samples']])
                                                for operation in ('preview', 'confirm')}
                case['medianRatiosBatchOverSerial'] = {
                    operation: case['operations']['batch'][operation]['medianMs'] / case['operations']['serial'][operation]['medianMs']
                    for operation in ('preview', 'confirm')}
        report['status'] = 'measured' if not args.observer_only else 'work-count-verified'
    except BaseException as error:
        report['status'] = 'failed'
        report['failure'] = {'type': type(error).__name__, 'message': str(error),
                             'assertion': getattr(error, 'w8_assertion', None)}
        raise
    finally:
        write_json(args.out / 'report.json', report)


if __name__ == '__main__':
    main()
