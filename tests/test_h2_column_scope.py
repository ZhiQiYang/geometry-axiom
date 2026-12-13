"""H2 finite C1 scope and shared kind namespaces, through a real native bridge.

The unified main oracle owns the research cases. Its constructive capability
never authorizes an unregistered product combination. All actual candidates
still go through the unchanged public N1 editor/adapter and native owner.
"""
from copy import deepcopy
import unittest

from r03_composition.api import evaluate
from r03_composition.cases import base_case, column, hole, room
from test_framing_template import FramingTemplateHarness
from test_framing_template_rc_column import FramingRcColumnHarness


class H2ColumnScope(FramingRcColumnHarness):
    @staticmethod
    def case(width=3740, height=3301):
        value = base_case(width, height)
        value['policies'].update(seam_retreat='none', r_butt=False)
        value['obstacles'] = [column()]
        return value

    def unified_oracle(self, case, status='geometry_ok'):
        expected = evaluate(case)
        self.assertEqual(status, expected['status'], 'H2_C1_UNIFIED_ORACLE_CASE')
        self.assertFalse(expected['product_authorized'], 'H2_C1_RESEARCH_IS_NOT_PRODUCT_AUTHORITY')
        self.assertEqual([], expected['independent_failures'], 'H2_C1_UNIFIED_INDEPENDENT_CHECK')
        return expected

    def assert_all_members(self, result, expected):
        # R⟨FT2⟩ W-C2 names the product rows column:parallel / column:perpendicular;
        # the research oracle keeps its own rc_parallel / boundary namespace.
        names = {'column:parallel': 'rc_parallel', 'column:perpendicular': 'boundary'}
        def values(rows):
            return sorted((names.get(row['kind'], row['kind']).split(':')[0], row['role'], tuple(row['rect']), row['length'])
                          for row in rows)
        self.assertEqual(values(expected['members']), values(result['preview']['members']),
                         'H2_C1_UNIFIED_EVERY_MEMBER_KIND_ROLE_RECT_LENGTH')
        self.assertTrue(all(row['length'] >= 27 for row in result['preview']['members']),
                        'H2_C1_FIXED_27_POLICY_HAS_NO_SUB_WIDTH_PIECE')
        for rect, kind, role in (([1173, 27, 1200, 3274], 'column:parallel', 'primary'),
                                 ([1650, 27, 1677, 3274], 'column:parallel', 'primary'),
                                 ([1200, 573, 1650, 600], 'column:perpendicular', 'secondary'),
                                 ([1200, 1050, 1650, 1077], 'column:perpendicular', 'secondary')):
            rows = [row for row in result['preview']['members'] if row['rect'] == rect]
            self.assertEqual(1, len(rows), 'H2_C1_FULL_SIDE_AND_CAP_REQUIRED')
            self.assertEqual((kind, role), (rows[0]['kind'], rows[0]['role']),
                             'H2_C1_KIND5_6_PROFILE_NAMESPACE')

    def refuse_with_redo(self, marker, code='UNSUPPORTED_SCOPE', reason=None):
        self.ok('line spec h2_column_redo 7')
        self.ok('line undo')
        request = self.request()
        before, identity = self.snapshot(), self.ok('identity-read')
        result = self.packet('framing-template-preview', request)
        self.assertFalse(result.get('ok'), marker + ': ' + repr(result))
        self.assertEqual(code, result.get('code'), marker + '_EXPLICIT_CODE')
        self.assertTrue(isinstance(result.get('error'), str) and result['error'].strip(),
                        marker + '_ACTIONABLE_MESSAGE')
        self.assertNotIn('preview', result, marker + '_NO_PARTIAL_CANDIDATE')
        self.assertNotIn('ownerKey', result, marker + '_NO_OWNER')
        if reason:
            self.assertRegex(result['error'], reason, marker + '_FINITE_SCOPE_REASON')
        self.assertEqual(before, self.snapshot(), marker + '_WORLD_REVISION_NEWID_ZERO_WRITE')
        self.assertEqual(identity, self.ok('identity-read'), marker + '_IDENTITY_ZERO_WRITE')
        self.ok('line redo')
        self.assertIn('spec h2_column_redo 7\n', self.ok('dump')['text'], marker + '_REDO_PRESERVED')
        return result

    def assert_new_family_scope_reason(self, family, reason):
        templates = {
            'openings': (4, {'id': 'flat-ceiling', 'version': 4,
                             'policyFingerprint': '48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225'}),
            'rbutt': (2, {'id': 'flat-ceiling-rbutt', 'version': 1,
                          'policyFingerprint': '2e4d5dc2507d00558dfd5a02389391101210c999bed8265bbee0a2656e2b9de7'}),
        }
        version, template = templates[family]
        marker = 'H2_C1_SHARED_' + family.upper() + '_SCOPE_REASON'
        before, identity = self.snapshot(), self.ok('identity-read')
        read = self.packet('framing-template-read', {'schema': 'framing-template-read/' + str(version),
                           'boundaryId': self.boundary, 'template': template})
        self.assertTrue(read.get('ok'), marker + '_READ: ' + repr(read))
        request = FramingTemplateHarness.request(self, read)
        request['template'] = template
        if family == 'openings':
            request['openings'] = [dict(key=row['key'], kind='light_recessed',
                                       classificationSource='本測例明選真孔作輕型崁燈')
                                   for row in read['source']['openings']]
        result = self.packet('framing-template-preview', request)
        self.assertFalse(result.get('ok'), marker + ': ' + repr(result))
        self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'), marker + '_CODE')
        self.assertRegex(result.get('error', ''), reason, marker + '_ACTUAL_FAMILY_AND_CAUSE')
        self.assertNotIn('preview', result, marker + '_NO_PARTIAL_CANDIDATE')
        self.assertNotIn('ownerKey', result, marker + '_NO_OWNER')
        self.assertEqual(before, self.snapshot(), marker + '_ZERO_WRITE')
        self.assertEqual(identity, self.ok('identity-read'), marker + '_IDENTITY_ZERO_WRITE')

    def test_H2_C1_01_plain_column_equals_unified_oracle_and_kind_namespace(self):
        expected = self.unified_oracle(self.case())
        self.assertEqual(74, len(expected['members']), 'H2_C1_UNIFIED_COMPLETE_74')
        before = self.snapshot()
        result = self.accepted('H2_C1_COMPLETE_NATIVE_ORACLE_DOMAIN')
        self.assert_all_members(result, expected)
        self.assertTrue(self.terminal(result, cancel=True)['cancelled'])
        self.assertEqual(before, self.snapshot(), 'H2_C1_UNIFIED_PREVIEW_CANCEL_ZERO_WRITE')

    def test_H2_C1_02_l_column_refuses_before_n1_rect_schema(self):
        case = self.case()
        case['room']['outer'] = room('L', 3740, 3301)
        self.unified_oracle(case)
        self.ok('line surface 1 origin 0 0 2500 u +x v +y outline ' +
                ' '.join(f'{x},{y}' for x, y in case['room']['outer']))
        self.refuse_with_redo('H2_C1_L_COMBINATION', reason='矩形|四邊|單柱')

    def test_H2_C1_03_ordinary_hole_column_refuses_without_dropping_hole(self):
        case = self.case()
        case['obstacles'].append(hole('light_recessed', [200, 500, 280, 580]))
        self.unified_oracle(case)
        self.ok('line surface 1 origin 0 0 2500 u +x v +y outline '
                '0,0 3740,0 3740,3301 0,3301 hole 200,500 280,500 280,580 200,580')
        self.refuse_with_redo('H2_C1_HOLE_COMBINATION', reason='孔|單柱')
        self.assert_new_family_scope_reason('openings', '普通孔.*柱樑')
        self.assert_new_family_scope_reason('rbutt', '沿 RC 對接.*有孔')

    def test_H2_C1_04_unselected_effective_beam_and_column_are_never_omitted(self):
        rows = (
            ('beam', dict(id='b2', type='beam', rect=[0, 1700, 3740, 2000], bottom_z=2505, top_z=2800),
             'line beam 2 along x from 0 to 3740 at 1850 width 300 depth 295 top 2800', 'rejected'),
            ('column', column([2100, 600, 2200, 700], 'c2'),
             'line column 2 at 2100 600 size 100 100 z 0 3000', None),
        )
        for label, obstacle, command, status in rows:
            with self.subTest(obstacle=label):
                self.surface(3740, 3301)
                self.put_column()
                case = self.case()
                case['obstacles'].append(deepcopy(obstacle))
                expected = evaluate(case)
                self.assertFalse(expected['product_authorized'])
                if status:
                    self.assertEqual(status, expected['status'])
                    self.assertIn('UNSUPPORTED_FLAT_BEAM_INTERSECTION',
                                  [row['code'] for row in expected['diagnostics']],
                                  'H2_C1_BEAM_ORACLE_LAYER_REASON')
                self.ok(command)
                self.refuse_with_redo('H2_C1_UNSELECTED_' + label.upper(), reason='未明選|另有|障礙')
                self.assert_new_family_scope_reason('openings', '普通孔.*柱樑')
                self.assert_new_family_scope_reason('rbutt', '沿 RC 對接.*柱樑')

    def test_H2_C1_05_remote_and_touch_only_rc_keep_same_full_column(self):
        expected = self.unified_oracle(self.case())
        commands = (
            'line column 2 at 5000 5000 size 100 100 z 0 3000',
            'line beam 2 along x from 5000 to 8740 at 1850 width 300 depth 295 top 2800',
            'line beam 2 along x from 0 to 3740 at 3401 width 200 depth 295 top 2800',
            'line beam 2 along x from 0 to 3740 at 1850 width 300 depth 261 top 2800',
        )
        for command in commands:
            with self.subTest(command=command):
                self.surface(3740, 3301)
                self.put_column()
                self.ok(command)
                before = self.snapshot()
                result = self.accepted('H2_C1_REMOTE_OR_TOUCH_RC_IS_NOT_GLOBAL_VETO')
                self.assert_all_members(result, expected)
                self.assertTrue(self.terminal(result, cancel=True)['cancelled'])
                self.assertEqual(before, self.snapshot(), 'H2_C1_REMOTE_TOUCH_CANCEL_ZERO_WRITE')

    def test_H2_C1_06_rbutt_needed_case_is_explicitly_outside_column_policy(self):
        case = self.case(3709, 3301)
        case['policies']['r_butt'] = True
        self.unified_oracle(case)
        self.surface(3709, 3301)
        self.put_column()
        self.refuse_with_redo('H2_C1_RBUTT_COMBINATION', code='POLICY_RULE_CONFLICT', reason='R-butt')


if __name__ == '__main__':
    unittest.main()
