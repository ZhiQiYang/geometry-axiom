"""X5 column W policy under R⟨FT2⟩ W-C1～W-C8: compiled output, with the
unchanged G oracle compared only where the clause and G agree (12-10 option 1
lists where they differ; W-C8: the old golden keeps its meaning)."""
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
                            self.assertIn(actual['code'], ('MAIN_COLUMN_CONFLICT','COLUMN_EDGE_NO_ROOM','UNSUPPORTED_SCOPE','POLICY_RULE_CONFLICT'))
        self.assertTrue({'x','y'} <= {a[0] for a in accepted}, 'X5_W_BOTH_LENGTH_AXES_EXERCISED')
        self.assertGreaterEqual(len(accepted), 4, 'X5_W_NOT_ONE_FIXTURE_POLICY')

    def test_main_crossing_is_main_column_conflict_never_split(self):
        """W-C4: G may terminate the main at the column face; R⟨FT2⟩ refuses it."""
        case = frozen_cases()['column_crosses_main']; result = probe(self.binary, case)
        self.assertEqual('geometry_ok', evaluate(case)['status'], 'X5_G_ORIGINAL_MAIN_TERMINATION_CHARACTERIZED')
        self.assertFalse(result['ok'], 'X5_W_MAIN_MUST_REMAIN_UNCUT')
        self.assertEqual(('MAIN_COLUMN_CONFLICT', 'RC_COLUMN'), (result['code'], result['detail']), 'X5_W_C4_CODE_DETAIL')
        self.assertEqual(1, result['issues'][0]['what'], 'X5_W_C4_MAIN_ISSUE')

    def test_main_grazing_edge_member_is_main_column_conflict(self):
        """12-10 #2: centre line outside the column, width band in the edge band."""
        case = self.case(); case['obstacles'][0]['rect'][0] = 950
        result = probe(self.binary, case)
        self.assertEqual(('MAIN_COLUMN_CONFLICT', 'COLUMN_EDGE_MEMBER'), (result['code'], result['detail']), 'X5_W_C4_EDGE_MEMBER')

    def test_cap_over_mark_row_supplies_it_without_moving_marks(self):
        """W-C5: a perpendicular edge over a mark row supplies it (not re-placed);
        marks keep the fixed jig; G agrees row for row."""
        case = self.case(); case['obstacles'][0]['rect'][3] = 1090
        result = self.accepted(case)
        self.assertEqual(1, result['supplied'], 'X5_W_C5_SUPPLIED_NOT_REPLACED')
        self.assertEqual([363,730,1097,1464,2198,2565,2932,3117], result['marks'], 'X5_W_CAP_CANNOT_MOVE_JIG')

    def test_narrow_strip_gets_no_sliver_and_short_side_is_scope(self):
        """2026-10-18 lock, narrow strip: no secondary (W leaves R43 to the full
        validation); W-C6: an edge shorter than min_piece is UNSUPPORTED_SCOPE +
        COLUMN_SHORT_SIDE, equal length accepted."""
        case = self.case(); case['obstacles'][0]['rect'][0] = 984
        self.accepted(case)
        case['obstacles'][0]['rect'][0] = 983
        result = self.accepted(case)
        self.assertEqual(65, len(result['members']), 'X5_W_26_STRIP_NO_SLIVER_SECONDARY')
        case = self.case(); case['obstacles'][0]['rect'][2] = 1227
        self.accepted(case)
        case['obstacles'][0]['rect'][2] = 1226
        result = probe(self.binary, case)
        self.assertFalse(result['ok'], 'X5_W_CAP_26_REFUSED')
        self.assertEqual(('UNSUPPORTED_SCOPE', 'COLUMN_SHORT_SIDE'), (result['code'], result['detail']))
        self.assertEqual(2, len(result['issues']), 'X5_W_BOTH_SHORT_EDGES_LISTED')

    def test_wall_proximity_no_room_and_tangent(self):
        """W-C6: band overlap with the wall member -> COLUMN_EDGE_NO_ROOM, never
        re-read as wall-touching; tangency (g=0) is not a collision."""
        for index, value, code in ((0, 40, 'COLUMN_EDGE_NO_ROOM'), (0, 54, None), (1, 40, 'COLUMN_EDGE_NO_ROOM'), (1, 54, None)):
            with self.subTest(index=index, value=value):
                case = self.case(); r = case['obstacles'][0]['rect']; size = r[index+2]-r[index]
                r[index] = value; r[index+2] = value+size
                result = probe(self.binary, case)
                if code:
                    self.assertEqual((code, code), (result['code'], result['detail']), 'X5_W_C6_NO_ROOM')
                    issue = result['issues'][0]
                    self.assertEqual((27, 13), (issue['need'], issue['have']), 'X5_W_NEED_AND_AVAILABLE')
                else:
                    self.assertTrue(result['ok'], 'X5_W_TANGENT_ZERO_AREA_OK: ' + repr(result['reason']))

    def test_multi_column_domain(self):
        """W-C1 para 4 + 12-10 #11: disjoint columns each get four edges; aligned
        or offset edge overlap -> COLUMN_EDGE_NO_ROOM; touching -> COMPOSITE."""
        base = self.case(); first = base['obstacles'][0]
        def two(rect):
            case = deepcopy(base); case['obstacles'].append({**deepcopy(first), 'id': 'column-2', 'rect': rect})
            return probe(self.binary, case)
        result = two([2300, 2000, 2600, 2300])
        self.assertTrue(result['ok'], 'X5_W_TWO_DISJOINT: ' + repr(result['reason']))
        self.assertEqual(4, sum(m['kind'] == 5 for m in result['members']), 'X5_W_FOUR_PARALLEL_EDGES')
        self.assertEqual(4, sum(m['kind'] == 6 for m in result['members']), 'X5_W_FOUR_PERPENDICULAR_EDGES')
        kinds = [m['kind'] for m in result['members']]
        self.assertEqual(kinds.index(1), max(i for i, k in enumerate(kinds) if k in (0, 2, 5, 6)) + 1, 'X5_W_C3_EDGES_BEFORE_MAINS')
        self.assertEqual([5, 5, 5, 5, 6, 6, 6, 6], [k for k in kinds if k in (5, 6)], 'X5_W_C3_PARALLEL_BEFORE_PERPENDICULAR')
        aligned = two([1200, 2000, 1650, 2450])
        self.assertEqual(('COLUMN_EDGE_NO_ROOM', 'COLUMN_EDGE_NO_ROOM'), (aligned['code'], aligned['detail']), 'X5_W_ALIGNED')
        offset = two([1400, 2000, 1850, 2450])
        self.assertEqual('COLUMN_EDGE_NO_ROOM', offset['code'], 'X5_W_OFFSET')
        self.assertIn(3, {i['otherKind'] for i in offset['issues']}, 'X5_W_OFFSET_THROUGH_OTHER_RC')
        touching = two([1650, 600, 1850, 1050])
        self.assertEqual(('UNSUPPORTED_SCOPE', 'COMPOSITE_RC_BOUNDARY'), (touching['code'], touching['detail']), 'X5_W_TOUCHING')

    def test_zero_columns_is_the_fixed_jig(self):
        case = self.case(); case['obstacles'] = []
        result = probe(self.binary, case)
        self.assertTrue(result['ok'], 'X5_W_ZERO_COLUMNS')
        self.assertFalse(any(m['kind'] in (5, 6) for m in result['members']))

    def test_scope_and_integer_limits_refuse_without_partial_acceptance(self):
        cases = []
        case = self.case(); case['params']['w'] = 26; cases.append((case,'X5_RC_COLUMN_WIDTH'))
        case = self.case(); case['params']['w'] = 33; cases.append((case,'X5_RC_COLUMN_WIDTH'))
        case = self.case(); case['obstacles'][0]['rect'][0] = 0; cases.append((case,'W-C1'))
        case = self.case(); case['obstacles'][0]['rect'][0] = -100000001; cases.append((case,'X5_RC_COLUMN_D1'))
        case = self.case(); case['obstacles'][0]['rect'][2] = case['obstacles'][0]['rect'][0]; cases.append((case,'X5_RC_COLUMN_RECT'))
        for case, reason in cases:
            with self.subTest(reason=reason):
                result = probe(self.binary, case)
                self.assertFalse(result['ok'], 'X5_W_SCOPE_ZERO_ACCEPT')
                self.assertEqual('UNSUPPORTED_SCOPE', result['code'])
                self.assertIn(reason, result['reason'])

    def test_timber_only_column_span_is_checked_against_gap_limit(self):
        """B1 / W-C5 para 2 / W-C3 para 2 / W-C5 para 1: a column only in the
        timber layer leaves the panel continuous beneath it. That board run has
        no timber, so the fixed jig's M−w limit applies to it; the bare RC
        underside is not timber. Equal to the limit is accepted, limit+1 refused
        with the GAP item naming the column (POLICY_RULE_CONFLICT, no new code)."""
        def timber_only(depth):
            case = self.case(); column = case['obstacles'][0]
            column['rect'] = [1200, 600, 1650, 600 + depth]; column['bottom_z'] = case['ceiling_z'] + case['params']['t']
            return probe(self.binary, case)
        limit = self.case()['params']['M'] - self.case()['params']['w']
        self.assertEqual(340, limit, 'X5_W_B1_LIMIT_IS_M_MINUS_W')
        equal = timber_only(limit)
        self.assertTrue(equal['ok'], 'X5_W_B1_TIMBER_ONLY_GAP_EQUAL_LIMIT_ACCEPTED: ' + repr(equal['reason']))
        self.assertEqual(4, sum(m['kind'] in (5, 6) for m in equal['members']), 'X5_W_B1_FOUR_EDGES')
        for depth in (limit + 1, 450, 1700):
            with self.subTest(depth=depth):
                result = timber_only(depth)
                self.assertFalse(result['ok'], 'X5_W_B1_TIMBER_ONLY_GAP_OVER_LIMIT_REFUSED: ' + repr(result['reason']))
                self.assertEqual('POLICY_RULE_CONFLICT', result['code'], 'X5_W_B1_FIXED_JIG_CODE')
                issue = result['issues'][0]
                self.assertEqual((5, 0, limit, depth, [1200, 600, 1650, 600 + depth]),
                                 (issue['what'], issue['column'], issue['need'], issue['have'], issue['rect']),
                                 'X5_W_B1_GAP_ITEM_NAMES_COLUMN_SPAN_AND_LIMIT')
        both = self.case(); both['obstacles'][0]['rect'] = [1200, 600, 1650, 1050]
        self.assertTrue(probe(self.binary, both)['ok'], 'X5_W_B1_TWO_LAYER_COLUMN_UNCHANGED')

    def test_timber_only_column_gap_along_u(self):
        """B1 along u (w596rev2 M03): with the board length along u (A='y') the
        run under a timber-layer-only column lies along u and meets the same
        M−w limit: 340 accepted, 341 refused with the GAP item on the column."""
        def timber_only(width):
            case = self.case(); column = case['obstacles'][0]
            column['rect'] = [1200, 1000, 1200 + width, 1450]; column['bottom_z'] = case['ceiling_z'] + case['params']['t']
            case['layout'] = dict(A='y', a_start='min', b_start='min')
            return probe(self.binary, case)
        equal = timber_only(340)
        self.assertTrue(equal['ok'], 'X5_W_B1_U_TIMBER_ONLY_GAP_EQUAL_LIMIT_ACCEPTED: ' + repr(equal['reason']))
        self.assertEqual(4, sum(m['kind'] in (5, 6) for m in equal['members']), 'X5_W_B1_U_FOUR_EDGES')
        result = timber_only(341)
        self.assertFalse(result['ok'], 'X5_W_B1_U_TIMBER_ONLY_GAP_OVER_LIMIT_REFUSED: ' + repr(result['reason']))
        self.assertEqual('POLICY_RULE_CONFLICT', result['code'], 'X5_W_B1_U_FIXED_JIG_CODE')
        issue = result['issues'][0]
        self.assertEqual((5, 0, 340, 341, [1200, 1000, 1541, 1450]),
                         (issue['what'], issue['column'], issue['need'], issue['have'], issue['rect']),
                         'X5_W_B1_U_GAP_ITEM_NAMES_COLUMN_SPAN_AND_LIMIT')

    def test_gap_limit_is_m_minus_w_not_m(self):
        """R06 / W-C5: the fixed jig's unsupported-run limit is M−w (340), not M
        (367): a 351 mm run beside the column (u axis, max-max) is refused."""
        case = self.case(); case['layout'] = dict(A='y', a_start='max', b_start='max')
        result = probe(self.binary, case)
        self.assertFalse(result['ok'], 'X5_W_R06_GAP_351_OVER_M_MINUS_W_REFUSED: ' + repr(result['reason']))
        self.assertEqual('POLICY_RULE_CONFLICT', result['code'])
        issue = result['issues'][0]
        self.assertEqual((5, 340, 351), (issue['what'], issue['need'], issue['have']), 'X5_W_R06_GAP_AND_LIMIT')

    def test_main_tangent_to_column_is_not_rc_column(self):
        """R03 / W-C4 para 3: zero-area contact is not a collision. A main tangent
        to the column face still enters that face's edge band -> COLUMN_EDGE_MEMBER
        (not RC_COLUMN); a main tangent to the edge band is accepted."""
        case = self.case(); case['obstacles'][0]['rect'][0] = 930
        result = probe(self.binary, case)
        self.assertEqual(('MAIN_COLUMN_CONFLICT', 'COLUMN_EDGE_MEMBER'), (result['code'], result['detail']),
                         'X5_W_R03_TANGENT_COLUMN_NOT_RC_COLUMN')
        case = self.case(); case['obstacles'][0]['rect'][0] = 957
        self.accepted(case)

    def test_one_side_board_at_cut_column_edge(self):
        """R05 / W-C5 para 2: at a column that cuts the panel, only one board
        exists at a seam on the column face; the cap supplies that board edge's
        X and the row is not re-placed. With the column only in the timber
        layer both boards exist, the cap cannot supply the far edge -> refused."""
        case = self.case(); case['obstacles'][0]['rect'] = [1200, 1831, 1650, 2281]
        result = self.accepted(case)
        self.assertEqual(1, result['supplied'], 'X5_W_R05_ONE_SIDE_BOARD_SUPPLIED_BY_CAP')
        case = self.case(); column = case['obstacles'][0]
        column['rect'] = [1200, 1831, 1650, 2131]; column['bottom_z'] = case['ceiling_z'] + case['params']['t']
        result = probe(self.binary, case)
        self.assertEqual('POLICY_RULE_CONFLICT', result['code'], 'X5_W_R05_TWO_BOARDS_UNDER_TIMBER_ONLY_COLUMN')
        self.assertEqual(4, result['issues'][0]['what'], 'X5_W_R05_ROW_ITEM')

    def test_no_room_available_width_is_never_negative(self):
        """N1 / W-C6: actual need and available width. Overlapping a wall member
        or another column leaves 0 mm, never a negative width."""
        case = self.case(); r = case['obstacles'][0]['rect']; r[0], r[2] = 10, 460
        result = probe(self.binary, case)
        self.assertEqual('COLUMN_EDGE_NO_ROOM', result['code'])
        self.assertEqual((27, 0), (result['issues'][0]['need'], result['issues'][0]['have']), 'X5_W_N1_WALL_OVERLAP_ZERO')
        case = self.case(); case['obstacles'].append({**deepcopy(case['obstacles'][0]), 'id': 'column-2', 'rect': [1400, 2000, 1850, 2450]})
        result = probe(self.binary, case)
        self.assertEqual('COLUMN_EDGE_NO_ROOM', result['code'])
        self.assertTrue(all(issue['have'] >= 0 for issue in result['issues']), 'X5_W_N1_NO_NEGATIVE_AVAILABLE: ' + repr(result['issues']))
        self.assertIn((3, 0), {(issue['otherKind'], issue['have']) for issue in result['issues']}, 'X5_W_N1_OFFSET_COLUMN_OVERLAP_ZERO')

if __name__ == '__main__':
    unittest.main()
