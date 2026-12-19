"""Issue #509: isolated, named product withdrawals with real native assertions.

No product file in the working tree is modified. A restored run reuses the
baseline executable only after the complete restored include closure matches
its compiled source manifest byte for byte. Compile/setup errors, skips and
timeouts are never counted as assertion failures.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
import unittest


ROOT = Path(__file__).resolve().parents[2]
THREE_FACES = 'test_v1_guide_capacity.WholeHouseGuides.test_V1_three_faces_cancel_commit_history_and_cold_open'
DIRECT_LIMIT = 'test_v1_guide_capacity.WholeHouseGuides.test_V1_limit_plus_one_refuses_atomically_and_slot_remains_editable'
FRAMING_LIMIT = 'test_v1_guide_capacity.WholeHouseGuides.test_V1_full_guides_reports_capacity_before_framing_and_keeps_world'
IMPORT_LIMIT = 'test_v1_guide_import.GuideImportCapacity.test_V1_import_129_refuses_without_stale_diagnostic_or_history'
WITHDRAWALS = (
    ('V1_W01_KERNEL16', 'geometry-core/kernel/guides.h',
     '#define GEO_GUIDE_CAPACITY 128', '#define GEO_GUIDE_CAPACITY 16',
     THREE_FACES, 'V1_FULL_FACE_3_ACCEPTED'),
    ('V1_W02_HOST16', 'current_geometry.c',
     '#define WORLD_MAX_GUIDES      GEO_GUIDE_CAPACITY', '#define WORLD_MAX_GUIDES      16',
     THREE_FACES, 'V1_FULL_FACE_3_ACCEPTED'),
    ('V1_W03_GUIDE_MESSAGE', 'geometry-core/references.inc',
     'scene_guide_capacity_error(p,n,geo_guides_count(&w->geo.guide_lines),WORLD_MAX_GUIDES);',
     'scene_error(p,n,"D6: guide capacity exceeded");',
     DIRECT_LIMIT, 'V1_CAPACITY_ACTIONABLE_DIAGNOSTIC'),
    ('V1_W04_FRAMING_CLASS', 'geometry-web/framing_template_bridge.inc',
     'if(geo_guides_count(&w->geo.guide_lines)+c->plan.mark_count>WORLD_MAX_GUIDES){\n        c->failure_code="CAPACITY";',
     'if(geo_guides_count(&w->geo.guide_lines)+c->plan.mark_count>WORLD_MAX_GUIDES){\n        c->failure_code="NATIVE_INVALID";',
     FRAMING_LIMIT, 'V1_CAPACITY_IS_NOT_GEOMETRY_INVALID'),
    ('V1_W05_IMPORT_CLASS', 'geometry-web/scene-import-bridge.inc',
     'if(g_fs_diagnostic==FS_DIAGNOSTIC_CAPACITY)eng_bridge_capacity_error(scene_last_error());',
     'if(false)eng_bridge_capacity_error(scene_last_error());',
     IMPORT_LIMIT, 'V1_IMPORT_CAPACITY_CLASSIFICATION'),
    ('V1_W06_IMPORT_RESET', 'geometry-web/scene-import-bridge.inc',
     'g_fs_diagnostic=FS_DIAGNOSTIC_INVALID;', '/* withdrawn diagnostic reset */',
     IMPORT_LIMIT, 'V1_IMPORT_DIAGNOSTIC_RESET'),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def closure(root, cc='cc', receipt=None):
    # The compiler selects active includes using the same language and source
    # options as the actual build. Do not guess guarded public-header paths.
    command = [cc, '-std=c11', '-O2', '-MM', '-MT', 'v1-bridge', 'geometry-web/web_bridge.c']
    result = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=30)
    if receipt is not None:
        write_json(receipt, {'command': command, 'cwd': str(root), 'exit': result.returncode,
                             'stdout': result.stdout, 'stderr': result.stderr})
    if result.returncode:
        raise RuntimeError('Dependency preprocessing failed: ' + result.stderr)
    header, separator, dependencies = result.stdout.replace('\\\n', ' ').partition(':')
    if not separator or header.strip() != 'v1-bridge':
        raise RuntimeError('Unexpected compiler dependency format')
    files = {}
    for name in shlex.split(dependencies):
        path = (root / name).resolve()
        relative = path.relative_to(root.resolve()).as_posix()
        files[relative] = path.read_bytes()
    return files


def manifest(files):
    return {name: {'bytes': len(data), 'sha256': digest(data)} for name, data in sorted(files.items())}


def materialize(files, destination):
    for name, data in files.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def compile_bridge(source, output, directory, cc):
    directory.mkdir(parents=True, exist_ok=True)
    command = [cc, '-std=c11', '-O2', 'geometry-web/web_bridge.c', '-lm', '-o', str(output)]
    started = time.monotonic()
    with (directory / 'compile.log').open('wb') as stream:
        result = subprocess.run(command, cwd=source, stdout=stream, stderr=subprocess.STDOUT, timeout=600)
    receipt = {'command': command, 'cwd': str(source), 'exit': result.returncode,
               'seconds': time.monotonic() - started}
    if result.returncode == 0:
        data = output.read_bytes()
        receipt.update(binary=str(output), bytes=len(data), sha256=digest(data))
    write_json(directory / 'compile.json', receipt)
    if result.returncode:
        raise RuntimeError(f'Compile failed; not a test verdict: {directory}')
    return receipt


def probe(name, bridge, output, root):
    os.environ['GEOMETRY_TEST_BRIDGE'] = str(bridge)
    os.environ['GEOMETRY_V1_RECEIPTS'] = str(output.parent / 'commands')
    sys.path.insert(0, str(root / 'tests'))
    importlib.invalidate_caches()
    suite = unittest.defaultTestLoader.loadTestsFromName(name)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    value = {'tests': result.testsRun,
             'failures': [{'case': case.id(), 'traceback': trace} for case, trace in result.failures],
             'errors': [{'case': case.id(), 'traceback': trace} for case, trace in result.errors],
             'skips': [{'case': case.id(), 'reason': reason} for case, reason in result.skipped]}
    write_json(output, value)
    if result.testsRun != 1 or result.errors or result.skipped:
        return 2
    return 0 if result.wasSuccessful() else 1


def run_case(root, name, bridge, directory, expected, marker=None):
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / 'result.json'
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--root', str(root),
               '--probe', name, '--bridge', str(bridge), '--out', str(output)]
    started = time.monotonic()
    with (directory / 'unittest.log').open('wb') as stream:
        result = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT, timeout=120)
    receipt = {'command': command, 'exit': result.returncode, 'expected_exit': expected,
               'seconds': time.monotonic() - started, 'binary_sha256': digest(bridge.read_bytes())}
    if output.exists():
        receipt['result'] = json.loads(output.read_text(encoding='utf-8'))
    write_json(directory / 'command.json', receipt)
    verdict = receipt.get('result', {})
    if (result.returncode != expected or verdict.get('tests') != 1 or
            verdict.get('errors') or verdict.get('skips')):
        raise RuntimeError(f'Unexpected assertion/setup result: {directory}')
    failures = verdict.get('failures', [])
    if expected == 1 and (len(failures) != 1 or marker not in failures[0]['traceback']):
        raise RuntimeError(f'Wrong failure, not {marker}: {directory}')
    if expected == 0 and failures:
        raise RuntimeError(f'Unexpected failure in passing phase: {directory}')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--only', action='append', choices=[item[0] for item in WITHDRAWALS])
    parser.add_argument('--reuse-baseline', type=Path,
                        help='Reuse a previously built baseline only after full source and binary verification')
    parser.add_argument('--cc', default=os.environ.get('CC', 'cc'))
    parser.add_argument('--probe')
    parser.add_argument('--bridge', type=Path)
    args = parser.parse_args()
    args.root = args.root.resolve()
    args.out = args.out.resolve()
    if args.probe:
        return probe(args.probe, args.bridge.resolve(), args.out, args.root)
    if not args.work:
        parser.error('--work is required for native builds')
    args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=True)
    files = closure(args.root, args.cc, args.out / 'baseline-dependencies.json')
    original = manifest(files)
    write_json(args.out / 'baseline-sources.json', original)
    judges = ['tests/test_v1_guide_capacity.py', 'tests/test_v1_guide_import.py',
              'tests/test_framing_template.py', 'tests/test_timber_edit.py',
              'tests/diagnostics/v1_guide_withdrawals.py']
    write_json(args.out / 'judge-sources.json', manifest({name: (args.root / name).read_bytes() for name in judges}))
    base_source = args.work / 'baseline/source'
    base_binary = args.work / 'baseline/bridge'
    if args.reuse_baseline:
        previous = args.reuse_baseline.resolve()
        if json.loads((previous / 'baseline-sources.json').read_text()) != original:
            raise RuntimeError('Reused baseline source manifest differs')
        base = json.loads((previous / 'baseline/compile.json').read_text())
        base_binary = Path(base['binary'])
        if base['exit'] != 0 or digest(base_binary.read_bytes()) != base['sha256']:
            raise RuntimeError('Reused baseline binary differs or failed compilation')
        if manifest(closure(Path(base['cwd']), args.cc)) != original:
            raise RuntimeError('Reused baseline source bytes differ from its manifest')
        base['reused_from'] = str(previous)
        write_json(args.out / 'baseline/compile.json', base)
    else:
        materialize(files, base_source)
        base = compile_bridge(base_source, base_binary, args.out / 'baseline', args.cc)
    results = []
    write_json(args.out / 'withdrawals.json', {'state': 'running', 'baseline': base, 'results': results})
    for name, path, before, after, case, marker in WITHDRAWALS:
        if args.only and name not in args.only:
            continue
        directory = args.out / name
        before_result = run_case(args.root, case, base_binary, directory / 'before', 0)
        candidate = files.copy()
        old, new = before.encode('utf-8'), after.encode('utf-8')
        if candidate[path].count(old) != 1:
            raise RuntimeError(f'{name}: withdrawal must replace exactly one source span')
        candidate[path] = candidate[path].replace(old, new)
        source = args.work / name / 'source'
        binary = args.work / name / 'bridge'
        materialize(candidate, source)
        write_json(directory / 'withdrawn-sources.json', manifest(candidate))
        build = compile_bridge(source, binary, directory, args.cc)
        withdrawn_result = run_case(args.root, case, binary, directory / 'withdrawn', 1, marker)
        (source / path).write_bytes(files[path])
        restored = manifest(closure(source, args.cc, directory / 'restored-dependencies.json'))
        if restored != original:
            raise RuntimeError(f'{name}: source restoration differs from the compiled baseline')
        write_json(directory / 'restored-sources.json', restored)
        restored_result = run_case(args.root, case, base_binary, directory / 'restored', 0)
        record = {'name': name, 'file': path, 'case': case, 'marker': marker,
                  'exits': [before_result['exit'], withdrawn_result['exit'], restored_result['exit']],
                  'build': build, 'restored_reuses_exact_baseline_binary': True,
                  'restored_full_source_manifest_equals_baseline': True}
        results.append(record)
        write_json(args.out / 'withdrawals.json', {'state': 'running', 'baseline': base, 'results': results})
        print(name + ': 0 / 1 / 0 (normal named assertion; no errors/skips)', flush=True)
    write_json(args.out / 'withdrawals.json', {'state': 'complete', 'baseline': base, 'results': results})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
