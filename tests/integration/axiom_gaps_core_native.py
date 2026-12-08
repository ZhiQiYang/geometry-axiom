"""D6b exact source-name identity through the public native K API."""
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests.test_geo261_native_kernel import kernel_only_native


class AxiomGapsCoreNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = kernel_only_native()
        client = build.compile(ROOT / "tests/integration/axiom_gaps_core_native.c", "axiom-gaps-core-client")
        cls.executable = build.link("axiom-gaps-core", [client, build.geometry_object,
                                   build.named_values_object])

    def assert_case(self, clause):
        result = subprocess.run([str(self.executable), clause], capture_output=True,
                                text=True, timeout=10)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("PASS " + clause + " ", result.stdout)
        print(result.stdout, end="", flush=True)

    def test_D6b_unknown_name_cannot_bind_to_existing_prefix(self):
        self.assert_case("D6b")


if __name__ == "__main__":
    unittest.main(verbosity=2)
