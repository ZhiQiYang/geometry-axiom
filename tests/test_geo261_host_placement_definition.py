"""H engineering host admission reads K definitions before any geometry work."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests.test_geo261_native_kernel import native

SOURCE = ROOT / 'geometry-app/native/reference_sources.inc'
FLAGS = ['GEOMETRY_KERNEL_EXTERNAL=1', 'GEOMETRY_WOODWORKING_EXTERNAL=1',
         'GEOMETRY_HOST_HISTORY_EXTERNAL=1', 'GEOMETRY_HOST_CANDIDATE_EXTERNAL=1']
CONTROLS = (
    ('domain', 'if(derived)*derived=definition.domain==GEO_PLACEMENT_REGION_SET;',
     'if(derived)*derived=direct_derived;', 'actual', 'host-placement-actual-definition-controls-derived'),
    ('derived-geometry', 'if(ctx->use_current_values||kind==GEO_PLACEMENT_SOURCE_DEFINITION)return false;',
     'if(ctx->use_current_values)return false;', 'derived', 'host-placement-definition-avoids-derived-geometry'),
)


class HostPlacementDefinitionBoundary(unittest.TestCase):
    def test_host_callback_consumes_actual_definition_and_keeps_legacy_gates(self):
        text = SOURCE.read_text(encoding='utf-8')
        start = text.index('static bool reference_eng_placement(')
        end = text.index('static bool reference_grid_definition(', start)
        callback = text[start:end]
        self.assertIn('geo_placement_sources_definition(ctx->placement_sources,id,&definition)', callback)
        self.assertLess(callback.index('app_eng_placement'), callback.index('geo_placement_sources_definition'))
        self.assertLess(callback.index('ctx->use_current_values'), callback.index('geo_placement_sources_definition'))
        self.assertNotIn('reference_placement_frame', callback)

    def test_controls_have_unique_anchors_and_exact_oracles(self):
        text = SOURCE.read_text(encoding='utf-8')
        harness = (ROOT / 'tests/geo261_host_placement_definition_harness.c').read_text(encoding='utf-8')
        for name, before, after, case, marker in CONTROLS:
            with self.subTest(control=name):
                self.assertEqual(1, text.count(before))
                self.assertNotEqual(before, after)
                self.assertIn('"' + marker + '"', harness)


class HostPlacementDefinition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = native()
        cls.client = build.compile(ROOT / 'tests/geo261_host_placement_definition_harness.c', 'host-placement-definition', FLAGS)
        cls.exe = build.link('host-placement-definition', [cls.client, *build.product_objects()])

    def case(self, name, exe=None, marker=None):
        run = subprocess.run([str(exe or self.exe), name], capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(1 if marker else 0, run.returncode, 'Crash/setup is not an authority verdict: ' + run.stdout + run.stderr)
        self.assertEqual('ASSERT:' + marker + '\n' if marker else '', run.stderr)
        self.assertEqual('', run.stdout)

    def test_actual_definition_controls_both_domain_directions_and_dependency(self): self.case('actual')
    def test_missing_and_snapshot_gates_remain_direct(self): self.case('gates')
    def test_malformed_definition_keeps_output_and_authored_world_unchanged(self): self.case('malformed')
    def test_derived_host_definition_does_not_evaluate_derived_geometry(self): self.case('derived')
    def test_placement_redeclare_allocation_failure_reports_capacity(self): self.case('redeclare-oom')  # #118 item 4
    # #528: the outline-free `surface` spelling is the same redeclare through a second public entry.
    def test_surface_without_outline_redeclare_allocation_failure_reports_capacity(self): self.case('surface-redeclare-oom')

    def scene_case(self, name, scene):
        """Cases that load a scene file. The impact preview prints to stderr, so only ASSERT lines are a verdict."""
        path = native().work / (name + '.scene')
        path.write_bytes(scene)
        run = subprocess.run([str(self.exe), name, str(path)], capture_output=True, text=True, encoding='utf-8', timeout=120)
        asserts = [line for line in run.stderr.splitlines() if line.startswith('ASSERT:')]
        self.assertEqual([], asserts, run.stderr)
        self.assertEqual(0, run.returncode, 'Crash/setup is not an authority verdict: ' + run.stdout + run.stderr)

    def test_surface_outline_redeclare_allocation_failure_reports_capacity(self):
        # #528: the combined `surface ... outline` redeclare loses its allocation inside the full revalidation
        # of a World that holds a boundary pair; the refusal reaches the user as the impact preview issue.
        self.scene_case('surface-outline-redeclare-oom', (
            b'boundary 1 outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000\n'
            b'placement 1 on boundary 1 origin 0 0 2500 u +x v +y\n'
            b'requires boundary-pair/1\nboundary-pair begin 1 2\n'
            b'timber 1 27 20 role boundary\ntimber 2 27 20 role boundary\n'
            b'place 1 on 1 at-face e0 +u +n\nplace 2 on 1 at-face e2 +u +n\nboundary-pair end\n'))

    def test_scene_read_failure_after_any_prefix_reports_read_failure(self):
        # #528: the stream fails after every prefix of a valid scene; a half-read line must not be diagnosed as text.
        self.scene_case('scene-read-partial-failure', (
            b'placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'
            b'placement 2 origin 0 0 50 u +x v +y rect 0 0 100 100\n'))

    def test_two_isolated_controls_fail_precise_h_authority_oracles(self):
        build = native()
        originals = [ROOT / 'current_geometry.c', ROOT / 'geometry-core/references.inc', SOURCE,
                     ROOT / 'tests/geo261_host_placement_definition_harness.c']
        saved = {p: p.read_bytes() for p in originals}
        for name, before, after, case, marker in CONTROLS:
            with self.subTest(control=name):
                texts = {p: data.replace(b'\r\n', b'\n').decode('utf-8') for p, data in saved.items()}
                self.assertEqual(1, texts[SOURCE].count(before))
                texts[SOURCE] = texts[SOURCE].replace(before, after)
                paths = {p.resolve(): build.work / ('host-placement-' + name + '-' + p.name) for p in originals}
                for p in originals:
                    def include(match):
                        path = (p.parent / match.group(1)).resolve()
                        return '#include "' + str(paths.get(path, path)).replace('\\', '/') + '"'
                    paths[p.resolve()].write_text(re.sub(r'^#include "([^"]+)"', include, texts[p], flags=re.MULTILINE), encoding='utf-8')
                client = build.compile(paths[originals[-1].resolve()], 'host-placement-control-' + name, FLAGS)
                exe = build.link('host-placement-control-' + name, [client, *build.product_objects()])
                self.case(case)
                self.case(case, exe, marker)
                self.case(case)
                for p, data in saved.items():
                    self.assertEqual(data, p.read_bytes())


SURFACE = b'surface 1 origin 0 0 0 u +x v +y outline 0,0 4000,0 4000,3000 0,3000\n'
PAIR_WORLD = (b'boundary 1 outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000\n'
              b'placement 1 on boundary 1 origin 0 0 2500 u +x v +y\n'
              b'requires boundary-pair/1\nboundary-pair begin 1 2\n'
              b'timber 1 27 20 role boundary\ntimber 2 27 20 role boundary\n'
              b'place 1 on 1 at-face e0 +u +n\nplace 2 on 1 at-face e2 +u +n\nboundary-pair end\n')
# name, the allocation that is lost, whether the cached World snapshots are forgotten first, scene.
# Every scene is one the unfaulted bridge loads.
REDECLARES = (
    ('placement', 'world', False, b'placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'
                                  b'placement 1 origin 1 0 0 u +x v +y rect 0 0 100 100\n'),
    ('surface-without-outline', 'world', False, b'surface 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'
                                                b'surface 1 origin 1 0 0 u +x v +y rect 0 0 100 100\n'),
    ('boundary', 'world', False, b'boundary 1 outline 0,0 100,0 100,100 0,100\n'
                                 b'boundary 1 outline 0,0 100,0 100,120 0,120\n'),
    ('grid', 'world', False, SURFACE + b'grid 1 on 1 u 1000\ngrid 1 on 1 u 2000\n'),
    ('timber', 'world', False, SURFACE + b'timber 90 20 20 role boundary\ntimber 90 20 33 role boundary\n'
                                         b'place 90 on 1 at-face e0 +u +n\n'),
)
SNAPSHOTS = (
    ('surface-with-outline', 'world', True, b'surface 1 origin 0 0 0 u +x v +y outline 0,0 100,0 100,100 0,100\n'
                                            b'surface 1 origin 0 0 5 u +x v +y outline 0,0 100,0 100,120 0,120\n'),
    ('placement-new', 'world', True, b'placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'),
    ('surface-without-outline-new', 'world', True, b'surface 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'),
    ('column', 'world', True, b'column 1 at 10 10 size 10 20 z 0 100\n'),
    ('beam', 'world', True, b'beam 1 along x from 20 to 80 at 75 width 10 depth 10 top 100\n'),
    ('delete', 'world', True, b'boundary 1 outline 0,0 100,0 100,100 0,100\ndelete boundary 1\n'),
    ('space', 'world', True, b'space 1\nspace 1\n'),
    ('grid-new', 'world', False, SURFACE + b'grid 1 on 1 u 1000\n'),
    ('boundary-pair-revalidation', 'world', False, PAIR_WORLD),
    ('boundary-pair-frame', 'pair', False, PAIR_WORLD),
)
# A redeclare that really breaks what depends on it: the timber no longer has a span on the shrunken surface.
BROKEN_REDECLARE = (SURFACE + b'timber 90 20 20 role boundary\nplace 90 on 1 at-face e0 +u +n\n'
                    b'surface 1 origin 0 0 0 u +x v +y outline 0,0 10,0 10,10 0,10\n')
# A redeclare the scene file may not make without a preview, in a World whose revalidation allocates.
PREVIEW_REDECLARE = PAIR_WORLD + b'surface 1 origin 0 0 2600 u +x v +y outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000\n'
MARKER = 'I33_PUBLIC_LOADFILE_REDECLARE_ALLOC_FAILURE_IS_UNSUPPORTED_CAPACITY'
SNAPSHOT_MARKER = 'I33_PUBLIC_LOADFILE_SNAPSHOT_ALLOC_FAILURE_IS_UNSUPPORTED_CAPACITY'
INVALID = ('INVALID', 'SCENE_INVALID')
CAPACITY = ('UNSUPPORTED', 'CAPACITY')
UNCHANGED = {'fired': True, 'world_unchanged': True, 'history_unchanged': True, 'revision_unchanged': True}


class PublicLoadfileCapacity(unittest.TestCase):
    """The bridge `loadfile` reply itself: its status and code fields, never the wording of its error."""
    @classmethod
    def setUpClass(cls):
        build = native()
        client = build.compile(ROOT / 'tests/i33_public_loadfile_capacity_harness.c', 'i33-public-loadfile-capacity', FLAGS)
        cls.exe = build.link('i33-public-loadfile-capacity', [client, *build.product_objects()])
        cls.work = build.work
        cls.earlier = cls.work / 'i33-loadfile-earlier.scene'
        cls.earlier.write_bytes(b'placement 9 origin 0 0 0 u +x v +y rect 0 0 50 50\n')

    def session(self, *script):
        """Run one bridge session; returns [(reply, probe), ...], one pair per load."""
        run = subprocess.run([str(self.exe), *map(str, script)], capture_output=True, timeout=60)
        self.assertEqual(0, run.returncode, 'Crash/setup is not a verdict: ' + run.stderr.decode('utf-8', 'replace'))
        lines = [json.loads(line) for line in run.stdout.decode('utf-8').splitlines()]
        self.assertEqual(0, len(lines) % 2)
        pairs = list(zip(lines[::2], lines[1::2]))
        for reply, probe in pairs:
            self.assertIn('ok', reply)
            self.assertEqual(['probe'], list(probe))
        return [(reply, probe['probe']) for reply, probe in pairs]

    @staticmethod
    def verdict(reply):
        return reply.get('status'), reply.get('code')

    @staticmethod
    def settled(reply):
        return {key: value for key, value in reply.items() if key != 'revision'}

    @staticmethod
    def unnoticed(control, reply):
        """The load ended as it does unfaulted. An accepted load may come back without its optional digest."""
        if reply == control:
            return True
        digest = 'definition_sha256'
        return bool(control['ok'] and reply['ok'] and digest not in reply and
                    {key: value for key, value in control.items() if key != digest} == reply)

    def sweep(self, name, kind, drain, scene, marker=MARKER):
        """Lose each allocation of one load in turn. Returns (the unfaulted reply, how many loads were refused).

        An earlier scene is loaded first, so "unchanged" is measured against a World, a history and a revision
        that are not the defaults. A faulted load either does not notice (it ends as it does unfaulted) or is refused
        as a capacity refusal that leaves all three alone. The same file is then loaded again, unfaulted."""
        path = self.work / ('i33-loadfile-' + name + '.scene')
        path.write_bytes(scene)
        prefix = ['load', self.earlier] + (['drain'] if drain else [])
        (earlier, _), (control, probe) = self.session(*prefix, 'load', path)
        self.assertTrue(earlier['ok'], earlier)
        self.assertFalse(probe['fired'])
        refused = 0
        for nth in range(64):
            (_, _), (reply, probe), (again, again_probe) = self.session(*prefix, 'arm', kind, nth, 'load', path, 'load', path)
            if not probe['fired']:
                self.assertEqual(control, reply)
                return control, refused
            where = '%s: %s allocation %d: %r' % (name, kind, nth, reply)
            if not self.unnoticed(control, reply):
                refused += 1
                self.assertFalse(reply['ok'], where)
                self.assertEqual(CAPACITY, self.verdict(reply), marker + ' ' + where)
                self.assertEqual({'ok', 'error', 'status', 'code'}, set(reply), where)
                self.assertEqual(UNCHANGED, probe, 'I33_PUBLIC_LOADFILE_CAPACITY_REFUSAL_KEEPS_WORLD_HISTORY_REVISION ' + where)
            # The diagnosis of a refused load does not reach the next one.
            self.assertFalse(again_probe['fired'])
            self.assertEqual(self.settled(control), self.settled(again),
                             'I33_PUBLIC_LOADFILE_CAPACITY_DOES_NOT_LEAK_INTO_NEXT_LOAD ' + where)
        self.fail(name + ': the allocations of one load were not exhausted')

    def accepted_sweep(self, entries, marker):
        for name, kind, drain, scene in entries:
            with self.subTest(entry=name):
                control, refused = self.sweep(name, kind, drain, scene, marker)
                self.assertTrue(control['ok'], control)
                self.assertEqual((None, None), self.verdict(control))
                self.assertGreater(refused, 0, name + ': no allocation failure refused the load')

    def test_public_loadfile_redeclare_allocation_failure_is_unsupported_capacity(self):
        self.accepted_sweep(REDECLARES, MARKER)

    def test_public_loadfile_snapshot_allocation_failure_is_unsupported_capacity(self):
        self.accepted_sweep(SNAPSHOTS, SNAPSHOT_MARKER)

    def test_public_loadfile_invalid_redeclare_stays_invalid_under_allocation_failure(self):
        # Nothing in this file is short of resources: with or without a lost allocation it is the definition
        # that is refused, unless the lost allocation is the very thing that stopped the judgement.
        control, refused = self.sweep('broken-redeclare', 'world', False, BROKEN_REDECLARE)
        self.assertFalse(control['ok'])
        self.assertEqual(INVALID, self.verdict(control), 'I33_PUBLIC_LOADFILE_INVALID_REDECLARE_IS_INVALID %r' % (control,))
        self.assertEqual(0, refused)
        control, refused = self.sweep('preview-redeclare', 'world', False, PREVIEW_REDECLARE)
        self.assertFalse(control['ok'])
        self.assertEqual(INVALID, self.verdict(control), 'I33_PUBLIC_LOADFILE_INVALID_REDECLARE_IS_INVALID %r' % (control,))
        self.assertGreater(refused, 0)


RECT = 'origin 0 0 0 u +x v +y rect 0 0 100 100'
OUTLINE = 'outline 0,0 4000,0 4000,3000 0,3000'
ROOM = ['surface 1 origin 0 0 2500 u +x v +y ' + OUTLINE, 'timber 1 27 33 role boundary']
GRID_FACE = {
    'placement': ['placement 1 origin 0 0 0 u +x v +y rect 0 0 4000 3000', 'placement 1 origin 0 0 0 u +x v +y rect 0 0 4000 2000'],
    'surface-rect': ['surface 1 origin 0 0 0 u +x v +y rect 0 0 4000 3000', 'surface 1 origin 0 0 0 u +x v +y rect 0 0 4000 2000'],
    'surface-outline': ['surface 1 origin 0 0 2500 u +x v +y ' + OUTLINE, 'surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,2000 0,2000'],
}
PARAMETER_SCENE = ROOT / 'tests/fixtures/legacy-two-axis-stagger-param.scene'
CAPACITY_SCENES = {
    # 合法場景：第二次宣告同一個 id（重宣告）。
    'placement': ['placement 1 ' + RECT, 'placement 1 ' + RECT.replace('origin 0', 'origin 1')],
    'surface-rect': ['surface 1 ' + RECT, 'surface 1 ' + RECT.replace('origin 0', 'origin 1')],
    'boundary': ['boundary 1 ' + OUTLINE, 'placement 1 on boundary 1 origin 0 0 2500 u +x v +y',
                 'boundary 1 outline 0,0 4100,0 4100,3000 0,3000'],
    'grid': [ROOM[0], 'grid 1 on 1 v 500 1000', 'grid 1 on 1 v 500 1200'],
    'timber': [ROOM[0], 'spec a 500', 'guide 1 1 v spec:a', 'spec a 600', ROOM[1], 'timber 1 30 33 role boundary',
               'place 1 on 1 at-face e0 +u +n'],
    # 幾何上真的不合法：面縮小後主網格的支點落在面外（I10）。
    **{'invalid-' + kind: [first, 'grid 1 on 1 v 2500', second] for kind, (first, second) in GRID_FACE.items()},
    # 幾何拒絕的文字會回顯使用者輸入；輸入裡出現診斷碼字樣不是容量。
    'echo': ['placement 1 origin 0 0 0 u +x v +y rect 0 0 4000 3000', 'guide 1 1 v spec:CAPACITY:'],
    # 第 3 行開始的 place 批次先靜音試跑（GEO-300），第 4 行才是真正的幾何拒絕。
    'trial-then-echo': ROOM + ['place 1 on 1 at-face e0 +u +n', 'guide 2 1 v spec:CAPACITY:'],
    # 同上，但 World 裡有 boundary-pair：試跑的重驗另要一塊 World 大小的暫存。
    'pair-trial-then-echo': PAIR_WORLD.decode('ascii').splitlines() + [
        'timber 3 27 20 role boundary', 'place 3 on 1 at-face e4 +u +n', 'guide 9 1 v spec:CAPACITY:'],
    # 合法場景：boundary-pair World 再宣告一根游離柱；第 10 行的重驗要一塊 boundary-pair 暫存。
    'pair-column': PAIR_WORLD.decode('ascii').splitlines() + ['column 1 at 2000 2000 size 10 10 z 0 100'],
}
SNAPSHOT_REFUSALS = {
    'placement': ['line 2: 重宣告後有物件失效（參考線/角材/空間沒全過）: placement 1: CAPACITY: placement snapshot unavailable'],
    'surface-rect': ['line 2: 重宣告後有物件失效（參考線/角材/空間沒全過）: placement 1: CAPACITY: placement snapshot unavailable'],
    'boundary': ['line 3: 重宣告後有物件失效（承載面/參考線/角材/空間沒全過）: boundary 1: CAPACITY: boundary snapshot unavailable'],
    'grid': ['line 2: CAPACITY: grid trial snapshot unavailable', 'line 2: CAPACITY: grid snapshot unavailable',
             'line 3: CAPACITY: grid trial snapshot unavailable', 'line 3: CAPACITY: replacement snapshot unavailable'],
    'timber': ['line 6: I8: invalid definition/reference; World unchanged: CAPACITY: replacement snapshot unavailable'],
}
MEMORY = 'UNSUPPORTED/CAPACITY: parameter evaluation memory'


class LoadfileCapacityClassification(unittest.TestCase):
    """B528-01／I33：讀取時配置失敗的拒絕是 UNSUPPORTED／CAPACITY，不是幾何 INVALID；幾何拒絕仍是 INVALID。

    探針（tests/integration/loadfile_capacity_probe.c）把整個 bridge 編成一個翻譯單元，
    讓第 n 次配置失敗一次，再呼叫產品的 cmd_loadfile；產品檔一個位元組都不改。
    """

    @classmethod
    def setUpClass(cls):
        build = native()
        probe = build.compile(ROOT / 'tests/integration/loadfile_capacity_probe.c', 'loadfile-capacity-probe')
        cls.exe = build.link('loadfile-capacity-probe', [probe])
        cls.scenes = {'parameters': PARAMETER_SCENE}
        for name, lines in CAPACITY_SCENES.items():
            cls.scenes[name] = build.work / ('loadfile-capacity-' + name + '.scene')
            cls.scenes[name].write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')

    def load(self, mode, n, scene, line=-1, then=None):
        """回傳（各次 loadfile 的回覆, 注入有沒有發生, World／歷史／revision 是否都沒變）。"""
        command = [str(self.exe), mode, str(n), str(self.scenes[scene]), str(line)]
        run = subprocess.run(command + ([str(self.scenes[then])] if then else []), capture_output=True, timeout=120)
        tail = run.stderr.decode('utf-8', 'replace').strip().splitlines()[-1:]
        self.assertEqual(0, run.returncode, 'Crash/setup is not a classification verdict: %r %r' % (command, tail))
        probe = re.fullmatch(r'PROBE fired=(\d) line=-?\d+ closing=\d world_unchanged=(\d) history_unchanged=(\d) revision_unchanged=(\d)', tail[0])
        self.assertIsNotNone(probe, tail)
        replies = [json.loads(text) for text in run.stdout.decode('utf-8').splitlines()]
        self.assertEqual(2 if then else 1, len(replies))
        return replies, probe.group(1) == '1', probe.groups()[1:] == ('1', '1', '1')

    def sweep(self, mode, scene, line=-1):
        """逐一讓每一次配置失敗，直到注入點用完；回傳每一筆拒絕（n, 回覆）。"""
        refusals, start = [], 0
        with ThreadPoolExecutor(4) as pool:
            while True:
                rows = list(pool.map(lambda n: (n, *self.load(mode, n, scene, line)), range(start, start + 32)))
                for n, (reply,), fired, unchanged in rows:
                    if not fired:
                        return refusals
                    if not reply['ok']:
                        self.assertTrue(unchanged, 'I8: a refused load must leave World, history and revision alone: %r' % ((scene, n, reply),))
                        refusals.append((n, reply))
                start += 32

    @staticmethod
    def verdict(reply):
        return reply.get('status'), reply.get('code')

    def assert_capacity(self, scene, refusals, where):
        """文字帶容量診斷的拒絕必須是 UNSUPPORTED／CAPACITY；回傳這類拒絕的文字。"""
        named = [(n, reply) for n, reply in refusals if where(reply['error'])]
        for n, reply in named:
            self.assertEqual(CAPACITY, self.verdict(reply), 'I33: %r' % ((scene, n, reply),))
        return [reply['error'] for _, reply in named]

    def test_legal_scenes_load_without_fault_and_carry_no_refusal_class(self):
        for scene in (*SNAPSHOT_REFUSALS, 'parameters'):
            with self.subTest(scene=scene):
                (reply,), fired, _ = self.load('any', -1, scene)
                self.assertFalse(fired)
                self.assertIs(True, reply['ok'], reply)
                self.assertNotIn('status', reply)
                self.assertNotIn('code', reply)

    def test_world_snapshot_allocation_failure_on_redeclare_is_unsupported_capacity(self):
        for scene, expected in SNAPSHOT_REFUSALS.items():
            with self.subTest(scene=scene):
                refusals = self.sweep('world', scene)
                self.assertEqual(expected, [reply['error'] for _, reply in refusals])
                self.assertEqual(expected, self.assert_capacity(scene, refusals, lambda error: True))

    def test_boundary_pair_input_frame_allocation_failure_is_unsupported_capacity(self):
        refusals = self.sweep('pair-frame', 'placement')
        self.assertEqual(['line 0: CAPACITY: boundary-pair input frame unavailable'], [reply['error'] for _, reply in refusals])
        self.assert_capacity('placement', refusals, lambda error: True)

    def test_any_allocation_failure_while_a_definition_line_revalidates_is_unsupported_capacity(self):
        # 行內每一次配置都失敗一遍。重驗用的參數求值配置（78 次呼叫）失敗時，原因要帶到公開回覆；
        # 重宣告、新增承載面、新增網格、角材重宣告各走不同的回報路徑。
        cases = (
            ('placement', 1, 'line 1: 新增承載面後有物件失效（已回滾）: ' + MEMORY, 78),
            ('placement', 2, 'line 2: 重宣告後有物件失效（參考線/角材/空間沒全過）: placement 1: ' + MEMORY, 78),
            ('surface-rect', 2, 'line 2: 重宣告後有物件失效（參考線/角材/空間沒全過）: placement 1: ' + MEMORY, 78),
            ('boundary', 3, 'line 3: 重宣告後有物件失效（承載面/參考線/角材/空間沒全過）: boundary 1: ' + MEMORY, 78),
            ('grid', 2, 'line 2: 新增網格後有物件失效（已回滾）: ' + MEMORY, 78),
            ('timber', 6, 'line 6: I8: invalid definition/reference; World unchanged: ' + MEMORY, 78),
        )
        for scene, line, message, count in cases:
            with self.subTest(scene=scene, line=line):
                refusals = self.sweep('any', scene, line)
                named = self.assert_capacity(scene, refusals, lambda error: error.endswith(MEMORY))
                self.assertEqual([message] * count, named)
                for n, reply in refusals:
                    # 反方向也要成立：公開代碼說 CAPACITY，文字就要說得出是哪個容量原因。
                    self.assertEqual('CAPACITY' in reply['error'], self.verdict(reply) == CAPACITY, (scene, n, reply))

    def test_parameter_evaluation_allocation_failure_is_unsupported_capacity(self):
        # 第 6 行（parameters end）由 kernel 回報 MEMORY；第 7 行由重驗的求值配置回報。
        for line, count in ((6, 1), (7, 88)):
            with self.subTest(line=line):
                refusals = self.sweep('any', 'parameters', line)
                named = self.assert_capacity('parameters', refusals, lambda error: error.endswith(MEMORY))
                self.assertEqual(['line %d: %s' % (line, MEMORY)] * count, named)

    def test_geometric_refusals_stay_invalid(self):
        for scene in ('invalid-placement', 'invalid-surface-rect', 'invalid-surface-outline', 'echo', 'trial-then-echo'):
            with self.subTest(scene=scene):
                (reply,), _, unchanged = self.load('any', -1, scene)
                self.assertIs(False, reply['ok'])
                self.assertEqual(INVALID, self.verdict(reply), reply)
                self.assertTrue(unchanged)
                self.assertIn('CAPACITY' if 'echo' in scene else 'I10：主網格 1 的來源或主支方向不合法', reply['error'])

    def test_fault_inside_a_muted_trial_run_does_not_relabel_the_geometric_refusal(self):
        # 試跑中的配置失敗被吞掉、整批不靜音重跑；重跑得到的拒絕與沒注入時逐字相同，就仍是幾何 INVALID。
        (control,), _, _ = self.load('any', -1, 'trial-then-echo')
        same = 0
        for n in (0, 19, 38, 57, 76):
            with self.subTest(n=n):
                (reply,), fired, unchanged = self.load('any', n, 'trial-then-echo', 4)
                self.assertTrue(fired and unchanged)
                if reply['error'] == control['error']:
                    same += 1
                    self.assertEqual(INVALID, self.verdict(reply), reply)
        self.assertEqual(5, same)

    def test_world_sized_fault_inside_a_muted_trial_run_does_not_relabel_the_geometric_refusal(self):
        # 反向控制：boundary-pair 重驗的暫存在試跑裡配置失敗，之後第 12 行才是真正的幾何拒絕。
        (control,), _, _ = self.load('any', -1, 'pair-trial-then-echo')
        self.assertEqual(INVALID, self.verdict(control), control)
        refusals = self.sweep('world', 'pair-trial-then-echo')
        self.assertEqual(['line 9: CAPACITY: boundary-pair scratch unavailable'],
                         self.assert_capacity('pair-trial-then-echo', refusals, lambda error: error != control['error']))
        same = [reply for _, reply in refusals if reply['error'] == control['error']]
        self.assertEqual(5, len(same))
        for reply in same:
            self.assertEqual(INVALID, self.verdict(reply), reply)

    def test_scene_import_candidate_allocation_failure_is_unsupported_capacity(self):
        refusals = self.sweep('preview', 'placement')
        self.assertEqual(['line 0: CAPACITY: Cannot allocate scene import candidate'], [reply['error'] for _, reply in refusals])
        self.assert_capacity('placement', refusals, lambda error: True)

    def test_capacity_cause_is_classified_by_the_check_not_by_the_reply_text(self):
        # D24（公理層.md 求值狀態「由檢查推出」）與 I33（資源不足是 UNSUPPORTED／CAPACITY，不誤報 INVALID）：
        # 柱宣告後的重驗在 boundary-pair 暫存配置失敗，回報沿用固定的柱宣告訊息，文字不帶診斷碼。
        # 分類要跟著配置失敗這個檢查走，不能因為訊息字串沒有 CAPACITY 就降回幾何 INVALID
        # （決策佇列 2026-12-10 第 15 項：拿掉條文推不出的文字交集守門）。
        (control,), fired, _ = self.load('world', -1, 'pair-column', 10)
        self.assertFalse(fired)
        self.assertIs(True, control['ok'], control)
        refusals = self.sweep('world', 'pair-column', 10)
        self.assertEqual(1, len(refusals), refusals)
        for n, reply in refusals:
            self.assertNotIn('CAPACITY', reply['error'], 'precondition: this case covers a reply text without the code')
            self.assertEqual(CAPACITY, self.verdict(reply), 'I33_CAPACITY_CLASS_NOT_FROM_TEXT: %r' % ((n, reply),))

    def test_capacity_refusal_does_not_leak_into_the_next_load(self):
        (first, second), fired, _ = self.load('world', 3, 'placement', then='echo')
        self.assertTrue(fired)
        self.assertEqual(CAPACITY, self.verdict(first), first)
        self.assertIn('CAPACITY', second['error'])
        self.assertEqual(INVALID, self.verdict(second), second)


if __name__ == '__main__':
    unittest.main(verbosity=2)
