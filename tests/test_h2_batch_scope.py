"""H2 real batch source combinations, unified oracle, resource and owner boundaries.

The five negative combinations first prove the exact single-face request is
valid on the same native world. They retain its complete source fields in a
real batch request; no unsupported-version-only probe stands in for geometry.
"""
from copy import deepcopy
import importlib
import json
import os
from pathlib import Path
import re
import unittest

from r03_composition.api import evaluate
from r03_composition.cases import base_case, hole, room


class H2BatchScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ.get('GEOMETRY_TEST_BRIDGE')
        if not cls.executable or not Path(cls.executable).is_file():
            raise RuntimeError('H2_BATCH_NATIVE_BRIDGE_REQUIRED')

    def harness(self, module_name, class_name):
        module = importlib.import_module(module_name)
        cls = getattr(module, class_name)
        cls.setUpClass()
        value = cls('runTest')
        value._testMethodName = self._testMethodName
        self.addCleanup(value.doCleanups)
        value.setUp()
        return value

    def batch_harness(self):
        return self.harness('test_framing_template_batch', 'FramingTemplateBatch')

    def reject_shape(self, h, request_factory, marker, oracle_case):
        # Use two actual boundary/frame sources. The unsupported shape is first
        # so the old rectangle rule that rejects a world containing RC objects
        # cannot falsely make the plain second face the culprit.
        h.ok('line surface 2 origin 8000 0 2500 u +x v +y outline '
             '0,0 3740,0 3740,2000 0,2000')
        single = request_factory()
        supported = h.packet('framing-template-preview', single)
        self.assertTrue(supported.get('ok') and supported.get('preview', {}).get('valid'),
                        marker + '_EXACT_SINGLE_INPUT_VALID: ' + repr(supported))
        expected = evaluate(oracle_case)
        self.assertEqual('geometry_ok', expected['status'], marker + '_MAIN_UNIFIED_SINGLE_CASE')
        self.assertFalse(expected['product_authorized'], marker + '_RESEARCH_NOT_BATCH_PERMISSION')
        self.assertEqual([], expected['independent_failures'], marker + '_UNIFIED_INDEPENDENT_CHECK')
        self.assertEqual(oracle_case['room']['outer'], h.read()['source']['outer'],
                         marker + '_ORACLE_REAL_NATIVE_OUTER')
        self.assertEqual(oracle_case['layout'], single['layout'], marker + '_ORACLE_REAL_NATIVE_LAYOUT')
        def members(rows):
            return sorted((m['kind'].split(':')[0], m['role'], tuple(m['rect']), m['length'])
                          for m in rows)
        self.assertEqual(members(expected['members']), members(supported['preview']['members']),
                         marker + '_UNIFIED_EVERY_REAL_SINGLE_MEMBER')
        cancelled = h.ok('framing-template-cancel ' + str(supported['preview']['token']) + ' ' + supported['ownerKey'])
        self.assertTrue(cancelled.get('cancelled'), marker + '_SINGLE_CANDIDATE_RELEASED')
        h.ok('line spec h2_batch_redo 37')
        h.ok('line undo')
        single = request_factory()  # exact current seal after the undo
        face = {k: deepcopy(v) for k, v in single.items()
                if k not in ('schema', 'expectedRevision', 'contextKey', 'definitionFingerprint')}
        plain = {k: deepcopy(face[k]) for k in ('parameters', 'layout', 'material')}
        plain.update(boundaryId=2, on=2,
                     template={'id':'flat-ceiling','version':1,
                               'policyFingerprint':'21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83'},
                     sources={k:deepcopy(single['sources'][k]) for k in ('panel','threshold')})
        plain['layout'] = {'corner':'min-min','lengthAlong':'v'}
        request = {'schema':'framing-template-batch-generate/1',
                   **{k:single[k] for k in ('expectedRevision','contextKey','definitionFingerprint')},
                   'faces':[face, plain]}
        before, identity = h.snapshot(), h.ok('identity-read')
        result = h.packet('framing-template-batch-preview', request)
        self.assertFalse(result.get('ok'), marker + '_WHOLE_BATCH_REFUSED')
        self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'), marker + '_EXPLICIT_FINITE_SCOPE: ' + repr(result))
        self.assertTrue(isinstance(result.get('error'), str) and result['error'].strip(),
                        marker + '_ACTIONABLE_MESSAGE')
        self.assertNotIn('ownerKey', result, marker + '_NO_OWNER')
        self.assertIsNone(result['preview']['token'], marker + '_NO_CANDIDATE_TOKEN')
        self.assertIs(result['preview']['valid'], False, marker + '_NO_PARTIAL_CANDIDATE')
        self.assertIs(result['history_changed'], False, marker + '_NO_HISTORY_CHANGE')
        self.assertEqual(0, result.get('preview', {}).get('failedFace'), marker + '_FAILED_FACE_EXACT')
        rows = result['preview']['faces']
        self.assertEqual([(0,1,1),(1,2,2)], [(r['index'],r['boundaryId'],r['on']) for r in rows], marker + '_SOURCE_ROW_ALIGNMENT')
        self.assertEqual('UNSUPPORTED_SCOPE', rows[0]['code'], marker + '_SHAPE_ROW_DIAGNOSIS')
        self.assertEqual(before, h.snapshot(), marker + '_WORLD_REVISION_NEWID_ZERO_WRITE')
        self.assertEqual(identity, h.ok('identity-read'), marker + '_IDENTITY_ZERO_WRITE')
        h.ok('line redo')
        self.assertIn('spec h2_batch_redo 37\n', h.ok('dump')['text'], marker + '_REDO_PRESERVED')

    def test_H2_BATCH_L_actual_six_edge_request_is_not_batch_authority(self):
        h = self.harness('test_framing_template_notch', 'FramingTemplateNotch')
        h.polygon()
        case = base_case()
        case['room']['outer'] = room('L', 3740, 3301)
        case['policies'].update(seam_retreat='none', r_butt=False)
        self.reject_shape(h, h.request, 'H2_BATCH_L', case)

    def test_H2_BATCH_RBUTT_actual_shifted_request_is_not_batch_authority(self):
        h = self.harness('test_framing_template_rbutt', 'FramingTemplateRbutt')
        case = base_case(3709, 2000)
        case['policies'].update(seam_retreat='none', r_butt=True)
        self.reject_shape(h, h.request, 'H2_BATCH_RBUTT', case)

    def test_H2_BATCH_HOLE_actual_key_and_classification_are_not_batch_authority(self):
        h = self.harness('test_framing_openings', 'FramingOpeningsNative')
        h.surface([200,500,280,580])
        case = base_case()
        case['policies'].update(seam_retreat='none', r_butt=False)
        case['obstacles'] = [hole('light_recessed', [200, 500, 280, 580])]
        self.reject_shape(h, lambda:h.request(kind='light_recessed'), 'H2_BATCH_HOLE', case)

    def test_H2_BATCH_BEAM_actual_formal_measured_obstacle_is_not_batch_authority(self):
        module = importlib.import_module('test_r03_beam_native')
        h = self.harness('test_r03_beam_native', 'BeamNative')
        case = module.beam_case()
        h.setup_case(case)
        self.reject_shape(h, h.request, 'H2_BATCH_BEAM', case)

    def test_H2_BATCH_COLUMN_formal_column_world_is_not_batch_authority(self):
        # Replay of H2-06 without H2-05: the single-column generator is not part
        # of this replay and flat-ceiling-rc-column/1 stays disabled. A formal
        # World column is therefore refused by the same single-face scope rule,
        # and the registered (disabled) column identity is refused by the batch
        # tuple whitelist. Neither path may write, plan a token or blame face 1.
        h = self.harness('test_framing_template', 'FramingTemplateHarness')
        h.surface(3740, 3301)
        h.ok('line column 1 at 1200 600 size 450 450 z 0 3000')
        h.ok('line surface 2 origin 8000 0 2500 u +x v +y outline '
             '0,0 3740,0 3740,2000 0,2000')
        single = h.request()
        refused = h.packet('framing-template-preview', single)
        self.assertFalse(refused.get('ok'), 'H2_BATCH_COLUMN_SINGLE_SCOPE_REFUSED: ' + repr(refused))
        self.assertEqual('UNSUPPORTED_SCOPE', refused.get('code'), 'H2_BATCH_COLUMN_SINGLE_CODE: ' + repr(refused))
        face = {k: deepcopy(v) for k, v in single.items()
                if k not in ('schema', 'expectedRevision', 'contextKey', 'definitionFingerprint')}
        plain = {k: deepcopy(face[k]) for k in ('parameters', 'layout', 'material', 'template')}
        plain.update(boundaryId=2, on=2, sources={k: deepcopy(single['sources'][k]) for k in ('panel', 'threshold')})
        recipes = (Path(__file__).resolve().parents[1] / 'geometry-web/framing-recipes.js').read_text(encoding='utf-8')
        column_identity = re.search(r"RC_COLUMN_TEMPLATE=Object\.freeze\(\{id:'(flat-ceiling-rc-column)',version:(\d+),"
                                    r"policyFingerprint:'([0-9a-f]{64})'\}\)", recipes)
        self.assertIsNotNone(column_identity, 'H2_BATCH_COLUMN_REGISTERED_IDENTITY')
        disabled = deepcopy(face)
        disabled['template'] = {'id': column_identity[1], 'version': int(column_identity[2]),
                                'policyFingerprint': column_identity[3]}
        for marker, first in (('H2_BATCH_COLUMN_FORMAL_WORLD', face), ('H2_BATCH_COLUMN_DISABLED_IDENTITY', disabled)):
            request = {'schema': 'framing-template-batch-generate/1',
                       **{k: single[k] for k in ('expectedRevision', 'contextKey', 'definitionFingerprint')},
                       'faces': [first, plain]}
            before, identity = h.snapshot(), h.ok('identity-read')
            result = h.packet('framing-template-batch-preview', request)
            self.assertFalse(result.get('ok'), marker + '_WHOLE_BATCH_REFUSED: ' + repr(result))
            self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'), marker + '_EXPLICIT_FINITE_SCOPE: ' + repr(result))
            self.assertNotIn('ownerKey', result, marker + '_NO_OWNER')
            self.assertIsNone(result['preview']['token'], marker + '_NO_CANDIDATE_TOKEN')
            self.assertIs(result['history_changed'], False, marker + '_NO_HISTORY_CHANGE')
            self.assertEqual(0, result['preview']['failedFace'], marker + '_FAILED_FACE_EXACT')
            self.assertEqual('UNSUPPORTED_SCOPE', result['preview']['faces'][0]['code'], marker + '_ROW_DIAGNOSIS')
            self.assertEqual(before, h.snapshot(), marker + '_WORLD_REVISION_NEWID_ZERO_WRITE')
            self.assertEqual(identity, h.ok('identity-read'), marker + '_IDENTITY_ZERO_WRITE')
        self.assertIn('flat-ceiling/1', result['preview']['faces'][0]['error'], 'H2_BATCH_COLUMN_WHITELIST_MESSAGE')

    def test_H2_BATCH_plain_each_face_matches_every_unified_oracle_member(self):
        h = self.batch_harness()
        pending = h.accepted_batch()
        for index, (face, row) in enumerate(zip([h.face(1),h.face(2)], pending['preview']['faces'])):
            width, height = h.rooms[face['boundaryId']]
            case = base_case(width, height)
            case['layout'] = deepcopy(face['layout'])
            case['policies'].update(seam_retreat='none', r_butt=False, opening_rule='reject',
                                    mark_mode='legacy_common' if face['template']['version']==1 else 'fixed_jig')
            expected = evaluate(case)
            self.assertEqual('geometry_ok', expected['status'], 'H2_BATCH_UNIFIED_VALID_FACE_' + str(index))
            self.assertFalse(expected['product_authorized'], 'H2_BATCH_RESEARCH_NOT_AUTHORITY')
            self.assertEqual([], expected['independent_failures'], 'H2_BATCH_UNIFIED_INDEPENDENT_CHECK')
            def values(rows):
                return sorted((m['kind'].split(':')[0],m['role'],tuple(m['rect']),m['length']) for m in rows)
            self.assertEqual(values(expected['members']), values(row['preview']['members']),
                             'H2_BATCH_UNIFIED_EVERY_MEMBER_FACE_' + str(index))
            by_values = {(m['kind'].split(':')[0],m['role'],tuple(m['rect']),m['length']):m
                         for m in expected['members']}
            for member in row['preview']['members']:
                target = by_values[(member['kind'].split(':')[0],member['role'],tuple(member['rect']),member['length'])]
                rect, heights = target['rect'], (target['z0'], target['z1'])
                wanted = []
                for u in (rect[0],rect[2]):
                    for v in (rect[1],rect[3]):
                        for z in heights:
                            wanted.append((u,v,z) if index==0 else (8000-v,100+u,2800+z-2500))
                g = member['geometry']
                actual = [tuple(g['origin'][axis]+i*g['length']*g['axes'][0][axis]+
                                j*g['A']*g['axes'][1][axis]+k*g['B']*g['axes'][2][axis]
                                for axis in range(3)) for i in (0,1) for j in (0,1) for k in (0,1)]
                self.assertEqual(sorted(wanted),sorted(actual),'H2_BATCH_UNIFIED_EIGHT_NATIVE_VERTICES')
                self.assertEqual((27,33),(member['A'],member['B']),'H2_BATCH_UNIFIED_NATIVE_SECTION')
            along = case['layout']['lengthAlong']
            across = 'v' if along == 'u' else 'u'
            seams = {across: expected['seams_a'], along: expected['seams_b']}
            marks = sorted({m['at'] for m in expected['members']
                            if m['kind'] == 'secondary' and m.get('mark_role') == 'mark'})
            self.assertEqual(seams, row['preview']['seams'], 'H2_BATCH_UNIFIED_EVERY_SEAM')
            self.assertEqual(marks, row['preview']['marks'], 'H2_BATCH_UNIFIED_EVERY_MARK')
        self.assertTrue(h.terminal_batch(pending, cancel=True)['cancelled'])

    def test_H2_BATCH_native_read_names_all_limited_resources_without_single_wire_changes(self):
        h = self.batch_harness()
        before = h.full_state()
        read = h.cmd('framing-template-batch-read')
        self.assertTrue(read.get('ok'), 'H2_BATCH_NATIVE_CAPACITY_READ: ' + repr(read))
        self.assertEqual('framing-template-batch-read/1', read['schema'])
        self.assertEqual(['flat-ceiling/1','flat-ceiling/2'], read['templates'])
        self.assertEqual([1,2], read['boundaries'])
        self.assertEqual({'timbers','guides','placements','grids','finishSurfaces','panelFills','derivedPlacements','namedValues'}, set(read['resources']))
        self.assertEqual(512, read['resources']['timbers']['limit'])
        self.assertEqual(0, read['resources']['timbers']['used'])
        self.assertEqual(2, read['resources']['placements']['used'])
        self.assertEqual(read['maxFaces'], read['resources']['placements']['limit'])
        self.assertTrue(all(type(v['used']) is int and type(v['limit']) is int and 0<=v['used']<=v['limit'] for v in read['resources'].values()), 'H2_BATCH_NATIVE_RESOURCE_CONTRACT')
        self.assertEqual(before, h.full_state(), 'H2_BATCH_CAPACITY_READ_ZERO_WRITE')
        self.assertNotIn('resources', h.read(), 'H2_BATCH_LEGACY_SINGLE_READ_UNCHANGED')

    def test_H2_BATCH_transport_forwards_seventeen_rows_to_native_authority(self):
        h = self.batch_harness()
        transport = h.transport()
        request = h.batch_request([h.face(1)]*17)
        body = json.dumps(request).encode()
        calls = []
        def ask(command):
            calls.append(command)
            self.assertEqual(body, Path(command.partition(' ')[2]).read_bytes(), 'H2_BATCH_FORWARD_EXACT_JSON')
            return json.dumps(h.cmd(command)).encode()
        before = h.full_state()
        reply = json.loads(transport.request(body, ask, mode='preview'))
        self.assertEqual(1, len(calls), 'H2_BATCH_NO_PYTHON_SIXTEEN_AUTHORITY')
        self.assertFalse(reply.get('ok'))  # native count/duplicate rule still applies
        self.assertIn(reply.get('code'), ('SCHEMA','DUPLICATE_BOUNDARY'))
        self.assertEqual(before, h.full_state(), 'H2_BATCH_FORWARDED_REFUSAL_ZERO_WRITE')

    def reverse_owner(self, timber=False):
        h = self.batch_harness()
        if timber:
            h.ok('line surface 3 origin 20000 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000')
            h.ok('line timber 100 27 33 role boundary')
            h.ok('line place 100 on 3 at-face e0 +u +n')
        h.ok('line spec h2_batch_reverse_redo 43')
        h.ok('line undo')
        revision = h.ok('engineering-read')['revision']
        request = ({'schema':'timber-edit-transaction/1','expectedRevision':str(revision),'boundaryId':3,
                    'operations':[{'op':'update-timber-fields','id':100,'fields':{'B':{'mode':'direct','value':34}}}]} if timber else
                   {'schema':'engineering-transaction/1','expectedRevision':revision,
                    'operations':[{'op':'put-parameter','value':{'id':92,'name':'H2 pending owner','fields':[{'id':1,'name':'X','type':'dimension','input':'17'}]}}]})
        route = 'timber-edit' if timber else 'engineering'
        owned = h.packet(route+'-preview', request)
        self.assertTrue(owned.get('ok') and owned.get('preview',{}).get('valid'), 'H2_BATCH_REVERSE_VALID_OWNER')
        before = h.full_state()
        reply = h.batch()
        self.assertEqual('PENDING', reply.get('code'), 'H2_BATCH_REVERSE_OWNER_PENDING')
        self.assertEqual(before, h.full_state(), 'H2_BATCH_REVERSE_OWNER_ZERO_WRITE')
        self.assertTrue(h.ok(route+'-cancel '+str(owned['preview']['token'])).get('cancelled'), 'H2_BATCH_ORIGINAL_OWNER_STILL_CANCELLABLE')
        self.assertEqual(before, h.full_state(), 'H2_BATCH_REVERSE_CANCEL_ZERO_WRITE')
        h.ok('line redo')
        self.assertIn('spec h2_batch_reverse_redo 43\n', h.ok('dump')['text'], 'H2_BATCH_REVERSE_OWNER_REDO_PRESERVED')

    def test_H2_BATCH_engineering_pending_blocks_batch_and_preserves_redo(self):
        self.reverse_owner()

    def test_H2_BATCH_timber_pending_blocks_batch_and_preserves_redo(self):
        self.reverse_owner(timber=True)


if __name__ == '__main__':
    unittest.main()
