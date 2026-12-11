#!/usr/bin/env python3
"""Reproduce exact source mutants in private copies; never edit the worktree.

python tests/diagnostics/axiom-gaps/core/replay.py --new-only
GEOMETRY_MODEL_BASE=<fresh model-base> python .../replay.py --existing

An existing green result is scoped to the listed suites.  Compile/import errors
are not mutation kills.  A new kill must be a named unittest assertion failure.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
KERNEL = "geometry-core/geometry_kernel/"
PREFIX = "tests.integration.axiom_gaps_core_geometry.AxiomGapsCoreGeometry."
NATIVE_PREFIX = "tests.integration.axiom_gaps_core_native.AxiomGapsCoreNative."
PYTHON_SUITES = [
    "tests.test_geometry_kernel_geometry", "tests.test_geometry_kernel_graph",
    "tests.test_geometry_kernel_session", "tests.test_geometry_kernel_compatibility",
    "tests.test_geometry_kernel_runtime", "tests.test_geometry_source_runtime",
    "tests.test_geometry_host_sources", "tests.test_geometry_host_world",
    "tests.test_modeling_runtime", "tests.test_modeling_degenerate",
    "tests.test_section_profile_modeling",
]
NAMED_SUITES = ["tests.test_geo261_native_linear", "tests.test_geo261_native_document",
    "tests.test_geo261_engineering_sources", "tests.test_geo261_application_closure",
    "tests.test_geo261_candidate_product", "tests.test_geo261_grid_definitions_product"]


def case(identity, clause, source, old, new, test, behavior, mode="kernel", suites=None):
    return dict(id=identity, clause=clause, clauses=[clause], source=source, old=old, new=new,
                tests=[test], behavior=behavior, mode=mode,
                existing_suites=PYTHON_SUITES if suites is None else suites)


CASES = [
    case("D1-negative-limit", "D1", KERNEL+"types.py",
         "-COORDINATE_LIMIT <= value <= COORDINATE_LIMIT", "-COORDINATE_LIMIT - 1 <= value <= COORDINATE_LIMIT",
         PREFIX+"test_D1_negative_coordinate_limit_is_inclusive_but_not_expandable",
         "Frame origin -100000001 must be rejected although -100000000 is valid."),
    case("I1-handedness", "I1", KERNEL+"types.py",
         " or cross(self.u, self.v) != self.n:", ":",
         PREFIX+"test_I1_explicit_frame_rejects_left_handed_unit_axes",
         "Explicit unit cardinal axes still require U cross V to equal N."),
    case("D3-vertex-key-order", "D3", KERNEL+"types.py",
         "        _identity(self.vertex_keys)", "        object.__setattr__(self, \"vertex_keys\", tuple(sorted(self.vertex_keys)))",
         PREFIX+"test_D3_source_vertex_keys_keep_authored_ring_and_hole_order",
         "Vertex identity stays paired with the authored outer/hole vertex; numeric key order is not geometric order."),
    case("I11-thin-overlap", "I11", KERNEL+"types.py",
         "point = (Fraction(x0+x1, 2), Fraction(y0+y1, 2))", "point = ((x0+x1)//2, (y0+y1)//2)",
         PREFIX+"test_I11_one_mm_positive_overlap_is_not_boundary_contact",
         "An exact 1 mm2 component intersection is positive overlap; a shared edge remains legal."),
    case("I2-reverse-nested-holes", "I2", KERNEL+"types.py",
         " or ring_location(previous[0], hole):", ":",
         PREFIX+"test_I2_nested_holes_are_invalid_in_either_declaration_order",
         "A later, larger hole cannot surround an earlier hole; nesting is invalid in either declaration order."),
    case("D21-unknown-purpose", "D21", "geometry-app/geometry_app/model_codec.py",
         'if use["purpose"] not in ("boundary", "calculation-cap"):', 'if False:',
         "tests.integration.axiom_gaps_core_modeling.AxiomGapsCoreModeling.test_D21_unknown_explicit_shell_purpose_is_invalid",
         "Public package creation rejects an explicit unknown shell purpose with INVALID/D21/PURPOSE.", "host"),
    case("D6b-name-prefix", "D6b", "geometry-core/kernel/named_values.c",
         "if(!strcmp(store->values[i].name,name))return &store->values[i];",
         "if(!strncmp(store->values[i].name,name,strlen(name)))return &store->values[i];",
         NATIVE_PREFIX+"test_D6b_unknown_name_cannot_bind_to_existing_prefix",
         "A missing shorter spec name cannot resolve to another spec whose name starts with it.", "native", NAMED_SUITES),
]

BOOTSTRAP = r'''
import hashlib, importlib, json, pathlib, sys, unittest
root, isolated = map(pathlib.Path, sys.argv[1:3])
config=json.loads(sys.argv[3])
sys.path[:0]=[str(isolated/'geometry-core'),str(isolated/'geometry-app'),
             str(root/'geometry-core'),str(root/'geometry-templates/woodworking'),str(root)]
if config['mode']=='native':
    from tests.test_geo261_native_kernel import NativeBuild
    original_compile=NativeBuild.compile
    touched=[]
    def compile(self, source, name, defines=()):
        source=pathlib.Path(source)
        if source.parent==self.kernel and source.name==pathlib.Path(config['source']).name and str(source) not in touched:
            text=source.read_text()
            assert text.count(config['old'])==1, 'mutation anchor must be unique'
            if config['mutant']:
                source.write_text(text.replace(config['old'],config['new']))
            touched.append(str(source))
            print('COMPILED_SOURCE',source,hashlib.sha256(source.read_bytes()).hexdigest(),flush=True)
        return original_compile(self,source,name,defines)
    NativeBuild.compile=compile
else:
    import geometry_kernel
    if config['mode']=='host':
        import geometry_app.model_codec
        loaded=pathlib.Path(geometry_app.model_codec.__file__)
    else:
        loaded=pathlib.Path(importlib.import_module('geometry_kernel.'+pathlib.Path(config['source']).stem).__file__)
    assert loaded.resolve()==(isolated/config['source']).resolve(), str(loaded)
    print('LOADED_SOURCE',loaded,hashlib.sha256(loaded.read_bytes()).hexdigest(),flush=True)
suite=unittest.defaultTestLoader.loadTestsFromNames(config['suites'])
result=unittest.TextTestRunner(verbosity=2).run(suite)
print('RESULT_JSON '+json.dumps(dict(tests=result.testsRun,failures=len(result.failures),
      errors=len(result.errors),skipped=[dict(test=str(t),reason=reason) for t,reason in result.skipped])),flush=True)
if config['mode']=='native':
    assert touched, 'the intended K module must actually be compiled'
sys.exit(not result.wasSuccessful())
'''


def normalized(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def run_one(item, label, mutant, suites):
    output = HERE / "raw" / item["id"]
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="axiom-gap-core-") as temporary:
        isolated = Path(temporary)
        if item["mode"] != "native":
            package = "geometry_kernel" if item["mode"] == "kernel" else "geometry_app"
            parent = "geometry-core" if item["mode"] == "kernel" else "geometry-app"
            destination = isolated / parent / package
            shutil.copytree(ROOT / parent / package, destination, ignore=shutil.ignore_patterns("__pycache__"))
            if item["mode"] == "host":
                (isolated / "geometry-core").symlink_to(ROOT / "geometry-core", target_is_directory=True)
                (isolated / "geometry-templates").symlink_to(ROOT / "geometry-templates", target_is_directory=True)
            path = isolated / item["source"]
            source = path.read_text()
            if source.count(item["old"]) != 1:
                raise RuntimeError("Mutation anchor must be unique: " + item["id"])
            if mutant:
                path.write_text(source.replace(item["old"], item["new"]))
        configuration = dict(item, mutant=mutant, suites=suites)
        command = [sys.executable, "-B", "-c", BOOTSTRAP, str(ROOT), str(isolated), json.dumps(configuration)]
        start = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=900)
        stdout, stderr = output / (label + ".stdout.log"), output / (label + ".stderr.log")
        stdout.write_text(result.stdout); stderr.write_text(result.stderr)
        match = re.search(r"^RESULT_JSON (.+)$", result.stdout, re.M)
        report = json.loads(match.group(1)) if match else {}
        receipt = dict(command=command, environment={key: os.environ[key] for key in
                       ("GEOMETRY_MODEL_BASE", "GEOMETRY_TEST_BRIDGE", "CC", "TMPDIR") if key in os.environ},
                       returncode=result.returncode, seconds=round(time.monotonic()-start, 3),
                       stdout=str(stdout.relative_to(ROOT)), stderr=str(stderr.relative_to(ROOT)), **report)
        (output / (label + ".receipt.json")).write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+"\n")
        print(item["id"], label, result.returncode, report, flush=True)
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--existing", action="store_true")
    parser.add_argument("--new-only", action="store_true")
    parser.add_argument("--rerun-skipped", action="store_true",
                        help="Resolve recorded existing-suite skips with the configured fresh binaries")
    args = parser.parse_args()
    if sum((args.existing, args.new_only, args.rerun_skipped)) > 1:
        parser.error("choose --existing, --new-only, or --rerun-skipped")
    path = HERE / "results.json"
    old = json.loads(path.read_text()) if path.exists() else []
    records = {record["id"]: record for record in old}
    failed = []
    for item in CASES:
        if args.case and item["id"] not in args.case:
            continue
        text = normalized(ROOT / item["source"])
        anchor = item["old"].encode()
        if text.count(anchor) != 1:
            raise RuntimeError("Mutation anchor is not unique in current source: " + item["id"])
        record = records.get(item["id"], dict(item))
        record.update(file=item["source"], source_sha256=hashlib.sha256(text).hexdigest(),
                      mutant_sha256=hashlib.sha256(text.replace(anchor, item["new"].encode())).hexdigest(),
                      anchor_occurrences=1,
                      line=text[:text.index(anchor)].count(b"\n")+1,
                      source_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
        record["new_test_files"] = ["tests/integration/axiom_gaps_core_" +
            ("native.py" if item["mode"] == "native" else "modeling.py" if item["mode"] == "host" else "geometry.py")]
        if item["mode"] == "native":
            record["new_test_files"].append("tests/integration/axiom_gaps_core_native.c")
        record["new_test_sha256"] = {name: hashlib.sha256(normalized(ROOT/name)).hexdigest()
                                      for name in record["new_test_files"]}
        if args.rerun_skipped:
            for stage, mutant in (("baseline", False), ("mutant", True)):
                previous = record.get("existing_"+stage, {})
                names = []
                for skipped in previous.get("skipped", []) or []:
                    match = re.fullmatch(r"(\S+) \(([^)]+)\)", skipped["test"])
                    if not match:
                        raise RuntimeError("Cannot resolve skipped test name: " + skipped["test"])
                    qualified = match.group(2)
                    names.append(qualified if qualified.endswith("."+match.group(1)) else qualified+"."+match.group(1))
                if names:
                    record["existing_"+stage+"_skips"] = run_one(item, "existing-"+stage+"-skips", mutant, names)
        elif args.existing:
            record["existing_baseline"] = run_one(item, "existing-baseline", False, item["existing_suites"])
            record["existing_mutant"] = run_one(item, "existing-mutant", True, item["existing_suites"])
        else:
            record["new_baseline"] = run_one(item, "new-baseline", False, item["tests"])
            record["new_mutant"] = run_one(item, "new-mutant", True, item["tests"])
            record["new_restored"] = run_one(item, "new-restored", False, item["tests"])
            mutated = record["new_mutant"]
            stderr = (ROOT / mutated["stderr"]).read_text()
            record["named_assertion_red"] = (mutated.get("failures") == 1 and mutated.get("errors") == 0
                and "AssertionError" in stderr and item["tests"][0].rsplit(".", 1)[-1] in stderr)
        existing = all(record.get(key, {}).get("returncode") == 0 for key in ("existing_baseline", "existing_mutant"))
        added = (record.get("new_baseline", {}).get("returncode") == 0 and record.get("new_restored", {}).get("returncode") == 0
                 and record.get("named_assertion_red") is True)
        record["status"] = "survived_existing_killed_new" if existing and added else "pending_evidence"
        checked = ([record.get("existing_"+stage+"_skips", {}) for stage in ("baseline", "mutant")]
                   if args.rerun_skipped else [record["existing_baseline"], record["existing_mutant"]]
                   if args.existing else [record["new_baseline"], record["new_restored"]])
        if any(value and (value.get("returncode") != 0 or value.get("errors", 0)) for value in checked):
            failed.append(item["id"])
        if not args.existing and not args.rerun_skipped and not record.get("named_assertion_red"):
            failed.append(item["id"])
        records[item["id"]] = record
        path.write_text(json.dumps(list(records.values()), ensure_ascii=False, indent=2)+"\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
