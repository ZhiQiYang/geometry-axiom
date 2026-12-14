"""A4 whole-house case: three bedrooms, two living rooms, kitchen, bath, corridor.

Every room is built through public bridge commands only:

* a complete 3D room shell of six surfaces (ceiling, floor and four walls),
  laid out like the App quick six-face box but at the room's own position;
* the flat-ceiling/2 framing template on that ceiling (preview, then confirm).
* a floor finish surface on the floor (finish surface + panel fill + its derived
  placement), the second derived placement of the room.

Surface ids always come from the bridge (`newid 6`), never from local arithmetic.
Counts are read back from the native dump exactly like space_modeling.py counts
the two independent native id spaces: `surface` uses both, `boundary` only the
boundary space, `placement`/`derived-placement` only the placement space.
"""
from copy import deepcopy
import json
from pathlib import Path
import re
import time

CEILING_Z = 2500
# (name, x0, y0, width, depth) in mm; 120 mm wall gaps, ceilings 2500 mm.
ROOMS = (
    ('客廳', 0, 0, 5000, 4200),
    ('餐廳', 5120, 0, 3740, 3301),
    ('廚房', 8980, 0, 3200, 2080),
    ('主臥', 0, 4320, 3880, 3600),
    ('走道', 5120, 3421, 1680, 3880),
    ('次臥', 6920, 3421, 3880, 3280),
    ('第三臥室', 6920, 6821, 3000, 3301),
    ('衛浴', 10040, 6821, 1800, 2200),
)
PARAMETERS = {'panelWidth': 915, 'panelLength': 1830, 'gap': 2,
              'timberWidth': 27, 'timberDepth': 33, 'maxSecondarySpacing': 367}


def shell_lines(ids, x0, y0, width, depth, height=CEILING_Z):
    """The App quick-box template (app.js submitBox6) translated to the room."""
    w, d, h = width, depth, height
    return [
        f'surface {ids[0]} origin {x0} {y0} {h} u +x v +y outline 0,0 {w},0 {w},{d} 0,{d}',
        f'surface {ids[1]} origin {x0} {y0} 0 u +y v +x outline 0,0 {d},0 {d},{w} 0,{w}',
        f'surface {ids[2]} origin {x0} {y0} 0 u +x v +z outline 0,0 {w},0 {w},{h} 0,{h}',
        f'surface {ids[3]} origin {x0} {y0 + d} 0 u +z v +x outline 0,0 {h},0 {h},{w} 0,{w}',
        f'surface {ids[4]} origin {x0} {y0} 0 u +z v +y outline 0,0 {h},0 {h},{d} 0,{d}',
        f'surface {ids[5]} origin {x0 + w} {y0} 0 u +y v +z outline 0,0 {d},0 {d},{h} 0,{h}',
    ]


def counts(scene):
    """Native id-space usage of one dump, by definition keyword."""
    result = {'boundaries': 0, 'placements': 0, 'derived_placements': 0, 'spaces': 0,
              'guides': 0, 'specs': 0, 'timbers': 0, 'grids': 0, 'finish_surfaces': 0,
              'panel_fills': 0}
    for line in scene.splitlines():
        tokens = line.split()
        if len(tokens) < 2 or not re.fullmatch(r'[0-9]+', tokens[1]):
            if tokens and tokens[0] == 'spec':
                result['specs'] += 1
            continue
        kind = tokens[0]
        if kind in ('surface', 'boundary'):
            result['boundaries'] += 1
        if kind in ('surface', 'placement', 'derived-placement'):
            result['placements'] += 1
        if kind == 'derived-placement':
            result['derived_placements'] += 1
        for name, key in (('space', 'spaces'), ('guide', 'guides'), ('timber', 'timbers'),
                          ('grid', 'grids'), ('finish-surface', 'finish_surfaces'),
                          ('panel-fill', 'panel_fills')):
            if kind == name:
                result[key] += 1
    return result


class ShellRefused(AssertionError):
    def __init__(self, room, line, reply):
        super().__init__(f'{room}: {line[:60]}: {reply!r}')
        self.room, self.line, self.reply = room, line, reply


class HouseBuilder:
    """Drives one bridge session; every step must succeed or raise with the reply."""

    def __init__(self, session, directory, policy):
        self.session = session
        self.directory = Path(directory)
        self.policy = policy
        self.rooms = []

    def command(self, text):
        return self.session.command(text)

    def ok(self, text):
        reply = self.command(text)
        if not reply.get('ok'):
            raise AssertionError(f'{text[:80]}: {reply!r}')
        return reply

    def packet(self, command, value):
        path = self.directory / 'request.json'
        path.write_text(json.dumps(value), encoding='utf-8')
        return self.command(command + ' ' + str(path))

    def seed_sources(self):
        revision = self.ok('engineering-read')['revision']
        operations = [{'op': 'publish-material', 'value': {'id': 'r03-board', 'version': 1,
                       'kind': 'panel', 'name': '明選試驗板材', 'width': 915, 'length': 1830, 'thickness': '6'}},
                      {'op': 'put-parameter', 'value': {'id': 90, 'name': '承接', 'fields': [
                          {'id': 1, 'name': 'X', 'type': 'dimension', 'input': '8'}]}}]
        result = self.packet('engineering-preview', {'schema': 'engineering-transaction/1',
                             'expectedRevision': revision, 'operations': operations})
        if not (result.get('ok') and result['preview']['valid']):
            raise AssertionError(repr(result))
        self.ok('engineering-confirm ' + str(result['preview']['token']))

    def shell(self, room):
        name, x0, y0, width, depth = room
        ids = self.ok('newid 6')['surfaces']
        # The App's mutate(): one history group, aborted on the first refusal.
        self.ok('line history-begin')
        for line in shell_lines(ids, x0, y0, width, depth):
            reply = self.command('line ' + line)
            if not reply.get('ok'):
                self.ok('line history-abort')
                raise ShellRefused(name, line, reply)
        self.ok('line history-end')
        return ids

    def framing_request(self, ceiling):
        read = self.packet('framing-template-read', {
            'schema': 'framing-template-read/2', 'boundaryId': ceiling,
            'template': {'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': self.policy}})
        if not read.get('ok'):
            raise AssertionError('framing read: ' + repr(read))
        return {'schema': 'framing-template-generate/1', 'expectedRevision': read['revision'],
                'contextKey': read['contextKey'], 'definitionFingerprint': read['definitionFingerprint'],
                'boundaryId': ceiling, 'on': ceiling,
                'template': {'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': self.policy},
                'parameters': deepcopy(PARAMETERS),
                'sources': {'panel': {'id': 'r03-board', 'version': 1},
                            'threshold': {'parameterId': 90, 'fieldId': 1}},
                'layout': {'corner': 'min-min', 'lengthAlong': 'v'},
                'material': {'boundary': 'rc', 'timber': 'literal'}}

    def frame_preview(self, ceiling):
        return self.packet('framing-template-preview', self.framing_request(ceiling))

    def frame(self, ceiling):
        pending = self.frame_preview(ceiling)
        if not (pending.get('ok') and pending.get('preview', {}).get('valid')):
            raise AssertionError(f'framing preview on {ceiling}: {pending!r}')
        confirmed = self.command('framing-template-confirm ' + str(pending['preview']['token']) + ' ' +
                                 pending['ownerKey'])
        if not (confirmed.get('ok') and confirmed.get('history_changed')):
            raise AssertionError(f'framing confirm on {ceiling}: {confirmed!r}')
        return pending

    def finish_floor(self, room, floor):
        """R02 panel fill on the room's floor: finish, fill and one derived host."""
        name, x0, y0, _width, _depth = room
        ids = self.ok('newid')
        operations = [
            {'op': 'put-finish-surface', 'value': {
                'id': ids['finishSurface'], 'name': name + '地板', 'boundaryId': floor,
                'frame': {'origin': [x0, y0, 0], 'U': '+Y', 'V': '+X', 'N': '-Z'},
                'structureSide': 1, 'obstacles': []}},
            {'op': 'put-panel-fill', 'value': {
                'id': ids['panelFill'], 'finishSurfaceId': ids['finishSurface'],
                'panel': {'id': 'r03-board', 'version': 1}, 'lengthAlong': 'v',
                'origin': [0, 0], 'gap': 2, 'pattern': 'straight',
                'threshold': {'parameterId': 90, 'fieldId': 1}}},
            {'op': 'put-derived-placement', 'value': {'id': ids['placement'],
                                                      'fillId': ids['panelFill'], 'h': 33}},
        ]
        pending = self.packet('panel-fill-preview', {
            'schema': 'panel-fill-transaction/1',
            'expectedRevision': self.ok('engineering-read')['revision'], 'operations': operations})
        if not (pending.get('ok') and pending.get('preview', {}).get('valid')):
            raise AssertionError(f'{name} floor preview: {pending!r}')
        self.ok('panel-fill-confirm ' + str(pending['preview']['token']))
        return ids['placement']

    def finish_floors(self):
        for step, room in zip(self.rooms, ROOMS):
            step['floor_host'] = self.finish_floor(room, step['surfaces'][1])
        return counts(self.ok('dump')['text'])

    def build(self, rooms=ROOMS, record=None):
        """Build rooms in order; `record(step)` receives counts after every step."""
        for room in rooms:
            started = time.monotonic()
            ids = self.shell(room)
            shell_seconds = time.monotonic() - started
            started = time.monotonic()
            pending = self.frame(ids[0])
            frame_seconds = time.monotonic() - started
            scene = self.ok('dump')['text']
            step = {'room': room[0], 'size': [room[3], room[4]], 'surfaces': ids,
                    'members': len(pending['preview']['members']), 'marks': len(pending['preview']['marks']),
                    'shell_seconds': round(shell_seconds, 3), 'frame_seconds': round(frame_seconds, 3),
                    'dump_bytes': len(scene.encode('utf-8')), 'counts': counts(scene)}
            self.rooms.append(step)
            if record:
                record(step)
        return self.rooms
