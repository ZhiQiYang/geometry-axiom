"""#548 18-7: actual flow-A archive, native parts of (a), (b), (c), capacity.

The checked scenes are exact world.scene members of #547's 1400/390 archives.
This is native evidence, not proof of browser hit targets, card rendering,
DraftGate, or browser history counters. walk_regression.js covers those.
"""
from __future__ import annotations

import unittest

from tests._bridge import find_bridge
from tests.diagnostics.stage1_regression.native_fixture import (
    EXISTING, LARGE_SURFACES, NativeFlow, native_bounds,
)


class Stage1NativeRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()

    def accepted(self, flow, *, count=15, guides=3, **kwargs):
        candidate = flow.preview(**kwargs)
        self.assertTrue(candidate.get('ok'), 'R187_PREVIEW_ACCEPTED: ' + repr(candidate))
        self.assertTrue(candidate['preview']['valid'], 'R187_PREVIEW_VALID')
        self.assertEqual(count, len(candidate['preview']['members']), 'R187_EXACT_CANDIDATE_TIMBERS')
        self.assertEqual(guides, len(candidate['preview']['marks']), 'R187_EXACT_CANDIDATE_GUIDES')
        self.assertFalse(candidate['history_changed'], 'R187_PREVIEW_NO_HISTORY_FLAG')
        return candidate

    def one_step(self, reply, before, label):
        self.assertTrue(reply.get('ok'), label + ': ' + repr(reply))
        self.assertTrue(reply.get('history_changed'), label + '_CHANGED')
        self.assertEqual(before, int(reply['before_revision']), label + '_BEFORE')
        self.assertEqual(before + 1, int(reply['revision']), label + '_ONE_REVISION')

    def equal_world(self, expected, actual, label):
        # Revision deliberately advances on undo/redo; everything persisted and
        # every next-id read must return to the exact recorded world.
        for field in ('text', 'definition_sha256', 'newid'):
            self.assertEqual(expected[field], actual[field], label + '_' + field)

    def test_R187A_flow_A_15_undo_zero_redo_15_exact_one_history(self):
        for viewport in (1400, 390):
            with self.subTest(viewport=viewport), NativeFlow(self, self.binary, viewport) as flow:
                self.assertEqual(0, len(flow.references()['timbers']), 'R187A_COLD_ZERO_TIMBERS')
                before = flow.snapshot()
                candidate = self.accepted(flow, existing=EXISTING)
                self.assertEqual(before, flow.snapshot(), 'R187A_PREVIEW_ZERO_WRITE')
                self.one_step(flow.confirm(candidate), before['revision'], 'R187A_CONFIRM_ONE_HISTORY')
                after = flow.snapshot()
                self.assertEqual(15, len(flow.references()['timbers']), 'R187A_CONFIRMED_15')

                self.one_step(flow.command('line undo'), after['revision'], 'R187A_UNDO_ONE_HISTORY')
                undone = flow.snapshot()
                self.equal_world(before, undone, 'R187A_UNDO_EXACT')
                self.assertEqual(0, len(flow.references()['timbers']), 'R187A_UNDO_ZERO_TIMBERS')
                self.one_step(flow.command('line redo'), undone['revision'], 'R187A_REDO_ONE_HISTORY')
                redone = flow.snapshot()
                self.equal_world(after, redone, 'R187A_REDO_EXACT')
                self.assertEqual(15, len(flow.references()['timbers']), 'R187A_REDO_15_TIMBERS')

                # The native protocol has no stack-length field. Exhaust the
                # real stack: one confirm, one load; no phantom third record.
                flow.ok('line undo')
                self.equal_world(before, flow.snapshot(), 'R187A_EXHAUST_CONFIRM_ONLY')
                flow.ok('line undo')
                self.assertEqual(flow.empty_text, flow.ok('dump')['text'], 'R187A_EXHAUST_LOAD_ONLY')
                empty = flow.snapshot()
                self.assertFalse(flow.command('line undo')['ok'], 'R187A_EXACT_TWO_UNDO_RECORDS')
                self.assertEqual(empty, flow.snapshot(), 'R187A_EMPTY_UNDO_ZERO_WRITE')
                flow.ok('line redo')
                self.equal_world(before, flow.snapshot(), 'R187A_REDO_LOAD_ONLY')
                flow.ok('line redo')
                self.equal_world(after, flow.snapshot(), 'R187A_REDO_CONFIRM_ONLY')
                full = flow.snapshot()
                self.assertFalse(flow.command('line redo')['ok'], 'R187A_EXACT_TWO_REDO_RECORDS')
                self.assertEqual(full, flow.snapshot(), 'R187A_EMPTY_REDO_ZERO_WRITE')

    def test_R187B_host_1960_by_1160_matches_native_domain_without_writes(self):
        for viewport in (1400, 390):
            with self.subTest(viewport=viewport), NativeFlow(self, self.binary, viewport) as flow:
                for stage in ('cold', 'framed'):
                    with self.subTest(stage=stage):
                        if stage == 'framed':
                            candidate = self.accepted(flow, existing=EXISTING)
                            self.assertTrue(flow.confirm(candidate)['ok'], 'R187B_CONFIRM')
                        before = flow.snapshot()
                        faces = flow.ok('objects')['faces']
                        hosts = [r for r in faces if r['kind'] == 'placement' and r['id'] == 2]
                        self.assertEqual(1, len(hosts), 'R187B_REAL_HOST_2')
                        host = hosts[0]
                        surfaces = flow.ok('surfaces')['surfaces']
                        native = next(r for r in surfaces if r['id'] == 2)
                        bounds = native_bounds(native['components'])
                        self.assertEqual([320, 320, 2280, 1480], bounds, 'R187B_NATIVE_ARCHIVED_DOMAIN')
                        self.assertEqual((1960, 1160), (bounds[2] - bounds[0], bounds[3] - bounds[1]),
                                         'R187B_NATIVE_DIMENSIONS_1960_1160')
                        self.assertEqual(bounds, host['bbox'], 'R187B_HOST_CARD_NATIVE_BBOX')
                        self.assertEqual(1, host['componentCount'], 'R187B_COMPONENT_COUNT')
                        self.assertTrue(host['derived'], 'R187B_DERIVED_HOST')
                        self.assertFalse(host['empty'], 'R187B_NONEMPTY_DOMAIN')
                        self.assertEqual((1, 1, 1), (host['fillId'], native['fillId'], native['finishId']),
                                         'R187B_NATIVE_SOURCE_CHAIN')
                        self.assertEqual(before, flow.snapshot(), 'R187B_READS_ZERO_WRITE')

    def test_R187C_X_actual_use_reaches_all_15_framing_timbers_without_double_count(self):
        for viewport in (1400, 390):
            with self.subTest(viewport=viewport), NativeFlow(self, self.binary, viewport) as flow:
                candidate = self.accepted(flow, existing=EXISTING)
                self.assertTrue(flow.confirm(candidate)['ok'], 'R187C_CONFIRM')
                before = flow.snapshot()
                uses = [row for row in flow.ok('objects')['parameterUses'] if row['parameterId'] == 1]
                self.assertEqual(1, len(uses), 'R187C_X_ONE_ACTUAL_USE_NOT_ZERO_OR_DUPLICATED')
                use = uses[0]
                self.assertEqual(('panel-fill', 1, 1, 'threshold'),
                                 (use['kind'], use['id'], use['fieldId'], use['slot']),
                                 'R187C_REAL_X_SLOT')
                self.assertTrue(use['label'], 'R187C_USE_HAS_LABEL')
                self.assertEqual({'kind': 'boundary', 'id': 1}, use['navigationTarget'], 'R187C_USE_NAVIGATION')
                self.assertEqual({('boundary', 1), ('placement', 2)},
                                 {(row['kind'], row['id']) for row in use['canvasTargets']},
                                 'R187C_USE_REACHES_FRAMING_HOST_2')
                state = flow.ok('engineering-read')['state']
                card = next(row for row in state['parameters'] if row['id'] == 1)
                field = next(row for row in card['fields'] if row['id'] == 1)
                self.assertEqual({'num': '8', 'den': '1', 'unit': 'mm'}, field['value'], 'R187C_REAL_X_VALUE')
                fill = next(row for row in state['panelFill']['panelFills'] if row['definition']['id'] == 1)
                self.assertEqual({'parameterId': 1, 'fieldId': 1}, fill['definition']['threshold'],
                                 'R187C_NATIVE_FILL_REFERENCES_X')
                self.assertEqual(2, fill['derived']['derivedPlacement'], 'R187C_NATIVE_FILL_HOST')
                timbers = flow.references()['timbers']
                self.assertEqual(15, len(timbers), 'R187C_FRAMING_15_REFERENCES')
                self.assertEqual(15, len({row['id'] for row in timbers}), 'R187C_DISTINCT_TIMBERS')
                self.assertEqual({2}, {row['geometry']['surface'] for row in timbers},
                                 'R187C_ALL_FRAMING_USES_SAME_HOST')
                # The stored X owner is fill 1, reused by framing. A fabricated
                # second "framing" row would count the same parameter slot twice.
                self.assertEqual(before, flow.snapshot(), 'R187C_READS_ZERO_WRITE')

    def test_R187CAP_third_face_3_plus_8_plus_8_guides_rejected_zero_write_until_543(self):
        """Current main guide cap is 16. Update to acceptance when #543 lands.

        Three small flow-A rooms use 9 guides and succeed; rejection below is
        specifically this 19-guide workload, not a universal third-face rule.
        """
        for viewport in (1400, 390):
            # Same third face succeeds when there is room: the later rejection
            # cannot be attributed to its shape, IDs, panel, or X reference.
            with self.subTest(viewport=viewport, phase='valid-control'), NativeFlow(
                    self, self.binary, viewport, suffix='.valid-control') as control:
                control.ok('line ' + LARGE_SURFACES[20])
                before = control.snapshot()
                self.accepted(control, boundary=20, on=20, count=33, guides=8)
                self.assertEqual(before, control.snapshot(), 'R187CAP_VALID_ROOM_PREVIEW_ZERO_WRITE')

            with self.subTest(viewport=viewport, phase='capacity'), NativeFlow(
                    self, self.binary, viewport, suffix='.capacity') as flow:
                first = self.accepted(flow, existing=EXISTING)
                self.assertTrue(flow.confirm(first)['ok'], 'R187CAP_FIRST_CONFIRM')
                refs = flow.references()
                self.assertEqual((15, 3), (len(refs['timbers']), len(refs['guides'])), 'R187CAP_FIRST_15_AND_3')
                flow.ok('line ' + LARGE_SURFACES[10])
                second = self.accepted(flow, boundary=10, on=10, count=33, guides=8)
                self.assertTrue(flow.confirm(second)['ok'], 'R187CAP_SECOND_CONFIRM')
                refs = flow.references()
                self.assertEqual((48, 11), (len(refs['timbers']), len(refs['guides'])), 'R187CAP_TWO_ROOMS_48_AND_11')
                before_source = flow.snapshot()
                flow.ok('line ' + LARGE_SURFACES[20])
                before = flow.snapshot()
                third = flow.preview(boundary=20, on=20)
                self.assertFalse(third['ok'], 'R187CAP_THIRD_ROOM_REJECTED_UNTIL_543')
                self.assertEqual('NATIVE_INVALID', third['code'], 'R187CAP_NATIVE_STATUS')
                self.assertIn('CAPACITY:', third['error'], 'R187CAP_EXPLICIT_CAPACITY_REASON')
                self.assertEqual(before, flow.snapshot(), 'R187CAP_REJECT_ZERO_WORLD_REVISION_ID_WRITE')
                refs = flow.references()
                self.assertEqual((48, 11), (len(refs['timbers']), len(refs['guides'])), 'R187CAP_NO_PARTIAL_MEMBERS')
                self.one_step(flow.command('line undo'), before['revision'], 'R187CAP_UNDO_SOURCE_ONLY')
                undone = flow.snapshot()
                self.equal_world(before_source, undone, 'R187CAP_REJECT_ZERO_HISTORY')
                self.one_step(flow.command('line redo'), undone['revision'], 'R187CAP_REDO_SOURCE_ONLY')
                self.equal_world(before, flow.snapshot(), 'R187CAP_REJECT_REDO_EXACT')


if __name__ == '__main__':
    unittest.main()
