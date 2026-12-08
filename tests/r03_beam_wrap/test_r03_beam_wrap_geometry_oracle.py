"""S2: hand-written geometry witnesses, never product-generation acceptance.

The entry assertion is intentionally checked before import so T fails at a
named assertion while the independent oracle is absent, not ModuleNotFoundError.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest


HERE = Path(__file__).resolve().parent
CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))


class BeamWrapGeometryOracleTests(unittest.TestCase):
    def setUp(self):
        path = HERE / "oracle.py"
        self.assertTrue(path.is_file(), "S2_ORACLE_ENTRY: independent geometry oracle is absent")
        spec = importlib.util.spec_from_file_location("r03_beam_wrap_independent_oracle", path)
        self.assertIsNotNone(spec, "S2_ORACLE_ENTRY: loadable standalone module")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(callable(getattr(module, "evaluate", None)), "S2_ORACLE_ENTRY: evaluate(input)")
        self.evaluate = module.evaluate

    def test_hand_calculated_complete_geometry_values(self):
        self.assertGreaterEqual(len(CASES), 6, "S2_SIX_MANUAL_CASES")
        for case in CASES:
            with self.subTest(case=case["id"]):
                before = deepcopy(case["input"])
                actual = self.evaluate(case["input"])
                self.assertEqual(case["expected"], actual["geometry"],
                                 "S2_HAND_GEOMETRY_EVERY_VALUE: " + case["id"])
                self.assertEqual(before, case["input"], "S2_INPUT_UNCHANGED")

    def test_missing_members_are_unknown_not_zero(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                actual = self.evaluate(case["input"])
                self.assertEqual("r03-beam-wrap-geometry-result/1", actual["schema"])
                self.assertEqual("underdetermined", actual["status"], "S2_NOT_A_COMPLETE_MEMBER_ORACLE")
                self.assertIsNone(actual["members"], "S2_UNKNOWN_MEMBERS_NOT_ZERO")
                self.assertIsNone(actual["support_relations"], "S2_UNKNOWN_SUPPORTS_NOT_ZERO")
                self.assertIs(actual["complete_wrap"], False, "S2_NO_FALSE_COMPLETE_WRAP")
                self.assertIs(actual["product_authorized"], False, "S2_NO_PRODUCT_AUTHORIZATION")
                self.assertIs(actual["native_validated"], False, "S2_NO_NATIVE_VALIDATION_CLAIM")
                self.assertEqual(["complete_explicit_finish_set", "per_face_layout_and_material_sources",
                                  "same_host_stop_definitions", "corner_joint_definitions"],
                                 actual["missing"], "S2_MISSING_CONSTRUCTION_INPUTS")
                self.assertEqual({"schema", "status", "geometry", "members", "support_relations",
                                  "complete_wrap", "product_authorized", "native_validated", "missing"},
                                 set(actual), "S2_BOUNDED_OUTPUT_NO_HIDDEN_MEMBERS")

    def test_same_narrow_beam_does_not_choose_a_bottom_width(self):
        cases = {c["id"]: c for c in CASES}
        narrow = self.evaluate(cases["narrow-26-explicit-bottom-26"]["input"])
        wide = self.evaluate(cases["same-26-explicit-bottom-104"]["input"])
        self.assertEqual(narrow["geometry"]["beam"], wide["geometry"]["beam"], "S2_IDENTICAL_RC_BEAM")
        self.assertEqual(26, narrow["geometry"]["face"]["stock_width_check"]["face_width"])
        self.assertEqual(104, wide["geometry"]["face"]["stock_width_check"]["face_width"])
        self.assertIs(narrow["geometry"]["face"]["stock_width_check"]["can_fit_full_width"], False,
                      "S2_NARROW_SELECTED_FACE_NECESSARY_CONDITION")
        self.assertIs(wide["geometry"]["face"]["stock_width_check"]["can_fit_full_width"], True,
                      "S2_WIDER_SELECTED_FACE_ONLY_NECESSARY")
        for result in (narrow, wide):
            self.assertIs(result["complete_wrap"], False, "S2_FACE_WIDTH_IS_NOT_WRAP_SUCCESS")
            self.assertIs(result["geometry"]["face"]["stock_width_check"]["sufficient_for_skeleton"], False)

    def test_no_face_is_not_an_implicit_finish(self):
        value = deepcopy(CASES[0]["input"])
        self.assertIsNone(value["face"])
        result = self.evaluate(value)
        self.assertIsNone(result["geometry"]["face"], "S2_NO_IMPLICIT_FINISH")
        self.assertIsNone(result["members"], "S2_NO_IMPLICIT_SKELETON")

    def test_invalid_inputs_refuse_without_coercion(self):
        base = CASES[0]["input"]
        damages = [
            ("S2_SCHEMA", lambda v: v.update(extra=1)),
            ("S2_BEAM_AXIS", lambda v: v["beam"].update(axis="diagonal")),
            ("S2_INTEGER", lambda v: v["beam"].update(width=True)),
            ("S2_INTEGER", lambda v: v["beam"].update(center=1500.5)),
            ("S2_INTEGER", lambda v: v["beam"].update(depth="300")),
            ("S2_BEAM_SIZE", lambda v: v["beam"].update(width=0)),
            ("S2_BEAM_SIZE", lambda v: v["beam"].update(start=1800, end=0)),
            ("S2_ROOM_AABB", lambda v: v["room"].update(max=[0, 3000, 2800])),
            ("S2_RANGE", lambda v: v["beam"].update(center=100000000, width=100)),
            ("S2_REQUIRED_INPUT", lambda v: v.pop("face")),
        ]
        for code, damage in damages:
            with self.subTest(code=code, damage=damage):
                value = deepcopy(base)
                damage(value)
                before = deepcopy(value)
                with self.assertRaisesRegex(ValueError, code, msg="S2_STRICT_INPUT_" + code):
                    self.evaluate(value)
                self.assertEqual(before, value, "S2_REJECT_DOES_NOT_REPAIR_INPUT")

    def test_invalid_face_and_unselected_width_axis_refuse(self):
        base = next(c["input"] for c in CASES if c["id"] == "narrow-26-explicit-bottom-26")
        damages = [
            ("S2_FRAME", lambda f: f.update(N=[0, 0, -1])),
            ("S2_FRAME", lambda f: f.update(U=[1, 1, 0])),
            ("S2_SIDE", lambda f: f.update(side=0)),
            ("S2_FACE_RECT", lambda f: f.update(bounds=[0, 0, 1800, 0])),
            ("S2_FACE_SIZE", lambda f: f.update(panel_thickness=0)),
            ("S2_WIDTH_AXIS", lambda f: f.update(width_axis=None)),
            ("S2_WIDTH_AXIS", lambda f: f.update(width_axis="u")),
            ("S2_REQUIRED_INPUT", lambda f: f.pop("timber_depth")),
            ("S2_SCHEMA", lambda f: f.update(join_policy="invented")),
        ]
        for code, damage in damages:
            with self.subTest(code=code):
                value = deepcopy(base)
                damage(value["face"])
                with self.assertRaisesRegex(ValueError, code, msg="S2_STRICT_FACE_" + code):
                    self.evaluate(value)

    def test_oracle_is_standalone_and_cannot_call_product(self):
        import ast
        source = (HERE / "oracle.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        allowed = {"json", "sys"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.assertTrue(all(a.name in allowed for a in node.names), "S2_ORACLE_IMPORTS_ONLY_STDLIB")
            if isinstance(node, ast.ImportFrom):
                self.assertEqual(0, node.level, "S2_NO_RELATIVE_PRODUCT_IMPORT")
                self.assertIn(node.module, allowed, "S2_NO_PRODUCT_OR_OLD_ORACLE_IMPORT")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, {"eval", "exec", "compile", "__import__"},
                                 "S2_NO_DYNAMIC_PRODUCT_LOADING")
        self.assertNotIn("subprocess", source, "S2_NO_PRODUCT_PROCESS")
        self.assertNotIn("ctypes", source, "S2_NO_NATIVE_LIBRARY")


if __name__ == "__main__":
    unittest.main()
