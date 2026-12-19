"""Drive the real fresh bridge with the archived #547 flow-A input.

This helper only transports native commands and records replies. It does not
generate a replacement scene, geometry, usages, history, or expected replies.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import tempfile

from tests._bridge import BridgeSession

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / 'tests/fixtures/stage1_regression'
SOURCE = json.loads((FIXTURES / 'source.json').read_text(encoding='utf-8'))
TEMPLATE = {
    'id': 'flat-ceiling', 'version': 2,
    'policyFingerprint': '3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58',
}
PARAMETERS = {
    'panelWidth': 915, 'panelLength': 1830, 'gap': 2,
    'timberWidth': 27, 'timberDepth': 33, 'maxSecondarySpacing': 367,
}
EXISTING = {'fillId': 1, 'hostId': 2, 'gridId': 1}

# Explicit legal UI command inputs for the capacity workload. These IDs are
# unoccupied in both checked archives; source 20 avoids the generated host 11.
LARGE_SURFACES = {
    10: 'surface 10 origin 4000 0 3000 u +x v +y outline 320,320 2280,320 2280,3621 320,3621',
    20: 'surface 20 origin 8000 0 3000 u +x v +y outline 320,320 2280,320 2280,3621 320,3621',
}


class NativeFlow:
    def __init__(self, case, binary, viewport, *, suffix=''):
        self.case = case
        self.binary = str(binary)
        self.viewport = viewport
        self.label = case.id() + f'.{viewport}' + suffix
        self.source = next(row for row in SOURCE['archives'] if row['viewport'] == viewport)
        self.scene_path = FIXTURES / self.source['scene_file']
        self.scene = self.scene_path.read_bytes()
        case.assertEqual(self.source['scene_bytes'], len(self.scene), 'R187_SOURCE_BYTES')
        case.assertEqual(self.source['scene_sha256'], hashlib.sha256(self.scene).hexdigest(),
                         'R187_SOURCE_ARCHIVE_MEMBER_SHA256')
        self.records = []
        self.bridge = None
        self.temporary = None

    def __enter__(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='geometry-stage1-native-')
        self.directory = Path(self.temporary.name)
        try:
            # BridgeSession applies the unchanged binaries.py freshness check.
            self.bridge = BridgeSession(self.binary)
            self.ok('reset')
            self.empty_text = self.ok('dump')['text']
            self.ok('loadfile ' + str(self.scene_path))
            self.case.assertEqual(self.scene.decode('utf-8'), self.ok('dump')['text'],
                                  'R187_COLD_FLOW_A_EXACT')
            engineering = self.ok('engineering-read')['state']
            self.case.assertEqual(1, len(engineering['materials']), 'R187_ONE_ARCHIVED_PANEL')
            material = engineering['materials'][0]
            self.panel = {'id': material['id'], 'version': material['version']}
            return self
        except BaseException as exc:
            self.__exit__(type(exc), exc, exc.__traceback__)
            raise

    def __exit__(self, exc_type, exc, traceback):
        try:
            if self.bridge is not None:
                self.bridge.stop()
        finally:
            try:
                destination = os.environ.get('GEOMETRY_STAGE1_NATIVE_RECEIPTS')
                if destination:
                    directory = Path(destination)
                    directory.mkdir(parents=True, exist_ok=True)
                    sidecar_path = Path(self.binary + '.fingerprint.json')
                    sidecar = json.loads(sidecar_path.read_text(encoding='utf-8'))
                    receipt = {
                        'schema': 'stage1-native-command-receipt/1',
                        'test': self.label,
                        'outcome': {'exception': exc_type.__name__, 'message': str(exc)} if exc_type else 'completed',
                        'source_pr': SOURCE['source_pr'], 'source_head': SOURCE['source_head'],
                        'product_main': SOURCE['product_main'], 'fixture': self.source,
                        'bridge': {
                            'path': self.binary,
                            'sha256': hashlib.sha256(Path(self.binary).read_bytes()).hexdigest(),
                            'fingerprint': sidecar['fingerprint'], 'command': sidecar['command'],
                        },
                        'records': self.records,
                    }
                    name = re.sub(r'[^A-Za-z0-9_.-]+', '_', self.label) + '.json.xz'
                    raw = (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
                    (directory / name).write_bytes(lzma.compress(raw))
            finally:
                if self.temporary is not None:
                    self.temporary.cleanup()
        return False

    def command(self, command):
        reply = self.bridge.command(command)
        self.records.append({'command': command, 'reply': reply})
        return reply

    def ok(self, command):
        reply = self.command(command)
        self.case.assertTrue(reply.get('ok'), 'R187_NATIVE_COMMAND: ' + repr(reply))
        return reply

    def packet(self, command, request):
        raw = json.dumps(request, ensure_ascii=False).encode('utf-8')
        path = self.directory / f'request-{len(self.records)}.json'
        path.write_bytes(raw)
        reply = self.command(command + ' ' + str(path))
        self.records[-1]['request'] = deepcopy(request)
        self.records[-1]['request_sha256'] = hashlib.sha256(raw).hexdigest()
        return reply

    def snapshot(self):
        dump = self.ok('dump')
        return {
            'text': dump['text'], 'revision': int(dump['revision']),
            'definition_sha256': dump['definition_sha256'], 'newid': self.ok('newid'),
        }

    def preview(self, *, boundary=1, on=1, existing=None):
        read = self.packet('framing-template-read', {
            'schema': 'framing-template-read/2', 'boundaryId': boundary, 'template': TEMPLATE,
        })
        self.case.assertTrue(read.get('ok'), 'R187_NATIVE_FRAMING_READ: ' + repr(read))
        request = {
            'schema': 'framing-template-generate/1', 'expectedRevision': read['revision'],
            'contextKey': read['contextKey'], 'definitionFingerprint': read['definitionFingerprint'],
            'boundaryId': boundary, 'on': on, 'template': TEMPLATE, 'parameters': PARAMETERS,
            'layout': {'corner': 'min-min', 'lengthAlong': 'v'},
            'material': {'boundary': 'rc', 'timber': 'literal'},
            'sources': {'panel': self.panel, 'threshold': {'parameterId': 1, 'fieldId': 1}},
        }
        if existing is not None:
            request['existing'] = existing
        return self.packet('framing-template-preview', request)

    def confirm(self, candidate):
        return self.command('framing-template-confirm ' + str(candidate['preview']['token'])
                            + ' ' + candidate['ownerKey'])

    def references(self):
        return self.ok('references')


def native_bounds(components):
    """Extents of the returned native outlines; no geometry regeneration."""
    points = [point for component in components for point in component['outline']]
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]
