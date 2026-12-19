"""Direct PF4B intake case: a signed staggered source, cancellation and one history step.

The single method intentionally has no subTest.  It supplements the original
sixteen-case suite; it does not replace that suite or alter its census.
"""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests import test_panel_fill_finish_surface as pf1
from tests import test_panel_fill_layout as pf2


class PanelFillSnapshotIntake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            pf1.FinishSurfaceNative.setUpClass.__func__(cls)
        except unittest.SkipTest as exc:
            raise AssertionError('PF4B_INTAKE_BUILD_REQUIRED: ' + str(exc)) from exc

    setUp = pf1.FinishSurfaceNative.setUp
    command = pf1.FinishSurfaceNative.command
    load_text = pf1.FinishSurfaceNative.load_text
    read = pf1.FinishSurfaceNative.read
    snapshot = pf1.FinishSurfaceNative.snapshot
    preview = pf1.FinishSurfaceNative.preview
    apply = pf1.FinishSurfaceNative.apply
    seed = pf2.PanelFillLayout.seed
    layout = pf2.PanelFillLayout.layout

    def test_PF4B_INTAKE_signed_stagger_cancel_and_one_history_step(self):
        self.seed(width=83, length=127)
        self.layout(pf2.fill(origin=[-19, -23], gap=3, pattern='stagger',
                             stagger={'axis': 'u', 'value': -17}))
        before = self.snapshot()
        request = self.directory / 'intake-snapshot.json'
        request.write_text(json.dumps({'schema': 'engineering-transaction/1',
                                       'expectedRevision': before[1],
                                       'operations': [{'op': 'export-fill-grid-snapshot',
                                                       'value': {'id': 71, 'fillId': 1,
                                                                 'name': '進件快照', 'mainAlong': 'u'}}]}),
                           encoding='utf-8')
        result = self.command('engineering-preview ' + str(request))
        self.assertTrue(result.get('ok'), 'PF4B_INTAKE_PREVIEW_TRANSPORT')
        candidate = result['preview']
        self.assertTrue(candidate['valid'], 'PF4B_INTAKE_EXPORT_AVAILABLE')
        self.assertEqual(before, self.snapshot(), 'PF4B_INTAKE_PREVIEW_ZERO_WRITE')
        self.assertEqual([], candidate['before']['geometry']['gridSystems'],
                         'PF4B_INTAKE_CREATE_ONLY')
        system, = candidate['after']['geometry']['gridSystems']
        self.assertEqual({'source': 'repeat-panel', 'panel': 83, 'gap': 3,
                          'anchor': -36, 'anchorExplicit': True, 'stagger': 17},
                         system['uDefinition'], 'PF4B_INTAKE_SIGNED_ANCHOR_AND_PHASE')
        self.assertEqual({'source': 'repeat-panel', 'panel': 127, 'gap': 3,
                          'anchor': -23, 'anchorExplicit': True},
                         system['vDefinition'], 'PF4B_INTAKE_SECOND_AXIS_INDEPENDENT')
        self.assertEqual((71, '進件快照', 'u', [], []),
                         (system['id'], system['name'], system['mainAlong'],
                          system['applications'], system['bindings']),
                         'PF4B_INTAKE_ORDINARY_NEW_SOURCE')
        self.assertNotIn('cardReference', system, 'PF4B_INTAKE_NO_LIVE_SOURCE')
        cancelled = self.command('engineering-cancel %d' % candidate['token'])
        self.assertTrue(cancelled.get('ok') and cancelled.get('cancelled'),
                        'PF4B_INTAKE_EXACT_CANCEL')
        self.assertEqual(before, self.snapshot(), 'PF4B_INTAKE_CANCEL_ZERO_WRITE')

        repeated = self.command('engineering-preview ' + str(request))
        self.assertTrue(repeated.get('ok') and repeated['preview']['valid'],
                        'PF4B_INTAKE_PREVIEW_AGAIN')
        self.assertEqual(system, repeated['preview']['after']['geometry']['gridSystems'][0],
                         'PF4B_INTAKE_SAME_AUTHORED_VALUES')
        confirmed = self.command('engineering-confirm %d' % repeated['preview']['token'])
        self.assertTrue(confirmed.get('ok') and confirmed.get('history_changed'),
                        'PF4B_INTAKE_CONFIRM_ONE_HISTORY')
        self.assertEqual(before[1] + 1, self.read()['revision'], 'PF4B_INTAKE_ONE_REVISION')

        query = self.command('grid-query system 71 rect -220 -220 270 270 mode exact limit 64')
        self.assertTrue(query.get('ok'), 'PF4B_INTAKE_ORDINARY_GRID_QUERY')
        # Authored D43 panel-row parity is independently converted to D29 cell
        # p-1.  No expected coordinate is copied from either native reader.
        expected_u = []
        for k in range(-8, 9):
            for p in range(-8, 9):
                coordinate = -19 + 83 + 1 + k * 86 + (-17 if p % 2 else 0)
                start = -23 + 127 + 1 + (p - 1) * 130
                lo, hi = max(-220, start), min(270, start + 130)
                if -220 <= coordinate <= 270 and lo < hi:
                    expected_u.append((k, p - 1, (coordinate, lo), (coordinate, hi)))
        actual_u = sorted((int(line['index']), int(segment['band']),
                           tuple(segment['a']), tuple(segment['b']))
                          for line in query['axes']['u']['lines'] for segment in line['segments'])
        self.assertEqual(sorted(expected_u), actual_u, 'PF4B_INTAKE_COMPLETE_SIGNED_LATTICE')
        expected_v = [(k, -23 + 127 + 1 + k * 130) for k in range(-8, 9)
                      if -220 <= -23 + 127 + 1 + k * 130 <= 270]
        actual_v = [(int(line['index']), line['coordinate']) for line in query['axes']['v']['lines']]
        self.assertEqual(expected_v, actual_v, 'PF4B_INTAKE_COMPLETE_OTHER_AXIS')
        self.assertTrue(any(k < -1 and band < 0 for k, band, _, _ in actual_u),
                        'PF4B_INTAKE_NEGATIVE_INDEX_AND_BAND')
        after_dump = self.command('dump')['text']
        self.assertFalse(self.command('engineering-confirm %d' % repeated['preview']['token'])['ok'],
                         'PF4B_INTAKE_CONFIRM_EXACTLY_ONCE')
        self.assertTrue(self.command('line undo')['ok'], 'PF4B_INTAKE_UNDO')
        self.assertEqual(before[0], self.command('dump')['text'], 'PF4B_INTAKE_ONE_STEP_UNDO')
        self.assertTrue(self.command('line redo')['ok'], 'PF4B_INTAKE_REDO')
        self.assertEqual(after_dump, self.command('dump')['text'], 'PF4B_INTAKE_ONE_STEP_REDO')


if __name__ == '__main__':
    unittest.main()
