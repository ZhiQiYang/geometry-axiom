"""PF4B closed HTTP request/receipt protocol; these are not native or Chrome tests."""
import hashlib
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests'), str(ROOT / 'geometry-web')]
import test_serve as existing
import runtime_version


def request():
    return {'schema': 'panel-fill-snapshot-preview/1', 'expectedRevision': '12',
            'input': {'fillId': 1, 'gridId': 71, 'name': '測試快照', 'mainAlong': 'v'}}


class PF4BProtocol(unittest.TestCase):
    tearDown = existing.BridgeServerTests.tearDown

    def setUp(self):
        runtime = SimpleNamespace(version='pf4b-protocol-fixture', fresh=lambda: True, static={})
        with patch.object(runtime_version, 'RuntimeSnapshot', return_value=runtime):
            existing.BridgeServerTests.setUp(self)

    def dispatch(self, value=None, *, rid=None, headers=None, raw=None):
        body = raw if raw is not None else json.dumps(request() if value is None else value).encode()
        h = object.__new__(self.server_module.Handler)
        h.path = '/panel-fill/snapshot/preview'
        h.headers = {'Content-Length': str(len(body)), 'X-Geometry-Version': self.server_module.RUNTIME.version,
                     'X-Geometry-Session': self.server_module.root_context.session,
                     'X-Geometry-Request-Id': rid or str(uuid.uuid4()), **(headers or {})}
        h.rfile = io.BytesIO(body); h._local_only = lambda: False
        h._send = Mock(); h.send_error = Mock(); calls = []; paths = []

        def ask(command):
            path = Path(command.split(' ', 1)[1]); paths.append(path)
            calls.append((command.split(' ', 1)[0], json.loads(path.read_bytes())))
            return b'{"ok":true,"preview":{"revision":18446744073709551615,"token":7}}'

        with patch.object(self.server_module.RUNTIME, 'fresh', return_value=True), patch.object(self.server_module, 'ask_bridge', side_effect=ask):
            h.do_POST()
        self.assertTrue(h._send.called, 'PF4B_HTTP_CONTROLLED_ENTRY')
        self.assertTrue(all(not p.exists() for p in paths), 'PF4B_HTTP_PRIVATE_TEMP_REMOVED')
        return json.loads(h._send.call_args.args[0]), calls

    def test_PF4B_HTTP_EXACT_OPERATION_AND_RECEIPT(self):
        rid = str(uuid.uuid4()); result, calls = self.dispatch(rid=rid)
        self.assertTrue(result['ok']); self.assertEqual(result['preview']['revision'], '18446744073709551615')
        self.assertEqual(calls, [('engineering-preview', {'schema': 'engineering-transaction/1', 'expectedRevision': 12,
                         'operations': [{'op': 'export-fill-grid-snapshot', 'value': {'id': 71, 'fillId': 1, 'name': '測試快照', 'mainAlong': 'v'}}]})])
        self.assertEqual(self.server_module.root_context.api_receipts[rid][0], 'pf4b-preview:' + hashlib.sha256(json.dumps(request()).encode()).hexdigest())

    def test_PF4B_HTTP_BODY_BOUND_REPLAY(self):
        rid = str(uuid.uuid4()); first, _ = self.dispatch(rid=rid)
        replay, calls = self.dispatch(rid=rid); self.assertEqual(first, replay); self.assertEqual(calls, [])
        changed = request(); changed['input']['name'] = 'other'
        conflict, calls = self.dispatch(changed, rid=rid); self.assertFalse(conflict['ok']); self.assertEqual(calls, [])

    def test_PF4B_HTTP_STRICT_INPUT_NEVER_REACHES_NATIVE(self):
        variants = []
        for path, value in [('schema', 'engineering-transaction/1'), ('expectedRevision', 12), ('expectedRevision', '01'), ('expectedRevision', '18446744073709551616')]:
            r = request(); r[path] = value; variants.append(r)
        for key, value in [('fillId', 0), ('gridId', -1), ('gridId', 1.5), ('name', ''), ('name', '界' * 33), ('mainAlong', 'auto'), ('operations', [])]:
            r = request(); r['input'][key] = value; variants.append(r)
        r = request(); r['operations'] = []; variants.append(r)
        for value in variants:
            with self.subTest(value=value):
                result, calls = self.dispatch(value); self.assertFalse(result['ok']); self.assertEqual(calls, [])
        for raw in [b'{"schema":"a","schema":"b"}', b'{"x":NaN}']:
            result, calls = self.dispatch(raw=raw); self.assertFalse(result['ok']); self.assertEqual(calls, [])

    def test_PF4B_HTTP_REQUIRED_ORIGIN_AND_ACK(self):
        for headers in [{'X-Geometry-Version': ''}, {'X-Geometry-Session': 'other'}, {'X-Geometry-Request-Id': 'x'}, {'X-Geometry-Ack': '["x"]'}]:
            result, calls = self.dispatch(headers=headers); self.assertFalse(result['ok']); self.assertEqual(calls, [])


if __name__ == '__main__':
    unittest.main()
