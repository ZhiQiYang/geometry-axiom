"""Z2: ordered conformance and real regressions, with a named T-only baseline.

Before P exists, the first three regression probes execute the actual immutable
G / L witnesses. Missing new functionality fails an assertion, not import setup.
No native binary, browser, network, generated receipt or product state is used.
"""
from copy import deepcopy
import ast
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from r03_composition.cases import base_case, hole, column, factor_cases, targeted_cases
from r03_composition.conformance import references, from_g, run_conformance, verify_sources


def implementation():
    path = HERE / "r03_composition/api.py"
    if not path.exists():
        return None
    from r03_composition import api
    return api


def failures(result):
    return {item["code"] for key in ("diagnostics", "independent_failures")
            for item in result.get(key, [])}


def old_g_case(new):
    p = new["parameters"]
    a = 0 if new["layout"]["lengthAlong"] == "v" else 1
    start = new["layout"]["corner"].split("-")
    return dict(outer=deepcopy(new["room"]["outer"]),
                params=dict(p, X=new["threshold"]["num"]//new["threshold"]["den"]),
                layout=dict(A="xy"[a], a_start=start[a], b_start=start[1-a]),
                ceiling_z=new["ceiling_z"], obstacles=deepcopy(new["obstacles"]))


class R03CompositionTests(unittest.TestCase):
    def api(self):
        actual = implementation()
        self.assertIsNotNone(actual, "R03_COMPOSITION_IMPLEMENTATION_REQUIRED")
        return actual

    def test_01_spacing_candidate_is_not_approval(self):
        c = base_case(); c["obstacles"] = [hole("large_opening", [200,376,500,776])]
        api = implementation()
        if api is None:
            ref = references()
            result = ref["g"].construct(old_g_case(c), HERE / "r03_composition/legacy/repo")
            self.assertEqual(result["diagnostics"], [], "Z2_T_BASELINE_PRECONDITION")
            self.assertIn("G_SECONDARY_SPACING", {x["code"] for x in ref["g_check"].check(old_g_case(c), result)})
        else:
            result = api.evaluate(c)
            self.assertIn("G_SECONDARY_SPACING", failures(result))
        self.assertEqual(result["status"], "rejected", "Z2_UNCHECKED_SPACING_MUST_REJECT")

    def test_02_floating_member_has_no_source(self):
        c = base_case(); c["room"]["outer"] = [[0,0],[3740,0],[3740,2000],[2500,2000],[2500,3301],[0,3301]]
        api = implementation()
        if api is None:
            ref = references(); source = old_g_case(c)
            room = {"outer": source["outer"], "holes": []}
            raw = ref["main"].build(room, source["layout"], source["params"])
            raw["timbers"].append(dict(id=47, kind="secondary", rect=(100,100,200,127), role="mark", at=113))
            found, _boards = ref["notch"].independent_check(room, raw, source["params"], source["layout"])
        else:
            out = api.construct(c)
            rogue = deepcopy(next(t for t in out["members"] if t["kind"] == "secondary"))
            rogue.update(id=999, rect=[100,100,200,127], axis="x", length=100,
                         mark_role="mark", at=113)
            out["members"].append(rogue)
            found = api.check(c, out)
        self.assertTrue(found, "Z2_FLOATING_UNSOURCED_MEMBER_MUST_FAIL")
        if api is not None:
            self.assertIn("Z2_MARK_NOT_ON_INPUT_JIG", {x["code"] for x in found})

    def test_03_capacity_is_checked(self):
        c = base_case(); c["limits"]["members"] = 52
        api = implementation()
        if api is None:
            result = references()["g"].construct(old_g_case(c), HERE / "r03_composition/legacy/repo")
            self.assertEqual(len(result["members"]), 53, "Z2_T_CAPACITY_PRECONDITION")
        else:
            result = api.evaluate(c)
        self.assertEqual(result["status"], "rejected", "Z2_CAPACITY_MUST_REJECT_COMPLETE_CANDIDATE")

    def test_04_all_original_oracles_are_ordered_special_cases(self):
        api = self.api()
        report = run_conformance(construct=api.construct)
        wrong = [r for r in report["rows"] if not r["ok"]]
        self.assertTrue(report["ok"], "Z2_ORDERED_ORIGINAL_SPECIAL_CASE: " + json.dumps(wrong, ensure_ascii=False))

    def test_05_reference_originals_are_byte_exact(self):
        sources = verify_sources()
        self.assertGreaterEqual(len(sources), 6)
        self.assertTrue(all(r["bytes"] > 0 and len(r["sha256"]) == 64 for r in sources))

    def assert_checker_independence(self, path):
        forbidden = ("generator", "geometry_helpers", "conformance", "legacy", "framing_oracle")
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
                if node.level and node.module is None:
                    modules = ["." * node.level + name.name for name in node.names]
            elif isinstance(node, ast.Import):
                modules = [name.name for name in node.names]
            else:
                continue
            for module in modules:
                self.assertFalse(any(x in module for x in forbidden),
                                 f"Z2_CHECKER_INDEPENDENCE: {path.name}:{node.lineno}: {module}")

    def test_06_generator_checker_have_no_shared_geometry_imports(self):
        self.api()
        directory = HERE / "r03_composition"
        for filename in ("checker.py", "checker_geometry.py"):
            path = directory / filename
            if path.exists():
                self.assert_checker_independence(path)

    def test_07_checker_does_not_call_constructor_or_trust_diagnostics(self):
        api = self.api(); c = base_case(); result = api.construct(c)
        result["diagnostics"] = [{"code": "forged"}]
        with patch("r03_composition.generator.construct", side_effect=AssertionError("constructor called")):
            self.assertEqual(api.check(c, result), [], "Z2_CHECKER_MUST_RECOMPUTE")
        corrupt = deepcopy(result)
        corrupt["members"].append(deepcopy(corrupt["members"][0]))
        corrupt["members"][-1]["id"] = 999
        corrupt["diagnostics"] = []
        self.assertIn("G_MEMBER_OVERLAP", {x["code"] for x in api.check(c, corrupt)}, "Z2_COLLISION_TOOTH")

    def test_08_wall_and_obstacle_containment(self):
        api = self.api(); c = base_case(); out = api.construct(c)
        bad = deepcopy(out); bad["members"][0]["rect"][0] -= 1
        self.assertIn("G_MEMBER_OUTSIDE", {x["code"] for x in api.check(c,bad)}, "Z2_WALL_TOOTH")
        c["obstacles"] = [column()]; out = api.construct(c)
        bad = deepcopy(out); bad["members"][0]["rect"] = [1200,600,1227,1050]
        bad["members"][0]["axis"] = "y"; bad["members"][0]["length"] = 450
        self.assertIn("G_MEMBER_OBSTACLE", {x["code"] for x in api.check(c,bad)}, "Z2_RC_TOOTH")

    def test_09_hole_cannot_cut_a_main(self):
        api = self.api(); c = base_case(); c["obstacles"] = [hole("large_opening", [800,500,1100,900])]
        result = api.evaluate(c)
        self.assertEqual(result["status"], "rejected", "Z2_OPENING_IS_NOT_RC")
        self.assertIn("G_OPENING_CANNOT_CUT_MAIN_OR_RC_MEMBER", failures(result))
        c = base_case(); out = api.construct(c)
        bad = deepcopy(out); target = next(t for t in bad["members"] if t["kind"] == "main")
        axis = "xy".index(target["axis"]); target["rect"][axis+2] -= 100; target["length"] -= 100
        self.assertIn("Z2_MAIN_TRUE_RC_SPAN", {x["code"] for x in api.check(c,bad)}, "Z2_MAIN_CONTINUITY_TOOTH")

    def test_10_bearing_is_exact_and_from_real_members(self):
        api = self.api(); c = base_case(); out = api.construct(c)
        bad = deepcopy(out); bad["members"] = [m for m in bad["members"] if m["kind"] != "main"]
        self.assertIn("Z2_R43_BEARING", {x["code"] for x in api.check(c,bad)}, "Z2_BEARING_TOOTH")
        c["threshold"] = {"num": 41, "den": 4}
        self.assertEqual(c["threshold"]["num"], 41)
        precise = api.construct(c)
        self.assertEqual(precise["input"]["threshold"], {"num":41,"den":4}, "Z2_RATIONAL_THRESHOLD_PRESERVED")

    def test_11_closed_retreat_and_butt_policies(self):
        api = self.api(); c = base_case(3700,2000)
        c["policies"]["seam_retreat"] = "none"
        result = api.evaluate(c)
        self.assertEqual(result["status"], "rejected", "Z2_RETREAT_SCOPE_PRESERVED")
        self.assertIn("POLICY_SEAM_RETREAT_REQUIRED", failures(result))
        c = base_case(3709,2000); c["policies"]["seam_retreat"] = "none"
        c["policies"]["r_butt"] = False; unbutted = api.construct(c)
        c["policies"]["r_butt"] = True; butted = api.construct(c)
        self.assertNotEqual([m["rect"] for m in unbutted["members"]], [m["rect"] for m in butted["members"]],
                            "Z2_BUTT_FLAG_MUST_CHANGE_APPLICABLE_GEOMETRY")
        c = base_case(); c["policies"]["seam_retreat"] = "none"; out = api.construct(c)
        out["moved_a"] = 42
        self.assertIn("Z2_RETREAT_DISABLED", {x["code"] for x in api.check(c,out)}, "Z2_RETREAT_OFF_TOOTH")

    def test_12_pending_rules_and_equipment_are_explicit(self):
        api = self.api(); c = base_case(); c["obstacles"] = [hole()]
        c["policies"]["opening_rule"] = "reject"
        out = api.evaluate(c)
        self.assertEqual(out["status"], "rejected")
        self.assertIn("UNSUPPORTED_OPENING_POLICY", failures(out))
        c["policies"]["opening_rule"] = "g_research"
        c["obstacles"] = [hole("loaded_equipment",[200,500,500,900])]
        out = api.evaluate(c)
        self.assertEqual(out["status"], "rejected")
        self.assertIn("UNSUPPORTED_EQUIPMENT_CAPABILITY", failures(out))
        self.assertFalse(out["product_authorized"])

    def test_13_layers_use_positive_intersection(self):
        api = self.api(); c = base_case()
        beam = dict(id="beam",type="beam",rect=[0,1000,3740,1300],bottom_z=2539,top_z=2800)
        c["obstacles"] = [beam]
        out = api.evaluate(c)
        self.assertEqual(out["status"], "geometry_ok", "Z2_LAYER_TOUCH_IS_NOT_OVERLAP")
        beam["bottom_z"] -= 1; out = api.evaluate(c)
        self.assertEqual(out["status"], "rejected")
        self.assertIn("UNSUPPORTED_FLAT_BEAM_INTERSECTION", failures(out))

    def test_14_complete_factor_enumeration(self):
        rows = list(factor_cases())
        self.assertEqual(len(rows), 3840, "Z2_COMPLETE_CARTESIAN_PRODUCT")
        self.assertEqual(len({json.dumps(r["factors"],sort_keys=True) for r in rows}), 3840)
        self.assertEqual({r["factors"]["shape"] for r in rows}, {"rectangle","L","U"})
        self.assertEqual({r["factors"]["corner"] for r in rows}, {"min-min","min-max","max-min","max-max"})
        self.assertTrue(any(r["name"] == "opening-gap-y376" for r in targeted_cases()))

    def test_15_input_is_never_mutated_or_upgraded(self):
        api = self.api(); c = base_case(); before = deepcopy(c)
        out = api.evaluate(c)
        self.assertEqual(c, before, "Z2_INPUT_MUTATION")
        self.assertEqual(out["input"], before)
        self.assertEqual(out["scope"], "research_only")
        self.assertFalse(out["product_authorized"])
        self.assertEqual(out["native_world_validation"], "not_run")
        bad = deepcopy(c); bad["policies"]["surprise"] = True
        self.assertIn("Z2_POLICY_FIELDS", failures(api.evaluate(bad)), "Z2_UNKNOWN_FLAG_MUST_REJECT")

    def test_16_all_member_and_panel_limits_are_independent(self):
        api = self.api(); c = base_case(); out = api.construct(c)
        c["limits"]["members"] = len(out["members"]) - 1
        self.assertIn("Z2_CAPACITY_MEMBERS", {x["code"] for x in api.check(c,out)}, "Z2_MEMBER_CAPACITY_TOOTH")
        c = base_case(); c["limits"]["panels"] = 1
        self.assertIn("Z2_CAPACITY_PANELS", {x["code"] for x in api.check(c,out)}, "Z2_PANEL_CAPACITY_TOOTH")
        c = base_case(); c["limits"]["seams_per_axis"] = 1
        self.assertIn("Z2_CAPACITY_SEAMS", {x["code"] for x in api.check(c,out)}, "Z2_SEAM_CAPACITY_TOOTH")

    def test_17_sources_cannot_be_forged_to_bypass_geometry(self):
        api = self.api()
        from r03_composition.adversarial import attacks
        for attack in attacks():
            with self.subTest(attack=attack["name"]):
                found = api.check(attack["case"], attack["result"])
                self.assertIn(attack["expected_code"], {v["code"] for v in found},
                              "Z2_ADVERSARIAL_" + attack["name"])

    def test_18_short_bridge_never_waives_true_r43(self):
        api = self.api(); c = base_case(959,1872); c["parameters"]["gap"] = 3
        c["threshold"] = {"num":40,"den":4}
        self.assertEqual(api.evaluate(c)["status"], "geometry_ok", "Z2_R43_BOUNDARY_CONTROL")
        c["threshold"] = {"num":41,"den":4}
        out = api.evaluate(c)
        self.assertIn("Z2_R43_BEARING", failures(out), "Z2_TRUE_SEAM_NOT_SHORT_BRIDGE")
        self.assertEqual(out["status"], "rejected")

    def test_19_none_disables_all_three_retreat_routes(self):
        api = self.api()
        c = next(r["case"] for r in targeted_cases()
                 if r["name"] == "S45COL-min-min-u-none-1")
        out = api.construct(c)
        self.assertIsNone(out["raw_reference"].get("p182"), "Z2_P182_ROUTE_DISABLED")
        self.assertIsNone(out["moved_a"], "Z2_G7_ROUTE_DISABLED")
        self.assertIsNone(out["moved_b"], "Z2_SHORT_FACE_ROUTE_DISABLED")

    def test_20_true_boundary_extension_is_coverage_not_a_main_end_stop(self):
        api = self.api(); c = base_case()
        c["room"]["outer"] = [[0,0],[3740,0],[3740,3301],[1900,3301],
                              [1900,3001],[1500,3001],[1500,3301],[0,3301]]
        c["layout"]["corner"] = "max-max"; c["policies"]["r_butt"] = False
        out = api.construct(c); present = {v["code"] for v in api.check(c,out)}
        self.assertNotIn("Z2_REQUIRED_MAIN_FROM_INPUT", present, "Z2_TRUE_EXTENSION_COVERAGE")
        self.assertIn("Z2_R43_BEARING", present, "Z2_EXTENSION_DOES_NOT_WAIVE_BEARING")
        wrong = deepcopy(out); wrong["members"] = [m for m in wrong["members"] if m["id"] != 2]
        self.assertIn("Z2_REQUIRED_MAIN_FROM_INPUT", {v["code"] for v in api.check(c,wrong)},
                      "Z2_EXTENSION_REMOVAL_MUST_FAIL")


    def test_21_unverified_p182_preference_must_reject(self):
        api = self.api()
        c = next(r["case"] for r in targeted_cases()
                 if r["name"] == "TRIPLE-min-min-u-ft02-0")
        result = api.evaluate(c)
        self.assertEqual(result["status"], "rejected", "Z2_P182_PREFERENCE_MUST_REJECT")
        self.assertIn("Z2_P182_PREFERENCE_UNVERIFIED", failures(result),
                      "Z2_P182_PREFERENCE_REFUSAL_CODE")

    def test_22_checker_independence_checks_bare_relative_imports(self):
        self.api()
        checker = HERE / "r03_composition" / "checker.py"
        # Parse disposable sources; never execute the appended imports.
        allowed = checker.read_text(encoding="utf-8") + "\nfrom . import checker_geometry\n"
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / checker.name
            path.write_text(allowed, encoding="utf-8")
            self.assert_checker_independence(path)
            for statement in ("from . import geometry_helpers",
                              "from . import checker_geometry, generator as candidate"):
                with self.subTest(statement=statement):
                    path.write_text(allowed + statement + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "Z2_CHECKER_INDEPENDENCE",
                                                msg=f"Z2_CHECKER_INDEPENDENCE: {statement}"):
                        self.assert_checker_independence(path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
