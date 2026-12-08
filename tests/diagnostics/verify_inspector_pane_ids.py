#!/usr/bin/env python3
"""Verify the independent pane-ID census without changing any audit verdict.

The collector and six original walks retain their raw output and exit codes.
Only the two named placement focus diagnostics may explain an audit exit 1;
their declared focus semantics and observed focus must match a frozen
pre-product-change baseline. Complete payloads, including non-contract pixel
rectangles, remain in the original excerpts. This verifier never calls those
audits green.

``freeze`` is a preparation operation, not acceptance. It records the exact
baseline trace inventory and original assertion identities, plus small exact
focus excerpts. The baseline product bytes must match the specified Git commit.
``verify`` checks the complete current census against that reviewed inventory.
The JSON written here is a local scope verdict, not an official CI cost receipt.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = 'tests/diagnostics/inspector_scoped_runs.json'
HELPER = 'tests/diagnostics/inspector_scoped_characterization.cjs'
COLLECTOR = 'tests/diagnostics/run_inspector_scoped_characterization.py'
RUNNER = 'tests/diagnostics/run_dom_id_audit.py'
BASE = '76dcb05af21687ad5739ae2b1d91cc4c366272f1'
COVERAGE_SCHEMA = 'geometry-inspector-pane-id-coverage/1'
VERDICT_SCHEMA = 'geometry-inspector-pane-id-verdict/1'
FOCUS_NAME = 'PLACE_NEXT_FOCUSES_VISIBLE_FACE_ORIGIN'
FOCUS_RUNS = {'space_place-placement-1400', 'space_place-placement-390'}
FOCUS_STATES = ('place-after-next', 'place-confirmed')
FOCUS_DETAIL_FIELDS = ('id', 'tag', 'scope', 'visible', 'firstPane', 'firstVisible', 'markup')
ADAPTERS = {
    'tests/diagnostics/dom_id_room_audit.cjs': ('report.json', 'assertions', ('errors', 'blocked')),
    'tests/diagnostics/dom_id_face_audit.cjs': ('report.json', 'checks', ('errors', 'blocked')),
    'tests/diagnostics/dom_id_space_place_audit.cjs': ('report.json', 'results', ('errors', 'failures')),
    'tests/diagnostics/dom_id_workspaces_audit.cjs': ('inventory.json', 'cases', ('exceptions',)),
    'tests/diagnostics/dom_id_common_audit.cjs': ('inventory.json', 'cases', ('exceptions',)),
    'tests/diagnostics/dom_id_auxiliary_audit.cjs': ('report.json', 'assertions', ('errors', 'blocked')),
}
PRODUCERS = (MANIFEST, HELPER, COLLECTOR, RUNNER, *ADAPTERS,
             'tests/room_outline_fixture.js', 'tests/reference_pdf_fixture.js')


class CensusRejected(ValueError):
    pass


def require(condition, code, detail=''):
    if not condition:
        raise CensusRejected(code + (': ' + str(detail) if detail else ''))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'PANE_IDS_JSON_DUPLICATE_KEY', key)
        result[key] = value
    return result


def raw_file(root, relative):
    root = Path(root).resolve()
    path = root / relative
    require(not Path(relative).is_absolute() and '..' not in Path(relative).parts,
            'PANE_IDS_UNSAFE_PATH', relative)
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),
            'PANE_IDS_REQUIRED_FILE', relative)
    return path.read_bytes()


def read_json(root, relative):
    try:
        return json.loads(raw_file(root, relative), object_pairs_hook=unique_object)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise CensusRejected('PANE_IDS_JSON: ' + relative) from error


def fingerprint(root, paths):
    return {path: digest(raw_file(root, path)) for path in sorted(paths)}


def product_fingerprint(root):
    files = sorted(path.relative_to(root).as_posix()
                   for path in (root / 'geometry-web').glob('*.js'))
    require(bool(files), 'PANE_IDS_PRODUCT_SOURCE_EMPTY')
    return fingerprint(root, files)


def assertion_identity(row, cases=False):
    fields = ('family', 'viewport') if cases else ('name', 'width', 'state', 'label')
    require(isinstance(row, dict), 'PANE_IDS_ASSERTION_SHAPE')
    required = 'family' if cases else 'name'
    require(isinstance(row.get(required), str) and row[required], 'PANE_IDS_ASSERTION_ID')
    if cases:
        require(row.get('status') in ('PASS', 'FAIL'), 'PANE_IDS_CASE_STATUS')
    else:
        require(type(row.get('ok')) is bool, 'PANE_IDS_ASSERTION_STATUS')
    return {key: row[key] for key in fields if key in row}


def focus_excerpt(run, assertions, traces, raw):
    failures = [row for row in assertions if row.get('ok') is False]
    require(run['id'] in FOCUS_RUNS and len(failures) == 1,
            'PANE_IDS_UNEXPECTED_AUDIT_FAILURE', run['id'])
    failed = failures[0]
    require(failed.get('name') == FOCUS_NAME and failed.get('state') == 'place-after-next'
            and failed.get('width') == run['viewport']['width'],
            'PANE_IDS_UNEXPECTED_AUDIT_FAILURE', run['id'])
    focus = []
    for state in FOCUS_STATES:
        found = [trace for trace in traces if trace['state'] == state]
        require(len(found) == 1, 'PANE_IDS_FOCUS_CHECKPOINT', run['id'] + ' / ' + state)
        trace = found[0]
        focus.append({'key': trace['key'], 'before': trace['before']['focus'],
                      'after': trace['after']['focus']})
    prefix = 'FAIL ' + str(run['viewport']['width']) + ' ' + FOCUS_NAME + ' '
    lines = [line for line in raw.decode('utf-8').splitlines() if line.startswith(prefix)]
    require(len(lines) == 1, 'PANE_IDS_FOCUS_RAW', run['id'])
    try:
        detail = json.loads(lines[0][len(prefix):], object_pairs_hook=unique_object)
    except json.JSONDecodeError as error:
        raise CensusRejected('PANE_IDS_FOCUS_RAW: ' + run['id']) from error
    require(detail == failed.get('detail'), 'PANE_IDS_FOCUS_RAW', run['id'])
    return {'assertion': failed, 'focus': focus, 'raw_line': lines[0]}


def focus_semantics(excerpt):
    """Keep the full original elsewhere; pixel rectangles are not this contract."""
    assertion = excerpt['assertion']
    detail = assertion.get('detail')
    require(isinstance(detail, dict) and all(key in detail for key in FOCUS_DETAIL_FIELDS),
            'PANE_IDS_FOCUS_DETAIL')
    return {'name': assertion['name'], 'width': assertion['width'], 'state': assertion['state'],
            'ok': assertion['ok'], 'detail': {key: detail[key] for key in FOCUS_DETAIL_FIELDS},
            'focus': excerpt['focus']}


def validate_trace(trace, run):
    require(isinstance(trace, dict) and isinstance(trace.get('key'), str),
            'PANE_IDS_TRACE_SHAPE', run['id'])
    require(trace.get('documentKind') in ('main', 'iframe'), 'PANE_IDS_DOCUMENT_KIND', trace['key'])
    require(all(type(trace.get(key)) is int and trace[key] > 0 for key in ('width', 'height')),
            'PANE_IDS_VIEWPORT', trace['key'])
    if trace['documentKind'] == 'main':
        require(trace['width'] == run['viewport']['width'] and trace['height'] == run['viewport']['height'],
                'PANE_IDS_VIEWPORT', trace['key'])
    require(trace['key'] == ' / '.join(str(trace.get(key)) for key in
            ('family', 'state', 'width', 'height', 'documentKind', 'scope')),
            'PANE_IDS_TRACE_KEY_IDENTITY', trace['key'])
    require(trace.get('error', 'missing') is None, 'PANE_IDS_REDRAW_ERROR', trace['key'])
    for phase in ('before', 'after'):
        state = trace.get(phase)
        require(isinstance(state, dict) and isinstance(state.get('panes'), list)
                and bool(state['panes']) and 'focus' in state, 'PANE_IDS_SNAPSHOT', trace['key'])
        require(state.get('duplicateRootIds') == [], 'PANE_IDS_DUPLICATE_ROOT', trace['key'])
        roots = [pane.get('key') for pane in state['panes']]
        require(all(isinstance(key, str) for key in roots) and len(roots) == len(set(roots)),
                'PANE_IDS_DUPLICATE_ROOT', trace['key'])
        for pane in state['panes']:
            require(pane.get('duplicates') == [], 'PANE_IDS_DUPLICATE', trace['key'] + ' / ' + str(pane.get('key')))
            require(isinstance(pane.get('fields'), list) and isinstance(pane.get('details'), list),
                    'PANE_IDS_SNAPSHOT', trace['key'])
            keys = [row.get('key') for row in pane['fields'] + pane['details']]
            ids = [key for key in keys if isinstance(key, str) and key.startswith('#')]
            require(len(ids) == len(set(ids)) and pane['key'] not in ids,
                    'PANE_IDS_DUPLICATE', trace['key'] + ' / ' + pane['key'])
    require(trace.get('duplicateIds') == [] and trace.get('duplicateRoots') == [],
            'PANE_IDS_DUPLICATE', trace['key'])
    require(trace.get('baselineDifferences') == [], 'PANE_IDS_COMPARISON_ERROR', trace['key'])
    operation = trace.get('operation')
    require(operation is None or isinstance(operation, dict)
            and operation.get('kind') in ('workflow-transition', 'presentation'),
            'PANE_IDS_OPERATION', trace['key'])
    if not operation or operation['kind'] != 'workflow-transition':
        persistence = trace.get('persistence')
        require(isinstance(persistence, dict) and set(persistence) == {'before', 'after'}
                and persistence['before'] == persistence['after']
                and trace.get('persistenceDifferences') == [],
                'PANE_IDS_PERSISTENCE_WRITE', trace['key'])


def inspect_census(root, census, collector_exit, collector_log, retry_censuses=()):
    """Read complete evidence. No named diagnostic is accepted in this step."""
    root, census = Path(root).resolve(), Path(census).resolve()
    require(type(collector_exit) is int and collector_exit in (0, 1), 'PANE_IDS_COLLECTOR_EXIT', collector_exit)
    manifest_raw = raw_file(root, MANIFEST)
    manifest = read_json(root, MANIFEST)
    require(manifest.get('schema') == 'geometry-inspector-characterization-runs/1', 'PANE_IDS_MANIFEST_SCHEMA')
    runs = manifest.get('runs')
    require(isinstance(runs, list) and len(runs) == 54, 'PANE_IDS_MANIFEST_RUNS')
    ids = [run.get('id') for run in runs]
    require(all(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9_-]+', name) for name in ids)
            and len(ids) == len(set(ids)), 'PANE_IDS_MANIFEST_RUNS')
    product = product_fingerprint(root)
    selected, origins = {}, []
    for index, (directory, original_exit, log_path) in enumerate([(census, collector_exit, collector_log), *retry_censuses]):
        directory = Path(directory).resolve()
        require(type(original_exit) is int and original_exit in (0, 1), 'PANE_IDS_COLLECTOR_EXIT', original_exit)
        report = read_json(directory, 'report.json')
        require(report.get('schema') == 'geometry-inspector-census/1'
                and report.get('acceptance') is False, 'PANE_IDS_CENSUS_SCHEMA')
        require(isinstance(report.get('head'), str) and re.fullmatch(r'[0-9a-f]{40}', report['head']),
                'PANE_IDS_SOURCE_HEAD')
        require(report.get('manifest_sha256') == digest(manifest_raw)
                and raw_file(directory, 'runs.source.json') == manifest_raw, 'PANE_IDS_MANIFEST_SOURCE')
        require(raw_file(directory, 'runner.source.py') == raw_file(root, COLLECTOR), 'PANE_IDS_COLLECTOR_SOURCE')
        require(report.get('source_sha256') == product, 'PANE_IDS_PRODUCT_SOURCE')
        rows = report.get('results')
        require(isinstance(rows, list) and rows, 'PANE_IDS_RUN_COVERAGE')
        row_ids = [row.get('id') for row in rows]
        require(len(row_ids) == len(set(row_ids)) and all(name in ids for name in row_ids)
                and (index > 0 or row_ids == ids), 'PANE_IDS_RUN_COVERAGE')
        require(all('comparison_exit' not in row for row in rows), 'PANE_IDS_COMPARISON_RUN',
                'the independent census must not hide a separate baseline-comparison verdict')
        # An explicitly superseded baseline run may have crashed (for example
        # exit 247). Preserve that original integer; only the ultimately chosen
        # 54 rows are eligible for the strict 0/1 verdict below.
        require(all(type(row.get('exit')) is int for row in rows), 'PANE_IDS_CHILD_EXIT')
        require(original_exit == int(any(row['exit'] for row in rows)), 'PANE_IDS_COLLECTOR_EXIT_MISMATCH')
        log_path = Path(log_path).absolute()
        collector_raw = raw_file(log_path.parent, log_path.name)
        try:
            logged_rows = [json.loads(line, object_pairs_hook=unique_object)
                           for line in collector_raw.decode('utf-8').splitlines()]
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise CensusRejected('PANE_IDS_COLLECTOR_LOG: unexpected top-level output') from error
        require(logged_rows == rows, 'PANE_IDS_COLLECTOR_LOG', 'missing, additional or changed collector rows')
        origin = {'label': directory.name, 'report_sha256': digest(raw_file(directory, 'report.json')),
                  'source_head': report.get('head'), 'collector_exit': original_exit,
                  'collector_log': log_path.name, 'collector_log_sha256': digest(collector_raw),
                  'runs': [{'id': row['id'], 'exit': row['exit']} for row in rows]}
        origins.append(origin)
        for row in rows:
            selected[row['id']] = (directory / row['id'], row, origin)
    result = []
    for run in runs:
        run_id, script = run['id'], run.get('script')
        require(script in ADAPTERS, 'PANE_IDS_UNREVIEWED_WALK', script)
        directory, row, origin = selected[run_id]
        require(row['exit'] in (0, 1), 'PANE_IDS_CHILD_EXIT', run_id + ' / ' + str(row['exit']))
        runner = read_json(directory, 'runner.json')
        require(type(runner.get('exit')) is int and runner['exit'] == row['exit'],
                'PANE_IDS_CHILD_EXIT_MISMATCH', run_id)
        require(raw_file(directory, 'test-source.cjs') == raw_file(root, script)
                and raw_file(directory, 'runner-source.py') == raw_file(root, RUNNER),
                'PANE_IDS_WALK_SOURCE', run_id)
        raw = raw_file(directory, 'browser.raw')
        require(runner.get('raw_bytes') == len(raw) and runner.get('raw_sha256') == digest(raw),
                'PANE_IDS_RAW_HASH', run_id)
        traces_raw = raw_file(directory, 'inspector-characterization.json')
        trace_document = read_json(directory, 'inspector-characterization.json')
        require(trace_document.get('schema') == 'geometry-inspector-characterization/1'
                and trace_document.get('baseline') is None, 'PANE_IDS_TRACE_SCHEMA', run_id)
        require(trace_document.get('sourceSHA256') == digest(raw_file(root, HELPER))
                and raw_file(directory, 'inspector_scoped_characterization.source.cjs') == raw_file(root, HELPER),
                'PANE_IDS_OBSERVER_SOURCE', run_id)
        traces = trace_document.get('traces')
        require(isinstance(traces, list) and traces, 'PANE_IDS_EMPTY_TRACE', run_id)
        require(type(row.get('states')) is int and row['states'] == len(traces)
                and row.get('trace_sha256') == digest(traces_raw),
                'PANE_IDS_TRACE_HASH', run_id)
        keys = [trace.get('key') for trace in traces]
        require(all(isinstance(key, str) for key in keys) and len(keys) == len(set(keys)),
                'PANE_IDS_TRACE_KEYS', run_id)
        for trace in traces:
            validate_trace(trace, run)
        report_name, field, errors = ADAPTERS[script]
        audit_raw = raw_file(directory, report_name)
        audit = read_json(directory, report_name)
        for error_field in errors:
            require(audit.get(error_field) == [], 'PANE_IDS_AUDIT_ERROR', run_id + ' / ' + error_field)
        assertions = audit.get(field)
        require(isinstance(assertions, list), 'PANE_IDS_ASSERTIONS_MISSING', run_id)
        identities = [assertion_identity(item, field == 'cases') for item in assertions]
        failures = [item for item in assertions if item.get('status') == 'FAIL' or item.get('ok') is False]
        require(row['exit'] == int(bool(failures)), 'PANE_IDS_UNEXPLAINED_CHILD_EXIT', run_id)
        excerpt = focus_excerpt(run, assertions, traces, raw) if failures else None
        allowed = excerpt['raw_line'] if excerpt else None
        lines = raw.decode('utf-8').splitlines()
        bad = [line for line in lines if line.startswith(('FAIL ', 'FLOW_ERROR ', 'BLOCKED ', 'PAGE_ERROR ', 'FATAL:'))
               and line != allowed]
        require(not bad, 'PANE_IDS_UNEXPECTED_RAW_FAILURE', run_id + ' / ' + str(bad[:1]))
        require(sum(line == allowed for line in lines) == (1 if allowed else 0), 'PANE_IDS_FOCUS_RAW', run_id)
        marker = 'PASS INSPECTOR_IDS_UNIQUE_PER_PANE '
        observed = [line[len(marker):].rsplit(' {', 1)[0] for line in lines if line.startswith(marker)]
        require(Counter(observed) == Counter(keys), 'PANE_IDS_RAW_TRACE_COVERAGE', run_id)
        result.append({'id': run_id, 'audit_exit': row['exit'], 'trace_keys': keys,
                       'terminal_checkpoint': keys[-1], 'assertions': identities,
                       'trace_operations': [{'key': trace['key'], 'operation': trace.get('operation')}
                                            for trace in traces],
                       'known_focus_diagnostic': excerpt,
                       'origin': {'report_sha256': origin['report_sha256'], 'source_head': origin['source_head']},
                       'originals': {'browser.raw': digest(raw), report_name: digest(audit_raw),
                                     'inspector-characterization.json': digest(traces_raw)}})
    return {'manifest_sha256': digest(manifest_raw), 'producer_sha256': fingerprint(root, PRODUCERS),
            'source_head': origins[0]['source_head'], 'source_sha256': product,
            'collector_exit': collector_exit, 'runs': result,
            'composition': {'kind': 'explicit-baseline-retries' if retry_censuses else 'single-collector',
                            'source_reports': origins}}


def require_product_commit(root, product, commit):
    require(isinstance(commit, str) and re.fullmatch(r'[0-9a-f]{40}', commit), 'PANE_IDS_BASE_COMMIT')
    for relative, expected in product.items():
        original = subprocess.run(['git', 'show', commit + ':' + relative], cwd=root, capture_output=True)
        require(original.returncode == 0 and digest(original.stdout) == expected,
                'PANE_IDS_BASE_PRODUCT_CHANGED', relative)


def freeze(root, census, collector_exit, product_commit, collector_log, retry_censuses=()):
    require(product_commit == BASE, 'PANE_IDS_BASE_COMMIT')
    observed = inspect_census(root, census, collector_exit, collector_log, retry_censuses)
    require_product_commit(root, observed['source_sha256'], product_commit)
    diagnostics = {row['id'] for row in observed['runs'] if row['known_focus_diagnostic']}
    require(diagnostics == FOCUS_RUNS, 'PANE_IDS_BASELINE_DIAGNOSTICS', sorted(diagnostics))
    return {'schema': COVERAGE_SCHEMA, 'purpose': 'Frozen pre-product-change census inventory; not acceptance.',
            'baseline_product_commit': product_commit, **observed}


def verify(root, census, coverage, collector_exit, collector_log):
    require(coverage.get('schema') == COVERAGE_SCHEMA, 'PANE_IDS_COVERAGE_SCHEMA')
    require(coverage.get('baseline_product_commit') == BASE, 'PANE_IDS_BASE_COMMIT')
    observed = inspect_census(root, census, collector_exit, collector_log)
    for field in ('manifest_sha256', 'producer_sha256'):
        require(observed[field] == coverage.get(field), 'PANE_IDS_FROZEN_SOURCE_CHANGED', field)
    expected = coverage.get('runs')
    require(isinstance(expected, list) and [row.get('id') for row in expected]
            == [row['id'] for row in observed['runs']], 'PANE_IDS_FROZEN_RUN_COVERAGE')
    require({row['id'] for row in expected if row.get('known_focus_diagnostic')} == FOCUS_RUNS,
            'PANE_IDS_FROZEN_DIAGNOSTICS')
    known = []
    for actual, baseline in zip(observed['runs'], expected):
        for field in ('trace_keys', 'terminal_checkpoint', 'assertions', 'trace_operations'):
            require(actual[field] == baseline.get(field), 'PANE_IDS_FROZEN_COVERAGE', actual['id'] + ' / ' + field)
        if baseline.get('known_focus_diagnostic'):
            require(actual['known_focus_diagnostic'] is not None,
                    'PANE_IDS_BASELINE_FOCUS_CHANGED', actual['id'] + ' / original failing check changed')
            require(focus_semantics(actual['known_focus_diagnostic'])
                    == focus_semantics(baseline['known_focus_diagnostic']),
                    'PANE_IDS_BASELINE_FOCUS_CHANGED', actual['id'])
            known.append({'run': actual['id'], 'audit_exit': actual['audit_exit'],
                          'assertion': actual['known_focus_diagnostic']['assertion'],
                          'baseline_originals': baseline['originals'], 'current_originals': actual['originals']})
    return {'schema': VERDICT_SCHEMA, 'scope': 'pane-id-census', 'pane_id_census_passed': True,
            'complete_original_audit_passed': collector_exit == 0,
            'collector_exit': collector_exit, 'audit_nonzero_runs': [row['id'] for row in observed['runs'] if row['audit_exit']],
            'runs': len(observed['runs']), 'states': sum(len(row['trace_keys']) for row in observed['runs']),
            'known_baseline_focus_diagnostics': known,
            'manifest_sha256': observed['manifest_sha256'], 'coverage_sha256': digest(canonical(coverage).encode()),
            'source_head': observed['source_head'], 'source_sha256': observed['source_sha256'],
            'collector_original': observed['composition']['source_reports'][0],
            'note': 'A pane-ID pass does not turn the retained original audit failures into passes.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('freeze', 'verify'))
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--census', type=Path, required=True)
    parser.add_argument('--collector-exit', type=int, required=True)
    parser.add_argument('--collector-log', type=Path, required=True,
                        help='unaltered complete collector stdout and stderr, including any trailing failure')
    parser.add_argument('--coverage', type=Path)
    parser.add_argument('--baseline-product-commit', default=BASE)
    parser.add_argument('--retry-census', nargs=3, action='append', default=[], metavar=('EXIT', 'DIRECTORY', 'COLLECTOR_LOG'),
                        help='freeze only: explicitly retain and supersede runs from a later original census')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.mode == 'verify' and not args.coverage:
        parser.error('verify requires the reviewed frozen --coverage file')
    if args.mode == 'verify' and args.retry_census:
        parser.error('--retry-census prepares a reviewed baseline; verify requires one complete original candidate run')
    require(not args.out.exists(), 'PANE_IDS_OUTPUT_EXISTS', args.out)
    try:
        if args.mode == 'freeze':
            result = freeze(args.root, args.census, args.collector_exit, args.baseline_product_commit,
                            args.collector_log, [(Path(directory), int(status), Path(log))
                                                 for status, directory, log in args.retry_census])
        else:
            coverage = read_json(args.coverage.resolve().parent, args.coverage.name)
            result = verify(args.root, args.census, coverage, args.collector_exit, args.collector_log)
    except (CensusRejected, KeyError, TypeError, OSError, UnicodeError) as error:
        result = {'schema': VERDICT_SCHEMA, 'scope': 'pane-id-census', 'pane_id_census_passed': False,
                  'collector_exit': args.collector_exit, 'error': str(error)}
        status = 1
    else:
        status = 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    if args.mode == 'freeze' and status == 0:
        print('FROZEN_BASELINE_COVERAGE ' + str(args.out))
    else:
        print(json.dumps(result, ensure_ascii=False))
    return status


if __name__ == '__main__':
    raise SystemExit(main())
