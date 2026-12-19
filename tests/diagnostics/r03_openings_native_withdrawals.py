"""Q native/API withdrawals: isolated real sources and bounded 0/1/0 proof.

Every phase freshly compiles the recorded native source closure.  A kill is a
completed named unittest assertion failure.  Timeouts, compiler failures,
imports, crashes, skips and unrelated failures are blocked evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import binaries
from r03_openings_unittest import accepted

BRIDGE = 'geometry-web/framing_template_bridge.inc'
TRANSPORT = 'geometry-web/framing_template_transport.py'
TEST = 'tests/test_framing_openings.py'
RUNNER = 'tests/diagnostics/r03_openings_unittest.py'
OPENINGS = 'geometry-templates/woodworking/native/flat_ceiling_openings.h'
BAY = '    if(lo==INT64_MIN||hi==INT64_MAX) /* R03Q_UNCUT_PRIMARY_BAY */'
CASES = {
    'Q_NATIVE_LIGHT_NO_WOOD': {
        'file': OPENINGS,
        'edits': [('if(wood_opening_overlap(hole,p->members[k].rect)) /* R03Q_LIGHT_NO_WOOD */',
                   'if(false) /* R03Q_LIGHT_NO_WOOD */')],
        'test': 'FramingOpeningsNative.test_Q05_one_mm_wood_touch_is_allowed_but_intrusion_is_rejected',
        'killers': ['Q_LIGHT_ONE_MM_COLLISION'],
        'scope': 'A light hole inside one board may intrude 1 mm into a timber; a later rejection must not stand in for this guard.'},
    'Q_NATIVE_LIGHT_ONE_BOARD': {
        'file': OPENINGS,
        'edits': [('if(!wood_opening_clear_panel(p,v,hole)) /* R03Q_LIGHT_ONE_BOARD */',
                   'if(false) /* R03Q_LIGHT_ONE_BOARD */')],
        'test': 'FramingOpeningsNative.test_Q06_light_cross_seam_and_secondary_collision_do_not_reclassify',
        'killers': ['Q_LIGHT_CROSS_SEAM'],
        'scope': 'A light hole across a board seam is no longer refused as leaving its board; the timber guard under the seam answers the same code.'},
    'Q_NATIVE_UNCUT_PRIMARY_BAY': {
        'file': OPENINGS,
        'edits': [(BAY, '    if(false) /* R03Q_UNCUT_PRIMARY_BAY */')],
        'test': 'FramingOpeningsNative.test_Q17_large_hole_needs_a_whole_primary_on_both_sides',
        'killers': ['Q_UNCUT_PRIMARY_BAY_LOW_U_ONE_MM_SHORT', 'Q_UNCUT_PRIMARY_BAY_HIGH_U_ONE_MM_SHORT', 'Q_UNCUT_PRIMARY_BAY_40_MM_NO_WHOLE_PRIMARY'],
        'scope': 'A large hole with no whole existing primary beside it proceeds to framing instead of being refused for that reason.'},
    'Q_NATIVE_UNCUT_PRIMARY_BAY_LOW_U': {
        'file': OPENINGS,
        'edits': [(BAY, '    if(hi==INT64_MAX) /* R03Q_UNCUT_PRIMARY_BAY */')],
        'test': 'FramingOpeningsNative.test_Q17_large_hole_needs_a_whole_primary_on_both_sides',
        'killers': ['Q_UNCUT_PRIMARY_BAY_LOW_U_ONE_MM_SHORT', 'Q_UNCUT_PRIMARY_BAY_40_MM_NO_WHOLE_PRIMARY'],
        'scope': 'Only the geometric high-u side is checked; low-u and 40 mm guards must both fail.'},
    'Q_NATIVE_UNCUT_PRIMARY_BAY_HIGH_U': {
        'file': OPENINGS,
        'edits': [(BAY, '    if(lo==INT64_MIN) /* R03Q_UNCUT_PRIMARY_BAY */')],
        'test': 'FramingOpeningsNative.test_Q17_large_hole_needs_a_whole_primary_on_both_sides',
        'killers': ['Q_UNCUT_PRIMARY_BAY_HIGH_U_ONE_MM_SHORT'],
        'scope': 'Only the geometric low-u side is checked; solely the high-u guard must fail.'},
    'Q_NATIVE_READ_CALLER_OWNED_BOUNDARY': {
        'file': BRIDGE,
        'edits': [('app_boundary_read(&g_world,boundary,&read_surface)',
                   'world_find_boundary(&g_world,boundary)')],
        'test': 'FramingOpeningsNative.test_Q01_new_version_reads_real_hole_key_without_old_version_change',
        'killers': ['Q_READ_TYPED_OPENING_AVAILABLE'],
        'scope': 'Reuse ambient boundary scratch across the definition dump; the overwritten outline fails the typed-read scope guard before Q01 can check the exact h0 key. Q01 must first accept this actual D3 source.'},
    'Q_NATIVE_CLASSIFICATION_SOURCE': {
        'file': BRIDGE,
        'edits': [('if(!framing_template_source_present(c->opening_source))', 'if(false)')],
        'test': 'FramingOpeningsNative.test_Q09_source_keys_classification_and_exact_input_shape',
        'killers': ['Q_OPENING_INPUT_SOURCE_BINDING'],
        'scope': 'Accept an empty or Unicode-space-only classification without changing its requested opening kind.'},
    'Q_NATIVE_REAL_SOURCE_KEY': {
        'file': BRIDGE,
        'edits': [('||!framing_template_word(j,item,"key","h0")', '')],
        'test': 'FramingOpeningsNative.test_Q09_source_keys_classification_and_exact_input_shape',
        'killers': ['Q_OPENING_INPUT_SOURCE_BINDING'],
        'scope': 'Treat a foreign h1 classification as the actual single h0 source.'},
    'Q_NATIVE_UTF8_BYTES': {
        'file': BRIDGE,
        'edits': [('char opening_source[513];', 'char opening_source[1025];')],
        'test': 'FramingOpeningsNative.test_Q09_source_keys_classification_and_exact_input_shape',
        'killers': ['Q_OPENING_INPUT_SOURCE_BINDING'],
        'scope': 'Drop the 512 UTF-8-byte classification bound while preserving parsing and actual geometry.'},
    'Q_NATIVE_FOREIGN_OWNER': {
        'file': BRIDGE,
        'edits': [('||strcmp(g_framing_owner,parts[1])', '')],
        'test': 'FramingOpeningsNative.test_Q12_hole_source_change_and_foreign_owner_cannot_confirm',
        'killers': ['Q_FOREIGN_OWNER'],
        'scope': 'Allow another owner to publish this exact native candidate.'},
    'Q_NATIVE_REQUEST_SOURCE_REVISION': {
        'file': BRIDGE,
        'edits': [('if(revision!=g_definition_revision||!eng_definition_hash(&g_world,actual)||strcmp(hash,actual))',
                   'if(false)')],
        'test': 'FramingOpeningsNative.test_Q12_hole_source_change_and_foreign_owner_cannot_confirm',
        'killers': ['Q_HOLE_KEY_SOURCE_REVISION'],
        'scope': 'Rebind a captured h0 request to a changed D3 hole without its original revision and definition fingerprint.'},
    'Q_NATIVE_CANCEL_ZERO_WRITE': {
        'file': BRIDGE,
        'edits': [('if(cancel){ /* R03_CANCEL_ZERO_WRITE */',
                   'if(cancel){ /* withdrawn: publish on cancellation */\n'
                   '        history_record(&g_world);\n'
                   '        if(app_world_candidate_revalidate(g_preview.transaction,&g_world)&&app_world_candidate_publish(g_preview.transaction,&g_world,true)){identity_commit_serials();++g_definition_revision;}')],
        'test': 'FramingOpeningsNative.test_Q11_preview_cancel_commit_history_and_cold_scene',
        'killers': ['Q_CANCEL_ZERO_WRITE'],
        'scope': 'Cancellation writes the generated ordinary definitions and consumes a history frame.'},
    'Q_NATIVE_EXACT_COMMIT': {
        'file': BRIDGE,
        'edits': [('identity_commit_serials();++g_definition_revision;g_preview.ready=false;g_framing_token=0;app_world_candidate_clear_stagger(g_preview.transaction);',
                   'identity_commit_serials();++g_definition_revision;g_preview.ready=false;g_framing_token=0;app_world_candidate_clear_stagger(g_preview.transaction);\n'
                   '    char unpreviewed[]="spec q_unpreviewed 9";framing_template_line(&g_world,unpreviewed);')],
        'test': 'FramingOpeningsNative.test_Q11_preview_cancel_commit_history_and_cold_scene',
        'killers': ['Q_CONFIRM_EXACT_COMPLETE_DEFINITION'],
        'scope': 'Confirm adds an ordinary definition absent from the sealed preview.'},
    'Q_NATIVE_HOLE_PROVENANCE': {
        'file': BRIDGE,
        'edits': [('name,(long long)(m->center-face));', 'name,(long long)m->center);'),
                  ('"guide %u %u %c edge-key:%s:%c+spec:%s",*id,c->host,m->axis?\'v\':\'u\',hex,cross?\'v\':\'u\',name',
                   '"guide %u %u %c spec:%s",*id,c->host,m->axis?\'v\':\'u\',name')],
        'test': 'FramingOpeningsNative.test_Q11_preview_cancel_commit_history_and_cold_scene',
        'killers': ['Q_REAL_HOLE_SOURCE_FOUR_GUIDES'],
        'scope': 'Keep every generated coordinate but detach the four frame guides from actual derived hole-edge sources.'},
    'Q_NATIVE_REJECT_ZERO_WRITE': {
        'file': BRIDGE,
        'edits': [('if(!framing_template_parse(&j,c)||!framing_template_scope(c)){eng_bridge_error(c->failure_code,g_engineering_error);goto free_call;}',
                   'if(!framing_template_parse(&j,c)||!framing_template_scope(c)){char unaccepted[]="spec q_rejected 1";history_record(&g_world);framing_template_line(&g_world,unaccepted);++g_definition_revision;eng_bridge_error(c->failure_code,g_engineering_error);goto free_call;}')],
        'test': 'FramingOpeningsNative.test_Q08_loaded_equipment_never_exposes_partial_confirmable_frame',
        'killers': ['Q_EQUIPMENT_REQUIRES_ACTUAL_CAPABILITY: zero formal writes'],
        'scope': 'A rejected equipment request writes an ordinary definition despite returning the proper unsupported code.'},
    'Q_HTTP_OPENINGS_ROUTE': {
        'file': TRANSPORT,
        'edits': [("if openings_profile:\n            keys.add('openings')",
                   "if False:\n            keys.add('openings')")],
        'test': 'FramingOpeningsHTTP.test_Q14_real_http_read_preview_receipt_cancel_and_commit',
        'killers': ['Q_HTTP_LARGE_CANDIDATE'],
        'scope': 'Withdraw the actual HTTP preview v4 openings-field route while leaving read, server and native binary operational.'},
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(command, *, cwd, env=None, timeout=120):
    started = time.monotonic()
    try:
        result = subprocess.run(command, cwd=cwd, env=env, capture_output=True,
                                text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError('BLOCKED, not a kill: ' + repr(command) + ': ' + str(error)) from error
    return {'command': list(map(str, command)), 'exit': result.returncode,
            'seconds': round(time.monotonic() - started, 6),
            'stdout': result.stdout, 'stderr': result.stderr}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--only', choices=tuple(CASES))
    parser.add_argument('--http-source-root', type=Path, default=ROOT,
                        help='Optional immutable product-source snapshot for the actual HTTP phase.')
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    _, closure, compile_identity = binaries.compute_fingerprint(binaries.BY_NAME['bridge'])
    selected = {name: case for name, case in CASES.items() if not args.only or args.only == name}
    origins = {name: ROOT / name for name in closure}
    required = [TEST, RUNNER, TRANSPORT, 'tests/binaries.py',
                Path(__file__).resolve().relative_to(ROOT).as_posix(),
                'geometry-core/framing-template/oracle/framing_oracle.py']
    required += [p.relative_to(ROOT).as_posix() for p in
                 (ROOT / 'tests/diagnostics/r03_openings_q_oracle').glob('*.py')]
    required += [p.relative_to(ROOT).as_posix() for p in
                 (ROOT / 'tests/r03_composition').glob('*.py')]
    for name in required:
        origins[name] = ROOT / name
    if any(case['file'] == TRANSPORT for case in selected.values()):
        path = args.http_source_root.resolve() / 'geometry-web/runtime_version.py'
        spec = importlib.util.spec_from_file_location('q_withdraw_http_runtime', path)
        runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runtime)
        for path in runtime.source_files(args.http_source_root.resolve()):
            origins.setdefault(path.relative_to(args.http_source_root.resolve()).as_posix(), path)
    source = {name: path.read_bytes() for name, path in origins.items()}
    report = {'schema': 'r03-q-native-api-withdrawals/1',
              'base': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True, timeout=20).strip(),
              'registryCompileIdentity': compile_identity,
              'sourceSha256': {name: digest(data) for name, data in sorted(source.items())}, 'cases': []}
    report_path = args.out / 'report.json'
    for name, case in selected.items():
        original = source[case['file']]
        changed = original
        for old, new in case['edits']:
            old, new = old.encode(), new.encode()
            if changed.count(old) != 1:
                raise RuntimeError('BLOCKED: expected one exact source anchor: ' + name + ': ' + repr(old))
            changed = changed.replace(old, new)
        row = {k: case[k] for k in ('file', 'scope', 'test', 'killers')}
        row.update(name=name, phases=[])
        with tempfile.TemporaryDirectory(prefix='q-native-withdrawal-') as temporary:
            directory = Path(temporary)
            for rel, data in source.items():
                path = directory / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            for phase in ('baseline', 'withdrawn', 'restored'):
                target = directory / case['file']
                target.write_bytes(changed if phase == 'withdrawn' else original)
                binary = directory / (phase + '-bridge')
                compile_result = run([os.environ.get('CC', 'cc'), '-std=c11', '-O0', '-g0',
                                      str(directory / 'geometry-web/web_bridge.c'), '-lm', '-o', str(binary)], cwd=directory)
                output = args.out / name / phase
                output.mkdir(parents=True, exist_ok=True)
                (output / 'compile.json').write_text(json.dumps(compile_result, ensure_ascii=False, indent=2) + '\n')
                if compile_result['exit'] or not binary.is_file():
                    raise RuntimeError('BLOCKED compilation, not a kill: ' + name + ' ' + phase)
                env = dict(os.environ, GEOMETRY_TEST_BRIDGE=str(binary),
                           GEOMETRY_FRAMING_Q_RECEIPTS=str(output / 'receipts'),
                           GEOMETRY_FRAMING_Q_HTTP_ROOT=str(directory))
                assertion_path = output / 'unittest.json'
                result = run([sys.executable, '-B', str(ROOT / RUNNER), '--test', case['test'],
                              '--out', str(assertion_path)], cwd=ROOT, env=env)
                result['unittest'] = json.loads(assertion_path.read_text()) if assertion_path.is_file() else None
                for field in ('stdout', 'stderr'):
                    (output / ('test.' + field)).write_text(result[field], encoding='utf-8')
                (output / 'test.exit').write_text(str(result['exit']) + '\n')
                item = {'phase': phase, 'sourceSha256': digest(target.read_bytes()),
                        'binarySha256': digest(binary.read_bytes()), 'compile': compile_result, 'test': result}
                row['phases'].append(item)
                if not accepted(result, phase, case['test'], case['killers'], digest(source[TEST])):
                    report['blocked'] = row
                    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
                    raise RuntimeError('BLOCKED, not 0/1/0: ' + name + ' ' + phase + ': ' + result['stderr'])
            if (directory / case['file']).read_bytes() != original:
                raise RuntimeError('BLOCKED: restored bytes differ: ' + name)
        row['result'] = [phase['test']['exit'] for phase in row['phases']]
        report['cases'].append(row)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        print(name + ': 0 / 1 / 0', flush=True)
    for name, data in source.items():
        if origins[name].read_bytes() != data:
            raise RuntimeError('BLOCKED: original source changed during evidence run: ' + name)
    print('Completed actual native/API withdrawals; original source bytes unchanged.', flush=True)


if __name__ == '__main__':
    main()
