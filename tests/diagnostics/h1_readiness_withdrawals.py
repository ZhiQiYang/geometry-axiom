#!/usr/bin/env python3
"""H1/R526-1 named withdrawals without modifying working product files.

Run after T2/P2, for example:
  TMPDIR=/path/to/work python3 tests/diagnostics/h1_readiness_withdrawals.py \
      --output /path/to/new-results --before-reference /path/to/P1/references.inc

The optional prior file must be the real references.inc immediately before P2
(with capacity P1 already applied). C/header/include inputs are frozen in an
isolated copy. Each withdrawal builds its own copy; a baseline executable is
reused only while its source and executable bytes stay unchanged. Each named
withdrawal has real before/withdrawn/restored runs. Only the specified assertion
counts as red; compiler errors, test errors, other assertions and timeouts fail
this diagnostic. Raw outputs are diagnostics, not canonical cost/receipt files.
"""
from pathlib import Path
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path('geometry-core/references.inc')
PREFLIGHT = Path('geometry-core/grid_subdivision.inc')
WORK = 'test_shared_source_work_is_linear_at_20_64_and_128'
WAIT = ('test_timber_waiting_is_recomputed_after_each_placement',
        'test_grouped_timber_dimensions_wait_for_complete_group')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(text, old, new, name):
    if text.count(old) != 1:
        raise AssertionError('H1_WITHDRAWAL_SOURCE_ANCHOR: ' + name)
    return text.replace(old, new, 1)


def variants(original, grid, legacy_grid, before):
    first = grid.index('static bool grid_subdivision_used(')
    last = grid.index('/* R32: an active rule', first)
    old_grid = grid[:first] + legacy_grid + grid[last:]
    if before is not None:
        yield ('W00-whole-reference-fix', {SOURCE: before, PREFLIGHT: old_grid}, (WORK,),
               'H1_READY_LINEAR_WORK_128', 'H1_READY_LINEAR_WORK_')
    value = replace_once(original,
        '    if (ready->state[i]) return ready->state[i]==2;\n', '', 'memo')
    yield ('W01-frontier-memo', {SOURCE: value}, (WORK,),
           'H1_READY_LINEAR_WORK_128', 'H1_READY_LINEAR_WORK_')
    value = replace_once(original,
        '        memset(ready.state,0,sizeof ready.state);\n', '', 'frontier-reset')
    yield ('W02-frontier-reset', {SOURCE: value}, WAIT,
           'H1_DUMP_LEGACY_BYTE_EQUAL: timber-wait', 'H1_DUMP_LEGACY_BYTE_EQUAL:')
    first = original.index('static size_t reference_dump_find(')
    last = original.index('static void reference_dump_prepare_guides(', first)
    value = original[:first] + '''static size_t reference_dump_find(const ReferenceDumpId *ids,size_t count,unsigned long id)
{
    for (size_t i=0;i<count;++i) {
        if ((unsigned long)ids[i].id==id) return ids[i].index;
    }
    return count;
}
''' + original[last:]
    yield ('W03-index-search', {SOURCE: value}, (WORK,),
           'H1_LOOKUP_NEAR_LINEAR_WORK_128', 'H1_LOOKUP_NEAR_LINEAR_WORK_')
    old = '''    for (size_t i=0;i<count;++i) {
        size_t at=reference_dump_find(guides,count,w->app.guide_texts[i].id);
        if (at<count && !text[at]) text[at]=w->app.guide_texts[i].expression;
    }
'''
    new = '''    for (size_t i=0;i<count;++i) {
        text[i]=app_guide_expression(w,geo_guides_values(&w->geo.guide_lines)[i].id);
    }
'''
    value = replace_once(original, old, new, 'text-index')
    yield ('W04-text-table-index', {SOURCE: value}, (WORK,),
           'H1_LOOKUP_NEAR_LINEAR_WORK_128', 'H1_LOOKUP_NEAR_LINEAR_WORK_')
    yield ('W05-preflight-index', {PREFLIGHT: old_grid}, (WORK,),
           'H1_PREFLIGHT_NEAR_LINEAR_WORK_128', 'H1_PREFLIGHT_NEAR_LINEAR_WORK_')


def snapshot(root, destination):
    tracked = subprocess.run(['git', 'ls-files', '-z'], cwd=root,
                             check=True, capture_output=True).stdout.decode().split('\0')
    names = {'current_geometry.c', 'room_a.scene',
             'tests/test_reference_dump_ready.py', 'tests/reference_dump_ready_harness.c',
             'tests/fixtures/reference_dump_legacy.inc',
             'tests/fixtures/grid_subdivision_used_legacy.inc'}
    names.update(name for name in tracked if Path(name).suffix in ('.c', '.h', '.inc'))
    for name in sorted(names):
        source = root / name
        if not source.is_file():
            continue  # Unrelated sparse-checkout sources are not dependencies.
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def load_test(source_root, name):
    path = source_root / 'tests/test_reference_dump_ready.py'
    spec = importlib.util.spec_from_file_location('h1_readiness_' + re.sub(r'\W', '_', name), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ReferenceDumpReady


def build(test, log):
    with log.open('w', encoding='utf-8') as stream:
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            try:
                test.setUpClass()
            except BaseException:
                traceback.print_exc()
                raise


def run_tests(test, names, log, expected=None, allowed=None):
    with log.open('w', encoding='utf-8') as stream:
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            # Class fixtures are explicitly built once from frozen inputs.
            # TestCase.run preserves real unittest assertions and subtests.
            result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
                lambda output: [test(name).run(output) for name in names])
    failures = [trace for _, trace in result.failures]
    if result.errors:
        raise AssertionError('H1_WITHDRAWAL_TEST_ERROR: ' + str(log))
    if expected is None:
        if not result.wasSuccessful():
            raise AssertionError('H1_WITHDRAWAL_BASELINE_NOT_GREEN: ' + str(log))
    elif (not failures or not any(expected in trace for trace in failures)
          or any(allowed not in trace for trace in failures)):
        raise AssertionError('H1_WITHDRAWAL_NAMED_ASSERTION_REQUIRED: ' + expected + ' in ' + str(log))
    observed = {'tests': result.testsRun, 'failures': len(result.failures),
                'errors': len(result.errors), 'result': int(not result.wasSuccessful()),
                'expected_assertion': expected, 'raw_log': str(log)}
    print('H1_WITHDRAWAL_RUN ' + json.dumps(observed, sort_keys=True), flush=True)
    return observed


def finish(test, artifacts):
    os.environ['GEOMETRY_H1_READINESS_ARTIFACTS'] = str(artifacts)
    test.tearDownClass()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--before-reference', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    temporary = out / 'temporary'
    temporary.mkdir()
    tempfile.tempdir = str(temporary)
    originals = {path: (ROOT / path).read_bytes() for path in (SOURCE, PREFLIGHT)}
    if any(b'\r' in value for value in originals.values()):
        raise AssertionError('H1_WITHDRAWAL_LF_SOURCE_REQUIRED')
    original = originals[SOURCE].decode('utf-8')
    grid = originals[PREFLIGHT].decode('utf-8')
    legacy_grid = (ROOT / 'tests/fixtures/grid_subdivision_used_legacy.inc').read_text(encoding='utf-8')
    before = args.before_reference.read_text(encoding='utf-8') if args.before_reference else None
    frozen = out / 'baseline-source'
    snapshot(ROOT, frozen)
    baseline = load_test(frozen, 'baseline')
    records = []
    built = False
    try:
        build(baseline, out / 'baseline-build.raw.log')
        built = True
        binary_sha = sha(baseline.executable.read_bytes())
        full_names = unittest.defaultTestLoader.getTestCaseNames(baseline)
        run_tests(baseline, full_names, out / 'baseline-all.raw.log')
        for name, changes, names, expected, allowed in variants(original, grid, legacy_grid, before):
            before_run = run_tests(baseline, names, out / (name + '.before.raw.log'))
            isolated = out / (name + '-source')
            shutil.copytree(frozen, isolated)
            for path, text in changes.items():
                (isolated / path).write_text(text, encoding='utf-8', newline='\n')
            variant = load_test(isolated, name)
            variant_built = False
            try:
                build(variant, out / (name + '.build.raw.log'))
                variant_built = True
                withdrawn = run_tests(variant, names, out / (name + '.withdrawn.raw.log'),
                                      expected, allowed)
            finally:
                if variant_built:
                    finish(variant, out / 'artifacts' / name)
            if (sha(baseline.executable.read_bytes()) != binary_sha
                    or any((frozen / path).read_bytes() != value for path, value in originals.items())):
                raise AssertionError('H1_WITHDRAWAL_FROZEN_BASELINE_CHANGED')
            restored = run_tests(baseline, names, out / (name + '.restored.raw.log'))
            records.append({'withdrawal': name,
                'sources': {str(path): sha(text.encode('utf-8')) for path, text in changes.items()},
                'before': before_run, 'withdrawn': withdrawn, 'restored': restored})
            print('H1_WITHDRAWAL_CONFIRMED ' + name + ' 0/1/0', flush=True)
        run_tests(baseline, full_names, out / 'restored-all.raw.log')
    finally:
        if built:
            finish(baseline, out / 'artifacts' / 'baseline')
        if any((ROOT / path).read_bytes() != value for path, value in originals.items()):
            raise AssertionError('H1_WITHDRAWAL_WORKING_SOURCE_CHANGED')
        (out / 'observed-results.json').write_text(json.dumps(
            {'sources': {str(path): sha(value) for path, value in originals.items()},
             'withdrawals': records}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
