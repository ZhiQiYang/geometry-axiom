"""H2: actual L/hole/beam pairs stay explicitly outside finite policies.

Research construction is not product permission. The cases use the main
unified oracle unchanged and real native boundary/RC inputs, not fake tags.
"""
from copy import deepcopy
import unittest

from test_framing_template import FramingTemplateHarness
from r03_composition.api import evaluate
from r03_composition.cases import base_case, hole, room

TEMPLATES = {
    "notch": dict(id="flat-ceiling", version=3, policyFingerprint=
                  "8d734a5128ac6e9e7ed486dbd7f86fc22997bb9a0f38cefd2ad314ecf14f87fc"),
    "openings": dict(id="flat-ceiling", version=4, policyFingerprint=
                     "48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225"),
}
BEAM = dict(id="beam-2", type="beam", rect=[0, 1700, 3740, 2000],
            bottom_z=2505, top_z=2800)


class H2ShapeCombinations(FramingTemplateHarness):
    def combine(self, *, shape, with_hole, with_beam, profile, marker):
        case = base_case()
        case["room"]["outer"] = room(shape, 3740, 3301)
        case["policies"].update(seam_retreat="none", r_butt=False)
        if with_hole:
            case["obstacles"].append(hole("light_recessed", [200, 500, 280, 580]))
        if with_beam:
            case["obstacles"].append(deepcopy(BEAM))
        research = evaluate(case)
        self.assertFalse(research["product_authorized"], marker + "_RESEARCH_IS_NOT_PERMISSION")
        self.assertEqual("research_only", research["scope"])
        self.assertEqual("rejected" if with_beam else "geometry_ok", research["status"],
                         marker + "_MAIN_UNIFIED_ORACLE_CASE")
        if with_beam:
            self.assertIn("UNSUPPORTED_FLAT_BEAM_INTERSECTION",
                          [row["code"] for row in research["diagnostics"]],
                          marker + "_REAL_BEAM_LAYER_INTERSECTION")
            self.assertIn("G_BEAM_FLAT_CLEARANCE",
                          [row["code"] for row in research["independent_failures"]],
                          marker + "_INDEPENDENT_PHYSICAL_REJECTION")
        else:
            self.assertEqual([], research["independent_failures"], marker + "_INDEPENDENT_CHECK")
        self.ok("reset")
        command = "line surface 1 origin 0 0 2500 u +x v +y outline " + " ".join(
            f"{x},{y}" for x, y in case["room"]["outer"])
        if with_hole:
            command += " hole 200,500 280,500 280,580 200,580"
        self.ok(command)
        self.seed_sources()
        if with_beam:
            self.ok("line beam 2 along x from 0 to 3740 at 1850 width 300 depth 295 top 2800")
        self.ok("line spec h2_combo_redo 7")
        self.ok("line undo")
        # The existing read/1 is intentionally usable on T-only sources; the
        # preview must recognize the real new immutable pair and finite scope.
        request = super().request()
        request["template"] = deepcopy(TEMPLATES[profile])
        if profile == "openings":
            request["openings"] = [{"key": "h0", "kind": "light_recessed",
                                    "classificationSource": "explicit H2 combination fixture"}]
        before, identity = self.snapshot(), self.ok("identity-read")
        result = self.packet("framing-template-preview", request)
        self.assertFalse(result.get("ok"), marker + ": " + repr(result))
        self.assertEqual("UNSUPPORTED_SCOPE", result.get("code"), marker + "_EXPLICIT_SCOPE")
        self.assertTrue(isinstance(result.get("error"), str) and result["error"].strip(),
                        marker + "_ACTIONABLE_MESSAGE")
        self.assertNotIn("preview", result, marker + "_NO_PARTIAL_CANDIDATE")
        self.assertNotIn("ownerKey", result, marker + "_NO_OWNER")
        self.assertEqual(before, self.snapshot(), marker + "_WORLD_REVISION_NEWID_ZERO_WRITE")
        self.assertEqual(identity, self.ok("identity-read"), marker + "_IDENTITY_ZERO_WRITE")
        self.ok("line redo")
        self.assertIn("spec h2_combo_redo 7\n", self.ok("dump")["text"], marker + "_REDO_PRESERVED")

    def test_H2_pair_L_hole_uses_real_six_edges_and_native_hole(self):
        self.combine(shape="L", with_hole=True, with_beam=False, profile="notch",
                     marker="H2_PAIR_L_HOLE")

    def test_H2_pair_L_beam_never_omits_the_unselected_intersecting_beam(self):
        self.combine(shape="L", with_hole=False, with_beam=True, profile="notch",
                     marker="H2_PAIR_L_BEAM")

    def test_H2_pair_hole_beam_never_omits_the_unselected_intersecting_beam(self):
        self.combine(shape="rectangle", with_hole=True, with_beam=True, profile="openings",
                     marker="H2_PAIR_HOLE_BEAM")


if __name__ == "__main__":
    unittest.main(verbosity=2)
