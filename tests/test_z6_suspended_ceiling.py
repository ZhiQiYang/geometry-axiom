"""Z6: a real second-domain consumer, independent checks and bounded negatives.

Only-T failures are named assertions before imports, never import/setup errors.
The fixture is synthetic coordination geometry, not a certified ceiling system.
"""
import ast
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "geometry-templates/suspended_ceiling"
FIXTURE = ROOT / "tests/fixtures/z6_suspended_ceiling.json"
sys.path.insert(0, str(ROOT / "geometry-core"))
_CLIENT_DIRECTORY = None


def build_client(repo, destination):
    command = [*shlex.split(os.environ.get("CC", "cc")), "-std=c11", "-O2",
               "-Werror=implicit-function-declaration",
               str(repo / "geometry-templates/suspended_ceiling/grid_client.c"),
               str(repo / "geometry-core/kernel/geometry.c"),
               str(repo / "geometry-core/kernel/grid.c"), "-o", str(destination)]
    child = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if child.returncode:
        raise RuntimeError("Z6_GRID_BUILD (not an expected assertion red): " + child.stdout + child.stderr)
    print("Z6_BUILD " + json.dumps({"command": command, "exit": child.returncode,
          "stdout": child.stdout, "stderr": child.stderr}, sort_keys=True))
    return destination


def spec_digest(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def read_spec(small=False, rectangle=False):
    spec = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if small:
        spec["room"].update(width=1200, depth=1200)
    if rectangle:
        spec["module"][0] = 1200
        spec["grid_origin"][0] = 1200
        spec["panel"]["size"][0] = 1195
    return spec


def load_file(name, path):
    handle = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(handle)
    handle.loader.exec_module(module)
    return module


def reference_violations(template, core):
    """Closed import surface plus reverse-reference audit; runtime tested below."""
    errors = []
    allowed = {"argparse", "hashlib", "json", "os", "pathlib", "subprocess", "geometry_kernel"}
    forbidden_calls = {"__import__", "eval", "exec", "compile", "globals", "locals"}
    for path in sorted(template.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [entry.name for entry in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""] if node.level == 0 else ["<relative>"]
            else:
                names = []
            for name in names:
                if name.split(".")[0] not in allowed:
                    errors.append("Z6_TEMPLATE_IMPORT: " + path.name + ":" + name)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in forbidden_calls:
                errors.append("Z6_TEMPLATE_DYNAMIC_IMPORT: " + path.name)
            if isinstance(node, ast.Constant) and type(node.value) is str and re.search(r"woodworking|geometry_wood|wood_", node.value):
                errors.append("Z6_TEMPLATE_REFERENCE: " + path.name)
    for path in sorted(template.rglob("*")):
        if path.suffix not in (".c", ".h", ".inc"):
            continue
        source = re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text(encoding="utf-8"), flags=re.S)
        for include in re.findall(r"^\s*#\s*include\s+([^\n]+)", source, re.M):
            # 閉合清單：K 的 grid.h、本模板自己的 native.h、C 標準標頭。其他模板與宿主的標頭一律不在內。
            if include.strip() not in ('"../../geometry-core/kernel/grid.h"', '"native.h"', '<errno.h>', '<inttypes.h>',
                                       '<stdint.h>', '<stdio.h>', '<stdlib.h>', '<string.h>'):
                errors.append("Z6_TEMPLATE_NATIVE_INCLUDE: " + path.name + ":" + include.strip())
        if re.search(r"woodworking|geometry_wood|wood_|\b(system|popen|dlopen|LoadLibrary)\s*\(", source):
            errors.append("Z6_TEMPLATE_NATIVE_REFERENCE: " + path.name)
    for path in sorted(core.rglob("*")):
        if path.suffix not in (".py", ".c", ".h", ".inc", ".js") or not path.is_file():
            continue
        source = path.read_bytes().decode("utf-8")
        if path.suffix == ".py":
            tree = ast.parse(source)
            values = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    values.extend(entry.name for entry in node.names)
                elif isinstance(node, ast.ImportFrom):
                    values.append(node.module or "")
                elif isinstance(node, ast.Constant) and type(node.value) is str:
                    values.append(node.value)
            source = "\n".join(values)
        else:
            source = re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.S)
        if re.search(r"suspended[_-]ceiling", source):
            errors.append("Z6_CORE_REVERSE_REFERENCE: " + str(path.relative_to(core)))
    return errors


class SuspendedCeiling(unittest.TestCase):
    def products(self):
        global _CLIENT_DIRECTORY
        for name in ("oracle.py", "check.py", "grid_client.c"):
            self.assertTrue((TEMPLATE / name).is_file(),
                            "Z6_SECOND_DOMAIN_CONTRACT: missing independent template " + name)
        if _CLIENT_DIRECTORY is None:
            _CLIENT_DIRECTORY = tempfile.TemporaryDirectory(prefix="z6-public-k-")
            build_client(ROOT, Path(_CLIENT_DIRECTORY.name) / "grid-client")
        os.environ["GEOMETRY_Z6_GRID_CLIENT"] = str(Path(_CLIENT_DIRECTORY.name) / "grid-client")
        return (load_file("z6_oracle", TEMPLATE / "oracle.py"),
                load_file("z6_checker", TEMPLATE / "check.py"))

    def test_square_complete_coordination(self):
        oracle, checker = self.products()
        spec = read_spec()
        before = deepcopy(spec)
        layout = oracle.construct(spec)
        self.assertEqual([], checker.check(spec, layout), "Z6_COORDINATION")
        self.assertEqual(before, spec, "Z6_INPUT_IMMUTABLE")
        self.assertEqual(layout, oracle.construct(spec), "Z6_DETERMINISTIC")
        self.assertEqual({"perimeter": 4, "main": 3, "cross": 12, "secondary": 8},
                         dict(Counter(m["kind"] for m in layout["members"])), "Z6_MEMBER_COVERAGE")
        self.assertEqual((24, 9), (len(layout["panels"]), len(layout["hangers"])), "Z6_OBJECT_COUNTS")
        self.assertTrue(all(p["size"] == [595, 595] for p in layout["panels"]), "Z6_PANEL_NET")
        self.assertEqual(34800, sum(m["length"] for m in layout["members"]), "Z6_SPANS")

    def test_rectangle_module_and_border_cut(self):
        oracle, checker = self.products()
        spec = read_spec(rectangle=True)
        layout = oracle.construct(spec)
        self.assertEqual([], checker.check(spec, layout), "Z6_RECTANGULAR_MODULE")
        self.assertEqual({"perimeter": 4, "main": 2, "cross": 9},
                         dict(Counter(m["kind"] for m in layout["members"])), "Z6_RECTANGULAR_MEMBERS")
        self.assertEqual((12, 6), (len(layout["panels"]), len(layout["hangers"])))
        spec["room"].update(width=2501, depth=1901)
        layout = oracle.construct(spec)
        self.assertEqual([], checker.check(spec, layout), "Z6_CUT_BORDER")
        last = layout["panels"][-1]
        self.assertEqual([2400, 1800, 2501, 1901], last["cell"])
        self.assertEqual([96, 96], last["size"], "Z6_CUT_NET")

    def test_real_core_each_solid_and_definition_closure(self):
        from geometry_kernel import ValueType, canonical_bytes, evaluate, source_closure
        oracle, checker = self.products()
        spec = read_spec()
        layout = oracle.construct(spec)
        self.assertEqual([], checker.check(spec, layout))
        program, request = oracle.geometry_program(spec, layout)
        result = evaluate(program, request)
        self.assertEqual("COMPLETE", result.status, "Z6_CORE_COMPLETE")
        expected = {obj["id"]: obj for key in ("members", "panels") for obj in layout[key]}
        self.assertEqual(set(expected), {r.output_tag[0] for r in result.records}, "Z6_CORE_IDENTITIES")
        self.assertEqual(len(expected), len(result.records))
        for record in result.records:
            item = expected[record.output_tag[0]]
            if "cell" in item:
                volume = item["size"][0] * item["size"][1] * spec["panel"]["thickness"]
                x0, y0, x1, y1 = item["bounds"]
                low, high = [x0, y0, 0], [x1, y1, spec["panel"]["thickness"]]
            else:
                profile = spec["trim"] if item["kind"] == "perimeter" else spec["tee"]
                if item["kind"] == "perimeter":
                    area = profile["leg"]*profile["thickness"] + profile["thickness"]*(profile["height"]-profile["thickness"])
                    low, high = [*item["a"], -profile["thickness"]], [*item["b"], profile["height"]-profile["thickness"]]
                    side = item["id"].split(":")[1]
                    axis = 0 if side in ("west", "east") else 1
                    if side in ("west", "south"):
                        high[axis] += profile["leg"]
                    else:
                        low[axis] -= profile["leg"]
                else:
                    area = profile["flange"]*profile["flange_thickness"] + profile["web"]*(profile["height"]-profile["flange_thickness"])
                    low, high = [*item["a"], -profile["flange_thickness"]], [*item["b"], profile["height"]-profile["flange_thickness"]]
                    axis = 0 if item["axis"] == "y" else 1
                    low[axis] -= profile["flange"]//2
                    high[axis] += profile["flange"]//2
                volume = area * item["length"]
            self.assertEqual(str(volume), record.mesh["volume_mm3"], "Z6_CORE_VOLUME:" + item["id"])
            self.assertEqual("closed", record.mesh["closure"], "Z6_CORE_CLOSURE")
            points = record.mesh["vertices_mm"]
            bounds = [[min(p[i] for p in points) for i in range(3)], [max(p[i] for p in points) for i in range(3)]]
            translated = [[p[i]+spec["room"]["origin"][i] for i in range(3)] for p in (low, high)]
            self.assertEqual(translated, bounds, "Z6_CORE_FRAME:" + item["id"])
            for features in record.mesh["face_sources"]:
                self.assertTrue(all(f.origin_handle == ("suspended-ceiling", item["id"]) for f in features),
                                "Z6_CORE_PROVENANCE")
        closure = source_closure(program, tuple(root.node for root in request.roots))
        definitions = [s for s in closure if s.value_type == ValueType.DEFINITION]
        self.assertEqual(1, len(definitions), "Z6_SOURCE_CLOSURE")
        self.assertEqual(canonical_bytes(spec), definitions[0].value.content, "Z6_SOURCE_DEFINITION_BYTES")
        self.assertEqual(len(expected)+1, len(closure), "Z6_SOURCE_CLOSURE")
        self.assertEqual(tuple(closure), result.sources)
        changed = deepcopy(spec)
        changed["suspension"]["drop"] += 1
        second, _ = oracle.geometry_program(changed, oracle.construct(changed))
        self.assertNotEqual(program.snapshot_identity, second.snapshot_identity, "Z6_NON_GEOMETRIC_DEFINITION_IDENTITY")
        print("Z6_CORE solids=51 typed_sources=52 volumes_bounds_provenance=51")

    def test_core_capability_gaps_are_explicit_refusals(self):
        from geometry_kernel import EvaluationError, FrameDef, RegionDef
        cases = (
            ("COORD_RANGE", lambda: RegionDef(((0, 0), (24, 0), (24, Fraction(1, 2)), (0, Fraction(1, 2))))),
            ("COORD_RANGE", lambda: FrameDef((Fraction(5, 2), 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))),
            ("REGION_EDGE", lambda: RegionDef(((0, 0), (10, 0), (9, 10), (0, 10)))),
            ("FACE_FRAME", lambda: FrameDef((0, 0, 0), (1, 1, 0), (0, 0, 1), (1, -1, 0))),
        )
        for code, action in cases:
            with self.subTest(code=code):
                with self.assertRaises(EvaluationError) as caught:
                    action()
                self.assertEqual(("INVALID", code), (caught.exception.status, caught.exception.code), "Z6_CAPABILITY_GAP")
        print("Z6_GAPS fractional_profile=COORD_RANGE symmetric_2.5mm=COORD_RANGE diagonal_profile=REGION_EDGE diagonal_frame=FACE_FRAME")

    def test_input_rejection_and_original_limits(self):
        oracle, _ = self.products()
        cases = []
        for value in (True, 0.5, -1, 100_000_001):
            s = read_spec(); s["room"]["width"] = value
            cases.append((s, "Z6_INTEGER_MM"))
        s = read_spec(); s["room"].update(width=12000, depth=6000)
        cases.append((s, "Z6_CAPACITY"))
        s = read_spec(); s["room"]["width"] = 2410
        cases.append((s, "Z6_SCOPE_SLIVER"))
        s = read_spec(); s["tee"]["web"] = 1
        cases.append((s, "Z6_SCOPE_PROFILE"))
        s = read_spec(); s["panel"]["min_bearing"] = 10
        cases.append((s, "Z6_PANEL_BEARING"))
        s = read_spec(); s["extra"] = "ignored?"
        cases.append((s, "Z6_INPUT_SCHEMA"))
        for spec, code in cases:
            before = deepcopy(spec)
            with self.subTest(code=code):
                with self.assertRaises(oracle.OracleError, msg=code) as caught:
                    oracle.construct(spec)
                self.assertEqual(code, caught.exception.code)
                self.assertEqual(before, spec, "Z6_REJECTION_ATOMIC")

    def test_one_mm_sweep_both_modules_and_phases(self):
        oracle, checker = self.products()
        counts = Counter()
        for width in range(2471, 2492):
            for depth in range(1871, 1892):
                for rectangle in (False, True):
                    for half_phase in (False, True):
                        spec = read_spec(rectangle=rectangle)
                        spec["room"].update(width=width, depth=depth)
                        if half_phase:
                            spec["grid_origin"] = [spec["module"][0]//2, 300]
                        layout = oracle.construct(spec)
                        self.assertEqual([], checker.check(spec, layout), f"Z6_SCAN:{width}:{depth}:{rectangle}:{half_phase}")
                        counts.update(cases=1, members=len(layout["members"]), panels=len(layout["panels"]), hangers=len(layout["hangers"]))
        self.assertEqual(1764, counts["cases"])
        print("Z6_SCAN " + json.dumps(dict(counts), sort_keys=True))

    def test_checker_rejects_semantic_output_mutations(self):
        oracle, checker = self.products()
        spec = read_spec()
        baseline = oracle.construct(spec)
        controls = (
            ("main_missing", "Z6_MEMBER_COVERAGE", lambda p: p["members"].pop(4)),
            ("panel_missing", "Z6_PANEL_COVERAGE", lambda p: p["panels"].pop()),
            ("false_support", "Z6_PANEL_SUPPORT", lambda p: p["panels"][0]["supports"].update(west="not-a-member")),
            ("false_bearing", "Z6_PANEL_BEARING", lambda p: p["panels"][0]["bearings"].update(west=999)),
            ("nominal_panel", "Z6_PANEL_NET", lambda p: p["panels"][0].update(bounds=[0, 0, 600, 600], size=[600, 600])),
            ("nailed_panel", "Z6_FIXING", lambda p: p["panels"][0].update(fixing="nailed")),
            ("hanger_end", "Z6_HANGER_SPACING", lambda p: p["hangers"].pop(2)),
            ("wrong_world", "Z6_WORLD", lambda p: p["members"][0].update(world_a=[0, 0, 0])),
            ("duplicate_panel", "Z6_IDENTITY", lambda p: p["panels"].append(deepcopy(p["panels"][0]))),
        )
        for name, marker, mutate in controls:
            altered = deepcopy(baseline)
            mutate(altered)
            self.assertEqual([], checker.check(spec, baseline))
            self.assertTrue(any(item.startswith(marker + ":") for item in checker.check(spec, altered)),
                            "Z6_CHECKER_NEGATIVE:" + name + ":" + marker)
            self.assertEqual([], checker.check(spec, baseline))
        print("Z6_CHECKER_NEGATIVES cases=9 all_named=true")

    def test_checker_is_independent_and_accepts_other_valid_hangers(self):
        oracle, checker = self.products()
        tree = ast.parse((TEMPLATE / "check.py").read_text(encoding="utf-8"))
        imports = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        self.assertTrue(set(imports) <= {"hashlib", "json"}, "Z6_CHECKER_INDEPENDENCE")
        self.assertFalse(any(isinstance(n, ast.ImportFrom) for n in ast.walk(tree)), "Z6_CHECKER_INDEPENDENCE")
        spec = read_spec(small=True)
        layout = oracle.construct(spec)
        for h, y in zip(layout["hangers"], (300, 900)):
            h["at"][1] = y
            h["lower"][1] = h["upper"][1] = spec["room"]["origin"][1] + y
        for key in ("members", "panels", "hangers"):
            layout[key].reverse()
        self.assertEqual([], checker.check(spec, layout), "Z6_CHECKER_NOT_A_REGENERATOR")
        for key in ("members", "panels", "hangers"):
            for field in list(layout[key][0]):
                altered = deepcopy(layout)
                altered[key][0][field] = None
                self.assertTrue(checker.check(spec, altered)[0].startswith("Z6_OUTPUT_SCHEMA:"), field)

    def test_dependency_guard_and_its_two_negative_controls(self):
        self.products()
        self.assertEqual([], reference_violations(TEMPLATE, ROOT / "geometry-core"), "Z6_DEPENDENCY_DIRECTION")
        with tempfile.TemporaryDirectory(prefix="z6-guard-") as directory:
            root = Path(directory); template = root / "template"; core = root / "core"
            template.mkdir(); core.mkdir()
            a, b = template / "consumer.py", core / "kernel.py"
            a.write_text("from geometry_kernel import RegionDef\n", encoding="utf-8")
            b.write_text("value = 1\n", encoding="utf-8")
            self.assertEqual([], reference_violations(template, core))
            c = template / "client.c"
            c.write_text('#include "../../geometry-core/kernel/grid.h"\n', encoding="utf-8")
            self.assertEqual([], reference_violations(template, core))
            c.write_text('#include "../../geometry-templates/woodworking/native/panel_support.h"\n', encoding="utf-8")
            self.assertTrue(reference_violations(template, core)[0].startswith("Z6_TEMPLATE_NATIVE_INCLUDE:"))
            c.write_text('#include "native.h"\n#include <stdint.h>\n#include <string.h>\n', encoding="utf-8")
            self.assertEqual([], reference_violations(template, core))
            for foreign in ('"../woodworking/native.h"', '"../woodworking/native/native.h"', '"../../geometry-app/native/native.h"', '<native.h>'):
                c.write_text('#include ' + foreign + '\n', encoding="utf-8")
                self.assertIn("Z6_TEMPLATE_NATIVE_INCLUDE: client.c:" + foreign, reference_violations(template, core))
            c.write_text('#include "../../geometry-core/kernel/grid.h"\n', encoding="utf-8")
            self.assertEqual([], reference_violations(template, core))
            a.write_text("from geometry_woodworking import contract\n", encoding="utf-8")
            self.assertTrue(reference_violations(template, core)[0].startswith("Z6_TEMPLATE_IMPORT:"))
            a.write_text("from geometry_kernel import RegionDef\n", encoding="utf-8")
            self.assertEqual([], reference_violations(template, core))
            b.write_text("import suspended_ceiling\n", encoding="utf-8")
            self.assertTrue(reference_violations(template, core)[0].startswith("Z6_CORE_REVERSE_REFERENCE:"))
            b.write_text("value = 1\n", encoding="utf-8")
            self.assertEqual([], reference_violations(template, core))

    def test_isolated_runtime_has_no_other_template_or_host(self):
        self.products()
        with tempfile.TemporaryDirectory(prefix="z6-isolation-") as directory:
            root = Path(directory)
            shutil.copytree(ROOT / "geometry-core/geometry_kernel", root / "geometry-core/geometry_kernel",
                            ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(TEMPLATE, root / "geometry-templates/suspended_ceiling")
            native = root / "geometry-core/kernel"
            native.mkdir()
            for name in ("geometry.c", "geometry.h", "grid.c", "grid.h", "types.h"):
                shutil.copy2(ROOT / "geometry-core/kernel" / name, native / name)
            client = build_client(root, root / "grid-client")
            (root / "spec.json").write_text(json.dumps(read_spec(small=True)), encoding="utf-8")
            script = """import importlib.abc, importlib.util, json, pathlib, sys
root = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'geometry-core'))
class BlockOtherDomain(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if any(name in fullname for name in ('woodworking', 'geometry_app', 'modeling', 'geometry_rectangular')):
            raise AssertionError('Z6_ISOLATION_IMPORT:' + fullname)
sys.meta_path.insert(0, BlockOtherDomain())
def load(name):
    spec = importlib.util.spec_from_file_location(name, root / 'geometry-templates/suspended_ceiling' / (name + '.py'))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod
oracle, checker = load('oracle'), load('check')
spec = json.loads((root / 'spec.json').read_text())
layout = oracle.construct(spec)
assert checker.check(spec, layout) == [], 'Z6_ISOLATED_CHECK'
result = oracle.evaluate_geometry(spec, layout)
assert result.status == 'COMPLETE' and len(result.records) == 11, 'Z6_ISOLATED_CORE'
loaded = [str(pathlib.Path(m.__file__).resolve()) for name,m in sys.modules.items()
          if name.startswith('geometry_kernel') and getattr(m, '__file__', None)]
assert loaded and all(pathlib.Path(p).is_relative_to(root) for p in loaded), 'Z6_ISOLATED_PATH'
assert not (root / 'geometry-templates/woodworking').exists() and not (root / 'geometry-app').exists()
print('Z6_ISOLATION solids=11 host=absent other_templates=absent loaded_kernel_files=' + str(len(loaded)))
"""
            (root / "run.py").write_text(script, encoding="utf-8")
            child = subprocess.run([sys.executable, "-I", "-B", str(root / "run.py")], cwd=root,
                                   capture_output=True, text=True, timeout=60,
                                   env=dict(os.environ, GEOMETRY_Z6_GRID_CLIENT=str(client)))
            self.assertEqual(0, child.returncode, "Z6_ISOLATION_PROCESS\n" + child.stdout + child.stderr)
            self.assertIn("Z6_ISOLATION solids=11", child.stdout)
            print(child.stdout.strip())

    def test_cli_outputs_full_layout_and_real_geometry_summary(self):
        self.products()
        with tempfile.TemporaryDirectory(prefix="z6-cli-") as directory:
            spec = Path(directory) / "input.json"
            spec.write_text(json.dumps(read_spec(small=True)), encoding="utf-8")
            command = [sys.executable, "-I", "-B", "-c",
                       "import runpy,sys;sys.path.insert(0,sys.argv.pop(1));sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')",
                       str(ROOT / "geometry-core"), str(TEMPLATE / "oracle.py"), str(spec), "--geometry"]
            child = subprocess.run(command, capture_output=True, text=True, timeout=60)
            self.assertEqual(0, child.returncode, "Z6_CLI\n" + child.stderr)
            output = json.loads(child.stdout)
            self.assertEqual((7, 4, 2), tuple(len(output[k]) for k in ("members", "panels", "hangers")))
            self.assertEqual("COMPLETE", output["ideal_geometry"]["status"])
            self.assertEqual(11, len(output["ideal_geometry"]["components"]))

    def test_existing_c_kernel_owns_coordinate_expansion(self):
        self.products()
        binary = os.environ["GEOMETRY_Z6_GRID_CLIENT"]
        for arguments, expected in (((2, 20, 6, 512), [2, 8, 14]),
                                    ((-12, 13, 6, 512), [-12, -6, 0, 6, 12]),
                                    ((600, 3600, 1200, 512), [600, 1800, 3000]),
                                    ((10, 10, 3, 512), [])):
            child = subprocess.run([binary, *map(str, arguments)], capture_output=True, text=True, timeout=5)
            self.assertEqual(0, child.returncode, child.stderr)
            self.assertEqual(expected, json.loads(child.stdout), "Z6_K_LATTICE")
        for arguments, code, marker in (((0, 10, 1, 3), 3, "Z6_GRID_CAPACITY"),
                                        ((0, 10, 0, 512), 2, "Z6_GRID_RANGE"),
                                        (("0.5", 10, 1, 512), 2, "Z6_GRID_INPUT"),
                                        ((0, 10, 1, 513), 2, "Z6_GRID_RANGE")):
            child = subprocess.run([binary, *map(str, arguments)], capture_output=True, text=True, timeout=5)
            self.assertEqual(code, child.returncode)
            self.assertEqual("", child.stdout)
            self.assertIn(marker, child.stderr)

    def test_geometry_adapter_rejects_stale_or_noncanonical_layout(self):
        oracle, checker = self.products()
        spec = read_spec(small=True)
        baseline = oracle.construct(spec)
        mismatches = []
        changed_spec = deepcopy(spec); changed_spec["room"]["width"] += 600
        mismatches.append((changed_spec, baseline))
        forged = deepcopy(baseline); forged["spec_digest"] = "forged"
        self.assertTrue(checker.check(spec, forged)[0].startswith("Z6_SPEC_DIGEST:"))
        mismatches.append((spec, forged))
        reversed_ends = deepcopy(baseline)
        m = reversed_ends["members"][0]
        m["a"], m["b"] = m["b"], m["a"]
        m["world_a"], m["world_b"] = m["world_b"], m["world_a"]
        self.assertEqual([], checker.check(spec, reversed_ends), "Z6_RELATIONAL_EQUIVALENCE")
        mismatches.append((spec, reversed_ends))
        renamed = deepcopy(baseline); renamed["members"][0]["id"] = "renamed"
        for p in renamed["panels"]:
            p["supports"] = {k: "renamed" if v == "L:west" else v for k, v in p["supports"].items()}
        self.assertEqual([], checker.check(spec, renamed))
        mismatches.append((spec, renamed))
        for supplied_spec, supplied_layout in mismatches:
            with self.assertRaises(oracle.OracleError, msg="Z6_LAYOUT_SOURCE") as caught:
                oracle.geometry_program(supplied_spec, supplied_layout)
            self.assertEqual("Z6_LAYOUT_SOURCE", caught.exception.code)

    def test_checker_independently_rejects_world_and_capacity_overflow(self):
        oracle, checker = self.products()
        spec = read_spec(small=True)
        baseline = oracle.construct(spec)
        for group, field in (("panel", "thickness"), ("trim", "height")):
            altered_spec, altered = deepcopy(spec), deepcopy(baseline)
            altered_spec[group][field] = 100_000_000
            altered["spec_digest"] = spec_digest(altered_spec)
            if group == "panel":
                for p in altered["panels"]:
                    p["thickness"] = 100_000_000
            self.assertTrue(any(x.startswith("Z6_WORLD:") for x in checker.check(altered_spec, altered)), "Z6_CHECKER_D1")
        too_many = deepcopy(baseline)
        too_many["panels"] *= 65
        self.assertTrue(any(x.startswith("Z6_CAPACITY:") for x in checker.check(spec, too_many)), "Z6_CHECKER_CAPACITY")


if __name__ == "__main__":
    unittest.main()
