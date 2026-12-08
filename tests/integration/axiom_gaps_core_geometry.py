"""Behavioral regressions for surviving K geometry mutations.

Run: python -m unittest tests.integration.axiom_gaps_core_geometry -v
Mutation receipts and the exact existing-suite scope live in
tests/diagnostics/axiom-gaps/core/.  These tests use public typed inputs and
observable geometry or validation results, never source-text assertions.
"""
from pathlib import Path
import importlib.util
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if importlib.util.find_spec("geometry_kernel") is None:
    sys.path.insert(0, str(ROOT / "geometry-core"))

from geometry_kernel import (EvaluationError, FrameDef, RegionDef, RegionSetDef, frame)


def rectangle(x0, y0, x1, y1):
    return RegionDef(((x0, y0), (x1, y0), (x1, y1), (x0, y1)))


class AxiomGapsCoreGeometry(unittest.TestCase):
    def assert_invalid(self, code, operation):
        with self.assertRaises(EvaluationError) as error:
            operation()
        self.assertEqual(("INVALID", code), (error.exception.status, error.exception.code))

    def test_D1_negative_coordinate_limit_is_inclusive_but_not_expandable(self):
        allowed = frame((-100_000_000, 0, 0), (1, 0, 0), (0, 1, 0))
        self.assertEqual((-100_000_000, 0, 0), allowed.world((0, 0)))
        self.assert_invalid("COORD_RANGE", lambda:
                            frame((-100_000_001, 0, 0), (1, 0, 0), (0, 1, 0)))

    def test_I1_explicit_frame_rejects_left_handed_unit_axes(self):
        # Every vector is a unit cardinal axis; only U x V = N fails.
        right = FrameDef((7, 11, 13), (0, 1, 0), (0, 0, 1), (1, 0, 0))
        self.assertEqual((12, 13, 16), right.world((2, 3), 5))
        self.assert_invalid("FACE_FRAME", lambda:
                            FrameDef((7, 11, 13), (0, 1, 0), (0, 0, 1), (-1, 0, 0)))

    def test_D3_source_vertex_keys_keep_authored_ring_and_hole_order(self):
        outer = ((0, 0), (8, 0), (8, 8), (0, 8))
        hole = ((2, 2), (2, 6), (6, 6), (6, 2))
        keys = (41, 7, 90, 2, 81, 5, 63, 12)
        region = RegionDef(outer, (hole,), vertex_keys=keys)
        # A source key follows its vertex, including the hole's own winding.
        self.assertEqual(tuple(zip(keys, (*outer, *hole))),
                         tuple(zip(region.vertex_keys, (*region.outer, *region.holes[0]))))

    def test_I11_one_mm_positive_overlap_is_not_boundary_contact(self):
        first = rectangle(0, 0, 3, 3)
        touching = rectangle(3, 1, 5, 2)
        self.assertEqual((first, touching), RegionSetDef((first, touching)).components)
        # The intersection [2,3] x [1,2] has area 1; integer corner samples
        # are all on a boundary and cannot substitute for exact midpoints.
        overlapping = rectangle(2, 1, 5, 2)
        self.assert_invalid("REGION_COMPONENT_OVERLAP", lambda:
                            RegionSetDef((first, overlapping)))

    def test_I2_nested_holes_are_invalid_in_either_declaration_order(self):
        outer = ((0, 0), (20, 0), (20, 20), (0, 20))
        larger = ((3, 3), (17, 3), (17, 17), (3, 17))
        smaller = ((7, 7), (9, 7), (9, 9), (7, 9))
        # Neither pair of rings touches.  Testing only whether the new hole
        # lies in an earlier hole misses a later hole surrounding the first.
        self.assert_invalid("REGION_HOLE_OVERLAP", lambda:
                            RegionDef(outer, (larger, smaller)))
        self.assert_invalid("REGION_HOLE_OVERLAP", lambda:
                            RegionDef(outer, (smaller, larger)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
