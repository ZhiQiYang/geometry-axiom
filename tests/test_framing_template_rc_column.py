"""X5 actual native/transport slice: N1 input, frozen G and ordinary D7.

No product code generates expected values. Original G construction and its
separate checker are test-only. These tests do not claim a Chromium result.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from test_framing_template import FramingTemplateHarness, PARAMETERS
from test_timber_edit import Session

ROOT = Path(__file__).resolve().parents[1]
POLICY = 'c168340bcb42fda02fc7b5207db0e33ee08a5d404153b731a5e568ed9091dbbf'
TEMPLATE = {'id': 'flat-ceiling-rc-column', 'version': 1, 'policyFingerprint': POLICY}
VALUES = {'x': 1200, 'y': 600, 'width': 450, 'depth': 450, 'bottom': 0, 'top': 3000, 'height': 3000}


def n1_input(values=None, context=None, target='c1'):
    request = {'values': values or VALUES, 'target': target}
    if context is not None:
        request['context'] = context
    child = subprocess.run(['node', str(ROOT / 'tests/fixtures/r03_rc_column_input.cjs')],
                           input=json.dumps(request), capture_output=True, text=True, timeout=30)
    if child.returncode:
        raise AssertionError('X5_REAL_N1_FIXTURE: ' + child.stderr)
    return json.loads(child.stdout)


def g_result(case):
    path = ROOT / 'tests/r03_rc_column_oracle/api.py'
    spec = importlib.util.spec_from_file_location('x5_g_reference', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.evaluate(case)


class FramingRcColumnHarness(FramingTemplateHarness):
    def setUp(self):
        super().setUp()
        self.boundary = 1
        self.surface(3740, 3301)
        self.values = deepcopy(VALUES)
        self.put_column()

    def put_column(self):
        v = self.values
        return self.ok(f'line column 1 at {v["x"]} {v["y"]} size {v["width"]} {v["depth"]} z {v["bottom"]} {v["top"]}')

    def read(self):
        result = self.packet('framing-template-read', {'schema': 'framing-template-read/2',
                             'boundaryId': self.boundary, 'template': TEMPLATE})
        self.assertTrue(result.get('ok'), 'X5_NATIVE_RC_ENTRY: ' + repr(result))
        self.assertEqual('framing-template-read-result/2', result['schema'])
        return result

    def request(self, read=None, corner='min-min', along='v', parameters=None):
        read = read or self.read()
        value = FramingTemplateHarness.request(self, read, corner, along, parameters)
        value['boundaryId'] = self.boundary
        value['on'] = self.boundary
        value['template'] = deepcopy(TEMPLATE)
        defaults = value['parameters']
        starts = corner.split('-')
        context = {'outer': read['source']['outer'],
                   'layout': {'A': 'x' if along == 'v' else 'y',
                              'a_start': starts[0 if along == 'v' else 1],
                              'b_start': starts[1 if along == 'v' else 0]},
                   'params': {'P': defaults['panelWidth'], 'L': defaults['panelLength'],
                              'gap': defaults['gap'], 'w': defaults['timberWidth'],
                              'h': defaults['timberDepth'], 't': 6,
                              'M': defaults['maxSecondarySpacing'], 'X': 8, 'min_piece': 27},
                   'ceiling_z': 2500}
        value['sources']['rc'] = n1_input(self.values, context)
        return value

    def accepted(self, marker='X5_NATIVE_COMPLETE_COLUMN', **kwargs):
        return super().accepted(marker, **kwargs)

    def assert_every_member(self, value, request):
        expected = g_result(request['sources']['rc']['adapter']['input'])
        self.assertEqual('geometry_ok', expected['status'], 'X5_G_ORIGINAL_GEOMETRY')
        self.assertEqual([], expected['independent_failures'], 'X5_G_INDEPENDENT_CHECKER')
        def key(row):
            kind = row['kind'].split(':')[0]
            return kind, row['role'], tuple(row['rect']), row['length']
        self.assertEqual(sorted(key(row) for row in expected['members']),
                         sorted(key(row) for row in value['preview']['members']),
                         'X5_G_EVERY_MEMBER_KIND_ROLE_RECT_LENGTH')
        p = value['preview']
        self.assertEqual(TEMPLATE, p['template'], 'X5_IMMUTABLE_COLUMN_IDENTITY')
        self.assertEqual(request['sources'], p['sources'], 'X5_N1_SOURCE_PIN_ECHO')
        self.assertRegex(p['definitionFingerprint'], r'^[0-9a-f]{64}$')
        self.assertTrue(p['supportComplete'] and all(row['supported'] for row in p['support']), 'X5_R43_FULL_SUPPORT')
        for row in p['members']:
            geo = row['geometry']
            self.assertEqual((27, 33, '+n'), (geo['A'], geo['B'], geo['side']), 'X5_D7_SECTION')
            vertices = [[geo['origin'][d] + i * geo['length'] * geo['axes'][0][d]
                         + j * 27 * geo['axes'][1][d] + k * 33 * geo['axes'][2][d]
                         for d in range(3)] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
            bounds = [min(v[d] for v in vertices) for d in range(3)] + [max(v[d] for v in vertices) for d in range(3)]
            self.assertEqual([row['rect'][0], row['rect'][1], 2506, row['rect'][2], row['rect'][3], 2539], bounds,
                             'X5_NATIVE_EIGHT_VERTICES_R41_LAYERS')
        return expected

class FramingRcColumnNative(FramingRcColumnHarness):
    def test_X5_N01_named_identity_and_current_native_column_read(self):
        before = self.snapshot()
        read = self.read()
        self.assertEqual(TEMPLATE, {key: read['generator'][key] for key in TEMPLATE})
        self.assertEqual([{'id': 1, 'rect': [1200, 600, 1650, 1050], 'bottom_z': 0, 'top_z': 3000}],
                         read['sources']['columns'], 'X5_CURRENT_NATIVE_COLUMN_FACTS')
        self.assertEqual(before, self.snapshot(), 'X5_READ_ZERO_WRITE')
        header = (ROOT / 'geometry-templates/woodworking/native/flat_ceiling_rc_column.h').read_text()
        descriptor = re.search(r'#define WOOD_FLAT_RC_COLUMN_POLICY_DESCRIPTOR "([^"\n]+)"', header).group(1)
        self.assertEqual(POLICY, hashlib.sha256(descriptor.encode()).hexdigest(), 'X5_POLICY_RECOMPUTABLE')

    def test_X5_N02_every_member_g_oracle_and_native_vertices(self):
        request = self.request()
        value = self.packet('framing-template-preview', request)
        self.assertTrue(value.get('ok'), 'X5_NATIVE_COMPLETE_COLUMN: ' + repr(value))
        expected = self.assert_every_member(value, request)
        self.assertEqual(74, len(expected['members']), 'X5_COLUMN_74_NOT_PARTIAL')
        self.assertEqual(4, sum(row['kind'] == 'main' and row['length'] == 3247 for row in value['preview']['members']),
                         'X5_ALL_ORIGINAL_MAINS_UNCUT')
        self.assertTrue(self.terminal(value, cancel=True)['ok'])

    def test_X5_N03_preview_cancel_zero_write(self):
        before = self.snapshot()
        value = self.accepted()
        self.assertEqual(before, self.snapshot(), 'X5_PREVIEW_ZERO_WRITE')
        self.assertTrue(self.terminal(value, cancel=True)['cancelled'])
        self.assertEqual(before, self.snapshot(), 'X5_CANCEL_ZERO_WRITE')
        self.assertFalse(self.terminal(value)['ok'], 'X5_CANCEL_TOKEN_NOT_REUSABLE')

    def test_X5_N04_confirm_one_history_and_cold_replay(self):
        before = self.ok('dump')['text']
        value = self.accepted()
        result = self.terminal(value)
        self.assertTrue(result.get('ok') and result.get('history_changed'), result)
        self.assertEqual(value['preview']['token'], result['transaction_id'], 'X5_CONFIRM_OWN_TOKEN')
        after = self.ok('dump')['text']
        self.assertRegex(after, r'(?m)^finish-surface \d+ .* side \+n obstacles c1 name-hex ', 'X5_FINISH_USES_FORMAL_TYPED_RC')
        keys = [json.loads(bytes.fromhex(raw).decode()) for raw in re.findall(r'key-hex:([0-9a-f]+)', after)]
        column_keys = {tuple(part) for key in keys for part in key if part[0].startswith('c1:')}
        self.assertEqual({(side, 0, 1) for side in ('c1:u-', 'c1:u+', 'c1:v-', 'c1:v+')}, column_keys,
                         'X5_D7_FORMAL_COLUMN_SIDE_KEY')
        for forbidden in ('research-candidate', 'recordFingerprint', 'flat-ceiling-rc-column', 'rd-1'):
            self.assertNotIn(forbidden, after, 'X5_NO_N1_IDENTITY_OR_GENERATOR_IN_WORLD')
        self.ok('line undo')
        self.assertEqual(before, self.ok('dump')['text'], 'X5_ONE_HISTORY_FRAME')
        self.ok('line redo')
        self.assertEqual(after, self.ok('dump')['text'], 'X5_REDO_EXACT')
        path = self.directory / 'column.scene'
        path.write_text(after, encoding='utf-8')
        cold = Session(self.executable)
        try:
            self.assertTrue(cold.command('reset')['ok'])
            self.assertTrue(cold.command('loadfile ' + str(path))['ok'], 'X5_COLD_NATIVE_LOAD')
            self.assertEqual(after, cold.command('dump')['text'], 'X5_COLD_ORDINARY_DEFINITIONS_EXACT')
            read = self.packet('framing-template-read', {'schema': 'framing-template-read/2', 'boundaryId': 1, 'template': TEMPLATE}, cold)
            self.assertEqual(0, read['generatorInvocations'], 'X5_COLD_NO_REGENERATION')
        finally:
            cold.stop()
        self.assertFalse(self.terminal(value)['ok'], 'X5_CONFIRM_EXACTLY_ONCE')

    def test_X5_N05_source_and_context_corruption_refuse_zero_write(self):
        original = self.request()
        before = self.snapshot()
        changes = [
            ('x endpoint', lambda q: q['sources']['rc']['adapter']['input']['obstacles'][0]['rect'].__setitem__(0, 1201)),
            ('z endpoint', lambda q: q['sources']['rc']['adapter']['input']['obstacles'][0].__setitem__('top_z', 2999)),
            ('target', lambda q: q['sources']['rc'].__setitem__('target', 'c99')),
            ('typed target', lambda q: q['sources']['rc'].__setitem__('target', 'b1')),
            ('identity promotion', lambda q: q['sources']['rc']['adapter']['provenance'][0].__setitem__('worldIdentity', 'proven')),
            ('record id', lambda q: q['sources']['rc']['adapter']['provenance'][0].__setitem__('recordId', 'rd-2')),
            ('ceiling', lambda q: q['sources']['rc']['adapter']['input'].__setitem__('ceiling_z', 2499)),
            ('parameter', lambda q: q['sources']['rc']['adapter']['input']['params'].__setitem__('t', 7)),
            ('outer', lambda q: q['sources']['rc']['adapter']['input']['outer'][0].__setitem__(0, 1)),
            ('extra', lambda q: q['sources']['rc'].__setitem__('adopted', True)),
        ]
        for name, mutate in changes:
            with self.subTest(name=name):
                request = deepcopy(original)
                mutate(request)
                result = self.packet('framing-template-preview', request)
                self.assertFalse(result.get('ok'), 'X5_SOURCE_CONTEXT_REJECT: ' + name)
                self.assertIn(result.get('code'), ('SCHEMA', 'RC_SOURCE_MISMATCH', 'RC_CONTEXT_MISMATCH'), 'X5_SOURCE_CONTEXT_EARLY_GUARD')
                self.assertEqual(before, self.snapshot(), 'X5_REJECT_ZERO_WRITE')

    def test_X5_N06_r41_single_layer_and_main_cut_refuse(self):
        for changes, marker in [({'top': 2506, 'height': 2506}, 'X5_R41_TOUCH_ONLY_FRAME'),
                                ({'bottom': 2506, 'height': 494}, 'X5_R41_TOUCH_ONLY_BOARD'),
                                ({'x': 900}, 'X5_MAIN_MUST_NOT_SPLIT')]:
            with self.subTest(marker=marker):
                self.surface(3740, 3301)
                self.values = {**VALUES, **changes}
                self.put_column()
                before = self.snapshot()
                result = self.preview()
                self.assertFalse(result.get('ok'), marker)
                self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'), marker + ': ' + repr(result))
                self.assertEqual(before, self.snapshot(), 'X5_SCOPE_REFUSAL_ZERO_WRITE')

    def test_X5_N07_other_effective_rc_is_not_silently_omitted(self):
        self.ok('line column 2 at 2100 600 size 100 100 z 0 3000')
        before = self.snapshot()
        result = self.preview()
        self.assertFalse(result.get('ok'), 'X5_EXTRA_EFFECTIVE_RC_REJECT')
        self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'))
        self.assertEqual(before, self.snapshot())

    def test_X5_N08_rotated_or_translated_world_frame_refuse(self):
        self.ok('line surface 1 origin 10 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301')
        before = self.snapshot()
        result = self.preview()
        self.assertFalse(result.get('ok'), 'X5_WORLD_LOCAL_FRAME_NO_GUESS')
        self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'))
        self.assertEqual(before, self.snapshot())

    def test_X5_N09_newid_surface_avoids_existing_skeleton(self):
        self.surface(3740, 3301)
        self.ok('line surface 1 origin 0 0 3500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301')
        read = self.packet('framing-template-read', {'schema': 'framing-template-read/2', 'boundaryId': 1,
            'template': {'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': '3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58'}})
        value = FramingTemplateHarness.request(self, read)
        value['template'] = read['generator'].copy()
        value['template'] = {k: value['template'][k] for k in ('id', 'version', 'policyFingerprint')}
        prior = self.packet('framing-template-preview', value)
        self.assertTrue(prior.get('ok'), 'X5_SEED_EXISTING_V2_NATIVE')
        self.assertTrue(self.terminal(prior)['ok'])
        old = self.ok('dump')['text']
        fresh = self.ok('newid 1')['surfaces'][0]
        self.assertNotIn(fresh, [1, 2], 'X5_NEWID_BOTH_SURFACE_NAMESPACES')
        self.ok(f'line surface {fresh} origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301')
        self.boundary = fresh
        self.values = deepcopy(VALUES)
        self.put_column()
        before = self.ok('dump')['text']
        result = self.accepted()
        self.assertTrue(self.terminal(result)['ok'])
        after = self.ok('dump')['text']
        self.assertGreater(after.count('timber '), old.count('timber '), 'X5_NEW_FACE_HAS_ADDITIONAL_BONES')
        self.ok('line undo')
        self.assertEqual(before, self.ok('dump')['text'], 'X5_ONE_HISTORY_PRESERVES_SEED_SKELETON')

    def test_X5_N10_stale_world_pin_and_foreign_owner_refuse(self):
        old_request = self.request()
        self.ok('line spec x5_change 1')
        before = self.snapshot()
        result = self.packet('framing-template-preview', old_request)
        self.assertFalse(result.get('ok'), 'X5_NATIVE_STALE_WORLD_REFUSE')
        self.assertEqual('STALE', result.get('code'))
        self.assertEqual(before, self.snapshot())
        value = self.accepted()
        self.assertFalse(self.terminal(value, owner='0' * 64).get('ok'), 'X5_FOREIGN_OWNER_REFUSE')
        self.assertEqual(before, self.snapshot())
        self.assertTrue(self.terminal(value, cancel=True)['ok'])

    def test_X5_N11_outer_cycle_and_direction_use_actual_derived_edges(self):
        outer = [(0, 0), (3740, 0), (3740, 3301), (0, 3301)]
        for reverse in (False, True):
            for start in range(4):
                with self.subTest(reverse=reverse, start=start):
                    self.surface(3740, 3301)
                    ring = list(reversed(outer)) if reverse else list(outer)
                    ring = ring[start:] + ring[:start]
                    self.ok('line surface 1 origin 0 0 2500 u +x v +y outline ' +
                            ' '.join(f'{x},{y}' for x, y in ring))
                    self.put_column()
                    request = self.request()
                    result = self.packet('framing-template-preview', request)
                    self.assertTrue(result.get('ok'), 'X5_ACTUAL_DERIVED_OUTER_KEYS: ' + repr(result))
                    self.assert_every_member(result, request)
                    self.assertTrue(self.terminal(result, cancel=True)['ok'])

    def test_X5_N12_g_parameter_domain_even_without_effective_seams(self):
        self.surface(300, 300)
        self.values = {**VALUES, 'x': 100, 'y': 100, 'width': 50, 'depth': 50}
        self.put_column()
        revision = self.ok('engineering-read')['revision']
        value = self.packet('engineering-preview', {'schema': 'engineering-transaction/1', 'expectedRevision': revision,
            'operations': [{'op': 'put-parameter', 'value': {'id': 90, 'name': '承接', 'fields': [
                {'id': 1, 'name': 'X', 'type': 'dimension', 'input': '28'}]}}]})
        self.assertTrue(value.get('ok') and value['preview']['valid'], value)
        self.ok('engineering-confirm ' + str(value['preview']['token']))
        request = self.request()
        context = {key: deepcopy(value) for key, value in request['sources']['rc']['adapter']['input'].items() if key != 'obstacles'}
        context['params']['X'] = 28
        request['sources']['rc'] = n1_input(self.values, context)
        before = self.snapshot()
        result = self.packet('framing-template-preview', request)
        self.assertFalse(result.get('ok'), 'X5_G_PARAMETER_X_NOT_OVER_WIDTH')
        self.assertEqual('UNSUPPORTED_SCOPE', result.get('code'), 'X5_G_PARAMETER_DOMAIN_REASON')
        self.assertEqual(before, self.snapshot(), 'X5_G_PARAMETER_ZERO_WRITE')

    def test_X5_N13_transport_keeps_named_identity_and_real_native_owner(self):
        path = ROOT / 'geometry-web/framing_template_transport.py'
        spec = importlib.util.spec_from_file_location('x5_native_transport', path)
        transport = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(transport)
        calls = []
        def ask(command):
            calls.append(command)
            return json.dumps(self.cmd(command)).encode()
        read_input = {'schema': 'framing-template-read/2', 'boundaryId': 1, 'template': TEMPLATE}
        read = json.loads(transport.request(json.dumps(read_input).encode(), ask, mode='read'))
        self.assertTrue(read.get('ok'), 'X5_TRANSPORT_NEW_IDENTITY_FORWARD: ' + repr(read))
        self.assertEqual(1, len(calls))
        request = self.request(read)
        result = json.loads(transport.request(json.dumps(request).encode(), ask, mode='preview'))
        self.assertTrue(result.get('ok'), 'X5_TRANSPORT_COMPLETE_COLUMN')
        self.assertEqual(request['sources'], result['preview']['sources'])
        self.assertTrue(self.terminal(result, cancel=True)['ok'])
        bad = deepcopy(read_input)
        bad['template']['version'] = 2
        refused = json.loads(transport.request(json.dumps(bad).encode(), ask, mode='read'))
        self.assertFalse(refused.get('ok'), 'X5_TRANSPORT_NO_ID_VERSION_ALIAS')
        self.assertEqual(2, len(calls), 'X5_TRANSPORT_UNKNOWN_VERSION_NO_BRIDGE_CALL')

    def test_X5_N14_global_main_bearing_guard_without_seams(self):
        self.surface(300, 300)
        self.values = {**VALUES, 'x': 100, 'y': 100, 'width': 50, 'depth': 50}
        self.put_column()
        revision = self.ok('engineering-read')['revision']
        value = self.packet('engineering-preview', {'schema': 'engineering-transaction/1', 'expectedRevision': revision,
            'operations': [{'op': 'put-parameter', 'value': {'id': 90, 'name': '承接', 'fields': [
                {'id': 1, 'name': 'X', 'type': 'dimension', 'input': '13'}]}}]})
        self.assertTrue(value.get('ok') and value['preview']['valid'], value)
        self.ok('engineering-confirm ' + str(value['preview']['token']))
        request = self.request()
        context = {key: deepcopy(value) for key, value in request['sources']['rc']['adapter']['input'].items() if key != 'obstacles'}
        context['params']['X'] = 13
        request['sources']['rc'] = n1_input(self.values, context)
        expected = g_result(request['sources']['rc']['adapter']['input'])
        self.assertEqual('conflict', expected['status'], 'X5_ORIGINAL_G_GLOBAL_POLICY')
        self.assertIn('MAIN_BEARING_IMPOSSIBLE', json.dumps(expected['diagnostics']), 'X5_NAMED_G_MAIN_BEARING')
        before = self.snapshot()
        result = self.packet('framing-template-preview', request)
        self.assertFalse(result.get('ok'), 'X5_G_GLOBAL_MAIN_BEARING_NO_VACUOUS_SUPPORT')
        self.assertEqual('POLICY_RULE_CONFLICT', result.get('code'))
        self.assertEqual(before, self.snapshot(), 'X5_GLOBAL_POLICY_ZERO_WRITE')
        revision = self.ok('engineering-read')['revision']
        value = self.packet('engineering-preview', {'schema': 'engineering-transaction/1', 'expectedRevision': revision,
            'operations': [{'op': 'put-parameter', 'value': {'id': 90, 'name': '承接', 'fields': [
                {'id': 1, 'name': 'X', 'type': 'dimension', 'input': '12'}]}}]})
        self.assertTrue(value.get('ok') and value['preview']['valid'], value)
        self.ok('engineering-confirm ' + str(value['preview']['token']))
        request = self.request()
        context['params']['X'] = 12
        request['sources']['rc'] = n1_input(self.values, context)
        before = self.snapshot()
        result = self.packet('framing-template-preview', request)
        self.assertTrue(result.get('ok'), 'X5_G_GLOBAL_MAIN_BEARING_EQUALITY_ALLOWED: ' + repr(result))
        expected = self.assert_every_member(result, request)
        self.assertEqual(8, len(expected['members']), 'X5_G_SMALL_COLUMN_COMPLETE_EIGHT')
        self.assertEqual([], result['preview']['support'], 'X5_G_EMPTY_SUPPORT_IS_NOT_ITSELF_INVALID')
        self.assertEqual(before, self.snapshot(), 'X5_GLOBAL_POLICY_PREVIEW_ZERO_WRITE')
        self.assertTrue(self.terminal(result, cancel=True)['ok'])


    def test_X5_N15_native_reply_host_history_preserves_all_attachments(self):
        """C commits/dumps are real; attachments remain in the real H owner."""
        native = {}

        def capture(name, command):
            self.ok(command)
            native[name] = deepcopy(self.session.receipts[-1])

        capture('before', 'dump')
        pending = self.accepted()
        result = self.terminal(pending)
        self.assertTrue(result.get('ok') and result.get('history_changed'), result)
        native['confirm'] = deepcopy(self.session.receipts[-1])
        capture('committed', 'dump')
        capture('beforeUndo', 'dump')
        capture('undo', 'line undo')
        capture('undone', 'dump')
        capture('redo', 'line redo')
        capture('redone', 'dump')
        payload = {'schema': 'x5-native-host-history/1', 'values': self.values,
                   'preview': pending, 'native': native}
        command = ['node', str(ROOT / 'tests/fixtures/r03_rc_column_history.cjs')]
        child = subprocess.run(command, input=json.dumps(payload), capture_output=True,
                               text=True, timeout=30)
        evidence = os.environ.get('GEOMETRY_FRAMING_RECEIPTS')
        if evidence:
            target = Path(evidence)
            target.mkdir(parents=True, exist_ok=True)
            (target / (self._testMethodName + '.host.json')).write_text(json.dumps({
                'schema': 'x5-native-host-history-execution/1', 'command': command,
                'binary_sha256': hashlib.sha256(Path(self.executable).read_bytes()).hexdigest(),
                'input': payload, 'exit': child.returncode,
                'stdout': child.stdout, 'stderr': child.stderr}, ensure_ascii=False, indent=2), encoding='utf-8')
        self.assertEqual(0, child.returncode,
                         'X5_NATIVE_HOST_HISTORY_ASSERTION: ' + child.stderr + '\n' + child.stdout)
        report = json.loads(child.stdout)
        self.assertEqual({'undoWorld': True, 'undoFeatures': True,
                          'redoWorld': True, 'redoFeatures': True}, report['checks'],
                         'X5_NATIVE_HOST_COMPLETE_WORLD_AND_ATTACHMENTS')



if __name__ == '__main__':
    unittest.main()
