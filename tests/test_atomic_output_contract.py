"""H6: real native output preserves the existing file at every failed write stage."""
from pathlib import Path
import os
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests.test_geo261_native_kernel import native


class AtomicOutputContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = native()
        obj = build.compile(ROOT / 'tests/atomic_output_harness.c', 'atomic-output')
        cls.exe = build.link('atomic-output', [obj])
        obj = build.compile(ROOT / 'tests/dump_close_harness.c', 'dump-close')
        cls.dump_exe = build.link('dump-close', [obj])

    def output(self, kind, stage=0, path=None):
        run = subprocess.run([str(self.exe), str(path), str(stage), kind], capture_output=True,
                             text=True, encoding='utf-8', timeout=30)
        self.assertEqual(0, run.returncode, 'H6_NATIVE_OUTPUT_RUN: ' + run.stdout + run.stderr)
        self.assertEqual('', run.stderr, 'H6_NATIVE_OUTPUT_NO_UNEXPECTED_DIAGNOSTIC')
        return tuple(map(int, run.stdout.split()))

    def failed_stage(self, stage, name):
        for kind in ('svg', 'scene'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / ('使用者原檔.' + kind)
                original = b'USER ORIGINAL\x00\r\ncomplete bytes\xff\n'
                path.write_bytes(original)
                self.assertEqual((0, 1), self.output(kind, stage, path), 'H6_' + name + '_FAIL_CLOSED')
                self.assertTrue(path.is_file(), 'H6_' + name + '_ORIGINAL_EXISTS')
                self.assertEqual(original, path.read_bytes(), 'H6_' + name + '_ORIGINAL_BYTES')
                self.assertEqual([path.name], sorted(p.name for p in Path(directory).iterdir()),
                                 'H6_' + name + '_NO_OWNED_TEMP_LEAK')

    def test_create_failure_preserves_original(self): self.failed_stage(1, 'CREATE')
    def test_write_failure_preserves_original(self): self.failed_stage(2, 'WRITE')
    def test_flush_failure_preserves_original(self): self.failed_stage(3, 'FLUSH')
    def test_close_failure_preserves_original(self): self.failed_stage(4, 'CLOSE')
    def test_replace_failure_preserves_original(self): self.failed_stage(5, 'REPLACE')

    def test_complete_file_is_replaced_only_on_success(self):
        for kind in ('svg', 'scene'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / ('完整輸出.' + kind)
                self.assertEqual((1, 0), self.output(kind, path=path), 'H6_CREATE_SUCCESS')
                expected = path.read_bytes()
                self.assertTrue(expected, 'H6_SUCCESS_NONEMPTY')
                path.write_bytes(b'previous user file')
                self.assertEqual((1, 0), self.output(kind, path=path), 'H6_REPLACE_SUCCESS')
                self.assertEqual(expected, path.read_bytes(), 'H6_REPLACE_EXACT_BYTES')
                self.assertEqual([path.name], sorted(p.name for p in Path(directory).iterdir()))

    def test_nonregular_destination_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'directory';path.mkdir()
            self.assertEqual((0, 0), self.output('svg', path=path), 'H6_DIRECTORY_REFUSAL')
            self.assertTrue(path.is_dir())
        if os.name != 'nt' and Path('/dev/full').exists():
            before = Path('/dev/full').stat()
            self.assertEqual((0, 0), self.output('svg', path='/dev/full'), 'H6_DEVICE_REFUSAL')
            self.assertEqual((before.st_dev, before.st_ino),
                             (Path('/dev/full').stat().st_dev, Path('/dev/full').stat().st_ino))

    def test_success_retires_temporary_name_before_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'output.svg'
            self.assertEqual((1,1),self.output('svg',6,path),'H6_RENAME_RETIRES_OWNERSHIP')
            others=[p for p in Path(directory).iterdir() if p!=path]
            self.assertEqual(1,len(others),'H6_RENAME_KEEP_OTHER_OWNER')
            self.assertEqual(b'OTHER OWNER',others[0].read_bytes(),'H6_RENAME_OTHER_OWNER_BYTES')

    def test_windows_export_uses_the_same_checked_commit_boundary(self):
        text = (ROOT / 'current_geometry.c').read_bytes().decode('utf-8')
        begin = text.index('if (LOWORD(wparam) == IDM_EXPORT_SCENE)')
        block = text[begin:text.index('case WM_MOUSEMOVE:', begin)]
        self.assertIn('emit_scene_file(path, app->world)', block, 'H6_GDI_CHECKED_COMMIT_BOUNDARY')
        self.assertIn('原檔未變更', block, 'H6_GDI_FAILED_SAVE_MESSAGE')
        self.assertNotIn('fopen(path, "wb")', block, 'H6_GDI_NO_DIRECT_TRUNCATE')

    def test_dump_close_failure_has_no_success_text_and_preserves_world(self):
        commands = ['reset', 'line placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100',
                    'objects', 'dump', 'dump-deidentified', 'objects']
        run = subprocess.run([str(self.dump_exe)], input='\n'.join(commands)+'\n', capture_output=True,
                             text=True, encoding='utf-8', timeout=30)
        self.assertEqual(0, run.returncode, run.stderr)
        rows = [json.loads(line) for line in run.stdout.splitlines() if line.startswith('{')]
        self.assertEqual(len(commands), len(rows), 'H6_DUMP_PROTOCOL_COMPLETE')
        self.assertTrue(rows[1]['ok'], 'H6_DUMP_SEEDED_WORLD')
        for row in rows[3:5]:
            self.assertFalse(row['ok'], 'H6_DUMP_CLOSE_FAIL_CLOSED')
            self.assertEqual('IO', row.get('code'), 'H6_DUMP_CLOSE_IO_CODE')
            self.assertNotIn('text', row, 'H6_DUMP_CLOSE_NO_TEXT')
            self.assertTrue(row.get('error'), 'H6_DUMP_CLOSE_VISIBLE_ERROR')
        self.assertEqual(rows[2], rows[5], 'H6_DUMP_CLOSE_WORLD_UNCHANGED')

    def test_bridge_output_failure_stops_before_next_command(self):
        for first in ('objects','','x'*4096):
            with self.subTest(first=first[:30]):
                run=subprocess.run([str(self.dump_exe)],input=first+'\nobjects\n',capture_output=True,
                                   text=True,encoding='utf-8',timeout=30,
                                   env=dict(os.environ,H6_STDOUT_FLUSH_ERROR='1'))
                self.assertEqual(1,run.returncode,'H6_STDOUT_ERROR_EXIT')
                self.assertIn('橋接回覆寫出失敗',run.stderr,'H6_STDOUT_ERROR_DIAGNOSTIC')
                self.assertEqual(1,len(run.stdout.splitlines()),'H6_STDOUT_STOP_BEFORE_NEXT_COMMAND')


if __name__ == '__main__':
    unittest.main(verbosity=2)
