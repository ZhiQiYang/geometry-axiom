"""B18-8 R18: genuine I24 refusal -> shipping dialog -> return -> recovery.

The native binary must be fresh. Node supplies finite DOM boundaries only; this
does not claim browser focus/layout or native struct-memory equality. Scene and
public state bytes, revision and every observable undo/redo entry are compared.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from tests import _bridge
from tests.test_refusal_diagnostics import BoundedBridge, canonical_history, snapshot
from tests.test_grid_system_contract import system

ROOT = Path(__file__).resolve().parents[1]
U = "repeat 0 2000 stagger 400"
V = "repeat 0 1830 stagger 300"
PLAIN = "repeat 0 1830"


class StaggerRefusalPresentation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        executable = (os.environ.get(_bridge.ENV_PRIMARY) or os.environ.get(_bridge.ENV_LEGACY)
                      or str(_bridge.binaries.BY_NAME["bridge"].path))
        cls.bridge = _bridge.binaries.require_fresh("bridge", executable)
        cls.node = shutil.which("node")
        if not cls.node:
            raise AssertionError("B188_R18_NODE_REQUIRED")

    def exercise(self, legacy):
        tag = "B188_R18_NATIVE_LEGACY" if legacy else "B188_R18_NATIVE_NEW"
        control, native = BoundedBridge(self.bridge), BoundedBridge(self.bridge)
        self.addCleanup(control.stop)
        self.addCleanup(native.stop)
        for session in (control, native):
            self.assertTrue(session.command("reset")["ok"])
            self.assertTrue(session.command("identity-epoch " + "81" * 16)["ok"])
            if legacy:
                fixture = ROOT / "tests/fixtures/legacy-two-axis-stagger-direct.scene"
                self.assertTrue(session.command("loadfile " + str(fixture))["ok"])
                self.assertEqual(fixture.read_bytes(), snapshot(session)["scene_bytes"], tag + "_LEGACY_BYTES")
            session.commit("spec b188_history 901")
            session.commit("spec b188_history 902")
            session.commit("undo")
        before = snapshot(native)
        self.assertEqual(snapshot(control), before, tag + "_CONTROL")
        u = "repeat 0 2000 stagger 500" if legacy else U
        command = system(0, "G", u, V)
        reply = native.command("line preview " + command)
        self.assertTrue(reply["ok"], (tag, reply))
        self.assertFalse(reply["preview"]["valid"], (tag, reply))
        raw = "\n".join(row.get("actual", "") for row in reply["preview"]["violations"])
        expected = ("I24: 網格系統 0 提交前後都是兩軸錯開，但 u 軸相位差由 400 改成 500。要改請先在同一筆編輯裡移除一軸，再改剩下那軸（D10b）"
                    if legacy else "I24: 網格系統 0 的 u、v 兩軸都設了相位差。同一份網格只能有一軸錯開（D10b）；請只保留一軸的 stagger")
        self.assertEqual("line 4: " + expected, raw, tag + "_NATIVE_RAW")
        self.assertEqual(before, snapshot(native), tag + "_ZERO_WRITE")
        self.assertFalse(native.command("line confirm " + str(reply["preview"]["token"]))["ok"], tag + "_NO_CONFIRM")
        self.assertEqual(before, snapshot(native), tag + "_NO_CONFIRM_WRITE")
        self.assertTrue(native.command("line cancel-preview")["ok"], tag + "_CANCEL")
        self.assertEqual(before, snapshot(native), tag + "_CANCEL_ZERO_WRITE")
        self.assertEqual(canonical_history(control), canonical_history(native), tag + "_FULL_PUBLIC_HISTORY")
        recovery_before = snapshot(native)
        recovery = native.command("line preview " + system(0, "G", u, PLAIN))
        self.assertTrue(recovery["ok"] and recovery["preview"]["valid"], (tag + "_RECOVERY", recovery))
        self.assertEqual(recovery_before, snapshot(native), tag + "_RECOVERY_PREVIEW_ZERO_WRITE")
        rendered = subprocess.run([self.node, str(ROOT / "tests/helpers/z4_refusal_render.js")],
            input=json.dumps({"reply": reply, "recovery": recovery}, ensure_ascii=False),
            text=True, encoding="utf-8", capture_output=True, timeout=15, check=False)
        self.assertEqual(0, rendered.returncode, tag + "_RENDER_EXECUTION\n" + rendered.stderr)
        shown = json.loads(rendered.stdout)
        self.assertTrue(shown["replyUnchanged"] and shown["confirmDisabled"])
        self.assertEqual("返回修改", shown["cancelText"])
        self.assertEqual([{"action": "cancel", "token": reply["preview"]["token"]}], shown["calls"])
        self.assertFalse(shown["cancelResult"]["ok"])
        self.assertEqual([{"action": "confirm", "token": recovery["preview"]["token"]}], shown["recoveryCalls"])
        self.assertTrue(shown["recoveryResult"]["ok"] and shown["recoveryDialogRemoved"])
        self.assertTrue(native.command("line confirm " + str(recovery["preview"]["token"]))["ok"], tag + "_RECOVERY_COMMIT")
        self.assertNotEqual(recovery_before["scene_bytes"], snapshot(native)["scene_bytes"], tag + "_POSITIVE_WRITE_CONTROL")
        directory = os.environ.get("GEOMETRY_B188_EVIDENCE_DIR")
        if directory:
            path = Path(directory)
            path.mkdir(parents=True, exist_ok=True)
            (path / (tag + ".json")).write_text(json.dumps({"command": command, "reply": reply,
                "recovery": recovery, "shown": shown}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.assertRegex(shown["primary"], r"^位置：網格系統 0／[^\n]+\n原因：[^\n]+\n修改：[^\n]+$", tag + "_HUMAN_MESSAGE")
        self.assertNotIn("all world invariants pass", shown["primary"], tag + "_RAW_SECONDARY")
        self.assertIn(raw, shown["allText"], tag + "_RAW_RETAINED")

    def test_B188_R18_NATIVE_NEW(self):
        self.exercise(False)

    def test_B188_R18_NATIVE_LEGACY(self):
        self.exercise(True)


if __name__ == "__main__":
    unittest.main()
