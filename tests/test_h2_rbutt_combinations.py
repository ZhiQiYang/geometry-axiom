"""H2：以統一研究 oracle 與真原生輸入固定 R-butt 的三組有限域拒絕。

研究 oracle 可構造的結果不授權產品接收新組合。這些是第六片加入的
整列回歸；前面 R-butt 片的 T／P 保持原樣，不把本組綠燈宣稱成新功能紅綠。
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest

from r03_composition.api import evaluate
from r03_composition.cases import base_case, hole
from test_framing_template import FramingTemplateHarness


TEMPLATE = {'id': 'flat-ceiling-rbutt', 'version': 1,
            'policyFingerprint': '2e4d5dc2507d00558dfd5a02389391101210c999bed8265bbee0a2656e2b9de7'}


class H2RbuttCombinations(FramingTemplateHarness):
    @classmethod
    def setUpClass(cls):
        executable = os.environ.get('GEOMETRY_TEST_BRIDGE')
        if not executable or not Path(executable).is_file():
            raise RuntimeError('H2_RBUTT_REAL_NATIVE_BRIDGE_REQUIRED')
        super().setUpClass()

    def read(self):
        result = self.packet('framing-template-read', {
            'schema': 'framing-template-read/2', 'boundaryId': 1,
            'template': deepcopy(TEMPLATE)})
        self.assertTrue(result.get('ok'), 'H2_RBUTT_REGISTERED_NATIVE_READ: ' + repr(result))
        return result

    def request(self, **kwargs):
        value = super().request(**kwargs)
        value['template'] = deepcopy(TEMPLATE)
        return value

    def actual_pair(self, shape):
        marker = 'H2_PAIR_RBUTT_' + shape.upper()
        case = base_case(3709, 2000)
        case['policies'].update(seam_retreat='none', r_butt=True)
        if shape == 'l':
            case['room']['outer'] = [[0, 0], [3709, 0], [3709, 1000],
                                     [2500, 1000], [2500, 2000], [0, 2000]]
        elif shape == 'hole':
            case['obstacles'] = [hole('light_recessed', [1000, 500, 1200, 700])]
        elif shape == 'beam':
            case['obstacles'] = [dict(id='beam-20', type='beam',
                rect=[0, 950, 3709, 1050], bottom_z=2400, top_z=2700)]
        else:
            raise ValueError('H2_RBUTT_UNKNOWN_PAIR')
        research = evaluate(case)
        self.assertFalse(research['product_authorized'], marker + '_RESEARCH_NOT_PERMISSION')
        self.assertEqual('research_only', research['scope'], marker + '_MAIN_UNIFIED_ORACLE')
        if shape == 'beam':
            self.assertEqual('rejected', research['status'], marker + '_ORACLE_PHYSICAL_REJECTION')
            self.assertIn('UNSUPPORTED_FLAT_BEAM_INTERSECTION',
                          [row['code'] for row in research['diagnostics']],
                          marker + '_ORACLE_REAL_BOARD_AND_TIMBER_INTERSECTION')
            self.assertIn('G_BEAM_FLAT_CLEARANCE',
                          [row['code'] for row in research['independent_failures']],
                          marker + '_ORACLE_INDEPENDENT_PHYSICAL_CHECK')
        else:
            self.assertEqual('geometry_ok', research['status'], marker + '_RESEARCH_CONSTRUCTIBLE')
            self.assertEqual([], research['diagnostics'], marker + '_ORACLE_NO_DIAGNOSTICS')
            self.assertEqual([], research['independent_failures'], marker + '_ORACLE_INDEPENDENT_CHECK')
        target = os.environ.get('GEOMETRY_H2_PAIR_ORACLE_RECORDS')
        if target:
            path = Path(target)
            path.mkdir(parents=True, exist_ok=True)
            (path / (marker + '.json')).write_text(json.dumps(
                {'case': case, 'actual_oracle_result': research}, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8')

        # 同一數值的純矩形確實觸發 R-butt，不以配方標籤代替作用中的退縫。
        self.surface(3709, 2000)
        control_before = self.snapshot()
        control = self.accepted(marker + '_PLAIN_RECTANGLE_CONTROL')
        # 末縫中心3667、未移動主骨右端3681，右側沿牆材起點3709-27=3682。
        # 最近接觸須往正u移1 mm；83 mm 的另一個等距夾具才採負向。
        self.assertEqual([1], [row['shift'] for row in control['preview']['rbuttShifts']],
                         marker + '_REAL_ONE_MM_SHIFT')
        self.assertTrue(self.terminal(control, cancel=True)['cancelled'], marker + '_CONTROL_CANCELLED')
        self.assertEqual(control_before, self.snapshot(), marker + '_CONTROL_ZERO_WRITE')

        command = 'line surface 1 origin 0 0 2500 u +x v +y outline ' + ' '.join(
            f'{x},{y}' for x, y in case['room']['outer'])
        if shape == 'hole':
            command += ' hole 1000,500 1200,500 1200,700 1000,700'
        self.ok(command)
        if shape == 'beam':
            self.ok('line beam 20 along x from 0 to 3709 at 1000 width 100 depth 300 top 2700')
        source = self.read()['source']
        self.assertEqual(case['room']['outer'], source['outer'], marker + '_EXACT_NATIVE_OUTER')
        self.assertEqual(int(shape == 'hole'), source['holes'], marker + '_EXACT_NATIVE_HOLE_COUNT')
        self.ok('line spec h2_rbutt_pair_redo 97')
        redo_dump = self.ok('dump')['text']
        self.ok('line undo')
        request = self.request()
        before, identity = self.snapshot(), self.ok('identity-read')
        result = self.packet('framing-template-preview', request)
        self.assertFalse(result.get('ok'), marker + '_REFUSED')
        self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'), marker + '_EXACT_SCOPE_CODE')
        self.assertTrue(isinstance(result.get('error'), str) and result['error'].strip(),
                        marker + '_ACTIONABLE_MESSAGE')
        self.assertNotIn('preview', result, marker + '_NO_PARTIAL_CANDIDATE')
        self.assertNotIn('ownerKey', result, marker + '_NO_OWNER')
        self.assertEqual(before, self.snapshot(), marker + '_WORLD_REVISION_NEWID_ZERO_WRITE')
        self.assertEqual(identity, self.ok('identity-read'), marker + '_IDENTITY_ZERO_WRITE')
        self.ok('line redo')
        self.assertEqual(redo_dump, self.ok('dump')['text'], marker + '_REDO_EXACT')

    def test_H2_pair_rbutt_l_uses_unified_oracle_and_real_six_edge_outline(self):
        self.actual_pair('l')

    def test_H2_pair_rbutt_hole_uses_unified_oracle_and_real_native_hole(self):
        self.actual_pair('hole')

    def test_H2_pair_rbutt_beam_uses_unified_oracle_and_unselected_intersecting_rc(self):
        self.actual_pair('beam')


if __name__ == '__main__':
    unittest.main(verbosity=2)
