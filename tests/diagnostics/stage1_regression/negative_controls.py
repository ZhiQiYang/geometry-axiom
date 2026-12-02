"""Real native product withdrawals for the complete 18-7 native entry.

Run only in an isolated checkout. Every mutation is rebuilt through unchanged
tests/binaries.py, executed against the whole entry, and restored byte-for-byte.
This is a diagnostic receipt, not mutation-evidence or CI-cost adoption.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
import binaries  # noqa: E402

ENTRY = 'tests/test_stage1_regression_native.py'
CONTROLS = [
    {
        'name': 'A-confirm-history',
        'path': 'geometry-web/framing_template_bridge.inc',
        'before': '    history_record(&g_world);\n',
        'after': '    /* 18-7 negative control: omit confirm history. */\n',
        'test': 'test_R187A_flow_A_15_undo_zero_redo_15_exact_one_history',
        'assertion': 'R187A_UNDO_EXACT_text',
    },
    {
        'name': 'B-host-bounds',
        'path': 'geometry-web/web_bridge.c',
        'before': '            has_bounds = placement_local_bounds(p, NULL, &bounds);\n',
        'after': '            has_bounds = true; /* 18-7 negative control: leave bounds zero. */\n',
        'test': 'test_R187B_host_1960_by_1160_matches_native_domain_without_writes',
        'assertion': 'R187B_HOST_CARD_NATIVE_BBOX',
    },
    {
        'name': 'C-threshold-use',
        'path': 'geometry-web/parameter_bridge.inc',
        'before': '        for(int k=0;k<3;++k){const ParameterRef *r=refs[k];if(!r->set)continue;\n',
        'after': '        for(int k=0;k<3;++k){const ParameterRef *r=refs[k];if(!r->set||k==2)continue;\n',
        'test': 'test_R187C_X_actual_use_reaches_all_15_framing_timbers_without_double_count',
        'assertion': 'R187C_X_ONE_ACTUAL_USE_NOT_ZERO_OR_DUPLICATED',
    },
    {
        'name': 'CAP-reject-history',
        'path': 'geometry-web/framing_template_bridge.inc',
        'before': '{ok=eng_fail("CAPACITY: full candidate exceeds existing World member/guide capacity");goto done;}',
        'after': '{history_record(&g_world);ok=eng_fail("CAPACITY: full candidate exceeds existing World member/guide capacity");goto done;}',
        'test': 'test_R187CAP_third_face_3_plus_8_plus_8_guides_rejected_zero_write_until_543',
        'assertion': 'R187CAP_REJECT_ZERO_HISTORY_text',
    },
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')


def binary_identity(path):
    checked = binaries.require_fresh('bridge', path)
    info = binaries.inspect_one(binaries.BY_NAME['bridge'], path=checked)
    sidecar = Path(checked + binaries.SIDECAR_SUFFIX)
    return {
        'path': checked, 'state': info.state, 'source_fingerprint': info.fingerprint,
        'sha256': sha(Path(checked).read_bytes()), 'sidecar_sha256': sha(sidecar.read_bytes()),
        'sidecar': json.loads(sidecar.read_text(encoding='utf-8')),
    }


def run_entry(directory, phase, binary):
    env = os.environ.copy()
    env['GEOMETRY_TEST_BRIDGE'] = str(binary)
    env['GEOMETRY_STAGE1_NATIVE_RECEIPTS'] = str(directory / (phase + '-replies'))
    command = [sys.executable, str(ROOT / 'tests/_unittest_runner.py'), str(ROOT / ENTRY),
               '--json-out', str(directory / (phase + '-result.json')),
               '--log', str(directory / (phase + '.log'))]
    process = subprocess.run(command, cwd=ROOT, env=env, text=True, encoding='utf-8', capture_output=True)
    (directory / (phase + '.stdout')).write_text(process.stdout, encoding='utf-8')
    (directory / (phase + '.stderr')).write_text(process.stderr, encoding='utf-8')
    result = json.loads((directory / (phase + '-result.json')).read_text(encoding='utf-8'))
    return {'command': command, 'exit': process.returncode, 'result': result}


def require_green(run):
    result = run['result']
    assert run['exit'] == 0 and result['total'] > 0, run
    assert result['run'] == result['passed'] == result['total'], run
    assert result['failed'] == result['skipped'] == 0, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-bridge', required=True)
    parser.add_argument('--build-root', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--only', choices=[control['name'] for control in CONTROLS])
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.build_root = args.build_root.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    inputs = [ROOT / ENTRY, Path(__file__), Path(__file__).with_name('native_fixture.py')]
    inputs += [ROOT / 'tests' / name for name in ('_unittest_runner.py', '_bridge.py', 'binaries.py')]
    inputs += sorted((ROOT / 'tests/fixtures/stage1_regression').glob('*'))
    hashes = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in inputs if p.is_file()}
    baseline = binary_identity(args.baseline_bridge)
    records = []
    for control in CONTROLS:
        if args.only and args.only != control['name']:
            continue
        directory = args.out / control['name']
        directory.mkdir(parents=True, exist_ok=True)
        source = ROOT / control['path']
        original = source.read_bytes()
        old, new = control['before'].encode(), control['after'].encode()
        assert original.count(old) == 1, ('anchor count', control['name'], original.count(old))
        changed = original.replace(old, new)
        record = {
            'schema': 'stage1-native-product-negative-control/1',
            **control, 'entry': ENTRY, 'test_inputs_sha256': hashes,
            'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'source_before_sha256': sha(original), 'source_after_sha256': sha(changed),
            'baseline_binary': baseline,
        }
        patch = ''.join(difflib.unified_diff(original.decode().splitlines(keepends=True),
                         changed.decode().splitlines(keepends=True),
                         fromfile='a/' + control['path'], tofile='b/' + control['path']))
        (directory / 'withdrawal.diff').write_text(patch, encoding='utf-8')
        record['before_run'] = run_entry(directory, 'before', args.baseline_bridge)
        require_green(record['before_run'])
        try:
            source.write_bytes(changed)
            binaries.OUT_DIR = args.build_root / control['name']
            with (directory / 'build.log').open('w', encoding='utf-8') as log:
                with redirect_stdout(log), redirect_stderr(log):
                    built = binaries.build(['bridge'])
                    print(json.dumps({name: vars(result) for name, result in built.items()},
                                     ensure_ascii=False, indent=2, default=str), flush=True)
            record['mutant_binary'] = binary_identity(binaries.BY_NAME['bridge'].path)
            record['mutant_run'] = run_entry(directory, 'mutant', binaries.BY_NAME['bridge'].path)
            run = record['mutant_run']
            result = run['result']
            assert run['exit'] == 1 and result['run'] == result['total'] == record['before_run']['result']['total'], run
            assert result['skipped'] == result['blocked_by_error'] == 0 and result['import_error'] is None, run
            failures = result['failures']
            assert result['failed'] == 1 and failures, run
            assert all(control['test'] in row['test'] and row['kind'] == 'failure' for row in failures), run
            assert any(control['assertion'] in row['message'] for row in failures), run
            record['status'] = 'named-assertion-failure'
        except BaseException as exc:
            record['status'] = 'incomplete'
            record['diagnostic_error'] = type(exc).__name__ + ': ' + str(exc)
            raise
        finally:
            source.write_bytes(original)
            assert source.read_bytes() == original
            record['restored_source_sha256'] = sha(source.read_bytes())
            record['restored_binary'] = binary_identity(args.baseline_bridge)
            record['restored_run'] = run_entry(directory, 'restored', args.baseline_bridge)
            require_green(record['restored_run'])
            assert hashes == {name: sha((ROOT / name).read_bytes()) for name in hashes}, 'tests changed during control'
            write_json(directory / 'receipt.json', record)
        records.append(record)
        print(control['name'] + ': 0 / 1 / 0; ' + control['assertion'], flush=True)
    write_json(args.out / ('index-' + (args.only or 'all') + '.json'), records)


if __name__ == '__main__':
    main()
