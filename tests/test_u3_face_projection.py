"""U3: native read model for source-face and derived-host skeleton overlays.

These are independent, exact geometry oracles: no browser pixel measurements and
no call to the product's footprint/projection helpers. The browser consumes the
returned rectangles; D3 source coordinates do not depend on another placement.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from tests import test_panel_fill_host as hosts
from tests import test_framing_template as framing


class U3FaceProjection(unittest.TestCase):
    setUpClass = classmethod(hosts.PanelFillHost.setUpClass.__func__)
    setUp = hosts.PanelFillHost.setUp
    command = hosts.PanelFillHost.command
    load_text = hosts.PanelFillHost.load_text
    read = hosts.PanelFillHost.read
    snapshot = hosts.PanelFillHost.snapshot
    preview = hosts.PanelFillHost.preview
    apply = hosts.PanelFillHost.apply
    seed = hosts.PanelFillHost.seed
    host = hosts.PanelFillHost.host
    region = hosts.PanelFillHost.region
    current_host = hosts.PanelFillHost.current_host
    timbers = hosts.PanelFillHost.timbers

    def ok(self, command):
        result = self.command(command)
        self.assertTrue(result.get("ok"), "U3_FIXTURE: " + repr((command, result)))
        return result

    def host_row(self, identifier=10, command=None):
        result = (command or self.command)("surfaces")
        self.assertTrue(result.get("ok"), result)
        row = next(item for item in result["surfaces"] if item["id"] == identifier)
        self.assertIsInstance(row.get("timbers"), list, "U3_NATIVE_MEMBER_VIEW_AVAILABLE")
        return row

    def lower(self, side):
        # At the same source e0, a reflected host needs -u to keep A inward.
        key = json.dumps([["e0", 0, 1]], separators=(",", ":")).encode().hex()
        self.ok("line timber 1 27 30 role boundary")
        self.ok("line place 1 on 10 at-face key-hex:" + key + (" +u" if side == 1 else " -u") + " +n")

    def test_U3_source_and_host_exact_rectangles_both_sides(self):
        for side in (1, -1):
            with self.subTest(side=side):
                self.host(side)
                self.lower(side)
                row = self.host_row()
                expected = [{"id": 1, "role": "boundary", "length": 1000,
                             "A": 27, "B": 30,
                             "rect": [0, 0, 1000, 27] if side == 1 else [0, -27, 1000, 0],
                             "sourceRect": [0, 0, 1000, 27]}]
                self.assertEqual(expected, row["timbers"], "U3_NATIVE_R41_SOURCE_AND_HOST_EXACT")
                self.assertEqual((1, 1, 8), (row["fillId"], row["finishId"], row["sourceBoundaryId"]),
                                 "U3_NATIVE_FORMAL_SOURCE_CHAIN")

    def test_U3_source_uv_does_not_choose_an_ordinary_placement(self):
        self.host(-1)
        value = self.read()["state"]["finishSurfaces"][0]
        frame = {"origin": [301, -150, 2700], "U": "+Y", "V": "+Z", "N": "+X"}
        self.apply([{"op": "put-finish-surface", "value": {
            "id": 1, "name": value["name"], "boundaryId": 8, "frame": frame,
            "structureSide": -1, "obstacles": []}}])
        self.lower(-1)
        self.ok("line placement 30 on boundary 8 origin 700 800 900 u +x v +y")
        self.ok("line placement 31 on boundary 8 origin -400 500 -600 u +z v +x")
        row = self.host_row()
        self.assertEqual([292, -150, 2700], row["origin"], "U3_NATIVE_OFFSET_FINISH_FRAME")
        self.assertEqual([0, 0, 1000, 27], row["timbers"][0]["sourceRect"],
                         "U3_NATIVE_SOURCE_IS_BOUNDARY_LOCAL_NOT_FIRST_PLACEMENT")
        self.assertEqual([0, -27, 1000, 0], row["timbers"][0]["rect"],
                         "U3_NATIVE_HOST_UV_NOT_WORLD_XY")

    def test_U3_membership_and_dimensions_are_native_and_typed(self):
        self.host()
        self.timbers()
        self.ok("line timber 99 20 30 role primary")
        self.ok("line surface 20 origin 0 0 9 u +x v +y outline 0,0 1000,0 1000,300 0,300")
        self.ok("line timber 88 27 30 role boundary")
        self.ok("line place 88 on 20 at-face e0 +u +n")
        row = self.host_row()
        self.assertEqual([1, 2, 3], [member["id"] for member in row["timbers"]],
                         "U3_NATIVE_EXACT_HOST_MEMBERSHIP")
        expected = {1: ("boundary", 1000, 27, 30, [0, 0, 1000, 27]),
                    2: ("boundary", 1000, 27, 30, [0, 273, 1000, 300]),
                    3: ("primary", 246, 30, 30, [90, 27, 120, 273])}
        for member in row["timbers"]:
            role, length, width, depth, rect = expected[member["id"]]
            self.assertEqual((role, length, width, depth, rect, rect),
                             tuple(member[key] for key in ("role", "length", "A", "B", "rect", "sourceRect")),
                             "U3_NATIVE_EVERY_MEMBER_DIMENSION_AND_FOOTPRINT")

    def test_U3_read_preserves_definition_revision_and_undo(self):
        self.host()
        self.timbers()
        before = self.snapshot()
        first = self.host_row()
        for _ in range(3):
            self.assertEqual(first, self.host_row(), "U3_NATIVE_REPEAT_READ_IDENTICAL")
        self.assertEqual(before, self.snapshot(), "U3_NATIVE_READ_ZERO_WRITE")
        self.ok("line undo")
        self.assertEqual([1, 2], [member["id"] for member in self.host_row()["timbers"]],
                         "U3_NATIVE_UNDO_DROPS_UNPLACED_MEMBER")
        self.ok("line redo")
        self.assertEqual(first, self.host_row(), "U3_NATIVE_REDO_REBUILDS_VIEW")

    def test_U3_empty_domain_has_no_invented_members(self):
        self.region(extra="beam 20 along x from -10 to 110 at 50 width 120 depth 30 top 39\n",
                    obstacles=["b20"])
        row = self.host_row()
        self.assertEqual([], row["components"], "U3_NATIVE_EMPTY_DOMAIN")
        self.assertEqual([], row["timbers"], "U3_NATIVE_EMPTY_MEMBERS")

    def test_U3_measure_edges_include_every_component_and_hole(self):
        fixtures = [
            ("", [], 1, 4, [100, 100, 100, 100]),
            ("beam 20 along x from 20 to 40 at 30 width 20 depth 30 top 39\n",
             ["b20"], 1, 8, [20, 20, 20, 20, 100, 100, 100, 100]),
            ("beam 20 along x from 40 to 60 at 50 width 120 depth 30 top 39\n",
             ["b20"], 2, 8, [40, 40, 40, 40, 100, 100, 100, 100]),
            ("beam 20 along x from -10 to 110 at 50 width 120 depth 30 top 39\n",
             ["b20"], 0, 0, []),
        ]
        for extra, obstacles, components, count, lengths in fixtures:
            with self.subTest(components=components, edges=count):
                self.region(extra=extra, obstacles=obstacles)
                row = self.host_row()
                self.assertIsInstance(row.get("measureEdges"), list, "U3_NATIVE_MEASURE_VIEW_AVAILABLE")
                edges = row["measureEdges"]
                self.assertEqual(count, len(edges), "U3_NATIVE_ALL_COMPONENT_AND_HOLE_EDGES")
                self.assertEqual(lengths, sorted(edge["length"] for edge in edges), "U3_NATIVE_EDGE_LENGTH_EXACT")
                self.assertEqual(components, len({edge["component"] for edge in edges}),
                                 "U3_NATIVE_MEASURE_COMPONENT_IDENTITY")
                for edge in edges:
                    component = row["components"][edge["component"]]
                    loop = component["outline"] if edge["hole"] == -1 else component["holes"][edge["hole"]]
                    start, end = loop[edge["edge"]], loop[(edge["edge"] + 1) % len(loop)]
                    self.assertEqual((start, end), (edge["start"], edge["end"]), "U3_NATIVE_MEASURE_EDGE_ENDPOINTS")
                    self.assertTrue(edge["key"], "U3_NATIVE_MEASURE_FORMAL_EDGE_KEY")

    # #527 P527-3: a host whose members, edges or typed keys cannot all be derived
    # must say so; it may never publish a truncated array or key:null as complete.
    def complete_or_unverifiable(self, row, member_ids, edge_count):
        state = row.get("readModel")
        self.assertIn(state, ("complete", "unverifiable"), "U3_NATIVE_READ_MODEL_STATE_DECLARED")
        if state == "unverifiable":
            self.assertIn(row.get("readError"), ("member-footprint", "edge-segment", "edge-key"),
                          "U3_NATIVE_UNVERIFIABLE_NAMES_CAUSE")
            for field in ("components", "timbers", "measureEdges"):
                self.assertNotIn(field, row, "U3_NATIVE_UNVERIFIABLE_PUBLISHES_NO_PARTIAL_" + field.upper())
            return
        self.assertEqual(member_ids, sorted(t["id"] for t in row["timbers"]), "U3_NATIVE_COMPLETE_HAS_EVERY_MEMBER")
        keys = [json.dumps(edge["key"], sort_keys=True) for edge in row["measureEdges"]]
        self.assertEqual(edge_count, len(keys), "U3_NATIVE_COMPLETE_HAS_EVERY_EDGE")
        self.assertTrue(all(edge["key"] for edge in row["measureEdges"]), "U3_NATIVE_COMPLETE_HAS_NO_NULL_KEY")
        self.assertEqual(len(keys), len(set(keys)), "U3_NATIVE_COMPLETE_KEYS_UNIQUE")

    def test_U3_read_model_is_complete_or_explicitly_unverifiable(self):
        with self.subTest(case="member"):
            self.host(1)
            self.lower(1)
            row = self.command("surfaces")["surfaces"]
            self.complete_or_unverifiable(next(r for r in row if r["id"] == 10), [1], 4)
        with self.subTest(case="hole-edges"):
            self.region(extra="beam 20 along x from 20 to 40 at 30 width 20 depth 30 top 39\n", obstacles=["b20"])
            row = self.command("surfaces")["surfaces"]
            self.complete_or_unverifiable(next(r for r in row if r["id"] == 10), [], 8)

    def test_U3_R03_confirm_undo_redo_and_cold_definition_replay(self):
        case = framing.FramingTemplateHarness("runTest")
        case.executable = self.binary
        case.setUp()
        self.addCleanup(case.doCleanups)
        before = case.ok("dump")["text"]
        pending = case.accepted()
        self.assertTrue(case.terminal(pending)["ok"])
        surfaces = case.ok("surfaces")["surfaces"]
        host = next(row for row in surfaces if row.get("derived"))
        row = self.host_row(host["id"], case.cmd)
        self.assertEqual(len(pending["preview"]["members"]), len(row["timbers"]),
                         "U3_NATIVE_R03_ALL_CONFIRMED_MEMBERS")
        expected = sorted((member["length"], member["role"], member["rect"])
                          for member in pending["preview"]["members"])
        actual = sorted((member["length"], member["role"], member["sourceRect"])
                        for member in row["timbers"])
        self.assertEqual(expected, actual, "U3_NATIVE_R03_EXACT_CONFIRMED_RECTANGLES")
        saved = case.ok("dump")["text"]
        case.ok("line undo")
        self.assertEqual(before, case.ok("dump")["text"], "U3_NATIVE_R03_SINGLE_UNDO")
        self.assertFalse(any(item.get("derived") for item in case.ok("surfaces")["surfaces"]),
                         "U3_NATIVE_R03_UNDO_NO_OVERLAY")
        case.ok("line redo")
        self.assertEqual(row, self.host_row(host["id"], case.cmd), "U3_NATIVE_R03_REDO_EXACT")
        self.load_text(saved, "u3-cold.scene")
        self.assertEqual(row, self.host_row(host["id"]), "U3_NATIVE_COLD_REPLAY_EXACT")


if __name__ == "__main__":
    unittest.main()
