#!/usr/bin/env python3
"""Synthetic negative controls for the offline pane-ID verdict reader.

These temporary JSON/log fixtures do not run a browser and are not evidence
receipts. Each mutation keeps unrelated hashes consistent, so rejection must
come from the named semantic/completeness gate rather than incidental damage.
"""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest


SCRIPT = Path(__file__).with_name('verify_inspector_pane_ids.py')
SPEC = importlib.util.spec_from_file_location('inspector_pane_id_verifier', SCRIPT)
V = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(V)
MANIFEST_BYTES = (SCRIPT.parents[2] / V.MANIFEST).read_bytes()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


class CensusFixture:
    def __init__(self, temporary):
        self.root, self.census = temporary / 'root', temporary / 'census'
        self.collector_log = temporary / 'collector.log'
        self.root.mkdir()
        self.census.mkdir()
        self.runs = json.loads(MANIFEST_BYTES)['runs']
        for name in V.PRODUCERS:
            file = self.root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(MANIFEST_BYTES if name == V.MANIFEST else ('# synthetic ' + name + '\n').encode())
        (self.root / 'geometry-web').mkdir()
        (self.root / 'geometry-web/app.js').write_text('// synthetic product; never evaluated\n')
        self.report = {'schema': 'geometry-inspector-census/1', 'head': 'a' * 40,
                       'source_sha256': V.product_fingerprint(self.root),
                       'manifest_sha256': V.digest(MANIFEST_BYTES), 'acceptance': False, 'results': []}
        (self.census / 'runs.source.json').write_bytes(MANIFEST_BYTES)
        (self.census / 'runner.source.py').write_bytes((self.root / V.COLLECTOR).read_bytes())
        self.data = {}
        for run in self.runs:
            run_id = run['id']
            directory = self.census / run_id
            directory.mkdir()
            report_name, field, errors = V.ADAPTERS[run['script']]
            placement = run_id in V.FOCUS_RUNS
            states = list(V.FOCUS_STATES) if placement else ['synthetic-start', 'synthetic-terminal']
            traces = [self.trace(run, state) for state in states]
            if placement:
                assertions = [{'width': run['viewport']['width'], 'state': 'place-after-next',
                               'name': V.FOCUS_NAME, 'ok': False,
                               'detail': {'id': 'referenceNextPlace', 'tag': 'BUTTON', 'scope': None,
                                          'visible': True, 'firstPane': 'inspectorContent', 'firstVisible': False,
                                          'markup': '<button id="referenceNextPlace">next</button>',
                                          'rect': {'x': 10, 'y': 20, 'width': 80, 'height': 24}}},
                              {'width': run['viewport']['width'], 'state': 'place-confirmed',
                               'name': 'PLACE_SUBMISSION_USES_VISIBLE_PANE_VALUES', 'ok': True}]
            elif field == 'cases':
                assertions = [{'family': run['family'], 'viewport': run['viewport'], 'status': 'PASS'}]
            else:
                assertions = [{'name': 'SYNTHETIC_COMPLETED', 'width': run['viewport']['width'], 'ok': True}]
            audit = {field: assertions, **{name: [] for name in errors}}
            row = {'id': run_id, 'exit': int(placement), 'seconds': 1}
            self.report['results'].append(row)
            self.data[run_id] = {'run': run, 'directory': directory, 'traces': traces, 'audit': audit,
                                 'row': row, 'report_name': report_name, 'field': field}
            (directory / 'test-source.cjs').write_bytes((self.root / run['script']).read_bytes())
            (directory / 'runner-source.py').write_bytes((self.root / V.RUNNER).read_bytes())
            (directory / 'inspector_scoped_characterization.source.cjs').write_bytes((self.root / V.HELPER).read_bytes())
            self.save(run_id)
        self.save_report()
        observed = V.inspect_census(self.root, self.census, 1, self.collector_log)
        self.coverage = {'schema': V.COVERAGE_SCHEMA, 'baseline_product_commit': V.BASE,
                         'purpose': 'Synthetic unit-test fixture; not a real baseline.', **observed}

    @staticmethod
    def trace(run, state):
        width, height = run['viewport']['width'], run['viewport']['height']
        key = ' / '.join(map(str, [run['family'], state, width, height, 'main', 'body']))
        snapshot = {'viewport': run['viewport'], 'focus': ['document', '#referenceNextPlace'],
                    'panes': [{'key': 'document', 'fields': [], 'details': [], 'duplicates': []}],
                    'duplicateRootIds': []}
        return {'key': key, 'family': run['family'], 'state': state, 'width': width, 'height': height,
                'documentKind': 'main', 'scope': 'body', 'before': copy.deepcopy(snapshot),
                'after': copy.deepcopy(snapshot), 'error': None, 'duplicateIds': [], 'duplicateRoots': [],
                'baselineDifferences': [], 'persistence': {'before': None, 'after': None},
                'persistenceDifferences': []}

    def save_report(self):
        write_json(self.census / 'report.json', self.report)
        self.collector_log.write_text(''.join(json.dumps(row) + '\n' for row in self.report['results']))

    def save(self, run_id):
        entry = self.data[run_id]
        directory, traces, audit = entry['directory'], entry['traces'], entry['audit']
        trace_document = {'schema': 'geometry-inspector-characterization/1',
                          'sourceSHA256': V.digest((self.root / V.HELPER).read_bytes()),
                          'baseline': None, 'traces': traces}
        write_json(directory / 'inspector-characterization.json', trace_document)
        trace_raw = (directory / 'inspector-characterization.json').read_bytes()
        entry['row'].update(states=len(traces), trace_sha256=V.digest(trace_raw))
        write_json(directory / entry['report_name'], audit)
        lines = ['PASS INSPECTOR_IDS_UNIQUE_PER_PANE ' + trace['key'] +
                 ' {"duplicateIds":[],"duplicateRoots":[]}' for trace in traces]
        for assertion in audit[entry['field']]:
            if assertion.get('ok') is False:
                lines.append('FAIL ' + str(assertion.get('width', entry['run']['viewport']['width'])) + ' ' +
                             assertion['name'] + ' ' + json.dumps(assertion.get('detail', '')))
        raw = ('\n'.join(lines) + '\n').encode()
        (directory / 'browser.raw').write_bytes(raw)
        write_json(directory / 'runner.json', {'exit': entry['row']['exit'], 'raw_bytes': len(raw),
                                               'raw_sha256': V.digest(raw)})
        self.save_report()

    def verdict(self):
        return V.verify(self.root, self.census, self.coverage, 1, self.collector_log)

    def retry(self, run_ids):
        """Retain an independent synthetic collector original for selected runs."""
        directory = self.census.parent / 'explicit-retry'
        directory.mkdir()
        for name in ('runs.source.json', 'runner.source.py'):
            (directory / name).write_bytes((self.census / name).read_bytes())
        report = copy.deepcopy(self.report)
        report['results'] = [row for row in report['results'] if row['id'] in run_ids]
        write_json(directory / 'report.json', report)
        log = directory.parent / 'retry-collector.log'
        log.write_text(''.join(json.dumps(row) + '\n' for row in report['results']))
        for run_id in run_ids:
            shutil.copytree(self.census / run_id, directory / run_id)
        return directory, log


class PaneIdVerifierControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='inspector-pane-verifier-')
        self.addCleanup(self.temporary.cleanup)
        self.fixture = CensusFixture(Path(self.temporary.name))
        self.plain = self.fixture.runs[0]['id']
        self.placement = 'space_place-placement-1400'

    def reject(self, code):
        with self.assertRaisesRegex(V.CensusRejected, code):
            self.fixture.verdict()

    def test_known_focus_diagnostics_do_not_turn_original_audit_green(self):
        result = self.fixture.verdict()
        self.assertTrue(result['pane_id_census_passed'])
        self.assertFalse(result['complete_original_audit_passed'])
        self.assertEqual(result['collector_exit'], 1)
        self.assertEqual(set(result['audit_nonzero_runs']), V.FOCUS_RUNS)
        self.assertEqual(len(result['known_baseline_focus_diagnostics']), 2)

    def test_empty_census_is_rejected(self):
        self.fixture.report['results'] = []
        self.fixture.save_report()
        self.reject('PANE_IDS_RUN_COVERAGE')

    def test_missing_run_is_rejected(self):
        self.fixture.report['results'].pop()
        self.fixture.save_report()
        self.reject('PANE_IDS_RUN_COVERAGE')

    def test_missing_trace_file_is_rejected(self):
        (self.fixture.data[self.plain]['directory'] / 'inspector-characterization.json').unlink()
        self.reject('PANE_IDS_REQUIRED_FILE')

    def test_empty_trace_with_matching_hash_is_rejected(self):
        self.fixture.data[self.plain]['traces'] = []
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_EMPTY_TRACE')

    def test_missing_checkpoint_with_matching_raw_and_hash_is_rejected(self):
        self.fixture.data[self.plain]['traces'].pop()
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_FROZEN_COVERAGE')

    def test_missing_original_assertion_is_rejected(self):
        item = self.fixture.data[self.plain]
        item['audit'][item['field']] = []
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_FROZEN_COVERAGE')

    def test_second_failed_placement_assertion_cannot_hide_behind_focus(self):
        item = self.fixture.data[self.placement]
        item['audit']['results'][1]['ok'] = False
        self.fixture.save(self.placement)
        self.reject('PANE_IDS_UNEXPECTED_AUDIT_FAILURE')

    def test_another_run_cannot_borrow_the_focus_exception(self):
        item = self.fixture.data[self.plain]
        item['audit'][item['field']][0]['ok'] = False
        item['row']['exit'] = 1
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_UNEXPECTED_AUDIT_FAILURE')

    def test_same_pane_duplicate_rejected_even_when_aggregate_is_empty(self):
        self.fixture.data[self.plain]['traces'][0]['after']['panes'][0]['duplicates'] = [
            {'id': 'same', 'nodes': ['input:nth-child(1)', 'input:nth-child(2)']}]
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_DUPLICATE')

    def test_duplicate_pane_root_is_rejected(self):
        self.fixture.data[self.plain]['traces'][0]['before']['duplicateRootIds'] = [{'id': 'pane', 'count': 2}]
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_DUPLICATE_ROOT')

    def test_page_error_rejected_even_with_original_child_exit_zero(self):
        self.fixture.data[self.plain]['audit']['errors'].append({'message': 'unexpected page error'})
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_AUDIT_ERROR')

    def test_persistence_write_cannot_hide_by_erasing_difference_summary(self):
        self.fixture.data[self.plain]['traces'][0]['persistence']['after'] = {'undoLength': 2}
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_PERSISTENCE_WRITE')

    def test_relabeling_redraw_as_workflow_cannot_bypass_persistence_gate(self):
        trace = self.fixture.data[self.plain]['traces'][0]
        trace['operation'] = {'kind': 'workflow-transition'}
        trace['persistence']['after'] = {'undoLength': 2}
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_FROZEN_COVERAGE')

    def test_changed_active_element_semantics_is_rejected(self):
        self.fixture.data[self.placement]['audit']['results'][0]['detail']['id'] = 'otherButton'
        self.fixture.save(self.placement)
        self.reject('PANE_IDS_BASELINE_FOCUS_CHANGED')

    def test_changed_focus_key_is_rejected(self):
        self.fixture.data[self.placement]['traces'][1]['after']['focus'] = ['document', '#otherButton']
        self.fixture.save(self.placement)
        self.reject('PANE_IDS_BASELINE_FOCUS_CHANGED')

    def test_original_rectangle_retained_but_not_used_as_focus_semantics(self):
        self.fixture.data[self.placement]['audit']['results'][0]['detail']['rect']['width'] = 81
        self.fixture.save(self.placement)
        result = self.fixture.verdict()
        self.assertTrue(result['pane_id_census_passed'])
        current = next(row for row in result['known_baseline_focus_diagnostics'] if row['run'] == self.placement)
        self.assertEqual(current['assertion']['detail']['rect']['width'], 81)
        frozen = next(row for row in self.fixture.coverage['runs'] if row['id'] == self.placement)
        self.assertEqual(frozen['known_focus_diagnostic']['assertion']['detail']['rect']['width'], 80)

    def test_unknown_child_exit_is_rejected(self):
        self.fixture.data[self.plain]['row']['exit'] = 2
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_CHILD_EXIT')

    def test_unsuperseded_crash_exit_247_is_rejected(self):
        self.fixture.data[self.plain]['row']['exit'] = 247
        self.fixture.save(self.plain)
        self.reject('PANE_IDS_CHILD_EXIT')

    def test_explicit_retry_can_supersede_247_without_rewriting_originals(self):
        retry, retry_log = self.fixture.retry([self.plain])
        self.fixture.data[self.plain]['row']['exit'] = 247
        self.fixture.save(self.plain)
        original_report = (self.fixture.census / 'report.json').read_bytes()
        original_runner = (self.fixture.census / self.plain / 'runner.json').read_bytes()
        observed = V.inspect_census(self.fixture.root, self.fixture.census, 1,
                                    self.fixture.collector_log, [(retry, 0, retry_log)])
        self.assertEqual(observed['composition']['kind'], 'explicit-baseline-retries')
        old = next(row for row in observed['composition']['source_reports'][0]['runs'] if row['id'] == self.plain)
        self.assertEqual(old['exit'], 247)
        chosen = next(row for row in observed['runs'] if row['id'] == self.plain)
        self.assertEqual(chosen['audit_exit'], 0)
        self.assertEqual(chosen['origin']['report_sha256'], V.digest((retry / 'report.json').read_bytes()))
        self.assertEqual((self.fixture.census / 'report.json').read_bytes(), original_report)
        self.assertEqual((self.fixture.census / self.plain / 'runner.json').read_bytes(), original_runner)

    def test_retry_cannot_hide_an_unreplaced_crash(self):
        retry, retry_log = self.fixture.retry([self.fixture.runs[1]['id']])
        self.fixture.data[self.plain]['row']['exit'] = 247
        self.fixture.save(self.plain)
        with self.assertRaisesRegex(V.CensusRejected, 'PANE_IDS_CHILD_EXIT'):
            V.inspect_census(self.fixture.root, self.fixture.census, 1,
                             self.fixture.collector_log, [(retry, 0, retry_log)])

    def test_focus_assertion_cannot_silently_change_from_the_frozen_behavior(self):
        item = self.fixture.data[self.placement]
        item['audit']['results'][0]['ok'] = True
        item['row']['exit'] = 0
        self.fixture.save(self.placement)
        self.reject('PANE_IDS_BASELINE_FOCUS_CHANGED')

    def test_unreported_raw_failure_cannot_be_ignored(self):
        directory = self.fixture.data[self.plain]['directory']
        raw = (directory / 'browser.raw').read_bytes() + b'FAIL UNREPORTED_OTHER_FAILURE\n'
        (directory / 'browser.raw').write_bytes(raw)
        runner = json.loads((directory / 'runner.json').read_bytes())
        runner.update(raw_bytes=len(raw), raw_sha256=V.digest(raw))
        write_json(directory / 'runner.json', runner)
        self.reject('PANE_IDS_UNEXPECTED_RAW_FAILURE')

    def test_collector_exit_must_remain_the_original_failure(self):
        with self.assertRaisesRegex(V.CensusRejected, 'PANE_IDS_COLLECTOR_EXIT_MISMATCH'):
            V.verify(self.fixture.root, self.fixture.census, self.fixture.coverage, 0, self.fixture.collector_log)

    def test_collector_traceback_after_all_54_runs_is_rejected(self):
        with self.fixture.collector_log.open('a') as log:
            log.write('Traceback (most recent call last):\nRuntimeError: failure after report\n')
        self.reject('PANE_IDS_COLLECTOR_LOG')

    def test_comparison_failure_cannot_borrow_the_known_collector_exit_one(self):
        self.fixture.data[self.plain]['row']['comparison_exit'] = 1
        self.fixture.save_report()
        self.reject('PANE_IDS_COMPARISON_RUN')

    def test_missing_collector_log_row_is_rejected(self):
        rows = self.fixture.collector_log.read_text().splitlines()
        self.fixture.collector_log.write_text('\n'.join(rows[:-1]) + '\n')
        self.reject('PANE_IDS_COLLECTOR_LOG')

    def test_retry_collector_traceback_cannot_be_hidden_by_successful_child(self):
        retry, retry_log = self.fixture.retry([self.plain])
        with retry_log.open('a') as log:
            log.write('Traceback after the successful retry child\n')
        with self.assertRaisesRegex(V.CensusRejected, 'PANE_IDS_COLLECTOR_LOG'):
            V.inspect_census(self.fixture.root, self.fixture.census, 1,
                             self.fixture.collector_log, [(retry, 0, retry_log)])


if __name__ == '__main__':
    unittest.main(verbosity=2)
