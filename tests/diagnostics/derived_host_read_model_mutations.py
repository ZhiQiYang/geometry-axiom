"""R205D physical source withdrawals against freshly verified native bridge bytes.

Run in a disposable checkout, never a user's running service:
  python3 -B tests/diagnostics/derived_host_read_model_mutations.py --out /tmp/r205d-native-proof

Each named mutation runs its actual unittest before, during, and after source
withdrawal. tests/binaries.py retains its own compiler flags, source closure,
freshness, smoke and timeout rules. This is a focused local proof, not an
adoptable Mutation evidence ledger or a browser/L4 receipt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
BRIDGE = 'geometry-web/web_bridge.c'
PARAMETERS = 'geometry-web/parameter_bridge.inc'
CORE_PARAMETERS = 'geometry-core/parameters.inc'
DERIVED_HOSTS = 'geometry-core/derived_placements.inc'
ENGINEERING = 'geometry-web/engineering_bridge.inc'
SUITE = 'tests/test_derived_host_read_model.py'
SOURCE_ANCHOR = b'has_bounds = placement_local_bounds(p, NULL, &bounds);'
MUTATIONS = {
    'R205D_RAW_RECT_BOUNDS': {
        'file': BRIDGE, 'before': SOURCE_ANCHOR,
        'after': b'has_bounds = p->component_count != 0; bounds = p->rect;',
        'test': 'test_R205D_v1_host_dimensions_lifecycle', 'marker': 'R205D_HOST_BOUNDS'},
    'R205D_FIRST_COMPONENT_ONLY': {
        'file': BRIDGE, 'before': SOURCE_ANCHOR,
        'after': b'has_bounds = p->component_count ? polygon_loop_bounds(&p->components[0].outline, &bounds) : false;',
        'test': 'test_R205D_union_is_neither_source_nor_first_component', 'marker': 'R205D_HOST_BOUNDS'},
    'R205D_DROP_THRESHOLD_USE': {
        'file': PARAMETERS,
        'before': b'for(int k=0;k<3;++k){const ParameterRef *r=refs[k];if(!r->set)continue;',
        'after': b'for(int k=0;k<3;++k){const ParameterRef *r=refs[k];if(k==2||!r->set)continue;',
        'test': 'test_R205D_v2_X_count_lifecycle', 'marker': 'R205D_PARAMETER_USES'},
    'R205D_DROP_HEIGHT_USE': {
        'file': PARAMETERS,
        'before': b'if(host->h.kind!=ENG_PARAMETER)continue;const ParameterRef *r=&host->h.parameter;',
        'after': b'continue; /* R205D_DROP_HEIGHT_USE */ const ParameterRef *r=&host->h.parameter;',
        'test': 'test_R205D_every_actual_parameter_slot_and_literal_exclusion', 'marker': 'R205D_PARAMETER_USES'},
    'R205D_SOURCE_BOUNDARY_INSTEAD_OF_UNION': {
        'file': BRIDGE, 'before': SOURCE_ANCHOR,
        'after': (b'const PanelFill *fill=pf_find(&g_world,p->derived_fill_id); '
                  b'const FinishSurface *finish=fill?fs_find(&g_world,fill->finish_id):NULL; '
                  b'const SpaceBoundarySurface *source=finish?world_find_boundary(&g_world,finish->boundary_id):NULL; '
                  b'has_bounds=source&&polygon_loop_bounds(&source->outline,&bounds);'),
        'test': 'test_R205D_union_is_neither_source_nor_first_component', 'marker': 'R205D_HOST_BOUNDS'},
    'R205D_CORE_OMITS_HEIGHT_REFERENCE': {
        'file': CORE_PARAMETERS,
        'before': b'if(h->kind==ENG_PARAMETER&&h->parameter.parameter_id==id&&h->parameter.field_id==field&&',
        'after': b'if(false&&h->kind==ENG_PARAMETER&&h->parameter.parameter_id==id&&h->parameter.field_id==field&&',
        'test': 'test_R205D_I38_h_recreated_key_requires_last_delete_acknowledgement',
        'marker': 'R205D_H_REBUILD_WITHOUT_ACK_REJECTS'},
    'R205D_HEIGHT_ACK_BEFORE_LAST_DELETE': {
        'file': CORE_PARAMETERS,
        'before': b'{ return parameter_field_generation(w,id,field)>parameter_declared_at(w,kind,owner,slot); }',
        'after': (b'{ if(kind==PARAM_OWNER_DERIVED_HOST)return parameter_field_generation(w,id,field)>0&&'
                  b'parameter_declared_at(w,kind,owner,slot)==0; '
                  b'return parameter_field_generation(w,id,field)>parameter_declared_at(w,kind,owner,slot); }'),
        'test': 'test_R205D_I38_h_recreated_key_requires_last_delete_acknowledgement',
        'marker': 'R205D_H_REBUILD_WITHOUT_ACK_REJECTS'},
    'R205D_DROP_HEIGHT_DECLARATION': {
        'file': DERIVED_HOSTS,
        'before': b'return parameter_declare(w,PARAM_OWNER_DERIVED_HOST,id,0);',
        'after': b'return true; /* R205D_DROP_HEIGHT_DECLARATION */',
        'test': 'test_R205D_I38_h_recreated_key_requires_last_delete_acknowledgement',
        'marker': 'R205D_H_EXPLICIT_ACK_ACCEPTS'},
    'R205D_DROP_PROFILE_RELATIONS': {
        'file': PARAMETERS,
        'before': b'for(size_t i=0;i<w->wood.section_profiles.member_count;++i){',
        'after': b'for(size_t i=w->wood.section_profiles.member_count;i<w->wood.section_profiles.member_count;++i){',
        'test': 'test_R205D_core_json_assembly_profile_and_whole_card_relations',
        'marker': 'R205D_CORE_JSON_RELATION_PARITY'},
    'R205D_OBJECTS_WRITES_REVISION': {
        'file': BRIDGE, 'before': b'static void cmd_objects(void)\n{',
        'after': b'static void cmd_objects(void)\n{\n    ++g_definition_revision;',
        'test': 'test_R205D_v1_host_dimensions_lifecycle', 'marker': 'R205D_READ_REVISION'},
    'R205D_OBJECTS_WRITES_WORLD': {
        'file': BRIDGE, 'before': b'static void cmd_objects(void)\n{',
        'after': (b'static void cmd_objects(void)\n{\n'
                  b'    g_world.app.canvas_pos_count=1; '
                  b'g_world.app.canvas_pos[0]=(CanvasPos){.kind=CANVAS_POS_BOUNDARY,.id=1,.x=123,.y=456};'),
        'test': 'test_R205D_v1_host_dimensions_lifecycle', 'marker': 'R205D_READ_ZERO_WRITE'},
    'R205D_COLD_IMPORT_WRITES_WORLD': {
        'file': BRIDGE,
        'before': b'identity_clear_epoch();\n        g_preview.ready=false;\n        ++g_definition_revision;',
        'after': (b'identity_clear_epoch();\n'
                  b'        if(g_world.wood.finish_surfaces.host_count){g_world.app.canvas_pos_count=1; '
                  b'g_world.app.canvas_pos[0]=(CanvasPos){.kind=CANVAS_POS_BOUNDARY,.id=1,.x=123,.y=456};}\n'
                  b'        g_preview.ready=false;\n        ++g_definition_revision;'),
        'test': 'test_R205D_v1_host_dimensions_lifecycle', 'marker': 'R205D_COLD_EXACT_NO_MIGRATION'},
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identify(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': sha(raw),
            'blob': hashlib.sha1(('blob ' + str(len(raw)) + '\0').encode() + raw).hexdigest()}


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def stack_floor():
    if os.name == 'nt':
        return
    import resource
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    floor = 16 * 1024 * 1024
    if soft != resource.RLIM_INFINITY and soft < floor:
        if hard != resource.RLIM_INFINITY and hard < floor:
            raise RuntimeError('R205D_STACK: existing native runtime requires at least 16 MiB')
        resource.setrlimit(resource.RLIMIT_STACK, (floor, hard))


def build_child(directory, raw_directory):
    """Observe, without altering, every subprocess actually invoked by builder."""
    sys.path.insert(0, str(ROOT / 'tests'))
    import binaries
    binaries.OUT_DIR = directory
    raw_directory.mkdir(parents=True, exist_ok=True)
    calls = []
    actual_run = subprocess.run

    def observe(*args, **kwargs):
        started = time.monotonic()
        result = actual_run(*args, **kwargs)
        index = len(calls)
        def raw(value):
            return value.encode('utf-8') if isinstance(value, str) else value or b''
        stdout, stderr = raw(result.stdout), raw(result.stderr)
        stdout_path = raw_directory / ('subprocess-%02d.stdout.log' % index)
        stderr_path = raw_directory / ('subprocess-%02d.stderr.log' % index)
        stdout_path.write_bytes(stdout)
        stderr_path.write_bytes(stderr)
        inp = kwargs.get('input')
        calls.append({'argv': result.args, 'cwd': str(kwargs.get('cwd', ROOT)),
                      'timeout': kwargs.get('timeout'), 'exit': result.returncode,
                      'seconds': time.monotonic() - started,
                      'stdin_sha256': sha(raw(inp)) if inp is not None else None,
                      'stdout': stdout_path.name, 'stdout_sha256': sha(stdout),
                      'stderr': stderr_path.name, 'stderr_sha256': sha(stderr)})
        return result

    binaries.subprocess.run = observe
    try:
        with binaries.ProcessLock('build'):
            result = binaries.build(['bridge'])['bridge']
        binary = binaries.BY_NAME['bridge']
        state = binaries.inspect_one(binary)
        report = {'status': result.status, 'detail': result.detail, 'freshness': state.state,
                  'path': str(binary.path), 'command': binary.command_string(), 'calls': calls}
        if not result.ok or state.state != 'fresh':
            save(raw_directory / 'build.json', report)
            raise RuntimeError('R205D_BUILD_FAILED: ' + json.dumps(report, ensure_ascii=False))
        report['binary'] = identify(binary.path)
        report['sidecar'] = json.loads(binary.sidecar.read_text(encoding='utf-8'))
        shutil.copyfile(binary.sidecar, raw_directory / 'bridge.fingerprint.json')
        save(raw_directory / 'build.json', report)
        print('R205D_BUILD ' + json.dumps(report, ensure_ascii=False))
    finally:
        binaries.subprocess.run = actual_run


def command_run(command, directory, name, env, timeout):
    started = time.monotonic()
    try:
        run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        (directory / (name + '.stdout.log')).write_bytes(exc.stdout or b'')
        (directory / (name + '.stderr.log')).write_bytes(exc.stderr or b'')
        save(directory / (name + '.timeout.json'), {'argv': command, 'timeout': timeout})
        raise AssertionError('R205D_TIMEOUT_IS_NOT_KILLED: ' + name) from exc
    stdout = directory / (name + '.stdout.log')
    stderr = directory / (name + '.stderr.log')
    stdout.write_bytes(run.stdout)
    stderr.write_bytes(run.stderr)
    report = {'argv': command, 'cwd': str(ROOT), 'exit': run.returncode,
              'seconds': time.monotonic() - started, 'timeout': timeout,
              'stdout': stdout.name, 'stdout_sha256': sha(run.stdout),
              'stderr': stderr.name, 'stderr_sha256': sha(run.stderr)}
    save(directory / (name + '.json'), report)
    return run, report


def verify_test(run, marker, phase):
    text = (run.stdout + run.stderr).decode('utf-8', 'replace')
    if not re.search(r'^Ran 1 test in ', text, re.M):
        raise AssertionError('R205D_EXACT_TEST_COUNT: missing one actual test, not a skip')
    if re.search(r'^ERROR:|^ERROR\b|\bskipped\b', text, re.M | re.I):
        raise AssertionError('R205D_ERROR_OR_SKIP_IS_NOT_KILLED')
    if phase == 'withdrawn':
        if run.returncode != 1 or marker not in text or 'AssertionError:' not in text:
            raise AssertionError('R205D_WRONG_MUTANT_FAILURE: ' + marker)
        if not re.search(r'^FAILED \(failures=[1-9][0-9]*\)$', text, re.M):
            raise AssertionError('R205D_CRASH_IS_NOT_KILLED')
    elif run.returncode != 0 or not re.search(r'^OK$', text, re.M):
        raise AssertionError('R205D_BASELINE_OR_RESTORED_FAILED')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--only', choices=tuple(MUTATIONS), action='append')
    parser.add_argument('--_build', nargs=2, metavar=('BINARY_DIRECTORY', 'RAW_DIRECTORY'))
    args = parser.parse_args()
    stack_floor()
    if args._build:
        build_child(Path(args._build[0]), Path(args._build[1]))
        return 0
    if not args.out:
        parser.error('--out is required')
    output = args.out.resolve()
    if output.exists() or output == ROOT or ROOT in output.parents:
        raise ValueError('output must be a new directory outside the checkout')
    selected = args.only or list(MUTATIONS)
    originals = {name: (ROOT / name).read_bytes()
                 for name in {BRIDGE, PARAMETERS, CORE_PARAMETERS, DERIVED_HOSTS, ENGINEERING}}
    for name in selected:
        mutation = MUTATIONS[name]
        if originals[mutation['file']].count(mutation['before']) != 1:
            raise AssertionError('R205D_UNIQUE_MUTATION_ANCHOR: ' + name)
    output.mkdir(parents=True)
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    judge_files = [SUITE, 'tests/test_framing_template.py', 'tests/test_panel_fill_host.py',
                   'tests/test_panel_fill_grid_transaction.py', 'tests/test_panel_fill_layout.py',
                   'tests/test_panel_fill_finish_surface.py', 'tests/test_timber_edit.py',
                   'tests/_bridge.py', 'tests/binaries.py',
                   'geometry-core/framing-template/oracle/framing_oracle.py',
                   'tests/diagnostics/derived_host_read_model_mutations.py']
    judge_identity = {name: identify(ROOT / name) for name in judge_files}
    report = {'schema': 'derived-host-read-model-focused-mutations/1', 'base': head,
              'formalEvidence': False, 'browserExecuted': False,
              'judgeFiles': judge_identity, 'sourcesBefore': {name: identify(ROOT / name) for name in originals},
              'mutations': []}
    save(output / 'result.json', report)
    try:
        with tempfile.TemporaryDirectory(prefix='r205d-native-binaries-') as temporary:
            for name in selected:
                mutation = MUTATIONS[name]
                path = ROOT / mutation['file']
                original = originals[mutation['file']]
                variant = original.replace(mutation['before'], mutation['after'])
                rows = []
                for phase, source in (('baseline', original), ('withdrawn', variant), ('restored', original)):
                    path.write_bytes(source)
                    if path.read_bytes() != source:
                        raise AssertionError('R205D_SOURCE_WRITE')
                    directory = output / name / phase
                    directory.mkdir(parents=True)
                    (directory / path.name).write_bytes(source)
                    # Keep the builder's genuine baseline artifact separate.
                    # Restored phases must pass its ordinary freshness check;
                    # no binary bytes, sidecars or timestamps are fabricated.
                    binary_directory = Path(temporary) / ('withdrawn' if phase == 'withdrawn' else 'original')
                    build_command = [sys.executable, '-B', str(Path(__file__).resolve()), '--_build',
                                     str(binary_directory), str(directory / 'compiler')]
                    build, build_record = command_run(build_command, directory, 'build', os.environ.copy(), 1020)
                    if build.returncode != 0:
                        raise AssertionError('R205D_BUILD_IS_NOT_KILLED: ' + name + ' ' + phase)
                    built = json.loads((directory / 'compiler/build.json').read_text(encoding='utf-8'))
                    env = dict(os.environ, GEOMETRY_TEST_BRIDGE=built['path'],
                               GEOMETRY_ENGINEERING_BRIDGE=built['path'],
                               GEOMETRY_FRAMING_RECEIPTS=str(directory / 'native-receipts'))
                    command = [sys.executable, '-B', SUITE,
                               'DerivedHostReadModel.' + mutation['test'], '-v']
                    run, test_record = command_run(command, directory, 'test', env, 120)
                    row = {'phase': phase, 'source': identify(path), 'build': build_record,
                           'binary': built['binary'], 'binaryFreshness': built['freshness'],
                           'compileCommand': built['command'], 'test': test_record}
                    rows.append(row)
                    save(directory / 'phase.json', row)
                    if identify(Path(built['path'])) != built['binary'] or path.read_bytes() != source:
                        raise AssertionError('R205D_SOURCE_OR_BINARY_CHANGED_DURING_TEST')
                    if {file: identify(ROOT / file) for file in judge_files} != judge_identity:
                        raise AssertionError('R205D_JUDGE_CHANGED_DURING_RUN')
                    verify_test(run, mutation['marker'], phase)
                    print(name + ' ' + phase + ' exit=' + str(run.returncode), flush=True)
                if [row['test']['exit'] for row in rows] != [0, 1, 0] or path.read_bytes() != original:
                    raise AssertionError('R205D_EXACT_RESTORATION_TRIPLE')
                report['mutations'].append({'name': name, 'file': mutation['file'],
                                            'test': mutation['test'], 'assertion': mutation['marker'], 'phases': rows})
                save(output / 'result.json', report)
    finally:
        for name, raw in originals.items():
            (ROOT / name).write_bytes(raw)
        report['sourcesRestored'] = {name: identify(ROOT / name) for name in originals}
        report['restoredExactly'] = all((ROOT / name).read_bytes() == raw for name, raw in originals.items())
        save(output / 'result.json', report)
        if not report['restoredExactly']:
            raise AssertionError('R205D_SOURCE_RESTORE_EXACT_BYTES')
    print(json.dumps({'out': str(output), 'mutations': len(report['mutations']),
                      'triples': {row['name']: [phase['test']['exit'] for phase in row['phases']]
                                  for row in report['mutations']}, 'restoredExactly': report['restoredExactly']}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
