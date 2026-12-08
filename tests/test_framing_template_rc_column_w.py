"""X5 first column W policy: true compiled output versus unchanged G oracle."""
from copy import deepcopy
import hashlib
from pathlib import Path
import re
import tempfile
import unittest

from diagnostics.r03_rc_column_w import (
    ROOT, HEADER, POLICY, assert_same, compile_probe, evaluate, frozen_cases,
    oriented, probe,
)


class RcColumnPureW(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='x5-column-w-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.binary = compile_probe(cls.temp.name)

    def case(self):
        return frozen_cases()['column_independent']

    def accepted(self, case=None):
        case = case or self.case(); actual = probe(self.binary, case)
        self.assertTrue(actual['ok'], 'X5_W_COMPLETE_COLUMN_AVAILABLE: ' + repr(actual))
        assert_same(actual, evaluate(case), case)
        return actual

    def test_literal_74_rows_and_immutable_policy(self):
        result = self.accepted()
        self.assertEqual(74, len(result['members']), 'X5_W_G_LITERAL_74_MEMBERS')
        self.assertEqual([363,730,1097,1464,2198,2565,2932,3117], result['marks'], 'X5_W_G_LITERAL_FIXED_JIG')
        self.assertEqual(2, sum(m['kind'] == 5 for m in result['members']), 'X5_W_TWO_FULL_COLUMN_SIDES')
        self.assertEqual(2, sum(m['kind'] == 6 for m in result['members']), 'X5_W_TWO_COLUMN_CAPS')
        text = (ROOT/HEADER).read_text()
        descriptor = re.search(r'^#define WOOD_FLAT_RC_COLUMN_POLICY_DESCRIPTOR "([^"]+)"$', text, re.M).group(1)
        self.assertEqual(POLICY, hashlib.sha256(descriptor.encode('ascii')).hexdigest(), 'X5_W_POLICY_DESCRIPTOR_PIN')

    def test_orientation_corners_and_translation_compare_every_accepted_row(self):
        accepted = set(); refused = []
        for axis in ('x', 'y'):
            for a_start in ('min', 'max'):
                for b_start in ('min', 'max'):
                    case = oriented(self.case(), axis, a_start, b_start, (-4000, 5000))
                    actual = probe(self.binary, case)
                    with self.subTest(axis=axis, a_start=a_start, b_start=b_start):
                        if actual['ok']:
                            assert_same(actual, evaluate(case), case); accepted.add((axis,a_start,b_start))
                        else:
                            refused.append(actual['reason'])
                            self.assertIn(actual['code'], ('UNSUPPORTED_SCOPE','POLICY_RULE_CONFLICT'))
        self.assertTrue({'x','y'} <= {a[0] for a in accepted}, 'X5_W_BOTH_LENGTH_AXES_EXERCISED')
        self.assertGreaterEqual(len(accepted), 4, 'X5_W_NOT_ONE_FIXTURE_POLICY')

    def test_main_crossing_is_explicit_refusal_even_when_original_g_can_terminate(self):
        case = frozen_cases()['column_crosses_main']; result = probe(self.binary, case)
        self.assertEqual('geometry_ok', evaluate(case)['status'], 'X5_G_ORIGINAL_MAIN_TERMINATION_CHARACTERIZED')
        self.assertFalse(result['ok'], 'X5_W_MAIN_MUST_REMAIN_UNCUT')
        self.assertIn('X5_RC_COLUMN_CROSSES_MAIN', result['reason'], 'X5_W_MAIN_REFUSAL_REASON')

    def test_cap_collision_does_not_move_fixed_marks(self):
        case = self.case(); case['obstacles'][0]['rect'][3] = 1090
        result = probe(self.binary, case)
        self.assertFalse(result['ok'], 'X5_W_CAP_CANNOT_MOVE_JIG')
        self.assertIn('X5_RC_COLUMN_CAP_COLLISION', result['reason'], 'X5_W_CAP_REFUSAL_REASON')

    def test_min_piece_boundary_27_and_one_mm_refusal(self):
        case = self.case(); case['obstacles'][0]['rect'][0] = 984
        self.accepted(case)
        case['obstacles'][0]['rect'][0] = 983
        result = probe(self.binary, case)
        self.assertFalse(result['ok'], 'X5_W_SIDE_26_REFUSED')
        self.assertIn('X5_RC_COLUMN_SIDE_GAP', result['reason'])
        case = self.case(); case['obstacles'][0]['rect'][2] = 1227
        self.accepted(case)
        case['obstacles'][0]['rect'][2] = 1226
        result = probe(self.binary, case)
        self.assertFalse(result['ok'], 'X5_W_CAP_26_REFUSED')
        self.assertIn('X5_RC_COLUMN_MIN_PIECE', result['reason'])

    def test_scope_and_integer_limits_refuse_without_partial_acceptance(self):
        cases = []
        case = self.case(); case['params']['w'] = 26; cases.append((case,'X5_RC_COLUMN_WIDTH'))
        case = self.case(); case['params']['w'] = 33; cases.append((case,'X5_RC_COLUMN_WIDTH'))
        case = self.case(); case['obstacles'][0]['rect'][0] = 0; cases.append((case,'X5_RC_COLUMN_INTERIOR'))
        case = self.case(); case['obstacles'][0]['rect'][0] = -100000001; cases.append((case,'X5_RC_COLUMN_D1'))
        case = self.case(); case['obstacles'][0]['rect'][2] = case['obstacles'][0]['rect'][0]; cases.append((case,'X5_RC_COLUMN_RECT'))
        for case, reason in cases:
            with self.subTest(reason=reason):
                result = probe(self.binary, case)
                self.assertFalse(result['ok'], 'X5_W_SCOPE_ZERO_ACCEPT')
                self.assertIn(reason, result['reason'])


if __name__ == '__main__':
    unittest.main()
