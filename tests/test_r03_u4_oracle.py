"""U4：獨立板邊／來源／共同記號 oracle 的正例與真幾何負控。"""
import ast
from copy import deepcopy
import importlib.util
from itertools import product
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "geometry-core/framing-template/oracle"


def load(name):
    spec = importlib.util.spec_from_file_location(name, DIRECTORY / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


oracle = load("u4_stagger_oracle")
checker = load("u4_stagger_checker")


class U4OracleTests(unittest.TestCase):
    def setUp(self):
        self.case = oracle.example_case()

    def result(self):
        value = oracle.evaluate(self.case)
        self.assertEqual(value["status"], "geometry_ok", value)
        return value

    def codes(self, result):
        return {row["code"] for row in checker.check(self.case, result)}

    def test_half_pitch_80_members_and_thirteen_common_guides(self):
        value = self.result()
        self.assertEqual(len(value["members"]), 80)
        self.assertEqual([m["coordinate"] for m in value["marks"]],
                         [181, 363, 548, 730, 1097, 1282, 1464, 1649,
                          2016, 2198, 2383, 2565, 2932])
        self.assertEqual(value["independent_failures"], [])
        self.assertFalse(value["product_authorized"])
        self.assertEqual(value["native_world_validation"], "not_run")

    def test_one_mm_offset_rejects_preserving_every_conflicting_mark(self):
        self.case["delta"] = 1
        value = oracle.evaluate(self.case)
        self.assertEqual(value["status"], "rejected")
        hits = [r for r in value["independent_failures"] if r["code"] == "U4_I11_COLLISION"]
        self.assertTrue(any(r["centers"] == [363, 364] for r in hits))
        self.assertIn(363, [r["coordinate"] for r in value["marks"]])
        self.assertIn(364, [r["coordinate"] for r in value["marks"]])

    def test_terminal_merge_split_conflict_is_not_silently_coalesced(self):
        self.case["bounds"][3] = 3301
        value = oracle.evaluate(self.case)
        self.assertEqual(value["status"], "rejected")
        hits = [r for r in value["independent_failures"] if r["code"] == "U4_I11_COLLISION"]
        self.assertTrue(any(r["centers"] == [3114, 3117] for r in hits), hits)

    def test_both_axes_all_corners_and_negative_bands(self):
        for axis, start in product((0, 1), product((False, True), repeat=2)):
            with self.subTest(axis=axis, start=start):
                case = oracle.example_case()
                case["length_axis"] = case["stagger_axis"] = axis
                case["start_max"] = list(start)
                if axis == 0:
                    case["bounds"] = [0, 0, 3000, 3740]
                    case["panel"] = [1830, 915]
                value = oracle.evaluate(case)
                self.assertEqual(value["status"], "geometry_ok", value["independent_failures"])
                self.assertEqual(len(value["members"]), 80)
                if start[1-axis]:
                    self.assertTrue(any(p["band"] < 0 for p in value["panels"]))
        self.case["start_max"][0] = True
        value = self.result()
        self.assertIn(dict(board=[-1, -1], band=-1, rect=[1908, 0, 2823, 914]), value["panels"])

    def test_negative_half_pitch_has_same_geometry_but_preserves_signed_source(self):
        positive = self.result()
        self.case["delta"] = -916
        negative = self.result()
        self.assertEqual(oracle.geometry_rows(positive), oracle.geometry_rows(negative))
        self.assertNotEqual(positive["panels"], negative["panels"])
        self.assertNotEqual([m["source"] for m in positive["members"]],
                            [m["source"] for m in negative["members"]])

    def test_removed_odd_band_short_seam_reports_real_board_edge_and_zero_depth(self):
        value = self.result()
        value["members"] = [m for m in value["members"] if not
                            (m["kind"] == 4 and m["source"]["band"] == 1 and m["center"] == 915)]
        hits = checker.check(self.case, value)
        self.assertTrue(any(r["code"] == "U4_PANEL_EDGE_SUPPORT" and r["board"] == [1, -1]
                            and r["axis"] == "v" and r["coordinate"] == 914
                            and r["range"] == [930, 1820] and r["actual_depth"] == 0 for r in hits), hits)
        self.assertIn("U4_BOARD_SEAM_MEMBER_MISSING", {r["code"] for r in hits})

    def test_removed_one_cross_common_mark_fails_c9(self):
        value = self.result()
        target = next(m for m in value["members"] if m["kind"] == 3 and m["center"] == 181)
        value["members"].remove(target)
        self.assertIn("U4_C9_COMMON_MARK_MISSING", self.codes(value))

    def test_split_main_and_unfixed_secondary_do_not_pass(self):
        value = self.result()
        main = next(m for m in value["members"] if m["kind"] == 1)
        main["rect"][3] -= 1
        main["length"] -= 1
        codes = self.codes(value)
        self.assertIn("U4_MEMBER_SOURCE_OR_WHOLE_SPAN", codes)
        self.assertIn("U4_TRUE_END_SUPPORT", codes)
        value = self.result()
        secondary = next(m for m in value["members"] if m["kind"] == 4)
        secondary["rect"][0] += 1
        secondary["length"] -= 1
        self.assertIn("U4_TRUE_END_SUPPORT", self.codes(value))

    def test_candidate_panel_reports_cannot_remove_input_obligations(self):
        value = self.result()
        value["panels"] = []
        value["members"] = [m for m in value["members"] if m["kind"] != 4]
        codes = self.codes(value)
        self.assertIn("U4_PANEL_INVENTORY", codes)
        self.assertIn("U4_PANEL_EDGE_SUPPORT", codes)

    def test_forged_band_and_mark_origin_are_rejected(self):
        value = self.result()
        short = next(m for m in value["members"] if m["kind"] == 4 and m["source"]["band"] == 1)
        short["source"]["band"] = 0
        self.assertIn("U4_MEMBER_SOURCE_OR_WHOLE_SPAN", self.codes(value))
        value = self.result()
        mark = next(m for m in value["members"] if m["kind"] == 3)
        mark["source"]["anchor"] += 1
        self.assertIn("U4_MEMBER_SOURCE_OR_WHOLE_SPAN", self.codes(value))

    def test_boolean_band_and_forged_band_report_are_not_exact_sources(self):
        value = self.result()
        short = next(m for m in value["members"] if m["kind"] == 4 and m["source"]["band"] == 1)
        short["source"]["band"] = True
        self.assertIn("U4_MEMBER_SOURCE_OR_WHOLE_SPAN", self.codes(value))
        value = self.result()
        value["bands"][1]["seams"][0]["coordinate"] += 1
        self.assertIn("U4_BAND_REPORT", self.codes(value))

    def test_exact_rational_threshold_is_not_rounded(self):
        self.case["threshold"] = dict(num=12, den=1)
        self.result()
        self.case["threshold"] = dict(num=25, den=2)
        value = oracle.evaluate(self.case)
        self.assertEqual(value["status"], "rejected")
        hits = [r for r in value["independent_failures"] if r["code"] == "U4_PANEL_EDGE_SUPPORT"]
        self.assertTrue(hits)
        self.assertTrue(any(r["actual_depth"] == 12 and r["required"] == dict(num=25, den=2) for r in hits))

    def test_capacity_refusal_keeps_complete_candidate_and_no_truncation(self):
        self.case["limits"]["guides"] = 12
        value = oracle.evaluate(self.case)
        self.assertEqual(value["status"], "rejected")
        self.assertEqual(len(value["marks"]), 13)
        self.assertEqual(len(value["members"]), 80)
        self.assertIn("U4_GUIDE_CAPACITY", {r["code"] for r in value["diagnostics"]})

    def test_illegal_zero_pitch_multiple_primary_axis_and_boolean_delta_refuse(self):
        for delta in (0, 1832, -1832, True, 1.5):
            with self.subTest(delta=delta):
                case = deepcopy(self.case)
                case["delta"] = delta
                result = oracle.evaluate(case)
                self.assertEqual(result["status"], "rejected")
                self.assertEqual(result["independent_check_status"], "not_constructed")
        self.case["stagger_axis"] = 0
        self.assertEqual(oracle.evaluate(self.case)["diagnostics"],
                         [dict(code="U4_STAGGER_PRIMARY_AXIS_UNSUPPORTED")])

    def test_short_seam_coordinate_union_obeys_existing_axis_capacity(self):
        self.case["bounds"][3] = 61000
        self.case["maximum"] = 100000
        value = oracle.evaluate(self.case)
        self.assertEqual(value["status"], "rejected")
        self.assertEqual(max(len(b["seams"]) for b in value["bands"]), 33)
        self.assertEqual(len({s["coordinate"] for b in value["bands"] for s in b["seams"]}), 66)
        self.assertEqual(len(value["members"]), 173)
        self.assertEqual(value["marks"], [])
        self.assertIn("U4_SEAM_CAPACITY", {r["code"] for r in value["diagnostics"]})
        value["diagnostics"] = []
        self.assertIn("U4_SEAM_CAPACITY", self.codes(value))

    def test_checker_has_no_generator_or_legacy_import_and_does_not_mutate(self):
        source = (DIRECTORY / "u4_stagger_checker.py").read_text(encoding="utf-8")
        names = []
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.append(node.module)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, ("eval", "exec", "__import__"))
        self.assertEqual(names, ["__future__", "itertools"])
        value = self.result()
        before = deepcopy((self.case, value))
        checker.check(self.case, value)
        self.assertEqual((self.case, value), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
