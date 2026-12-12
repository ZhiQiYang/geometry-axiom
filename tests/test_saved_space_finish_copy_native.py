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
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import URLError
from urllib.request import Request, urlopen
import uuid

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

    def forged(self, transaction, frame):
        """Native defence: change the source frame and re-sign it (the transport would never produce this)."""
        forged = copy.deepcopy(transaction)
        value = forged["operations"][0]["value"]["source"]
        value["frame"] = frame
        value["sourceSha256"] = self.transport.source_fingerprint(value["frame"], {"outline": value["outline"], "holes": value["holes"]})
        return forged

    def test_retreat_and_every_coordinate_stay_within_d1(self):
        # D1 (公理層.md:94-96): inputs and sizes lie in +-10^8 mm and are refused first;
        # I52a: source or new-face coordinates out of range never yield a candidate.
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        before = self.state()
        self.assertEqual(self.transport_error(self.request(record, face, source, retreat=100000001)), "RANGE", "SFC_T_RETREAT_ABOVE_D1")
        valid = self.transport.build_transaction(self.request(record, face, source), base_executable=self.base)
        high = {"origin": [0, 0, 99000000], "U": "+X", "V": "+Y", "N": "+Z"}
        low = {"origin": [0, 0, -99000000], "U": "+X", "V": "+Y", "N": "+Z"}
        edge = {"origin": [99999990, 0, 0], "U": "+X", "V": "+Y", "N": "+Z"}
        for label, transaction, retreat in (
                ("RETREAT_ABOVE_D1", copy.deepcopy(valid), 100000001),
                ("RETREAT_150M_FROM_99M", self.forged(valid, frame=high), 150000000),
                ("TARGET_ORIGIN_BELOW_D1", self.forged(valid, frame=low), 2000000),
                ("SOURCE_VERTEX_OUTSIDE_D1", self.forged(valid, frame=edge), 0)):
            # A target vertex differs from its source vertex only along N, so an out-of-range
            # target vertex is caught by the O_t check or by the source vertex check.
            transaction["operations"][0]["value"]["target"]["retreat"] = retreat
            self.assert_unconfirmable(self.native_preview(transaction), "RANGE", "SFC_D1_" + label)
            self.assertEqual(before, self.state(), "SFC_D1_ZERO_WRITE_" + label)
        inside = self.native_preview(self.forged(valid, frame=high))
        self.assertIs(inside["valid"], True, "SFC_D1_INSIDE_STILL_VALID: " + json.dumps(inside.get("violations"), ensure_ascii=False))
        self.assertEqual(inside["targetFrame"]["origin"], [0, 0, 98999970], "SFC_D1_INSIDE_TARGET")
        self.command("space-finish-copy-cancel " + str(inside["token"]))
        self.assertEqual(before, self.state(), "SFC_D1_CANCEL_ZERO_WRITE")

    def test_new_id_is_free_in_both_boundary_and_placement_spaces(self):
        # AGENTS: surface N occupies the boundary and the placement id spaces;
        # the candidate uses the bridge's newid rule, never an id free in one space only.
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        for lines, expected in ((["line boundary 40 outline 500,0 510,0 510,10 500,10",
                                  "line placement 55 on boundary 40 origin 0 0 0 u +x v +y"], 56),
                                (["line boundary 90 outline 600,0 610,0 610,10 600,10"], 91)):
            for line in lines:
                self.command(line)
            before = self.state()
            self.assertEqual(before["surfaces"][0], expected, "SFC_ID_SETUP_NEWID_" + str(expected))
            preview = self.native_preview(self.transport.build_transaction(self.request(record, face, source), base_executable=self.base))
            self.assertIs(preview["valid"], True, "SFC_ID_PREVIEW_VALID")
            created = preview["created"]
            self.assertEqual((created["boundary"]["id"], created["placement"]["id"]), (expected, expected), "SFC_ID_FREE_IN_BOTH_SPACES_" + str(expected))
            self.assertEqual(before, self.state(), "SFC_ID_PREVIEW_ZERO_WRITE_" + str(expected))
            self.command("space-finish-copy-cancel " + str(preview["token"]))

    def test_other_confirm_kinds_cannot_take_this_candidate(self):
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        preview = self.native_preview(self.transport.build_transaction(self.request(record, face, source), base_executable=self.base))
        token = str(preview["token"])
        before = self.state()
        for command in ("engineering-confirm", "panel-fill-confirm", "section-profile-confirm", "assembly-confirm", "timber-edit-confirm",
                        "framing-template-confirm", "boundary-pair-confirm", "definition-import-confirm", "pf6-confirm", "line confirm"):
            reply = self.bridge.command(command + " " + token)
            self.assertIs(reply.get("ok"), False, "SFC_TOKEN_KIND_ISOLATED_" + command.replace(" ", "_").upper())
            self.assertEqual(before, self.state(), "SFC_TOKEN_KIND_ZERO_WRITE_" + command.replace(" ", "_").upper())
        for command in ("panel-fill-cancel", "section-profile-cancel", "assembly-cancel"):
            self.bridge.command(command + " " + token)
        confirmed = self.command("space-finish-copy-confirm " + token)
        self.assertIs(confirmed["history_changed"], True, "SFC_TOKEN_STILL_OWNED_BY_KIND_4")

    def test_tampered_saved_record_is_refused_by_replay(self):
        # I52a: the saved model is rebuilt (D63/I31) before any face is read; a record
        # whose input and result disagree is not a source, whatever its package says.
        record, face = self.model()
        before = self.state()
        for label, mutate in (("INPUT_HEIGHT", lambda r: r["input"]["settings"].update(height=3100)),
                              ("RESULT_LABEL", lambda r: next(f for f in r["result"]["summary"]["generated_faces"] if f["label"] == "頂面").update(label="天花"))):
            tampered = copy.deepcopy(record)
            mutate(tampered)
            with self.assertRaises(Exception) as raised:
                self.transport.read_source(tampered, face, base_executable=self.base)
            self.assertEqual(getattr(raised.exception, "code", None), "SPACE_STORED_REPLAY", "SFC_TAMPERED_RECORD_REFUSED_" + label)
        self.assertEqual(before, self.state(), "SFC_TAMPERED_RECORD_ZERO_WRITE")

    def test_calculation_cap_is_not_a_source(self):
        record, face = self.model("calculation-cap")
        with self.assertRaises(Exception) as raised:
            self.transport.read_source(record, face, base_executable=self.base)
        self.assertIn(raised.exception.code, ("SOURCE_ROLE", "SOURCE_FACE_MISSING"), "SFC_CAP_REFUSED")

    def test_capability_is_declared_with_attachment_and_app_flow(self):
        # I52a: declared separately, in the same change as the project
        # attachment (取值說明) and the App flow; the candidate carries it too.
        reply = self.command("space-finish-copy-read")
        self.assertEqual(reply["schema"], "saved-space-finish-copy-transaction/1", "SFC_READ_SCHEMA")
        self.assertEqual(reply["capability"], "saved-space-finish-copy/1", "SFC_CAPABILITY_DECLARED_WITH_ATTACHMENT")
        self.assertIs(reply["declared"], True, "SFC_CAPABILITY_DECLARED_FLAG")
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        preview = self.native_preview(self.transport.build_transaction(self.request(record, face, source), base_executable=self.base))
        self.assertEqual(preview["capability"], "saved-space-finish-copy/1", "SFC_CANDIDATE_CARRIES_CAPABILITY")
        self.command("space-finish-copy-cancel " + str(preview["token"]))

    # ---- review follow-ups (wh49rev2) ----
    def test_retreat_equal_to_d1_limit_is_accepted_by_transport_and_native(self):
        # D1 (公理層.md:94-96): +100,000,000 mm is inside the input range; only above it is refused.
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        before = self.state()
        transaction = self.transport.build_transaction(self.request(record, face, source, retreat=100000000), base_executable=self.base)
        self.assertEqual(transaction["operations"][0]["value"]["target"]["retreat"], 100000000, "SFC_T_RETREAT_D1_LIMIT_ACCEPTED")
        preview = self.native_preview(transaction)
        self.assertIs(preview["valid"], True, "SFC_D1_RETREAT_LIMIT_VALID: " + json.dumps(preview.get("violations"), ensure_ascii=False))
        self.assertEqual(preview["targetFrame"]["origin"], [0, 0, 2800 - 100000000], "SFC_D1_RETREAT_LIMIT_TARGET")
        self.assertEqual(preview["provenance"]["retreat"], 100000000, "SFC_D1_RETREAT_LIMIT_EXPLANATION")
        self.command("space-finish-copy-cancel " + str(preview["token"]))
        self.assertEqual(before, self.state(), "SFC_D1_RETREAT_LIMIT_ZERO_WRITE")

    def test_transport_refusal_carries_its_diagnostic_reason(self):
        # I52a: a refusal is shown with its reason; the message is derived from the existing diagnostics.
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        body = json.dumps(self.request(record, face, source, retreat=150000000), ensure_ascii=False).encode("utf-8")
        reply = json.loads(self.transport.preview_request(body, lambda command: self.fail("SFC_T_REFUSAL_NEVER_ASKS_NATIVE " + command),
                                                          base_executable=self.base))
        self.assertIs(reply["ok"], False, "SFC_T_REFUSAL_NOT_OK")
        self.assertEqual(reply["diagnostics"][0]["code"], "RANGE", "SFC_T_REFUSAL_DIAGNOSTIC_KEPT")
        self.assertEqual(reply["code"], "RANGE", "SFC_T_REFUSAL_CODE")
        self.assertIn("100,000,000", reply["message"], "SFC_T_REFUSAL_MESSAGE")
        self.assertIn("D1", reply["message"], "SFC_T_REFUSAL_CLAUSE")
        faces = copy.deepcopy(record)
        faces["input"]["mode"] = "faces"
        read = json.loads(self.transport.read_request(json.dumps({"record": faces, "faceKey": face}, ensure_ascii=False).encode("utf-8"),
                                                      base_executable=self.base))
        self.assertEqual((read["ok"], read["code"]), (False, "SOURCE_ROLE"), "SFC_T_READ_REFUSAL_CODE")
        self.assertIn("plan", read["message"], "SFC_T_READ_REFUSAL_MESSAGE")

    def test_only_plan_models_are_sources(self):
        # D41a (公理層.md:867): a D63 plan model; a faces model is not a source at the transport.
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        faces = copy.deepcopy(record)
        faces["input"]["mode"] = "faces"
        before = self.state()
        with self.assertRaises(Exception) as raised:
            self.transport.read_source(faces, face, base_executable=self.base)
        self.assertEqual(getattr(raised.exception, "code", None), "SOURCE_ROLE", "SFC_FACES_MODEL_READ_REFUSED")
        self.assertEqual(self.transport_error(self.request(faces, face, source)), "SOURCE_ROLE", "SFC_FACES_MODEL_PREVIEW_REFUSED")
        self.assertEqual(before, self.state(), "SFC_FACES_MODEL_ZERO_WRITE")

    def test_space_finish_copy_commands_never_take_engineering_or_panel_fill_tokens(self):
        # Reverse isolation: kind 4 confirm cannot take a kind 0 or kind 3 candidate; kind 4 cancel leaves kind 0.
        self.model()
        material = {"id": "sfc-panel", "version": 1, "kind": "panel", "name": "面材", "width": 915, "length": 1830, "thickness": "6.50", "notes": None}
        path = self.directory / "engineering.json"
        path.write_text(json.dumps({"schema": "engineering-transaction/1", "expectedRevision": self.command("engineering-read")["revision"],
                                    "operations": [{"op": "publish-material", "value": material}]}, ensure_ascii=False), encoding="utf-8")
        engineering = self.command("engineering-preview " + str(path))["preview"]
        self.assertIs(engineering["valid"], True, "SFC_KIND0_FIXTURE_VALID")
        before = self.state()
        reply = self.bridge.command("space-finish-copy-confirm " + str(engineering["token"]))
        self.assertIs(reply.get("ok"), False, "SFC_KIND4_CONFIRM_REFUSES_KIND0")
        self.assertEqual(before, self.state(), "SFC_KIND4_CONFIRM_KIND0_ZERO_WRITE")
        self.assertIs(self.command("space-finish-copy-cancel " + str(engineering["token"]))["cancelled"], False, "SFC_KIND4_CANCEL_LEAVES_KIND0")
        self.assertIs(self.command("engineering-confirm " + str(engineering["token"]))["history_changed"], True, "SFC_KIND0_STILL_OWNED_BY_KIND0")
        finish = {"id": self.command("newid 1")["finishSurface"], "name": "隔離測試", "boundaryId": 1,
                  "frame": {"origin": [0, 0, 9000], "U": "+X", "V": "+Y", "N": "+Z"}, "structureSide": 1, "obstacles": []}
        path = self.directory / "panel-fill.json"
        path.write_text(json.dumps({"schema": "panel-fill-transaction/1", "expectedRevision": self.command("panel-fill-read")["revision"],
                                    "operations": [{"op": "put-finish-surface", "value": finish}]}, ensure_ascii=False), encoding="utf-8")
        fill = self.command("panel-fill-preview " + str(path))["preview"]
        self.assertIs(fill["valid"], True, "SFC_KIND3_FIXTURE_VALID: " + json.dumps(fill.get("violations"), ensure_ascii=False))
        before = self.state()
        reply = self.bridge.command("space-finish-copy-confirm " + str(fill["token"]))
        self.assertIs(reply.get("ok"), False, "SFC_KIND4_CONFIRM_REFUSES_KIND3")
        self.assertEqual(before, self.state(), "SFC_KIND4_CONFIRM_KIND3_ZERO_WRITE")
        self.assertIs(self.command("space-finish-copy-cancel " + str(fill["token"]))["cancelled"], False, "SFC_KIND4_CANCEL_LEAVES_KIND3")
        self.assertIs(self.command("panel-fill-confirm " + str(fill["token"]))["history_changed"], True, "SFC_KIND3_STILL_OWNED_BY_KIND3")

    def test_full_world_never_yields_a_candidate(self):
        # I52a (公理層.md:1889): capacity shortage yields no confirmable candidate and writes nothing.
        record, face = self.model()
        source = self.transport.read_source(record, face, base_executable=self.base)
        for k in range(2, 17):
            self.command("line boundary %d outline %d,0 %d,0 %d,10 %d,10" % (k, 1000 * k, 1000 * k + 10, 1000 * k + 10, 1000 * k))
        snapshot = lambda: (self.command("dump")["text"], self.command("panel-fill-read")["revision"])
        before = snapshot()
        preview = self.native_preview(self.transport.build_transaction(self.request(record, face, source), base_executable=self.base))
        self.assert_unconfirmable(preview, "CAPACITY", "SFC_WORLD_FULL")
        self.assertEqual(preview["violations"][0]["status"], "UNSUPPORTED", "SFC_WORLD_FULL_STATUS")
        self.assertEqual(before, snapshot(), "SFC_WORLD_FULL_ZERO_WRITE")


class SavedSpaceFinishCopyHTTP(unittest.TestCase):
    """The real host: read and preview routes, receipt recovery, one history step."""

    @classmethod
    def setUpClass(cls):
        cls.binary = find_bridge()
        info = binaries.inspect_one(binaries.BY_NAME["model-base"], path=os.environ.get("GEOMETRY_MODEL_BASE"))
        if info.state != "fresh":
            raise RuntimeError("SFC_MODEL_BASE_NOT_FRESH: " + info.reason)
        cls.base = str(info.path)

    def test_routes_recover_lost_replies_by_operation_id_without_second_candidate_or_commit(self):
        if os.name != "nt":
            import resource
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
            resource.setrlimit(resource.RLIMIT_STACK, (max(soft, 16 * 1024 * 1024), hard))
        scene = ["boundary 1 outline 0,0 120,0 120,100 0,100 hole 20,20 20,40 40,40 40,20",
                 "placement 1 on boundary 1 origin 17 -23 9600 u +x v +y"]
        inputs = {"mode": "plan", "base_scene": "\n".join(scene) + "\n", "placement_id": 1, "obstacles": [],
                  "settings": {"bottom": -200, "height": 3000, "edges": [0, 1, 2, 3],
                               "floor": "boundary", "ceiling": "boundary", "holes": "through", "wall_thickness": None}}
        result = space_modeling.preview(inputs, base_executable=self.base)
        record = {"id": "opaque-saved-model", "name": "真實頂面與貫通孔", "source": {"boundary_id": 1}, "input": inputs, "result": result}
        face = next(face for face in result["summary"]["generated_faces"] if face["label"] == "頂面")
        face_key = {"kind": "generated-face", "placementId": face["placement_id"]}
        with tempfile.TemporaryDirectory(prefix="sfc-http-") as directory:
            with socket.socket() as reserved:
                reserved.bind(("127.0.0.1", 0))
                port = reserved.getsockname()[1]
            env = dict(os.environ, GEOMETRY_BRIDGE_EXECUTABLE=self.binary, GEOMETRY_MODEL_BASE=self.base,
                       GEOMETRY_FEEDBACK_DIR=str(Path(directory) / "feedback"))
            with open(Path(directory) / "serve.log", "wb") as log:
                process = subprocess.Popen([sys.executable, str(ROOT / "geometry-web/serve.py"), str(port)],
                                           env=env, stdout=log, stderr=log)
                try:
                    base = "http://127.0.0.1:%d" % port
                    deadline = time.monotonic() + 15
                    while True:
                        try:
                            with urlopen(base + "/runtime", timeout=1) as response:
                                runtime = json.load(response)
                            break
                        except (URLError, OSError):
                            if process.poll() is not None or time.monotonic() > deadline:
                                self.fail("host did not start: " + (Path(directory) / "serve.log").read_text())
                            time.sleep(.05)

                    def post(route, data, headers=None):
                        request = Request(base + route, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                                          {"Content-Type": "application/json", **(headers or {})})
                        with urlopen(request, timeout=120) as response:
                            return json.load(response)

                    def command(text, version=True, **fields):
                        return post("/api", dict(cmd=text, **fields), {"X-Geometry-Version": runtime["version"]} if version else None)

                    session = runtime["session"]
                    self.assertTrue(command("reset")["ok"])
                    for line in scene:
                        self.assertTrue(command("line " + line)["ok"], line)
                    before = command("dump")["text"]
                    read = post("/space-finish-copy/read", {"record": record, "faceKey": face_key})
                    self.assertIs(read.get("ok"), True, "SFC_HTTP_READ: " + json.dumps(read, ensure_ascii=False)[:400])
                    self.assertEqual(read["source"]["frame"], {"origin": [0, 0, 2800], "U": "+X", "V": "+Y", "N": "+Z"}, "SFC_HTTP_READ_REBUILT_SOURCE")
                    self.assertEqual((read["native"]["capability"], read["native"]["declared"]), ("saved-space-finish-copy/1", True),
                                     "SFC_HTTP_READ_DECLARED_CAPABILITY")
                    self.assertIsInstance(read["native"]["revision"], int, "SFC_HTTP_READ_NATIVE_REVISION")
                    self.assertIs(post("/space-finish-copy/read", {"record": record, "faceKey": face_key, "source": {}}).get("ok"), False,
                                  "SFC_HTTP_READ_REFUSES_CLIENT_SOURCE")
                    self.assertEqual(before, command("dump")["text"], "SFC_HTTP_READ_ZERO_WRITE")
                    body = {"schema": "saved-space-finish-copy-request/1", "expectedRevision": read["native"]["revision"], "record": record,
                            "faceKey": face_key, "expected": {key: read["source"][key] for key in ("inputSha256", "resultSha256", "sourceSha256")},
                            "target": {"name": "頂面完成面", "kind": "room_plan",
                                       "fixity": {"outline": ["FIXED", "FREE", "FIXED", "FIXED"], "holes": [["FIXED"] * 4]},
                                       "structureSide": 1, "retreat": 30, "obstacles": []}}
                    self.assertIs(post("/space-finish-copy/preview", body).get("ok"), False, "SFC_HTTP_PREVIEW_REQUIRES_OPERATION_ID")
                    for label, text in (("PLAIN", "space-finish-copy-preview /tmp/x.json"), ("LEADING_SPACE", " space-finish-copy-preview /tmp/x.json"),
                                        ("TAB", "space-finish-copy-preview\t/tmp/x.json")):
                        refused = command(text)
                        self.assertIs(refused.get("ok"), False, "SFC_HTTP_API_REFUSES_CLIENT_PATH_" + label)
                        self.assertIn("伺服器重建", refused.get("error", ""), "SFC_HTTP_API_REFUSAL_REASON_" + label)
                    self.assertIn("伺服器重建", post("/api", {"cmd": "space-finish-copy-preview /tmp/x.json", "receipt": str(uuid.uuid4()), "session": session}).get("error", ""),
                                  "SFC_HTTP_API_REFUSES_CLIENT_PATH_WITH_RECEIPT")
                    sealed = str(uuid.uuid4())
                    self.assertIs(post("/api", {"receipt": sealed, "session": session})["result"]["ok"], False)
                    self.assertIs(post("/space-finish-copy/preview", body, {"X-Geometry-Request-Id": sealed, "X-Geometry-Session": session}).get("ok"),
                                  False, "SFC_HTTP_EARLY_LOOKUP_SEALS_PREVIEW")
                    self.assertEqual(before, command("dump")["text"], "SFC_HTTP_REFUSED_PREVIEW_ZERO_WRITE")
                    preview_id = str(uuid.uuid4())
                    headers = {"X-Geometry-Request-Id": preview_id, "X-Geometry-Session": session}
                    pending = post("/space-finish-copy/preview", body, headers)
                    self.assertIs(pending.get("ok"), True, "SFC_HTTP_PREVIEW: " + json.dumps(pending, ensure_ascii=False)[:400])
                    candidate = pending["preview"]
                    self.assertIs(candidate["valid"], True)
                    self.assertEqual(candidate["targetFrame"]["origin"], [0, 0, 2770], "SFC_HTTP_TARGET_FRAME")
                    self.assertEqual(before, command("dump")["text"], "SFC_HTTP_PREVIEW_ZERO_WRITE")
                    self.assertEqual(pending, post("/api", {"receipt": preview_id, "session": session})["result"], "SFC_HTTP_LOST_PREVIEW_READ_BACK")
                    self.assertEqual(pending, post("/space-finish-copy/preview", body, headers), "SFC_HTTP_SAME_ID_NO_SECOND_CANDIDATE")
                    changed = copy.deepcopy(body)
                    changed["target"]["retreat"] = 40
                    self.assertIs(post("/space-finish-copy/preview", changed, headers).get("ok"), False, "SFC_HTTP_ID_BINDS_EXACT_BODY")
                    confirm_id = str(uuid.uuid4())
                    text = "space-finish-copy-confirm " + str(candidate["token"])
                    cancel = "space-finish-copy-cancel " + str(candidate["token"])
                    # N4: /api passes this commit (and its cancel) only with the operation id,
                    # the current runtime version and the original session.
                    for label, reply in (("NO_OPERATION_ID", command(text)), ("NO_VERSION", command(text, version=False, requestId=str(uuid.uuid4()), session=session)),
                                         ("OTHER_SESSION", command(text, requestId=str(uuid.uuid4()), session="0" * 32)),
                                         ("EXTRA_FIELD", command(text, requestId=str(uuid.uuid4()), session=session, record={})),
                                         ("TAB", command("space-finish-copy-confirm\t" + str(candidate["token"]), requestId=str(uuid.uuid4()), session=session)),
                                         ("CANCEL_NO_OPERATION_ID", command(cancel))):
                        self.assertIs(reply.get("ok"), False, "SFC_HTTP_API_TERMINAL_GATE_" + label)
                        self.assertEqual(before, command("dump")["text"], "SFC_HTTP_API_TERMINAL_GATE_ZERO_WRITE_" + label)
                    first = command(text, requestId=confirm_id, session=session)
                    self.assertIs(first.get("ok"), True, "SFC_HTTP_CONFIRM: " + json.dumps(first, ensure_ascii=False)[:400])
                    self.assertIs(first["history_changed"], True)
                    self.assertEqual(str(first["transaction_id"]), str(candidate["token"]), "SFC_HTTP_RECEIPT_NAMES_CANDIDATE")
                    self.assertEqual(first["provenance"], candidate["provenance"], "SFC_HTTP_RECEIPT_PROVENANCE")
                    after = command("dump")["text"]
                    self.assertEqual(first, post("/api", {"receipt": confirm_id, "session": session})["result"], "SFC_HTTP_LOST_CONFIRM_READ_BACK")
                    self.assertEqual(first, command(text, requestId=confirm_id, session=session), "SFC_HTTP_SAME_ID_NO_SECOND_COMMIT")
                    self.assertEqual(after, command("dump")["text"], "SFC_HTTP_NO_SECOND_COMMIT_WORLD")
                    self.assertIs(command(text, requestId=str(uuid.uuid4()), session=session).get("ok"), False, "SFC_HTTP_CONSUMED_TOKEN_DEAD")
                    self.assertTrue(command("line undo")["ok"])
                    self.assertEqual(before, command("dump")["text"], "SFC_HTTP_ONE_HISTORY_STEP")
                    self.assertTrue(command("line redo")["ok"])
                    self.assertEqual(after, command("dump")["text"], "SFC_HTTP_REDO_EXACT")
                finally:
                    process.terminate()
                    process.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()
