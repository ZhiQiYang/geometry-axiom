"""W7 actual bridge contract, independent geometry and whole transactions."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest

import test_framing_template as ft
from test_timber_edit import Session
from r03_composition import api
from r03_composition.beam_cases import base_case, beam_case

POLICY = "927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15"
TEMPLATE = {"id": "flat-ceiling", "version": 7, "policyFingerprint": POLICY}


def vertices(g):
    return sorted(tuple(g["origin"][d]+i*g["length"]*g["axes"][0][d]+j*g["A"]*g["axes"][1][d]+k*g["B"]*g["axes"][2][d]
                        for d in range(3)) for i in (0, 1) for j in (0, 1) for k in (0, 1))


class BeamNative(ft.FramingTemplateHarness):
    def read(self):
        result = self.packet("framing-template-read", {"schema": "framing-template-read/7", "boundaryId": 1, "template": TEMPLATE})
        self.assertTrue(result.get("ok"), "W7_NATIVE_ENTRY_AVAILABLE: " + repr(result))
        return result

    def request(self, obstacles=None, **kwargs):
        value = super().request(**kwargs)
        value["template"] = deepcopy(TEMPLATE)
        value["sources"]["obstacles"] = list(self.selected if obstacles is None else obstacles)
        return value

    def setUp(self):
        self.selected = []
        super().setUp()

    def setup_case(self, case):
        self.ok("reset")
        points = " ".join(",".join(map(str, p)) for p in case["room"]["outer"])
        self.ok(f"line surface 1 origin 0 0 {case['ceiling_z']} u +x v +y outline {points}")
        self.seed_sources(threshold=str(case["threshold"]["num"])+"/"+str(case["threshold"]["den"]))
        self.selected = []
        room = case["room"]["outer"]
        xlo, xhi = min(p[0] for p in room), max(p[0] for p in room)
        for obstacle in case["obstacles"]:
            self.assertEqual("beam", obstacle["type"], "fixture only creates formal beam objects")
            r = obstacle["rect"]
            axis = "x" if r[0] <= xlo and r[2] >= xhi else "y"
            k = "xy".index(axis); other = 1-k
            identity = int(obstacle["id"][1:])
            self.ok(f"line beam {identity} along {axis} from {r[k]} to {r[k+2]} at {(r[other]+r[other+2])//2} width {r[other+2]-r[other]} depth {obstacle['top_z']-obstacle['bottom_z']} top {obstacle['top_z']}")
            self.selected.append(obstacle["id"])

    def accept_case(self, case):
        result = self.preview(corner=case["layout"]["corner"], along=case["layout"]["lengthAlong"])
        self.assertTrue(result.get("ok") and result.get("preview", {}).get("valid"), "W7_NATIVE_COMPLETE_CANDIDATE: " + repr(result))
        expected = api.evaluate(case)
        self.assertEqual("geometry_ok", expected["status"], "W7_ORACLE_VALID: " + repr(expected.get("independent_failures")))
        actual = result["preview"]
        self.assertEqual(expected["seams"], actual["seams"], "W7_GLOBAL_SEAM_PHASE")
        self.assertEqual(expected["marks"], actual["marks"], "W7_GLOBAL_JIG_PHASE")
        wanted = [(r["kind"], r["role"], r["axis"], r["rect"], r["length"]) for r in expected["members"]]
        got = [(r["kind"], r["role"], "x" if r["geometry"]["dir"] in ("+u", "-u") else "y", r["rect"], r["length"]) for r in actual["members"]]
        self.assertEqual(wanted, got, "W7_NATIVE_EVERY_MEMBER_ORDERED")
        for row, target in zip(actual["members"], expected["members"]):
            r, z = target["rect"], target["z"]
            expected_vertices = sorted((x, y, h) for x in (r[0], r[2]) for y in (r[1], r[3]) for h in z)
            self.assertEqual(expected_vertices, vertices(row["geometry"]), "W7_NATIVE_EIGHT_VERTICES")
            self.assertEqual((27, 33), (row["A"], row["B"]), "W7_NATIVE_REAL_SECTION")
        self.assertEqual(self.selected, actual["sources"]["obstacles"], "W7_SELECTED_TYPED_OBSTACLES")
        if expected["beam"] is None:
            self.assertIsNone(actual["beam"], "W7_NO_IMPLICIT_BEAM")
        else:
            for key, wire_key in (("projectedRect", "projectedRect"), ("boardIntersects", "panelIntersects"),
                                  ("timberIntersects", "timberIntersects"), ("mode", "mode"), ("components", "components")):
                self.assertIn(wire_key, actual["beam"], "W7_NATIVE_R41_"+key)
                self.assertEqual(expected["beam"][key], actual["beam"][wire_key], "W7_NATIVE_R41_"+key)
            self.assertEqual(case["obstacles"][0]["id"], actual["beam"]["ref"], "W7_FORMAL_BEAM_IDENTITY")
        self.assertTrue(actual["supportComplete"], "W7_NATIVE_R43_COMPLETE")
        return result

    def test_N01_read_has_measured_formal_beams_and_no_default_depth(self):
        case = beam_case(); self.setup_case(case); before = self.snapshot(); read = self.read()
        self.assertEqual("framing-template-read-result/7", read["schema"], "W7_READ_SEVEN")
        self.assertEqual("single-through-beam", read["generator"]["scope"], "W7_BOUNDED_CAPABILITY")
        self.assertEqual([dict(id=20, ref="b20", axis="x", world=dict(min=[0, 1600, 2400], max=[3740, 1700, 2700]))],
                         read["sources"]["beams"], "W7_FORMAL_BEAM_SIX_ENDPOINTS")
        self.assertNotIn("beamDepth", read["generator"]["defaults"], "W7_NO_INVENTED_DEPTH")
        self.assertEqual(before, self.snapshot(), "W7_READ_ZERO_WRITE")

    def test_N02_split_both_axes_and_four_corners_every_member(self):
        for transpose in (False, True):
            for corner in ("min-min", "max-min", "min-max", "max-max"):
                case = beam_case(transpose=transpose); case["layout"]["corner"] = corner
                with self.subTest(transpose=transpose, corner=corner):
                    self.setup_case(case); before = self.snapshot(); pending = self.accept_case(case)
                    self.assertEqual(before, self.snapshot(), "W7_PREVIEW_ZERO_WRITE")
                    self.assertTrue(self.terminal(pending, cancel=True).get("cancelled"), "W7_CANCEL")
                    self.assertEqual(before, self.snapshot(), "W7_CANCEL_ZERO_WRITE")
            for width in (99, 101):
                case = beam_case(lower=1650-width//2, width=width, transpose=transpose)
                with self.subTest(transpose=transpose, odd_width=width):
                    self.setup_case(case); before = self.snapshot(); pending = self.accept_case(case)
                    self.assertTrue(self.terminal(pending, cancel=True).get("cancelled"), "W7_ODD_WIDTH_CANCEL")
                    self.assertEqual(before, self.snapshot(), "W7_ODD_WIDTH_ZERO_WRITE")

    def test_N03_no_beam_is_exact_v2_wire_and_clear_beam_is_exact_v2_geometry(self):
        default_layout = base_case()["layout"]
        members = None
        for corner in ("min-min", "max-min", "min-max", "max-max"):
            for along in ("u", "v"):
                with self.subTest(no_beam_corner=corner, lengthAlong=along):
                    case = base_case(); case["layout"] = dict(corner=corner, lengthAlong=along)
                    self.setup_case(case)
                    current = self.preview(corner=corner, along=along, obstacles=[])
                    self.assertTrue(current.get("ok") and current.get("preview", {}).get("valid"),
                                    "W7_NO_BEAM_V7_CONTROL_VALID: "+repr(current))
                    self.assertEqual(47 if along == "u" else 53, len(current["preview"]["members"]),
                                     "W7_NO_BEAM_MATRIX_MEMBER_COUNT")
                    self.assertTrue(self.terminal(current, cancel=True).get("cancelled"))
                    v2read = self.packet("framing-template-read", dict(schema="framing-template-read/2", boundaryId=1,
                                template=dict(id="flat-ceiling", version=2, policyFingerprint=ft.POLICY_A)))
                    self.assertTrue(v2read.get("ok"), "W7_V2_CONTROL_ENTRY")
                    request = self.request(read=v2read, corner=corner, along=along, obstacles=[])
                    request["template"] = dict(id="flat-ceiling", version=2, policyFingerprint=ft.POLICY_A)
                    del request["sources"]["obstacles"]
                    old = self.packet("framing-template-preview", request)
                    self.assertTrue(old.get("ok"), "W7_V2_CONTROL_VALID")
                    label = corner+"/"+along
                    self.assertEqual(old["preview"]["members"], current["preview"]["members"],
                                     "W7_NO_BEAM_V2_MEMBERS_EXACT: "+label)
                    self.assertEqual(old["preview"]["seams"], current["preview"]["seams"],
                                     "W7_NO_BEAM_V2_SEAMS_EXACT: "+label)
                    self.assertEqual(old["preview"]["marks"], current["preview"]["marks"],
                                     "W7_NO_BEAM_V2_MARKS_EXACT: "+label)
                    if case["layout"] == default_layout:
                        self.assertEqual(old["preview"]["members"], current["preview"]["members"],
                                         "W7_NO_BEAM_NATIVE_V2_EXACT")
                        members = deepcopy(current["preview"]["members"])
                    self.assertTrue(self.terminal(old, cancel=True).get("cancelled"))
        self.assertIsNotNone(members, "W7_NO_BEAM_DEFAULT_CONTROL_CAPTURED")
        for case in (beam_case(bottom=2539, top=2800), beam_case(bottom=2300, top=2500)):
            self.setup_case(case); pending = self.accept_case(case)
            self.assertEqual(members, pending["preview"]["members"], "W7_CLEAR_NATIVE_V2_EXACT")
            self.assertTrue(self.terminal(pending, cancel=True).get("cancelled"))

    def test_N04_layers_and_rule_refusal_are_named_zero_write(self):
        for at in (1464, 1831):
            case = beam_case(lower=at); self.setup_case(case); before = self.snapshot()
            pending = self.accept_case(case)
            self.assertTrue(self.terminal(pending, cancel=True).get("cancelled"), "W7_EXACT_EDGE_ACCEPTED")
            self.assertEqual(before, self.snapshot(), "W7_EXACT_EDGE_ZERO_WRITE")
        for case, code in ((beam_case(bottom=2538, top=2800), "BEAM_LAYER_MISMATCH"),
                           (beam_case(bottom=2499, top=2506), "BEAM_LAYER_MISMATCH"),
                           (beam_case(lower=1465), "BEAM_RULE_CONFLICT"),
                           (beam_case(lower=1832), "BEAM_RULE_CONFLICT")):
            self.setup_case(case); before = self.snapshot(); reply = self.preview()
            self.assertFalse(reply.get("ok"), "W7_NAMED_REJECTION")
            self.assertEqual(code, reply.get("code"), "W7_NAMED_REJECTION: "+repr(reply))
            self.assertNotIn("preview", reply, "W7_NO_PARTIAL_CANDIDATE")
            self.assertEqual(before, self.snapshot(), "W7_REJECT_ZERO_WRITE")

    def test_N05_short_multiple_cross_hole_column_and_bad_source_refused(self):
        cases = [("line beam 20 along x from 1 to 3740 at 1650 width 100 depth 300 top 2700", ["b20"], "BEAM_SCOPE"),
                 ("line beam 21 along x from 0 to 3740 at 850 width 100 depth 300 top 2700", ["b20", "b21"], "BEAM_MULTIPLE"),
                 ("line beam 21 along y from 0 to 3301 at 1650 width 100 depth 300 top 2700", ["b20", "b21"], "BEAM_MULTIPLE"),
                 ("line column 21 at 100 100 size 100 100 z 0 3000", ["b20", "c21"], "BEAM_COMBINATION"),
                 ("line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301 hole 100,100 200,100 200,200 100,200", ["b20"], "BEAM_COMBINATION")]
        for command, obstacles, code in cases:
            self.setup_case(beam_case()); self.ok(command); before = self.snapshot()
            reply = self.preview(obstacles=obstacles)
            self.assertFalse(reply.get("ok"), "W7_UNSUPPORTED_COMBINATION")
            self.assertEqual(code, reply.get("code"), "W7_UNSUPPORTED_COMBINATION: "+repr(reply))
            self.assertEqual(before, self.snapshot(), "W7_COMBINATION_ZERO_WRITE")
        self.setup_case(beam_case()); before = self.snapshot()
        self.assertFalse(self.cmd("line beam 21 along diagonal from 0 to 3740 at 1650 width 100 depth 300 top 2700").get("ok"), "W7_D14_DIAGONAL_NOT_A_FORMAL_BEAM")
        self.assertEqual(before, self.snapshot(), "W7_DIAGONAL_ZERO_WRITE")
        reply = self.preview(obstacles=["b999"])
        self.assertFalse(reply.get("ok"), "W7_FORMAL_SOURCE_REQUIRED")
        self.assertEqual("BEAM_SOURCE", reply.get("code"), "W7_FORMAL_SOURCE_REQUIRED: "+repr(reply))
        self.assertEqual(before, self.snapshot(), "W7_SOURCE_ZERO_WRITE")

    def test_N05a_hole_without_selected_beam_is_named_scope_zero_write(self):
        self.setup_case(base_case())
        self.ok("line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301 hole 100,100 200,100 200,200 100,200")
        before = self.snapshot(); reply = self.preview(obstacles=[])
        self.assertFalse(reply.get("ok"), "W7_HOLE_WITHOUT_BEAM_REJECTED")
        self.assertNotIn("樑與孔", reply.get("error", ""), "W7_HOLE_WITHOUT_BEAM_SCOPE_MESSAGE: "+repr(reply))
        self.assertEqual("UNSUPPORTED_SCOPE", reply.get("code"), "W7_HOLE_WITHOUT_BEAM_SCOPE_CODE: "+repr(reply))
        self.assertIn("無孔矩形", reply.get("error", ""), "W7_HOLE_WITHOUT_BEAM_SCOPE_MESSAGE: "+repr(reply))
        self.assertNotIn("preview", reply, "W7_HOLE_WITHOUT_BEAM_NO_PARTIAL_CANDIDATE")
        self.assertEqual(before, self.snapshot(), "W7_HOLE_WITHOUT_BEAM_ZERO_WRITE")

    def test_N06_unselected_objects_do_not_expand_obstacle_scope(self):
        case = beam_case(); self.setup_case(case)
        self.ok("line column 30 at 10000 10000 size 100 100 z 0 3000")
        self.ok("line beam 30 along x from 10000 to 13740 at 11650 width 100 depth 300 top 2700")
        pending = self.accept_case(case)
        self.assertEqual(["b20"], pending["preview"]["sources"]["obstacles"], "W7_EXPLICIT_OBSTACLE_SCOPE")
        self.assertTrue(self.terminal(pending, cancel=True).get("cancelled"))

    def test_N07_source_revision_change_refuses_old_candidate(self):
        case = beam_case(); self.setup_case(case); pending = self.accept_case(case)
        self.ok("line beam 20 along x from 0 to 3740 at 1651 width 100 depth 300 top 2700")
        before = self.snapshot(); rejected = self.terminal(pending)
        self.assertFalse(rejected.get("ok"), "W7_STALE_SOURCE_REFUSED")
        self.assertEqual(before, self.snapshot(), "W7_STALE_ZERO_WRITE")

    def test_N08_confirm_once_undo_redo_and_native_cold_load(self):
        case = beam_case(); self.setup_case(case); before = self.ok("dump")["text"]
        pending = self.accept_case(case); committed = self.terminal(pending)
        self.assertTrue(committed.get("ok") and committed.get("history_changed"), "W7_CONFIRM_ONE_HISTORY: "+repr(committed))
        after = self.ok("dump")["text"]
        self.assertEqual([m["geometry"] for m in pending["preview"]["members"]], [m["geometry"] for m in self.ok("references")["timbers"]], "W7_COMMIT_SAME_GEOMETRY")
        self.assertFalse(self.terminal(pending).get("ok"), "W7_CONFIRM_ONCE")
        self.ok("line undo"); self.assertEqual(before, self.ok("dump")["text"], "W7_UNDO_WHOLE_GROUP")
        self.ok("line redo"); self.assertEqual(after, self.ok("dump")["text"], "W7_REDO_WHOLE_GROUP")
        saved = self.directory/"beam.scene"; saved.write_text(after)
        cold = Session(self.executable)
        try:
            self.assertTrue(cold.command("loadfile "+str(saved)).get("ok"), "W7_NATIVE_REOPEN")
            self.assertEqual(after, cold.command("dump")["text"], "W7_NATIVE_REOPEN_EXACT")
            read = self.packet("framing-template-read", dict(schema="framing-template-read/7", boundaryId=1, template=TEMPLATE), cold)
            self.assertTrue(read.get("ok"), "W7_NATIVE_REOPEN_READ")
            self.assertEqual(0, read["generatorInvocations"], "W7_REOPEN_NO_REGENERATION")
        finally:
            cold.stop()

    def test_N09_explicit_low_finish_uses_its_real_height(self):
        case = beam_case(); case["ceiling_z"] = 2361; self.setup_case(case)
        pending = self.accept_case(case)
        self.assertEqual("clear", pending["preview"]["beam"]["mode"], "W7_EXPLICIT_LOWER_FINISH")
        self.assertTrue(all(min(p[2] for p in vertices(m["geometry"])) == 2367 for m in pending["preview"]["members"]), "W7_NO_DEFAULT_FINISH_HEIGHT")
        self.assertTrue(self.terminal(pending, cancel=True).get("cancelled"))

    def test_N10_transport_v7_reaches_authoritative_native(self):
        path = ft.ROOT/"geometry-web/framing_template_transport.py"
        spec = importlib.util.spec_from_file_location("w7_transport", path); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        seen = []
        def ask(command):
            seen.append(command)
            return json.dumps(self.cmd(command)).encode()
        request = dict(schema="framing-template-read/7", boundaryId=1, template=TEMPLATE)
        response = json.loads(module.request(json.dumps(request).encode(), ask, mode="read"))
        self.assertTrue(response.get("ok"), "W7_TRANSPORT_READ_SEVEN: "+repr(response))
        self.assertEqual(1, len(seen), "W7_TRANSPORT_NATIVE_ONCE")

    def test_N11_unselected_rc_crossing_a_layer_is_refused_whole_face(self):
        # 未列入的 D13／D14 不猜入障礙集合（D41），但只要依 R41 開區間判式與 int(F)
        # 及板層或角材層有正體積交集，本片就整面具名拒絕，不讓角材穿過未選的 RC。
        cross = "line beam 21 along y from 0 to 3301 at 1700 width 100 depth 300 top 2700"
        column = "line column 21 at 1050 1050 size 100 100 z 0 3000"
        for label, extra, obstacles in (("unselected-b20", [], []),
                                        ("unselected-cross-beam", [cross], ["b20"]),
                                        ("unselected-column", [column], ["b20"])):
            with self.subTest(case=label):
                self.setup_case(beam_case())
                for command in extra:
                    self.ok(command)
                before = self.snapshot(); reply = self.preview(obstacles=obstacles)
                self.assertFalse(reply.get("ok"), "W7_UNSELECTED_RC_REFUSED: "+label+" "+repr(reply.get("preview", {}).get("valid")))
                self.assertEqual("BEAM_UNSELECTED_RC", reply.get("code"), "W7_UNSELECTED_RC_REFUSED: "+repr(reply))
                self.assertNotIn("preview", reply, "W7_UNSELECTED_RC_NO_PARTIAL_CANDIDATE")
                self.assertEqual(before, self.snapshot(), "W7_UNSELECTED_RC_ZERO_WRITE")
        # 對照：未選但只在兩層之外（樑底高於角材頂）或與 F 分離者，不因此拒絕。
        case = beam_case(); self.setup_case(case)
        self.ok("line beam 22 along x from 0 to 3740 at 850 width 100 depth 100 top 2700")
        self.ok("line column 23 at 10000 10000 size 100 100 z 0 3000")
        pending = self.accept_case(case)
        self.assertEqual(["b20"], pending["preview"]["sources"]["obstacles"], "W7_UNSELECTED_CLEAR_RC_ACCEPTED")
        self.assertTrue(self.terminal(pending, cancel=True).get("cancelled"))

    def test_N11a_unselected_rc_layer_and_touch_boundaries(self):
        # 預審 7252042851 必修 2：鎖住單層相交、法向接觸等號、F 邊／角接觸與多根順序。
        # 完成面 2500、板厚 6、角材高 33：板層 (2500,2506)、角材層 (2506,2539)，皆為開區間。
        # line column 的 at 是 AABB 的最小角（D13），房間是 [0,3740]×[0,3301]。
        beam = "line beam %d along x from 0 to 3740 at 850 width 100 depth %d top %d"
        refused = (("plate-only", [beam % (22, 303, 2503)], "W7_UNSELECTED_RC_PLATE_ONLY"),
                   ("timber-only", [beam % (22, 280, 2800)], "W7_UNSELECTED_RC_TIMBER_ONLY"),
                   ("corner-positive-area", ["line column 22 at -50 -50 size 100 100 z 0 3000"], "W7_UNSELECTED_RC_CORNER_AREA"),
                   ("clear-then-crossing", ["line column 23 at 10000 10000 size 100 100 z 0 3000",
                                            beam % (22, 300, 2700)], "W7_UNSELECTED_RC_LATER_ONE"))
        for label, extra, marker in refused:
            with self.subTest(refused=label):
                self.setup_case(beam_case())
                for command in extra:
                    self.ok(command)
                before = self.snapshot(); reply = self.preview(obstacles=["b20"])
                self.assertFalse(reply.get("ok"), marker+": "+label+" 被接受")
                self.assertEqual("BEAM_UNSELECTED_RC", reply.get("code"), marker+": "+repr(reply))
                self.assertNotIn("preview", reply, marker+"_NO_PARTIAL_CANDIDATE")
                self.assertEqual(before, self.snapshot(), marker+"_ZERO_WRITE")
        accepted = (("top-touches-finish", [beam % (22, 300, 2500)], "W7_UNSELECTED_RC_NORMAL_TOUCH_ACCEPTED"),
                    ("bottom-touches-timber-top", [beam % (22, 261, 2800)], "W7_UNSELECTED_RC_NORMAL_TOUCH_ACCEPTED"),
                    ("edge-touches-room", ["line column 22 at 3740 1000 size 100 100 z 0 3000"], "W7_UNSELECTED_RC_PLAN_TOUCH_ACCEPTED"),
                    ("corner-point-touch", ["line column 22 at -100 -100 size 100 100 z 0 3000"], "W7_UNSELECTED_RC_PLAN_TOUCH_ACCEPTED"))
        for label, extra, marker in accepted:
            with self.subTest(accepted=label):
                self.setup_case(beam_case())
                for command in extra:
                    self.ok(command)
                reply = self.preview(obstacles=["b20"])
                self.assertTrue(reply.get("ok") and reply.get("preview", {}).get("valid"), marker+": "+label+" "+repr(reply.get("code"))+" "+repr(reply.get("error")))
                self.assertEqual(["b20"], reply["preview"]["sources"]["obstacles"], marker+"_SCOPE")
                self.assertTrue(self.terminal(reply, cancel=True).get("cancelled"))

    def test_N11b_far_unselected_rc_is_separate_not_a_source_error(self):
        # 終審 7257284491 M1：未選的 RC 與 F 必然分離時，不得因它在本完成面框架下的投影超出 D1
        # 就被當成 BEAM_SOURCE。框架原點放在 +9e7，游離柱放在 -9e7：兩者各自都在 D1（±1e8）內，
        # 但柱的局部 u 是 -1.8e8。同一個遠端框架下，真的伸進 F 的未選柱仍須具名拒絕。
        far = 90000000
        def room(u_axis="+x", v_axis="+y"):
            case = base_case(); self.ok("reset")
            points = " ".join(",".join(map(str, p)) for p in case["room"]["outer"])
            self.ok(f"line surface 1 origin {far} 0 {case['ceiling_z']} u {u_axis} v {v_axis} outline {points}")
            self.seed_sources(threshold=str(case["threshold"]["num"])+"/"+str(case["threshold"]["den"]))
            self.selected = []
            return case
        # u=+y、v=-x 仍是法向朝上的水平框架（u×v=+z），用來驗 U／V 交換後遠端物件落在局部 v 軸。
        for label, axes, column in (("far-column-u-x", ("+x", "+y"), f"line column 23 at {-far} 1000 size 100 100 z 0 3000"),
                                    ("far-column-u-y", ("+y", "-x"), f"line column 23 at {-far} 1000 size 100 100 z 0 3000"),
                                    ("far-beam", ("+x", "+y"), f"line beam 24 along y from 0 to 3301 at {-far+50} width 100 depth 300 top 2700")):
            with self.subTest(accepted=label):
                room(*axes); self.ok(column)
                reply = self.preview(obstacles=[])
                self.assertTrue(reply.get("ok") and reply.get("preview", {}).get("valid"),
                                "W7_UNSELECTED_RC_FAR_SEPARATE_ACCEPTED: "+label+" "+repr(reply.get("code"))+" "+repr(reply.get("error")))
                self.assertEqual([], reply["preview"]["sources"]["obstacles"], "W7_UNSELECTED_RC_FAR_SEPARATE_SCOPE")
                self.assertTrue(self.terminal(reply, cancel=True).get("cancelled"))
        room(); self.ok(f"line column 23 at {far+1050} 1050 size 100 100 z 0 3000")
        before = self.snapshot(); reply = self.preview(obstacles=[])
        self.assertFalse(reply.get("ok"), "W7_UNSELECTED_RC_NEAR_STILL_REFUSED: 遠端框架下伸進 F 的未選柱被接受")
        self.assertEqual("BEAM_UNSELECTED_RC", reply.get("code"), "W7_UNSELECTED_RC_NEAR_STILL_REFUSED: "+repr(reply))
        self.assertNotIn("preview", reply, "W7_UNSELECTED_RC_NEAR_NO_PARTIAL_CANDIDATE")
        self.assertEqual(before, self.snapshot(), "W7_UNSELECTED_RC_NEAR_ZERO_WRITE")

    def test_N12_unshipped_template_pairs_are_refused_by_name(self):
        # L511-2：原生分派以 (id, version) 明列對照；未出貨的 flat-ceiling/3 與撞號的
        # flat-ceiling-rbutt/1 在 read 與 preview 都具名拒絕、零寫入，不落到任何既有生成器。
        case = beam_case(); self.setup_case(case); invocations = self.read()["generatorInvocations"]
        unshipped = (dict(id="flat-ceiling", version=3, policyFingerprint=POLICY),
                     dict(id="flat-ceiling-rbutt", version=1, policyFingerprint=ft.POLICY))
        for template in unshipped:
            label = template["id"]+"/"+str(template["version"])
            for schema in ("framing-template-read/"+str(template["version"]), "framing-template-read/7"):
                with self.subTest(read=label, schema=schema):
                    before = self.snapshot()
                    reply = self.packet("framing-template-read", dict(schema=schema, boundaryId=1, template=template))
                    self.assertFalse(reply.get("ok"), "W7_NATIVE_TEMPLATE_DISPATCH: "+label+" "+repr(reply))
                    self.assertEqual("SCHEMA", reply.get("code"), "W7_NATIVE_TEMPLATE_DISPATCH: "+repr(reply))
                    self.assertNotRegex(reply.get("error", ""), r"framing-template-read/\d", "W7_NATIVE_TEMPLATE_DISPATCH_MESSAGE: 未列組合的診斷不得指向某個已出貨版本 "+repr(reply))
                    self.assertIn("未列出", reply.get("error", ""), "W7_NATIVE_TEMPLATE_DISPATCH_MESSAGE: "+repr(reply))
                    self.assertEqual(before, self.snapshot(), "W7_NATIVE_TEMPLATE_DISPATCH_ZERO_WRITE")
            # 兩種來源形狀都送：帶 obstacles（/7 形狀）與不帶（/1、/2 形狀，且 World 無樑），
            # 只比版本的查表會把 rbutt/1 的後者接到 flat-ceiling/1 生成器。
            for shape, world in (("with-obstacles", beam_case()), ("without-obstacles", base_case())):
                with self.subTest(preview=label, shape=shape):
                    self.setup_case(world)
                    request = self.request(); request["template"] = dict(template)
                    if shape == "without-obstacles":
                        del request["sources"]["obstacles"]
                    before = self.snapshot(); reply = self.packet("framing-template-preview", request)
                    self.assertFalse(reply.get("ok"), "W7_NATIVE_TEMPLATE_DISPATCH: "+label+" "+shape+" "+repr(reply.get("code")))
                    self.assertEqual("SCHEMA", reply.get("code"), "W7_NATIVE_TEMPLATE_DISPATCH: "+repr(reply))
                    self.assertNotIn("preview", reply, "W7_NATIVE_TEMPLATE_DISPATCH_NO_CANDIDATE")
                    self.assertEqual(before, self.snapshot(), "W7_NATIVE_TEMPLATE_DISPATCH_ZERO_WRITE")
        self.assertEqual(invocations, self.read()["generatorInvocations"], "W7_NATIVE_TEMPLATE_DISPATCH_NO_GENERATOR")

if __name__ == "__main__":
    unittest.main()
