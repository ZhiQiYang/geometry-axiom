"""H6: request files remain private until complete and always retain their owner."""
from pathlib import Path
import errno
import importlib
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'geometry-web'))


def encoded(value):
    return json.dumps(value, separators=(',', ':')).encode('utf-8')


CASES = [
    ('engineering_transport', 'file_request', b'placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n', {'validate_scene': True}),
    ('definition_import_transport', 'read_request', b'# original source\n', {}),
    ('source_inspector_transport', 'snapshot_request', b'# original source\n', {}),
    ('timber_edit_transport', 'file_request', encoded({'schema': 'timber-edit-read/1', 'boundaryId': 1, 'timberIds': [1]}), {'read': True}),
    ('boundary_pair_transport', 'request', encoded({'schema': 'boundary-pair-read/1', 'boundaryId': 1}), {'mode': 'read'}),
    ('framing_template_transport', 'request', encoded({'schema': 'framing-template-read/1', 'boundaryId': 1}), {'mode': 'read'}),
    ('workspace_view_transport', 'file_request', encoded({'schema': 'workspace-view/1', 'expectedRevision': '0',
     'scope': {'kind': 'project'}, 'presentation': {'mode': 'three', 'focus': None}, 'layers': ['face'], 'hidden': []}), {}),
]


class HostWriteContract(unittest.TestCase):
    def run_stage(self, stage):
        factory = tempfile.NamedTemporaryFile
        for name, function, body, kwargs in CASES:
            with self.subTest(owner=name, stage=stage), tempfile.TemporaryDirectory() as directory:
                original = Path(directory) / '使用者原檔.scene'
                original_bytes = b'original user data\x00\r\n'
                original.write_bytes(original_bytes)
                calls, streams = [], []
                class Stream:
                    def __init__(self, real):
                        self.real = real
                        self.name = real.name
                    def __enter__(self):
                        self.real.__enter__()
                        return self
                    def __exit__(self, *args):
                        self.real.__exit__(*args)
                        if stage == 'close':
                            raise OSError(errno.ENOSPC, 'H6_HOST_INJECT_CLOSE')
                    def write(self, data):
                        if stage == 'write':
                            self.real.write(data[:max(1, len(data)//2)])
                            self.real.flush()
                            raise OSError(errno.ENOSPC, 'H6_HOST_INJECT_WRITE')
                        return self.real.write(data)
                def create(*args, **options):
                    if stage == 'create':
                        raise OSError(errno.ENOSPC, 'H6_HOST_INJECT_CREATE')
                    options['dir'] = directory
                    value = Stream(factory(*args, **options))
                    streams.append(value)
                    return value
                def ask_bridge(command):
                    # #543 H1：workspace_view 送出前先讀原生既有容量宣告（不帶檔案、
                    # 不是交接）。在擁有任何暫存檔之前回答它，其餘仍是唯一交接。
                    if name == 'workspace_view_transport' and command == 'view-capabilities':
                        self.assertEqual([], streams, 'H6_HOST_CAPABILITY_READ_BEFORE_OWNED_FILE')
                        return encoded({'ok': True, 'schema': 'workspace-view-capabilities/1',
                                        'workspace_view': {'schema': 'workspace-view/1', 'maxHiddenRoots': 128}})
                    calls.append(command)
                    self.assertEqual(1, len(streams), 'H6_HOST_ONE_OWNED_FILE')
                    self.assertTrue(streams[0].real.closed, 'H6_HOST_CLOSE_BEFORE_HANDOFF')
                    self.assertEqual(body, Path(streams[0].name).read_bytes(), 'H6_HOST_COMPLETE_BYTES_BEFORE_HANDOFF')
                    return b'{"ok":true}'
                module = importlib.import_module(name)
                with patch.object(module.tempfile, 'NamedTemporaryFile', create):
                    if stage:
                        with self.assertRaisesRegex(OSError, 'H6_HOST_INJECT_'+stage.upper()):
                            getattr(module, function)(body, ask_bridge, **kwargs)
                        self.assertEqual([], calls, 'H6_HOST_FAILED_WRITE_NEVER_HANDOFF')
                    else:
                        self.assertEqual(b'{"ok":true}', getattr(module, function)(body, ask_bridge, **kwargs))
                        self.assertEqual(1, len(calls), 'H6_HOST_SUCCESS_ONE_HANDOFF')
                self.assertEqual(original_bytes, original.read_bytes(), 'H6_HOST_ORIGINAL_BYTES_UNCHANGED')
                # B570-02：片 13 改回 main，寫到一半失敗時留下的暫存檔不在條文內，不再斷言。
                if stage != 'write':
                    self.assertEqual([original.name], sorted(p.name for p in Path(directory).iterdir()),
                                     'H6_HOST_OWNED_PARTIAL_FILE_REMOVED')

    def test_create_failure_never_hands_off_or_changes_original(self): self.run_stage('create')
    def test_partial_write_failure_removes_owned_file(self): self.run_stage('write')
    def test_close_failure_never_hands_off_and_removes_owned_file(self): self.run_stage('close')
    def test_complete_closed_file_is_handed_off_once(self): self.run_stage('')


if __name__ == '__main__':
    unittest.main(verbosity=2)
