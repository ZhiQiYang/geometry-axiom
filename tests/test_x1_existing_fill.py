"""X1: explicit R02 -> R03 handoff, real native candidate and unchanged R02 identities.

This suite does not assert that the D63 model or reconstruction data is live
World geometry. Those remaining workflow seams are a separate diagnostic.
"""
import copy
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests._bridge import BridgeSession, find_bridge

POLICY = '21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83'
POLICY_A = '3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58'
POLICY_BEAM = '927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15'
EXISTING = dict(fillId=9, hostId=12, gridId=14)
PARAMETERS = dict(panelWidth=915, panelLength=1830, gap=2, timberWidth=27,
                  timberDepth=33, maxSecondarySpacing=367)


class ExistingFillHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()
        spec = importlib.util.spec_from_file_location('x1_oracle', ROOT / 'geometry-core/framing-template/oracle/framing_oracle.py')
        cls.oracle = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.oracle)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='x1-fill-')
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.bridge = BridgeSession(self.binary, cwd=self.directory)
        self.addCleanup(self.bridge.stop)
        self.seed()

    def seed(self, width=3740, height=2000, x=0, y=0, corner='min-min'):
        self.ok('reset')
        self.ok(f'line surface 1 origin 0 0 2500 u +x v +y outline {x},{y} {x+width},{y} {x+width},{y+height} {x},{y+height}')
        self.batch('engineering', [
            {'op': 'publish-material', 'value': dict(id='x1-board', version=1, kind='panel',
                 name='X1 明選板材', width=915, length=1830, thickness='6')},
            {'op': 'put-parameter', 'value': dict(id=90, name='X', fields=[
                 dict(id=1, name='承接', type='dimension', input='8'),
                 dict(id=2, name='另一同值欄', type='dimension', input='8'),
                 dict(id=3, name='板縫', type='dimension', input='2'),
                 dict(id=4, name='宿主高度', type='dimension', input='33')])}])
        self.finish = dict(id=7, name='已確認的天花', boundaryId=1,
            frame=dict(origin=[0, 0, 2500], U='+X', V='+Y', N='+Z'),
            structureSide=1, obstacles=[])
        self.fill = dict(id=9, finishSurfaceId=7, panel=dict(id='x1-board', version=1),
            lengthAlong='v', origin=[x+width-915 if corner.startswith('max') else x,
                                    y+height-1830 if corner.endswith('max') else y], gap=2, pattern='straight',
            threshold=dict(parameterId=90, fieldId=1))
        self.batch('panel-fill', [
            dict(op='put-finish-surface', value=self.finish),
            dict(op='put-panel-fill', value=self.fill),
            dict(op='put-derived-placement', value=dict(id=12, fillId=9, h=33))])
        self.ok('line grid 14 on 12 from-fill 9 main-along v')

    def ok(self, command, bridge=None):
        result = (bridge or self.bridge).command(command)
        self.assertTrue(result.get('ok'), 'X1_FIXTURE_COMMAND: ' + repr(result))
        return result

    def packet(self, command, value, bridge=None):
        path = self.directory / 'request.json'
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
        return (bridge or self.bridge).command(command + ' ' + str(path))

    def batch(self, family, operations):
        result = self.packet(family + '-preview', dict(schema=family + '-transaction/1',
            expectedRevision=self.ok('engineering-read')['revision'], operations=operations))
        self.assertTrue(result.get('ok') and result.get('preview', {}).get('valid'),
                        'X1_FIXTURE_CANDIDATE: ' + repr(result))
        self.ok(family + '-confirm ' + str(result['preview']['token']))

    def state(self):
        return self.ok('dump')['text'], self.ok('engineering-read')['revision'], self.ok('newid')

    def read(self, version=1):
        request = dict(schema='framing-template-read/'+str(version), boundaryId=1)
        if version == 2:
            request['template'] = dict(id='flat-ceiling', version=2, policyFingerprint=POLICY_A)
        result = self.packet('framing-template-read', request)
        self.assertTrue(result.get('ok'), 'X1_READ_AVAILABLE: ' + repr(result))
        return result

    def request(self, version=1):
        read = self.read(version)
        return dict(schema='framing-template-generate/1', expectedRevision=read['revision'],
            contextKey=read['contextKey'], definitionFingerprint=read['definitionFingerprint'],
            boundaryId=1, on=1, template=dict(id='flat-ceiling', version=version, policyFingerprint=POLICY if version == 1 else POLICY_A),
            parameters=copy.deepcopy(PARAMETERS), layout=dict(corner='min-min', lengthAlong='v'),
            material=dict(boundary='rc', timber='literal'),
            sources=dict(panel=dict(id='x1-board', version=1), threshold=dict(parameterId=90, fieldId=1)),
            existing=copy.deepcopy(EXISTING))

    def accepted(self):
        result = self.packet('framing-template-preview', self.request())
        self.assertTrue(result.get('ok') and result.get('preview', {}).get('valid'),
                        'X1_R02_R03_REUSES_CHAIN: ' + repr(result))
        self.assertEqual(EXISTING, result['preview'].get('existing'), 'X1_NATIVE_ACKNOWLEDGES_EXPLICIT_CHAIN')
        return result

    def terminal(self, result, action):
        return self.ok('framing-template-' + action + ' ' + str(result['preview']['token']) + ' ' + result['ownerKey'])

    @staticmethod
    def chain(scene):
        return '\n'.join(line for line in scene.splitlines() if line.startswith(
            ('finish-surface ', 'panel-fill ', 'derived-placement ', 'grid ')))

    def test_read_lists_typed_existing_chain_without_guessing(self):
        before = self.state()
        expected = dict(EXISTING, on=1, sources=dict(panel=self.fill['panel'], threshold=self.fill['threshold']))
        self.assertIn(expected, self.read()['source'].get('existing', []), 'X1_EXISTING_CHAIN_IS_EXPLICIT_CHOICE')
        self.assertEqual(before, self.state(), 'X1_READ_ZERO_WRITE')

    def test_confirm_preserves_chain_oracle_and_one_history_step(self):
        before = self.state()
        result = self.accepted()
        self.assertEqual(before, self.state(), 'X1_PREVIEW_ZERO_WRITE')
        oracle = self.oracle.build({'outer': [[0, 0], [3740, 0], [3740, 2000], [0, 2000]]},
            {'A': 'x', 'a_start': 'min', 'b_start': 'min'},
            {'P': 915, 'L': 1830, 'gap': 2, 'w': 27, 'M': 367, 'X': 8, 'min_piece': 27})
        self.assertEqual([], self.oracle.check(oracle,
            {'P': 915, 'L': 1830, 'gap': 2, 'w': 27, 'M': 367, 'X': 8, 'min_piece': 27}))
        expected = sorted((m['kind'] + (':' + m['role'] if m['kind'] == 'secondary' else ''),
                           tuple(m['rect']), max(m['rect'][2]-m['rect'][0], m['rect'][3]-m['rect'][1])) for m in oracle['timbers'])
        actual = result['preview']['members']
        self.assertEqual(expected, sorted((m['kind'], tuple(m['rect']), m['length']) for m in actual),
                         'X1_UNCHANGED_INDEPENDENT_ORACLE')
        self.assertTrue(all(m['geometry']['surface'] == 12 for m in actual), 'X1_USES_EXISTING_HOST_ID')
        done = self.terminal(result, 'confirm')
        self.assertTrue(done['history_changed'])
        self.assertEqual(int(before[1])+1, int(done['revision']), 'X1_EXACTLY_ONE_REVISION')
        after = self.ok('dump')['text']
        self.assertEqual(self.chain(before[0]), self.chain(after), 'X1_R02_CHAIN_BYTES_PRESERVED')
        self.assertEqual(len(actual), len(self.ok('references')['timbers']), 'X1_ALL_MEMBERS_FORMAL')
        self.ok('line undo')
        self.assertEqual(before[0], self.ok('dump')['text'], 'X1_UNDO_REMOVES_ONLY_FRAMING')
        self.ok('line redo')
        self.assertEqual(after, self.ok('dump')['text'], 'X1_REDO_EXACT')

    def test_cancel_and_rejected_retry_preserve_world_ids_and_history(self):
        before = self.state()
        result = self.accepted()
        self.terminal(result, 'cancel')
        self.assertEqual(before, self.state(), 'X1_CANCEL_ZERO_WRITE')
        retry = self.accepted()
        self.assertEqual(result['preview']['members'], retry['preview']['members'], 'X1_CANCEL_CONSUMES_NO_IDS')
        self.terminal(retry, 'cancel')
        self.ok('line undo')
        self.assertNotIn('grid 14 on 12 ', self.ok('dump')['text'], 'X1_CANCEL_ADDS_NO_HISTORY')
        self.ok('line redo')
        self.assertEqual(before[0], self.ok('dump')['text'])

    def test_beam_template_never_offers_or_accepts_existing_chain(self):
        # Merge with W7 (#511): X1 reuse is defined for flat-ceiling/1 and /2 only. The
        # complete (id, version) dispatch must not route /7 through the reuse branch.
        before = self.state()
        template = dict(id='flat-ceiling', version=7, policyFingerprint=POLICY_BEAM)
        request = self.request()
        read = self.packet('framing-template-read', dict(schema='framing-template-read/7', boundaryId=1, template=template))
        self.assertTrue(read.get('ok'), 'X1_BEAM_READ_AVAILABLE: ' + repr(read))
        self.assertNotIn('existing', read['source'], 'X1_BEAM_READ_OFFERS_NO_EXISTING_CHAIN')
        request.update(expectedRevision=read['revision'], contextKey=read['contextKey'],
                       definitionFingerprint=read['definitionFingerprint'], template=template)
        request['sources']['obstacles'] = []
        result = self.packet('framing-template-preview', request)
        self.assertFalse(result.get('ok'), 'X1_BEAM_TEMPLATE_REFUSES_EXISTING_BY_NAME: ' + repr(result))
        self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'), 'X1_BEAM_TEMPLATE_REFUSES_EXISTING_BY_NAME: ' + repr(result))
        self.assertIn('flat-ceiling/7', result.get('error', ''), 'X1_BEAM_TEMPLATE_REFUSES_EXISTING_BY_NAME')
        self.assertEqual(before, self.state(), 'X1_BEAM_EXISTING_ZERO_WRITE')

    def test_incompatible_existing_definitions_are_actionable_zero_write(self):
        cases = [('gap', lambda r: r['parameters'].update(gap=4)),
                 ('origin', lambda r: r['layout'].update(corner='max-min')),
                 ('threshold', lambda r: r['sources']['threshold'].update(fieldId=2)),
                 ('depth', lambda r: r['parameters'].update(timberDepth=34)),
                 ('axis', lambda r: r['layout'].update(lengthAlong='u'))]
        for label, change in cases:
            with self.subTest(label=label):
                request = self.request()
                change(request)
                before = self.state()
                result = self.packet('framing-template-preview', request)
                self.assertFalse(result.get('ok'), 'X1_MISMATCH_MUST_REJECT: ' + label)
                self.assertEqual('EXISTING_LAYOUT_MISMATCH', result.get('code'),
                                 'X1_MISMATCH_IS_NOT_SCHEMA_ERROR: ' + repr(result))
                self.assertIn('鋪排', result.get('error', ''), 'X1_MISMATCH_LOCATION')
                self.assertIn('重新', result.get('error', ''), 'X1_MISMATCH_RECOVERY')
                self.assertEqual(before, self.state(), 'X1_MISMATCH_ZERO_WRITE')

    def test_narrow_existing_chain_rejects_incompatible_layout_or_content(self):
        cases = [
            ('X1_PANEL_VERSION', 'EXISTING_LAYOUT_MISMATCH'),
            ('X1_FINISH_OBSTACLES', 'EXISTING_LAYOUT_MISMATCH'),
            ('X1_FRAME_AXES', 'EXISTING_LAYOUT_MISMATCH'),
            ('X1_STAGGER', 'EXISTING_LAYOUT_MISMATCH'),
            ('X1_GRID_MAIN_ALONG', 'EXISTING_LAYOUT_MISMATCH'),
            ('X1_SECOND_FINISH', 'EXISTING_LAYOUT_MISMATCH'),
            ('X1_SECOND_FILL', 'EXISTING_LAYOUT_MISMATCH'),
            ('X1_HOST_GUIDE', 'EXISTING_CONTENT'),
        ]
        for case, code in cases:
            with self.subTest(case=case):
                self.seed()
                if case == 'X1_PANEL_VERSION':
                    self.batch('engineering', [dict(op='publish-material', value=dict(
                        id='x1-board', version=2, kind='panel', name='等尺寸新版本',
                        width=915, length=1830, thickness='6'))])
                elif case == 'X1_FINISH_OBSTACLES':
                    # A real typed obstacle, outside the room: no clipping or origin change.
                    self.ok('line column 20 at 5000 5000 size 100 100 z 2400 2700')
                    before = self.state()
                    unlisted = self.packet('framing-template-preview', self.request())
                    self.assertIs(unlisted.get('ok'), False, 'X1_WORLD_RC_STILL_REJECTS')
                    self.assertEqual('UNSUPPORTED_SCOPE', unlisted.get('code'), 'X1_UNLISTED_RC_SCOPE')
                    self.assertEqual(before, self.state(), 'X1_UNLISTED_RC_ZERO_WRITE')
                    self.batch('panel-fill', [dict(op='put-finish-surface',
                        value=dict(self.finish, obstacles=['c20']))])
                elif case == 'X1_FRAME_AXES':
                    self.batch('panel-fill', [dict(op='put-finish-surface', value=dict(
                        self.finish, frame=dict(self.finish['frame'], U='+Z', V='+X', N='+Y')))])
                elif case == 'X1_STAGGER':
                    self.batch('panel-fill', [dict(op='put-panel-fill', value=dict(
                        self.fill, pattern='stagger', stagger=dict(axis='u', value=100)))])
                elif case == 'X1_GRID_MAIN_ALONG':
                    # Only the grid changes; the fill and the request still both use v.
                    self.ok('line grid 14 on 12 from-fill 9 main-along u')
                elif case == 'X1_SECOND_FINISH':
                    self.batch('panel-fill', [dict(op='put-finish-surface', value=dict(self.finish, id=8))])
                elif case == 'X1_SECOND_FILL':
                    self.batch('panel-fill', [dict(op='put-panel-fill', value=dict(self.fill, id=10))])
                elif case == 'X1_HOST_GUIDE':
                    self.ok('line guide 19 12 v grid:14:u:0')

                request = self.request()  # Fresh fingerprint of the modified world, not a stale request.
                if case == 'X1_PANEL_VERSION':
                    request['sources']['panel']['version'] = 2
                before = self.state()
                result = self.packet('framing-template-preview', request)
                self.assertEqual(before, self.state(), case + '_ZERO_WRITE')
                self.assertIs(result.get('ok'), False, case + '_REJECT')
                self.assertEqual(code, result.get('code'), case + '_CODE: ' + repr(result.get('error')))
                self.assertNotIn('preview', result, case + '_NO_CANDIDATE')

    def test_second_main_grid_on_host_is_rejected_before_framing(self):
        before = self.state()
        result = self.bridge.command('line grid 15 on 12 u 100 200')
        self.assertIs(result.get('ok'), False, 'X1_SECOND_GRID_REJECT')
        preview = result['preview']
        self.assertIs(preview['valid'], False, 'X1_SECOND_GRID_NOT_CONFIRMABLE')
        self.assertTrue(any('一面一格' in row['actual'] for row in preview['violations']),
                        'X1_SECOND_GRID_ONE_PER_HOST: ' + repr(preview['violations']))
        self.ok('line cancel-preview')
        self.assertEqual(before, self.state(), 'X1_SECOND_GRID_ZERO_WRITE')

    def test_forged_host_and_grid_ids_do_not_retarget(self):
        for field, value in [('fillId', 1234), ('hostId', 1), ('gridId', 1234)]:
            with self.subTest(field=field):
                request = self.request()
                request['existing'][field] = value
                before = self.state()
                result = self.packet('framing-template-preview', request)
                self.assertFalse(result.get('ok'), 'X1_FORGED_CHAIN_REJECTED')
                self.assertEqual('EXISTING_SOURCE_MISMATCH', result.get('code'), 'X1_NO_ID_GUESSING: ' + repr(result))
                self.assertEqual(before, self.state(), 'X1_FORGED_CHAIN_ZERO_WRITE')

    def test_existing_objects_from_different_chains_do_not_retarget(self):
        self.batch('panel-fill', [dict(op='put-panel-fill', value=dict(self.fill, id=10)),
            dict(op='put-derived-placement', value=dict(id=13, fillId=10, h=33))])
        self.ok('line grid 15 on 13 from-fill 10 main-along v')
        for field, value in [('fillId', 10), ('hostId', 13), ('gridId', 15)]:
            with self.subTest(field=field):
                request = self.request()
                request['existing'][field] = value
                before = self.state()
                result = self.packet('framing-template-preview', request)
                self.assertFalse(result.get('ok'), 'X1_EXISTING_BUT_DIFFERENT_CHAIN')
                self.assertEqual('EXISTING_SOURCE_MISMATCH', result.get('code'),
                                 'X1_TYPED_CHAIN_RELATIONS: ' + repr(result))
                self.assertEqual(before, self.state(), 'X1_CROSS_CHAIN_ZERO_WRITE')

    def test_equal_values_do_not_erase_source_types(self):
        cases = [
            ('gap', dict(op='put-panel-fill', value=dict(self.fill, gap=dict(parameterId=90, fieldId=3))),
                    dict(op='put-panel-fill', value=self.fill)),
            ('height', dict(op='put-derived-placement', value=dict(id=12, fillId=9,
                          h=dict(kind='parameter', parameterId=90, fieldId=4))),
                       dict(op='put-derived-placement', value=dict(id=12, fillId=9, h=33)))
        ]
        for label, change, restore in cases:
            with self.subTest(source=label):
                self.batch('panel-fill', [change])
                before = self.state()
                result = self.packet('framing-template-preview', self.request())
                try:
                    self.assertFalse(result.get('ok'), 'X1_EQUAL_VALUE_IS_NOT_SAME_SOURCE: ' + label)
                    self.assertEqual('EXISTING_LAYOUT_MISMATCH', result.get('code'),
                                     'X1_SOURCE_TYPE_GUARD: ' + repr(result))
                    self.assertEqual(before, self.state(), 'X1_SOURCE_TYPE_ZERO_WRITE')
                finally:
                    if result.get('ok') and result.get('preview', {}).get('token'):
                        self.terminal(result, 'cancel')
                    self.batch('panel-fill', [restore])

    def test_versions_translated_rooms_and_all_start_corners_match_oracle(self):
        parameters = dict(P=915, L=1830, gap=2, w=27, M=367, X=8, min_piece=27)
        for version, height, x, y in [(1, 2000, -1200, 3300), (2, 3301, 300, -900)]:
            for corner in ('min-min', 'max-min', 'min-max', 'max-max'):
                with self.subTest(version=version, corner=corner):
                    self.seed(3740, height, x, y, corner)
                    request = self.request(version)
                    request['layout']['corner'] = corner
                    before = self.state()
                    result = self.packet('framing-template-preview', request)
                    self.assertTrue(result.get('ok'), 'X1_SIGNED_ORIGIN_CANDIDATE: ' + repr(result))
                    a, b = corner.split('-')
                    oracle = self.oracle.build(dict(outer=[[x,y],[x+3740,y],[x+3740,y+height],[x,y+height]]),
                        dict(A='x', a_start=a, b_start=b), parameters)
                    self.assertEqual([], self.oracle.check(oracle, parameters), 'X1_INDEPENDENT_GEOMETRY_CHECK')
                    expected = sorted((m['kind']+(':'+m['role'] if m['kind']=='secondary' else ''),
                                       tuple(m['rect'])) for m in oracle['timbers'])
                    preview = result['preview']
                    self.assertEqual(expected, sorted((m['kind'],tuple(m['rect'])) for m in preview['members']),
                                     'X1_ALL_CORNERS_EXACT_ORACLE')
                    self.assertTrue(all(m['geometry']['surface']==12 for m in preview['members']),
                                    'X1_SIGNED_GRID_STAYS_ON_EXISTING_HOST')
                    self.assertEqual(EXISTING, preview['existing'])
                    if version == 2:
                        self.assertEqual(request['template'], preview['template'], 'X1_IMMUTABLE_VERSION_ECHO')
                    self.terminal(result, 'cancel')
                    self.assertEqual(before, self.state(), 'X1_ALL_CORNERS_CANCEL_ZERO_WRITE')

    def test_source_frame_side_and_existing_members_are_not_overwritten(self):
        for label, operation in [('frame', dict(op='put-finish-surface', value=dict(self.finish,
                                    frame=dict(self.finish['frame'], origin=[0, 0, 2400])))),
                                 ('side', dict(op='put-finish-surface', value=dict(self.finish, structureSide=-1)))]:
            with self.subTest(label=label):
                self.batch('panel-fill', [operation])
                before = self.state()
                result = self.packet('framing-template-preview', self.request())
                self.assertFalse(result.get('ok'), 'X1_FRAME_SIDE_REJECTED')
                self.assertEqual('EXISTING_LAYOUT_MISMATCH', result.get('code'), 'X1_FRAME_SIDE_DIAG: ' + repr(result))
                self.assertEqual(before, self.state(), 'X1_FRAME_SIDE_ZERO_WRITE')
                self.batch('panel-fill', [dict(op='put-finish-surface', value=self.finish)])
        first = self.accepted()
        self.terminal(first, 'confirm')
        before = self.state()
        repeated = self.packet('framing-template-preview', self.request())
        self.assertFalse(repeated.get('ok'), 'X1_NO_DUPLICATE_MEMBERS')
        self.assertEqual('EXISTING_CONTENT', repeated.get('code'))
        self.assertEqual(before, self.state(), 'X1_DUPLICATE_ZERO_WRITE')

    def test_cold_replay_is_exact_without_generator(self):
        result = self.accepted()
        self.terminal(result, 'confirm')
        scene = self.ok('dump')['text']
        refs = self.ok('references')
        path = self.directory / 'reopen.scene'
        path.write_bytes(scene.encode('utf-8'))
        with BridgeSession(self.binary, cwd=self.directory) as cold:
            self.ok('reset', cold)
            self.ok('loadfile ' + str(path), cold)
            self.assertEqual(scene, self.ok('dump', cold)['text'], 'X1_COLD_SCENE_BYTES')
            self.assertEqual(refs['timbers'], self.ok('references', cold)['timbers'], 'X1_COLD_TIMBER_VALUES')
            read = self.packet('framing-template-read', dict(schema='framing-template-read/1', boundaryId=1), cold)
            self.assertEqual(0, read['generatorInvocations'], 'X1_COLD_NO_TEMPLATE_RUN')


class ExistingFillTransport(unittest.TestCase):
    def test_optional_chain_roundtrips_exactly_and_malformed_chain_never_reaches_native(self):
        spec = importlib.util.spec_from_file_location('x1_transport', ROOT / 'geometry-web/framing_template_transport.py')
        transport = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(transport)
        value = dict(schema='framing-template-generate/1', boundaryId=1, on=1,
            contextKey='c'*64, definitionFingerprint='d'*64, expectedRevision='4',
            template={}, parameters={}, layout={}, material={}, sources={}, existing=dict(EXISTING))
        calls = []
        def ask(command):
            calls.append(json.loads(Path(command.split(' ', 1)[1]).read_text(encoding='utf-8')))
            return b'{"ok":true}'
        result = json.loads(transport.request(json.dumps(value).encode(), ask, mode='preview'))
        self.assertTrue(result['ok'], 'X1_TRANSPORT_PRESERVES_EXPLICIT_CHAIN: ' + repr(result))
        self.assertEqual([value], calls, 'X1_TRANSPORT_HAS_NO_SOURCE_REWRITE')
        for bad in [None, {}, dict(EXISTING, extra=1), dict(EXISTING, gridId=True),
                    dict(EXISTING, hostId=-1), dict(EXISTING, fillId=4294967296)]:
            request = dict(value, existing=bad)
            result = json.loads(transport.request(json.dumps(request).encode(), ask, mode='preview'))
            self.assertFalse(result['ok'], 'X1_TRANSPORT_REJECTS_MALFORMED_CHAIN')
            self.assertEqual(1, len(calls), 'X1_BAD_TRANSPORT_ZERO_NATIVE_CALLS')


if __name__ == '__main__':
    unittest.main(verbosity=2)
