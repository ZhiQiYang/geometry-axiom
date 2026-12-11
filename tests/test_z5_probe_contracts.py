"""Z5 裁判負控制：真 bridge 只提供觀測，不把觀測竄改稱作產品突變。"""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests._bridge import find_bridge
from tests.property_geometry import scenarios
from tests.property_geometry.driver import Bridge, CheckFailure


class ProbeContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()

    def case(self):
        case = scenarios.generate_case(49205)
        case['events'] = [{'kind': 'reject', 'value': 1}]
        return case

    def run_control(self, mode):
        case = self.case()
        p = case['parameters']
        target = 'line spec xpos ' + str(p['x'] + p['width'] - 1)

        class ObservedBridge(Bridge):
            armed = False

            def command(self, command):
                reply = super().command(command)
                if command == target:
                    if not isinstance(reply.get('preview'), dict) or reply['preview'].get('valid') is not False:
                        raise RuntimeError('Z5_PROBE_FIXTURE_REQUIRES_INVALID_PREVIEW')
                    self.armed = True
                    if mode in ('false-valid', 'preview-write'):
                        reply = deepcopy(reply)
                        reply['preview']['valid'] = True
                elif command.startswith('line confirm '):
                    self.armed = False
                return reply

            def snapshot(self):
                result = super().snapshot()
                if self.armed and mode == 'preview-write':
                    result = deepcopy(result)
                    result['dump']['revision'] += 1
                return result

        with tempfile.TemporaryDirectory(prefix='z5-probe-control-') as directory:
            with patch.object(scenarios, 'Bridge', ObservedBridge):
                return scenarios.evaluate_case(self.binary, case, Path(directory), seconds=12)

    def test_invalid_preview_cannot_be_laundered_by_confirm_refusal(self):
        with self.assertRaisesRegex(CheckFailure, 'Z5_INVALID_PREVIEW_OFFERED',
                msg='Z5_PROBE_CHECKER_CATCHES_FALSE_VALID_PREVIEW'):
            self.run_control('false-valid')

    def test_preview_zero_write_is_observed_before_confirm(self):
        with self.assertRaisesRegex(AssertionError, 'Z5_I8',
                msg='Z5_PROBE_CHECKER_CATCHES_PREVIEW_WRITE'):
            self.run_control('preview-write')

    def test_report_preserves_each_input_oracle_and_complete_observed_errors(self):
        with tempfile.TemporaryDirectory(prefix='z5-probe-report-') as directory:
            result = scenarios.evaluate_case(self.binary, self.case(), Path(directory), seconds=12)
        rows = result.get('illegal_probes')
        self.assertIsInstance(rows, list, 'Z5_PROBE_REPORT_PRESENT')
        self.assertEqual(21, len(rows), 'Z5_PROBE_REPORT_COMPLETE')
        self.assertEqual(21, len({row['probe_id'] for row in rows}), 'Z5_PROBE_IDS_UNIQUE')
        for row in rows:
            with self.subTest(probe=row['probe_id']):
                self.assertTrue(row['input_oracle'], 'Z5_PROBE_INDEPENDENT_INPUT_ORACLE')
                self.assertTrue(row['expected_violations'], 'Z5_PROBE_KNOWN_VIOLATIONS')
                self.assertIn('first_error', row, 'Z5_PROBE_FIRST_ERROR_RECORDED')
                self.assertIsInstance(row['observed_violations'], list,
                                      'Z5_PROBE_ALL_OBSERVED_VIOLATIONS')
                self.assertFalse(row['independent_guard_kill'], 'Z5_PROBE_REFUSAL_IS_NOT_GUARD_KILL')
        self.assertEqual(['D1'], rows[-1]['expected_violations'], 'Z5_D1_IS_NOT_I33_CAPACITY')
        self.assertEqual('dependency-delete', rows[8]['classification'],
                         'Z5_DELETE_DEPENDENCY_IS_NOT_FORWARD_REFERENCE')


if __name__ == '__main__':
    unittest.main()
