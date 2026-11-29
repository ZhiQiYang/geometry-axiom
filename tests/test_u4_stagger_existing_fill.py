"""U4: true R02 stagger -> immutable R03 policy A, native candidate only.

The baseline deliberately reaches a valid authored stagger fill before asserting
the missing handoff.  No existing test, policy pin, golden or timeout is changed.
"""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests._bridge import BridgeSession, find_bridge

POLICY_A = '3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58'
CHAIN = dict(fillId=9, hostId=12, gridId=14)
PARAMETERS = dict(panelWidth=915, panelLength=1830, gap=2, timberWidth=27,
                  timberDepth=33, maxSecondarySpacing=367)
COMMON_MARKS = [181, 363, 548, 730, 1097, 1282, 1464, 1649, 2016,
                2198, 2383, 2565, 2932]


class StaggerExistingFill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='u4-stagger-')
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.bridge = BridgeSession(self.binary, cwd=self.directory)
        self.addCleanup(self.bridge.stop)
        self.seed()

    def ok(self, command, bridge=None):
        result = (bridge or self.bridge).command(command)
        self.assertIs(result.get('ok'), True, 'U4_FIXTURE_COMMAND: ' + repr(result))
        return result

    def packet(self, command, value, bridge=None):
        path = self.directory / 'request.json'
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
        return (bridge or self.bridge).command(command + ' ' + str(path))

    def batch(self, family, operations):
        result = self.packet(family + '-preview', dict(schema=family + '-transaction/1',
            expectedRevision=self.ok('engineering-read')['revision'], operations=operations))
        self.assertTrue(result.get('ok') and result.get('preview', {}).get('valid'),
                        'U4_AUTHORED_R02_FIXTURE: ' + repr(result))
        self.ok(family + '-confirm ' + str(result['preview']['token']))

    def seed(self, width=3740, height=3000, x=0, y=0, corner='min-min', axis='v', delta=916):
        self.ok('reset')
        self.ok(f'line surface 1 origin 0 0 2500 u +x v +y outline {x},{y} {x+width},{y} {x+width},{y+height} {x},{y+height}')
        self.batch('engineering', [
            dict(op='publish-material', value=dict(id='u4-board', version=1, kind='panel',
                 name='U4 明選板材', width=915, length=1830, thickness='6')),
            dict(op='put-parameter', value=dict(id=90, name='U4 sources', fields=[
                 dict(id=1, name='承接', type='dimension', input='8'),
                 dict(id=2, name='同值門檻', type='dimension', input='8'),
                 dict(id=3, name='縫寬', type='dimension', input='2'),
                 dict(id=4, name='高度', type='dimension', input='33'),
                 dict(id=5, name='交丁量', type='dimension', input='916')]))])
        self.corner, self.axis = corner, axis
        panel = [915, 1830] if axis == 'v' else [1830, 915]
        self.finish = dict(id=7, name='U4 完成面', boundaryId=1,
            frame=dict(origin=[0, 0, 2500], U='+X', V='+Y', N='+Z'),
            structureSide=1, obstacles=[])
        self.fill = dict(id=9, finishSurfaceId=7, panel=dict(id='u4-board', version=1),
            lengthAlong=axis, origin=[x+width-panel[0] if corner.startswith('max') else x,
                                     y+height-panel[1] if corner.endswith('max') else y],
            gap=2, pattern='stagger', stagger=dict(axis=axis, value=delta),
            threshold=dict(parameterId=90, fieldId=1))
        self.batch('panel-fill', [dict(op='put-finish-surface', value=self.finish),
            dict(op='put-panel-fill', value=self.fill),
            dict(op='put-derived-placement', value=dict(id=12, fillId=9, h=33))])
        self.ok('line grid 14 on 12 from-fill 9 main-along ' + axis)

    def state(self):
        return self.ok('dump')['text'], self.ok('engineering-read')['revision'], self.ok('newid')

    def read(self, bridge=None):
        return self.packet('framing-template-read', dict(schema='framing-template-read/2',
            boundaryId=1, template=dict(id='flat-ceiling', version=2, policyFingerprint=POLICY_A)), bridge)

    def request(self):
        read = self.read()
        self.assertIs(read.get('ok'), True, 'U4_READ_REAL_SOURCE')
        return dict(schema='framing-template-generate/1', expectedRevision=read['revision'],
            contextKey=read['contextKey'], definitionFingerprint=read['definitionFingerprint'],
            boundaryId=1, on=1, template=dict(id='flat-ceiling', version=2, policyFingerprint=POLICY_A),
            parameters=copy.deepcopy(PARAMETERS), layout=dict(corner=self.corner, lengthAlong=self.axis),
            material=dict(boundary='rc', timber='literal'),
            sources=dict(panel=dict(id='u4-board', version=1), threshold=dict(parameterId=90, fieldId=1)),
            existing=copy.deepcopy(CHAIN))

    def accepted(self):
        result = self.packet('framing-template-preview', self.request())
        self.assertTrue(result.get('ok') and result.get('preview', {}).get('valid'),
                        'U4_STAGGER_R02_R03_ACCEPTED: ' + repr(result))
        self.assertEqual(CHAIN, result['preview'].get('existing'), 'U4_EXACT_CHAIN_ECHO')
        return result

    def terminal(self, result, action):
        return self.ok('framing-template-' + action + ' ' + str(result['preview']['token']) + ' ' + result['ownerKey'])

    @staticmethod
    def chain(scene):
        return '\n'.join(line for line in scene.splitlines() if line.startswith(
            ('finish-surface ', 'panel-fill ', 'derived-placement ', 'grid ')))

    @staticmethod
    def hand_checked_members():
        rows = [('boundary', (0, 0, 3740, 27)), ('boundary', (0, 2973, 3740, 3000)),
                ('rc_parallel', (0, 27, 27, 2973)), ('rc_parallel', (3713, 27, 3740, 2973))]
        for center in [916, 1833, 2750, 3667]:
            rows.append(('main', (center-13, 27, center+14, 2973)))
        for band, (left, right) in enumerate([(27, 903), (930, 1820), (1847, 2737),
                                              (2764, 3654), (3681, 3713)]):
            for center in COMMON_MARKS:
                rows.append(('secondary:mark', (left, center-13, right, center+14)))
            for center in ([915, 2747] if band & 1 else [1831]):
                rows.append(('secondary:seam', (left, center-13, right, center+14)))
        return sorted(rows)

    def test_3740x3000_half_stagger_matches_hand_checked_geometry_and_real_support(self):
        before = self.state()
        result = self.accepted()
        preview = result['preview']
        self.assertEqual(before, self.state(), 'U4_PREVIEW_ZERO_WRITE')
        self.assertEqual(self.hand_checked_members(), sorted((m['kind'], tuple(m['rect']))
                         for m in preview['members']), 'U4_NATIVE_EIGHTY_MEMBERS_EXACT')
        self.assertEqual(COMMON_MARKS, preview['marks'], 'U4_COMMON_JIG_UNION_THIRTEEN')
        self.assertEqual(80, len(preview['members']))
        self.assertTrue(all(m['geometry']['surface'] == 12 for m in preview['members']))
        self.assertIs(preview['supportComplete'], True)
        self.assertIs(preview.get('panelEdgeSupportComplete'), True, 'U4_TRUE_NATIVE_EVERY_EDGE_CHECK')
        self.assertTrue(preview['support'] and all(s['supported'] for s in preview['support']),
                        'U4_TRUE_R43_ALL_SUBSEGMENTS_SUPPORTED')
        staggered = [s for s in preview['support'] if s['axis'] == 'v']
        self.assertTrue(staggered and all('band' in s for s in staggered), 'U4_TRUE_SIGNED_BAND_ECHO')
        self.terminal(result, 'cancel')
        self.assertEqual(before, self.state(), 'U4_CANCEL_ZERO_WRITE')

    def test_confirm_one_history_undo_redo_and_fresh_native_replay_preserve_chain(self):
        before = self.state()
        result = self.accepted()
        done = self.terminal(result, 'confirm')
        self.assertEqual(int(before[1])+1, int(done['revision']), 'U4_ONE_HISTORY_STEP')
        after = self.ok('dump')['text']
        self.assertEqual(self.chain(before[0]), self.chain(after), 'U4_R02_DEFINITIONS_BYTE_IDENTICAL')
        self.assertIn('band ', after, 'U4_ACTUAL_SHORT_SEAMS_RETAIN_BAND_ANCHORS')
        self.ok('line undo')
        self.assertEqual(before[0], self.ok('dump')['text'], 'U4_UNDO_ONLY_REMOVES_GENERATED_MEMBERS')
        self.ok('line redo')
        self.assertEqual(after, self.ok('dump')['text'], 'U4_REDO_EXACT')
        scene = self.directory / 'confirmed.scene'
        scene.write_text(after, encoding='utf-8')
        with BridgeSession(self.binary, cwd=self.directory) as fresh:
            self.ok('loadfile ' + str(scene), fresh)
            self.assertEqual(after, self.ok('dump', fresh)['text'], 'U4_COLD_SCENE_EXACT')
            self.assertEqual(0, self.read(fresh)['generatorInvocations'], 'U4_COLD_NO_GENERATOR')

    def test_3301_collision_names_true_board_edge_and_preserves_world(self):
        self.seed(height=3301)
        before = self.state()
        result = self.packet('framing-template-preview', self.request())
        self.assertIs(result.get('ok'), False, 'U4_COLLIDING_MARKS_NOT_MERGED')
        self.assertEqual('STAGGER_MARK_CONFLICT', result.get('code'), 'U4_COLLISION_CODE')
        self.assertEqual(before, self.state(), 'U4_COLLISION_ZERO_WRITE')
        self.assertNotIn('preview', result, 'U4_NO_PARTIAL_CANDIDATE')
        self.assertIn('位置：', result.get('error', ''), 'U4_DIAGNOSTIC_LOCATION')
        self.assertIn('原因：', result.get('error', ''), 'U4_DIAGNOSTIC_REASON')
        self.assertIn('修改：', result.get('error', ''), 'U4_DIAGNOSTIC_RECOVERY')
        edge = result.get('edge', {})
        self.assertEqual(9, edge.get('fillId'), 'U4_DIAGNOSTIC_TYPED_FILL')
        self.assertEqual('mark-overlap', edge.get('reason'), 'U4_COLLISION_IS_NOT_MISLABELLED_UNSUPPORTED_EDGE')
        self.assertEqual([3114, 3117], edge.get('positions'), 'U4_ACTUAL_CONFLICT_POSITIONS')
        self.assertEqual(2, len(edge.get('board', [])), 'U4_SIGNED_BOARD_IDENTITY')
        self.assertEqual(2, len(edge.get('range', [])), 'U4_EXACT_BOARD_EDGE_RANGE')
        self.assertIn(edge.get('axis'), ['u', 'v'])
        self.assertIs(type(edge.get('band')), int)

    def test_stagger_source_parameter_remains_authored_and_live(self):
        self.fill['stagger']['value'] = dict(parameterId=90, fieldId=5)
        self.batch('panel-fill', [dict(op='put-panel-fill', value=self.fill)])
        before = self.state()
        result = self.accepted()
        self.assertEqual(self.hand_checked_members(), sorted((m['kind'], tuple(m['rect']))
                         for m in result['preview']['members']), 'U4_PARAMETER_PHASE_SAME_VALUES')
        self.terminal(result, 'confirm')
        self.assertEqual(self.chain(before[0]), self.chain(self.ok('dump')['text']),
                         'U4_PARAMETER_PHASE_NOT_REPLACED_BY_LITERAL')

    def test_cancel_retry_and_capacity_have_no_hidden_writes(self):
        before = self.state()
        first = self.accepted()
        self.terminal(first, 'cancel')
        second = self.accepted()
        self.assertEqual(first['preview']['members'], second['preview']['members'], 'U4_RETRY_IDS_EXACT')
        self.terminal(second, 'cancel')
        self.assertEqual(before, self.state(), 'U4_REPEATED_CANCEL_NO_IDS_OR_REVISION')
        # The host remains empty. Four unrelated ordinary guides leave only
        # twelve slots; the true common union needs thirteen. Capacity must not
        # be raised, truncated, deferred until confirmation or silently shared.
        self.ok('line spec u4_capacity_position 100')
        for identifier in range(30, 34):
            self.ok(f'line guide {identifier} 1 u spec:u4_capacity_position')
        before = self.state()
        result = self.packet('framing-template-preview', self.request())
        self.assertIs(result.get('ok'), False, 'U4_EXISTING_GUIDE_CAPACITY_REMAINS')
        self.assertIn('CAPACITY', result.get('error', '') + result.get('code', ''))
        self.assertEqual(before, self.state(), 'U4_CAPACITY_ZERO_WRITE')

    def test_other_seven_narrow_guards_and_wrong_stagger_axis_remain(self):
        accepted = self.accepted()
        self.terminal(accepted, 'cancel')
        cases = [
            ('gap-source', dict(op='put-panel-fill', value=dict(self.fill, gap=dict(parameterId=90, fieldId=3)))),
            ('height-source', dict(op='put-derived-placement', value=dict(id=12, fillId=9, h=dict(kind='parameter', parameterId=90, fieldId=4)))),
            ('second-finish', dict(op='put-finish-surface', value=dict(self.finish, id=8))),
            ('second-fill', dict(op='put-panel-fill', value=dict(self.fill, id=10))),
            ('different-frame', dict(op='put-finish-surface', value=dict(self.finish,
                 frame=dict(self.finish['frame'], origin=[10, 0, 2500])))),
            ('negative-side', dict(op='put-finish-surface', value=dict(self.finish, structureSide=-1))),
            ('wrong-stagger-axis', dict(op='put-panel-fill', value=dict(self.fill,
                 stagger=dict(axis='u', value=100))))]
        for label, operation in cases:
            with self.subTest(guard=label):
                self.seed()
                self.batch('panel-fill', [operation])
                before = self.state()
                result = self.packet('framing-template-preview', self.request())
                self.assertIs(result.get('ok'), False, 'U4_NARROW_GUARD_' + label)
                self.assertEqual('EXISTING_LAYOUT_MISMATCH', result.get('code'), 'U4_GUARD_CODE_' + label)
                self.assertEqual(before, self.state(), 'U4_GUARD_ZERO_WRITE_' + label)
        self.seed()
        self.ok('line guide 19 12 v grid:14:u:0')
        before = self.state()
        result = self.packet('framing-template-preview', self.request())
        self.assertEqual('EXISTING_CONTENT', result.get('code'), 'U4_EMPTY_HOST_STILL_REQUIRED')
        self.assertEqual(before, self.state())

    def test_outer_edges_checked_even_when_r43_has_no_effective_seam(self):
        self.seed(width=900, height=1800)
        self.batch('engineering', [dict(op='put-parameter', value=dict(id=90,
            name='Explicit X30', fields=[dict(id=1, name='承接', type='dimension', input='30')]))])
        read = self.ok('panel-fill-read')
        derived = read['state']['panelFills'][0]['derived']
        self.assertEqual([], derived['effectiveSeams'], 'U4_FIXTURE_R43_EMPTY_NOT_AN_ERROR')
        before = self.state()
        result = self.packet('framing-template-preview', self.request())
        self.assertEqual('STAGGER_EDGE_UNSUPPORTED', result.get('code'),
                         'U4_OUTER_EDGE_CANNOT_HIDE_BEHIND_EMPTY_R43: ' + repr(result))
        edge = result.get('edge', {})
        self.assertEqual('edge-support', edge.get('reason'))
        self.assertEqual('D43 / D44 / FT1', edge.get('clause'),
                         'U4_SUPPORT_DIAGNOSTIC_CITES_SUPPORT_NOT_COLLISION')
        self.assertEqual([0, 0], edge.get('board'), 'U4_TRUE_SINGLE_PANEL_IDENTITY')
        self.assertEqual(27, edge.get('actualDepth'), 'U4_ACTUAL_NATIVE_FOOTPRINT_DEPTH')
        self.assertEqual(dict(num=30, den=1), edge.get('threshold'), 'U4_TYPED_EXACT_THRESHOLD')
        self.assertEqual(before, self.state(), 'U4_EVERY_EDGE_FAILURE_ZERO_WRITE')

    def test_narrow_skipped_span_reports_actual_uncovered_panel_edge(self):
        self.seed(width=3720)
        before = self.state()
        result = self.packet('framing-template-preview', self.request())
        self.assertEqual('STAGGER_EDGE_UNSUPPORTED', result.get('code'),
                         'U4_NO_SHORT_BRIDGE_SUPPORT_EXEMPTION: ' + repr(result))
        edge = result.get('edge', {})
        self.assertEqual('edge-support', edge.get('reason'))
        self.assertEqual(0, edge.get('actualDepth'), 'U4_MISSING_BONE_IS_ZERO')
        self.assertEqual(4, edge.get('band'), 'U4_NARROW_LAST_SIGNED_BAND')
        self.assertEqual(before, self.state(), 'U4_EDGE_FAILURE_ZERO_WRITE')

    def test_one_mm_thresholds_isolated_coincidences_and_eight_layouts_match_oracle(self):
        spec = importlib.util.spec_from_file_location('u4_oracle_native',
            ROOT / 'geometry-core/framing-template/oracle/u4_stagger_oracle.py')
        oracle = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(oracle)
        cases = []
        for delta in [39, 40, 41, 42, 337, 338, 393, 394, 915, 916, 917,
                      1127, 1128, 1129, 1464, 1465, 1466, -40, -41, -916]:
            case = oracle.example_case()
            case['delta'] = delta
            cases.append(case)
        for axis in [0, 1]:
            for corner in [[False, False], [False, True], [True, False], [True, True]]:
                case = oracle.example_case()
                case['length_axis'] = case['stagger_axis'] = axis
                case['panel'] = [915, 1830] if axis else [1830, 915]
                width, height = (3740, 3000) if axis else (3000, 3740)
                case['bounds'] = [-1200, 3300, -1200+width, 3300+height]
                case['start_max'] = corner
                cases.append(case)
        kinds = ['boundary', 'main', 'rc_parallel', 'secondary:mark', 'secondary:seam']
        for case in cases:
            with self.subTest(delta=case['delta'], axis=case['length_axis'], corner=case['start_max']):
                expected = oracle.evaluate(case)
                x, y, x1, y1 = case['bounds']
                corner = '-'.join('max' if value else 'min' for value in case['start_max'])
                self.seed(x1-x, y1-y, x, y, corner, 'uv'[case['length_axis']], case['delta'])
                before = self.state()
                actual = self.packet('framing-template-preview', self.request())
                self.assertEqual(expected['status'] == 'geometry_ok', bool(actual.get('ok')),
                                 'U4_ONE_MM_ORACLE_STATUS: ' + repr(actual))
                self.assertEqual(before, self.state(), 'U4_SCAN_PREVIEW_ZERO_WRITE')
                if actual.get('ok'):
                    projected = sorted((kinds[m['kind']], tuple(m['rect']), m['length']) for m in expected['members'])
                    self.assertEqual(projected, sorted((m['kind'], tuple(m['rect']), m['length'])
                                     for m in actual['preview']['members']), 'U4_ORACLE_EVERY_MEMBER_VALUE')
                    self.assertEqual([row['coordinate'] for row in expected['marks']], actual['preview']['marks'])
                    self.terminal(actual, 'cancel')
                else:
                    self.assertIn(actual.get('code'), ['STAGGER_MARK_CONFLICT', 'STAGGER_SEAM_CONFLICT', 'STAGGER_EDGE_UNSUPPORTED'])
                    self.assertEqual(9, actual.get('edge', {}).get('fillId'), 'U4_SCAN_REFUSAL_HAS_TRUE_EDGE')

    def test_straight_self_created_and_existing_chain_are_identical_native_paths(self):
        self.fill = {k: v for k, v in self.fill.items() if k != 'stagger'}
        self.fill['pattern'] = 'straight'
        self.batch('panel-fill', [dict(op='put-panel-fill', value=self.fill)])
        reused = self.packet('framing-template-preview', self.request())
        self.assertIs(reused.get('ok'), True, 'U4_EXISTING_STRAIGHT_PATH')
        canonical = lambda result: sorted((m['kind'], tuple(m['rect']), m['length'], m['A'], m['B'])
                                         for m in result['preview']['members'])
        expected = canonical(reused)
        self.terminal(reused, 'cancel')
        scene = '\n'.join(line for line in self.ok('dump')['text'].splitlines()
                          if not line.startswith(('finish-surface ', 'panel-fill ', 'derived-placement ', 'grid '))) + '\n'
        self.ok('reset')
        path = self.directory / 'ordinary-source.scene'
        path.write_text(scene, encoding='utf-8')
        self.ok('loadfile ' + str(path))
        request = self.request()
        del request['existing']
        own = self.packet('framing-template-preview', request)
        self.assertIs(own.get('ok'), True, 'U4_SELF_CREATED_STRAIGHT_PATH: ' + repr(own))
        self.assertEqual(expected, canonical(own), 'U4_TWO_REAL_NATIVE_PATHS_SAME_LAYOUT_SAME_FRAMING')
        self.terminal(own, 'cancel')


if __name__ == '__main__':
    unittest.main(verbosity=2)
