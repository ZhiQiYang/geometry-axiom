"""W1/A2: read-only native projection of a confirmed derived host's source chain.

`surfaces` must expose, for each D4 derived placement, the formal source chain
(placement -> panel fill -> finish surface -> source boundary), the R41 structure
side used to project host v back onto the finish/source frame, and every evaluated
component with its holes. The reply is serialised from the existing evaluation:
no generation, no World write, no revision change.
"""
import json
import os
import subprocess
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_framing_template as framing
from tests import test_panel_fill_host as hosts
from test_timber_edit import Session


class W1DerivedHostProjection(unittest.TestCase):
    def fixture(self, cls):
        case = cls()
        case.setUpClass()
        self.addCleanup(case.doCleanups)
        case.setUp()
        return case

    def surfaces(self, command):
        before = command('dump')['text']
        revision = command('engineering-read')['revision']
        result = command('surfaces')
        self.assertTrue(result['ok'], result)
        self.assertEqual(before, command('dump')['text'], 'W1_NATIVE_READ_ZERO_WRITE')
        self.assertEqual(revision, command('engineering-read')['revision'], 'W1_NATIVE_READ_REVISION')
        return result['surfaces']

    def oracle(self, command, host_id):
        """Independent chain from panel-fill-read definitions (not from `surfaces`)."""
        state = command('panel-fill-read')['state']
        host, = [h for h in state['derivedPlacements'] if h['definition']['id'] == host_id]
        fill_id = host['definition']['fillId']
        fill, = [f for f in state['panelFills'] if f['definition']['id'] == fill_id]
        finish_id = fill['definition']['finishSurfaceId']
        finish, = [f for f in state['finishSurfaces'] if f['id'] == finish_id]
        return dict(fillId=fill_id, finishId=finish_id, sourceBoundaryId=finish['boundaryId'],
                    sourceVSign=finish['structureSide'], components=[{'outline': c['outline'], 'holes': c['holes']}
                                                           for c in host['derived']['components']])

    def derived(self, command, host_id):
        rows = [s for s in self.surfaces(command) if s['id'] == host_id]
        self.assertEqual(1, len(rows), 'W1_NATIVE_HOST_IDENTITY')
        row, = rows
        self.assertIs(True, row.get('derived'), 'W1_NATIVE_DERIVED_VARIANT')
        return row

    def assert_chain(self, command, host_id):
        row, expected = self.derived(command, host_id), self.oracle(command, host_id)
        actual = {k: row.get(k) for k in ('fillId', 'finishId', 'sourceBoundaryId')}
        self.assertEqual({k: expected[k] for k in actual}, actual, 'W1_NATIVE_SOURCE_CHAIN_EXACT')
        self.assertNotEqual(host_id, row['sourceBoundaryId'], 'W1_NATIVE_SOURCE_CHAIN_EXACT')
        self.assertEqual(expected['sourceVSign'], row.get('sourceVSign'), 'W1_NATIVE_SOURCE_V_SIGN')
        self.assertEqual(expected['components'], row.get('components'), 'W1_NATIVE_COMPONENTS_EXACT')
        return row

    def lifecycle(self, version):
        case = self.fixture(framing.FramingTemplatePolicyA if version == 2 else framing.FramingTemplateHarness)
        height = 3301 if version == 2 else 2000
        case.surface(3740, height, 122, 194)
        candidate = case.accepted()
        self.assertTrue(case.terminal(candidate)['ok'])
        saved = case.ok('dump')['text']
        host = self.assert_chain(case.ok, 2)
        self.assertEqual(1, host['sourceBoundaryId'], 'W1_NATIVE_SOURCE_CHAIN_EXACT')
        ordinary = [s for s in self.surfaces(case.ok) if not s.get('derived')]
        for row in ordinary:
            self.assertFalse({'derived', 'fillId', 'finishId', 'sourceBoundaryId', 'sourceVSign', 'components'} & set(row),
                             'W1_NATIVE_ORDINARY_WIRE_UNCHANGED')
        case.ok('line undo')
        self.assertFalse(any(s['id'] == 2 for s in self.surfaces(case.ok)), 'W1_NATIVE_UNDO_NO_HOST')
        case.ok('line redo')
        self.assertEqual(saved, case.ok('dump')['text'])
        self.assertEqual(host, self.assert_chain(case.ok, 2), 'W1_NATIVE_REDO_EXACT')
        path = case.directory / 'w1-cold.scene'
        path.write_bytes(saved.encode('utf-8'))
        cold = Session(case.executable)
        try:
            self.assertTrue(cold.command('loadfile ' + str(path))['ok'])
            self.assertEqual(host, self.assert_chain(cold.command, 2), 'W1_NATIVE_COLD_EXACT')
            self.assertEqual(saved, cold.command('dump')['text'], 'W1_NATIVE_COLD_NO_MIGRATION')
        finally:
            cold.stop()

    def test_W1_v1_confirm_undo_redo_cold_projection(self):
        self.lifecycle(1)

    def test_W1_v2_confirm_undo_redo_cold_projection(self):
        self.lifecycle(2)

    def test_W1_distinct_source_fill_finish_and_host_ids(self):
        case = self.fixture(hosts.PanelFillHost)
        case.region()
        row = self.assert_chain(case.command, 10)
        self.assertEqual((10, 8), (row['id'], row['sourceBoundaryId']), 'W1_NATIVE_SOURCE_CHAIN_EXACT')

    def test_W1_all_components_holes_and_empty_are_not_bbox(self):
        case = self.fixture(hosts.PanelFillHost)
        cases = {
            'split': ('beam 20 along x from 40 to 60 at 50 width 120 depth 30 top 39\n', 2, None),
            'hole': ('beam 20 along x from 20 to 40 at 30 width 20 depth 30 top 39\n', 1, [1]),
            'empty': ('beam 20 along x from -10 to 110 at 50 width 120 depth 30 top 39\n', 0, []),
        }
        for name, (extra, count, holes) in cases.items():
            with self.subTest(name=name):
                case.region(extra=extra, obstacles=['b20'])
                row = self.assert_chain(case.command, 10)
                self.assertEqual(count, len(row['components']), 'W1_NATIVE_COMPONENTS_EXACT')
                if holes is not None:
                    self.assertEqual(holes, [len(c['holes']) for c in row['components']], 'W1_NATIVE_COMPONENTS_EXACT')

    def test_W1_source_plane_projection_keeps_R41_side(self):
        for side in (-1, 1):
            with self.subTest(side=side):
                case = self.fixture(hosts.PanelFillHost)
                case.host(side)
                row = self.assert_chain(case.command, 10)
                self.assertEqual(side, row['sourceVSign'], 'W1_NATIVE_SOURCE_V_SIGN')
                # R41: board-back (u, s*v) == finish (u, v). Every host outline point maps
                # back inside the 1000x300 finish rectangle only with the published sign.
                for u, v in row['components'][0]['outline']:
                    self.assertTrue(0 <= u <= 1000 and 0 <= row['sourceVSign'] * v <= 300, 'W1_NATIVE_SOURCE_V_SIGN')

    def test_W1_shipping_skeleton_projection_on_native_side_data(self):
        """Real native surfaces/references for R41 side -1/+1 fed to the shipping app.js
        buildConfirmedSkeleton: every member lands inside the 1000x300 source face."""
        root = Path(__file__).resolve().parents[1]
        app = (root / 'geometry-web' / 'app.js').read_text(encoding='utf-8')
        def between(start, end):
            a = app.index(start)
            return app[a:app.index(end, a + len(start))]
        # H3 (#563): buildConfirmedSkeleton validates each declared read model with the shipping helpers.
        source = (between('function faceDerivedEdgeKey', 'async function feReturnIfDerivedGone')
                  + between('function faceDerivedHostVerified', 'function faceSkeletonSnapshot')
                  + between('function emptyConfirmedSkeleton', 'function skeletonPickFor') + between('function feTimberRect', '\n}\n') + '\n}\n')
        for side in (-1, 1):
            with self.subTest(side=side):
                case = self.fixture(hosts.PanelFillHost)
                case.host(side)
                case.timbers()
                data = json.dumps({'surfaces': self.surfaces(case.command), 'timbers': case.command('references')['timbers']})
                script = source + '\nconst d=JSON.parse(process.argv[1]);const s=buildConfirmedSkeleton(d.surfaces,d.timbers);' \
                    'console.log(JSON.stringify({host:s.cards.get("placement:10")||[],source:s.cards.get("boundary:8")||[]}));'
                out = subprocess.run(['node', '-e', script, data], capture_output=True, text=True, timeout=60, env=dict(os.environ))
                self.assertEqual(0, out.returncode, out.stderr)
                cards = json.loads(out.stdout)
                self.assertEqual(3, len(cards['host']), 'W1_UI_NATIVE_HOST_CARD_MEMBERS')
                self.assertEqual(3, len(cards['source']), 'W1_UI_NATIVE_SOURCE_CARD_MEMBERS')
                for row in cards['source']:
                    u0, v0, u1, v1 = row['rect']
                    self.assertTrue(0 <= u0 <= u1 <= 1000 and 0 <= v0 <= v1 <= 300, ('W1_UI_NATIVE_SOURCE_R41_SIDE', side, row))


if __name__ == '__main__':
    unittest.main()
