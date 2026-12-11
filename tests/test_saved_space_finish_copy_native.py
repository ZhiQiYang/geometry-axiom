"""D41a / I52a / R41a: saved plan model face -> one candidate D3 + D4 + D41.

Real saved ceiling (z=2800) of a source scene at z=9600. Source values come
only from the server transport, which replays the saved record and verifies
its package; native re-derives the source fingerprint, allocates fresh ids and
commits all three definitions in one history step. Zero-write is checked by
instrumenting the formal World (dump text, definition revision, newid
allocation and the undo stack) after preview, rejection, fault injection,
stale confirm and cancel. Local native checks, not Chromium acceptance.
"""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "geometry-web"))
from tests import binaries
from tests._bridge import BridgeSession, find_bridge
import space_modeling

HEX = set("0123456789abcdef")


class SavedSpaceFinishCopyNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()
        info = binaries.inspect_one(binaries.BY_NAME["model-base"], path=os.environ.get("GEOMETRY_MODEL_BASE"))
        if info.state != "fresh":
            raise RuntimeError("SFC_MODEL_BASE_NOT_FRESH: " + info.reason)
        cls.base = str(info.path)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="sfc-native-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.bridge = BridgeSession(self.binary, cwd=self.directory)
        self.addCleanup(self.bridge.stop)
        self.command("reset")
        self.transport = self.module()

    def module(self):
        import space_finish_copy_transport  # T has no transport: each test is red, not an import error
        return space_finish_copy_transport

    def command(self, command):
        reply = self.bridge.command(command)
        self.assertIs(reply.get("ok"), True, "SFC_NATIVE_COMMAND: " + command + " " + json.dumps(reply, ensure_ascii=False))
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
        return record, {"kind": "generated-face", "placementId": face["placement_id"]}

    def state(self):
        """Formal World instrumentation: definitions, revision, id allocation."""
        newid = self.command("newid 1")
        return {"dump": self.command("dump")["text"], "revision": self.command("panel-fill-read")["revision"],
                "surfaces": newid["surfaces"], "finish": newid["finishSurface"]}

    def geometry(self):
        """Definitions and id allocation; the revision counter also advances on undo/redo."""
        state = self.state()
        del state["revision"]
        return state

    def request(self, record, face, source, **target):
        choice = {"name": "頂面完成面", "kind": "room_plan",
                  "fixity": {"outline": ["FIXED", "FREE", "FIXED", "FIXED"], "holes": [["FIXED"] * 4]},
                  "structureSide": 1, "retreat": 30, "obstacles": []}
        choice.update(target)
        for key in [key for key, value in target.items() if value is Ellipsis]:
            del choice[key]
        return {"schema": "saved-space-finish-copy-request/1", "expectedRevision": self.command("panel-fill-read")["revision"],
                "record": record, "faceKey": face,
                "expected": {key: source[key] for key in ("inputSha256", "resultSha256", "sourceSha256")}, "target": choice}

    def native_preview(self, transaction):
        path = self.directory / "copy.json"
        path.write_text(json.dumps(transaction, ensure_ascii=False), encoding="utf-8")
        return self.command("space-finish-copy-preview " + str(path))["preview"]

    def transport_error(self, request):
        with self.assertRaises(Exception) as raised:
            self.transport.build_transaction(request, base_executable=self.base)
        return raised.exception.code

    def assert_unconfirmable(self, preview, code, label):
        self.assertIs(preview["valid"], False, label + "_INVALID")
        self.assertEqual(preview["violations"][0]["code"], code, label + "_CODE")
        self.assertNotIn("provenance", preview, label + "_NO_PROVENANCE")
        reply = self.bridge.command("space-finish-copy-confirm " + str(preview["token"]))
        self.assertIs(reply.get("ok"), False, label + "_CONFIRM_REFUSED")

    def test_read_is_zero_write_and_returns_rebuilt_exact_source(self):
        record, face = self.model()
        saved, before = copy.deepcopy(record), self.state()
        source = self.transport.read_source(record, face, base_executable=self.base)
        self.assertEqual(source["frame"], {"origin": [0, 0, 2800], "U": "+X", "V": "+Y", "N": "+Z"}, "SFC_SOURCE_NATIVE_CEILING_FRAME")
        self.assertEqual(source["region"]["outline"], [[17, -23], [137, -23], [137, 77], [17, 77]], "SFC_SOURCE_OUTLINE")
        self.assertEqual(source["region"]["holes"], [[[37, -3], [37, 17], [57, 17], [57, -3]]], "SFC_SOURCE_ALL_HOLES")
        self.assertEqual(source["purpose"], "boundary", "SFC_SOURCE_BOUNDARY_ROLE")
        for key in ("inputSha256", "resultSha256", "sourceSha256"):
            self.assertTrue(len(source[key]) == 64 and set(source[key]) <= HEX, "SFC_SOURCE_FINGERPRINT_" + key)
        self.assertEqual(before, self.state(), "SFC_READ_ZERO_WRITE")
        self.assertEqual(record, saved, "SFC_READ_MODEL_UNCHANGED")

    def test_unfilled_negative_or_fractional_retreat_never_yields_confirmable_candidate(self):
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        before = self.state()
        self.assertEqual(self.transport_error(self.request(record, face, source, retreat=...)), "RETREAT_REQUIRED", "SFC_T_RETREAT_REQUIRED")
        self.assertEqual(self.transport_error(self.request(record, face, source, retreat=None)), "RETREAT_REQUIRED", "SFC_T_RETREAT_NULL")
        self.assertEqual(self.transport_error(self.request(record, face, source, retreat=-1)), "RETREAT_NEGATIVE", "SFC_T_RETREAT_NEGATIVE")
        self.assertEqual(self.transport_error(self.request(record, face, source, retreat=12.5)), "RETREAT_NOT_INTEGER", "SFC_T_RETREAT_FRACTION")
        self.assertEqual(self.transport_error(self.request(record, face, source, retreat="0")), "RETREAT_NOT_INTEGER", "SFC_T_RETREAT_TEXT")
        valid = self.transport.build_transaction(self.request(record, face, source), base_executable=self.base)
        for label, mutate, code in (("MISSING", lambda t: t.pop("retreat"), "RETREAT_REQUIRED"),
                                    ("NULL", lambda t: t.update(retreat=None), "RETREAT_REQUIRED"),
                                    ("NEGATIVE", lambda t: t.update(retreat=-1), "RETREAT_NEGATIVE"),
                                    ("TEXT", lambda t: t.update(retreat="30"), "RETREAT_NOT_INTEGER")):
            transaction = copy.deepcopy(valid)
            mutate(transaction["operations"][0]["value"]["target"])
            self.assert_unconfirmable(self.native_preview(transaction), code, "SFC_NATIVE_RETREAT_" + label)
            self.assertEqual(before, self.state(), "SFC_NATIVE_RETREAT_ZERO_WRITE_" + label)
        # A fractional d never reaches a candidate: the native JSON codec has no floating-point numbers.
        transaction = copy.deepcopy(valid)
        transaction["operations"][0]["value"]["target"]["retreat"] = 12.5
        path = self.directory / "fraction.json"
        path.write_text(json.dumps(transaction), encoding="utf-8")
        reply = self.bridge.command("space-finish-copy-preview " + str(path))
        self.assertEqual((reply.get("ok"), reply.get("code")), (False, "JSON"), "SFC_NATIVE_RETREAT_FRACTION_NO_CANDIDATE")
        self.assertEqual(before, self.state(), "SFC_NATIVE_RETREAT_ZERO_WRITE_FRACTION")

    def test_source_fingerprint_mismatch_is_refused(self):
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        before = self.state()
        for key in ("inputSha256", "resultSha256", "sourceSha256"):
            request = self.request(record, face, source)
            request["expected"][key] = "0" * 64
            self.assertEqual(self.transport_error(request), "SOURCE_FINGERPRINT", "SFC_T_STALE_" + key)
        transaction = self.transport.build_transaction(self.request(record, face, source), base_executable=self.base)
        tampered = copy.deepcopy(transaction)
        tampered["operations"][0]["value"]["source"]["outline"][1] = [138, -23]
        self.assert_unconfirmable(self.native_preview(tampered), "SOURCE_FINGERPRINT", "SFC_NATIVE_SOURCE_VALUES")
        tampered = copy.deepcopy(transaction)
        tampered["operations"][0]["value"]["source"]["holes"] = []
        self.assert_unconfirmable(self.native_preview(tampered), "SOURCE_FINGERPRINT", "SFC_NATIVE_SOURCE_DROPPED_HOLE")
        tampered = copy.deepcopy(transaction)
        tampered["operations"][0]["value"]["source"]["frame"]["origin"] = [0, 0, 0]
        self.assert_unconfirmable(self.native_preview(tampered), "SOURCE_FINGERPRINT", "SFC_NATIVE_SOURCE_FRAME")
        self.assertEqual(before, self.state(), "SFC_FINGERPRINT_ZERO_WRITE")

    def test_confirm_creates_d3_d4_d41_with_retreated_frame_in_one_history_step(self):
        record, face = self.model()
        saved = copy.deepcopy(record)
        source = self.transport.read_source(record, face, base_executable=self.base)
        before = self.state()
        transaction = self.transport.build_transaction(self.request(record, face, source), base_executable=self.base)
        preview = self.native_preview(transaction)
        self.assertIs(preview["valid"], True, "SFC_PREVIEW_VALID: " + json.dumps(preview, ensure_ascii=False))
        self.assertEqual(before, self.state(), "SFC_PREVIEW_ZERO_WRITE_AND_NO_ID_RESERVATION")
        target = {"origin": [0, 0, 2770], "U": "+X", "V": "+Y", "N": "+Z"}
        self.assertEqual(preview["sourceFrame"], source["frame"], "SFC_PREVIEW_SOURCE_FRAME")
        self.assertEqual(preview["targetFrame"], target, "SFC_TARGET_FRAME_O_T_EQUALS_O_S_MINUS_D_N")
        self.assertEqual(preview["retreat"], {"distance": 30, "structureSide": 1, "n": "+Z", "direction": "-n"}, "SFC_PREVIEW_RETREAT_DISCLOSED")
        created = preview["created"]
        new_id = created["boundary"]["id"]
        self.assertEqual(new_id, before["surfaces"][0], "SFC_FRESH_SURFACE_ID_FROM_CANDIDATE")
        self.assertNotIn(new_id, (1, face["placementId"]), "SFC_NO_MODEL_OR_LIVE_ID_REUSE")
        self.assertEqual(created["boundary"]["kind"], "room_plan", "SFC_EXPLICIT_KIND")
        self.assertEqual(created["boundary"]["outline"], {"vertices": source["region"]["outline"], "fixity": ["FIXED", "FREE", "FIXED", "FIXED"]}, "SFC_OUTLINE_AND_EXPLICIT_FIXITY")
        self.assertEqual(created["boundary"]["holes"], [{"vertices": source["region"]["holes"][0], "fixity": ["FIXED"] * 4}], "SFC_ALL_HOLES_KEPT")
        self.assertEqual(created["placement"], {"id": new_id, "boundaryId": new_id, "frame": target}, "SFC_ORDINARY_D4_SAME_TARGET_FRAME")
        self.assertEqual(created["finishSurface"], {"id": before["finish"], "boundaryId": new_id, "name": "頂面完成面", "frame": target,
                                                    "structureSide": 1, "obstacles": []}, "SFC_D41_SAME_BOUNDARY_AND_FRAME")
        provenance = preview["provenance"]
        self.assertEqual({key: provenance[key] for key in ("modelId", "inputSha256", "resultSha256", "sourceSha256", "faceKey", "sourceFrame",
                                                            "structureSide", "retreat", "targetFrame")},
                         {"modelId": record["id"], "inputSha256": source["inputSha256"], "resultSha256": source["resultSha256"],
                          "sourceSha256": source["sourceSha256"], "faceKey": face, "sourceFrame": source["frame"],
                          "structureSide": 1, "retreat": 30, "targetFrame": target}, "SFC_PROVENANCE_FIELDS")
        self.assertEqual([(t["type"], t["id"]) for t in provenance["targets"]],
                         [("boundary", new_id), ("placement", new_id), ("finish-surface", before["finish"])], "SFC_PROVENANCE_TYPED_TARGETS")
        self.assertTrue(all(len(t["definitionSha256"]) == 64 and set(t["definitionSha256"]) <= HEX for t in provenance["targets"]), "SFC_PROVENANCE_DEFINITION_FINGERPRINTS")
        confirmed = self.command("space-finish-copy-confirm " + str(preview["token"]))
        self.assertIs(confirmed["history_changed"], True, "SFC_CONFIRM_CHANGES_HISTORY")
        self.assertEqual(confirmed["provenance"], provenance, "SFC_CONFIRM_PROVENANCE_IS_PREVIEWED_CANDIDATE")
        after = self.state()
        self.assertEqual(after["revision"], before["revision"] + 1, "SFC_ONE_DEFINITION_REVISION")
        finish = self.command("panel-fill-read")["state"]["finishSurfaces"]
        self.assertEqual([(f["id"], f["boundaryId"], f["frame"], f["structureSide"]) for f in finish],
                         [(before["finish"], new_id, target, 1)], "SFC_COMMITTED_FINISH_SURFACE")
        loops = self.command("boundary " + str(new_id))["loops"]
        self.assertEqual([loop["verts"] for loop in loops], [source["region"]["outline"], *source["region"]["holes"]], "SFC_COMMITTED_ALL_LOOPS")
        before.pop("revision"), after.pop("revision")
        self.command("line undo")
        self.assertEqual(before, self.geometry(), "SFC_ONE_UNDO_RESTORES_ALL_THREE")
        self.command("line redo")
        self.assertEqual(after, self.geometry(), "SFC_REDO_EXACT")
        saved_scene = self.directory / "committed.scene"
        saved_scene.write_text(after["dump"], encoding="utf-8")
        self.command("reset")
        self.command("loadfile " + str(saved_scene))
        self.assertEqual(after["dump"], self.command("dump")["text"], "SFC_COMMITTED_SCENE_RELOADS_EXACT")
        self.assertEqual(record, saved, "SFC_SAVED_MODEL_NOT_MODIFIED")

    def test_explicit_zero_retreat_is_coplanar_and_negative_side_moves_the_other_way(self):
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        zero = self.native_preview(self.transport.build_transaction(self.request(record, face, source, retreat=0), base_executable=self.base))
        self.assertEqual(zero["targetFrame"], source["frame"], "SFC_ZERO_RETREAT_COPLANAR")
        self.assertEqual(zero["retreat"]["direction"], "coplanar", "SFC_ZERO_RETREAT_DISCLOSED")
        self.command("space-finish-copy-cancel " + str(zero["token"]))
        down = self.native_preview(self.transport.build_transaction(self.request(record, face, source, structureSide=-1), base_executable=self.base))
        self.assertEqual(down["targetFrame"]["origin"], [0, 0, 2830], "SFC_NEGATIVE_SIDE_RETREATS_ALONG_PLUS_N")
        self.assertEqual(down["targetFrame"]["N"], "+Z", "SFC_AXES_NOT_FLIPPED")

    def test_cancel_and_stale_confirm_are_zero_write(self):
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        transaction = self.transport.build_transaction(self.request(record, face, source), base_executable=self.base)
        before = self.state()
        preview = self.native_preview(transaction)
        cancelled = self.command("space-finish-copy-cancel " + str(preview["token"]))
        self.assertIs(cancelled["cancelled"], True, "SFC_CANCEL_ACKNOWLEDGED")
        self.assertEqual(before, self.state(), "SFC_CANCEL_ZERO_WRITE")
        self.assertIs(self.bridge.command("space-finish-copy-confirm " + str(preview["token"])).get("ok"), False, "SFC_CANCELLED_TOKEN_DEAD")
        # Undo after cancel removes the earlier loadfile: cancel left no history entry of its own.
        self.command("line undo")
        self.assertEqual(self.command("dump")["text"].strip(), "", "SFC_CANCEL_NO_HISTORY_ENTRY")
        self.command("line redo")
        self.assertEqual({k: v for k, v in before.items() if k != "revision"}, self.geometry(), "SFC_CANCEL_REDO_SOURCE_SCENE")
        transaction = self.transport.build_transaction(self.request(record, face, source), base_executable=self.base)
        preview = self.native_preview(transaction)
        self.assertIs(preview["valid"], True, "SFC_STALE_SETUP_VALID")
        self.command("line boundary 40 outline 0,0 10,0 10,10 0,10")
        changed = self.state()
        stale = self.bridge.command("space-finish-copy-confirm " + str(preview["token"]))
        self.assertIs(stale.get("ok"), False, "SFC_STALE_CONFIRM_REFUSED")
        self.assertEqual(changed, self.state(), "SFC_STALE_CONFIRM_ZERO_WRITE")
        # The candidate pinned the earlier revision: the transport-built request is stale too.
        reply = self.bridge.command("space-finish-copy-preview " + str(self.directory / "copy.json"))
        self.assertEqual(reply.get("code"), "STALE", "SFC_STALE_REVISION_PREVIEW_REFUSED")

    def test_fault_after_staging_d3_d4_rolls_back_whole_candidate(self):
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        before = self.state()
        # c99 does not exist: D41 validation fails after D3/D4 were staged in the candidate.
        missing = self.native_preview(self.transport.build_transaction(self.request(record, face, source, obstacles=["c99"]), base_executable=self.base))
        self.assert_unconfirmable(missing, "INVALID", "SFC_FAULT_MISSING_OBSTACLE")
        self.assertEqual(before, self.state(), "SFC_FAULT_ZERO_WRITE")
        two = self.transport.build_transaction(self.request(record, face, source), base_executable=self.base)
        two["operations"].append(copy.deepcopy(two["operations"][0]))
        self.assert_unconfirmable(self.native_preview(two), "SCHEMA", "SFC_ONE_COPY_PER_CANDIDATE")
        self.assertEqual(before, self.state(), "SFC_TWO_COPIES_ZERO_WRITE")

    def test_explicit_target_choices_are_required(self):
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        valid = self.transport.build_transaction(self.request(record, face, source), base_executable=self.base)
        before = self.state()
        for label, mutate, code in (
                ("FIXITY_MISSING_HOLE", lambda t: t["fixity"].update(holes=[]), "FIXITY_REQUIRED"),
                ("FIXITY_SHORT", lambda t: t["fixity"].update(outline=["FIXED"] * 3), "FIXITY_REQUIRED"),
                ("FIXITY_WORD", lambda t: t["fixity"].update(outline=["FIXED", "LOOSE", "FIXED", "FIXED"]), "FIXITY_REQUIRED"),
                ("SIDE", lambda t: t.update(structureSide=0), "SIDE_REQUIRED"),
                ("KIND", lambda t: t.update(kind="ceiling"), "KIND_REQUIRED"),
                ("NAME", lambda t: t.pop("name"), "SCHEMA")):
            transaction = copy.deepcopy(valid)
            mutate(transaction["operations"][0]["value"]["target"])
            self.assert_unconfirmable(self.native_preview(transaction), code, "SFC_EXPLICIT_" + label)
        transaction = copy.deepcopy(valid)
        transaction["operations"][0]["value"]["source"]["purpose"] = "calculation-cap"
        self.assert_unconfirmable(self.native_preview(transaction), "SOURCE_ROLE", "SFC_NATIVE_BOUNDARY_ROLE_ONLY")
        self.assertEqual(before, self.state(), "SFC_EXPLICIT_CHOICES_ZERO_WRITE")

    def test_calculation_cap_is_not_a_source(self):
        record, face = self.model("calculation-cap")
        with self.assertRaises(Exception) as raised:
            self.transport.read_source(record, face, base_executable=self.base)
        self.assertIn(raised.exception.code, ("SOURCE_ROLE", "SOURCE_FACE_MISSING"), "SFC_CAP_REFUSED")

    def test_capability_is_not_declared_before_attachment_and_app_flow(self):
        reply = self.command("space-finish-copy-read")
        self.assertEqual(reply["schema"], "saved-space-finish-copy-transaction/1", "SFC_READ_SCHEMA")
        self.assertIsNone(reply["capability"], "SFC_CAPABILITY_NOT_DECLARED_UNTIL_ATTACHMENT")
        self.assertIs(reply["declared"], False, "SFC_CAPABILITY_DECLARED_FLAG")


if __name__ == "__main__":
    unittest.main()
