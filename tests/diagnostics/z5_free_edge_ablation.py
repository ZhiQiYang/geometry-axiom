#!/usr/bin/env python3
"""M02 八處消融：逐次恢復一處，分開起端、終端、u/v 與 between。

只輸出隔離建置與原始診斷，不是正式 Mutation evidence 或 CI 收據。
單處恢復後仍接受，只代表此 witness 不需要該處，不能推論全產品死碼。
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tests.diagnostics.z5_property_mutations import (
    MUTATIONS, build_closure, check_unchanged, run_record, sha, write_json)
from tests.property_geometry.driver import Bridge, signature
from tests.property_geometry.witnesses import free_edge_witness

WOOD = "geometry-templates/woodworking/native/"
BRANCHES = ("u-end", "u-start", "v-end", "between")


def edits():
    member = (ROOT / (WOOD + "member_reference.c")).read_bytes()
    rows = []
    for name, word in (("span-start", "起點"), ("span-end", "終點")):
        before = ('if (stop->fixity == WOOD_STOP_FREE) {\n'
                  '        snprintf(err, err_cap, "跨距' + word + '頂到自由邊");').encode()
        rows.append((name, WOOD + "member_reference.c", before,
                     before.replace(b"stop->fixity == WOOD_STOP_FREE", b"0")))
    for name, marker in (("footprint-u", b"wood_reference_max(rect.min_v,"),
                         ("footprint-v", b"wood_reference_max(rect.min_u,")):
        matching = [line for line in member.splitlines() if marker in line
                    and b"fixities[component][i]==WOOD_STOP_FREE" in line]
        if len(matching) != 1:
            raise RuntimeError("unique footprint anchor missing: " + name)
        before = matching[0]
        rows.append((name, WOOD + "member_reference.c", before,
                     before.replace(b"fixities[component][i]==WOOD_STOP_FREE", b"0")))
    rows += [
        ("between", WOOD + "supports.c", b"if (f->fixity == WOOD_STOP_FREE) {", b"if (0) {"),
        ("count-legal", WOOD + "supports.c", b"f->fixity != WOOD_STOP_FREE && !wood_stop_shadowed", b"!wood_stop_shadowed"),
        ("contact-partial", WOOD + "contact_world.c", b"||face->fixity==WOOD_STOP_FREE||face->fixed!=at", b"||face->fixed!=at"),
        ("contact-priority", WOOD + "contact_world.c", b"||face->fixity==WOOD_STOP_FREE||ext_end[end]", b"||ext_end[end]"),
    ]
    return rows


def probe(binary, output):
    results = []
    for branch in BRANCHES:
        with tempfile.TemporaryDirectory(prefix="z5-free-" + branch + "-") as directory:
            bridge = Bridge(binary, directory, seconds=10)
            row = {"branch": branch}
            try:
                with bridge:
                    row["result"] = free_edge_witness(bridge, Path(directory), branch)
                row["exit"] = 0
            except AssertionError as error:
                row.update(exit=1 if signature(error) == "Z5_I6" else 2,
                           code=signature(error), detail=str(error))
            except Exception as error:
                row.update(exit=2, infrastructure=repr(error))
            row["commands"] = bridge.receipts
            results.append(row)
    write_json(output, results)
    return results


def run(output):
    output = output.resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError("--out must be outside checkout")
    output.mkdir(parents=True, exist_ok=False)
    compiler = shutil.which("cc")
    if not compiler:
        raise RuntimeError("C11 compiler missing")
    rows = edits()
    targets = sorted({row[1] for row in rows})
    staging, closure = build_closure(compiler, output, targets)
    originals = {path: (staging / path).read_bytes() for path in targets}

    def altered(removed):
        result = dict(originals)
        for name, path, before, after in rows:
            if result[path].count(before) != 1:
                raise RuntimeError("unique anchor missing: " + name)
            if name in removed:
                result[path] = result[path].replace(before, after)
        return result

    names = {row[0] for row in rows}
    reference = dict(originals)
    for path, before, after, count in MUTATIONS["Z5_M02_FREE_EDGE_END_ACCEPTED"]["edits"]:
        if reference[path].count(before) != count:
            raise RuntimeError("original M02 anchor changed")
        reference[path] = reference[path].replace(before, after)
    if altered(names) != reference:
        raise RuntimeError("eight-site decomposition differs from original M02 bytes")
    judges = [Path(__file__).resolve(), ROOT / "tests/diagnostics/z5_property_mutations.py"]
    judges += list((ROOT / "tests/property_geometry").glob("*.py"))
    identity = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in judges}
    variants = [("before", set()), ("remove-all-eight", names)]
    variants += [("restore-" + name, names - {name}) for name, *_ in rows]
    variants += [("u-end-three", {"span-end", "footprint-u", "count-legal"}), ("restored", set())]
    reports = []
    for label, removed in variants:
        changed = altered(removed)
        for path, data in changed.items():
            (staging / path).write_bytes(data)
        binary = output / ("bridge-" + label)
        built = run_record([compiler, "-std=c11", "-O1", "geometry-web/web_bridge.c", "-lm", "-o", str(binary)],
                           staging, output, label + "-build", 120)
        if built["exit"] != 0:
            raise RuntimeError(label + " compilation failed; not semantic evidence")
        results = probe(str(binary), output / (label + "-probes.json"))
        exits = [r["exit"] for r in results]
        if 2 in exits:
            raise RuntimeError(label + " unrelated assertion/infra; see raw probes")
        if label in ("before", "restored") and exits != [0]*4:
            raise RuntimeError(label + " original did not pass")
        if label == "remove-all-eight" and exits != [1]*4:
            raise RuntimeError("full M02 was not sufficient for each separate witness")
        report = {"variant": label, "removed": sorted(removed), "exits": exits,
                  "binary_sha256": sha(binary.read_bytes()), "compile_seconds": built["seconds"]}
        reports.append(report)
        print(json.dumps(report, ensure_ascii=False), flush=True)
    check_unchanged(closure)
    if identity != {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in judges}:
        raise RuntimeError("judge changed during ablation")
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    write_json(output / "report.json", {"acceptance": False, "base": base,
               "schema": "z5-free-edge-ablation/1", "branches": list(BRANCHES),
               "judges": identity, "variants": reports, "checkout_unchanged": True})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        run(args.out)
    except Exception as error:
        print("BLOCKED:" + repr(error), file=sys.stderr)
        raise SystemExit(2)
