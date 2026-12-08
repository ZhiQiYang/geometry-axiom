#!/usr/bin/env python3
"""H2 C1 composition withdrawals against actual private native sources.

Every phase compiles the exact recorded closure, with H2's 360/60 second
limits. Unittest callback messages judge the failure; import, compilation,
timeout, signal, skip and traceback-only markers cannot count as a kill.
Temporary source trees and binaries are removed after each case. Raw output
retains their actual hashes, commands and result records, never their bulk.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from r03_rc_column_native_withdrawals import (BRIDGE, COMPILE_SECONDS, TEST_SECONDS,
                                             digest, recorded, source_closure)
from r03_openings_unittest import AssertionResult, accepted, result_record

TEST = 'tests/test_h2_column_scope.py'
RUNNER = 'tests/diagnostics/h2_column_native_withdrawals.py'
CASES = (
    dict(name='H2_C1_KIND56_USES_OPENINGS_NAMESPACE',
         needle='c->profile->generator==FRAMING_GENERATOR_COLUMN?column[m->kind]:common[m->kind]',
         replacement='c->profile->generator==FRAMING_GENERATOR_COLUMN?opening[m->kind]:common[m->kind]',
         test='H2ColumnScope.test_H2_C1_01_plain_column_equals_unified_oracle_and_kind_namespace',
         killers=['H2_C1_UNIFIED_EVERY_MEMBER_KIND_ROLE_RECT_LENGTH'],
         claim='將 COLUMN kind 5/6 錯用 OPENINGS 的 HEADER/TRIMMER 名稱；原生幾何與角色不變，完整 G 成員比對必須偵測名稱錯誤。'),
    dict(name='H2_C1_SIDE_PRIMARY_ROLE_REMOVED',
         needle='(m->kind<3||(c->rc_column&&m->kind==WOOD_FLAT_RC_COLUMN_SIDE))?"primary":"secondary";',
         replacement='m->kind<3?"primary":"secondary";',
         test='H2ColumnScope.test_H2_C1_01_plain_column_equals_unified_oracle_and_kind_namespace',
         killers=['H2_C1_COMPLETE_NATIVE_ORACLE_DOMAIN'],
         claim='移除 COLUMN SIDE 的 primary 角色分流；具名完整單柱候選斷言須偵測原生 I19/I21 拒絕，不能以編譯失敗冒充。'),
    dict(name='H2_C1_UNSELECTED_INTERSECTING_RC_GUARD_REMOVED',
         needle='if(view.relation==FS_INTERIOR&&view.q[0]<c->thickness+c->parameters.depth&&view.q[1]>0)',
         replacement='if(false&&view.relation==FS_INTERIOR&&view.q[0]<c->thickness+c->parameters.depth&&view.q[1]>0)',
         test='H2ColumnScope.test_H2_C1_04_unselected_effective_beam_and_column_are_never_omitted',
         killers=['H2_C1_UNSELECTED_BEAM', 'H2_C1_UNSELECTED_COLUMN'],
         claim='撤掉未明選但正體積相交的 RC 早期拒絕；真樑與第二根真柱兩個子例都必須失去具名有限域拒絕，後續原生拒絕也不能冒充原早期契約。'),
)


def run_case(requested_test, output):
    sys.path.insert(0, str(ROOT / 'tests'))
    path = ROOT / TEST
    source = path.read_bytes()
    spec = importlib.util.spec_from_file_location('h2_column_withdrawal_case', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    exec(compile(source, str(path), 'exec'), module.__dict__)
    suite = unittest.defaultTestLoader.loadTestsFromName(requested_test, module)
    result = unittest.TextTestRunner(verbosity=2, resultclass=AssertionResult).run(suite)
    value = result_record(result, requested_test, digest(source))
    output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    return 0 if result.wasSuccessful() else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--only', choices=tuple(row['name'] for row in CASES))
    parser.add_argument('--run-case')
    args = parser.parse_args()
    args.out = args.out.resolve()
    if args.run_case:
        return run_case(args.run_case, args.out)
    args.out.mkdir(parents=True, exist_ok=False)
    contents, manifest = source_closure(args.out)
    extra = {TEST, RUNNER, 'tests/diagnostics/r03_openings_unittest.py'}
    extra.update(str(path.relative_to(ROOT)) for path in (ROOT / 'tests/r03_composition').rglob('*')
                 if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc')
    for name in sorted(extra):
        data = (ROOT / name).read_bytes()
        contents[name] = data
        manifest.append(dict(path=name, bytes=len(data), sha256=digest(data), role='runtime'))
    manifest.sort(key=lambda row: row['path'])
    (args.out / 'source-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    original = contents[BRIDGE]
    report = dict(schema='h2-column-native-withdrawals/1',
                  sourceManifestSha256=digest((args.out / 'source-manifest.json').read_bytes()),
                  originalBridgeSha256=digest(original), testSourceSha256=digest(contents[TEST]),
                  limits=dict(compileSeconds=COMPILE_SECONDS, testSeconds=TEST_SECONDS),
                  acceptance=False, sharedBinaryDirectoryUsed=False, cases=[])
    summary = args.out / 'summary.json'
    for case in CASES:
        if args.only and args.only != case['name']:
            continue
        needle = case['needle'].encode()
        if original.count(needle) != 1:
            raise RuntimeError('H2_C1_WITHDRAWAL_EXACT_ONE_ANCHOR: ' + case['name'])
        changed = original.replace(needle, case['replacement'].encode())
        row = {key: case[key] for key in ('name', 'test', 'killers', 'claim')}
        row.update(originalSha256=digest(original), withdrawnSha256=digest(changed), phases=[])
        with tempfile.TemporaryDirectory(prefix='h2-c1-native-') as temporary:
            tree = Path(temporary)
            for name, data in contents.items():
                path = tree / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            for phase in ('baseline', 'withdrawn', 'restored'):
                product = changed if phase == 'withdrawn' else original
                (tree / BRIDGE).write_bytes(product)
                output = args.out / case['name'] / phase
                output.mkdir(parents=True)
                binary = tree / 'bridge'
                command = [os.environ.get('CC', 'cc'), '-std=c11', '-O2',
                           'geometry-web/web_bridge.c', '-o', str(binary), '-lm']
                print(case['name'] + ' ' + phase + ' compile', flush=True)
                compilation, _, stderr = recorded(command, tree, output, 'compile', COMPILE_SECONDS)
                if compilation['timedOut'] or compilation['exit'] or not binary.is_file():
                    raise RuntimeError('H2_C1_WITHDRAWAL_COMPILE_INFRA_FAILURE: ' + stderr)
                env = dict(os.environ, GEOMETRY_TEST_BRIDGE=str(binary),
                           GEOMETRY_FRAMING_RECEIPTS=str(output / 'receipts'),
                           PYTHONDONTWRITEBYTECODE='1')
                result, stdout, stderr = recorded(
                    [sys.executable, '-B', str(tree / RUNNER), '--run-case', case['test'],
                     '--out', str(output / 'unittest.json')], tree / 'tests', output,
                    'test', TEST_SECONDS, env)
                assertions = output / 'unittest.json'
                result['unittest'] = json.loads(assertions.read_text()) if assertions.is_file() else None
                row['phases'].append(dict(phase=phase, compile=compilation, test=result,
                                          sourceSha256=digest(product), binarySha256=digest(binary.read_bytes())))
                if result['timedOut'] or not accepted(result, phase, case['test'], case['killers'], digest(contents[TEST])):
                    report['blocked'] = row
                    summary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
                    raise RuntimeError('H2_C1_WITHDRAWAL_NOT_TARGET_010: ' + case['name'] + ' ' + phase + '\n' + stderr)
                print(case['name'] + ' ' + phase + ' exit ' + str(result['exit']), flush=True)
            if (tree / BRIDGE).read_bytes() != original:
                raise RuntimeError('H2_C1_WITHDRAWAL_NOT_EXACT_RESTORE')
        row['exits'] = [phase['test']['exit'] for phase in row['phases']]
        report['cases'].append(row)
        summary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    for name, data in contents.items():
        if (ROOT / name).read_bytes() != data:
            raise RuntimeError('H2_C1_WITHDRAWAL_SOURCE_CHANGED: ' + name)
    print(json.dumps({row['name']: row['exits'] for row in report['cases']}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
