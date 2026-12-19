"""Actual saved ceiling -> Q38 verified face -> fresh D3/D4 -> D41/R40.

The source scene is deliberately at z=9600; its saved space ceiling is z=2800.
Every geometry value comes from the existing native package verifier. The JS
product module serializes that selected value and never matches model ids to
World ids. These are local native checks, not Chromium acceptance.
"""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "geometry-web"))
from tests import binaries
from tests._bridge import BridgeSession, find_bridge
import space_modeling
from section_profile_transport import saved_hosts


class PF5SpaceFaceNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()
        info = binaries.inspect_one(binaries.BY_NAME["model-base"], path=os.environ.get("GEOMETRY_MODEL_BASE"))
        if info.state != "fresh":
            raise RuntimeError("PF5_SPACE_MODEL_BASE_NOT_FRESH: " + info.reason)
        cls.base = str(info.path)
        if not (ROOT / "geometry-web/panel-fill-space-face.js").is_file():
            raise unittest.SkipTest("T lacks the source-copy product; the real renderer has its separate named red")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pf5-space-face-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.bridge = BridgeSession(self.binary, cwd=self.directory)
        self.addCleanup(self.bridge.stop)
        self.command("reset")

    def command(self, command):
        reply = self.bridge.command(command)
        self.assertIs(reply.get("ok"), True, "PF5_SPACE_NATIVE_COMMAND: " + command + " " + json.dumps(reply))
        return reply

    def model(self, ceiling="boundary"):
        scene = ("boundary 1 outline 0,0 120,0 120,100 0,100 hole 20,20 20,40 40,40 40,20\n"
                 "placement 1 on boundary 1 origin 17 -23 9600 u +x v +y\n")
        path = self.directory / "source.scene"
        path.write_text(scene, encoding="utf-8")
        self.command("loadfile " + str(path))
        inputs = {"mode": "plan", "base_scene": scene, "placement_id": 1, "obstacles": [],
                  "settings": {"bottom": -200, "height": 3000, "edges": [0, 1, 2, 3],
                               "floor": "boundary", "ceiling": ceiling, "holes": "through", "wall_thickness": None}}
        result = space_modeling.preview(inputs, base_executable=self.base)
        record = {"id": "opaque-saved-model", "name": "真實頂面與貫通孔", "source": {"boundary_id": 1},
                  "input": inputs, "result": result}
        face = next(face for face in result["summary"]["generated_faces"] if face["label"] == "頂面")
        return record, face["placement_id"], saved_hosts(result["space"])

    def product(self, record, placement, reply, allocation):
        script = "const fs=require('fs'),p=require('./geometry-web/panel-fill-space-face.js');const d=JSON.parse(fs.readFileSync(0,'utf8'));try{const source=p.select(d.record,d.placement,d.reply);process.stdout.write(JSON.stringify({source,...p.surfaceCommand(source,d.allocation)}));}catch(e){process.stdout.write(JSON.stringify({error:e.message}));process.exitCode=1;}"
        result = subprocess.run(["node", "-e", script], input=json.dumps({"record": record, "placement": placement,
                                "reply": reply, "allocation": allocation}), text=True, capture_output=True,
                                cwd=ROOT, timeout=10, check=False)
        return result.returncode, json.loads(result.stdout)

    def preview(self, operations, kind="panel-fill"):
        revision = self.command("panel-fill-read")["revision"]
        path = self.directory / (kind + ".json")
        path.write_text(json.dumps({"schema": kind + "-transaction/1", "expectedRevision": revision,
                                   "operations": operations}), encoding="utf-8")
        preview = self.command(kind + "-preview " + str(path))["preview"]
        self.assertIs(preview["valid"], True, "PF5_SPACE_NATIVE_PREVIEW_VALID: " + json.dumps(preview))
        return preview

    def test_actual_saved_ceiling_copy_preserves_all_loops_exact_frame_history_and_finish_fill(self):
        record, placement, hosts = self.model()
        saved = copy.deepcopy(record)
        before = self.command("dump")["text"]
        status, plan = self.product(record, placement, hosts, self.command("newid 1"))
        self.assertEqual(status, 0, "PF5_SPACE_NATIVE_SOURCE_COPY_REQUIRED")
        self.assertNotEqual(plan["id"], 1, "PF5_SPACE_INDEPENDENT_BOUNDARY_ID")
        self.assertEqual(plan["source"]["frame"], {"origin": [0, 0, 2800], "U": "+X", "V": "+Y", "N": "+Z"}, "PF5_SPACE_NATIVE_CEILING_FRAME")
        self.assertEqual(plan["source"]["region"]["outline"], [[17, -23], [137, -23], [137, 77], [17, 77]], "PF5_SPACE_NATIVE_CEILING_OUTLINE")
        self.assertEqual(plan["source"]["region"]["holes"], [[[37, -3], [37, 17], [57, 17], [57, -3]]], "PF5_SPACE_NATIVE_CEILING_HOLE")
        self.assertEqual(before, self.command("dump")["text"], "PF5_SPACE_NATIVE_SELECTION_ZERO_WRITE")
        self.command("line history-begin")
        self.command("line " + plan["command"])
        self.command("line history-end")
        copied = self.command("dump")["text"]
        self.command("line undo")
        self.assertEqual(before, self.command("dump")["text"], "PF5_SPACE_NATIVE_COPY_SINGLE_HISTORY")
        self.command("line redo")
        self.assertEqual(copied, self.command("dump")["text"], "PF5_SPACE_NATIVE_COPY_REDO_EXACT")
        loops = self.command("boundary " + str(plan["id"]))["loops"]
        self.assertEqual([loop["verts"] for loop in loops], [plan["source"]["region"]["outline"], *plan["source"]["region"]["holes"]], "PF5_SPACE_NATIVE_COPY_ALL_LOOPS")
        source = self.preview([
            {"op": "publish-material", "value": {"id": "explicit-top-board", "version": 1, "name": "頂面材料", "kind": "panel", "width": 1000, "length": 1000, "thickness": "9"}},
            {"op": "put-parameter", "value": {"id": 90, "name": "頂面門檻", "fields": [{"id": 1, "name": "X", "type": "dimension", "input": "1"}]}}
        ], "engineering")
        self.command("engineering-confirm " + str(source["token"]))
        operations = [
            {"op": "put-finish-surface", "value": {"id": 1, "name": "已選真頂面", "boundaryId": plan["id"], "frame": plan["source"]["frame"], "structureSide": -1, "obstacles": []}},
            {"op": "put-panel-fill", "value": {"id": 1, "finishSurfaceId": 1, "panel": {"id": "explicit-top-board", "version": 1}, "lengthAlong": "v", "origin": [0, 0], "gap": 0, "pattern": "straight", "threshold": {"parameterId": 90, "fieldId": 1}}},
            {"op": "put-derived-placement", "value": {"id": 1001, "fillId": 1, "h": 30}}
        ]
        source_only = self.command("dump")["text"]
        candidate = self.preview(operations)
        self.assertEqual(source_only, self.command("dump")["text"], "PF5_SPACE_NATIVE_FILL_PREVIEW_ZERO_WRITE")
        self.command("panel-fill-cancel " + str(candidate["token"]))
        self.assertEqual(source_only, self.command("dump")["text"], "PF5_SPACE_NATIVE_CANCEL_RETAINS_EXPLICIT_COPY")
        candidate = self.preview(operations)
        self.command("panel-fill-confirm " + str(candidate["token"]))
        reply = self.command("panel-fill-read")
        finish = reply["state"]["finishSurfaces"][0]
        self.assertEqual(finish["boundaryId"], plan["id"], "PF5_SPACE_FINISH_USES_EXPLICIT_COPY")
        self.assertEqual(finish["frame"], plan["source"]["frame"], "PF5_SPACE_FINISH_EXACT_NATIVE_FRAME")
        wire_frame = {**plan["source"]["frame"], "origin": [str(value) for value in plan["source"]["frame"]["origin"]]}
        self.assertEqual(reply["uiContract"]["state"]["finishSurfaces"][0]["frame"], wire_frame,
                         "PF5_SPACE_FINISH_EXACT_DECIMAL_WIRE_FRAME")
        self.assertEqual(reply["spatial"]["finishes"][0]["panel"]["area"], "11600", "PF5_SPACE_FILL_RETAINS_HOLE_AREA")
        self.assertEqual(record, saved, "PF5_SPACE_SAVED_MODEL_NOT_REBOUND_OR_MODIFIED")

    def test_native_calculation_cap_is_not_an_enterable_finish_source(self):
        record, placement, hosts = self.model("calculation-cap")
        self.assertFalse(any(host["placementId"] == placement for host in hosts["hosts"]), "PF5_SPACE_NATIVE_CAP_NOT_EXPOSED")
        before = self.command("dump")["text"]
        status, rejected = self.product(record, placement, hosts, self.command("newid 1"))
        self.assertEqual(status, 1, "PF5_SPACE_CAP_ENTRY_REJECTED")
        self.assertIn("計算封口", rejected["error"])
        self.assertEqual(before, self.command("dump")["text"], "PF5_SPACE_CAP_ZERO_WRITE")


if __name__ == "__main__":
    unittest.main()
