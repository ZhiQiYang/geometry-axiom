"""Issue #509 V1: actual whole-project guide capacity, never an emulated world.

The regression uses the immutable flat-ceiling/2 recipe on three full-sized
3740 x 3301 faces. Each complete candidate is independently checked against the
existing framing oracle. No capacity is inferred from a successful small seed.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

import test_framing_template as framing

GUIDE_LIMIT = 128  # V1 planning model: 119 simultaneously authored lines, 9 spare.


class WholeHouseGuides(framing.FramingTemplateHarness):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='v1-guides-')
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.session = framing.Session(self.executable)
        self.addCleanup(self.finish)
        self.selected = 101
        self.ok('reset')
        for index in range(3):
            self.ok(f'line surface {101 + index} origin {5000 * index} 0 2500 u +x v +y '
                    'outline 0,0 3740,0 3740,3301 0,3301')
        self.seed_sources()

    def finish(self):
        output = os.environ.get('GEOMETRY_V1_RECEIPTS')
        if output:
            target = Path(output)
            target.mkdir(parents=True, exist_ok=True)
            (target / (self._testMethodName + '.json')).write_text(json.dumps({
                'case': self.id(),
                'binary_sha256': hashlib.sha256(Path(self.executable).read_bytes()).hexdigest(),
                'receipts': self.session.receipts}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        self.session.stop()

    def read(self):
        result = self.packet('framing-template-read', {
            'schema': 'framing-template-read/2', 'boundaryId': self.selected,
            'template': {'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': framing.POLICY_A}})
        self.assertTrue(result.get('ok'), 'V1_NATIVE_READ: ' + repr(result))
        return result

    def request(self, **kwargs):
        request = super().request(**kwargs)
        request.update(boundaryId=self.selected, on=self.selected,
                       template={'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': framing.POLICY_A})
        return request

    def assert_full_face(self, pending):
        room = {'outer': [[0, 0], [3740, 0], [3740, 3301], [0, 3301]]}
        parameters = {'P': 915, 'L': 1830, 'gap': 2, 'w': 27, 'M': 367, 'X': 8, 'min_piece': 27}
        oracle = self.oracle.build(room, {'A': 'x', 'a_start': 'min', 'b_start': 'min'}, parameters)
        self.assertEqual([], self.oracle.check(oracle, parameters), 'V1_ORACLE_INDEPENDENT_CHECK')
        self.assertEqual([], oracle['conflicts'])
        self.assertEqual([], oracle['core_limits'])
        expected = []
        for member in oracle['timbers']:
            kind = member['kind'] + (':' + member['role'] if member['kind'] == 'secondary' else '')
            rect = member['rect']
            expected.append((kind, tuple(rect), max(rect[2] - rect[0], rect[3] - rect[1])))
        self.assertEqual(sorted(expected), self.members(pending['preview']['members']), 'V1_EVERY_NATIVE_MEMBER')
        self.assertEqual(53, len(pending['preview']['members']), 'V1_FULL_SIZE_NOT_SMALL_SEED')
        self.assertEqual([363, 730, 1097, 1464, 2198, 2565, 2932, 3117],
                         pending['preview']['marks'], 'V1_EIGHT_GUIDES_PER_FACE')
        origin_x = (self.selected - 101) * 5000
        for member in pending['preview']['members']:
            geometry = member['geometry']
            vertices = [[geometry['origin'][axis] + end * geometry['length'] * geometry['axes'][0][axis]
                         + width * 27 * geometry['axes'][1][axis] + depth * 33 * geometry['axes'][2][axis]
                         for axis in range(3)] for end in (0, 1) for width in (0, 1) for depth in (0, 1)]
            actual = [min(vertex[axis] for vertex in vertices) for axis in range(3)]
            actual += [max(vertex[axis] for vertex in vertices) for axis in range(3)]
            rect = member['rect']
            self.assertEqual([origin_x + rect[0], rect[1], 2506, origin_x + rect[2], rect[3], 2539],
                             actual, 'V1_NATIVE_WORLD_SOLID_NOT_ONLY_PREVIEW_RECT')

    def test_V1_three_faces_cancel_commit_history_and_cold_open(self):
        previous_guides = []
        for index in range(3):
            self.selected = 101 + index
            before = self.snapshot()
            pending = self.accepted(marker=f'V1_FULL_FACE_{index + 1}_ACCEPTED')
            self.assert_full_face(pending)
            self.assertEqual(before, self.snapshot(), 'V1_PREVIEW_ZERO_WRITE')
            cancelled = self.terminal(pending, cancel=True)
            self.assertTrue(cancelled.get('ok') and cancelled.get('cancelled'), cancelled)
            self.assertEqual(before, self.snapshot(), 'V1_CANCEL_ZERO_WRITE')
            pending = self.accepted(marker=f'V1_FULL_FACE_{index + 1}_REPREVIEW')
            committed = self.terminal(pending)
            self.assertTrue(committed.get('ok') and committed.get('history_changed'), committed)
            after = self.ok('dump')['text']
            references = self.ok('references')
            self.assertEqual(8 * (index + 1), len(references['guides']), 'V1_ALL_FORMAL_GUIDES_RETAINED')
            self.assertEqual(53 * (index + 1), len(references['timbers']), 'V1_ALL_FORMAL_TIMBERS_RETAINED')
            self.assertEqual(previous_guides, references['guides'][:len(previous_guides)], 'V1_EARLIER_FACES_UNCHANGED')
            previous_guides = deepcopy(references['guides'])
            self.assertEqual(len(previous_guides), len({guide['id'] for guide in previous_guides}), 'V1_NO_GUIDE_ID_REUSE')
            self.ok('line undo')
            self.assertEqual(before[0], self.ok('dump')['text'], 'V1_ONE_CONFIRM_ONE_HISTORY')
            self.ok('line redo')
            self.assertEqual(after, self.ok('dump')['text'], 'V1_REDO_ALL_GUIDES')
        saved = self.directory / 'three-full-faces.scene'
        saved.write_text(after, encoding='utf-8')
        cold = framing.Session(self.executable)
        try:
            result = cold.command('loadfile ' + str(saved))
            self.assertTrue(result.get('ok'), 'V1_COLD_LOAD_24_GUIDES: ' + repr(result))
            self.assertEqual(after, cold.command('dump')['text'], 'V1_COLD_LOAD_EXACT_DEFINITIONS')
            current = cold.command('references')
            self.assertEqual(previous_guides, current['guides'], 'V1_COLD_LOAD_EXACT_GUIDES')
            self.assertEqual(159, len(current['timbers']), 'V1_COLD_LOAD_ALL_MEMBERS')
            read = self.packet('framing-template-read', {
                'schema': 'framing-template-read/2', 'boundaryId': 103,
                'template': {'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': framing.POLICY_A}}, cold)
            self.assertTrue(read.get('ok'), read)
            self.assertEqual(0, read['generatorInvocations'], 'V1_COLD_LOAD_NEVER_REGENERATES')
        finally:
            cold.stop()

    def test_V1_old_sixteen_guide_scene_is_not_rewritten(self):
        self.ok('reset')
        self.ok('line surface 1 origin 0 0 0 u +x v +y outline 0,0 3740,0 3740,3301 0,3301')
        self.ok('line spec retained 100')
        for identifier in range(1, 17):
            self.ok(f'line guide {identifier} 1 u spec:retained')
        before = self.ok('dump')['text']
        self.assertEqual(16, len(self.ok('references')['guides']))
        path = self.directory / 'old-sixteen.scene'
        path.write_text(before, encoding='utf-8')
        self.ok('loadfile ' + str(path))
        self.assertEqual(before, self.ok('dump')['text'], 'V1_OLD_PROJECT_BYTES_UNCHANGED')

    def full_guides(self):
        text = ('surface 101 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301\n'
                'spec retained 100\nspec replacement 200\n')
        text += ''.join(f'guide {identifier} 101 u spec:retained\n' for identifier in range(1, GUIDE_LIMIT + 1))
        path = self.directory / 'capacity.scene'
        path.write_text(text, encoding='utf-8')
        response = self.cmd('loadfile ' + str(path))
        self.assertTrue(response.get('ok'), 'V1_FULL_GUIDE_CAPACITY_LOAD: ' + repr(response))
        rows = self.ok('references')['guides']
        self.assertEqual(list(range(1, GUIDE_LIMIT + 1)), [row['id'] for row in rows], 'V1_CAPACITY_ALL_IDS')
        self.assertEqual([100] * GUIDE_LIMIT, [row['off'] for row in rows], 'V1_CAPACITY_ALL_EXACT_VALUES')
        self.assertEqual(['spec:retained'] * GUIDE_LIMIT, [row['expression'] for row in rows], 'V1_CAPACITY_ALL_DEFINITIONS')

    def assert_capacity_message(self, response):
        encoded = json.dumps(response, ensure_ascii=False)
        for token in ('CAPACITY', '輔助線', f'目前 {GUIDE_LIMIT}', f'上限 {GUIDE_LIMIT}'):
            self.assertIn(token, encoded, 'V1_CAPACITY_ACTIONABLE_DIAGNOSTIC')
        self.assertTrue('刪除' in encoded or '移除' in encoded, 'V1_CAPACITY_NEXT_ACTION')

    def test_V1_limit_plus_one_refuses_atomically_and_slot_remains_editable(self):
        self.full_guides()
        before = self.snapshot()
        rejected = self.cmd(f'line guide {GUIDE_LIMIT + 1} 101 u spec:retained')
        self.assertFalse(rejected.get('ok'), 'V1_CAP_PLUS_ONE_NOT_TRUNCATED')
        self.assertEqual('CAPACITY', rejected.get('code'), 'G2_LINE_GUIDE_CAPACITY_CODE')
        self.assert_capacity_message(rejected)
        self.assertEqual(before, self.snapshot(), 'V1_CAP_PLUS_ONE_ZERO_WRITE')
        malformed = self.cmd('line guide not-an-id 101 u spec:retained')
        self.assertIs(malformed.get('ok'), False, 'G2_LINE_GUIDE_MALFORMED_REJECTED')
        self.assertNotIn('code', malformed, 'G2_LINE_GUIDE_DIAGNOSTIC_DOES_NOT_LEAK')
        self.assertEqual(before, self.snapshot(), 'G2_LINE_GUIDE_MALFORMED_ZERO_WRITE')
        replaced = self.ok(f'line guide {GUIDE_LIMIT} 101 u spec:replacement')
        self.assertNotIn('code', replaced, 'G2_LINE_GUIDE_SUCCESS_HAS_NO_ERROR_CODE')
        rows = self.ok('references')['guides']
        self.assertEqual(GUIDE_LIMIT, len(rows), 'V1_REPLACE_AT_CAPACITY_NOT_APPEND')
        self.assertEqual((GUIDE_LIMIT, 200, 'spec:replacement'),
                         (rows[-1]['id'], rows[-1]['off'], rows[-1]['expression']))
        self.ok('line undo')
        self.assertEqual(before[0], self.ok('dump')['text'], 'V1_REPLACE_HISTORY')
        self.ok('line redo')
        after = self.ok('dump')['text']
        path = self.directory / 'capacity-cold.scene'
        path.write_text(after, encoding='utf-8')
        cold = framing.Session(self.executable)
        try:
            response = cold.command('loadfile ' + str(path))
            self.assertTrue(response.get('ok'), response)
            self.assertEqual(after, cold.command('dump')['text'], 'V1_FULL_CAPACITY_COLD_EXACT')
        finally:
            cold.stop()

    def test_V1_full_guides_reports_capacity_before_framing_and_keeps_world(self):
        self.full_guides()
        self.seed_sources()
        before = self.snapshot()
        rejected = self.preview()
        self.assertFalse(rejected.get('ok'), 'V1_FRAMING_CAPACITY_REFUSED')
        self.assertEqual('CAPACITY', rejected.get('code'), 'V1_CAPACITY_IS_NOT_GEOMETRY_INVALID')
        self.assertEqual('UNSUPPORTED', rejected.get('status'), 'V1_CAPACITY_IS_NOT_GEOMETRY_INVALID')
        self.assert_capacity_message(rejected)
        self.assertEqual(before, self.snapshot(), 'V1_FRAMING_CAPACITY_ZERO_WRITE')

    def reconnect_existing_chains(self, spare_guides=0):
        """Three independently authored R02 chains, selected explicitly for R03."""
        self.reconnect_chains = {}
        for index in range(3):
            face = 101 + index
            finish, fill, host, grid = 701 + index, 801 + index, 901 + index, 1001 + index
            operations = [
                {'op': 'put-finish-surface', 'value': {
                    'id': finish, 'name': f'已鋪排的面 {face}', 'boundaryId': face,
                    'frame': {'origin': [5000 * index, 0, 2500], 'U': '+X', 'V': '+Y', 'N': '+Z'},
                    'structureSide': 1, 'obstacles': []}},
                {'op': 'put-panel-fill', 'value': {
                    'id': fill, 'finishSurfaceId': finish,
                    'panel': {'id': 'r03-board', 'version': 1}, 'lengthAlong': 'v',
                    'origin': [0, 0], 'gap': 2, 'pattern': 'straight',
                    'threshold': {'parameterId': 90, 'fieldId': 1}}},
                {'op': 'put-derived-placement', 'value': {'id': host, 'fillId': fill, 'h': 33}},
            ]
            pending = self.packet('panel-fill-preview', {
                'schema': 'panel-fill-transaction/1',
                'expectedRevision': self.ok('engineering-read')['revision'], 'operations': operations})
            self.assertTrue(pending.get('ok') and pending.get('preview', {}).get('valid'),
                            'H1_RECONNECT_R02_FIXTURE: ' + repr(pending))
            self.ok('panel-fill-confirm ' + str(pending['preview']['token']))
            self.ok(f'line grid {grid} on {host} from-fill {fill} main-along v')
            self.reconnect_chains[face] = {'fillId': fill, 'hostId': host, 'gridId': grid}
        if spare_guides:
            scene = self.ok('dump')['text'] + '\nspec reconnect_spare 100\n'
            scene += ''.join(f'guide {identifier} 101 u spec:reconnect_spare\n'
                             for identifier in range(1, spare_guides + 1))
            path = self.directory / 'existing-chains-with-spare-guides.scene'
            path.write_text(scene, encoding='utf-8')
            self.ok('loadfile ' + str(path))

    @staticmethod
    def reconnect_chain_definitions(scene):
        return '\n'.join(line for line in scene.splitlines() if line.startswith(
            ('finish-surface ', 'panel-fill ', 'derived-placement ', 'grid ')))

    def reconnect_preview(self):
        request = self.request()
        request['existing'] = deepcopy(self.reconnect_chains[self.selected])
        return self.packet('framing-template-preview', request)

    def reconnect_accepted(self):
        pending = self.reconnect_preview()
        self.assertTrue(pending.get('ok') and pending.get('preview', {}).get('valid'),
                        f'H1_RECONNECT_EXISTING_FACE_{self.selected}_ACCEPTED: {pending!r}')
        self.assertEqual(self.reconnect_chains[self.selected], pending['preview'].get('existing'),
                         'H1_RECONNECT_EXPLICIT_CHAIN_RETAINED')
        self.assert_full_face(pending)
        self.assertTrue(all(member['geometry']['surface'] == self.reconnect_chains[self.selected]['hostId']
                            for member in pending['preview']['members']),
                        'H1_RECONNECT_EVERY_MEMBER_ON_AUTHORED_HOST')
        return pending

    def test_H1_reconnected_three_existing_fills_keep_ids_oracle_and_history(self):
        self.reconnect_existing_chains()
        chains = self.reconnect_chain_definitions(self.ok('dump')['text'])
        for index in range(3):
            self.selected = 101 + index
            before = self.snapshot()
            pending = self.reconnect_accepted()
            self.assertEqual(before, self.snapshot(), 'H1_RECONNECT_EXISTING_PREVIEW_ZERO_WRITE')
            self.assertTrue(self.terminal(pending, cancel=True).get('cancelled'))
            self.assertEqual(before, self.snapshot(), 'H1_RECONNECT_EXISTING_CANCEL_ZERO_WRITE')
            retry = self.reconnect_accepted()
            self.assertEqual(pending['preview']['members'], retry['preview']['members'],
                             'H1_RECONNECT_EXISTING_RETRY_SAME_IDS')
            self.assertTrue(self.terminal(retry).get('history_changed'))
            after = self.ok('dump')['text']
            self.assertEqual(chains, self.reconnect_chain_definitions(after),
                             'H1_RECONNECT_R02_DEFINITIONS_BYTE_EQUAL')
            references = self.ok('references')
            self.assertEqual(8 * (index + 1), len(references['guides']),
                             'H1_RECONNECT_ALL_EXISTING_FACE_GUIDES')
            self.assertEqual(53 * (index + 1), len(references['timbers']),
                             'H1_RECONNECT_ALL_EXISTING_FACE_MEMBERS')
            self.ok('line undo')
            self.assertEqual(before[0], self.ok('dump')['text'], 'H1_RECONNECT_EXISTING_ONE_HISTORY')
            self.ok('line redo')
            self.assertEqual(after, self.ok('dump')['text'], 'H1_RECONNECT_EXISTING_REDO')
        path = self.directory / 'three-existing-fills.scene'
        path.write_text(after, encoding='utf-8')
        cold = framing.Session(self.executable)
        try:
            self.assertTrue(cold.command('loadfile ' + str(path)).get('ok'))
            self.assertEqual(after, cold.command('dump')['text'], 'H1_RECONNECT_EXISTING_COLD_BYTES')
            self.assertEqual(24, len(cold.command('references')['guides']))
            self.assertEqual(159, len(cold.command('references')['timbers']))
        finally:
            cold.stop()

    def test_H1_third_existing_face_capacity_refusal_names_face_and_recovers(self):
        self.reconnect_existing_chains(spare_guides=112)
        chains = self.reconnect_chain_definitions(self.ok('dump')['text'])
        for face in (101, 102):
            self.selected = face
            pending = self.reconnect_accepted()
            self.assertTrue(self.terminal(pending).get('history_changed'))
        self.selected = 103
        before = self.snapshot()
        self.assertEqual(128, len(self.ok('references')['guides']))
        rejected = self.reconnect_preview()
        self.assertFalse(rejected.get('ok'), 'H1_RECONNECT_THIRD_FACE_REFUSED')
        self.assertEqual('CAPACITY', rejected.get('code'), 'H1_RECONNECT_THIRD_FACE_CAPACITY_CODE')
        self.assertEqual('UNSUPPORTED', rejected.get('status'), 'H1_RECONNECT_CAPACITY_NOT_INVALID_GEOMETRY')
        message = rejected.get('error', '')
        for fragment in ('面 #103', '輔助線', '目前 128', '本次新增 8', '上限 128', '刪除', '拆分專案'):
            self.assertIn(fragment, message, 'H1_RECONNECT_THIRD_FACE_NAMED_CHINESE_DIAGNOSTIC')
        self.assertEqual(before, self.snapshot(), 'H1_RECONNECT_THIRD_FACE_CAPACITY_ZERO_WRITE')
        self.assertNotIn('preview', rejected, 'H1_RECONNECT_REFUSAL_HAS_NO_CONFIRMABLE_CANDIDATE')
        self.ok('line undo')
        self.assertEqual(53, len(self.ok('references')['timbers']), 'H1_RECONNECT_REJECTION_NO_HISTORY')
        self.ok('line redo')
        self.assertEqual(before[0], self.ok('dump')['text'], 'H1_RECONNECT_REJECTION_REDO_BYTES')
        for identifier in range(1, 9):
            self.ok(f'line delete guide {identifier}')
        retry = self.reconnect_accepted()
        self.assertTrue(self.terminal(retry).get('history_changed'), 'H1_RECONNECT_AFTER_CAPACITY_RECOVERS')
        references = self.ok('references')
        self.assertEqual(128, len(references['guides']), 'H1_RECONNECT_RETRY_FULL_CAPACITY')
        self.assertEqual(159, len(references['timbers']), 'H1_RECONNECT_RETRY_THREE_COMPLETE_FACES')
        self.assertEqual(chains, self.reconnect_chain_definitions(self.ok('dump')['text']),
                         'H1_RECONNECT_CAPACITY_RETRY_RETAINS_R02')



if __name__ == '__main__':
    unittest.main(verbosity=2)
