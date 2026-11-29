"""Q / R03 ordinary openings: real native values, source keys and transactions.

Run with GEOMETRY_TEST_BRIDGE pointing at the actual compiled web bridge.
The G oracle is test-only and is byte-pinned by its adapter.  A broken import,
dead bridge or bounded-read timeout is an ERROR, never the intended T red.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from urllib.error import URLError
from urllib.request import Request, urlopen
import uuid

ROOT = Path(__file__).resolve().parents[1]
POLICY = '48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225'
POLICY_A = '3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58'
POLICY_OLD = '21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83'
TEMPLATE = {'id': 'flat-ceiling', 'version': 4, 'policyFingerprint': POLICY}
PARAMETERS = {'panelWidth': 915, 'panelLength': 1830, 'gap': 2,
              'timberWidth': 27, 'timberDepth': 33, 'maxSecondarySpacing': 367}
CLASSIFICATION = 'Q explicit test fixture; not a rated installation'
# Both light-hole guards answer LIGHT_NOT_CLEAR_BOARD; these are their reasons.
LIGHT_BOARD = '同一塊板內'
LIGHT_WOOD = '侵入角材'
# OPENING_CANNOT_CUT_MAIN is shared by the hole body and its frame.
FRAME_MAIN = '孔框侵入'


def oracle_adapter():
    path = ROOT / 'tests/diagnostics/r03_openings_q_oracle/adapter.py'
    spec = importlib.util.spec_from_file_location('r03_q_independent_acceptance', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def research_case(rect=None, kind='light_recessed', corner='min-min', along='v'):
    starts = corner.split('-')
    return {'ceiling_z': 2500,
            'outer': [[0, 0], [3740, 0], [3740, 3301], [0, 3301]],
            'layout': {'A': 'x' if along == 'v' else 'y',
                       'a_start': starts[0 if along == 'v' else 1],
                       'b_start': starts[1 if along == 'v' else 0]},
            'params': {'P': 915, 'L': 1830, 'gap': 2, 'w': 27, 'h': 33,
                       't': 6, 'M': 367, 'X': 8, 'min_piece': 27},
            'obstacles': [] if rect is None else [{'type': 'hole', 'subtype': kind,
                'id': 'h0', 'rect': list(rect), 'classification_source': CLASSIFICATION}]}


class BoundedSession:
    """One response per command; stdout is consumed by a bounded queue read."""
    def __init__(self, executable):
        if os.name != 'nt':
            import resource
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
            if soft != resource.RLIM_INFINITY and soft < 16 * 1024 * 1024:
                resource.setrlimit(resource.RLIMIT_STACK, (16 * 1024 * 1024, hard))
        self.stderr = tempfile.TemporaryFile(mode='w+', encoding='utf-8')
        self.process = subprocess.Popen([str(executable)], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=self.stderr, text=True, encoding='utf-8')
        self.lines = queue.Queue()
        self.receipts = []
        self.closed = False
        self.reader = threading.Thread(target=self._pump, daemon=True)
        self.reader.start()

    def _pump(self):
        try:
            for line in self.process.stdout:
                self.lines.put(line)
        finally:
            self.lines.put(None)

    def command(self, command):
        if self.closed:
            raise RuntimeError('Q_BRIDGE_CLOSED')
        self.process.stdin.write(command + '\n')
        self.process.stdin.flush()
        try:
            line = self.lines.get(timeout=20)
        except queue.Empty:
            self.stop()
            raise RuntimeError('Q_BRIDGE_TIMEOUT: no response within 20 s: ' + command)
        if line is None:
            self.stderr.seek(0)
            raise RuntimeError('Q_BRIDGE_STOPPED: ' + str(self.process.poll()) + ': ' + self.stderr.read())
        value = json.loads(line)
        self.receipts.append({'command': command, 'reply': value})
        return value

    def stop(self):
        if self.closed:
            return
        self.closed = True
        if self.process.stdin:
            try:
                self.process.stdin.close()
            except (OSError, BrokenPipeError):
                pass
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.reader.join(timeout=1)
        self.process.stdout.close()
        self.stderr.close()


class FramingOpeningsNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ.get('GEOMETRY_TEST_BRIDGE')
        if not cls.executable:
            raise unittest.SkipTest('GEOMETRY_TEST_BRIDGE required for real native execution')
        if not Path(cls.executable).is_file():
            raise RuntimeError('Q_BRIDGE_FILE_MISSING')
        cls.oracle = oracle_adapter()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='r03-q-native-')
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.session = BoundedSession(self.executable)
        self.addCleanup(self.finish)
        self.sequence = 0
        self.surface()

    def finish(self):
        output = os.environ.get('GEOMETRY_FRAMING_Q_RECEIPTS')
        if output:
            target = Path(output)
            target.mkdir(parents=True, exist_ok=True)
            (target / (self._testMethodName + '.json')).write_text(json.dumps({
                'case': self.id(),
                'binary_sha256': hashlib.sha256(Path(self.executable).read_bytes()).hexdigest(),
                'receipts': self.session.receipts}, ensure_ascii=False, indent=2), encoding='utf-8')
        self.session.stop()

    def ok(self, command, session=None):
        result = (session or self.session).command(command)
        self.assertTrue(result.get('ok'), 'Q_FIXTURE_COMMAND: ' + repr(result))
        return result

    def packet(self, command, value, session=None):
        self.sequence += 1
        path = self.directory / ('request-' + str(self.sequence) + '.json')
        path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode('utf-8'))
        target = session or self.session
        result = target.command(command + ' ' + str(path))
        target.receipts[-1]['request'] = deepcopy(value) if not isinstance(value, bytes) else value.decode('utf-8')
        return result

    def surface(self, rect=None, extra=None):
        self.ok('reset')
        command = 'line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301'
        for hole in [r for r in (rect, extra) if r is not None]:
            x0, y0, x1, y1 = hole
            command += f' hole {x0},{y0} {x1},{y0} {x1},{y1} {x0},{y1}'
        self.ok(command)
        revision = self.ok('engineering-read')['revision']
        value = {'schema': 'engineering-transaction/1', 'expectedRevision': revision,
            'operations': [{'op': 'publish-material', 'value': {'id': 'q-board', 'version': 1,
                'kind': 'panel', 'name': 'Q 明選試驗板材', 'width': 915, 'length': 1830, 'thickness': '6'}},
                {'op': 'put-parameter', 'value': {'id': 90, 'name': 'Q 承接', 'fields': [
                    {'id': 1, 'name': 'X', 'type': 'dimension', 'input': '8'}]}}]}
        pending = self.packet('engineering-preview', value)
        self.assertTrue(pending.get('ok') and pending.get('preview', {}).get('valid'), pending)
        self.ok('engineering-confirm ' + str(pending['preview']['token']))

    def snapshot(self):
        return self.ok('dump')['text'], self.ok('engineering-read')['revision'], self.ok('newid')

    def read(self, version=4, policy=None, session=None):
        template = {'id': 'flat-ceiling', 'version': version,
                    'policyFingerprint': policy or (POLICY if version == 4 else POLICY_A)}
        return self.packet('framing-template-read', {'schema': f'framing-template-read/{version}',
            'boundaryId': 1, 'template': template}, session)

    def request(self, kind=None, version=4, corner='min-min', along='v'):
        # Use the established v2 read route for context.  On T-only main this
        # reaches the existing native parser; expected red is the named new
        # candidate assertion, not missing test modules or fixture setup.
        read = self.read(2)
        self.assertTrue(read.get('ok'), 'Q_EXISTING_NATIVE_READ: ' + repr(read))
        result = {'schema': 'framing-template-generate/1', 'expectedRevision': read['revision'],
            'contextKey': read['contextKey'], 'definitionFingerprint': read['definitionFingerprint'],
            'boundaryId': 1, 'on': 1,
            'template': {'id': 'flat-ceiling', 'version': version,
                'policyFingerprint': POLICY if version == 4 else POLICY_A},
            'parameters': deepcopy(PARAMETERS),
            'sources': {'panel': {'id': 'q-board', 'version': 1},
                'threshold': {'parameterId': 90, 'fieldId': 1}},
            'layout': {'corner': corner, 'lengthAlong': along},
            'material': {'boundary': 'rc', 'timber': 'literal'}}
        if version == 4:
            result['openings'] = [] if kind is None else [{'key': 'h0', 'kind': kind,
                'classificationSource': CLASSIFICATION}]
        return result

    def preview(self, kind=None, **options):
        return self.packet('framing-template-preview', self.request(kind, **options))

    def accepted(self, kind=None, marker='Q_CANDIDATE_VALID', **options):
        result = self.preview(kind, **options)
        self.assertTrue(result.get('ok') and result.get('preview', {}).get('valid'), marker + ': ' + repr(result))
        return result

    def terminal(self, pending, cancel=False, owner=None):
        return self.session.command('framing-template-' + ('cancel' if cancel else 'confirm') + ' ' +
            str(pending['preview']['token']) + ' ' + (owner or pending['ownerKey']))

    def rejected(self, request, marker, code=None, reason=None):
        before = self.snapshot()
        value = self.packet('framing-template-preview', request)
        self.assertFalse(value.get('ok'), marker + ': ' + repr(value))
        if code:
            self.assertEqual(code, value.get('code'), marker + ': ' + repr(value))
        for part in ((reason,) if isinstance(reason, str) else reason or ()):
            # Two guards may share one code; the named reason keeps a later
            # rejection from standing in for the guard under test.
            self.assertIn(part, value.get('error', ''), marker + ': ' + repr(value))
        self.assertNotIn('preview', value, marker + ': rejected request exposed candidate')
        self.assertNotIn('ownerKey', value, marker + ': rejected request exposed owner')
        self.assertEqual(before, self.snapshot(), marker + ': zero formal writes')
        return value

    def assert_geometry(self, pending):
        for row in pending['preview']['members']:
            geometry = row['geometry']
            vertices = [[geometry['origin'][d] + i * geometry['length'] * geometry['axes'][0][d]
                + j * geometry['A'] * geometry['axes'][1][d] + k * geometry['B'] * geometry['axes'][2][d]
                for d in range(3)] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
            bounds = [min(v[d] for v in vertices) for d in range(3)] + [max(v[d] for v in vertices) for d in range(3)]
            self.assertEqual([*row['rect'][:2], 2506, *row['rect'][2:], 2539], bounds,
                'Q_NATIVE_EIGHT_VERTICES: ' + repr(row))
            self.assertEqual(row['length'], geometry['length'], 'Q_NATIVE_REAL_LENGTH')
            self.assertEqual((27, 33, '+n'), (geometry['A'], geometry['B'], geometry['side']))

    def assert_panel_cut(self, rect, session=None):
        """Read actual R42 polygons; retaining D3 alone must not pass this test."""
        fills = self.ok('panel-fill-read', session)['state']['panelFills']
        self.assertEqual(1, len(fills), 'Q_ONE_NATIVE_PANEL_FILL')
        fragments = [fragment for tile in fills[0]['derived']['tiles']
                     for fragment in tile['fragments']]
        holes = [hole for fragment in fragments for hole in fragment['holes']]
        x0, y0, x1, y1 = rect
        self.assertEqual([sorted([[x0, y0], [x0, y1], [x1, y0], [x1, y1]])],
                         sorted(sorted(hole) for hole in holes), 'Q_ACTUAL_R42_HOLE_LOOP')

        def area(loop):
            twice = sum(a[0] * b[1] - b[0] * a[1]
                        for a, b in zip(loop, loop[1:] + loop[:1]))
            self.assertEqual(0, twice % 2, 'Q_RECTANGULAR_INTEGER_AREA')
            return twice // 2

        actual = sum(area(fragment['outer']) + sum(area(hole) for hole in fragment['holes'])
                     for fragment in fragments)
        # Five columns, two rows, with four 2 mm vertical and one 2 mm
        # horizontal gap.  These two cases lie wholly inside one board.
        full_board_area = (3740 - 4 * 2) * (3301 - 2)
        self.assertEqual(full_board_area - (x1 - x0) * (y1 - y0), actual,
                         'Q_ACTUAL_PANEL_MATERIAL_AREA_EXCLUDES_HOLE')

    def assert_g(self, rect, kind, marker, count):
        self.surface(rect)
        pending = self.accepted(kind, marker=marker)
        case = research_case(rect, kind)
        self.oracle.require_product(case, pending['preview'])
        self.assertEqual(count, len(pending['preview']['members']), marker + ': full member count')
        self.assert_geometry(pending)
        return pending

    def test_Q01_new_version_reads_real_hole_key_without_old_version_change(self):
        self.surface([200, 500, 280, 580])
        before = self.snapshot()
        read = self.read()
        self.assertTrue(read.get('ok'), 'Q_READ_TYPED_OPENING_AVAILABLE: ' + repr(read))
        self.assertEqual('framing-template-read-result/4', read['schema'])
        self.assertEqual(TEMPLATE, {k: read['generator'][k] for k in TEMPLATE})
        self.assertEqual('rectangle-ordinary-openings-no-obstacles', read['generator']['scope'])
        self.assertEqual([{'key': 'h0', 'rect': [200, 500, 280, 580]}], read['source']['openings'],
            'Q_READ_ACTUAL_D3_HOLE_KEY')
        self.assertEqual(before, self.snapshot(), 'Q_READ_ZERO_WRITE')
        old = self.packet('framing-template-read', {'schema': 'framing-template-read/1', 'boundaryId': 1})
        self.assertEqual(POLICY_OLD, old['generator']['policyFingerprint'], 'Q_V1_PIN_UNCHANGED')
        self.assertEqual(POLICY_A, self.read(2)['generator']['policyFingerprint'], 'Q_V2_PIN_UNCHANGED')
        self.assertFalse(self.read(policy='0' * 64).get('ok'), 'Q_VERSION_PIN_BINDING')

    def test_Q02_no_hole_is_per_member_identical_to_second_slice(self):
        for along, corner in ((along, corner) for along in ('u', 'v')
                              for corner in ('min-min', 'max-min', 'min-max', 'max-max')):
            with self.subTest(corner=corner, along=along):
                legacy = self.accepted(version=2, corner=corner, along=along, marker='Q_FIXTURE_V2_VALID')
                old = deepcopy(legacy['preview'])
                self.assertTrue(self.terminal(legacy, cancel=True)['cancelled'])
                current = self.accepted(corner=corner, along=along, marker='Q_NO_HOLE_V2_MEMBER_IDENTITY')
                for a, b in zip(old['members'], current['preview']['members']):
                    self.assertEqual(a, {key: b[key] for key in a}, 'Q_NO_HOLE_ALL_EXISTING_MEMBER_VALUES')
                self.assertEqual(len(old['members']), len(current['preview']['members']), 'Q_NO_HOLE_COUNT_IDENTITY')
                self.assertEqual(old['seams'], current['preview']['seams'], 'Q_NO_HOLE_SEAM_IDENTITY')
                self.assertEqual(old['marks'], current['preview']['marks'], 'Q_NO_HOLE_MARK_IDENTITY')
                self.oracle.require_product(research_case(corner=corner, along=along), current['preview'])
                self.assertTrue(self.terminal(current, cancel=True)['cancelled'])

    def test_Q03_light_hole_is_real_cut_with_no_additional_member(self):
        pending = self.assert_g([200, 500, 280, 580], 'light_recessed', 'Q_LIGHT_NO_FRAME_G_VALUES', 53)
        self.assertFalse(any(r['kind'].startswith('opening:') for r in pending['preview']['members']),
            'Q_LIGHT_NEVER_FRAMED')
        self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])

    def test_Q04_large_hole_frame_and_residuals_match_every_G_member(self):
        pending = self.assert_g([200, 500, 500, 900], 'large_opening', 'Q_LARGE_FRAME_G_VALUES', 58)
        frame = [r for r in pending['preview']['members'] if r['kind'] in ('opening:header', 'opening:trimmer')]
        self.assertEqual(sorted([(27, 473, 903, 500), (27, 900, 903, 927),
                                (173, 500, 200, 900), (500, 500, 527, 900)]),
                         sorted(tuple(r['rect']) for r in frame), 'Q_FRAME_FOUR_EXACT_RECTS')
        self.assertEqual(4, len(frame), 'Q_NO_DUPLICATE_FRAME')
        for row in frame:
            self.assertEqual(('secondary', 3) if row['kind'] == 'opening:header' else ('custom', 4),
                (row['role'], row['priority']), 'Q_FRAME_NATIVE_ROLES')
        for row in pending['preview']['members']:
            if row['kind'] == 'opening:residual':
                self.assertEqual(('custom', 5), (row['role'], row['priority']), 'Q_RESIDUAL_NATIVE_PRIORITY')
        self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])

    def test_Q05_one_mm_wood_touch_is_allowed_but_intrusion_is_rejected(self):
        pending = self.assert_g([930, 500, 940, 580], 'light_recessed', 'Q_LIGHT_TOUCH_NOT_COLLISION', 53)
        self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])
        self.surface([929, 500, 939, 580])
        self.rejected(self.request('light_recessed'), 'Q_LIGHT_ONE_MM_COLLISION',
                      'LIGHT_NOT_CLEAR_BOARD', LIGHT_WOOD)
        pending = self.assert_g([850, 500, 876, 900], 'large_opening', 'Q_FRAME_TOUCH_NOT_COLLISION', 57)
        self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])
        self.surface([850, 500, 877, 900])
        self.rejected(self.request('large_opening'), 'Q_FRAME_ONE_MM_MAIN_COLLISION',
                      'OPENING_CANNOT_CUT_MAIN', FRAME_MAIN)

    def test_Q06_light_cross_seam_and_secondary_collision_do_not_reclassify(self):
        for rect, marker, reason in (([900, 500, 940, 580], 'Q_LIGHT_CROSS_SEAM', LIGHT_BOARD),
                                     ([200, 720, 280, 740], 'Q_LIGHT_SECONDARY_COLLISION', LIGHT_WOOD)):
            with self.subTest(marker=marker):
                self.surface(rect)
                self.rejected(self.request('light_recessed'), marker, 'LIGHT_NOT_CLEAR_BOARD', reason)

    def test_Q07_short_frame_boundary_is_27_not_26_mm(self):
        pending = self.assert_g([200, 500, 500, 527], 'large_opening', 'Q_FRAME_MIN_PIECE_EQUAL', 57)
        self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])
        self.surface([200, 500, 500, 526])
        self.rejected(self.request('large_opening'), 'Q_FRAME_MIN_PIECE_BELOW',
                      'OPENING_FRAME_SHORT_PIECE')

    def test_Q08_loaded_equipment_never_exposes_partial_confirmable_frame(self):
        self.surface([200, 500, 500, 900])
        self.rejected(self.request('loaded_equipment'), 'Q_EQUIPMENT_REQUIRES_ACTUAL_CAPABILITY',
                      'UNSUPPORTED_CAPABILITY')

    def test_Q09_source_keys_classification_and_exact_input_shape(self):
        self.surface([200, 500, 280, 580])
        valid = self.request('light_recessed')
        cases = []
        for openings in ([], None, {}, [dict(valid['openings'][0], key='h1')],
                         valid['openings'] * 2,
                         [dict(valid['openings'][0], classificationSource='')],
                         [dict(valid['openings'][0], classificationSource='\u3000')],
                         [dict(valid['openings'][0], classificationSource='\u00a0')],
                         [dict(valid['openings'][0], classificationSource='中' * 171)],
                         [dict(valid['openings'][0], kind='rc_column')],
                         [dict(valid['openings'][0], rect=[400, 500, 480, 580])]):
            cases.append(dict(deepcopy(valid), openings=deepcopy(openings)))
        missing = deepcopy(valid)
        del missing['openings']
        cases.append(missing)
        for index, value in enumerate(cases):
            with self.subTest(index=index):
                self.rejected(value, 'Q_OPENING_INPUT_SOURCE_BINDING')
        valid['openings'][0]['classificationSource'] = '中' * 170
        pending = self.packet('framing-template-preview', valid)
        self.assertTrue(pending.get('ok') and pending.get('preview', {}).get('valid'),
                        'Q_INPUT_REJECTION_DOES_NOT_POISON_OWNER: ' + repr(pending))
        self.assertEqual(valid['openings'], pending['preview']['openings'], 'Q_UTF8_CLASSIFICATION_EXACT_ECHO')
        self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])

    def test_Q10_multiple_holes_and_real_RC_remain_out_of_first_slice(self):
        self.surface([200, 500, 280, 580], extra=[1200, 500, 1280, 580])
        value = self.request('light_recessed')
        value['openings'].append(dict(value['openings'][0], key='h1'))
        self.rejected(value, 'Q_MULTI_HOLE_SCOPE', 'UNSUPPORTED_SCOPE')
        self.surface([200, 500, 280, 580])
        self.ok('line column 1 at 1900 900 size 100 100 z 0 3000')
        self.rejected(self.request('light_recessed'), 'Q_RC_IS_NOT_ORDINARY_OPENING', 'UNSUPPORTED_SCOPE')

    def test_Q11_preview_cancel_commit_history_and_cold_scene(self):
        for kind, rect in (('light_recessed', [200, 500, 280, 580]),
                           ('large_opening', [200, 500, 500, 900])):
            with self.subTest(kind=kind):
                self.surface(rect)
                before = self.snapshot()
                pending = self.accepted(kind, marker='Q_LIFECYCLE_CANDIDATE')
                self.assertEqual(before, self.snapshot(), 'Q_PREVIEW_ZERO_WRITE')
                self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])
                self.assertEqual(before, self.snapshot(), 'Q_CANCEL_ZERO_WRITE')
                pending = self.accepted(kind, marker='Q_LIFECYCLE_REPREVIEW')
                committed = self.terminal(pending)
                self.assertTrue(committed.get('ok') and committed.get('history_changed'), 'Q_CONFIRM_COMPLETE_CANDIDATE')
                after = self.ok('dump')['text']
                self.assertNotEqual(before[0], after)
                self.assertEqual(pending['preview']['definitionFingerprint'], self.read()['definitionFingerprint'],
                                 'Q_CONFIRM_EXACT_COMPLETE_DEFINITION')
                if kind == 'large_opening':
                    opening_guides = [line for line in after.splitlines()
                                      if line.startswith('guide ') and ' edge-key:' in line]
                    self.assertEqual(4, len(opening_guides), 'Q_REAL_HOLE_SOURCE_FOUR_GUIDES')
                    keys = []
                    for line in opening_guides:
                        match = re.search(r' edge-key:([0-9a-f]+):[uv]\+spec:', line)
                        self.assertIsNotNone(match, 'Q_REAL_HOLE_PROVENANCE: ' + line)
                        keys.append(json.loads(bytes.fromhex(match.group(1))))
                    self.assertEqual(sorted([[[f'h0e{edge}', 0, 1]] for edge in range(4)]), sorted(keys),
                                     'Q_REAL_HOLE_FOUR_DERIVED_EDGE_KEYS')
                rows = self.ok('references')['timbers']
                self.assertEqual([r['geometry'] for r in pending['preview']['members']],
                    [r['geometry'] for r in rows], 'Q_CONFIRM_USES_EXACT_NATIVE_CANDIDATE')
                self.assert_panel_cut(rect)
                self.assertFalse(self.terminal(pending).get('ok'), 'Q_CONFIRM_ONCE')
                self.ok('line undo')
                self.assertEqual(before[0], self.ok('dump')['text'], 'Q_ONE_HISTORY_FRAME')
                self.ok('line redo')
                self.assertEqual(after, self.ok('dump')['text'], 'Q_REDO_EXACT_DEFINITIONS')
                path = self.directory / (kind + '.scene')
                path.write_text(after, encoding='utf-8')
                cold = BoundedSession(self.executable)
                try:
                    self.ok('loadfile ' + str(path), cold)
                    self.assertEqual(after, self.ok('dump', cold)['text'], 'Q_COLD_SCENE_ORDINARY_DEFINITIONS')
                    self.assert_panel_cut(rect, cold)
                    reopened = self.read(session=cold)
                    self.assertTrue(reopened.get('ok'), reopened)
                    self.assertEqual(0, reopened['generatorInvocations'], 'Q_COLD_NO_SEARCH')
                    self.assertEqual([{'key': 'h0', 'rect': rect}], reopened['source']['openings'], 'Q_COLD_HOLE_DEFINITION')
                finally:
                    cold.stop()

    def test_Q12_hole_source_change_and_foreign_owner_cannot_confirm(self):
        self.surface([200, 500, 280, 580])
        pending = self.accepted('light_recessed', marker='Q_STALE_FIXTURE_VALID')
        before = self.snapshot()
        self.assertFalse(self.terminal(pending, owner='0' * 64).get('ok'), 'Q_FOREIGN_OWNER')
        self.assertEqual(before, self.snapshot(), 'Q_FOREIGN_OWNER_ZERO_WRITE')
        self.ok('line spec q_source_revision 123')
        before = self.snapshot()
        self.assertFalse(self.terminal(pending).get('ok'), 'Q_STALE_REVISION')
        self.assertEqual(before, self.snapshot(), 'Q_STALE_ZERO_WRITE')
        # A positional h0 key is only meaningful with its exact source revision
        # and definition fingerprint; a captured request must not bind a new h0.
        self.surface([200, 500, 280, 580])
        old_request = self.request('light_recessed')
        self.ok('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301 hole 400,500 480,500 480,580 400,580')
        self.rejected(old_request, 'Q_HOLE_KEY_SOURCE_REVISION')

    def test_Q13_old_versions_still_reject_holes_and_x_is_exact(self):
        self.surface([200, 500, 280, 580])
        self.rejected(self.request(version=2), 'Q_V2_HOLE_SCOPE_UNCHANGED', 'UNSUPPORTED_SCOPE')
        old = self.request(version=2)
        old['template'] = {'id': 'flat-ceiling', 'version': 1, 'policyFingerprint': POLICY_OLD}
        self.rejected(old, 'Q_V1_HOLE_SCOPE_UNCHANGED', 'UNSUPPORTED_SCOPE')
        # The 27 mm timber under a 2 mm seam bears 12 mm on one board and 13 mm
        # on the other: X=12 is met exactly, X=25/2 is not, and 12.5 must not
        # be truncated to 12.
        for x in ('12', '25/2'):
            revision = self.ok('engineering-read')['revision']
            value = {'schema': 'engineering-transaction/1', 'expectedRevision': revision,
                'operations': [{'op': 'put-parameter', 'value': {'id': 90, 'name': 'Q 承接', 'fields': [
                    {'id': 1, 'name': 'X', 'type': 'dimension', 'input': x}]}}]}
            pending = self.packet('engineering-preview', value)
            self.assertTrue(pending.get('ok') and pending.get('preview', {}).get('valid'), pending)
            self.ok('engineering-confirm ' + str(pending['preview']['token']))
            if x == '12':
                pending = self.accepted('light_recessed', marker='Q_X_EXACT_12_MET')
                self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])
        self.rejected(self.request('light_recessed'), 'Q_X_EXACT_12_5_NOT_ROUNDED_DOWN',
                      'NATIVE_INVALID', ('R43: ', 'left/right 12/13 mm', 'X=25/2 mm'))

    def test_Q15_opening_frame_transposes_without_changing_source_hole(self):
        for kind, original in (('light_recessed', [200, 500, 280, 580]),
                               ('large_opening', [200, 500, 500, 900])):
            for along, corner in ((along, corner) for along in ('u', 'v')
                                  for corner in ('min-min', 'max-min', 'min-max', 'max-max')):
                with self.subTest(kind=kind, corner=corner, along=along):
                    rect = original if along == 'v' else [original[1], original[0], original[3], original[2]]
                    self.surface(rect)
                    pending = self.accepted(kind, corner=corner, along=along,
                                            marker='Q_EIGHT_LAYOUTS_TYPED_HOLE')
                    self.oracle.require_product(research_case(rect, kind, corner, along), pending['preview'])
                    self.assert_geometry(pending)
                    self.assertEqual([{'key': 'h0', 'kind': kind, 'classificationSource': CLASSIFICATION}],
                                     pending['preview']['openings'], 'Q_CLASSIFICATION_EXACT_ECHO')
                    self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])
        # A literal hole is a source definition, not something the generator
        # may move to make the transposed layout work.  For A=y the hole body
        # clears every primary, but its 27 mm trimmer at v=[900,927] intrudes
        # 24 mm into the primary at v=[903,930]; the independent G oracle
        # rejects it too.
        self.surface([200, 500, 500, 900])
        case = research_case([200, 500, 500, 900], 'large_opening', along='u')
        self.assertNotEqual('geometry_ok', self.oracle.expected(case)['status'], 'Q_LITERAL_HOLE_G_NEGATIVE_CONTROL')
        self.rejected(self.request('large_opening', along='u'), 'Q_LITERAL_HOLE_MUST_NOT_MOVE',
                      'OPENING_CANNOT_CUT_MAIN', FRAME_MAIN)

    def test_Q16_visible_secondary_gap_is_340_not_341_mm(self):
        rect = [200, 377, 500, 777]
        self.surface(rect)
        pending = self.accepted('large_opening', marker='Q_VISIBLE_SECONDARY_GAP_EQUAL')
        self.oracle.require_product(research_case(rect, 'large_opening'), pending['preview'])
        self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])
        rect = [200, 376, 500, 776]
        case = research_case(rect, 'large_opening')
        oracle = self.oracle.expected(case)
        self.assertNotEqual('geometry_ok', oracle['status'], 'Q_VISIBLE_GAP_G_NEGATIVE_CONTROL')
        self.assertTrue(any(row['code'] == 'G_SECONDARY_SPACING' for row in oracle['independent_failures']),
                        'Q_VISIBLE_GAP_INDEPENDENT_CHECKER')
        self.surface(rect)
        self.rejected(self.request('large_opening'), 'Q_VISIBLE_SECONDARY_GAP_ONE_MM_OVER',
                      'OPENING_SECONDARY_SPACING')

    def test_Q17_large_hole_needs_a_whole_primary_on_both_sides(self):
        # Each wall member is 27 mm wide; a 27 mm trimmer needs the hole at
        # least 54 mm in from that wall.  One millimetre nearer leaves no whole
        # existing primary on that geometric side: low u at u=53, high u at
        # u=3687.  The sides are low/high u, not the start/far of the layout.
        for corner, side, near, far in (
                ('min-min', 'LOW_U', [54, 500, 300, 900], [53, 500, 300, 900]),
                ('max-min', 'HIGH_U', [3440, 500, 3686, 900], [3440, 500, 3687, 900])):
            with self.subTest(corner=corner):
                self.surface(near)
                pending = self.accepted('large_opening', corner=corner, marker='Q_UNCUT_PRIMARY_BAY_EQUAL')
                self.oracle.require_product(research_case(near, 'large_opening', corner), pending['preview'])
                self.assertTrue(self.terminal(pending, cancel=True)['cancelled'])
                self.assertNotEqual('geometry_ok',
                    self.oracle.expected(research_case(far, 'large_opening', corner))['status'],
                    'Q_UNCUT_PRIMARY_BAY_G_NEGATIVE_CONTROL')
                self.surface(far)
                self.rejected(self.request('large_opening', corner=corner),
                              'Q_UNCUT_PRIMARY_BAY_ONE_MM_SHORT_' + side,
                              'OPENING_NEEDS_UNCUT_PRIMARY_BAY')
        self.surface([40, 500, 300, 900])
        self.rejected(self.request('large_opening'), 'Q_UNCUT_PRIMARY_BAY_NO_WHOLE_PRIMARY',
                      'OPENING_NEEDS_UNCUT_PRIMARY_BAY')


class FramingOpeningsHTTP(unittest.TestCase):
    def test_Q14_real_http_read_preview_receipt_cancel_and_commit(self):
        executable = os.environ.get('GEOMETRY_TEST_BRIDGE')
        if not executable:
            self.skipTest('GEOMETRY_TEST_BRIDGE required for actual HTTP/native execution')
        if os.name != 'nt':
            import resource
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
            if soft != resource.RLIM_INFINITY and soft < 16 * 1024 * 1024:
                resource.setrlimit(resource.RLIMIT_STACK, (16 * 1024 * 1024, hard))
        with tempfile.TemporaryDirectory(prefix='r03-q-http-') as directory:
            directory = Path(directory)
            with socket.socket() as reserve:
                reserve.bind(('127.0.0.1', 0))
                port = reserve.getsockname()[1]
            log_path = directory / 'serve.log'
            env = dict(os.environ, GEOMETRY_BRIDGE_EXECUTABLE=executable,
                       GEOMETRY_FEEDBACK_DIR=str(directory / 'feedback'))
            receipts = []
            with log_path.open('wb') as log:
                server_root = Path(os.environ.get('GEOMETRY_FRAMING_Q_HTTP_ROOT', ROOT))
                process = subprocess.Popen([sys.executable, str(server_root / 'geometry-web/serve.py'), str(port)],
                                           env=env, stdout=log, stderr=log)
                try:
                    base = f'http://127.0.0.1:{port}'
                    deadline = time.monotonic() + 15
                    while True:
                        try:
                            with urlopen(base + '/runtime', timeout=1) as response:
                                runtime = json.load(response)
                            break
                        except (OSError, URLError):
                            if process.poll() is not None or time.monotonic() >= deadline:
                                raise RuntimeError('Q_HTTP_START: ' + log_path.read_text())
                            time.sleep(.05)
                    self.assertTrue(runtime['fresh'], 'Q_HTTP_FRESH_BINARY')

                    def post(route, value, headers=None):
                        request = Request(base + route, json.dumps(value).encode(),
                            {'Content-Type': 'application/json', **(headers or {})})
                        with urlopen(request, timeout=20) as response:
                            result = json.load(response)
                        receipts.append({'route': route, 'request': value,
                                         'headers': headers or {}, 'reply': result})
                        return result

                    def command(text, **fields):
                        return post('/api', dict(cmd=text, **fields))

                    self.assertTrue(command('reset')['ok'])
                    self.assertTrue(command('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301 hole 200,500 500,500 500,900 200,900')['ok'])
                    revision = command('engineering-read')['revision']
                    source = post('/engineering/preview', {'schema': 'engineering-transaction/1',
                        'expectedRevision': revision, 'operations': [
                            {'op': 'publish-material', 'value': {'id': 'q-board', 'version': 1,
                                'kind': 'panel', 'name': 'Q 明選試驗板材', 'width': 915, 'length': 1830, 'thickness': '6'}},
                            {'op': 'put-parameter', 'value': {'id': 90, 'name': 'Q 承接', 'fields': [
                                {'id': 1, 'name': 'X', 'type': 'dimension', 'input': '8'}]}}]})
                    self.assertTrue(source['ok'] and source['preview']['valid'], source)
                    self.assertTrue(command('engineering-confirm ' + str(source['preview']['token']))['ok'])
                    before = command('dump')['text']
                    read = post('/framing-template/read', {'schema': 'framing-template-read/4',
                        'boundaryId': 1, 'template': TEMPLATE})
                    self.assertTrue(read.get('ok'), 'Q_HTTP_TYPED_READ_AVAILABLE: ' + repr(read))
                    self.assertEqual([{'key': 'h0', 'rect': [200, 500, 500, 900]}], read['source']['openings'])
                    body = {'schema': 'framing-template-generate/1', 'expectedRevision': read['revision'],
                        'contextKey': read['contextKey'], 'definitionFingerprint': read['definitionFingerprint'],
                        'boundaryId': 1, 'on': 1, 'template': TEMPLATE, 'parameters': PARAMETERS,
                        'sources': {'panel': {'id': 'q-board', 'version': 1}, 'threshold': {'parameterId': 90, 'fieldId': 1}},
                        'layout': {'corner': 'min-min', 'lengthAlong': 'v'},
                        'material': {'boundary': 'rc', 'timber': 'literal'},
                        'openings': [{'key': 'h0', 'kind': 'large_opening', 'classificationSource': CLASSIFICATION}]}
                    headers = {'X-Geometry-Request-Id': str(uuid.uuid4()), 'X-Geometry-Session': runtime['session']}
                    pending = post('/framing-template/preview', body, headers)
                    self.assertTrue(pending.get('ok') and pending.get('preview', {}).get('valid'), 'Q_HTTP_LARGE_CANDIDATE: ' + repr(pending))
                    oracle_adapter().require_product(research_case([200, 500, 500, 900], 'large_opening'), pending['preview'])
                    self.assertEqual(pending, post('/framing-template/preview', body, headers), 'Q_HTTP_PREVIEW_EXACT_REPLAY')
                    receipt = post('/api', {'receipt': headers['X-Geometry-Request-Id'], 'session': runtime['session']})
                    self.assertEqual(pending, receipt['result'], 'Q_HTTP_RECEIPT_MATCH')
                    result = command(f"framing-template-cancel {pending['preview']['token']} {pending['ownerKey']}",
                        requestId=str(uuid.uuid4()), session=runtime['session'])
                    self.assertTrue(result.get('ok') and result.get('cancelled'), result)
                    self.assertEqual(before, command('dump')['text'], 'Q_HTTP_CANCEL_ZERO_WRITE')
                    headers['X-Geometry-Request-Id'] = str(uuid.uuid4())
                    pending = post('/framing-template/preview', body, headers)
                    self.assertTrue(pending.get('ok'), pending)
                    commit_id = str(uuid.uuid4())
                    commit = f"framing-template-confirm {pending['preview']['token']} {pending['ownerKey']}"
                    result = command(commit, requestId=commit_id, session=runtime['session'])
                    self.assertTrue(result.get('ok') and result.get('history_changed'), 'Q_HTTP_CONFIRM_COMPLETE')
                    self.assertEqual(result, command(commit, requestId=commit_id, session=runtime['session']), 'Q_HTTP_COMMIT_EXACT_REPLAY')
                    after = command('dump')['text']
                    self.assertTrue(command('line undo')['ok'])
                    self.assertEqual(before, command('dump')['text'], 'Q_HTTP_ONE_HISTORY')
                    self.assertTrue(command('line redo')['ok'])
                    self.assertEqual(after, command('dump')['text'], 'Q_HTTP_REDO_EXACT')
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=3)
                    output = os.environ.get('GEOMETRY_FRAMING_Q_RECEIPTS')
                    if output:
                        target = Path(output)
                        target.mkdir(parents=True, exist_ok=True)
                        (target / 'Q14-HTTP-receipts.json').write_text(json.dumps(receipts, ensure_ascii=False, indent=2), encoding='utf-8')
                        (target / 'Q14-serve.log').write_bytes(log_path.read_bytes())


if __name__ == '__main__':
    unittest.main()
