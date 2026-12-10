#!/usr/bin/env python3
"""Isolated tests of the diagnostic's file binding; no native or browser run.

The bridge double reads the exact loadfile path supplied by diagnose(). Its
query summaries deliberately stay identical when the input bytes change.
"""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).with_name('diag_derived_host.py')
SPEC = importlib.util.spec_from_file_location('diag_459_under_test', SOURCE)
DIAG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DIAG)
SCENE = b'# same native summary, input A\n'
OTHER = b'# same native summary, input B\n'


def native_replies():
    return {
        'objects': {
            'faces': [
                {'kind': 'boundary', 'id': 1, 'bbox': [0, 0, 4000, 3000]},
                {'kind': 'placement', 'id': 2, 'bbox': [0, 0, 0, 0]},
            ],
            'parameters': [{'id': 1, 'card': {'fields': []}}],
            'parameterUses': [], 'gridSystems': [],
            'timbers': [{'id': i, 'surface': 2} for i in range(1, 54)],
        },
        'surfaces': {'surfaces': [{'id': 1, 'boundary': 1}, {'id': 2, 'boundary': 0}]},
        'references': {
            'timbers': [{'geometry': {'surface': 2}} for _ in range(53)],
            'grids': [{'surface': 2}],
        },
        'panel-fill-read': {'state': {
            'derivedPlacements': [{
                'id': 2, 'definition': {'h': 33},
                'derived': {'components': [{'outline': [[0, 0], [4000, 0], [4000, 3000], [0, 3000]]}]},
            }],
            'panelFills': [{'definition': {'id': 1, 'threshold': {'parameterId': 1, 'fieldId': 1}}}],
        }},
    }


def receipt():
    return {
        'schema': 'geometry-derived-host-ui/1',
        'case': 'r03-fixed-full',
        'exportSceneFile': 'r03-fixed.export.scene',
        'exportSceneBytes': len(SCENE),
        'exportSceneSha256': hashlib.sha256(SCENE).hexdigest(),
        'view': {
            'cards': [{'kind': 'placement', 'text': '自帶矩形 · 無邊界 1×1 mm'}],
            'rows': [{'kind': 'parameter', 'text': '0 處使用'}],
            'hostInspector': '外框尺寸\n0 × 0 mm',
            'face1Sid': 1, 'face1FeTimbers': 0, 'face1Layers': '尚無角材',
            'objectCanvasTimberElements': 0,
            'hostEnter': {'disabled': True}, 'threeViewPickInfo': '角材 3',
        },
        'sources': {'frontend': {'parameterUsage1': []}},
    }


class DiagnosticBindingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='j4-459-fixture-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.scene = self.root / 'r03-fixed.export.scene'
        self.scene.write_bytes(SCENE)
        self.receipt_file = self.root / 'walk_repro.result.json'
        self.ui = receipt()
        self.loaded = []
        self.load_paths = []
        self.closed = []
        self.before_bridge = None
        self.replies = native_replies()

    def call(self, *, selected=None, scenes=None, extra=None, ui_enabled=True):
        self.receipt_file.write_text(json.dumps(self.ui, ensure_ascii=False), encoding='utf-8')
        owner = self

        class BridgeDouble:
            def __init__(self, _exe):
                if owner.before_bridge:
                    owner.before_bridge()

            def send(self, command):
                if command.startswith('loadfile '):
                    path = Path(command[len('loadfile '):])
                    owner.loaded.append(path.read_bytes())
                    owner.load_paths.append(path)
                    return {'ok': True}
                if command == 'dump':
                    return {'text': 'unchanged world\n'}
                return copy.deepcopy(owner.replies[command])

            def close(self):
                owner.closed.append(True)

        argv = ['diag', '--bridge', 'isolated-double', '--repo', str(self.root)]
        if ui_enabled:
            argv += ['--ui-result', str(self.receipt_file)]
        argv += ['--ui-scene', str(selected or self.scene)]
        argv += [str(p) for p in (scenes if scenes is not None else [self.scene])]
        argv += extra or []
        output = io.StringIO()
        with mock.patch.object(DIAG, 'Bridge', BridgeDouble), \
                mock.patch.object(DIAG, 'locate', return_value=({'test': 'fixture:1'}, {'test': {'mentionsTimber': False}})), \
                mock.patch.object(sys, 'argv', argv), contextlib.redirect_stdout(output):
            try:
                status = DIAG.main()
            except Exception as exc:
                return 99, {'uncaught': type(exc).__name__ + ': ' + str(exc)}
        try:
            result = json.loads(output.getvalue())
        except json.JSONDecodeError:
            return status, {'invalidOutput': output.getvalue()}
        return status, result

    def assert_rejected(self, code, **kwargs):
        status, result = self.call(**kwargs)
        self.assertEqual(status, 1, code + ': must reject without uncaught errors: ' + repr(result))
        self.assertIs(result.get('ok'), False, code)
        self.assertIn(code, [e.get('code') for e in result.get('errors', [])], code + ': missing named failure')
        return result

    def test_T6_BIND_NORMAL_MATCH(self):
        status, result = self.call()
        self.assertEqual(status, 0, repr(result))
        self.assertIs(result.get('ok'), True)
        self.assertEqual(self.loaded, [SCENE])

    def test_T6_BIND_CHANGED_BYTES_SAME_SUMMARY(self):
        self.assertEqual(len(SCENE), len(OTHER))
        self.scene.write_bytes(OTHER)
        result = self.assert_rejected('T6_UI_SCENE_SHA256')
        self.assertFalse(result.get('uiComparison'), 'mismatched input must not be compared to UI')

    def test_T6_BIND_LENGTH(self):
        self.ui['exportSceneBytes'] += 1
        self.assert_rejected('T6_UI_SCENE_BYTES')

    def test_T6_BIND_PATH(self):
        other = self.root / 'other.scene'
        other.write_bytes(SCENE)
        self.assert_rejected('T6_UI_SCENE_PATH', selected=other, scenes=[other])

    def test_T6_BIND_OTHER_DIRECTORY_SAME_BASENAME(self):
        other = self.root / 'other'
        other.mkdir()
        scene = other / self.scene.name
        scene.write_bytes(SCENE)
        self.assert_rejected('T6_UI_SCENE_PATH', selected=scene, scenes=[scene])

    def test_T6_BIND_CASE(self):
        self.ui['case'] = 'ordinary-host-control'
        self.assert_rejected('T6_UI_RECEIPT_CASE')

    def test_T6_BIND_NATIVE_CASE_MUST_MATCH(self):
        self.replies['references']['timbers'] = self.replies['references']['timbers'][:1]
        self.replies['objects']['timbers'] = self.replies['objects']['timbers'][:1]
        self.assert_rejected('T6_UI_CASE_INPUT')

    def test_T6_BIND_UNKNOWN_SCHEMA(self):
        self.ui['schema'] = 'geometry-derived-host-ui/999'
        self.assert_rejected('T6_UI_RECEIPT_SCHEMA')

    def test_T6_BIND_LEGACY_NOT_RECERTIFIED(self):
        for key in ('schema', 'case', 'exportSceneFile'):
            del self.ui[key]
        self.assert_rejected('T6_UI_RECEIPT_SCHEMA')

    def test_T6_BIND_UNSAFE_RECEIPT_PATH(self):
        self.ui['exportSceneFile'] = '../r03-fixed.export.scene'
        self.assert_rejected('T6_UI_RECEIPT_PATH')

    def test_T6_BIND_DUPLICATE_SELECTED_SCENE(self):
        self.assert_rejected('T6_UI_SCENE_UNIQUE', scenes=[self.scene, self.scene])

    def test_T6_BIND_MISSING_SELECTED_SCENE(self):
        other = self.root / 'other.scene'
        other.write_bytes(SCENE)
        self.assert_rejected('T6_UI_SCENE_UNIQUE', scenes=[other])

    def test_T6_BIND_REQUIRE_RECEIPT_PAIR(self):
        self.assert_rejected('T6_UI_ARGUMENT_PAIR', ui_enabled=False)

    def test_T6_BIND_IMMUTABLE_LOAD_BYTES(self):
        self.before_bridge = lambda: self.scene.write_bytes(OTHER)
        status, result = self.call()
        self.assertEqual(self.loaded, [SCENE], 'T6_UI_LOAD_SNAPSHOT: bridge must receive the captured bytes')
        self.assertEqual(status, 0, repr(result))
        self.assertNotEqual(self.load_paths[0], self.scene)
        self.assertFalse(self.load_paths[0].exists(), 'private input snapshot must be removed after the bridge exits')
        self.assertEqual(self.scene.read_bytes(), OTHER, 'do not overwrite the caller original')
        self.assertEqual(self.closed, [True])

    def test_T6_BIND_RECORD_LOADED_INPUT(self):
        status, result = self.call()
        self.assertEqual(status, 0, repr(result))
        loaded = result.get('scenes', [{}])[0].get('input', {})
        self.assertEqual(loaded.get('sha256'), hashlib.sha256(SCENE).hexdigest(), 'T6_UI_INPUT_SHA_RECORDED')
        self.assertEqual(loaded.get('bytes'), len(SCENE), 'T6_UI_INPUT_BYTES_RECORDED')
        self.assertEqual(loaded.get('file'), str(self.scene.resolve()), 'T6_UI_INPUT_PATH_RECORDED')

    def test_T6_BIND_REQUIRED_VIEW_FIELDS(self):
        for field in ('cards', 'rows', 'hostInspector', 'face1Sid', 'face1FeTimbers', 'face1Layers',
                      'objectCanvasTimberElements', 'hostEnter', 'threeViewPickInfo'):
            with self.subTest(field=field):
                self.ui = receipt()
                del self.ui['view'][field]
                self.assert_rejected('T6_UI_VIEW_SCHEMA')

    def test_T6_BIND_REQUIRED_SOURCE_FIELD(self):
        del self.ui['sources']['frontend']['parameterUsage1']
        self.assert_rejected('T6_UI_SOURCES_SCHEMA')

    def test_T6_BIND_WRONG_NUMERIC_TYPES(self):
        for field in ('face1Sid', 'face1FeTimbers', 'objectCanvasTimberElements'):
            with self.subTest(field=field):
                self.ui = receipt()
                self.ui['view'][field] = False
                self.assert_rejected('T6_UI_VIEW_SCHEMA')

    def test_T6_BIND_RECEIPT_COUNT_AND_HASH_TYPES(self):
        for field, value in [('exportSceneBytes', True), ('exportSceneBytes', '29'),
                             ('exportSceneSha256', None), ('exportSceneSha256', 'not-a-sha')]:
            with self.subTest(field=field, value=value):
                self.ui = receipt()
                self.ui[field] = value
                self.assert_rejected('T6_UI_RECEIPT_DIGEST')

    def test_T6_SCOPE_GRID_EXPLICITLY_UNVERIFIED(self):
        status, result = self.call()
        self.assertEqual(status, 0, repr(result))
        self.assertEqual(result.get('okScope'), 'native-diagnostics-and-declared-ui-subchecks', 'T6_UI_LIMITED_OK_SCOPE')
        self.assertIn('T6_UI_GRID_NOT_OBSERVED', [x.get('code') for x in result.get('uiUnverified', [])], 'T6_UI_GRID_UNVERIFIED')
        self.assertIs(result.get('uiComplete'), False, 'T6_UI_NO_COMPLETE_CLAIM')
        self.assertEqual(len(result.get('uiComparison', {}).get(str(self.scene), {})), 9)

    def test_T6_SCOPE_UNKNOWN_GRID_FIELD_DOES_NOT_CERTIFY(self):
        self.ui['view']['face1FeGrids'] = 0
        status, result = self.call()
        self.assertEqual(status, 0, repr(result))
        self.assertIs(result.get('uiComplete'), False, 'T6_UI_UNKNOWN_FIELD_NOT_PASS')
        self.assertIn('T6_UI_GRID_NOT_OBSERVED', [x.get('code') for x in result.get('uiUnverified', [])])

    def test_T6_EXISTING_UI_MISMATCH_STILL_FAILS(self):
        self.ui['view']['face1Sid'] = 7
        status, result = self.call()
        self.assertEqual(status, 1, repr(result))
        self.assertIs(result.get('ok'), False)

    def test_T6_EXISTING_THREE_CASE_CHECK_STILL_FAILS_ON_ONE(self):
        status, result = self.call(extra=['--t6-cases'])
        self.assertEqual(status, 1, repr(result))
        self.assertIs(result.get('t6CasesMatch'), False)


if __name__ == '__main__':
    unittest.main(verbosity=2)
