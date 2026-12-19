"""Independent coordination oracle for a second native template.

Expected values use Python integer arithmetic and supplied fixture values only;
the oracle never imports K, the provider, woodworking or the application.
Isolated C builds prove that the actual unchanged K owns provider geometry.
These are coordination spans, not stock counts or fabrication cut lengths.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/r15_suspended_ceiling_native.json"
K_FILES = tuple("geometry-core/kernel/" + n for n in
                ("types.h", "geometry.h", "geometry.c", "grid.h", "grid.c"))
P_FILES = ("geometry-templates/suspended_ceiling/native.h",
           "geometry-templates/suspended_ceiling/native.c")
HARNESS = "tests/r15_suspended_ceiling_native_harness.c"
SOURCES = (*K_FILES, *P_FILES, HARNESS)
FIELDS = ("width", "height", "min_u", "min_v", "module_across", "module_along",
          "first_across", "first_along", "main_every", "main_axis", "rotated",
          "shift", "reverse", "face_revision", "rules_revision")


def fixtures():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return {row["name"]: row for row in data["cases"]}


def oracle(f):
    """Direct lattice/interval construction, independent of the native product.

    Edge identities come from endpoint equality on the supplied closed loop.
    Supports are found geometrically among earlier generated members, rather
    than by reusing the provider's index calculation or a product function.
    """
    u, v, w, h = (f[k] for k in ("min_u", "min_v", "width", "height"))
    outline = [[u, v], [u+w, v], [u+w, v+h], [u, v+h]]
    outline = [outline[(f["shift"] + (-i if f["reverse"] else i)) % 4] for i in range(4)]
    if f["rotated"]:
        frame = {"origin": [130, -70, 2400], "u": [0, 1, 0], "v": [-1, 0, 0], "normal": [0, 0, 1]}
    else:
        frame = {"origin": [0, 0, 0], "u": [1, 0, 0], "v": [0, 1, 0], "normal": [0, 0, 1]}
    if "world_origin_x" in f:
        frame["origin"][0] = f["world_origin_x"]
    vertical = f["main_axis"] == 1
    a0, a1, l0, l1 = (u, u+w, v, v+h) if vertical else (v, v+h, u, u+w)
    across = list(range(a0+f["first_across"], a1, f["module_across"]))
    along = list(range(l0+f["first_along"], l1, f["module_along"]))
    main_lines = [(i, x) for i, x in enumerate(across) if i % f["main_every"] == 0]
    main_coordinates = [x for _, x in main_lines]
    members = []

    def xy(a, line):
        return [a, line] if vertical else [line, a]

    def world(p):
        return [frame["origin"][i] + p[0]*frame["u"][i] + p[1]*frame["v"][i] for i in range(3)]

    def contains(m, point):
        p, q = m["local"]
        return (p[0] == q[0] == point[0] and min(p[1], q[1]) <= point[1] <= max(p[1], q[1])) or (
                p[1] == q[1] == point[1] and min(p[0], q[0]) <= point[0] <= max(p[0], q[0]))

    def support(point, roles, transverse):
        found = [i for i, m in enumerate(members) if m["role"] in roles and contains(m, point)
                 and (m["local"][0][transverse] != m["local"][1][transverse])]
        if len(found) != 1:
            raise AssertionError(("independent support ambiguity", point, roles, found))
        return found[0]

    def append(role, line, bay, start, end):
        edge = None
        if role == 0:
            hits = [i for i, p in enumerate(outline) if {tuple(p), tuple(outline[(i+1) % 4])} == {tuple(start), tuple(end)}]
            if len(hits) != 1:
                raise AssertionError("independent boundary identity")
            edge = hits[0]
            sa = sb = None
        else:
            axis = 0 if vertical else 1
            if role == 2:
                axis = 1-axis
            roles = (0, 1) if role == 2 else (0, 2)
            sa, sb = (support(p, roles, axis) for p in (start, end))
        members.append({"role": role, "line": line, "bay": bay, "local": [start, end],
                        "world": [world(start), world(end)],
                        "span": sum(abs(b-a) for a, b in zip(start, end)),
                        "support_a": sa, "support_b": sb, "boundary_edge": edge})

    for bay, ends in enumerate(((xy(a0, l0), xy(a0, l1)), (xy(a1, l0), xy(a1, l1)),
                                (xy(a0, l0), xy(a1, l0)), (xy(a0, l1), xy(a1, l1)))):
        append(0, -1, bay, *ends)
    for index, x in main_lines:
        append(1, index, 0, xy(x, l0), xy(x, l1))
    bays = [a0, *main_coordinates, a1]
    for index, y in enumerate(along):
        for bay, (start, end) in enumerate(zip(bays, bays[1:])):
            append(2, index, bay, xy(start, y), xy(end, y))
    along_intervals = [l0, *along, l1]
    for index, x in enumerate(across):
        if x in main_coordinates:
            continue
        for bay, (start, end) in enumerate(zip(along_intervals, along_intervals[1:])):
            append(3, index, bay, xy(x, start), xy(x, end))
    quantities = Counter((m["role"], m["span"]) for m in members)
    bom = [{"role": role, "span": span, "count": count, "total_span": count*span}
           for (role, span), count in sorted(quantities.items())]
    return {
        "schema": "suspended-ceiling-native-research/1",
        "face_source": {"kind": 1, "owner": 41, "id": 7, "revision": f["face_revision"]},
        "rules": {"source": {"kind": 2, "owner": 82, "id": 13, "revision": f["rules_revision"]},
                  **{k: f[k] for k in ("main_axis", "module_across", "module_along", "first_across", "first_along", "main_every")}},
        "frame": frame, "outline": outline, "members": members, "member_count": len(members),
        "bom": bom, "bom_count": len(bom), "total_span": sum(m["span"] for m in members),
    }


class NativeBuild:
    def __init__(self, testcase):
        for name in P_FILES:
            testcase.assertTrue((ROOT/name).is_file(), "R15_NATIVE_TEMPLATE_MISSING:" + name)
        self.temporary = tempfile.TemporaryDirectory(prefix="r15-second-native-")
        self.root = Path(self.temporary.name)
        self.installation = self.root / "installation"
        self.commands = []
        self.compiler = shlex.split(os.environ.get("CC", "cc"))
        testcase.assertTrue(shutil.which(self.compiler[0]), "R15_NATIVE_COMPILER_UNAVAILABLE")
        self.env = {k: v for k, v in os.environ.items() if k not in
                    ("CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH")}
        for name in SOURCES:
            destination = self.installation/name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT/name, destination)
        self.objects = {}
        for name, source_path in (("geometry", K_FILES[2]), ("grid", K_FILES[4]),
                                  ("native", P_FILES[1]), ("harness", HARNESS)):
            target = self.root/(name+".o")
            result = self.run([*self.compiler, "-std=c11", "-O0", "-Werror=implicit-function-declaration",
                               "-c", str(self.installation/source_path), "-o", str(target)])
            testcase.assertEqual(0, result.returncode, "R15_NATIVE_BUILD_ERROR (not semantic red):\n"+result.stdout+result.stderr)
            self.objects[name] = target
        self.executable = self.root/"native-client"
        result = self.run([*self.compiler, *map(str, self.objects.values()), "-o", str(self.executable)])
        testcase.assertEqual(0, result.returncode, "R15_NATIVE_LINK_ERROR (not semantic red):\n"+result.stdout+result.stderr)

    def run(self, command):
        result = subprocess.run(command, cwd=self.root, env=self.env, capture_output=True,
                                text=True, errors="replace", timeout=60)
        self.commands.append({"command": command, "cwd": str(self.root), "returncode": result.returncode,
                              "stdout": result.stdout, "stderr": result.stderr})
        return result

    def close(self):
        if os.environ.get("GEO_R15_NATIVE_EVIDENCE"):
            target = Path(os.environ["GEO_R15_NATIVE_EVIDENCE"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps({"sources": {n: hashlib.sha256((self.installation/n).read_bytes()).hexdigest()
                                                     for n in SOURCES}, "commands": self.commands}, indent=2)+"\n", encoding="utf-8")
        self.temporary.cleanup()


class SuspendedCeilingNative(unittest.TestCase):
    build = None

    @classmethod
    def tearDownClass(cls):
        if cls.build is not None:
            cls.build.close()

    def native(self):
        if type(self).build is None:
            type(self).build = NativeBuild(self)
        return type(self).build

    def command(self, *arguments):
        build = self.native()
        child = build.run([str(build.executable), *map(str, arguments)])
        self.assertEqual(0, child.returncode, "R15_NATIVE_SEMANTIC_FAILURE:\n"+child.stdout+child.stderr)
        return child.stdout

    def layout(self, f):
        values = [int(f[k]) for k in FIELDS]
        actual = json.loads(self.command("emit", *values))
        expected = oracle(f)
        self.assertEqual(expected, actual, "R15_NATIVE_FULL_ORACLE: coordinates, roles, provenance, supports and BOM")
        return actual

    def case(self, name):
        return self.layout(fixtures()[name]["input"])

    def test_hand_calculated_fixtures_are_independent_and_exact(self):
        for name, row in fixtures().items():
            with self.subTest(case=name):
                result, hand = oracle(row["input"]), row["hand"]
                self.assertEqual(hand["count"], result["member_count"])
                self.assertEqual(hand["total"], result["total_span"])
                for role in range(4):
                    selected = [m for m in result["members"] if m["role"] == role]
                    self.assertEqual(hand["counts"][role], len(selected))
                    self.assertEqual(hand["spans"][role], sum(m["span"] for m in selected))

    def test_square_600_all_members_and_bom(self): self.case("A")
    def test_rectangle_1200_all_members_and_bom(self): self.case("B")
    def test_partial_border_spans_all_members_and_bom(self): self.case("C")
    def test_translated_face_and_rotated_world_frame(self): self.case("D")
    def test_explicit_non_woodworking_700_350_rule(self): self.case("E")
    def test_one_main_small_face(self): self.case("F")
    def test_main_u_axis_transposes_role_relations(self): self.case("G")

    def test_original_boundary_edge_indices_survive_outline_order(self):
        for shift, reverse in ((1, False), (2, True), (3, True)):
            with self.subTest(shift=shift, reverse=reverse):
                f = deepcopy(fixtures()["D"]["input"])
                f.update(shift=shift, reverse=reverse)
                self.layout(f)

    def test_result_owns_sources_and_values_and_explicit_edits_recompute(self):
        actual = json.loads(self.command("ownership"))
        before = deepcopy(fixtures()["A"]["input"])
        after = dict(before, width=4200, world_origin_x=29, module_across=700,
                     first_across=350, face_revision=10, rules_revision=7)
        self.assertEqual({"old": oracle(before), "new": oracle(after)}, actual, "R15_NATIVE_SOURCE_VALUE_OWNERSHIP")

    def rejects(self, names):
        for name in names.split():
            with self.subTest(rejection=name):
                out = self.command("reject", name)
                self.assertTrue(out.startswith("R15_NATIVE_REJECT:"+name+":"))
                self.assertTrue(out.endswith(":unchanged\n"))

    def test_missing_or_wrong_typed_sources_preserve_poisoned_output(self):
        self.rejects("face-kind face-owner face-id face-revision rules-kind rules-owner rules-id rules-revision")

    def test_no_hidden_spacing_or_phase_defaults(self):
        self.rejects("module-across module-along negative-module module-overflow first-across first-along phase-across phase-along main-every main-axis")

    def test_closed_face_scope_and_invalid_geometry(self):
        self.rejects("concave hole slanted degenerate")

    def test_frame_world_range_and_absent_main_are_exact_refusals(self):
        self.rejects("frame world-range no-main")

    def test_complete_line_and_member_capacity_preserve_output(self):
        self.rejects("line-capacity member-capacity")

    def test_invalid_arguments_have_no_partial_output(self):
        self.rejects("null-face null-rules null-output")

    def test_isolated_installation_has_only_five_k_files_provider_and_harness(self):
        build = self.native()
        installed = {p.relative_to(build.installation).as_posix() for p in build.installation.rglob("*") if p.is_file()}
        self.assertEqual(set(SOURCES), installed, "R15_NATIVE_ISOLATION_SOURCE_CLOSURE")
        self.assertFalse((build.installation/"geometry-app").exists())
        self.assertFalse((build.installation/"geometry-templates/woodworking").exists())
        for name in SOURCES:
            self.assertEqual((ROOT/name).read_bytes(), (build.installation/name).read_bytes(), "R15_NATIVE_SOURCE_BYTES:"+name)
        self.case("E")

    def test_omitting_grid_object_proves_real_shared_kernel_dependency(self):
        build = self.native()
        result = build.run([*build.compiler, *[str(p) for n, p in build.objects.items() if n != "grid"],
                            "-o", str(build.root/"without-grid")])
        self.assertNotEqual(0, result.returncode, "R15_NATIVE_MISSING_K_DEPENDENCY")
        self.assertIn("geo_lattice_window", result.stdout+result.stderr)
        self.assertFalse((build.root/"without-grid").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
