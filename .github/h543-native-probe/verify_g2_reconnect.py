#!/usr/bin/env python3
"""G2-6 on H1 reconnect: real bridge withdrawals, never formal CI evidence.

The supplied baseline already implements G2-6. Red runs withdraw one existing
guard in an isolated translation unit. The checkout's product is never changed.
"""
import argparse
import fcntl
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import shlex
import subprocess
import sys
import time
import unittest

CASE = 'WholeHouseGuides.test_V1_limit_plus_one_refuses_atomically_and_slot_remains_editable'
CODE = b'        if(g_fs_diagnostic==FS_DIAGNOSTIC_CAPACITY)fputs(",\\"code\\":\\"CAPACITY\\"",stdout);'
RESET = b'    /* Each line owns its classification, including parser early returns. */\n    g_fs_diagnostic=FS_DIAGNOSTIC_INVALID;'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def native_inputs(root):
    paths = {root / 'current_geometry.c', *root.glob('*.h'), *root.glob('*.inc')}
    for name in ('geometry-core', 'geometry-app', 'geometry-templates', 'geometry-web'):
        paths.update(p for p in (root / name).rglob('*')
                     if p.suffix in ('.c', '.h', '.inc') and 'vendor' not in p.parts)
    return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in sorted(paths)}


def call(argv, root, directory, name, env, input_data=None):
    started = time.time()
    try:
        proc = subprocess.run(argv, cwd=root, capture_output=True, input=input_data, env=env, timeout=120)
    except subprocess.TimeoutExpired as exc:
        (directory / (name + '.stdout')).write_bytes(exc.stdout or b'')
        (directory / (name + '.stderr')).write_bytes(exc.stderr or b'')
        save(directory / (name + '.json'), {'argv': argv, 'cwd': str(root), 'timeout': 120,
                                           'result': 'blocked_not_product_red'})
        raise
    (directory / (name + '.stdout')).write_bytes(proc.stdout)
    (directory / (name + '.stderr')).write_bytes(proc.stderr)
    result = {'argv': argv, 'cwd': str(root), 'exit': proc.returncode,
              'elapsed_seconds': time.time() - started,
              'environment': {k: env[k] for k in ('LANG', 'GEOMETRY_TEST_BRIDGE') if k in env},
              'stack_limit_bytes': resource.getrlimit(resource.RLIMIT_STACK)[0],
              'stdout': name + '.stdout', 'stdout_sha256': sha(proc.stdout),
              'stderr': name + '.stderr', 'stderr_sha256': sha(proc.stderr)}
    save(directory / (name + '.json'), result)
    return result, proc.stdout, proc.stderr


def probe(args):
    sys.path[:0] = [str(args.root / 'tests'), str(args.root)]
    module = importlib.import_module('test_v1_guide_capacity')
    suite = unittest.defaultTestLoader.loadTestsFromName(CASE, module)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    data = {'tests': result.testsRun,
            'failures': [{'case': t.id(), 'traceback': trace} for t, trace in result.failures],
            'errors': [{'case': t.id(), 'traceback': trace} for t, trace in result.errors],
            'skipped': len(result.skipped)}
    save(args.out, data)
    return 2 if result.testsRun != 1 or result.errors or result.skipped else (0 if result.wasSuccessful() else 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline-bridge', type=Path)
    parser.add_argument('--compile-lock', type=Path, default=Path('/tmp/geo-reconnect-fa63/compile.lock'))
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    args.root = args.root.resolve()
    args.out = args.out.resolve()
    if args.probe:
        return probe(args)
    if not args.baseline_bridge:
        parser.error('--baseline-bridge required')
    args.baseline_bridge = args.baseline_bridge.resolve()
    _, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if hard != resource.RLIM_INFINITY and hard < 16777216:
        raise RuntimeError('16 MiB stack unavailable; setup failure is not product red')
    resource.setrlimit(resource.RLIMIT_STACK, (16777216, hard))
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        raise RuntimeError('Output must be empty; preserve earlier raw runs')
    root = args.root
    source = (root / 'geometry-web/web_bridge.c').read_bytes()
    test = (root / 'tests/test_v1_guide_capacity.py').read_bytes()
    closure = native_inputs(root)
    for anchor in (CODE, RESET):
        if source.count(anchor) != 1:
            raise RuntimeError('Source anchor must occur exactly once')
    sys.path[:0] = [str(root / 'tests'), str(root)]
    import binaries
    actual = Path(binaries.require_fresh('bridge', args.baseline_bridge))
    if actual.resolve() != args.baseline_bridge:
        raise RuntimeError('Freshness resolver selected another binary')
    env = dict(os.environ, LANG='C.UTF-8')
    report = {'acceptance': False, 'product_patch_required': False,
              'explanation': 'H1 P3 already supplies both G2-6 guards; all red runs are named withdrawals, not current-baseline defects.',
              'baseline_bridge': str(actual), 'baseline_binary_sha256': sha(actual.read_bytes()),
              'web_bridge_sha256': sha(source), 'v1_test_sha256': sha(test),
              'native_inputs': closure, 'builds': [], 'runs': [], 'suites': []}
    bins = {'baseline': actual}
    mutations = {
        'G2_LINE_CODE': (CODE, b'        /* G2 diagnostic: code deliberately withdrawn. */'),
        'G2_LINE_RESET': (RESET, b'    /* G2 diagnostic: reset deliberately withdrawn. */'),
    }
    for name, (old, new) in mutations.items():
        directory = args.out / name
        directory.mkdir()
        private = directory / 'web_bridge.c'
        private.write_bytes(source.replace(old, new, 1))
        binary = directory / 'bridge'
        argv = [*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-O2',
                '-I', str(root / 'geometry-web'), str(private), '-lm', '-o', str(binary)]
        args.compile_lock.parent.mkdir(parents=True, exist_ok=True)
        with args.compile_lock.open('a+b') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            build, _, _ = call(argv, root, directory, 'build', env)
        build.update(name=name, source_sha256=sha(private.read_bytes()))
        report['builds'].append(build)
        save(args.out / 'report.json', report)
        if build['exit']:
            raise RuntimeError('Compilation blocked, not product red: ' + name)
        bins[name] = binary
    phases = [
        ('first-red-code-withdrawn', 'G2_LINE_CODE', 1, 'G2_LINE_GUIDE_CAPACITY_CODE'),
        ('restored-green', 'baseline', 0, None),
        ('code-withdrawn', 'G2_LINE_CODE', 1, 'G2_LINE_GUIDE_CAPACITY_CODE'),
        ('code-restored', 'baseline', 0, None),
        ('reset-withdrawn', 'G2_LINE_RESET', 1, 'G2_LINE_GUIDE_DIAGNOSTIC_DOES_NOT_LEAK'),
        ('reset-restored', 'baseline', 0, None),
    ]
    for name, binary_name, expected, marker in phases:
        directory = args.out / name
        directory.mkdir()
        binary = bins[binary_name]
        phase_env = dict(env, GEOMETRY_TEST_BRIDGE=str(binary))
        argv = [sys.executable, '-B', str(Path(__file__).resolve()), '--root', str(root),
                '--out', str(directory / 'result.json'), '--probe']
        row, _, _ = call(argv, root, directory, 'test', phase_env)
        data = json.loads((directory / 'result.json').read_text(encoding='utf-8'))
        row.update(name=name, binary_sha256=sha(binary.read_bytes()), result=data, expected_exit=expected)
        report['runs'].append(row)
        save(args.out / 'report.json', report)
        if row['exit'] != expected or data['tests'] != 1 or data['errors'] or data['skipped']:
            raise RuntimeError('Unexpected setup/test outcome: ' + name)
        if expected and (len(data['failures']) != 1 or marker not in data['failures'][0]['traceback']):
            raise RuntimeError('Red did not reach named assertion: ' + name)
        print(name, row['exit'], marker or 'OK', flush=True)
    report['withdrawals'] = [
        {'name': 'G2_LINE_CODE', 'phases': ['restored-green', 'code-withdrawn', 'code-restored'], 'exits': [0, 1, 0]},
        {'name': 'G2_LINE_RESET', 'phases': ['code-restored', 'reset-withdrawn', 'reset-restored'], 'exits': [0, 1, 0]},
    ]
    for suite in ('test_v1_guide_capacity', 'test_v1_guide_import', 'test_h1_capacity_contract', 'test_reference_contract'):
        argv = [sys.executable, '-B', 'tests/_unittest_runner.py', 'tests/' + suite + '.py',
                '--json-out', str(args.out / (suite + '-child.json')), '--log', str(args.out / (suite + '-child.log'))]
        row, _, _ = call(argv, root, args.out, suite, dict(env, GEOMETRY_TEST_BRIDGE=str(actual)))
        row['suite'] = suite
        report['suites'].append(row)
        save(args.out / 'report.json', report)
        if row['exit']:
            raise RuntimeError('Affected suite failed: ' + suite)
        print(suite, row['exit'], flush=True)
    commands = ['reset', 'line surface 101 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301',
                'line spec retained 100', 'line spec replacement 200']
    commands += [f'line guide {i} 101 u spec:retained' for i in range(1, 129)]
    commands += ['line guide 129 101 u spec:retained', 'line guide not-an-id 101 u spec:retained',
                 'line guide 128 101 u spec:replacement', 'line # empty command', 'line nonsense', 'dump', 'newid']
    command_data = ('\n'.join(commands) + '\n').encode()
    (args.out / 'byte-comparison.input').write_bytes(command_data)
    pair = {}
    for name, binary in [('code-withdrawn-bytes', bins['G2_LINE_CODE']), ('restored-bytes', actual)]:
        row, stdout, stderr = call([str(binary)], root, args.out, name, env, command_data)
        if row['exit']:
            raise RuntimeError('Raw-byte bridge run failed: ' + name)
        pair[name] = stdout, stderr
    left, right = pair['code-withdrawn-bytes'][0].splitlines(), pair['restored-bytes'][0].splitlines()
    if len(left) != len(commands) or len(right) != len(commands):
        raise RuntimeError('One JSON response per command required')
    successes, changed = 0, []
    for index, (a, b) in enumerate(zip(left, right)):
        if json.loads(a).get('ok'):
            successes += 1
            if a != b:
                raise RuntimeError('Successful response bytes changed: ' + str(index))
        if a != b:
            if commands[index] != 'line guide 129 101 u spec:retained' or b.replace(b',"code":"CAPACITY"', b'') != a:
                raise RuntimeError('Unexpected refusal-byte change: ' + str(index))
            changed.append({'command': commands[index], 'before_bytes': len(a), 'after_bytes': len(b)})
    if len(changed) != 1 or pair['code-withdrawn-bytes'][1] != pair['restored-bytes'][1]:
        raise RuntimeError('Exactly one capacity-code change expected; stderr must remain equal')
    report['byte_comparison'] = {'commands': len(commands), 'identical_successes': successes,
                                 'differences': changed, 'stderr_identical': True}
    if native_inputs(root) != closure or (root / 'geometry-web/web_bridge.c').read_bytes() != source:
        raise RuntimeError('Native source changed during evidence run')
    if (root / 'tests/test_v1_guide_capacity.py').read_bytes() != test:
        raise RuntimeError('Test source changed during evidence run')
    save(args.out / 'report.json', report)
    print(json.dumps(report['byte_comparison'], ensure_ascii=False), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
