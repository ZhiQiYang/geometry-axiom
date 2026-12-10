#!/usr/bin/env python3
"""J3：第二領域的具名撤回；只產生本機觀測，不寫正式證據或成本。

沿用 X4 的結構化 assertion 裁判，只有指定測例自己的 msg 才能判 killed。
每一相各開新 Python 行程，透過原 Z6 測試真正重編 C client；編譯失敗、
匯入錯誤、逾時及無關 assertion 都不算撤回成功。只修改暫存副本。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = "geometry-templates/suspended_ceiling/"
TEST = "tests/test_z6_suspended_ceiling.py"
C = "SuspendedCeiling."
CASES = (
    ("Z6-PANEL-NET", TEMPLATE + "oracle.py",
     '"size": [bounds[2]-bounds[0], bounds[3]-bounds[1]],',
     '"size": [bounds[2]-bounds[0]+1, bounds[3]-bounds[1]],',
     C + "test_square_complete_coordination", "Z6_COORDINATION"),
    ("Z6-LAY-IN", TEMPLATE + "oracle.py", '"fixing": "lay-in",', '"fixing": "nailed",',
     C + "test_square_complete_coordination", "Z6_COORDINATION"),
    ("Z6-HANGER-END", TEMPLATE + "oracle.py",
     'if d - positions[-1] > suspension["max_end"]:',
     'if False and d - positions[-1] > suspension["max_end"]:',
     C + "test_square_complete_coordination", "Z6_COORDINATION"),
    ("Z6-SNAPSHOT-SOURCE", TEMPLATE + "oracle.py",
     'snapshot_identity=(spec["schema"], digest(spec))',
     'snapshot_identity=(spec["schema"], "withdrawn")',
     C + "test_real_core_each_solid_and_definition_closure", "Z6_NON_GEOMETRIC_DEFINITION_IDENTITY"),
    ("Z6-REAL-SOLID", TEMPLATE + "oracle.py",
     'ExtrusionDef(region, 0, length, provenance)', 'ExtrusionDef(region, 0, length+1, provenance)',
     C + "test_real_core_each_solid_and_definition_closure", "Z6_CORE_VOLUME"),
    ("Z6-LAYOUT-SOURCE", TEMPLATE + "oracle.py",
     '_require(layout == construct(spec), "Z6_LAYOUT_SOURCE",',
     '_require(True, "Z6_LAYOUT_SOURCE",',
     C + "test_geometry_adapter_rejects_stale_or_noncanonical_layout", "Z6_LAYOUT_SOURCE"),
    ("Z6-INPUT-CLOSED", TEMPLATE + "oracle.py",
     'type(value) is dict and set(value) == set(keys.split())', 'type(value) is dict',
     C + "test_input_rejection_and_original_limits", "Z6_INPUT_SCHEMA"),
    ("Z6-CHECKER-FIXING", TEMPLATE + "check.py",
     'if panel["fixing"] != "lay-in":', 'if False and panel["fixing"] != "lay-in":',
     C + "test_checker_rejects_semantic_output_mutations", "Z6_CHECKER_NEGATIVE"),
    ("Z6-CHECKER-INDEPENDENCE", TEMPLATE + "check.py",
     'import json\n', 'import json, geometry_kernel\n',
     C + "test_checker_is_independent_and_accepts_other_valid_hangers", "Z6_CHECKER_INDEPENDENCE"),
    ("Z6-TEMPLATE-OTHER-DOMAIN", TEMPLATE + "oracle.py",
     'import argparse\n', 'if False:\n    import geometry_woodworking\nimport argparse\n',
     C + "test_dependency_guard_and_its_two_negative_controls", "Z6_DEPENDENCY_DIRECTION"),
    ("Z6-CORE-REVERSE", "geometry-core/geometry_kernel/__init__.py",
     'from .canonical import canonical_bytes, digest, strict_json_loads\n',
     'if False:\n    import suspended_ceiling\nfrom .canonical import canonical_bytes, digest, strict_json_loads\n',
     C + "test_dependency_guard_and_its_two_negative_controls", "Z6_DEPENDENCY_DIRECTION"),
    ("Z6-REAL-K-GRID", "geometry-core/kernel/grid.c",
     'if(!geo_lattice_coord(g,k,&line->coordinate)) goto invalid;',
     'if(!geo_lattice_coord(g,k,&line->coordinate)) goto invalid; ++line->coordinate;',
     C + "test_existing_c_kernel_owns_coordinate_expansion", "Z6_K_LATTICE"),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def typed_judge():
    path = ROOT / "tests/diagnostics/x4_axiom_withdrawals.py"
    spec = importlib.util.spec_from_file_location("j3_z6_typed_judge", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # 只換受選的測試模組；原 run／check_run／marker_leads 條件完全沿用。
    module.TEST = TEST
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", choices=[row[0] for row in CASES])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    judge = typed_judge()
    relatives = {TEST, "tests/fixtures/z6_suspended_ceiling.json"}
    relatives.update(TEMPLATE + name for name in ("oracle.py", "check.py", "grid_client.c"))
    relatives.update("geometry-core/kernel/" + name
                     for name in ("geometry.c", "geometry.h", "grid.c", "grid.h", "types.h"))
    relatives.update(path.relative_to(ROOT).as_posix()
                     for path in (ROOT / "geometry-core/geometry_kernel").rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    originals = {relative: (ROOT / relative).read_bytes() for relative in sorted(relatives)}
    results = []
    for ident, relative, old, new, selected, marker in CASES:
        if args.only and args.only != ident:
            continue
        before = originals[relative]
        if before.count(old.encode()) != 1:
            raise RuntimeError("J3_Z6_UNIQUE_WITHDRAWAL_ANCHOR: " + ident)
        changed = before.replace(old.encode(), new.encode())
        with tempfile.TemporaryDirectory(prefix="j3-z6-withdrawal-") as folder:
            isolated = Path(folder)
            for name, raw in originals.items():
                path = isolated / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            (isolated / "x4_withdrawal_runner.py").write_text(judge.RUNNER, encoding="utf-8", newline="\n")
            phases = []
            for phase, raw in (("before", before), ("withdrawn", changed), ("restored", before)):
                (isolated / relative).write_bytes(raw)
                observed, _ = judge.run(isolated, selected, args.out / (ident + "-" + phase + ".log"))
                observed["source_sha256"] = digest(raw)
                phases.append(observed)
        killed = all(judge.check_run(observed, selected, marker, red=index == 1)
                     for index, observed in enumerate(phases))
        record = {"id": ident, "source": relative, "judge": selected, "marker": marker,
                  "exits": [phase["exit"] for phase in phases], "killed": killed, "phases": phases}
        results.append(record)
        print(ident + ": " + str(record["exits"]) + (" killed" if killed else " BLOCKED"), flush=True)
    unchanged = all((ROOT / name).read_bytes() == raw for name, raw in originals.items())
    report = {"local_observation_only": True, "formal_acceptance": False,
              "source_unchanged": unchanged, "inputs": {name: digest(raw) for name, raw in originals.items()},
              "results": results}
    (args.out / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    return 0 if unchanged and results and all(row["killed"] for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())
