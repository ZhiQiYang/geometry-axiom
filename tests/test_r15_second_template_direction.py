"""R15: the existing dependency scanner rejects K -> any template.

The complete registered K tree is copied byte-for-byte. Native controls use the
real template headers; Python/JavaScript controls use inert W probes explicitly
registered only in temporary trees. No product source or scanner is rewritten.
This is static dependency evidence, not proof of a construction specification.
"""
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import architecture_contract as architecture
from architecture_contract import ContractError, Scanner, load_manifest, scan


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "geometry-core/domain-decoupling/product-architecture.json"
SECOND = "geometry-templates/suspended_ceiling/"
NATIVE_HEADERS = (
    "geometry-templates/woodworking/native/members.h",
    "geometry-templates/rectangular-grid/rectangular_grid.h",
    SECOND + "native.h",
)
DOMAINS = ("woodworking", "suspended_ceiling", "future_unspecified_domain")


class SecondTemplateDirection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.product = load_manifest(MANIFEST)
        cls.temporary = tempfile.TemporaryDirectory(prefix="r15-k-direction-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        (cls.root / "geometry-templates").mkdir()
        cls.core = [deepcopy(entry) for entry in cls.product["sources"] if entry["layer"] == "K"]
        for entry in cls.core:
            target = cls.root / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / entry["path"], target)
        cls.core_config = deepcopy(cls.product)
        cls.core_config.update(
            sourceRoots=["geometry-core", "geometry-templates"], sourceFiles=[],
            sources=cls.core, exclusions=[], htmlScriptRoutes=[],
            javascriptImportRoutes=[], htmlEmbedRoutes=[], trustedVendorBundles=[],
            searchRoots={"c": [".", "geometry-core/kernel"],
                         "python": ["geometry-core"], "javascript": ["geometry-core"]},
        )
        cls.baseline = scan(cls.root, cls.core_config)

    def setUp(self):
        self.config = deepcopy(self.core_config)
        self.added = set()
        self.assertTrue(self.baseline.ok, "R15_K_BASELINE: " + self.diagnostics(self.baseline))

    @staticmethod
    def diagnostics(result):
        return json.dumps([item.__dict__ for item in result.diagnostics], sort_keys=True)

    def register(self, relative, content, language, entry=None):
        target = self.root / relative
        self.assertFalse(target.exists(), "R15_PROBE_MUST_NOT_OVERWRITE_SOURCE: " + relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        self.addCleanup(target.unlink)
        self.config["sources"].append(deepcopy(entry) if entry else {
            "path": relative, "language": language, "layer": "W",
            "purpose": "Inert R15 dependency probe, only in a temporary source tree",
        })
        self.added.add(relative)

    def copy_template(self, relative):
        entries = [entry for entry in self.product["sources"] if entry["path"] == relative]
        self.assertEqual(1, len(entries), "R15_SECOND_TEMPLATE_W_REGISTRATION: " + relative)
        self.assertEqual("W", entries[0]["layer"], "R15_SECOND_TEMPLATE_W_REGISTRATION: " + relative)
        source = ROOT / relative
        self.assertTrue(source.is_file(), "R15_SECOND_TEMPLATE_SOURCE: " + relative)
        self.register(relative, source.read_bytes(), entries[0]["language"], entries[0])

    @contextmanager
    def append(self, relative, text):
        path = self.root / relative
        raw = path.read_bytes()
        path.write_bytes(raw + b"\n" + text.encode("utf-8"))
        try:
            yield
        finally:
            path.write_bytes(raw)

    def focused(self, *changed):
        """Use the original scanner and keep only unchanged baseline edges."""
        changed = set(changed) | self.added
        scanner = Scanner(self.root, self.config)
        try:
            scanner.validate_manifest()
        except ContractError as error:
            scanner.result.diagnostics.append(error.diagnostic)
            return scanner.result
        scanner.result.edges = [edge for edge in self.baseline.edges if edge.source not in changed]
        for relative in sorted(changed):
            try:
                source = (self.root / relative).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
                method = {"c": scanner.scan_c, "python": scanner.scan_python,
                          "javascript": scanner.scan_javascript}[scanner.entries[relative]["language"]]
                method(relative, source)
            except ContractError as error:
                scanner.result.diagnostics.append(error.diagnostic)
        scanner.directions()
        return scanner.result

    def assert_direction(self, result, source, target, chain=None):
        matches = [item for item in result.diagnostics
                   if item.code == "LAYER_DIRECTION" and item.direction == "K -> W"
                   and item.path == source and item.chain[-1] == target
                   and (chain is None or item.chain == tuple(chain))]
        self.assertTrue(matches, "R15_K_TEMPLATE_DIRECTION: " + self.diagnostics(result))
        return matches[0]

    def direction_round_trip(self, source, text, target, chain=None):
        clean = self.focused()
        self.assertTrue(clean.ok, "R15_GUARD_CLEAN: " + self.diagnostics(clean))
        with self.append(source, text):
            rejected = self.focused(source)
            diagnostic = self.assert_direction(rejected, source, target, chain)
        restored = self.focused(source)
        self.assertTrue(restored.ok, "R15_GUARD_RESTORED: " + self.diagnostics(restored))
        print(json.dumps({"control": "R15_K_TEMPLATE_DIRECTION", "source": source,
                          "target": target, "sequence": [0, 1, 0],
                          "diagnostic": diagnostic.__dict__}, sort_keys=True), flush=True)

    def test_all_actual_core_sources_scan_without_any_template(self):
        self.assertEqual({entry["path"] for entry in self.core}, set(self.baseline.sources))
        self.assertFalse(any((self.root / "geometry-templates").rglob("*.*")))
        for entry in self.core:
            self.assertEqual((ROOT / entry["path"]).read_bytes(), (self.root / entry["path"]).read_bytes())
        print("R15_K_ONLY_SOURCE_COUNT " + str(len(self.core)), flush=True)

    def test_native_second_template_is_registered_and_uses_only_core(self):
        for name in ("native.h", "native.c"):
            self.copy_template(SECOND + name)
        result = self.focused()
        self.assertTrue(result.ok, "R15_SECOND_TEMPLATE_SOURCE_CLOSURE: " + self.diagnostics(result))
        layers = {entry["path"]: entry["layer"] for entry in self.config["sources"]}
        self.assertTrue(any(edge.source.startswith(SECOND) and layers[edge.target] == "K"
                            for edge in result.edges), "R15_SECOND_TEMPLATE_MUST_CALL_K")
        self.assertTrue(all(layers[edge.target] == "K" or edge.target.startswith(SECOND)
                            for edge in result.edges if edge.source.startswith(SECOND)),
                        "R15_SECOND_TEMPLATE_MUST_NOT_USE_WOODWORKING")

    def test_actual_native_core_cannot_include_each_installed_template(self):
        for target in NATIVE_HEADERS:
            self.copy_template(target)
        for target in NATIVE_HEADERS:
            with self.subTest(template=target):
                source = "geometry-core/kernel/geometry.c"
                self.direction_round_trip(source, '#include "../../' + target + '"\n', target,
                                          [source, target])

    def test_actual_native_core_cannot_reach_any_template_through_header(self):
        targets = list(NATIVE_HEADERS)
        for target in targets:
            self.copy_template(target)
        future = "geometry-templates/future_unspecified_domain/probe.h"
        self.register(future, b"int future_probe;\n", "c")
        targets.append(future)
        source = "geometry-core/kernel/geometry.h"
        for target in targets:
            with self.subTest(template=target):
                self.direction_round_trip(source, '#include "../../' + target + '"\n', target,
                                          ["geometry-core/kernel/geometry.c", source, target])

    def test_actual_python_core_cannot_import_any_template(self):
        source = "geometry-core/geometry_kernel/canonical.py"
        for domain in DOMAINS:
            directory = "geometry-templates/" + domain
            module = "r15_probe_" + domain
            target = directory + "/" + module + ".py"
            self.register(target, b"value = 1\n", "python")
            self.config["searchRoots"]["python"].append(directory)
            with self.subTest(template=domain):
                self.direction_round_trip(source, "import " + module + "\n", target, [source, target])

    def test_actual_javascript_core_cannot_import_any_template_mjs(self):
        source = "geometry-core/interval-allocation.js"
        for domain in DOMAINS:
            target = "geometry-templates/" + domain + "/r15_probe.mjs"
            self.register(target, b"export const value = 1;\n", "javascript")
            with self.subTest(template=domain):
                self.direction_round_trip(source, 'import "../' + target + '";\n', target, [source, target])

    def test_unregistered_future_template_is_rejected(self):
        target = self.root / "geometry-templates/future_unspecified_domain/unregistered.h"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"int unregistered_probe;\n")
        self.addCleanup(target.unlink)
        result = self.focused()
        matches = [item for item in result.diagnostics if item.code == "SOURCE_UNREGISTERED"
                   and item.path == target.relative_to(self.root).as_posix()]
        self.assertTrue(matches, "R15_UNREGISTERED_TEMPLATE: " + self.diagnostics(result))
        print(json.dumps({"control": "R15_UNREGISTERED_TEMPLATE", "diagnostic": matches[0].__dict__}, sort_keys=True), flush=True)

    def test_direction_negative_control_detects_guard_withdrawal(self):
        source = "geometry-core/kernel/geometry.c"
        target = "geometry-templates/future_unspecified_domain/probe.h"
        self.register(target, b"int future_probe;\n", "c")
        with self.append(source, '#include "../../' + target + '"\n'):
            self.assert_direction(self.focused(source), source, target, [source, target])
            with patch.dict(architecture.ALLOWED, {"K": {"K", "W"}}):
                accepted = self.focused(source)
                self.assertTrue(accepted.ok, "R15_CONTROL_MUST_REACH_REMOVED_GATE: " + self.diagnostics(accepted))
                with self.assertRaisesRegex(AssertionError, "R15_K_TEMPLATE_DIRECTION") as caught:
                    self.assert_direction(accepted, source, target, [source, target])
            self.assert_direction(self.focused(source), source, target, [source, target])
        print(json.dumps({"control": "R15_DIRECTION_GUARD_WITHDRAWAL", "sequence": [0, 1, 0],
                          "assertion": str(caught.exception)}, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
