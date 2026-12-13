"""W8: real native multi-face candidates, independent per-face oracle and I8.

The production generator is never imported.  The existing Python oracle builds
expected members and its independent checker verifies them.  Single-face native
previews provide a second comparison for sources, support and world geometry.
Only transaction metadata and the one generated host id are normalized; no
geometry, source, member or support fields are removed to make a comparison pass.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path
import sys
import unittest
from unittest import mock

import test_framing_template as single
import geo300_scene_generator as capacity_scene
from test_timber_edit import Session


class FramingTemplateBatch(single.FramingTemplateHarness):
    def setUp(self):
        super().setUp()
        self.rooms = {1: (3740, 2000), 2: (2000, 3740)}
        self.ok('line surface 2 origin 8000 100 2800 u +y v -x '
                'outline 0,0 2000,0 2000,3740 0,3740')

    def source_capacity(self, resource):
        name = {'placements':'WORLD_MAX_PLACEMENTS','guides':'WORLD_MAX_GUIDES'}[resource]
        pattern = r'^#define\s+' + name + r'\s+(\w+)\s*$'
        matches = re.findall(pattern, (single.ROOT / 'current_geometry.c').read_text(), re.M)
        self.assertEqual(1, len(matches), 'W8_SOURCE_NATIVE_CAPACITY_DECLARATION')
        if not matches[0].isdigit():
            # H1 (#02-P1) declares the guide limit through the kernel's own
            # GEO_GUIDE_CAPACITY; resolve that one source alias, never the reply.
            alias = r'^#define\s+' + matches[0] + r'\s+(\d+)\s*$'
            matches = re.findall(alias, (single.ROOT / 'geometry-core/kernel/guides.h').read_text(), re.M)
            self.assertEqual(1, len(matches), 'W8_SOURCE_NATIVE_CAPACITY_ALIAS')
        value = int(matches[0])
        self.assertGreaterEqual(value, 8, 'W8_SOURCE_NATIVE_CAPACITY_FIXTURE_DOMAIN')
        return value

    def finish(self):
        output = os.environ.get('GEOMETRY_W8_RECEIPTS')
        if output:
            target = Path(output)
            target.mkdir(parents=True, exist_ok=True)
            (target / (self._testMethodName + '.json')).write_text(json.dumps({
                'case': self.id(),
                'binary_sha256': hashlib.sha256(Path(self.executable).read_bytes()).hexdigest(),
                'receipts': self.session.receipts}, ensure_ascii=False, indent=2), encoding='utf-8')
        self.session.stop()

    def face(self, identifier, corner='min-min'):
        value = super().request()
        for key in ('schema', 'expectedRevision', 'contextKey', 'definitionFingerprint'):
            del value[key]
        value['boundaryId'] = value['on'] = identifier
        value['layout'] = {'corner': corner, 'lengthAlong': 'v' if identifier == 1 else 'u'}
        if identifier == 2:
            value['template'] = {'id': 'flat-ceiling', 'version': 2,
                                 'policyFingerprint': single.POLICY_A}
        return value

    def batch_request(self, faces=None):
        read = self.read()
        return {'schema': 'framing-template-batch-generate/1',
                'expectedRevision': read['revision'], 'contextKey': read['contextKey'],
                'definitionFingerprint': read['definitionFingerprint'],
                'faces': deepcopy(faces if faces is not None else [self.face(1), self.face(2)])}

    def batch(self, faces=None, request=None):
        return self.packet('framing-template-batch-preview',
                           request if request is not None else self.batch_request(faces))

    def accepted_batch(self, faces=None):
        result = self.batch(faces)
        self.assertTrue(result.get('ok') and result.get('preview', {}).get('valid'),
                        'W8_BATCH_PREVIEW_AVAILABLE: ' + repr(result))
        self.assertEqual('framing-template-batch-preview/1', result['preview']['schema'])
        self.assertFalse(result['history_changed'], 'W8_PREVIEW_NOT_COMMIT')
        return result

    def terminal_batch(self, pending, cancel=False, owner=None):
        return self.cmd('framing-template-batch-' + ('cancel' if cancel else 'confirm') + ' ' +
                        str(pending['preview']['token']) + ' ' + (owner or pending['ownerKey']))

    def full_state(self):
        return self.snapshot(), self.ok('identity-read')

    @staticmethod
    def normalized_preview(preview, boundary):
        out = deepcopy(preview)
        for key in ('token', 'revision', 'definitionFingerprint'):
            out.pop(key, None)  # whole-candidate metadata, never per-face geometry
        hosts = {member['geometry']['surface'] for member in out['members']}
        if len(hosts) != 1:
            raise AssertionError('W8_ONE_ORDINARY_HOST_PER_FACE: ' + repr(hosts))
        for member in out['members']:
            member['geometry']['surface'] = 'generated-host-for-boundary:' + str(boundary)
        return out

    def single_preview(self, face):
        read = self.read()
        request = {'schema': 'framing-template-generate/1',
                   'expectedRevision': read['revision'], 'contextKey': read['contextKey'],
                   'definitionFingerprint': read['definitionFingerprint'], **deepcopy(face)}
        result = self.packet('framing-template-preview', request)
        self.assertTrue(result.get('ok') and result.get('preview', {}).get('valid'),
                        'W8_SINGLE_REFERENCE_REACHED: ' + repr(result))
        self.assertTrue(super().terminal(result, cancel=True)['cancelled'])
        return result['preview']

    def check_oracle(self, face, preview):
        width, height = self.rooms[face['boundaryId']]
        room = {'outer': [[0, 0], [width, 0], [width, height], [0, height]]}
        along = face['layout']['lengthAlong']
        starts = face['layout']['corner'].split('-')
        layout = {'A': 'x' if along == 'v' else 'y',
                  'a_start': starts[0 if along == 'v' else 1],
                  'b_start': starts[1 if along == 'v' else 0]}
        params = {'P': 915, 'L': 1830, 'gap': 2, 'w': 27, 'M': 367, 'X': 8, 'min_piece': 27}
        expected = self.oracle.build(room, layout, params)
        self.assertEqual([], expected['conflicts'], 'W8_ORACLE_NO_CONFLICT')
        self.assertEqual([], expected['core_limits'], 'W8_ORACLE_NO_CORE_LIMIT')
        self.assertEqual([], self.oracle.check(expected, params), 'W8_ORACLE_INDEPENDENT_CHECK')
        members = [(t['kind'] + (':' + t['role'] if t['kind'] == 'secondary' else ''),
                    tuple(t['rect']), max(t['rect'][2] - t['rect'][0], t['rect'][3] - t['rect'][1]))
                   for t in expected['timbers']]
        self.assertEqual(sorted(members), [(m['kind'], tuple(m['rect']), m['length'])
                                          for m in preview['members']], 'W8_ORACLE_EVERY_MEMBER_ORDER')
        # Feed the actual product rectangles back to the independently written
        # checker, preserving the oracle's semantic identities by ordinal.
        actual = deepcopy(expected)
        oracle_order = sorted(actual['timbers'], key=lambda t: (
            t['kind'] + (':' + t['role'] if t['kind'] == 'secondary' else ''), tuple(t['rect'])))
        for member, row in zip(oracle_order, preview['members']):
            member['rect'] = tuple(row['rect'])
        self.assertEqual([], self.oracle.check(actual, params), 'W8_ACTUAL_INDEPENDENT_CHECK')

    def rejected(self, faces, code, failed_face=None):
        before = self.full_state()
        result = self.batch(faces)
        self.assertFalse(result.get('ok'), 'W8_ANY_FACE_REJECTS_WHOLE_BATCH')
        self.assertEqual(code, result.get('code'), 'W8_REJECTION_CAUSE: ' + repr(result))
        self.assertFalse(result.get('preview', {}).get('valid'), 'W8_REJECTED_HAS_NO_VALID_CANDIDATE')
        self.assertIsNone(result.get('preview', {}).get('token'), 'W8_REJECTED_HAS_NO_TOKEN')
        self.assertNotIn('ownerKey', result, 'W8_REJECTED_HAS_NO_OWNER')
        if failed_face is not None:
            self.assertEqual(failed_face, result['preview']['failedFace'], 'W8_REJECTION_NAMES_FACE')
        self.assertEqual(before, self.full_state(), 'W8_REJECT_ZERO_WORLD_HISTORY_IDS')
        return result

    def test_W801_batch_native_entry_summary_and_cancel(self):
        before = self.full_state()
        pending = self.accepted_batch()
        report = pending['preview']
        self.assertEqual((0, 66, 66, 512), tuple(report[k] for k in
                         ('existingMembers', 'addedMembers', 'totalMembers', 'capacity')),
                         'W8_GLOBAL_CAPACITY_SUMMARY')
        self.assertEqual([(0, 1, 1, 33, 33), (1, 2, 2, 33, 66)],
                         [tuple(row[k] for k in ('index', 'boundaryId', 'on', 'memberCount', 'cumulativeMembers'))
                          for row in report['faces']], 'W8_ORDERED_FACE_SUMMARIES')
        self.assertEqual(before, self.full_state(), 'W8_PREVIEW_ZERO_WORLD_HISTORY_IDS')
        self.assertTrue(self.terminal_batch(pending, cancel=True).get('cancelled'), 'W8_CANCEL_ENTRY')
        self.assertEqual(before, self.full_state(), 'W8_CANCEL_ZERO_WORLD_HISTORY_IDS')
        self.assertFalse(self.terminal_batch(pending).get('ok'), 'W8_CANCELLED_TOKEN_CANNOT_COMMIT')

    def test_W802_small_combinations_equal_singles_and_oracle(self):
        # All nonempty subsets of two faces, both orders, all four corners.
        # Each singleton reference starts from the same unchanged base World.
        before = self.full_state()
        for corner in ('min-min', 'max-min', 'min-max', 'max-max'):
            faces = {i: self.face(i, corner) for i in (1, 2)}
            expected = {i: self.single_preview(faces[i]) for i in faces}
            for order in ((1,), (2,), (1, 2), (2, 1)):
                with self.subTest(corner=corner, order=order):
                    pending = self.accepted_batch([faces[i] for i in order])
                    hosts = []
                    for identifier, row in zip(order, pending['preview']['faces']):
                        self.assertEqual(identifier, row['boundaryId'], 'W8_INPUT_ORDER_PRESERVED')
                        actual = row['preview']
                        self.assertEqual(self.normalized_preview(expected[identifier], identifier),
                                         self.normalized_preview(actual, identifier),
                                         'W8_BATCH_EQUALS_SINGLE_ALL_VALUES')
                        self.check_oracle(faces[identifier], actual)
                        hosts.append(actual['members'][0]['geometry']['surface'])
                    self.assertEqual(len(order), len(set(hosts)), 'W8_DISTINCT_FORMAL_HOSTS')
                    self.assertTrue(self.terminal_batch(pending, cancel=True)['cancelled'])
                    self.assertEqual(before, self.full_state(), 'W8_ENUMERATION_ZERO_WRITE')

    def test_W803_one_commit_one_undo_redo_and_cold_ordinary_definitions(self):
        before = self.ok('dump')['text']
        pending = self.accepted_batch()
        confirmed = self.terminal_batch(pending)
        self.assertTrue(confirmed.get('ok') and confirmed.get('history_changed'), 'W8_ATOMIC_CONFIRM')
        self.assertEqual(int(confirmed['before_revision']) + 1, int(confirmed['revision']),
                         'W8_EXACTLY_ONE_REVISION')
        after = self.ok('dump')['text']
        preview_geometry = [m['geometry'] for row in pending['preview']['faces'] for m in row['preview']['members']]
        self.assertEqual(preview_geometry, [m['geometry'] for m in self.ok('references')['timbers']],
                         'W8_CONFIRM_PUBLISHES_EXACT_PREVIEW')
        self.assertEqual(2, sum(l.startswith('derived-placement ') for l in after.splitlines()),
                         'W8_TWO_ORDINARY_HOSTS')
        self.assertNotIn('framing-template-batch', after, 'W8_NO_BATCH_OWNER_OR_RESULT_CACHE')
        self.assertFalse(self.terminal_batch(pending).get('ok'), 'W8_CONFIRM_EXACTLY_ONCE')
        self.ok('line undo')
        self.assertEqual(before, self.ok('dump')['text'], 'W8_ONE_UNDO_ALL_FACES')
        self.ok('line redo')
        self.assertEqual(after, self.ok('dump')['text'], 'W8_ONE_REDO_ALL_FACES')
        path = self.directory / 'multi-face.scene'
        path.write_text(after, encoding='utf-8')
        cold = Session(self.executable)
        try:
            loaded = cold.command('loadfile ' + str(path))
            self.assertTrue(loaded.get('ok'), 'W8_COLD_NATIVE_REVALIDATION: ' + repr(loaded))
            self.assertEqual(after, cold.command('dump')['text'], 'W8_COLD_ORDINARY_DEFINITIONS')
            read = self.packet('framing-template-read', {'schema': 'framing-template-read/1', 'boundaryId': 1}, cold)
            self.assertEqual(0, read['generatorInvocations'], 'W8_COLD_NO_GENERATOR')
            self.assertEqual(preview_geometry, [m['geometry'] for m in cold.command('references')['timbers']],
                             'W8_COLD_NATIVE_GEOMETRY')
        finally:
            cold.stop()

    def test_W804_later_scope_and_native_failure_are_atomic(self):
        faces = [self.face(1), self.face(2)]
        self.ok('line surface 2 origin 8000 100 2800 u +y v -x '
                'outline 0,0 2000,0 2000,3740 0,3740 hole 500,500 700,500 700,700 500,700')
        self.rejected(faces, 'UNSUPPORTED_SCOPE', 1)
        self.ok('line surface 2 origin 8000 100 2800 u +y v -x '
                'outline 0,0 2000,0 2000,1740 1700,1740 1700,3740 0,3740')
        self.rejected(faces, 'UNSUPPORTED_SCOPE', 1)
        # This rectangle passes the pure geometry proposal but fails actual R43.
        self.ok('line surface 2 origin 8000 100 2800 u +y v -x '
                'outline 0,0 2000,0 2000,3720 0,3720')
        self.rejected(faces, 'NATIVE_INVALID', 1)
        self.ok('line surface 2 origin 8000 100 2800 u +y v -x '
                'outline 0,0 2000,0 2000,3740 0,3740')
        self.ok('line column 1 at 20000 20000 size 100 100 z 0 3000')
        self.rejected(faces, 'UNSUPPORTED_SCOPE', 0)

    def test_W805_each_face_has_explicit_fields_and_scope_whitelist(self):
        base = [self.face(1), self.face(2)]
        for key in ('on', 'layout', 'sources', 'material', 'parameters'):
            with self.subTest(missing=key):
                faces = deepcopy(base); del faces[1][key]
                self.rejected(faces, 'SCHEMA', 1)
        for template in ({'id': 'flat-ceiling', 'version': 3, 'policyFingerprint': '1' * 64},
                         {'id': 'flat-ceiling', 'version': 4, 'policyFingerprint': '2' * 64},
                         {'id': 'flat-ceiling-rbutt', 'version': 1, 'policyFingerprint': '3' * 64}):
            with self.subTest(template=template):
                faces = deepcopy(base); faces[1]['template'] = template
                self.rejected(faces, 'UNSUPPORTED_SCOPE', 1)
        for variant in ('empty', 'too-many', 'extra-key', 'bad-context', 'bad-revision'):
            request = self.batch_request(base)
            expected = 'SCHEMA'
            if variant == 'empty': request['faces'] = []
            if variant == 'too-many': request['faces'] = base * (self.source_capacity('placements') // 2 + 1)
            if variant == 'extra-key': request['ignored'] = 1
            if variant == 'bad-context': request['contextKey'] = '0' * 64; expected = 'CONTEXT'
            if variant == 'bad-revision': request['expectedRevision'] = str(int(request['expectedRevision']) + 1); expected = 'STALE'
            before = self.full_state()
            result = self.batch(request=request)
            self.assertFalse(result.get('ok'), 'W8_STRICT_BATCH_ENVELOPE')
            self.assertEqual(expected, result.get('code'), variant + ': ' + repr(result))
            if variant in ('bad-context', 'bad-revision'):
                # A request-wide seal failure names no face (W8-BATCH.md: failedFace null).
                self.assertIsNone(result['preview']['failedFace'], 'W8_GLOBAL_SEAL_NAMES_NO_FACE: ' + repr(result))
                self.assertFalse([row for row in result['preview']['faces'] if row.get('code') in ('CONTEXT', 'STALE')],
                                 'W8_GLOBAL_SEAL_NOT_FACE_CODE: ' + repr(result))
            self.assertEqual(before, self.full_state(), 'W8_BAD_ENVELOPE_ZERO_WRITE')

    def test_W806_duplicate_boundary_including_other_frame_rejected(self):
        face = self.face(1)
        self.rejected([face, deepcopy(face)], 'DUPLICATE_BOUNDARY', 1)
        self.ok('line placement 3 on boundary 1 origin 0 0 2800 u +x v +y')
        other = deepcopy(face); other['on'] = 3
        self.rejected([face, other], 'DUPLICATE_BOUNDARY', 1)

    def test_W807_global_512_exact_boundary_and_first_overflow_face(self):
        original = self.ok('dump')['text']
        for existing in (446, 447):
            with self.subTest(existing=existing):
                path = self.directory / 'capacity.scene'
                spec = capacity_scene.room_spec(existing, surface=3, grid=100, x0=20000)
                room = capacity_scene.build_room(spec, 1000, existing - 4 - len(spec['u_lines']))
                self.assertEqual([], capacity_scene.check_room(room), 'W8_CAPACITY_FIXTURE_GEOMETRY')
                lines = room['head'] + [line for block in room['blocks']
                                        for line in (block['timber'], block['place'])]
                path.write_text(original + '\n'.join(lines) + '\n', encoding='utf-8')
                self.ok('loadfile ' + str(path))
                timbers = self.ok('references')['timbers']
                self.assertEqual(existing, len(timbers), 'W8_REAL_EXISTING_TIMBERS')
                self.assertTrue(all(t['geometry'] is not None for t in timbers),
                                'W8_CAPACITY_USES_PLACED_NATIVE_MEMBERS')
                if existing == 446:
                    pending = self.accepted_batch()
                    self.assertEqual(512, pending['preview']['totalMembers'], 'W8_CAPACITY_512_ALLOWED')
                    self.assertTrue(self.terminal_batch(pending, cancel=True)['cancelled'])
                else:
                    rejected = self.rejected([self.face(1), self.face(2)], 'CAPACITY', 1)
                    report = rejected['preview']
                    self.assertEqual((447, 66, 513), tuple(report[k] for k in
                                     ('existingMembers', 'addedMembers', 'totalMembers')),
                                     'W8_CAPACITY_NEVER_TRUNCATES')
                    self.assertEqual([480, 513], [r['cumulativeMembers'] for r in report['faces']],
                                     'W8_CAPACITY_PREFIX_NAMES_SECOND_FACE')

    def test_W808_guide_and_placement_limits_are_not_timber_capacity(self):
        original = self.ok('dump')['text']
        self.ok('line spec w8_existing_guide 100')
        guide_capacity = self.source_capacity('guides')
        for identifier in range(100, 100 + guide_capacity - 7):
            self.ok(f'line guide {identifier} 1 u spec:w8_existing_guide')
        # 9 existing guides + 4 marks per face: the second face needs 17 of 16.
        self.assert_capacity_row(self.rejected([self.face(1), self.face(2)], 'CAPACITY', 1), 'guides', guide_capacity + 1, guide_capacity)
        path = self.directory / 'restore.scene'
        path.write_text(original, encoding='utf-8'); self.ok('loadfile ' + str(path))
        placement_capacity = self.source_capacity('placements')
        for identifier in range(3, placement_capacity):
            self.ok(f'line placement {identifier} on boundary 1 origin 0 0 {3000+identifier} u +x v +y')
        # 15 existing placements + one host per face: the second face needs 17 of 16.
        self.assert_capacity_row(self.rejected([self.face(1), self.face(2)], 'CAPACITY', 1), 'placements', placement_capacity + 1, placement_capacity)

    def assert_capacity_row(self, result, resource, required, limit):
        preview = result['preview']
        self.assertTrue(preview['countsComplete'], 'W8_CAPACITY_COUNTS_COMPLETE: ' + repr(preview))
        row = preview['faces'][1]
        self.assertEqual(resource, row.get('resource'), 'W8_CAPACITY_RESOURCE: ' + repr(row))
        self.assertEqual((required, limit), (row.get('required'), row.get('limit')),
                         'W8_CAPACITY_REQUIRED_LIMIT: ' + repr(row))
        self.assertNotIn('resource', preview['faces'][0], 'W8_CAPACITY_ONLY_FIRST_OVERFLOW_ROW: ' + repr(preview))

    def test_W809_pending_wrong_owner_and_foreign_token_keep_candidate(self):
        single_pending = super().accepted()
        before = self.full_state()
        self.assertEqual('PENDING', self.batch().get('code'), 'W8_DOES_NOT_REPLACE_SINGLE_CANDIDATE')
        self.assertFalse(self.cmd('framing-template-batch-confirm ' + str(single_pending['preview']['token']) +
                                 ' ' + single_pending['ownerKey']).get('ok'), 'W8_FOREIGN_SINGLE_TOKEN')
        self.assertTrue(super().terminal(single_pending, cancel=True)['cancelled'])
        self.assertEqual(before, self.full_state(), 'W8_SINGLE_CANDIDATE_STILL_CANCELLABLE')
        pending = self.accepted_batch()
        self.assertFalse(self.terminal_batch(pending, owner='0' * 64).get('ok'), 'W8_OWNER_REQUIRED')
        self.assertFalse(self.cmd('framing-template-confirm ' + str(pending['preview']['token']) +
                                 ' ' + pending['ownerKey']).get('ok'), 'W8_FOREIGN_BATCH_TOKEN')
        self.assertEqual('PENDING', self.batch().get('code'), 'W8_DOES_NOT_REPLACE_OWN_CANDIDATE')
        self.assertTrue(self.terminal_batch(pending, cancel=True)['cancelled'], 'W8_PENDING_LEASE_RELEASED')

    def test_W810_stale_and_failed_preview_keep_history(self):
        before_marker = self.ok('dump')['text']
        self.ok('line spec w8_history_marker 9')
        pending = self.accepted_batch()
        self.ok('line spec w8_history_marker 10')
        before_stale = self.full_state()
        self.assertFalse(self.terminal_batch(pending).get('ok'), 'W8_STALE_CONFIRM_REJECTED')
        self.assertEqual(before_stale, self.full_state(), 'W8_STALE_CONFIRM_ZERO_WRITE')
        self.ok('line undo')
        faces = [self.face(1), self.face(2)]; faces[1]['on'] = 999
        self.rejected(faces, 'UNSUPPORTED_SCOPE', 1)
        self.ok('line undo')
        self.assertEqual(before_marker, self.ok('dump')['text'], 'W8_FAILURE_ADDS_NO_HISTORY_FRAME')

    def test_W811_identity_settles_once_without_preview_serial_consumption(self):
        self.ok('identity-epoch ' + 'a' * 32)
        self.ok('line identity-ledger activate')
        before = self.full_state()
        first = self.accepted_batch()
        self.assertEqual(before, self.full_state(), 'W8_PREVIEW_DOES_NOT_CONSUME_SERIALS')
        self.assertTrue(self.terminal_batch(first, cancel=True)['cancelled'])
        self.assertEqual(before, self.full_state(), 'W8_CANCEL_DOES_NOT_CONSUME_SERIALS')
        second = self.accepted_batch()
        self.assertTrue(self.terminal_batch(second).get('ok'), 'W8_IDENTITY_COMMIT')
        after = self.full_state()
        old_marks = {(m['kind'], m['id']): m['mark'] for m in before[1]['marks']}
        new_marks = {(m['kind'], m['id']): m['mark'] for m in after[1]['marks']}
        self.assertTrue(all(new_marks[key] == value for key, value in old_marks.items()),
                        'W8_OLD_IDENTITIES_CONTINUE')
        self.assertEqual(len(new_marks) - len(old_marks), int(after[1]['nextSerial']) - int(before[1]['nextSerial']),
                         'W8_WHOLE_BATCH_ONE_IDENTITY_SETTLEMENT')
        self.ok('line undo')
        self.assertEqual(before[0][0], self.ok('dump')['text'], 'W8_UNDO_ALL_IDENTITIES')
        self.ok('line redo')
        self.assertEqual(after[0][0], self.ok('dump')['text'], 'W8_REDO_ORIGINAL_IDENTITIES')
        self.assertEqual(after[1]['nextSerial'], self.ok('identity-read')['nextSerial'],
                         'W8_REDO_DOES_NOT_REISSUE')

    def test_W812_shared_wall_keeps_independent_objects_and_face_sources(self):
        self.ok('line surface 2 origin 3740 0 2500 u +x v +y '
                'outline 0,0 3740,0 3740,2000 0,2000')
        operations = [{'op': 'publish-material', 'value': {'id': 'r03-board', 'version': 2,
                      'kind': 'panel', 'name': '第二面明選厚板', 'width': 915, 'length': 1830, 'thickness': '9'}},
                      {'op': 'put-parameter', 'value': {'id': 91, 'name': '第二面承接', 'fields': [
                          {'id': 1, 'name': 'X', 'type': 'dimension', 'input': '9'}]}}]
        source = self.packet('engineering-preview', {'schema': 'engineering-transaction/1',
                             'expectedRevision': self.ok('engineering-read')['revision'], 'operations': operations})
        self.assertTrue(source.get('ok') and source['preview']['valid'], 'W8_DISTINCT_SOURCES_SETUP')
        self.ok('engineering-confirm ' + str(source['preview']['token']))
        faces = [self.face(1), self.face(2)]
        faces[1]['layout']['lengthAlong'] = 'v'
        faces[1]['sources'] = {'panel': {'id': 'r03-board', 'version': 2},
                               'threshold': {'parameterId': 91, 'fieldId': 1}}
        expected = [self.single_preview(face) for face in faces]
        pending = self.accepted_batch(faces)
        for face, expected_face, row in zip(faces, expected, pending['preview']['faces']):
            self.assertEqual(face['sources'], row['preview']['sources'], 'W8_EACH_FACE_KEEPS_SOURCES')
            self.assertEqual(self.normalized_preview(expected_face, face['boundaryId']),
                             self.normalized_preview(row['preview'], face['boundaryId']),
                             'W8_SHARED_WALL_NO_CROSS_FACE_DEDUP')
        self.assertEqual(66, pending['preview']['addedMembers'], 'W8_SHARED_WALL_BOTH_FRAMES_RETAINED')
        self.assertTrue(self.terminal_batch(pending)['ok'])
        timbers = self.ok('references')['timbers']
        self.assertEqual(66, len({t['id'] for t in timbers}), 'W8_DISTINCT_MEMBER_IDENTITIES')
        self.assertEqual({2506, 2509}, {t['geometry']['origin'][2] for t in timbers},
                         'W8_EACH_FACE_NATIVE_PANEL_THICKNESS')

    def transport(self):
        # Import the requested module without importing another unittest class
        # into this module's namespace (which would duplicate its test census).
        directory = single.ROOT / 'geometry-web'
        spec = importlib.util.spec_from_file_location('w8_batch_transport_under_test',
                                                      os.environ.get('GEOMETRY_TEST_BATCH_TRANSPORT', directory / 'framing_template_batch_transport.py'))
        self.assertTrue(Path(spec.origin).is_file(), 'W8_TRANSPORT_AVAILABLE')
        module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(directory))
        try:
            spec.loader.exec_module(module)
        finally:
            sys.path.pop(0)
        return module

    def test_W813_transport_rejects_malformed_envelopes_before_private_file(self):
        transport = self.transport()
        valid = self.batch_request()
        cases = [b'', b'null', b'[]', b'{"schema":"a","schema":"b"}',
                 b'{"x":NaN}', b'\xff', b'{"x":"\\u0000"}', b' ' * (transport.MAX_BYTES + 1)]
        # A well-formed 17-row request is now forwarded to native; the added
        # H2 native test proves exact-byte forwarding and zero-write refusal.
        for key, replacement in (('faces', []), ('faces', [None]),
                                 ('contextKey', 'x' * 64), ('expectedRevision', True),
                                 ('expectedRevision', '18446744073709551616')):
            value = deepcopy(valid); value[key] = replacement; cases.append(json.dumps(value).encode())
        value = deepcopy(valid); value['path'] = '/tmp/client-controlled-input.json'
        cases.append(json.dumps(value).encode())
        calls = []
        for body in cases:
            with self.subTest(body=body[:100]):
                result = json.loads(transport.request(body, lambda cmd: calls.append(cmd), mode='preview'))
                self.assertFalse(result.get('ok'), 'W8_TRANSPORT_BAD_ENVELOPE')
                self.assertEqual('SCHEMA', result.get('code'), 'W8_TRANSPORT_SCHEMA_CODE')
                self.assertEqual([], calls, 'W8_TRANSPORT_NEVER_FORWARDS_CLIENT_PATH')
        for mode in ('confirm', 'cancel'):
            for value in ({'token': True, 'ownerKey': 'a' * 64}, {'token': 0, 'ownerKey': 'a' * 64},
                          {'token': 1, 'ownerKey': 'a' * 64 + '\nline reset'},
                          {'token': 1, 'ownerKey': 'a' * 64, 'path': 'ignored'}):
                result = json.loads(transport.request(json.dumps(value).encode(),
                                                      lambda cmd: calls.append(cmd), mode=mode))
                self.assertFalse(result.get('ok'), 'W8_TRANSPORT_TOKEN_NOT_COMMAND_INJECTION')
                self.assertEqual([], calls, 'W8_TRANSPORT_TOKEN_NO_CALL')

    def test_W814_transport_reaches_native_and_cleans_private_file_on_error(self):
        transport = self.transport()
        body = json.dumps(self.batch_request()).encode()
        paths = []

        def ask(command):
            prefix, _, filename = command.partition(' ')
            self.assertEqual('framing-template-batch-preview', prefix)
            path = Path(filename); paths.append(path)
            self.assertEqual(body, path.read_bytes(), 'W8_TRANSPORT_EXACT_UTF8_BYTES')
            return json.dumps(self.cmd(command)).encode()

        before = self.full_state()
        pending = json.loads(transport.request(body, ask, mode='preview'))
        self.assertTrue(pending.get('ok') and pending['preview']['valid'], 'W8_TRANSPORT_NATIVE_PREVIEW')
        self.assertTrue(paths and all(not path.exists() for path in paths), 'W8_PRIVATE_FILE_REMOVED')
        token_body = json.dumps({'token': pending['preview']['token'], 'ownerKey': pending['ownerKey']}).encode()
        cancelled = json.loads(transport.request(token_body, lambda cmd: json.dumps(self.cmd(cmd)).encode(), mode='cancel'))
        self.assertTrue(cancelled.get('cancelled'), 'W8_TRANSPORT_NATIVE_CANCEL')
        self.assertEqual(before, self.full_state(), 'W8_TRANSPORT_CANCEL_ZERO_WRITE')

        def failed_ask(command):
            path = Path(command.partition(' ')[2]); paths.append(path)
            self.assertTrue(path.is_file(), 'W8_PRIVATE_FILE_PRESENT_DURING_CALL')
            raise RuntimeError('W8_SENTINEL_BRIDGE_FAILURE')

        with self.assertRaisesRegex(RuntimeError, 'W8_SENTINEL_BRIDGE_FAILURE'):
            transport.request(body, failed_ask, mode='preview')
        self.assertTrue(all(not path.exists() for path in paths), 'W8_PRIVATE_FILE_REMOVED_AFTER_BRIDGE_FAILURE')

        # A cleanup failure after native success must not hide the staged candidate:
        # the caller keeps its token/owner, can cancel it, and the next preview starts.
        class FailingCleanupPath(type(Path())):
            def unlink(self, missing_ok=False):
                raise OSError('W8_SENTINEL_CLEANUP_FAILURE')

        before = self.full_state()
        with mock.patch.object(transport, 'Path', FailingCleanupPath):
            try:
                kept, cleanup_error = json.loads(transport.request(body, ask, mode='preview')), None
            except OSError as error:
                kept, cleanup_error = None, error
        Path(paths[-1]).unlink(missing_ok=True)
        self.assertIsNone(cleanup_error, 'W8_CLEANUP_FAILURE_KEEPS_CANDIDATE_REPLY: ' + repr(cleanup_error))
        self.assertTrue(kept.get('ok') and kept['preview']['token'] and kept.get('ownerKey'),
                        'W8_CLEANUP_FAILURE_KEEPS_CANDIDATE_REPLY: ' + repr(kept))
        token_body = json.dumps({'token': kept['preview']['token'], 'ownerKey': kept['ownerKey']}).encode()
        cancelled = json.loads(transport.request(token_body, lambda cmd: json.dumps(self.cmd(cmd)).encode(), mode='cancel'))
        self.assertTrue(cancelled.get('cancelled'), 'W8_CLEANUP_FAILURE_CANDIDATE_CANCELLABLE')
        self.assertEqual(before, self.full_state(), 'W8_CLEANUP_FAILURE_NO_HIDDEN_PENDING')
        self.assertTrue(self.terminal_batch(self.accepted_batch(), cancel=True)['cancelled'],
                        'W8_CLEANUP_FAILURE_NEXT_PREVIEW_STARTS')
        with mock.patch.object(transport, 'Path', FailingCleanupPath):
            try:
                transport.request(body, failed_ask, mode='preview'); raised = None
            except Exception as error:
                raised = error
        Path(paths[-1]).unlink(missing_ok=True)
        self.assertIsInstance(raised, RuntimeError, 'W8_CLEANUP_DOES_NOT_MASK_BRIDGE_ERROR: ' + repr(raised))

    def assert_batch_survives_foreign_entry(self, entry, confirm=False):
        before_marker = self.ok('dump')['text']
        self.ok('line spec w8_cross_route_history_marker 13')
        pending = self.accepted_batch()
        before = self.full_state()
        command = entry if entry.startswith('line ') else entry + ' ' + str(pending['preview']['token'])
        result = self.cmd(command)
        if entry == 'engineering-cancel':
            self.assertIs(False, result.get('cancelled'), 'W8_OWNER_CROSS_ROUTE_CANCEL: ' + repr(result))
        else:
            self.assertIs(False, result.get('ok'), 'W8_OWNER_CROSS_ROUTE_REFUSED: ' + repr(result))
        self.assertEqual(before, self.full_state(), 'W8_OWNER_CROSS_ROUTE_ZERO_WORLD_HISTORY_IDS')
        self.assertEqual('PENDING', self.batch().get('code'), 'W8_OWNER_CROSS_ROUTE_PENDING_PRESERVED')
        terminal = self.terminal_batch(pending, cancel=not confirm)
        if confirm:
            self.assertTrue(terminal.get('ok') and terminal.get('history_changed'),
                            'W8_OWNER_CROSS_ROUTE_CORRECT_OWNER_CAN_CONFIRM')
            self.ok('line undo')
            self.assertEqual(before[0][0], self.ok('dump')['text'], 'W8_OWNER_CROSS_ROUTE_ONE_UNDO')
        else:
            self.assertTrue(terminal.get('cancelled'), 'W8_OWNER_CROSS_ROUTE_CORRECT_OWNER_CAN_CANCEL')
            self.assertEqual(before, self.full_state(), 'W8_OWNER_CROSS_ROUTE_CANCEL_ZERO_WRITE')
        self.ok('line undo')
        self.assertEqual(before_marker, self.ok('dump')['text'], 'W8_OWNER_CROSS_ROUTE_NO_PHANTOM_HISTORY')

    def test_W815_engineering_confirm_cannot_commit_owned_batch(self):
        self.assert_batch_survives_foreign_entry('engineering-confirm', confirm=True)

    def test_W816_engineering_cancel_cannot_withdraw_owned_batch(self):
        self.assert_batch_survives_foreign_entry('engineering-cancel')

    def test_W817_line_cancel_preview_cannot_withdraw_owned_batch(self):
        self.assert_batch_survives_foreign_entry('line cancel-preview')

    def test_W818_engineering_preview_cannot_replace_owned_batch(self):
        before_marker = self.ok('dump')['text']
        self.ok('line spec w8_foreign_preview_history_marker 17')
        request = {'schema': 'engineering-transaction/1',
                   'expectedRevision': self.ok('engineering-read')['revision'],
                   'operations': [{'op': 'put-parameter', 'value': {
                       'id': 92, 'name': 'W8 foreign preview fixture', 'fields': [
                           {'id': 1, 'name': 'X', 'type': 'dimension', 'input': '17'}]}}]}
        # First prove that this exact request reaches normal native staging when
        # no other owner is pending; a schema or fixture failure is not protection.
        standalone = self.packet('engineering-preview', request)
        self.assertTrue(standalone.get('ok') and standalone.get('preview', {}).get('valid'),
                        'W8_FOREIGN_PREVIEW_FIXTURE_VALID: ' + repr(standalone))
        self.assertTrue(self.ok('engineering-cancel ' + str(standalone['preview']['token']))['cancelled'])
        pending = self.accepted_batch()
        before = self.full_state()
        result = self.packet('engineering-preview', request)
        self.assertEqual(before, self.full_state(), 'W8_FOREIGN_PREVIEW_ZERO_WORLD_HISTORY_IDS')
        cancelled = self.terminal_batch(pending, cancel=True)
        self.assertIs(True, cancelled.get('cancelled'),
                      'W8_PENDING_SURVIVES_ENGINEERING_PREVIEW: foreign=' + repr(result) +
                      ' owner_cancel=' + repr(cancelled))
        self.assertIs(False, result.get('ok'), 'W8_FOREIGN_PREVIEW_REFUSED')
        self.assertEqual('PENDING', result.get('code'), 'W8_FOREIGN_PREVIEW_PENDING_CODE')
        self.assertEqual(before, self.full_state(), 'W8_FOREIGN_PREVIEW_OWNER_CANCEL_ZERO_WRITE')
        self.ok('line undo')
        self.assertEqual(before_marker, self.ok('dump')['text'], 'W8_FOREIGN_PREVIEW_NO_PHANTOM_HISTORY')

    def test_W819_timber_preview_cannot_replace_owned_batch(self):
        self.ok('line surface 3 origin 20000 0 2500 u +x v +y '
                'outline 0,0 4000,0 4000,3000 0,3000')
        self.ok('line timber 100 27 33 role boundary')
        self.ok('line place 100 on 3 at-face e0 +u +n')
        before_marker = self.ok('dump')['text']
        self.ok('line spec w8_timber_preview_history_marker 19')
        request = {'schema': 'timber-edit-transaction/1',
                   'expectedRevision': str(self.ok('engineering-read')['revision']),
                   'boundaryId': 3,
                   'operations': [{'op': 'update-timber-fields', 'id': 100,
                                   'fields': {'B': {'mode': 'direct', 'value': 34}}}]}
        standalone = self.packet('timber-edit-preview', request)
        self.assertTrue(standalone.get('ok') and standalone.get('preview', {}).get('valid'),
                        'W8_TIMBER_PREVIEW_FIXTURE_VALID: ' + repr(standalone))
        self.assertIs(False, standalone['preview']['noOp'], 'W8_TIMBER_PREVIEW_FIXTURE_STAGES_CHANGE')
        self.assertTrue(self.ok('timber-edit-cancel ' + str(standalone['preview']['token']))['cancelled'])
        pending = self.accepted_batch()
        before = self.full_state()
        result = self.packet('timber-edit-preview', request)
        self.assertEqual(before, self.full_state(), 'W8_TIMBER_PREVIEW_ZERO_WORLD_HISTORY_IDS')
        cancelled = self.terminal_batch(pending, cancel=True)
        self.assertIs(True, cancelled.get('cancelled'),
                      'W8_PENDING_SURVIVES_TIMBER_PREVIEW: foreign=' + repr(result) +
                      ' owner_cancel=' + repr(cancelled))
        self.assertIs(False, result.get('ok'), 'W8_TIMBER_PREVIEW_REFUSED')
        self.assertEqual('PENDING', result.get('code'), 'W8_TIMBER_PREVIEW_PENDING_CODE')
        self.assertEqual(before, self.full_state(), 'W8_TIMBER_PREVIEW_OWNER_CANCEL_ZERO_WRITE')
        self.ok('line undo')
        self.assertEqual(before_marker, self.ok('dump')['text'], 'W8_TIMBER_PREVIEW_NO_PHANTOM_HISTORY')

    def test_W820_line_preview_cannot_replace_owned_batch(self):
        before_marker = self.ok('dump')['text']
        self.ok('line spec w8_line_preview_history_marker 23')
        command = 'line preview spec w8_line_foreign_preview 29'
        standalone = self.cmd(command)
        self.assertTrue(standalone.get('ok') and standalone.get('preview', {}).get('valid'),
                        'W8_LINE_PREVIEW_FIXTURE_VALID: ' + repr(standalone))
        self.ok('line cancel-preview')
        pending = self.accepted_batch()
        before = self.full_state()
        result = self.cmd(command)
        self.assertEqual(before, self.full_state(), 'W8_LINE_PREVIEW_ZERO_WORLD_HISTORY_IDS')
        cancelled = self.terminal_batch(pending, cancel=True)
        self.assertIs(True, cancelled.get('cancelled'),
                      'W8_PENDING_SURVIVES_LINE_PREVIEW: foreign=' + repr(result) +
                      ' owner_cancel=' + repr(cancelled))
        self.assertIs(False, result.get('ok'), 'W8_LINE_PREVIEW_REFUSED')
        self.assertIs(False, result.get('history_changed'), 'W8_LINE_PREVIEW_NO_HISTORY')
        # Y3 arbitration (stack base) reports the refusal by code and exact owner.
        self.assertEqual(('PENDING', 'framing-template-batch'), (result.get('code'), result.get('pendingOwner')),
                         'W8_LINE_PREVIEW_PENDING_REASON: ' + repr(result))
        self.assertNotIn('preview', result, 'W8_LINE_PREVIEW_HAS_NO_REPLACEMENT_TOKEN')
        self.assertEqual(before, self.full_state(), 'W8_LINE_PREVIEW_OWNER_CANCEL_ZERO_WRITE')
        self.ok('line undo')
        self.assertEqual(before_marker, self.ok('dump')['text'], 'W8_LINE_PREVIEW_NO_PHANTOM_HISTORY')


if __name__ == '__main__':
    unittest.main()
