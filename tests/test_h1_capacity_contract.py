"""H1 structured guide refusals and native-owned transport capacity.

The native tests use the actual bridge. The transport fakes only the existing
read-only capability declaration; they never emulate World validation.
"""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_timber_edit import Session


def capability(limit):
    return {'ok': True, 'schema': 'workspace-view-capabilities/1',
            'capabilities': ['workspace-view/1'],
            'workspace_view': {'schema': 'workspace-view/1',
                               'frames': ['front', 'side', 'top', 'bottom'],
                               'maxHiddenRoots': limit, 'maxOps': 16384,
                               'maxRequestBytes': 1048576}}


def view_request(count):
    return {'schema': 'workspace-view/1', 'expectedRevision': '0',
            'scope': {'kind': 'project'}, 'presentation': {'mode': 'three', 'focus': None},
            'layers': ['timber'], 'hidden': [{'kind': 'timber', 'id': 1}] * count}


class NativeCapacityContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ.get('GEOMETRY_TEST_BRIDGE')
        if not cls.executable:
            raise unittest.SkipTest('GEOMETRY_TEST_BRIDGE required for actual native tests')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='h1-capacity-native-')
        self.addCleanup(self.temp.cleanup)
        self.session = Session(self.executable)
        self.addCleanup(self.session.stop)
        scene = ('surface 1 origin 0 0 0 u +x v +y outline 0,0 4000,0 4000,3000 0,3000\n'
                 'spec retained 100\nspec replacement 200\n')
        scene += ''.join(f'guide {i} 1 u spec:retained\n' for i in range(1, 129))
        path = Path(self.temp.name) / 'full.scene'
        path.write_text(scene, encoding='utf-8')
        result = self.session.command('loadfile ' + str(path))
        self.assertTrue(result.get('ok'), 'H1_NATIVE_128_FIXTURE: ' + repr(result))

    def test_capacity_code_and_refusal_leave_definition_revision_and_ids_unchanged(self):
        before = self.session.command('dump'), self.session.command('newid')
        result = self.session.command('line guide 129 1 u spec:retained')
        self.assertFalse(result.get('ok'), 'H1_LINE_129_REJECTED')
        self.assertEqual(result.get('code'), 'CAPACITY', 'H1_LINE_CAPACITY_CODE')
        self.assertFalse(result.get('history_changed'), 'H1_LINE_CAPACITY_NO_HISTORY')
        self.assertEqual(before, (self.session.command('dump'), self.session.command('newid')),
                         'H1_LINE_CAPACITY_ZERO_WRITE')
        for text in ('輔助線', '目前 128', '上限 128', '新增 1'):
            self.assertIn(text, result.get('error', ''), 'H1_LINE_ACTIONABLE_ERROR')
        self.assertTrue(self.session.command('line guide 128 1 u spec:replacement')['ok'],
                        'H1_LINE_FULL_CAPACITY_REPLACE')

    def test_capacity_diagnostic_is_reset_before_each_line(self):
        self.assertFalse(self.session.command('line guide 129 1 u spec:retained')['ok'])
        before = self.session.command('dump')
        invalid = self.session.command('line guide invalid')
        self.assertFalse(invalid['ok'])
        self.assertNotIn('code', invalid, 'H1_LINE_CAPACITY_NOT_STICKY')
        self.assertEqual(before, self.session.command('dump'), 'H1_LINE_INVALID_ZERO_WRITE')
        success = self.session.command('line spec harmless 300')
        self.assertTrue(success['ok'])
        self.assertNotIn('code', success, 'H1_LINE_SUCCESS_NOT_CAPACITY')
        self.assertFalse(self.session.command('line guide 129 1 u spec:retained')['ok'])
        noop = self.session.command('line # empty command')
        self.assertTrue(noop['ok'])
        self.assertNotIn('code', noop, 'H1_LINE_EARLY_SUCCESS_NOT_CAPACITY')
        malformed = self.session.command('line nonsense')
        self.assertFalse(malformed['ok'])
        self.assertNotIn('code', malformed, 'H1_LINE_EARLY_RETURN_RESETS_DIAGNOSTIC')


class NativeCapacityTransport(unittest.TestCase):
    def module(self):
        path = ROOT / 'geometry-web/workspace_view_transport.py'
        spec = importlib.util.spec_from_file_location('h1_workspace_view_transport', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_limit_is_read_from_native_for_each_request_without_a_numeric_fallback(self):
        module = self.module()
        for limit, count in ((7, 7), (7, 8), (720, 720), (720, 721), (608, 609), (736, 736)):
            with self.subTest(limit=limit, count=count):
                calls = []
                body = json.dumps(view_request(count)).encode()
                def bridge(command):
                    calls.append(command)
                    if command == 'view-capabilities':
                        return json.dumps(capability(limit)).encode()
                    self.assertTrue(command.startswith('view-read '))
                    self.assertEqual(Path(command.split(' ', 1)[1]).read_bytes(), body)
                    return b'{"ok":true,"status":"READY"}'
                result = json.loads(module.file_request(body, bridge))
                self.assertEqual(result.get('ok'), count <= limit, 'H1_NATIVE_CAPACITY_AUTHORITATIVE')
                self.assertTrue(calls and calls[0] == 'view-capabilities', 'H1_NATIVE_CAPACITY_QUERIED')
                self.assertEqual(len(calls), 2 if count <= limit else 1, 'H1_NATIVE_CAPACITY_NO_STALE_CACHE')

    def test_bad_native_declarations_fail_closed_before_view_read(self):
        module = self.module()
        invalid = [b'not json', b'{"ok":true}', b'{"ok":false}',
                   json.dumps({'ok': True, 'schema': 'other', 'workspace_view': capability(720)['workspace_view']}).encode()]
        for limit in (None, True, False, 0, -1, 1.5, '720', 4294967296):
            invalid.append(json.dumps(capability(limit)).encode())
        missing = capability(720)
        del missing['workspace_view']['maxHiddenRoots']
        invalid.append(json.dumps(missing).encode())
        for reply in invalid:
            with self.subTest(reply=reply):
                reads = []
                def bridge(command):
                    reads.append(command)
                    return reply if command == 'view-capabilities' else b'{"ok":true,"status":"READY"}'
                result = json.loads(module.file_request(json.dumps(view_request(1)).encode(), bridge))
                self.assertFalse(result.get('ok'), 'H1_NATIVE_CAPACITY_FAIL_CLOSED')
                self.assertEqual(reads, ['view-capabilities'], 'H1_NATIVE_CAPACITY_NO_READ_ON_BAD_DECLARATION')

    def test_local_syntax_rejections_and_pick_do_not_query_capacity(self):
        module = self.module()
        bad = view_request(1)
        bad['hidden'] = 'not a list'
        def forbidden(command):
            self.fail('H1_SYNTAX_BEFORE_CAPABILITY: ' + command)
        for body in (b'not json', b'{}', json.dumps(bad).encode()):
            self.assertFalse(json.loads(module.file_request(body, forbidden))['ok'])
        pick = {'schema': 'workspace-view-pick/1', 'expectedRevision': '0',
                'viewKey': 'a' * 64, 'viewId': 'top', 'point': {'x': 0, 'y': 0}, 'radius': 1}
        calls = []
        def bridge(command):
            calls.append(command)
            return b'{"ok":true,"status":"NONE"}'
        self.assertTrue(json.loads(module.file_request(json.dumps(pick).encode(), bridge, pick=True))['ok'])
        self.assertEqual(len(calls), 1, 'H1_PICK_NO_CAPACITY_PREFLIGHT')
        self.assertTrue(calls[0].startswith('view-pick '), 'H1_PICK_COMMAND_UNCHANGED')


if __name__ == '__main__':
    unittest.main(verbosity=2)
