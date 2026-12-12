"""A4 / #509 V1-H：World 的邊界面與承載面容量依整屋案例，超限明確拒絕（I33）。

目標值的依據（實際以公開 bridge 建出 tests/world_capacity_house.py 的整屋，見
tests/diagnostics/wcap_whole_house.py 的量測收據）：

* 三房兩廳＋廚房＋衛浴＋走道共 8 間。每間一個完整 3D 房殼（天花、地板、四面牆，
  同 App「快速六面盒」的六個 surface）＋天花 flat-ceiling/2 下角材（多一個派生宿主）
  ＋地板 R02 面材（再一個派生宿主）。
* 實測：邊界面 8×6 = 48；承載面 8×(6+1+1) = 64。64 剛好用滿，舊容量 16 在第三間房殼就被擋。
* 取值：承載面 64 剛好用滿、沒有餘裕，取大於 64 的最小 32 倍數 96。餘裕給整屋模板以外的
  變化（開口拆片、多牆、額外派生宿主）。不是「再蓋 4 間同型房」：那會先被別的容量擋住——
  完成面 FS_MAX 16 在 8 間已用滿、具名規格 64 已用 57、原生 space 上限 4。
* 邊界面實測只用 48，仍取同值 96：多出的 24 格約 24×7,128 B ≈ 171 KB（約 World 的 1.4%），
  代價可忽略；apply-proj 的 APPLYPROJ_MAX_PARTS 取兩者最大值，同值較單純。
  （surface 同時占兩個 id 空間是 id 號碼的事，不是數量理由。）

I37 寫死的網格系統 16／綁定 32 與 I10 的主格＋子格 16 組不在本片範圍，未改。
"""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'geometry-web'))
import test_framing_template as framing  # noqa: E402
import world_capacity_house as house  # noqa: E402

LIMIT = 96
HOUSE_BOUNDARIES, HOUSE_PLACEMENTS = 48, 64


def small_surface(identifier, z=9000):
    return (f'surface {identifier} origin {identifier * 2000} 0 {z} u +x v +y '
            f'outline 0,0 1000,0 1000,1000 0,1000')


class WorldCapacityNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ.get('GEOMETRY_TEST_BRIDGE')
        if not cls.executable:
            raise unittest.SkipTest('GEOMETRY_TEST_BRIDGE required for actual native execution')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='world-capacity-')
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.session = framing.Session(self.executable)
        self.addCleanup(self.session.stop)
        self.builder = house.HouseBuilder(self.session, self.directory, framing.POLICY_A)
        self.builder.ok('reset')

    def cmd(self, text):
        return self.session.command(text)

    def ok(self, text, marker='SETUP'):
        reply = self.cmd(text)
        self.assertTrue(reply.get('ok'), marker + ': ' + text[:80] + ': ' + json.dumps(reply, ensure_ascii=False))
        return reply

    def snapshot(self):
        return self.ok('dump')['text'], self.ok('engineering-read')['revision'], self.ok('newid')

    def cold(self, text):
        path = self.directory / 'cold.scene'
        path.write_text(text, encoding='utf-8')
        other = framing.Session(self.executable)
        try:
            reply = other.command('loadfile ' + str(path))
            dump = other.command('dump').get('text') if reply.get('ok') else None
        finally:
            other.stop()
        return reply, dump

    def fill_surfaces(self, count, marker):
        for identifier in range(1, count + 1):
            reply = self.cmd('line ' + small_surface(identifier))
            self.assertTrue(reply.get('ok'), f'{marker}_{identifier}: ' + json.dumps(reply, ensure_ascii=False))

    def undo_depth(self, limit=40):
        """實際可 undo 的步數：一路 undo 到沒有可復原，再 redo 回原狀（dump 逐字相同）。"""
        text = self.ok('dump')['text']
        steps = 0
        while steps < limit and self.cmd('line undo').get('ok'):
            steps += 1
        for _ in range(steps):
            self.ok('line redo', 'WC_HISTORY_PROBE_REDO')
        self.assertEqual(text, self.ok('dump')['text'], 'WC_HISTORY_PROBE_RESTORES')
        return steps

    def assert_capacity_refusal(self, reply, kind, marker):
        self.assertFalse(reply.get('ok'), marker + '_REFUSED')
        self.assertEqual('CAPACITY', reply.get('code'), marker + '_CODE: ' + json.dumps(reply, ensure_ascii=False))
        message = reply.get('error', '')
        for fragment in (kind, f'目前 {LIMIT}', f'上限 {LIMIT}', '本次需要新增 1', '刪除', '拆分專案'):
            self.assertIn(fragment, message, marker + '_CHINESE_DIAGNOSTIC: ' + message)

    def test_WC_whole_house_eight_rooms_shells_ceilings_and_floors(self):
        """整屋 8 間：房殼＋天花下角材＋地板面材全部成功，計數等於量測值，可復原、冷開不變。"""
        self.builder.seed_sources()
        for index, room in enumerate(house.ROOMS, 1):
            try:
                self.builder.build(rooms=(room,))
            except AssertionError as error:
                self.fail(f'WC_HOUSE_ROOM_{index}_{room[0]}: {error}')
        try:
            totals = self.builder.finish_floors()
        except AssertionError as error:
            self.fail(f'WC_HOUSE_FLOORS: {error}')
        self.assertEqual((HOUSE_BOUNDARIES, HOUSE_PLACEMENTS, 16),
                         (totals['boundaries'], totals['placements'], totals['derived_placements']),
                         'WC_HOUSE_MEASURED_COUNTS')
        self.assertEqual(8, totals['grids'])
        self.assertEqual(sum(step['members'] for step in self.builder.rooms), totals['timbers'],
                         'WC_HOUSE_EVERY_MEMBER_RETAINED')
        after = self.ok('dump')['text']
        self.ok('line undo')
        self.assertEqual(HOUSE_PLACEMENTS - 1, house.counts(self.ok('dump')['text'])['placements'],
                         'WC_HOUSE_ONE_FLOOR_ONE_HISTORY')
        self.ok('line redo')
        self.assertEqual(after, self.ok('dump')['text'], 'WC_HOUSE_REDO_EXACT')
        reply, dump = self.cold(after)
        self.assertTrue(reply.get('ok'), 'WC_HOUSE_COLD_LOAD: ' + json.dumps(reply, ensure_ascii=False))
        self.assertEqual(after, dump, 'WC_HOUSE_COLD_LOAD_EXACT')
        # Fill the rest of both id spaces in the same house World, then one more.
        spare = LIMIT - HOUSE_PLACEMENTS
        for _ in range(spare):
            identifier = self.ok('newid')['surfaces'][0]
            self.ok('line ' + small_surface(identifier, z=20000), 'WC_HOUSE_FILL_SURFACE')
        for identifier in range(1, LIMIT - HOUSE_BOUNDARIES - spare + 1):
            boundary = self.ok('newid')['boundary']
            self.ok(f'line boundary {boundary} outline 0,0 10,0 10,10 0,10', 'WC_HOUSE_FILL_BOUNDARY')
        totals = house.counts(self.ok('dump')['text'])
        self.assertEqual((LIMIT, LIMIT), (totals['boundaries'], totals['placements']), 'WC_HOUSE_FULL')
        before = self.snapshot()
        extra = self.ok('newid')['surfaces'][0]
        reply = self.cmd('line ' + small_surface(extra, z=30000))
        self.assert_capacity_refusal(reply, '邊界面', 'WC_HOUSE_PLUS_ONE')
        self.assertNotIn('preview', reply, 'WC_HOUSE_PLUS_ONE_IS_NOT_AN_IMPACT_PREVIEW')
        self.assertEqual(before, self.snapshot(), 'WC_HOUSE_PLUS_ONE_ZERO_WRITE')

    def test_WC_three_four_to_limit_then_limit_plus_one_refused(self):
        """三面、四面…到上限都成功；上限＋1 的 surface／boundary／placement 明確拒絕且零寫入。"""
        for identifier in range(1, LIMIT + 1):
            reply = self.cmd('line ' + small_surface(identifier))
            self.assertTrue(reply.get('ok'), f'WC_SURFACE_{identifier}_ACCEPTED: ' + json.dumps(reply, ensure_ascii=False))
        full_text = self.ok('dump')['text']
        totals = house.counts(full_text)
        self.assertEqual((LIMIT, LIMIT), (totals['boundaries'], totals['placements']), 'WC_FULL_COUNTS')
        # 歷史疊從已知深度開始：reset 清空歷史，載入滿額檔是唯一一步。
        # 失敗回覆的 history_changed 一律是 false（web_bridge.c cmd_line），不能拿來證明沒留歷史。
        path = self.directory / 'full-history.scene'
        path.write_text(full_text, encoding='utf-8')
        self.ok('reset')
        self.ok('loadfile ' + str(path), 'WC_FULL_RELOAD')
        self.assertEqual(full_text, self.ok('dump')['text'], 'WC_FULL_RELOAD_EXACT')
        depth = self.undo_depth()
        self.assertEqual(1, depth, 'WC_FULL_HISTORY_DEPTH')
        before = self.snapshot()
        for text, kind, marker in (
                (small_surface(LIMIT + 1), '邊界面', 'WC_SURFACE_PLUS_ONE'),
                (f'boundary {LIMIT + 1} outline 0,0 10,0 10,10 0,10', '邊界面', 'WC_BOUNDARY_PLUS_ONE'),
                (f'placement {LIMIT + 1} on boundary 1 origin 0 0 0 u +x v +y', '承載面', 'WC_PLACEMENT_PLUS_ONE')):
            reply = self.cmd('line ' + text)
            self.assert_capacity_refusal(reply, kind, marker)
            self.assertEqual(before, self.snapshot(), marker + '_ZERO_WRITE')
            self.assertEqual(depth, self.undo_depth(), marker + '_NO_HISTORY')
            before = self.snapshot()  # undo/redo 探測會推進 revision
        malformed = self.cmd('line surface not-an-id')
        self.assertFalse(malformed.get('ok'))
        self.assertNotIn('code', malformed, 'WC_CAPACITY_CODE_NOT_STICKY')
        replaced = self.ok(f'line surface {LIMIT} origin 0 0 9000 u +x v +y outline 0,0 500,0 500,500 0,500',
                           'WC_FULL_REPLACE_EXISTING')
        self.assertNotIn('code', replaced)
        self.assertEqual((LIMIT, LIMIT), tuple(house.counts(self.ok('dump')['text'])[k]
                                               for k in ('boundaries', 'placements')), 'WC_REPLACE_NOT_APPEND')
        self.ok('line undo')
        self.assertEqual(before[0], self.ok('dump')['text'], 'WC_REPLACE_ONE_HISTORY')
        reply, dump = self.cold(before[0])
        self.assertTrue(reply.get('ok'), 'WC_FULL_COLD_LOAD: ' + json.dumps(reply, ensure_ascii=False))
        self.assertEqual(before[0], dump, 'WC_FULL_COLD_LOAD_EXACT')

    def test_WC_placements_full_only_refuses_surface_with_and_without_outline(self):
        """只有承載面滿（邊界面 0）：帶 outline 與無輪廓 rect 的 surface 都回承載面 CAPACITY，零寫入、不留歷史。"""
        for _ in range(LIMIT):
            identifier = self.ok('newid')['placement']
            self.ok(f'line placement {identifier} origin 0 0 {identifier * 10} u +x v +y rect 0 0 10 10',
                    'WC_PLACEMENT_ONLY_FILL')
        totals = house.counts(self.ok('dump')['text'])
        self.assertEqual((0, LIMIT), (totals['boundaries'], totals['placements']), 'WC_PLACEMENTS_ONLY_FULL')
        identifier = self.ok('newid')['surfaces'][0]
        path = self.directory / 'placements-full.scene'
        path.write_text(self.ok('dump')['text'], encoding='utf-8')
        self.ok('reset')
        self.ok('loadfile ' + str(path), 'WC_PLACEMENTS_ONLY_RELOAD')
        depth = self.undo_depth()
        before = self.snapshot()
        for text, marker in (
                (small_surface(identifier), 'WC_OUTLINE_SURFACE_PLACEMENTS_FULL'),
                (f'surface {identifier} origin 0 0 9000 u +x v +y rect 0 0 10 10', 'WC_RECT_SURFACE_PLACEMENTS_FULL')):
            reply = self.cmd('line ' + text)
            self.assert_capacity_refusal(reply, '承載面', marker)
            self.assertNotIn('preview', reply, marker + '_IS_NOT_AN_IMPACT_PREVIEW')
            self.assertEqual(before, self.snapshot(), marker + '_ZERO_WRITE')
            self.assertEqual(depth, self.undo_depth(), marker + '_NO_HISTORY')
            before = self.snapshot()

    def test_WC_capacity_refusal_does_not_mask_next_impact_preview(self):
        """容量拒絕旗標每行重設：拒絕之後，一般失敗的引用編輯仍走 I8a 影響預覽，不被當成容量拒絕。"""
        self.ok('default')
        dump = self.ok('dump')['text']
        self.assertTrue(any(line.startswith('place ') for line in dump.splitlines()), 'WC_DEFAULT_HAS_PLACED_TIMBER')
        for _ in range(LIMIT - house.counts(dump)['boundaries']):
            boundary = self.ok('newid')['boundary']
            self.ok(f'line boundary {boundary} outline 0,0 10,0 10,10 0,10', 'WC_DEFAULT_FILL_BOUNDARY')
        extra = self.ok('newid')['boundary']
        refused = self.cmd(f'line boundary {extra} outline 0,0 10,0 10,10 0,10')
        self.assert_capacity_refusal(refused, '邊界面', 'WC_DEFAULT_PLUS_ONE')
        self.assertNotIn('preview', refused, 'WC_DEFAULT_PLUS_ONE_IS_NOT_AN_IMPACT_PREVIEW')
        # 邊界面 1 承載已放置的角材；把它改成共線（面積為零）的退化輪廓是一般失敗，必須先看影響預覽。
        degenerate = self.cmd('line boundary 1 outline 0,0 10,0 20,0 30,0')
        self.assertFalse(degenerate.get('ok'), 'WC_DEGENERATE_REFUSED')
        self.assertNotIn('code', degenerate, 'WC_CAPACITY_FLAG_RESET_CODE: ' + json.dumps(degenerate, ensure_ascii=False)[:400])
        self.assertIn('preview', degenerate,
                      'WC_CAPACITY_FLAG_RESET_IMPACT_PREVIEW: ' + json.dumps(degenerate, ensure_ascii=False)[:400])
        self.assertIn('I8a', degenerate.get('error', ''), 'WC_CAPACITY_FLAG_RESET_I8A')

    def test_WC_load_prepare_and_loadfile_full_and_overflow(self):
        """完整載入候選：上限可載；上限＋1 回 CAPACITY／UNSUPPORTED，不留候選、World 不變。"""
        before = self.snapshot()
        full = ''.join(small_surface(i) + '\n' for i in range(1, LIMIT + 1))
        path = self.directory / 'full.scene'
        path.write_text(full, encoding='utf-8')
        prepared = self.cmd('load-prepare ' + str(path))
        self.assertTrue(prepared.get('ok'), 'WC_IMPORT_FULL: ' + json.dumps(prepared, ensure_ascii=False)[:400])
        self.assertTrue(self.ok('load-cancel ' + str(prepared['token']))['cancelled'])
        self.assertEqual(before, self.snapshot(), 'WC_IMPORT_CANCEL_ZERO')
        path.write_text(full + small_surface(LIMIT + 1) + '\n', encoding='utf-8')
        rejected = self.cmd('load-prepare ' + str(path))
        self.assertEqual(('CAPACITY', 'UNSUPPORTED'), (rejected.get('code'), rejected.get('status')),
                         'WC_IMPORT_OVERFLOW_CLASSIFIED: ' + json.dumps(rejected, ensure_ascii=False)[:400])
        self.assertIn('邊界面', rejected.get('error', ''), 'WC_IMPORT_OVERFLOW_NAMES_KIND')
        self.assertNotIn('final_scene', rejected)
        self.assertEqual(before, self.snapshot(), 'WC_IMPORT_OVERFLOW_ZERO')
        loaded = self.cmd('loadfile ' + str(path))
        self.assertEqual(('CAPACITY', 'UNSUPPORTED'), (loaded.get('code'), loaded.get('status')),
                         'WC_LOADFILE_OVERFLOW_CLASSIFIED: ' + json.dumps(loaded, ensure_ascii=False)[:400])
        self.assertEqual(before, self.snapshot(), 'WC_LOADFILE_OVERFLOW_ZERO')

    def test_WC_old_sixteen_surface_project_is_not_rewritten(self):
        """舊容量內的舊專案（16 面＋放置）開啟後逐字不變。"""
        # The exact canonical bytes an old (16/16) build saves for this project.
        text = ''.join(f'boundary {i} outline 0,0 1000,0 1000,1000 0,1000\n' for i in range(1, 16))
        text += ''.join(f'placement {i} on boundary {i} origin {i * 2000} 0 9000 u +x v +y\n' for i in range(1, 16))
        text += 'placement 16 on boundary 15 origin 0 0 6000 u +x v +y\n'
        reply, dump = self.cold(text)
        self.assertTrue(reply.get('ok'), 'WC_OLD_PROJECT_LOADS: ' + json.dumps(reply, ensure_ascii=False))
        self.assertEqual(text, dump, 'WC_OLD_PROJECT_BYTES_UNCHANGED')
        totals = house.counts(dump)
        self.assertEqual((15, 16), (totals['boundaries'], totals['placements']), 'WC_OLD_PROJECT_COUNTS')

    def test_WC_framing_with_full_placements_is_capacity_not_invalid(self):
        """承載面滿時下角材預覽是容量不足（I33 UNSUPPORTED／CAPACITY），不是幾何 INVALID。"""
        self.builder.seed_sources()
        self.ok('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301')
        for identifier in range(2, LIMIT + 1):
            self.ok('line ' + small_surface(identifier), 'WC_FRAMING_FILL')
        before = self.snapshot()
        rejected = self.builder.frame_preview(1)
        self.assertFalse(rejected.get('ok'), 'WC_FRAMING_FULL_REFUSED')
        self.assertEqual(('CAPACITY', 'UNSUPPORTED'), (rejected.get('code'), rejected.get('status')),
                         'WC_FRAMING_FULL_IS_CAPACITY: ' + json.dumps(rejected, ensure_ascii=False))
        message = rejected.get('error', '')
        for fragment in ('面 #1', '承載面', f'目前 {LIMIT}', '本次新增 1', f'上限 {LIMIT}', '刪除', '拆分專案'):
            self.assertIn(fragment, message, 'WC_FRAMING_FULL_CHINESE_DIAGNOSTIC: ' + message)
        self.assertNotIn('preview', rejected)
        self.assertEqual(before, self.snapshot(), 'WC_FRAMING_FULL_ZERO_WRITE')
        self.ok(f'line delete placement {LIMIT}')
        self.builder.frame(1)
        self.assertEqual(LIMIT, house.counts(self.ok('dump')['text'])['placements'], 'WC_FRAMING_AFTER_FREEING_ONE')

    def test_WC_canvas_positions_cover_full_boundaries_and_placements(self):
        """D12：滿額邊界面與承載面都能有畫布位置；接近滿額的刪除→擺位→復原不丟仍存在物件的位置。"""
        self.fill_surfaces(LIMIT, 'WC_CANVAS_SURFACE')
        targets = [(kind, i) for kind in ('boundary', 'placement') for i in range(1, LIMIT + 1)]
        for offset, (kind, identifier) in enumerate(targets[:-1], 1):
            reply = self.cmd(f'line canvas-pos {kind} {identifier} {offset} {-offset}')
            self.assertTrue(reply.get('ok'), f'WC_CANVAS_{kind}_{identifier}: ' + json.dumps(reply, ensure_ascii=False))
        self.ok('line delete placement 1')
        self.ok(f'line canvas-pos placement {LIMIT} 777 888', 'WC_CANVAS_LIVE')
        self.ok('line undo')
        positions = [line for line in self.ok('dump')['text'].splitlines() if line.startswith('canvas-pos ')]
        self.assertIn(f'canvas-pos placement 1 {LIMIT + 1} {-(LIMIT + 1)}', positions, 'WC_CANVAS_UNDO_RESTORES_DELETED')
        self.assertIn(f'canvas-pos placement {LIMIT} 777 888', positions, 'WC_CANVAS_UNDO_KEEPS_LIVE')
        self.assertEqual(2 * LIMIT, len(positions), 'WC_CANVAS_ALL_POSITIONS')


class WorldCapacitySpaceModeling(unittest.TestCase):
    """建空間預覽的承載面預算跟原生容量同值，第三面以後不再被 16 擋住。"""

    def module(self):
        import space_modeling
        return space_modeling

    def test_WC_space_preview_budget_follows_native_capacity(self):
        source = {}
        for name, path in (('regions', 'geometry-core/kernel/regions.h'),
                           ('placements', 'geometry-core/kernel/placements.h')):
            text = (ROOT / path).read_text(encoding='utf-8')
            source[name] = int(re.search(r'#define GEO_(?:REGION|PLACEMENT)_CAPACITY (\d+)', text).group(1))
        self.assertEqual({'regions': LIMIT, 'placements': LIMIT}, source, 'WC_NATIVE_CAPACITY_VALUES')
        self.assertEqual(LIMIT, self.module().MAX_FACES, 'WC_SPACE_BUDGET_EQUALS_NATIVE')

    def test_WC_space_preview_after_house_faces(self):
        model_base = os.environ.get('GEOMETRY_MODEL_BASE')
        if not model_base:
            self.skipTest('GEOMETRY_MODEL_BASE required for actual model-base execution')
        module = self.module()
        scene = 'surface 1 origin 0 0 0 u +x v +y outline 0,0 3740,0 3740,3301 0,3301\n'
        scene += ''.join(small_surface(i) + '\n' for i in range(2, 12))
        data = {'base_scene': scene, 'mode': 'plan', 'placement_id': 1, 'obstacles': [],
                'settings': {'bottom': 0, 'height': 2500, 'edges': [0, 1, 2, 3], 'floor': 'boundary',
                             'ceiling': 'boundary', 'holes': 'none', 'wall_thickness': None}}
        try:
            result = module.preview(data, base_executable=model_base)
        except module.ModelError as error:
            self.fail('WC_SPACE_PREVIEW_SEVENTEENTH_FACE: ' + str(error.diagnostic()))
        self.assertTrue(result.get('ok'), 'WC_SPACE_PREVIEW_OK')
        self.assertEqual(6, result['summary']['face_count'], 'WC_SPACE_ALL_SIX_FACES')
        declarations = module.Declarations({'base_scene': ''.join(small_surface(i) + '\n' for i in range(1, LIMIT + 1)),
                                            'specs': []})
        with self.assertRaises(module.ModelError) as raised:
            declarations.check_plan_capacity(1, 0, False)
        self.assertIn(f'邊界面需 {LIMIT + 1}/{LIMIT}', raised.exception.message, 'WC_SPACE_OVERFLOW_MESSAGE')


if __name__ == '__main__':
    unittest.main(verbosity=2)
