"""D12／I14／I33：畫布座標容量涵蓋全部可擺位類別，復原不得靜默丟掉仍存在物件的位置。

只用公開 bridge 指令建立合法 World；不改 World bytes、不寫死容量常數。
#509 V1 盤點的 213 目標反例（tests/diagnostics/v1_capacity_history.py）在這裡成為正式回歸：
D12 列出的 assembly-rule／assembly-binding 也是畫布位置的合法類別，容量必須把它們算進去，
否則「刪除→擺位→復原」會在 history_restore_world 合併位置時無聲截斷（違反 I33 不默默丟資料）。
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests._bridge import BridgeSession, find_bridge  # noqa: E402
from tests.test_assembly_rules import binding, rule  # noqa: E402

CARDS, RULES, BINDINGS, RC = 64, 32, 64, 32


def card(identifier):
    return {"op": "put-parameter", "value": {"id": identifier, "name": "卡" + str(identifier), "fields": [
        {"id": 1, "name": "寬", "type": "dimension", "input": "915"}]}}


def positions(text):
    return [line for line in text.splitlines() if line.startswith("canvas-pos ")]


class CanvasPositionCapacity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bridge = find_bridge()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="canvas-capacity-")
        self.addCleanup(self.temp.cleanup)
        self.session = BridgeSession(self.bridge, cwd=self.temp.name)
        self.addCleanup(self.session.stop)

    def ok(self, reply, label):
        self.assertIs(reply.get("ok"), True, "SETUP:" + label + ":" + json.dumps(reply, ensure_ascii=False))
        return reply

    def dump(self):
        return self.ok(self.session.command("dump"), "dump")["text"]

    def build_targets(self, beams):
        """64 參數卡、32 規則、64 綁定（同一筆正式交易）＋32 柱＋beams 樑，全部是 D12 類別。"""
        s = self.session
        self.ok(s.command("reset"), "reset")
        revision = self.ok(s.command("assembly-read"), "assembly-read")["revision"]
        operations = [card(i) for i in range(1, CARDS + 1)]
        operations += [{"op": "publish-rule", "value": rule(i)} for i in range(1, RULES + 1)]
        operations += [{"op": "create-binding", "value": binding(identifier=i)} for i in range(1, BINDINGS + 1)]
        request = Path(self.temp.name) / "targets.json"
        request.write_text(json.dumps({"schema": "assembly-transaction/1", "expectedRevision": revision,
                                       "operations": operations}, ensure_ascii=False), encoding="utf-8")
        pending = self.ok(s.command("assembly-preview " + str(request)), "assembly-preview")
        self.assertTrue(pending["preview"]["valid"], "SETUP:assembly-preview-invalid")
        self.ok(s.command("assembly-confirm " + str(pending["preview"]["token"])), "assembly-confirm")
        targets = [(kind, i) for kind, count in (("parameter", CARDS), ("assembly-rule", RULES),
                                                ("assembly-binding", BINDINGS)) for i in range(1, count + 1)]
        for i in range(1, RC + 1):
            self.ok(s.line(f"column {i} at {i * 1000} 0 size 100 100 z 0 3000"), "column")
            targets.append(("column", i))
        for i in range(1, beams + 1):
            self.ok(s.line(f"beam {i} along x from 0 to 100 at {i * 1000} width 100 depth 100 top 3000"), "beam")
            targets.append(("beam", i))
        return targets

    def test_every_d12_target_can_hold_a_position(self):
        """D12：assembly-rule／assembly-binding 是畫布位置類別；容量須涵蓋全部類別同時滿載的合法物件。"""
        targets = self.build_targets(beams=RC)
        for offset, (kind, identifier) in enumerate(targets, 1):
            reply = self.session.line(f"canvas-pos {kind} {identifier} {offset} {-offset}")
            self.assertIs(reply.get("ok"), True,
                          "CANVAS_CAPACITY_COVERS_D12_KINDS: target %d/%d %s %d refused: %s"
                          % (offset, len(targets), kind, identifier, json.dumps(reply, ensure_ascii=False)))
        self.assertEqual(len(positions(self.dump())), len(targets))

    def test_undo_keeps_live_position_after_delete_and_place(self):
        """#509 反例：212 位置時刪柱 1、給樑 21 新位置、復原；柱 1 回來，樑 21 的現行位置不得消失。"""
        targets = self.build_targets(beams=21)
        self.assertEqual(len(targets), 213)
        for offset, (kind, identifier) in enumerate(targets[:-1], 1):
            self.ok(self.session.line(f"canvas-pos {kind} {identifier} {offset} {-offset}"), "initial-position")
        before = self.dump()
        self.ok(self.session.line("delete column 1"), "delete-column")
        self.ok(self.session.line("canvas-pos beam 21 777 888"), "place-live-beam")
        current = self.dump()
        self.assertIn("canvas-pos beam 21 777 888", positions(current))
        undone = self.ok(self.session.line("undo"), "undo")
        self.assertTrue(undone.get("history_changed"))
        after = self.dump()
        self.assertTrue(any(line.startswith("column 1 ") for line in after.splitlines()), "SETUP:column-not-restored")
        # 復原後仍存在物件的位置聯集：快照的 212 個＋樑 21 的現行位置（I14 不進歷史）。
        column_offset = targets.index(("column", 1)) + 1
        self.assertIn(f"canvas-pos column 1 {column_offset} {-column_offset}", positions(after))
        self.assertIn("canvas-pos beam 21 777 888", positions(after),
                      "CANVAS_UNDO_PRESERVES_LIVE_POSITION: live beam 21 position silently dropped")
        self.assertEqual(len(positions(after)), len(positions(before)) + 1)
        redone = self.ok(self.session.line("redo"), "redo")
        self.assertTrue(redone.get("history_changed"))
        again = self.dump()
        self.assertFalse(any(line.startswith("column 1 ") for line in again.splitlines()))
        self.assertIn("canvas-pos beam 21 777 888", positions(again))


if __name__ == "__main__":
    unittest.main()
