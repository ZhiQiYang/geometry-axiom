"""H3 native saved-space framing; geometry comes from real native binaries."""
from copy import deepcopy
import itertools
import json
import os
from pathlib import Path
import sys
import subprocess
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "geometry-web", ROOT / "geometry-core"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
from tests import binaries
from tests import test_panel_fill_host as hosts
from tests import test_panel_fill_layout as fills
import model_update as update
import space_modeling as sm
import modeling
from modeling import ModelError, canonical_bytes
from geometry_app.model_sources import _decode_native_candidate

FRAME = {"origin": [17, -31, 2101], "U": "+X", "V": "+Y", "N": "+Z"}
PLAIN = ("boundary 8 outline 0,0 1000,0 1000,300 0,300 kind room_plan\n"
         "placement 8 on boundary 8 origin 17 -31 2101 u +x v +y\n")

def request(source, ids=None, placement=8):
    result = {"mode": "plan", "base_scene": source, "placement_id": placement,
              "settings": {"bottom": 0, "height": 3000, "edges": [0, 1, 2, 3],
                           "floor": "boundary", "ceiling": "boundary", "holes": "none",
                           "wall_thickness": None}, "obstacles": []}
    if ids is not None:
        result["timbers"] = [{"kind": "timber", "id": i} for i in ids]
    return result

def corners(geometry):
    """Independent D7 eight-corner oracle, without native mesh face reuse."""
    sizes = [geometry["length"], geometry["A"], geometry["B"]]
    return sorted([[geometry["origin"][axis] +
                    sum(bits[k]*sizes[k]*geometry["axes"][k][axis] for k in range(3))
                    for axis in range(3)] for bits in itertools.product((0, 1), repeat=3)])

def r29_box_mesh(geometry, selected):
    """Independent R29 oracle for one box root in a request selecting `selected`.

    R29 (公理層.md 2412/2413/2416): one request shares one X/Y/Z cut grid taken
    from every vertex of the selected closure; each root is still evaluated on
    its own. A box surface is cut into the grid-aligned rectangles (2415), each
    split into two triangles (2418). Returns (sorted surface grid points,
    triangle count). The selected timber roots here carry no other geometry in
    their closure; the single-root case in the caller pins that down.
    """
    own = corners(geometry)
    lo = [min(p[a] for p in own) for a in range(3)]
    hi = [max(p[a] for p in own) for a in range(3)]
    cuts = [sorted({p[a] for g in selected for p in corners(g)} | {lo[a], hi[a]}) for a in range(3)]
    axes = [[c for c in cuts[a] if lo[a] <= c <= hi[a]] for a in range(3)]
    points = sorted([x, y, z] for x, y, z in itertools.product(*axes)
                    if x in (lo[0], hi[0]) or y in (lo[1], hi[1]) or z in (lo[2], hi[2]))
    k = [len(axis) - 1 for axis in axes]
    return points, 4*(k[0]*k[1] + k[1]*k[2] + k[0]*k[2])

def world_bounds(points):
    return {"min": [min(p[a] for p in points) for a in range(3)],
            "max": [max(p[a] for p in points) for a in range(3)]}

class H3SpaceSkeleton(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        hosts.PanelFillHost.setUpClass()
        cls.bridge = hosts.PanelFillHost.binary
        info = binaries.inspect_one(binaries.BY_NAME["model-base"], path=os.environ.get("GEOMETRY_MODEL_BASE"))
        if info.state != "fresh":
            raise RuntimeError("Fresh official model-base required: " + info.reason)
        cls.base = str(info.path)
        cls.native = {"base_executable": cls.base, "bridge_executable": cls.bridge}

    def fixture(self, side=1, *, with_timbers=True):
        case = hosts.PanelFillHost()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.host(side)
        value = case.read()["state"]["finishSurfaces"][0]
        definition = {k: value[k] for k in ("id", "name", "boundaryId", "structureSide", "obstacles")}
        case.apply([fills.put({**definition, "frame": deepcopy(FRAME)})])
        self.assertTrue(case.command("line placement 8 on boundary 8 origin 17 -31 2101 u +x v +y")["ok"])
        if with_timbers:
            case.timbers()
        return case

    def preview(self, source, ids=None, placement=8):
        try:
            return sm.preview(request(source, ids, placement), base_executable=self.base)
        except ModelError as error:
            self.fail("H3_SPACE_NATIVE_PRODUCER: " + str(error))

    def record(self, source=PLAIN, ids=None):
        inputs = request(source, ids)
        result = self.preview(source, ids)
        return {"id": "h3-existing-space", "name": "既有空間", "created_at": "2026-12-02T00:00:00Z",
                "source": {"kind": "scene", "placement_id": 8, "boundary_id": 8,
                           "scene_hash": result["source_sha256"]}, "input": inputs, "result": result}

    def update_request(self, record, scene, ids):
        return {"record": deepcopy(record), "current_scene": scene,
                "selection": {"placement_id": 8, "boundary_id": 8, "edges": [0, 1, 2, 3],
                              "obstacles": [], "timbers": [{"kind": "timber", "id": i} for i in ids],
                              "profile_runs": [], "projection": None}}

    def prepare(self, data):
        try:
            return update.prepare_update(data, **self.native)
        except ModelError as error:
            self.fail("H3_SPACE_EXPLICIT_REBUILD: " + str(error))

    def test_native_world_bounds_and_source_scope_both_sides(self):
        for side in (1, -1):
            with self.subTest(side=side):
                case = self.fixture(side)
                before = case.snapshot()
                refs = case.command("references")
                self.assertEqual(3, len(refs["timbers"]), "H3_SPACE_REAL_MEMBER_COUNT")
                for timber in refs["timbers"]:
                    g = timber["geometry"]
                    self.assertEqual(10, g["surface"], "H3_SPACE_TRUE_HOST_ID")
                    self.assertEqual(8, g.get("sourceBoundaryId"), "H3_SPACE_NATIVE_SOURCE_BOUNDARY")
                    self.assertEqual([8], g.get("sourcePlacementIds"), "H3_SPACE_NATIVE_SOURCE_SCOPE")
                    self.assertEqual(world_bounds(corners(g)), g.get("worldBounds"), "H3_SPACE_NATIVE_WORLD_BOUNDS")
                self.assertEqual(before, case.snapshot(), "H3_SPACE_NATIVE_READ_ZERO_WRITE")

    def test_native_mesh_vertices_dimensions_and_whole_package_replay(self):
        for side in (1, -1):
            with self.subTest(side=side):
                case = self.fixture(side)
                before = case.snapshot()
                refs = case.command("references")
                result = self.preview(before[0], [1, 2, 3])
                self.assertTrue(result["ok"], "H3_SPACE_COMPLETE_PREVIEW")
                self.assertEqual("geometry-axiom-space-panel-fill", result["timbers"]["manifest"]["generator"]["name"],
                                 "H3_SPACE_EXPLICIT_PRODUCER_NAME")
                objects = result["timbers"]["derived"]["objects"]
                self.assertEqual([{"kind": "timber", "id": i} for i in (1, 2, 3)],
                                 [o["root"] for o in objects], "H3_SPACE_TYPED_ROOTS_EXACT")
                volume = 0
                selected = [timber["geometry"] for timber in refs["timbers"]]
                cut_by_others = 0
                for timber, obj in zip(refs["timbers"], objects):
                    g = timber["geometry"]
                    points, triangles = r29_box_mesh(g, selected)
                    self.assertEqual(points, sorted(obj["vertices_mm"]), "H3_SPACE_R29_SHARED_GRID_VERTICES")
                    self.assertEqual(triangles, len(obj["triangles"]), "H3_SPACE_R29_SHARED_GRID_TRIANGLES")
                    self.assertTrue(all(p in obj["vertices_mm"] for p in corners(g)), "H3_SPACE_NATIVE_CORNERS_KEPT")
                    cut_by_others += triangles > 12
                    volume += g["length"]*g["A"]*g["B"]
                # The fixture's two boundary members span the primary member's
                # x range, so the shared grid must visibly cut them.
                self.assertEqual(2, cut_by_others, "H3_SPACE_R29_OTHER_ROOTS_CUT_BOXES")
                # Unselected roots never join the grid (MODELING-CONTRACT 5).
                alone = self.preview(before[0], [1])["timbers"]["derived"]["objects"]
                g = refs["timbers"][0]["geometry"]
                self.assertEqual((corners(g), 12), (sorted(alone[0]["vertices_mm"]), len(alone[0]["triangles"])),
                                 "H3_SPACE_R29_UNSELECTED_ROOTS_EXCLUDED")
                self.assertEqual(str(volume), result["summary"]["timber_volume_mm3"], "H3_SPACE_DIMENSIONS_VOLUME_EXACT")
                for name in update.PACKAGES:
                    package = result.get(name)
                    if package is not None:
                        self.assertEqual(package, modeling.verify_package(package, base_executable=self.base),
                                         "H3_SPACE_WHOLE_PACKAGE_REPLAY")
                self.assertEqual(before, case.snapshot(), "H3_SPACE_PREVIEW_ZERO_WRITE")

    def test_legacy_gate_and_new_producer_cannot_be_relabelled(self):
        case = self.fixture()
        source = case.command("dump")["text"]
        definitions = {"base_scene": source, "extensions": []}
        selection = {"roots": [{"kind": "timber", "id": 1}], "role": "geometry",
                     "target": "solid-set", "allow_partial": False}
        with self.assertRaises(ModelError) as caught:
            modeling.build_package(definitions, selection, base_executable=self.base)
        self.assertEqual("CAPABILITY", caught.exception.code, "H3_SPACE_LEGACY_PRODUCER_REFUSES")
        package = self.preview(source, [1])["timbers"]
        changed = deepcopy(package)
        changed["manifest"]["generator"] = dict(modeling.GENERATOR)
        with self.assertRaises(ModelError) as caught:
            modeling.verify_package(changed, base_executable=self.base)
        self.assertEqual("CAPABILITY", caught.exception.code, "H3_SPACE_NO_GENERATOR_RELABEL")
        changed = deepcopy(package)
        changed["manifest"]["capabilities"].remove("panel-fill/1")
        with self.assertRaises(ModelError):
            modeling.verify_package(changed, base_executable=self.base)

    def test_local_box_mesh_retains_global_capacity_and_definition_checks(self):
        case = self.fixture()
        definitions = {"base_scene": case.command("dump")["text"], "extensions": []}
        self.preview(definitions["base_scene"], [1])
        selection = {"roots": [{"kind": "timber", "id": i} for i in (1, 2, 3)],
                     "role": "geometry", "target": "solid-set", "allow_partial": True}
        with self.assertRaises(ModelError) as caught:
            modeling.build_package(definitions, selection, space_panel_fill=True,
                                   base_executable=self.base, max_cells=1)
        self.assertEqual("CAPACITY", caught.exception.code, "H3_SPACE_GLOBAL_CAPACITY_NOT_BYPASSED")
        self.assertEqual("UNSUPPORTED", caught.exception.status, "H3_SPACE_CAPACITY_NOT_PARTIAL")
        definitions["extensions"] = [{"kind": "composition", "id": 90, "op": "UNION",
                                      "inputs": [{"kind": "placement", "id": 8}]}]
        with self.assertRaises(ModelError) as caught:
            modeling.build_package(definitions, selection, space_panel_fill=True,
                                   base_executable=self.base)
        self.assertEqual("INVALID", caught.exception.status, "H3_SPACE_UNSELECTED_INVALID_STILL_REJECTS")

    def test_compact_source_transport_preserves_every_node_edge_and_gate(self):
        case = self.fixture()
        source = case.command("dump")["text"].encode()
        path = case.directory / "h3-complete-source.scene"
        path.write_bytes(source)
        envelopes = []
        candidates = []
        for compact, flag in ((False, "--neutral-sources"), (True, "--space-sources")):
            reply = subprocess.run([self.base, flag, str(path)], capture_output=True, timeout=20)
            self.assertEqual(0, reply.returncode, "H3_SPACE_NATIVE_TRANSPORT_AVAILABLE")
            envelopes.append(json.loads(reply.stdout))
            options = {"compact_sources": True} if compact else {}
            candidates.append(_decode_native_candidate(reply.stdout, source_bytes=source,
                execution_identity=("h3-same-process",), snapshot_check=lambda value: None,
                **options))
        old, new = (value["neutralSources"] for value in envelopes)
        for field in ("candidate", "coverage", "providers", "nodes", "roots"):
            self.assertEqual(old[field], new[field], "H3_SPACE_COMPACT_COMPLETE_" + field)
        kinds = ("value-required", "definition-required", "evaluate-before")
        expanded = [{"consumer": new["nodes"][edge[0]]["ref"],
                     "source": new["nodes"][edge[1]]["ref"], "kind": kinds[edge[2]]}
                    for edge in new["edges"]]
        self.assertEqual(old["edges"], expanded, "H3_SPACE_COMPACT_EVERY_ORDERED_EDGE")
        self.assertEqual(candidates[0], candidates[1], "H3_SPACE_COMPACT_SAME_TYPED_CANDIDATE")
        for malformed in ([True, 0, 0], [-1, 0, 0], [0, len(new["nodes"]), 0], [0, 0, 3], [0, 0]):
            changed = deepcopy(envelopes[1])
            changed["neutralSources"]["edges"][0] = malformed
            with self.subTest(malformed=malformed), self.assertRaises(ModelError) as caught:
                _decode_native_candidate(canonical_bytes(changed), source_bytes=source,
                    execution_identity=("h3-same-process",), snapshot_check=lambda value: None,
                    compact_sources=True)
            self.assertEqual("BASE_SOURCE_PROTOCOL", caught.exception.code, "H3_SPACE_COMPACT_BAD_EDGE_REJECTS")
        with self.assertRaises(ModelError):
            _decode_native_candidate(canonical_bytes(envelopes[1]), source_bytes=source,
                execution_identity=("h3-same-process",), snapshot_check=lambda value: None)

    def test_one_preview_source_reuse_invalidates_content_runtime_and_scope(self):
        try:
            from modeling.base import space_source_session, load_candidate
            from geometry_woodworking.model_policy import SpacePanelFillModelProvider
        except ImportError:
            self.fail("H3_SPACE_BOUNDED_SOURCE_SESSION_REQUIRED")
        from geometry_app import model_native
        case = self.fixture()
        source = case.command("dump")["text"]
        provider = SpacePanelFillModelProvider()
        def load(text):
            return load_candidate(text, self.base, provider=provider)
        with space_source_session():
            first = load(source)
            self.assertIs(first, load(source), "H3_SPACE_SAME_BYTES_REUSE_IMMUTABLE_CANDIDATE")
            exposed = first.legacy_snapshot
            exposed["solids"].clear()
            self.assertEqual(3, len(load(source).legacy_snapshot["solids"]), "H3_SPACE_SNAPSHOT_COPY_CANNOT_POISON_REUSE")
            with mock.patch.object(model_native, "_execution_identity", return_value=("different-runtime",)):
                changed_runtime = load(source)
                self.assertIsNot(first, changed_runtime, "H3_SPACE_RUNTIME_CHANGE_INVALIDATES_REUSE")
            changed = load(source + "spec h3_stamp 17\n")
            self.assertNotEqual(first.source_hash, changed.source_hash, "H3_SPACE_CONTENT_CHANGE_INVALIDATES_REUSE")
            self.assertNotEqual(first.canonical_snapshot, changed.canonical_snapshot, "H3_SPACE_NEW_CONTENT_ACTUALLY_EVALUATED")
            restored = load(source)
            self.assertIsNot(first, restored, "H3_SPACE_ONE_ENTRY_EVICTS_OLD_CONTENT")
            self.assertEqual(first.canonical_snapshot, restored.canonical_snapshot, "H3_SPACE_REEVALUATED_CONTENT_EXACT")
        with space_source_session():
            self.assertIsNot(restored, load(source), "H3_SPACE_NEXT_PREVIEW_HAS_NO_SHARED_CACHE")

    def test_existing_snapshot_and_explicit_whole_record_replacement(self):
        record = self.record()
        old_bytes = canonical_bytes(record)
        self.assertIsNone(record["result"].get("timbers"), "H3_SPACE_OLD_SNAPSHOT_ZERO")
        case = self.fixture()
        source = case.command("dump")["text"]
        before = case.snapshot()
        data = self.update_request(record, source, [1, 2, 3])
        data_bytes = canonical_bytes(data)
        candidate = self.prepare(data)
        self.assertEqual(data_bytes, canonical_bytes(data), "H3_SPACE_UPDATE_INPUT_ZERO_WRITE")
        self.assertEqual(old_bytes, canonical_bytes(record), "H3_SPACE_OLD_SNAPSHOT_NOT_LIVE_MIXED")
        changed = candidate["record"]
        for field in ("id", "name", "created_at"):
            self.assertEqual(record[field], changed[field], "H3_SPACE_UPDATE_RETAINS_MODEL_IDENTITY")
        self.assertEqual(3, len(changed["result"]["timbers"]["derived"]["objects"]), "H3_SPACE_EXISTING_REBUILD_HAS_FRAMING")
        self.assertEqual(changed["source"]["scene_hash"], changed["result"]["source_sha256"], "H3_SPACE_COMPLETE_SOURCE_SNAPSHOT")
        self.assertNotEqual(record["source"]["scene_hash"], changed["source"]["scene_hash"], "H3_SPACE_ACTUAL_CURRENT_SOURCE")
        self.assertEqual(before, case.snapshot(), "H3_SPACE_REBUILD_ZERO_LIVE_WRITE")
        same = self.prepare(self.update_request(changed, source, [1, 2, 3]))
        self.assertEqual(changed, same["record"], "H3_SPACE_UPDATED_RECORD_REPLAY_EXACT")

    def test_no_selection_never_adds_live_framing(self):
        record = self.record()
        case = self.fixture()
        source = case.command("dump")["text"]
        before = canonical_bytes(record)
        result = self.prepare(self.update_request(record, source, []))
        self.assertNotIn("timbers", result["record"]["input"], "H3_SPACE_NO_IMPLICIT_TIMBER_SELECTION")
        self.assertIsNone(result["record"]["result"].get("timbers"), "H3_SPACE_UNSELECTED_FRAMING_ABSENT")
        self.assertEqual(before, canonical_bytes(record), "H3_SPACE_ORIGINAL_STAYS_UNTOUCHED")

    def test_wrong_source_refused_without_writing(self):
        case = self.fixture()
        self.assertTrue(case.command("line boundary 9 outline 0,0 1000,0 1000,300 0,300 kind room_plan")["ok"])
        self.assertTrue(case.command("line placement 9 on boundary 9 origin 17 -31 2101 u +x v +y")["ok"])
        before = case.snapshot()
        try:
            sm.preview(request(before[0], [1], 9), base_executable=self.base)
        except ModelError as error:
            self.assertEqual("SPACE_TIMBERS", error.code, "H3_SPACE_UNRELATED_SOURCE_REJECTS")
        else:
            self.fail("H3_SPACE_UNRELATED_SOURCE_REJECTS")
        self.assertEqual(before, case.snapshot(), "H3_SPACE_REJECT_ZERO_WRITE")

    def test_derived_host_counts_in_capacity_precheck(self):
        case = self.fixture(with_timbers=False)
        data = {"base_scene": case.command("dump")["text"], "specs": []}
        declarations = sm.Declarations(data)
        self.assertEqual({8, 10}, declarations.placements, "H3_SPACE_CAPACITY_COUNTS_DERIVED_HOST")
        with self.assertRaises(ModelError) as caught:
            declarations.check_plan_capacity(sm.MAX_FACES - 1, 0, False)  # 2 + 95 > 96 (A4)
        self.assertEqual("SPACE_CAPACITY", caught.exception.code, "H3_SPACE_CAPACITY_REFUSES_EARLY")

    def test_support_graph_preserves_complete_chain_and_edge_key(self):
        case = self.fixture()
        try:
            nodes, edges, known = update._graph(case.command("dump")["text"], self.bridge)
        except ModelError as error:
            self.fail("H3_SPACE_DERIVED_GRAPH_COMPLETE: " + str(error))
        placement = next(k for k, n in nodes.items() if n["kind"] == "placement" and n["id"] == "10")
        chain = placement
        for kind, field in (("panel-fill", "fill"), ("finish-surface", "finish"), ("boundary", "boundary")):
            links = [e for e in edges[chain] if e["active"] and e["relation"] == "position" and e["field"] == field]
            self.assertEqual(1, len(links), "H3_SPACE_DERIVED_GRAPH_CHAIN_" + field)
            chain = links[0]["to"]
            self.assertEqual(kind, nodes[chain]["kind"], "H3_SPACE_DERIVED_GRAPH_KIND_" + field)
        member = next(k for k, n in nodes.items() if n["kind"] == "timber" and n["id"] == "1")
        supports = [e for e in edges[member] if e["relation"] == "confirmed-support"]
        self.assertEqual(2, len(supports), "H3_SPACE_DERIVED_SUPPORT_BOTH_ENDS")
        self.assertTrue(all(e["to"] == placement and '[["e' in e["field"] for e in supports),
                        "H3_SPACE_DERIVED_SUPPORT_EXACT_KEY")

    def large_fixture(self):
        case = hosts.PanelFillHost()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.seed(width=2, length=1830, outline="0,0 1000,0 1000,300 0,300")
        case.apply([fills.put(fills.surface(boundary=8, origin=FRAME["origin"], obstacles=[])),
                    fills.fill(gap=0), {"op": "put-derived-placement", "value": {"id": 10, "fillId": 1, "h": 30}}])
        self.assertTrue(case.command("line placement 8 on boundary 8 origin 17 -31 2101 u +x v +y")["ok"])
        source = case.command("dump")["text"]
        lower = hosts.PanelFillHost.key([["e0", 0, 1]])
        upper = hosts.PanelFillHost.key([["e2", 0, 1]])
        lines = ["timber 1 1 30 role boundary", "timber 2 1 30 role boundary",
                 "place 1 on 10 at-face " + lower + " +u +n", "place 2 on 10 at-face " + upper + " +u +n"]
        lines.append("grid 1 on 10 from-fill 1 main-along v")
        for identifier in range(3, 501):
            lines += [f"timber {identifier} 1 30 role primary",
                      f"place {identifier} on 10 at-line grid 1 u {identifier-3} between t1 t2 +v +n"]
        case.load_text(source + "\n".join(lines) + "\n", "h3-500-real.scene")
        return case

    def test_500_native_members_have_all_roots_and_vertices(self):
        case = self.large_fixture()
        before = case.snapshot()
        refs = case.command("references")
        self.assertEqual(list(range(1, 501)), [t["id"] for t in refs["timbers"]], "H3_SPACE_500_REAL_MEMBERS")
        # The browser request is cancellable but has no wall deadline. Reuse
        # the existing model-viewer suite's end-to-end budget, never the new
        # native suite initializer's larger default.
        deadline = json.loads((ROOT / "tests/suites.d/node__model_viewer.json").read_text())["execution"]["timeout"]
        started = time.perf_counter()
        objects = self.preview(before[0], list(range(1, 501)))["timbers"]["derived"]["objects"]
        elapsed = time.perf_counter() - started
        self.assertLessEqual(elapsed, deadline, "H3_SPACE_500_EXISTING_VIEWER_DEADLINE")
        print(f"H3_SPACE_500_MEASURED_PREVIEW_SECONDS={elapsed:.6f}; EXISTING_VIEWER_DEADLINE={deadline}", file=sys.stderr)
        self.assertEqual(list(range(1, 501)), [o["root"]["id"] for o in objects], "H3_SPACE_500_NO_TRUNCATION")
        selected = [timber["geometry"] for timber in refs["timbers"]]
        expected = 0
        for timber, obj in zip(refs["timbers"], objects):
            points, triangles = r29_box_mesh(timber["geometry"], selected)
            self.assertEqual(points, sorted(obj["vertices_mm"]), "H3_SPACE_500_R29_SHARED_GRID_VERTICES")
            expected += triangles
        self.assertEqual(expected, sum(len(o["triangles"]) for o in objects), "H3_SPACE_500_R29_TRIANGLE_COUNT")
        self.assertEqual(before, case.snapshot(), "H3_SPACE_500_ZERO_WRITE")

if __name__ == "__main__":
    unittest.main()
