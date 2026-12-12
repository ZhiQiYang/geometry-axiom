"""Actual saved ceiling -> D41a value take -> D3/D4/D41 -> R40 fill.

The source scene is deliberately at z=9600; its saved space ceiling is z=2800.
The server transport rebuilds the saved model (D63/I31, Q38) and reads the
selected boundary face; the JS product module checks that read, turns the
explicit choices into one request and accepts only the native candidate whose
frame is O_t=O_s-d*n. The created D41 then carries a real fill. These are local
native checks, not Chromium acceptance.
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
import space_finish_copy_transport as transport
from section_profile_transport import saved_hosts

PRODUCT = r"""
const fs=require('fs'),p=require('./geometry-web/panel-fill-space-face.js'),d=JSON.parse(fs.readFileSync(0,'utf8'));
try{
  const source=p.checkedSource(d.read,d.record,d.placement),choices=p.emptyChoices(source);
  Object.assign(choices,d.choices);const chosen=p.target(choices,source);
  if(!chosen.target)throw new Error(chosen.missing.join(' '));
  const out={source,request:p.request(d.record,source,chosen.target)};
  if(d.preview)out.checked=p.checkedPreview(d.preview,source,chosen.target);
  process.stdout.write(JSON.stringify(out));
}catch(e){process.stdout.write(JSON.stringify({error:e.message}));process.exitCode=1;}
"""
CHOICES = {"name": "已選真頂面", "kind": "room_plan", "side": "-1", "retreat": "30",
           "fixity": {"outline": ["FIXED"] * 4, "holes": [["FIXED"] * 4]}}


class PF5SpaceFaceNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()
        info = binaries.inspect_one(binaries.BY_NAME["model-base"], path=os.environ.get("GEOMETRY_MODEL_BASE"))
        if info.state != "fresh":
            raise RuntimeError("PF5_SPACE_MODEL_BASE_NOT_FRESH: " + info.reason)
        cls.base = str(info.path)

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

    def product(self, record, placement, read, preview=None):
        result = subprocess.run(["node", "-e", PRODUCT], input=json.dumps({"record": record, "placement": placement, "read": read,
                                "choices": CHOICES, "preview": preview}), text=True, capture_output=True,
                                cwd=ROOT, timeout=10, check=False)
        return result.returncode, json.loads(result.stdout)

    def read(self, record, placement):
        native = self.command("space-finish-copy-read")
        source = transport.read_source(record, {"kind": "generated-face", "placementId": placement}, base_executable=self.base)
        return {"ok": True, "source": source, "native": {key: native[key] for key in ("capability", "declared", "revision", "capacity")}}

    def preview(self, operations, kind="panel-fill"):
        revision = self.command("panel-fill-read")["revision"]
        path = self.directory / (kind + ".json")
        path.write_text(json.dumps({"schema": kind + "-transaction/1", "expectedRevision": revision,
                                   "operations": operations}), encoding="utf-8")
        preview = self.command(kind + "-preview " + str(path))["preview"]
        self.assertIs(preview["valid"], True, "PF5_SPACE_NATIVE_PREVIEW_VALID: " + json.dumps(preview))
        return preview

    def test_actual_saved_ceiling_value_take_retreats_frame_keeps_all_loops_and_carries_a_fill(self):
        record, placement, hosts = self.model()
        saved = copy.deepcopy(record)
        before = self.command("dump")["text"]
        status, plan = self.product(record, placement, self.read(record, placement))
        self.assertEqual(status, 0, "PF5_SPACE_NATIVE_VALUE_TAKE_REQUIRED: " + json.dumps(plan, ensure_ascii=False))
        self.assertEqual(plan["source"]["frame"], {"origin": [0, 0, 2800], "U": "+X", "V": "+Y", "N": "+Z"}, "PF5_SPACE_NATIVE_CEILING_FRAME")
        self.assertEqual(plan["source"]["region"]["outline"], [[17, -23], [137, -23], [137, 77], [17, 77]], "PF5_SPACE_NATIVE_CEILING_OUTLINE")
        self.assertEqual(plan["source"]["region"]["holes"], [[[37, -3], [37, 17], [57, 17], [57, -3]]], "PF5_SPACE_NATIVE_CEILING_HOLE")
        transaction = transport.build_transaction(plan["request"], base_executable=self.base)
        path = self.directory / "copy.json"
        path.write_text(json.dumps(transaction, ensure_ascii=False), encoding="utf-8")
        reply = self.command("space-finish-copy-preview " + str(path))
        self.assertEqual(before, self.command("dump")["text"], "PF5_SPACE_NATIVE_PREVIEW_ZERO_WRITE")
        status, checked = self.product(record, placement, self.read(record, placement), reply)
        self.assertEqual(status, 0, "PF5_SPACE_PRODUCT_ACCEPTS_NATIVE_CANDIDATE: " + json.dumps(checked, ensure_ascii=False))
        created = reply["preview"]["created"]
        # s=-1 so n=-N; O_t=O_s-30*(-Z) is 30 mm above the saved ceiling.
        target = {"origin": [0, 0, 2830], "U": "+X", "V": "+Y", "N": "+Z"}
        self.assertEqual(created["finishSurface"]["frame"], target, "PF5_SPACE_NATIVE_RETREATED_FRAME")
        self.assertNotIn(created["boundary"]["id"], (1, placement), "PF5_SPACE_INDEPENDENT_BOUNDARY_ID")
        confirmed = self.command("space-finish-copy-confirm " + str(reply["preview"]["token"]))
        self.assertIs(confirmed["history_changed"], True)
        copied = self.command("dump")["text"]
        self.command("line undo")
        self.assertEqual(before, self.command("dump")["text"], "PF5_SPACE_NATIVE_COPY_SINGLE_HISTORY")
        self.command("line redo")
        self.assertEqual(copied, self.command("dump")["text"], "PF5_SPACE_NATIVE_COPY_REDO_EXACT")
        boundary = created["boundary"]["id"]
        loops = self.command("boundary " + str(boundary))["loops"]
        self.assertEqual([loop["verts"] for loop in loops], [plan["source"]["region"]["outline"], *plan["source"]["region"]["holes"]], "PF5_SPACE_NATIVE_COPY_ALL_LOOPS")
        source = self.preview([
            {"op": "publish-material", "value": {"id": "explicit-top-board", "version": 1, "name": "頂面材料", "kind": "panel", "width": 1000, "length": 1000, "thickness": "9"}},
            {"op": "put-parameter", "value": {"id": 90, "name": "頂面門檻", "fields": [{"id": 1, "name": "X", "type": "dimension", "input": "1"}]}}
        ], "engineering")
        self.command("engineering-confirm " + str(source["token"]))
        finish_id = created["finishSurface"]["id"]
        operations = [
            {"op": "put-panel-fill", "value": {"id": 1, "finishSurfaceId": finish_id, "panel": {"id": "explicit-top-board", "version": 1}, "lengthAlong": "v", "origin": [0, 0], "gap": 0, "pattern": "straight", "threshold": {"parameterId": 90, "fieldId": 1}}},
            {"op": "put-derived-placement", "value": {"id": 1001, "fillId": 1, "h": 30}}
        ]
        source_only = self.command("dump")["text"]
        candidate = self.preview(operations)
        self.assertEqual(source_only, self.command("dump")["text"], "PF5_SPACE_NATIVE_FILL_PREVIEW_ZERO_WRITE")
        self.command("panel-fill-cancel " + str(candidate["token"]))
        self.assertEqual(source_only, self.command("dump")["text"], "PF5_SPACE_NATIVE_CANCEL_RETAINS_CREATED_FACE")
        candidate = self.preview(operations)
        self.command("panel-fill-confirm " + str(candidate["token"]))
        reply = self.command("panel-fill-read")
        finish = [f for f in reply["state"]["finishSurfaces"] if f["id"] == finish_id][0]
        self.assertEqual(finish["boundaryId"], boundary, "PF5_SPACE_FINISH_ON_CREATED_BOUNDARY")
        self.assertEqual(finish["frame"], target, "PF5_SPACE_FINISH_RETREATED_NATIVE_FRAME")
        wire = [f for f in reply["uiContract"]["state"]["finishSurfaces"] if f["id"] == finish_id][0]
        self.assertEqual(wire["frame"], {**target, "origin": [str(value) for value in target["origin"]]}, "PF5_SPACE_FINISH_EXACT_DECIMAL_WIRE_FRAME")
        self.assertEqual(reply["spatial"]["finishes"][0]["panel"]["area"], "11600", "PF5_SPACE_FILL_RETAINS_HOLE_AREA")
        self.assertEqual(record, saved, "PF5_SPACE_SAVED_MODEL_NOT_REBOUND_OR_MODIFIED")

    def test_native_calculation_cap_is_not_an_enterable_finish_source(self):
        record, placement, hosts = self.model("calculation-cap")
        self.assertFalse(any(host["placementId"] == placement for host in hosts["hosts"]), "PF5_SPACE_NATIVE_CAP_NOT_EXPOSED")
        before = self.command("dump")["text"]
        with self.assertRaises(Exception) as raised:
            transport.read_source(record, {"kind": "generated-face", "placementId": placement}, base_executable=self.base)
        self.assertIn(raised.exception.code, ("SOURCE_ROLE", "SOURCE_FACE_MISSING"), "PF5_SPACE_CAP_READ_REFUSED")
        native = self.command("space-finish-copy-read")
        forged = {"ok": True, "native": {key: native[key] for key in ("capability", "declared", "revision", "capacity")},
                  "source": {"schema": "saved-space-finish-copy-read/1", "modelId": record["id"], "faceKey": {"kind": "generated-face", "placementId": placement},
                             "purpose": "calculation-cap", "frame": {"origin": [0, 0, 2800], "U": "+X", "V": "+Y", "N": "+Z"},
                             "region": {"outline": [[0, 0], [1, 0], [1, 1]], "holes": []},
                             "inputSha256": "0" * 64, "resultSha256": "0" * 64, "sourceSha256": "0" * 64}}
        status, rejected = self.product(record, placement, forged)
        self.assertEqual(status, 1, "PF5_SPACE_CAP_ENTRY_REJECTED")
        self.assertIn("邊界面", rejected["error"])
        self.assertEqual(before, self.command("dump")["text"], "PF5_SPACE_CAP_ZERO_WRITE")


if __name__ == "__main__":
    unittest.main()
