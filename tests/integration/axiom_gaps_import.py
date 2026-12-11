"""I66: fixed material versions cannot be silently substituted during import.

Run with the existing authoritative bridge through tests._bridge.  The fixture
is delegated to an instance; the existing DefinitionImport test class is not
inherited or re-exported, so this module contains only this new regression.
"""
import unittest

from tests import test_definition_import as fixtures


class AxiomGapsImport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bridge = fixtures.find_bridge()

    def setUp(self):
        self.fixture = fixtures.DefinitionImport(methodName="runTest")
        self.fixture.bridge = self.bridge
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()

    def test_I66_same_material_version_with_different_content_rejects_entire_import(self):
        f = self.fixture
        # The genuine exported binding closure refers to sharedwood@1, A=27.
        source = f.build_source()
        self.assertTrue(f.command("reset")["ok"])
        f.apply([{"op": "publish-material", "value":
                  f.material("sharedwood", 28, 33, "共享")}])
        before = f.command("dump")
        before_materials = f.engineering()["state"]["materials"]
        self.assertEqual(28, before_materials[0]["A"])

        reply = f.preview(source, {"rules": [], "bindings": [1]}, {})
        self.assertTrue(reply["ok"], reply)
        preview = reply["preview"]
        self.assertFalse(preview["valid"],
                         "KILLER[GAP_I66_IMPORT_FINGERPRINT]: sharedwood@1 A=27 cannot share target A=28")
        self.assertNotIn("token", preview,
                         "I66 fingerprint conflicts cannot create a confirmable import candidate")
        self.assertIn(("IMPORT_FINGERPRINT", "sharedwood@1"),
                      [(row["code"], row["name"]) for row in preview["conflicts"]])
        self.assertEqual(before, f.command("dump"), "I66 rejection preserves the exact current world and revision")
        self.assertEqual(before_materials, f.engineering()["state"]["materials"],
                         "I66 cannot overwrite the conflicting published material or import a partial prefix")


if __name__ == "__main__":
    unittest.main(verbosity=2)
