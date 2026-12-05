"""Audit the registered R205D suite and its real live and fixed receipt failures."""
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import traceback
from unittest import mock

ROOT = Path.cwd().resolve()
NAME = 'node:derived_host_presentation'
POINTER = Path('tests/native-costs.d/node__derived_host_presentation.json')
ADVERSARY = Path('tests/diagnostics/derived_host_registry_adversary.py')
TEST = Path('tests/test_derived_host_presentation.js')
TARGETS = ('R205D_HISTORY_USES_VERIFIED_AGGREGATION_WITH_UNCHANGED_OLD_COUNTS',
           'R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION')
MISSING = f"R386_NATIVE_EXACT_COST_COVERAGE: missing={[NAME]!r} extra=[]"
BUDGET_ERROR = 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS: ' + MISSING


def check(condition, msg):
    if not condition:
        raise AssertionError(msg)


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT).decode().strip()


def state():
    return {'head': git('rev-parse', 'HEAD'), 'tree': git('rev-parse', 'HEAD^{tree}'),
            'status': git('status', '--porcelain=v1', '--untracked-files=all')}


def official_module():
    spec = importlib.util.spec_from_file_location('r205d_official_adversary', ROOT / ADVERSARY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    check(module.ROOT == ROOT and module.NODE_SUITE == NAME, 'R205D_WRONG_CHECKOUT')
    return module


@contextlib.contextmanager
def fixture_scope(module, data):
    with contextlib.ExitStack() as stack:
        if data != ROOT:
            for obj, attr, value in [(module.checks.run_all, 'ROOT', data),
                                     (module.checks.run_all, 'HERE', data / 'tests'),
                                     (module.shards, '__file__', str(data / 'tests/native_shards.py'))]:
                stack.enter_context(mock.patch.object(obj, attr, value))
        yield


def frame_data(error):
    return [{'file': f.f_code.co_filename, 'function': getattr(f.f_code, 'co_qualname', f.f_code.co_name), 'line': number}
            for f, number in traceback.walk_tb(error.__traceback__)]


def rejected(out, tag, run, expected_type, expected_text, expected_codes, direct_code):
    try:
        run()
    except Exception as exc:
        (out / (tag + '.traceback.txt')).write_text(traceback.format_exc(), encoding='utf-8')
        cause = exc.__cause__ or exc.__context__
        source = cause if expected_codes else exc
        evidence = {'type': type(exc).__name__, 'message': str(exc), 'frames': frame_data(exc),
                    'cause': None if cause is None else {
                        'type': type(cause).__name__, 'message': str(cause), 'frames': frame_data(cause)}}
        save(out / (tag + '.json'), evidence)
        check(type(exc) is expected_type and str(exc) == expected_text, (tag, evidence))
        if expected_codes:
            check(type(cause) is ValueError and str(cause) == MISSING, (tag, evidence))
        frames = [f.f_code for f, _ in traceback.walk_tb(source.__traceback__)]
        match = expected_codes or [direct_code]
        check(frames[-len(match):] == match, (tag, evidence))
        return evidence
    raise AssertionError(tag + ': withdrawal was accepted')


def run_record(out, tag, command, expected=0):
    result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    (out / (tag + '.stdout')).write_bytes(result.stdout)
    (out / (tag + '.stderr')).write_bytes(result.stderr)
    save(out / (tag + '.json'), {'command': list(map(str, command)), 'exit': result.returncode})
    check(result.returncode == expected,
          (tag, result.returncode, result.stdout[-1500:], result.stderr[-1500:]))
    return result


def audit_data(out, module, data, label):
    reg = module.registry
    pointer = data / POINTER
    source_id = json.loads(pointer.read_bytes())['source_sha256']
    source = data / 'tests/registry-evidence/native' / (source_id + '.json')
    check(digest(source) == source_id, label + ': receipt SHA256')
    records = reg.load_registry(data)
    record, = [row for row in records if row['name'] == NAME]
    def positive():
        module.replay()
        return reg.timing_profile(data)['added'][NAME]
    codes = [module.checks.NativeShardCoverage.test_workspace_historical_budget.__code__,
             module.checks.historical_native_registry.classify.__code__,
             reg.timing_profile.__code__]
    cases = []
    with fixture_scope(module, data):
        baseline = positive()
        costs = module.shards.added_suite_costs()
        check(NAME in costs, label + ': missing original cost')
        originals = reg._receipt_original(json.loads(source.read_bytes()))
        target_row, = [row for row in originals['rows'] if row['name'] == NAME]
        if label == 'live':
            check(originals['suite_binding'] == reg.measurement_binding(data, record), 'live suite_binding')
            check(target_row['passed'] == record['expected']['count'] == 31, 'live official count')
        plan = [(pointer, MISSING)]
        if label == 'live':
            plan.append((source, 'R386_NATIVE_COST_RECEIPT_REQUIRED: ' + source_id))
        for path, reason in plan:
            part = 'pointer' if path == pointer else 'source'
            tag = label + '-' + part
            original_bytes = path.read_bytes()
            mode = stat.S_IMODE(path.stat().st_mode)
            suspended = out / ('withdrawn-' + tag + '.tmp')
            check(not suspended.exists(), str(suspended))
            shutil.move(path, suspended)
            try:
                direct = rejected(out, tag + '-original-profile', lambda: reg.timing_profile(data),
                                  ValueError, reason, [], reg.timing_profile.__code__)
                chain = None
                if path == pointer:
                    # Keep the real pre-withdrawal estimate. Leave the original receipt judge live.
                    with mock.patch.object(module.shards, 'added_suite_costs', return_value=costs):
                        chain = rejected(out, tag + '-original-budget',
                                         lambda: module.expect_target_rejection({NAME}),
                                         AssertionError, BUDGET_ERROR, codes, None)
            finally:
                check(not path.exists(), 'concurrent mutation: ' + str(path))
                shutil.move(suspended, path)
                check(path.read_bytes() == original_bytes and stat.S_IMODE(path.stat().st_mode) == mode,
                      tag + ': restoration bytes/mode')
            check(positive() == baseline, tag + ': restored live judge changed')
            cases.append({'path': str(path.relative_to(data)), 'sha256': digest(path),
                          'mode': oct(mode), 'profile': direct['message'],
                          'chain': chain and chain['message'], 'restored_positive': True})
    panel = {'suite': NAME, 'registry_count': len(records), 'original_cost': baseline,
             'pointer_sha256': digest(pointer), 'source_sha256': source_id, 'original_row': target_row,
             'cases': cases}
    save(out / (label + '.json'), panel)
    return panel


def main():
    sys.dont_write_bytecode = True
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    out = Path(os.environ['RUNNER_TEMP']).resolve() / 'seam/r205d'
    check(not out.is_relative_to(ROOT), 'evidence directory must be outside the checkout')
    out.mkdir(parents=True, exist_ok=True)
    before = state()
    check(not before['status'], before)
    receipt = {'before': before, 'suite': NAME, 'targets': TARGETS}
    save(out / 'receipt.json', receipt)
    try:
        module = official_module()
        receipt['source'] = {}
        for path, expected in [(ADVERSARY, '3cb253cc24d05cd14776681c83761c48b83c6d95'),
                               (TEST, '9f5175339f8495289a7ba74f54e19ac41f1fc113'),
                               (Path('tests/suites.d/node__derived_host_presentation.json'),
                                'fa50c15fdc0485ab639b4329af9b890b89d317a1')]:
            actual = git('hash-object', str(path))
            receipt['source'][str(path)] = actual
            check(actual == expected, (path, actual, expected))
        receipt['fixture_sha256'] = digest(ROOT / 'tests/fixtures/l4_native_history.json')
        check(receipt['fixture_sha256'] == module.FIXTURE_SHA256, 'fixture pin')
        frozen_original = run_record(out, 'original-frozen-adversary',
                                     [sys.executable, '-B', ADVERSARY], expected=1)
        for line in ['R205D_TARGET_NATIVE_RECEIPT: ' + MISSING, 'ValueError: ' + MISSING,
                     'AssertionError: ' + BUDGET_ERROR]:
            check(line in frozen_original.stderr.decode().splitlines(), ('canonical frozen stderr', line))
        with tempfile.TemporaryDirectory(prefix='fixture-', dir=out) as temp:
            module.fixed_baseline_fixture(Path(temp))
            receipt['frozen'] = audit_data(out, module, Path(temp), 'frozen')
        receipt['live'] = audit_data(out, module, ROOT, 'live')
        report_path = out / 'registered-suite.json'
        run_record(out, 'registered-runner', [sys.executable, '-B', 'tests/run_all.py',
                   '--build', '--only', NAME, '--report', report_path])
        report = json.loads(report_path.read_bytes())
        row, = report['rows']
        check(row['name'] == NAME and row['ran'] and row['total'] == row['passed'] == 31
              and row['failed'] == 0 and row.get('skipped', 0) == 0, row)
        receipt['registered'] = row
        # The aggregate runner may retain only counts. Obtain named rows from the declared tests.
        declaration = json.loads((ROOT / 'tests/suites.d/node__derived_host_presentation.json').read_bytes())
        command = declaration['execution']['cmd']
        check(command[:2] == ['--test', '--test-reporter=spec'], command)
        tap = run_record(out, 'registered-suite-names', ['node', '--test', '--test-reporter=tap', *command[2:]])
        lines = tap.stdout.decode().splitlines()
        for title in TARGETS:
            check(any(line.startswith('ok ') and line.split(' - ', 1)[-1] == title for line in lines),
                  ('missing passing registered test', title))
        for line in ['# tests 31', '# pass 31', '# fail 0', '# skipped 0']:
            check(line in lines, line)
        receipt['complete'] = True
    except Exception:
        receipt['failure'] = traceback.format_exc()
        raise
    finally:
        after = state()
        receipt['after'] = after
        save(out / 'receipt.json', receipt)
        check(before == after, ('checkout changed', before, after))
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    main()
