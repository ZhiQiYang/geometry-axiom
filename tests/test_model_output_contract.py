"""H6: canonical model dump and its transport never hide output failure."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests.test_geo261_native_kernel import native


class ModelOutputContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = native()
        obj = build.compile(ROOT / 'tests/model_output_harness.c', 'model-output')
        cls.exe = build.link('model-output', [obj])

    def run_output(self, fault, neutral):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '原始模型.scene'
            original = b'placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'
            path.write_bytes(original)
            args = [str(self.exe)] + (['--neutral-sources'] if neutral else []) + [str(path)]
            run = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                                 timeout=30, env=dict(os.environ, H6_MODEL_OUTPUT_FAULT=fault))
            self.assertEqual(original, path.read_bytes(), 'H6_MODEL_SOURCE_BYTES_UNCHANGED')
            self.assertEqual([path.name], sorted(p.name for p in Path(directory).iterdir()),
                             'H6_MODEL_SOURCE_DIRECTORY_UNCHANGED')
            return run

    def test_canonical_close_failure_refuses_success(self):
        for neutral in (False, True):
            with self.subTest(neutral=neutral):
                run = self.run_output('close', neutral)
                self.assertEqual(1, run.returncode, 'H6_MODEL_CANONICAL_CLOSE_EXIT')
                value = json.loads(run.stdout)
                self.assertFalse(value['ok'], 'H6_MODEL_CANONICAL_CLOSE_NOT_SUCCESS')
                self.assertEqual('BASE_IO', value.get('code'), 'H6_MODEL_CANONICAL_CLOSE_IO')
                self.assertTrue(value.get('message'), 'H6_MODEL_CANONICAL_CLOSE_MESSAGE')
                self.assertNotIn('base_scene', value, 'H6_MODEL_CANONICAL_CLOSE_NO_SCENE')
                self.assertNotIn('legacySnapshot', value, 'H6_MODEL_CANONICAL_CLOSE_NO_SNAPSHOT')

    def test_stdout_flush_failure_exits_nonzero(self):
        for neutral in (False, True):
            with self.subTest(neutral=neutral):
                run = self.run_output('stdout', neutral)
                self.assertEqual(1, run.returncode, 'H6_MODEL_STDOUT_FLUSH_EXIT')
                self.assertIn('模型資料寫出失敗', run.stderr, 'H6_MODEL_STDOUT_FLUSH_MESSAGE')

    def test_success_publishes_complete_snapshot(self):
        for neutral in (False, True):
            with self.subTest(neutral=neutral):
                run = self.run_output('', neutral)
                self.assertEqual(0, run.returncode, run.stderr)
                self.assertEqual('', run.stderr, 'H6_MODEL_SUCCESS_NO_DIAGNOSTIC')
                value = json.loads(run.stdout)
                self.assertTrue(value['ok'], 'H6_MODEL_SUCCESS')
                if neutral:
                    self.assertEqual('geometry-neutral-source-envelope/1', value['schema'])
                    value = value['legacySnapshot']
                self.assertEqual('geometry-base-snapshot/1', value['schema'])
                self.assertEqual([1], [p['id'] for p in value['placements']])
                self.assertIn('placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100', value['base_scene'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
