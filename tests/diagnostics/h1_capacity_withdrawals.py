#!/usr/bin/env python3
"""H1 capacity contract withdrawals, using isolated sources and actual tests.

No checkout file is mutated. Native variants include the current real source
tree; the transport variants call the original WorkspaceViewTransport test.
This diagnostic emits raw runs, never official costs or acceptance receipts.
"""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def native_inputs():
    paths = {ROOT / 'current_geometry.c'}
    for name in ('geometry-core', 'geometry-app', 'geometry-templates', 'geometry-web'):
        paths.update(path for path in (ROOT / name).rglob('*')
                     if path.suffix in ('.c', '.h', '.inc') and 'vendor' not in path.parts)
    paths.update(ROOT.glob('*.h'))
    paths.update(ROOT.glob('*.inc'))
    return {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in sorted(paths)}


def probe(args):
    sys.path.insert(0, str(ROOT / 'tests'))
    module = importlib.import_module(args.module)
    if args.source_root:
        module.ROOT = args.source_root
    tests = unittest.defaultTestLoader.loadTestsFromName(args.case, module)
    result = unittest.TextTestRunner(verbosity=2).run(tests)
    value = {'tests': result.testsRun,
             'failures': [{'case': case.id(), 'traceback': trace} for case, trace in result.failures],
             'errors': [{'case': case.id(), 'traceback': trace} for case, trace in result.errors],
             'skips': len(result.skipped)}
    args.out.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if result.testsRun != 1 or result.errors or result.skipped:
        return 2
    return 0 if result.wasSuccessful() else 1


def call(command, folder, name, env=None):
    with (folder / (name + '.stdout')).open('wb') as stdout, (folder / (name + '.stderr')).open('wb') as stderr:
        result = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, env=env, timeout=120)
    return {'command': command, 'exit': result.returncode,
            'stdout': name + '.stdout', 'stderr': name + '.stderr'}


def run_phase(folder, module, case, marker, expected, *, source_root=None, binary=None):
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--probe',
               '--module', module, '--case', case, '--out', str(folder / 'result.json')]
    if source_root:
        command += ['--source-root', str(source_root)]
    env = dict(os.environ)
    if binary:
        env['GEOMETRY_TEST_BRIDGE'] = str(binary)
    row = call(command, folder, 'test', env)
    row['result'] = json.loads((folder / 'result.json').read_text(encoding='utf-8'))
    value = row['result']
    if row['exit'] != expected or value['tests'] != 1 or value['errors'] or value['skips']:
        raise RuntimeError('Unexpected test/setup outcome: ' + str(folder))
    if expected and (len(value['failures']) != 1 or marker not in value['failures'][0]['traceback']):
        raise RuntimeError('Withdrawal did not reach its named assertion: ' + str(folder))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--probe', action='store_true')
    parser.add_argument('--module')
    parser.add_argument('--case')
    parser.add_argument('--source-root', type=Path)
    parser.add_argument('--transport-only', action='store_true')
    parser.add_argument('--baseline-bridge', type=Path)
    args = parser.parse_args()
    if args.probe:
        return probe(args)
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        raise SystemExit('Output must be empty; preserve earlier raw runs')
    closure = native_inputs() if not args.transport_only else None
    report = {'acceptance': False, 'native_source_sha256':
              digest(json.dumps(closure, sort_keys=True).encode()) if closure else None,
              'results': []}
    bridge = ROOT / 'geometry-web/web_bridge.c'
    transport = ROOT / 'geometry-web/workspace_view_transport.py'
    originals = {str(path.relative_to(ROOT)): path.read_bytes() for path in (bridge, transport)}
    build_original = None
    if args.baseline_bridge and not args.transport_only:
        sys.path.insert(0, str(ROOT / 'tests'))
        import binaries
        build_original = Path(binaries.require_fresh('bridge', args.baseline_bridge))
    mutations = []
    if not args.transport_only:
        mutations += [
            ('H1_LINE_CODE', bridge,
             b'        if(g_fs_diagnostic==FS_DIAGNOSTIC_CAPACITY)fputs(",\\"code\\":\\"CAPACITY\\"",stdout);',
             b'        /* deliberate withdrawal of structured capacity code */',
             'test_h1_capacity_contract',
             'NativeCapacityContract.test_capacity_code_and_refusal_leave_definition_revision_and_ids_unchanged',
             'H1_LINE_CAPACITY_CODE'),
            ('H1_LINE_RESET', bridge,
             b'    /* Each line owns its classification, including parser early returns. */\n    g_fs_diagnostic=FS_DIAGNOSTIC_INVALID;',
             b'    /* deliberate withdrawal of per-line diagnostic reset */',
             'test_h1_capacity_contract',
             'NativeCapacityContract.test_capacity_diagnostic_is_reset_before_each_line',
             'H1_LINE_CAPACITY_NOT_STICKY'),
        ]
    mutations += [
        ('R11-V10-transport-root-capacity', transport,
         b"        maximum = declaration['workspace_view']['maxHiddenRoots']", b'        maximum = 160',
         'test_workspace_view', 'WorkspaceViewTransport.test_declared_root_capacity_supports_512_timber_world',
         'KILLER[transport_root_capacity]'),
        ('V1_W07_PYTHON_HIDDEN_LIMIT', transport,
         b"        maximum = declaration['workspace_view']['maxHiddenRoots']", b'        maximum = 608',
         'test_workspace_view', 'WorkspaceViewTransport.test_declared_root_capacity_supports_512_timber_world',
         'KILLER[transport_root_capacity]'),
    ]
    for name, path, old, new, module, case, marker in mutations:
        relative = str(path.relative_to(ROOT))
        original = originals[relative]
        if original.count(old) != 1:
            raise RuntimeError(name + ': source anchor must occur exactly once')
        folder = args.out / name
        folder.mkdir()
        row = {'name': name, 'file': relative, 'marker': marker, 'phases': []}
        native = path == bridge
        for phase, source, want in [('before', original, 0), ('withdrawn', original.replace(old, new, 1), 1),
                                    ('restored', original, 0)]:
            directory = folder / phase
            directory.mkdir()
            if native:
                source_path = directory / 'web_bridge.c'
                source_path.write_bytes(source)
                if phase == 'withdrawn' or build_original is None:
                    binary = directory / ('bridge.exe' if os.name == 'nt' else 'bridge')
                    command = [*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-O2',
                               '-I', str(ROOT / 'geometry-web'), str(source_path), '-lm', '-o', str(binary)]
                    build = call(command, directory, 'build')
                    if build['exit']:
                        raise RuntimeError('Compilation is not a product red: ' + str(directory))
                    if phase != 'withdrawn':
                        build_original = binary
                else:
                    binary = build_original
                result = run_phase(directory, module, case, marker, want, binary=binary)
                result['binary_sha256'] = digest(binary.read_bytes())
                result['binary'] = str(binary)
            else:
                source_root = directory / 'source'
                source_path = source_root / relative
                source_path.parent.mkdir(parents=True)
                source_path.write_bytes(source)
                result = run_phase(directory, module, case, marker, want, source_root=source_root)
            result.update(phase=phase, source_sha256=digest(source))
            row['phases'].append(result)
        report['results'].append(row)
        (args.out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(name, [phase['exit'] for phase in row['phases']], flush=True)
    for relative, original in originals.items():
        if (ROOT / relative).read_bytes() != original:
            raise RuntimeError('Product source changed during run: ' + relative)
    if closure is not None and native_inputs() != closure:
        raise RuntimeError('Native include sources changed during run; discard mixed-source results')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
