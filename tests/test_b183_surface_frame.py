"""18-3: read the actual native placement frame; browser draft handling is separate."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests._bridge import BridgeSession, find_bridge


class SurfaceFrame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()

    def setUp(self):
        self.bridge = BridgeSession(self.binary)
        self.addCleanup(self.bridge.stop)
        self.assertTrue(self.bridge.command('reset')['ok'])

    def line(self, text):
        self.assertTrue(self.bridge.command('line ' + text)['ok'], text)

    def test_S5_NATIVE_FRAME_NORMAL(self):
        self.line('boundary 1 outline 0,0 600,0 600,1200 0,1200')
        self.line('placement 1 on boundary 1 origin 0 0 3000 u +x v +y')
        before = self.bridge.command('dump')['text']
        row = self.bridge.command('surfaces')['surfaces'][0]
        self.assertEqual([0, 0, 1], row.get('normal'), 'S5_NATIVE_FRAME_NORMAL')
        self.assertEqual(before, self.bridge.command('dump')['text'], 'S5_NATIVE_FRAME_READ_ONLY')
        del row['normal']
        self.assertEqual({'id': 1, 'boundary': 1, 'origin': [0, 0, 3000],
                          'u': [1, 0, 0], 'v': [0, 1, 0],
                          'outerEdges': [{'edge': 0, 'axis': 'u'}, {'edge': 1, 'axis': 'v'},
                                         {'edge': 2, 'axis': 'u'}, {'edge': 3, 'axis': 'v'}]},
                         row, 'S5_NATIVE_LEGACY_FIELDS_UNCHANGED')

    def test_S5_NATIVE_FRAME_ORIENTATION_MATRIX(self):
        axes = {'+x': (1, 0, 0), '-x': (-1, 0, 0), '+y': (0, 1, 0),
                '-y': (0, -1, 0), '+z': (0, 0, 1), '-z': (0, 0, -1)}
        expected, observed = {}, {}
        for uword, u in axes.items():
            for vword, v in axes.items():
                if sum(a * b for a, b in zip(u, v)) != 0:
                    continue
                identifier = len(expected) + 1
                self.assertTrue(self.bridge.command('reset')['ok'])
                self.line('boundary 1 outline 0,0 10,0 10,20 0,20')
                self.line(f'placement 1 on boundary 1 origin 11 -22 333 u {uword} v {vword}')
                expected[identifier] = [u[1] * v[2] - u[2] * v[1],
                                        u[2] * v[0] - u[0] * v[2],
                                        u[0] * v[1] - u[1] * v[0]]
                observed[identifier] = self.bridge.command('surfaces')['surfaces'][0].get('normal')
        self.assertEqual(24, len(expected))
        self.assertEqual(expected, observed,
                         'S5_NATIVE_FRAME_ORIENTATION_MATRIX')


if __name__ == '__main__':
    unittest.main()
