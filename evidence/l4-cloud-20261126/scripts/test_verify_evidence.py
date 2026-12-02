"""PR #464 verifier regression tests; archived browser receipts are copied, never edited.

These tests run the verifier CLI against deliberate corruptions of the committed
historical evidence. They do not run Chromium or turn the four historical UI
failures into passes.
"""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HISTORY = HERE.parent / 'main-b3c4b981'
VERIFY = HERE / 'verify_evidence.py'
R16 = 'r16/walk_r16_height.result.json'
ORACLE = 'r03/oracle-compare.json'
CASE = 'corner-max-min'
P1 = f'r03/walk_r03b.{CASE}.phase1.result.json'
P2 = f'r03/walk_r03b.{CASE}.phase2.result.json'


class EvidenceVerifierTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='j4-464-contract-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'evidence'
        shutil.copytree(HISTORY, self.root)

    def load(self, path):
        return json.loads((self.root / path).read_bytes())

    def write(self, path, value):
        (self.root / path).write_text(json.dumps(value, ensure_ascii=False) + '\n', encoding='utf-8')

    def run_verify(self):
        process = subprocess.run([sys.executable, '-I', str(VERIFY), str(self.root)],
                                 text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertNotIn('Traceback (most recent call last)', process.stdout, 'L4_VERIFY_STRUCTURED_FAILURE')
        return process

    def reject(self, marker):
        process = self.run_verify()
        self.assertEqual(process.returncode, 1, marker + '\n' + process.stdout)
        self.assertIn('FAIL ' + marker, process.stdout, marker + '\n' + process.stdout)

    def change_r16(self, change):
        data = self.load(R16)
        change(data)
        self.write(R16, data)

    def change_oracle(self, change):
        data = self.load(ORACLE)
        change(data)
        self.write(ORACLE, data)

    def test_historical_complete_keeps_four_control_failures(self):
        process = self.run_verify()
        self.assertEqual(process.returncode, 2, 'L4_HISTORY_FAILURES_PRESERVED\n' + process.stdout)
        summary = json.loads(process.stdout.splitlines()[-1])
        self.assertEqual(summary['integrityFail'], 0, 'L4_HISTORY_INTEGRITY')
        self.assertEqual(summary['checkFail'], 4, 'L4_HISTORY_FOUR_FAILURES')
        codes = [line.split(': ', 1)[1] for line in process.stdout.splitlines() if line.startswith('CHECK-FAIL')]
        self.assertEqual(sorted(codes), sorted(f'R16_CONTROLS_CENTER_full-grid_{state}_{width}'
                                             for width in (390, 320) for state in ('normal', 'teaching-open')),
                         'L4_HISTORY_EXACT_FAILURES')

    def test_single_width_cannot_claim_complete(self):
        def change(data):
            data['sizes'] = data['sizes'][:1]
            data['checks'] = [c for c in data['checks'] if c['code'].endswith('_1400')]
            data['passed'] = f'{sum(c["pass"] for c in data["checks"])}/{len(data["checks"])}'
        self.change_r16(change)
        self.reject('L4_R16_SIZES')

    def test_duplicate_width_cannot_replace_a_missing_width(self):
        self.change_r16(lambda d: d['sizes'].__setitem__(2, copy.deepcopy(d['sizes'][1])))
        self.reject('L4_R16_SIZES')

    def test_wrong_height_rejected(self):
        self.change_r16(lambda d: d['sizes'][1]['requested'].__setitem__('height', 900))
        self.reject('L4_R16_SIZES')

    def test_missing_workspace_rejected(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'].pop())
        self.reject('L4_R16_WORKSPACES')

    def test_missing_teaching_state_rejected(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['rows'].pop(0))
        self.reject('L4_R16_STATES')

    def test_duplicate_state_rejected(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['rows'].__setitem__(0, copy.deepcopy(d['sizes'][0]['workspaces'][0]['rows'][1])))
        self.reject('L4_R16_STATES')

    def test_wrong_recorded_viewport_rejected(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['rows'][0]['viewport'].__setitem__('innerWidth', 390))
        self.reject('L4_R16_ROW_IDENTITY')

    def test_missing_check_rejected_even_with_updated_passed(self):
        def change(data):
            data['checks'].pop(0)
            data['passed'] = f'{sum(c["pass"] for c in data["checks"])}/{len(data["checks"])}'
        self.change_r16(change)
        self.reject('L4_CHECK_COVERAGE')

    def test_duplicate_check_cannot_replace_a_missing_check(self):
        self.change_r16(lambda d: d['checks'].__setitem__(0, copy.deepcopy(d['checks'][1])))
        self.reject('L4_CHECK_COVERAGE')

    def test_diagnostic_result_cannot_claim_complete(self):
        self.change_r16(lambda d: d.__setitem__('mode', 'diagnostic'))
        self.reject('L4_R16_MODE')

    def test_missing_probe_rejected(self):
        (self.root / f'r03/runtime-probe.{CASE}.phase2.json').unlink()
        self.reject('L4_PROBE_COVERAGE')

    def test_extra_probe_rejected(self):
        shutil.copyfile(self.root / 'r16/runtime-probe.json', self.root / 'r16/runtime-probe.stray.json')
        self.reject('L4_PROBE_COVERAGE')

    def test_empty_version_rejected(self):
        for path in self.root.glob('*/runtime-probe*.json'):
            data = json.loads(path.read_bytes())
            data['version'] = ''
            path.write_text(json.dumps(data), encoding='utf-8')
        self.reject('L4_RUNTIME_IDENTITY')

    def test_result_runtime_bound_to_probe(self):
        data = self.load(f'r03/runtime-probe.{CASE}.phase1.json')
        data['session'] = '0' * 32
        self.write(f'r03/runtime-probe.{CASE}.phase1.json', data)
        self.reject('L4_RUNTIME_BINDING')

    def test_r16_after_probe_same_session(self):
        data = self.load('r16/runtime-probe.after.json')
        data['session'] = '0' * 32
        self.write('r16/runtime-probe.after.json', data)
        self.reject('L4_RUNTIME_BINDING')

    def test_changed_input_with_old_oracle_rejected(self):
        data = self.load(P1)
        data['audit_note'] = 'changed input bytes without rerunning the oracle'
        self.write(P1, data)
        self.reject('L4_ORACLE_INPUT_HASH')

    def test_oracle_input_cannot_point_to_another_case(self):
        other = 'walk_r03b.along-u.phase1.result.json'
        self.change_oracle(lambda d: d['items'][CASE].__setitem__('input', {
            'file': other, 'sha256': hashlib.sha256((self.root / 'r03' / other).read_bytes()).hexdigest()}))
        self.reject('L4_ORACLE_INPUT_PATH')

    def test_oracle_input_bytes_if_present_are_verified(self):
        self.change_oracle(lambda d: d['items'][CASE]['input'].__setitem__('bytes', 1))
        self.reject('L4_ORACLE_INPUT_BYTES')

    def test_oracle_per_case_ok_cannot_be_hidden_by_top_level_ok(self):
        self.change_oracle(lambda d: d['items'][CASE].__setitem__('ok', False))
        self.reject('L4_ORACLE_RESULT')

    def test_oracle_member_count_rejected(self):
        self.change_oracle(lambda d: d['items'][CASE].__setitem__('oracleMembers', 999))
        self.reject('L4_ORACLE_RESULT')

    def test_oracle_outline_bound_to_input(self):
        self.change_oracle(lambda d: d['items'][CASE]['outline'][0].__setitem__(0, 999))
        self.reject('L4_ORACLE_RESULT')

    def test_oracle_layout_bound_to_recipe(self):
        self.change_oracle(lambda d: d['items'][CASE]['layout'].__setitem__('A', 'y'))
        self.reject('L4_ORACLE_RESULT')

    def test_oracle_conflict_cannot_be_hidden_by_ok(self):
        self.change_oracle(lambda d: d['items'][CASE].__setitem__('oracleConflicts', ['deliberate conflict']))
        self.reject('L4_ORACLE_RESULT')

    def test_frozen_golden_result_required(self):
        self.change_oracle(lambda d: d['items']['along-u']['frozenGolden'].__setitem__('equalAfterShift', False))
        self.reject('L4_ORACLE_RESULT')

    def test_missing_case_rejected(self):
        self.change_oracle(lambda d: d['items'].pop(CASE))
        self.reject('L4_ORACLE_CASES')

    def test_phase_identity_bound_to_expected_filename(self):
        data = self.load(P1)
        data['phase'] = '2'
        self.write(P1, data)
        self.reject('L4_RESULT_IDENTITY')

    def test_malformed_json_has_structured_failure(self):
        (self.root / P1).write_text('{broken', encoding='utf-8')
        self.reject('L4_JSON_READ')

    def test_missing_phase_one_does_not_crash_phase_two_check(self):
        (self.root / P1).unlink()
        self.reject('L4_JSON_READ')

    def test_duplicate_json_key_rejected(self):
        path = self.root / ORACLE
        text = path.read_text(encoding='utf-8')
        path.write_text(text.replace('{', '{"ok":false,', 1), encoding='utf-8')
        self.reject('L4_JSON_READ')

    def test_screenshot_tamper_is_still_rejected(self):
        image = next((self.root / 'r16/screens').glob('*.jpg'))
        image.write_bytes(image.read_bytes() + b'changed')
        self.reject('L4_SCREENSHOT_HASH')

    def test_saved_project_tamper_is_still_rejected(self):
        project = self.root / f'r03/{CASE}.gcanvas'
        project.write_bytes(project.read_bytes() + b'changed')
        self.reject('L4_SAVED_BYTES')


    def test_false_control_flags_cannot_erase_four_observed_failures(self):
        def change(data):
            for check in data['checks']:
                check['pass'] = True
            data['passed'] = '174/174'
        self.change_r16(change)
        self.reject('L4_R16_CONTROL_OBSERVATION')

    def test_clearing_bad_summary_does_not_erase_observed_controls(self):
        def change(data):
            for check in data['checks']:
                if check['code'].startswith('R16_CONTROLS_CENTER_'):
                    check['pass'] = True
                    check['bad'] = []
            data['passed'] = '174/174'
        self.change_r16(change)
        self.reject('L4_R16_CONTROL_OBSERVATION')

    def test_control_center_flag_must_match_recorded_point(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['controls'][0]['points'][0].__setitem__('hit', False))
        self.reject('L4_R16_CONTROL_OBSERVATION')

    def test_control_summary_count_must_match_recorded_controls(self):
        def change(data):
            check = next(c for c in data['checks'] if c['code'] == 'R16_CONTROLS_CENTER_main_normal_1400')
            check['n'] -= 1
        self.change_r16(change)
        self.reject('L4_R16_CONTROL_OBSERVATION')

    def test_duplicate_control_cannot_replace_a_missing_control(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['controls'].__setitem__(0, copy.deepcopy(d['sizes'][0]['workspaces'][0]['controls'][1])))
        self.reject('L4_R16_CONTROL_OBSERVATION')

    def test_height_pass_cannot_hide_short_recorded_canvas(self):
        def change(data):
            row = data['sizes'][0]['workspaces'][0]['rows'][0]
            row['usableHeight'] = row['clipped']['height'] = 10
            row['clipped']['bottom'] = row['clipped']['top'] + 10
            check = next(c for c in data['checks'] if c['code'] == 'R16_HEIGHT_main_teaching-open_1400')
            check['usable'] = 10
        self.change_r16(change)
        self.reject('L4_R16_HEIGHT_OBSERVATION')

    def test_height_minimum_cannot_be_lowered_in_both_records(self):
        def change(data):
            data['sizes'][0]['workspaces'][0]['rows'][0]['minimum'] = 1
            check = next(c for c in data['checks'] if c['code'] == 'R16_HEIGHT_main_teaching-open_1400')
            check['minimum'] = 1
        self.change_r16(change)
        self.reject('L4_R16_HEIGHT_OBSERVATION')

    def test_height_aliases_must_agree(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['rows'][0].__setitem__('usableHeight', 1))
        self.reject('L4_R16_HEIGHT_OBSERVATION')

    def test_clipped_bottom_must_match_recorded_height(self):
        def change(data):
            clipped = data['sizes'][0]['workspaces'][0]['rows'][0]['clipped']
            clipped['bottom'] = clipped['top'] + 1
        self.change_r16(change)
        self.reject('L4_R16_RECTANGLE_OBSERVATION')

    def test_clipped_right_must_match_recorded_width(self):
        def change(data):
            clipped = data['sizes'][0]['workspaces'][0]['rows'][0]['clipped']
            clipped['right'] = clipped['left'] + 1
        self.change_r16(change)
        self.reject('L4_R16_RECTANGLE_OBSERVATION')

    def test_unobscured_pass_cannot_hide_recorded_obstruction(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['rows'][0]['obstructions'].append({'id': 'test-cover', 'className': 'cover', 'overlap': {'width': 1, 'height': 1}}))
        self.reject('L4_R16_UNOBSCURED_OBSERVATION')

    def test_unobscured_pass_cannot_hide_recorded_sample_miss(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['rows'][0]['sampleMisses'].append({'x': 1, 'y': 1, 'hit': False}))
        self.reject('L4_R16_UNOBSCURED_OBSERVATION')

    def test_no_overflow_pass_cannot_hide_recorded_overflow(self):
        self.change_r16(lambda d: d['sizes'][0]['workspaces'][0]['rows'][0].__setitem__('pageOverflow', True))
        self.reject('L4_R16_OVERFLOW_OBSERVATION')

    def test_viewport_check_must_match_recorded_row(self):
        def change(data):
            check = next(c for c in data['checks'] if c['code'] == 'R16_VIEWPORT_main_teaching-open_1400')
            check['innerWidth'] = 390
        self.change_r16(change)
        self.reject('L4_R16_VIEWPORT_OBSERVATION')

    def test_new_complete_receipt_requires_node_and_sample_observations(self):
        self.change_r16(lambda d: d.__setitem__('mode', 'complete'))
        self.reject('L4_R16_OBSERVATION_SCHEMA')

    def test_complete_observation_schema_preserves_historical_failures(self):
        def change(data):
            data['mode'] = 'complete'
            for size in data['sizes']:
                for workspace in size['workspaces']:
                    for row in workspace['rows']:
                        row.update(exists=True, visible=True, sampleCount=25)
        self.change_r16(change)
        process = self.run_verify()
        self.assertEqual(process.returncode, 2, 'L4_COMPLETE_OBSERVATIONS_KEEP_FAILURES\n' + process.stdout)
        self.assertEqual(json.loads(process.stdout.splitlines()[-1])['integrityFail'], 0, 'L4_COMPLETE_OBSERVATIONS_VALID')

    def test_consistent_short_canvas_remains_product_failure(self):
        def change(data):
            row = data['sizes'][0]['workspaces'][0]['rows'][0]
            row['usableHeight'] = row['clipped']['height'] = 10
            row['clipped']['bottom'] = row['clipped']['top'] + 10
            check = next(c for c in data['checks'] if c['code'] == 'R16_HEIGHT_main_teaching-open_1400')
            check.update(usable=10, **{'pass': False})
            data['passed'] = '169/174'
        self.change_r16(change)
        process = self.run_verify()
        self.assertEqual(process.returncode, 2, 'L4_OBSERVED_PRODUCT_FAILURE_PRESERVED\n' + process.stdout)
        summary = json.loads(process.stdout.splitlines()[-1])
        self.assertEqual((summary['integrityFail'], summary['checkFail']), (0, 5), 'L4_OBSERVED_PRODUCT_FAILURE_COUNTS')


if __name__ == '__main__':
    unittest.main(verbosity=2)
