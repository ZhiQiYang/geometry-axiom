"""G2 #5: existing-host timber refusal, isolated from the guide refusal.

The established X1 fixture supplies the real native R02 chain. The imported
module is not itself a test class, so this suite contains only the test below.
"""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests import test_x1_existing_fill as x1


class ExistingHostTimber(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        x1.ExistingFillHandoff.setUpClass()

    def setUp(self):
        self.fixture = x1.ExistingFillHandoff()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()

    def test_existing_host_timber_is_named_refusal_and_zero_write(self):
        # A single ordinary timber, without any guide, isolates the timber
        # guard from the adjacent guide guard and from a repeated full frame.
        t = self.fixture
        for version, height in ((1, 2000), (2, 3301)):
            with self.subTest(version=version):
                t.seed(height=height)
                empty = t.packet('framing-template-preview', t.request(version))
                self.assertTrue(empty.get('ok') and empty.get('preview', {}).get('valid'),
                                'X1_HOST_TIMBER_EMPTY_HOST_CONTROL: ' + repr(empty))
                t.terminal(empty, 'cancel')
                host = next(row for row in t.ok('panel-fill-read')['state']['derivedPlacements']
                            if row['id'] == x1.EXISTING['hostId'])
                edge = host['derived']['components'][0]['edges'][0]['key']
                key = json.dumps(edge, separators=(',', ':')).encode('utf-8').hex()
                identifier = t.ok('newid')['timber']
                t.ok(f'line timber {identifier} 27 33 role boundary')
                unplaced = t.ok('dump')['text']
                t.ok(f'line place {identifier} on 12 at-face key-hex:{key} +u +n')
                refs = t.ok('references')
                self.assertEqual([], refs['guides'], 'X1_HOST_TIMBER_NO_GUIDE_MASKING')
                self.assertEqual([identifier], [row['id'] for row in refs['timbers']],
                                 'X1_HOST_TIMBER_ONE_FORMAL_MEMBER')
                request = t.request(version)  # Fresh source, not a stale-token refusal.
                before = t.state()
                result = t.packet('framing-template-preview', request)
                self.assertIs(result.get('ok'), False, 'X1_HOST_TIMBER_REFUSES_EXISTING')
                self.assertEqual('EXISTING_CONTENT', result.get('code'),
                                 'X1_HOST_TIMBER_NAMED_REFUSAL: ' + repr(result))
                self.assertIn('宿主已有角材', result.get('error', ''),
                              'X1_HOST_TIMBER_ACTIONABLE_LOCATION')
                self.assertNotIn('preview', result, 'X1_HOST_TIMBER_NO_CANDIDATE')
                self.assertEqual(before, t.state(), 'X1_HOST_TIMBER_ZERO_WRITE')
                self.assertEqual(refs, t.ok('references'), 'X1_HOST_TIMBER_SOURCES_UNCHANGED')
                t.ok('line undo')
                self.assertEqual(unplaced, t.ok('dump')['text'], 'X1_HOST_TIMBER_NO_HISTORY_STEP')
                t.ok('line redo')
                self.assertEqual(before[0], t.ok('dump')['text'], 'X1_HOST_TIMBER_REDO_EXACT')


if __name__ == '__main__':
    unittest.main(verbosity=2)
