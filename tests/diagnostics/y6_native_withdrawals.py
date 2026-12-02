"""Y6 native-message source withdrawals in an isolated presentation tree.

Every row runs the actual native/observer/consumer test green, empties only its
own cause sentence, requires that row's named MESSAGE assertion to fail, then
restores exact source bytes and reruns green. A whole-module failure, import,
driver error, stale bridge, timeout or native failure is never a passing kill.
"""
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
MODULE = 'geometry-web/native-workflow-refusals.js'
TEST = 'tests/test_y6_native_refusals.py'
FIXTURE = 'tests/fixtures/y6_native_refusals.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, environment, log, expected, marker=None):
    started = time.monotonic()
    try:
        result = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True,
            text=True, encoding='utf-8', timeout=90, check=False)
    except subprocess.TimeoutExpired as error:
        raise AssertionError('Y6_WITHDRAWAL_TIMEOUT: ' + str(command)) from error
    output = result.stdout + result.stderr
    record = dict(command=command, cwd=str(ROOT), uiRoot=environment['GEOMETRY_Y6_UI_ROOT'],
        exitCode=result.returncode, expected=expected, requiredAssertion=marker,
        seconds=round(time.monotonic() - started, 3), timeout=False)
    log.write_text(json.dumps(record, ensure_ascii=False) + '\n' + output, encoding='utf-8')
    assert result.returncode == expected, ('Y6_WITHDRAWAL_EXIT', log, record, output[-4000:])
    if marker:
        failures = re.findall(r'^AssertionError:[^\n]*', output, re.M)
        assert len(failures) == 1 and marker in failures[0], (
            'Y6_WITHDRAWAL_WRONG_ASSERTION', log, marker, failures)
        assert not re.search(r'(?:ImportError|ModuleNotFoundError|ReferenceError|SyntaxError|'
            r'TypeError|ENOENT|ERR_MODULE_NOT_FOUND|MODULE_NOT_FOUND|FAILED \(errors=|^ERROR:)',
            output, re.M), ('Y6_WITHDRAWAL_UNRELATED_ERROR', log)
        assert re.search(r'^Ran 1 test in ', output, re.M), ('Y6_WITHDRAWAL_EXACTLY_ONE_TEST', log)
        assert 'FAILED (failures=1)' in output, ('Y6_WITHDRAWAL_ONE_ASSERTION_FAILURE', log)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--case', action='append', default=[], help='Optional literal fixture key; default all ten.')
    args = parser.parse_args()
    output = args.out.resolve()
    assert output != ROOT and ROOT not in output.parents, 'output must be outside the checkout'
    output.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / FIXTURE).read_text(encoding='utf-8'))
    assert data['schema'] == 'y6-native-refusals/1' and len(data['cases']) == 10
    cases = data['cases']
    if args.case:
        assert set(args.case) <= {case['key'] for case in cases}, 'unknown withdrawal case'
        cases = [case for case in cases if case['key'] in args.case]
    original_worktree = (ROOT / MODULE).read_bytes()
    rows, sources = [], {}
    with tempfile.TemporaryDirectory(prefix='geometry-y6-native-withdraw-') as temporary:
        isolated = Path(temporary)
        (isolated / 'geometry-web').mkdir(parents=True)
        for path in sorted((ROOT / 'geometry-web').glob('*.js')):
            shutil.copyfile(path, isolated / 'geometry-web' / path.name)
        for relative in ('geometry-web/index.html', 'geometry-app/application.js',
                         'geometry-templates/woodworking/frontend.js',
                         'geometry-templates/woodworking/cutting.js',
                         'geometry-core/interval-allocation.js'):
            target = isolated / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        for path in sorted(isolated.rglob('*')):
            if path.is_file(): sources[path.relative_to(isolated).as_posix()] = digest(path)
        environment = dict(os.environ, GEOMETRY_Y6_UI_ROOT=str(isolated))
        environment.pop('GEOMETRY_Y6_EVIDENCE_DIR', None)
        target = isolated / MODULE
        original = target.read_bytes()
        source = original.decode('utf-8')
        for case in cases:
            # Locate a single cause assignment inside this exact case branch.
            # The independent fixture stays untouched; only product text changes.
            match = re.search(r"\bid='" + re.escape(case['key']) +
                r"';(?:(?!\bid=)[\s\S])*?\b(why='[^'\r\n]*';)", source)
            assert match, ('Y6_WITHDRAWAL_CASE_ANCHOR', case['key'])
            old = match.group(1)
            assert source.count(old) == 1, ('Y6_WITHDRAWAL_UNIQUE_CAUSE', case['key'])
            mutation = source.replace(old, "why='';", 1).encode('utf-8')
            test_name = 'Y6NativeRefusals.test_y6_' + case['id'][3:].lower()
            command = [sys.executable, '-B', str(ROOT / TEST), test_name]
            marker = case['id'] + '_MESSAGE'
            stages = []
            try:
                for stage, expected in (('green-before', 0), ('withdrawn', 1), ('green-restored', 0)):
                    target.write_bytes(mutation if stage == 'withdrawn' else original)
                    log = output / (case['id'] + '.' + stage + '.log')
                    stages.append(run(command, environment, log, expected, marker if expected else None))
            finally:
                target.write_bytes(original)
            row = dict(id=case['id'], key=case['key'], path=MODULE,
                withdrawal=dict(old=old, new="why='';", kind='one exact cause sentence'),
                assertion=marker, test=test_name, sequence=[stage['exitCode'] for stage in stages], runs=stages)
            rows.append(row)
            print(json.dumps(dict(id=case['id'], sequence=row['sequence'], assertion=marker)), flush=True)
        for relative, expected in sources.items():
            assert digest(isolated / relative) == expected, ('Y6_WITHDRAWAL_RESTORE_BYTES', relative)
    assert (ROOT / MODULE).read_bytes() == original_worktree, 'Y6_WITHDRAWAL_WORKTREE_UNCHANGED'
    result = dict(schema='y6-native-withdrawals/1', sourceFiles=sources,
        testSha256=digest(ROOT / TEST), fixtureSha256=digest(ROOT / FIXTURE),
        cases=rows, allTen=len(rows) == 10, browserExecuted=False,
        scope='fresh official bridge + source-pinned observer + shipped finite-DOM consumer; no browser/layout claim')
    (output / 'withdrawals.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Y6_NATIVE_WITHDRAWALS_OK', len(rows), 'all 0/1/0; exact source bytes restored', flush=True)


if __name__ == '__main__':
    main()
