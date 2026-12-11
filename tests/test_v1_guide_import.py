"""V1 load-prepare boundary: complete candidates or explicit zero-write refusal."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from test_timber_edit import Session


class GuideImportCapacity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ.get('GEOMETRY_TEST_BRIDGE')
        if not cls.executable:
            raise unittest.SkipTest('GEOMETRY_TEST_BRIDGE required for actual native execution')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='v1-import-')
        self.addCleanup(self.temp.cleanup)
        self.session = Session(self.executable)
        self.addCleanup(self.finish)
        self.assertTrue(self.session.command('reset')['ok'])
        self.assertTrue(self.session.command('line boundary 7 outline 0,0 1000,0 1000,1000 0,1000')['ok'])
        self.before_spec = self.snapshot()
        self.assertTrue(self.session.command('line spec retained 100')['ok'])

    def finish(self):
        directory = os.environ.get('GEOMETRY_V1_RECEIPTS')
        if directory:
            path = Path(directory)
            path.mkdir(parents=True, exist_ok=True)
            (path / (self._testMethodName+'.json')).write_text(json.dumps({
                'case': self.id(),
                'binary_sha256': hashlib.sha256(Path(self.executable).read_bytes()).hexdigest(),
                'receipts': self.session.receipts}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        self.session.stop()

    def snapshot(self):
        return self.session.command('dump'), self.session.command('engineering-read')['revision']

    def prepare(self, count=None, text=None):
        if text is None:
            text = ('surface 101 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301\n'
                    'spec retained 100\n')
            text += ''.join(f'guide {n} 101 u spec:retained\n' for n in range(1, count+1))
        path = Path(self.temp.name) / 'candidate.scene'
        path.write_text(text, encoding='utf-8')
        return self.session.command('load-prepare '+str(path))

    def test_V1_import_128_complete_and_cancel_zero(self):
        before = self.snapshot()
        result = self.prepare(128)
        self.assertTrue(result.get('ok'), 'V1_IMPORT_128_COMPLETE: '+repr(result))
        guides = [line.split()[1] for line in result['final_scene'].splitlines() if line.startswith('guide ')]
        self.assertEqual(list(map(str, range(1,129))), guides, 'V1_IMPORT_NO_PREFIX_ONLY')
        self.assertEqual(before, self.snapshot(), 'V1_IMPORT_PREPARE_ZERO')
        self.assertTrue(self.session.command('load-cancel '+str(result['token']))['cancelled'])
        self.assertEqual(before, self.snapshot(), 'V1_IMPORT_CANCEL_ZERO')
        self.assertTrue(self.session.command('line undo')['ok'])
        self.assertEqual(self.before_spec[0]['text'], self.session.command('dump')['text'], 'V1_IMPORT_CANCEL_NO_HISTORY')

    def test_V1_import_129_refuses_without_stale_diagnostic_or_history(self):
        before = self.snapshot()
        result = self.prepare(129)
        self.assertFalse(result.get('ok'))
        self.assertEqual(('CAPACITY','UNSUPPORTED'), (result.get('code'),result.get('status')),
                         'V1_IMPORT_CAPACITY_CLASSIFICATION: '+repr(result))
        for token in ('輔助線', '目前 128', '上限 128', '刪除'):
            self.assertIn(token, result['error'], 'V1_IMPORT_ACTIONABLE_DIAGNOSTIC')
        self.assertNotIn('final_scene', result)
        self.assertEqual(before, self.snapshot(), 'V1_IMPORT_OVERFLOW_ZERO')
        invalid = self.prepare(text='not-a-scene-command\n')
        self.assertFalse(invalid.get('ok'))
        self.assertEqual('VALIDATION', invalid.get('code'), 'V1_IMPORT_DIAGNOSTIC_RESET')
        self.assertEqual(before, self.snapshot(), 'V1_IMPORT_INVALID_ZERO')
        self.assertTrue(self.session.command('line undo')['ok'])
        self.assertEqual(self.before_spec[0]['text'], self.session.command('dump')['text'], 'V1_IMPORT_REJECT_NO_HISTORY')


if __name__ == '__main__':
    unittest.main(verbosity=2)
