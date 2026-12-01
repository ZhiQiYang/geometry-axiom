"""W7 constructor/checker tests and explicit /1 compatibility negative controls."""
import ast
from copy import deepcopy
from pathlib import Path
import unittest

from r03_composition import api
from r03_composition import beam_checker, beam_oracle
from r03_composition.beam_cases import base_case, beam_case, named_cases, scan_cases
from r03_composition.conformance import references


def values(rows):
    return [(r["kind"], r["role"], r["axis"], tuple(r["rect"]), r["length"]) for r in rows]


def assert_exact(actual, expected):
    if actual != expected:
        raise AssertionError("W7_NO_BEAM_V2_EVERY_MEMBER")


def check_independence(source):
    forbidden = {"beam_oracle", "generator", "geometry_helpers", "framing_oracle", "conformance", "legacy"}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imports = [name.name for name in node.names]
        elif isinstance(node, ast.ImportFrom):
            imports = [node.module or "", *(name.name for name in node.names)]
        else:
            continue
        if any(part in forbidden for name in imports for part in name.split(".")):
            raise AssertionError("W7_CHECKER_INDEPENDENCE")


class BeamOracle(unittest.TestCase):
    def test_01_known_split_and_ordered_values(self):
        for transpose in (False, True):
            c = beam_case(transpose=transpose)
            r = api.evaluate(c)
            self.assertEqual("geometry_ok", r["status"], "W7_INDEPENDENT_SPLIT_VALID: " + repr(r.get("independent_failures")))
            self.assertEqual(61, len(r["members"]), "W7_FIXED_SPLIT_MEMBER_COUNT")
            self.assertEqual([], beam_checker.check(c, r), "W7_INDEPENDENT_CHECK")
            self.assertFalse(r["product_authorized"])

    def test_02_no_beam_equals_fixed_v2_and_comparator_negative_control(self):
        old = references()["main"]
        for along in ("u", "v"):
            for corner in ("min-min", "max-min", "min-max", "max-max"):
                c = base_case(); c["layout"] = dict(corner=corner, lengthAlong=along)
                if along == "u":
                    c["room"]["outer"] = [[y, x] for x, y in c["room"]["outer"]]
                r = api.evaluate(c)
                self.assertEqual("geometry_ok", r["status"], "W7_NO_BEAM_V2_VALID")
                b = "uv".index(along); a = 1-b; starts = corner.split("-")
                frozen = old.build(dict(outer=c["room"]["outer"], holes=[]),
                    dict(A="xy"[a], a_start=starts[a], b_start=starts[b]),
                    dict(P=915, L=1830, gap=2, w=27, M=367, X=8, min_piece=27),
                    mut=frozenset(("no_sliver", "no_seam_retreat", "no_main_band_depth", "no_r_butt")))
                self.assertEqual([], frozen["conflicts"])
                expected = []
                for m in frozen["timbers"]:
                    kind = m["kind"]+(":"+m["role"] if m["kind"] == "secondary" else "")
                    axis = b if kind in ("main", "rc_parallel") else a
                    role = "boundary" if kind == "boundary" else "primary" if kind in ("main", "rc_parallel") else "secondary"
                    expected.append(dict(kind=kind, role=role, axis="xy"[axis], rect=list(m["rect"]), length=m["rect"][axis+2]-m["rect"][axis]))
                expected.sort(key=lambda m: (beam_oracle.KINDS.index(m["kind"]), m["rect"]))
                assert_exact(values(r["members"]), values(expected))
                polluted = deepcopy(r["members"]); polluted[0]["length"] += 1
                with self.assertRaisesRegex(AssertionError, "^W7_NO_BEAM_V2_EVERY_MEMBER$"):
                    assert_exact(values(polluted), values(expected))

    def test_03_input_v1_beam_result_is_unchanged(self):
        c = beam_case(); del c["beam_policy"]; c["schema"] = "r03-composition/1"
        r = api.evaluate(c)
        self.assertEqual("rejected", r["status"], "W7_V1_NOT_REINTERPRETED")
        self.assertIn("UNSUPPORTED_FLAT_BEAM_INTERSECTION", {d["code"] for d in r["diagnostics"]}, "W7_V1_NOT_REINTERPRETED")

    def test_04_explicit_version_policy_and_unknown_fields(self):
        for mutate, code in ((lambda c: c.pop("beam_policy"), "W7_EXPLICIT_BEAM_POLICY"),
                             (lambda c: c.update(depth=300), "Z2_INPUT_FIELDS"),
                             (lambda c: c["room"].update(holes=[]), "Z2_ROOM_FIELDS"),
                             (lambda c: c["obstacles"][0].update(axis="diagonal"), "Z2_RC_LAYER_INPUT")):
            c = beam_case(); mutate(c); r = api.evaluate(c)
            self.assertEqual("rejected", r["status"], "W7_STRICT_INPUT")
            self.assertIn(code, [d["code"] for d in r["diagnostics"]], "W7_STRICT_INPUT")

    def test_05_named_refusal_domains(self):
        expected = {"wood-only-1mm": "BEAM_LAYER_MISMATCH", "board-only": "BEAM_LAYER_MISMATCH",
                    "not-through": "BEAM_SCOPE", "two-beams": "BEAM_MULTIPLE", "cross-beams": "BEAM_MULTIPLE",
                    "beam-column": "BEAM_COMBINATION", "beam-hole": "BEAM_COMBINATION",
                    "mark-edge-plus-1": "BEAM_RULE_CONFLICT", "seam-edge-plus-1": "BEAM_RULE_CONFLICT"}
        for item in named_cases():
            if item["id"] in expected:
                result = api.evaluate(item["input"])
                self.assertEqual("rejected", result["status"], "W7_REFUSAL_"+item["id"])
                self.assertIn(expected[item["id"]], [d["code"] for d in result["diagnostics"]], "W7_REFUSAL_"+item["id"])

    def test_06_checker_rejects_geometry_and_source_pollution(self):
        c, clean = beam_case(), api.evaluate(beam_case())
        edits = [lambda r: r["members"].pop(4),
                 lambda r: r["members"][4]["rect"].__setitem__(3, r["members"][4]["rect"][3]-1),
                 lambda r: r["members"][0].update(role="primary"),
                 lambda r: r["mark_sources"][0].update(anchor=0),
                 lambda r: r["components"][0].__setitem__(3, 1601),
                 lambda r: r["seams"]["u"].__setitem__(0, 917),
                 lambda r: r["members"].reverse(),
                 lambda r: r["beam"].update(mode="clear")]
        for edit in edits:
            dirty = deepcopy(clean); edit(dirty)
            self.assertTrue(beam_checker.check(c, dirty), "W7_CHECKER_NEGATIVE_CONTROL")

    def test_07_checker_import_independence_including_relative_import(self):
        source = Path(beam_checker.__file__).read_text()
        check_independence(source)
        for imported in ("from . import beam_oracle", "from . import generator", "from . import geometry_helpers", "from .beam_oracle import construct"):
            with self.assertRaisesRegex(AssertionError, "^W7_CHECKER_INDEPENDENCE$", msg="W7_RELATIVE_IMPORT_NEGATIVE_CONTROL"):
                check_independence(source+"\n"+imported+"\n")

    def test_08_one_millimetre_scan_accepted_outputs_are_checked(self):
        accepted = rejected = 0
        for item in scan_cases():
            result = api.evaluate(item["input"])
            if result["status"] == "geometry_ok":
                accepted += 1
                self.assertEqual([], result["independent_failures"], "W7_SCAN_INDEPENDENT_"+item["id"])
            else:
                rejected += 1
                self.assertTrue(result["diagnostics"] or result.get("independent_failures"), "W7_SCAN_NAMED_REFUSAL")
        self.assertGreater(accepted, 20, "W7_SCAN_ACCEPTED_DOMAIN")
        self.assertGreater(rejected, 20, "W7_SCAN_REJECTED_DOMAIN")

    def test_09_clear_beam_and_explicit_lower_finish_do_not_rephase(self):
        for bottom, top, z in ((2539, 2800, 2500), (2400, 2700, 2361)):
            c = beam_case(bottom=bottom, top=top); c["ceiling_z"] = z
            clear = api.evaluate(c); old = deepcopy(c); old["obstacles"] = []; empty = api.evaluate(old)
            self.assertEqual("geometry_ok", clear["status"], "W7_CLEAR_BEAM_VALID")
            self.assertEqual("clear", clear["beam"]["mode"])
            self.assertEqual(empty["members"], clear["members"], "W7_CLEAR_EQUALS_V2")

    def test_10_exact_bearing_threshold_is_not_rounded(self):
        c = beam_case(); c["threshold"] = {"num": 49, "den": 4}
        result = api.evaluate(c)
        self.assertEqual("rejected", result["status"], "W7_R43_RATIONAL_THRESHOLD")
        self.assertIn("W7_R43_EXACT_BEARING", {f["code"] for f in result["independent_failures"]}, "W7_R43_RATIONAL_THRESHOLD")


if __name__ == "__main__":
    unittest.main()
