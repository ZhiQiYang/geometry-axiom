"""D21 guard through the real public model-package builder."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "geometry-core"))
from modeling import ModelError, build_package


class AxiomGapsCoreModeling(unittest.TestCase):
    def test_D21_unknown_explicit_shell_purpose_is_invalid(self):
        definitions = {
            "base_scene": "placement 1 origin 0 0 0 u +x v +y rect 0 0 10 10\n",
            "extensions": [{"kind": "shell", "id": 70, "uses": [
                {"placement_id": 1, "orientation": 1, "purpose": "boundary"}]}],
        }
        request = {"roots": [{"kind": "shell", "id": 70}], "role": "geometry",
                   "target": "surface-set", "allow_partial": False}
        accepted = build_package(definitions, request)
        self.assertEqual("COMPLETE", accepted["derived"]["status"])
        self.assertEqual("open", accepted["derived"]["objects"][0]["closure"])
        unknown = deepcopy(definitions)
        unknown["extensions"][0]["uses"][0]["purpose"] = "material-wall"
        with self.assertRaises(ModelError) as error:
            build_package(unknown, request)
        self.assertEqual(("INVALID", "D21", "PURPOSE"),
                         (error.exception.status, error.exception.clause, error.exception.code))
        self.assertEqual(["definitions", "extensions", "0", "uses", "0", "purpose"], error.exception.path)
        self.assertEqual("boundary", definitions["extensions"][0]["uses"][0]["purpose"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
