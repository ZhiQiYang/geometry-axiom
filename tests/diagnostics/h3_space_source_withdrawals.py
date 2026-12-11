"""H3 前端候選／來源的具名撤回；只改隔離副本，保留正式 T 原件。

此為作者端實跑紀錄，不是 Mutation evidence 或正式量測收據。
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
PRODUCT = (
    "geometry-web/space-workspace.js",
    "geometry-web/model-update-app.js",
    "geometry-web/source-inspector.js",
)
TEST = "tests/test_h3_space_sources.js"
DEPENDENCIES = (
    "geometry-web/assembly-provenance.js", "geometry-web/timber-schedule.js",
    "geometry-web/timber-supports.js", "geometry-web/identity-ledger.js",
    "geometry-app/application.js", "geometry-templates/woodworking/frontend.js",
    "geometry-templates/woodworking/cutting.js", "geometry-core/interval-allocation.js",
)
MUTATIONS = (
    ("H3_SPACE_DIRECT_HOST_ONLY", PRODUCT[0],
     "SourceInspector.timbersForPlacement(references,placementId,{worldBounds:true}).map(t=>{",
     "SourceInspector.timbersForPlacement(references,placementId,{worldBounds:true}).filter(t=>t.geometry.surface===placementId).map(t=>{",
     {"H3_SOURCE_SCOPE_INCLUDES_DERIVED"}),
    ("H3_SPACE_REBUILDS_WORLD_Z", PRODUCT[0],
     "z_min:g.worldBounds.min[2]", "z_min:g.origin[2]",
     {"H3_NATIVE_WORLD_BOUNDS_FOLLOW_REPLY"}),
    ("H3_UPDATE_DIRECT_HOST_ONLY", PRODUCT[1],
     "current.timbers = SourceInspector.timbersForPlacement(references,id);",
     "current.timbers = SourceInspector.timbersForPlacement(references,id).filter(item=>item.geometry.surface===id);",
     {"H3_UPDATE_DERIVED_CANDIDATE"}),
    ("H3_UPDATE_LABEL_REBINDS_HOST", PRODUCT[1],
     "放置 #${item.geometry.surface}", "放置 #${surface.id}",
     {"H3_LABEL_TRUE_DERIVED_HOST"}),
    ("H3_SOURCE_REJECTS_DERIVED_EDGE", PRODUCT[2],
     "}else if(r.kind==='derived-edge'){", "}else if(r.kind==='withdrawn-derived-edge'){",
     {"H3_DERIVED_EDGE_SUPPORTED", "H3_FRESHNESS_DERIVED_GRAPH_ACCEPTED", "H3_SCHEDULE_NATIVE_GRAPH_ACCEPTED"}),
    ("H3_SOURCE_SKIPS_FORMAL_CHAIN", PRODUCT[2],
     "try{derivedBoundary(nodes,out,s.id);}", "try{void 0;}",
     {"H3_DERIVED_SUPPORT_REFUSE:missingFill"}),
    ("H3_SOURCE_OMITS_EDGE_KEY_FRESHNESS", PRODUCT[2],
     "r.holeIndex??null,r.edgeKey??null,r.stop.axis", "r.holeIndex??null,r.stop.axis",
     {"H3_EDGE_SEGMENT_COUNT_CHANGES_SOURCE"}),
    ("H3_SNAPSHOT_REQUIRES_DIRECT_HOST", PRODUCT[2],
     "if(!sourceIds.has(timberId))", "if(g.surface!==record.input.placement_id)",
     {"H3_SNAPSHOT_DERIVED_SOURCE_ALLOWED"}),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_phase(work, directory, sources):
    directory.mkdir(parents=True)
    for name, data in sources.items():
        (work / name).write_bytes(data)
    argv = ["node", "--test", "--test-reporter=junit", TEST]
    result = subprocess.run(argv, cwd=work, capture_output=True, timeout=30)
    (directory / "stdout.xml").write_bytes(result.stdout)
    (directory / "stderr.log").write_bytes(result.stderr)
    cases = list(ET.fromstring(result.stdout).iter("testcase"))
    failures = [{"test": case.get("name"),
                 "text": " ".join("".join(f.itertext()) for f in case.findall("failure"))}
                for case in cases if case.findall("failure")]
    row = {"argv": argv, "exit": result.returncode, "tests": len(cases),
           "failures": failures, "skipped": sum(len(c.findall("skipped")) for c in cases),
           "productSha256": {name: digest(data) for name, data in sources.items()}}
    save(directory / "command.json", row)
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base", required=True)
    args = parser.parse_args()
    base = subprocess.run(["git", "rev-parse", "--verify", args.base + "^{commit}"],
                          cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    if base != args.base:
        parser.error("--base 必須是已核對的完整 SHA")
    out = args.out.resolve()
    if out.exists() or out == ROOT or ROOT in out.parents:
        parser.error("--out 必須是 checkout 外尚不存在的目錄")
    out.mkdir(parents=True)
    originals = {name: (ROOT / name).read_bytes() for name in PRODUCT}
    test = (ROOT / TEST).read_bytes()
    withdrawn = {name: subprocess.run(["git", "show", base + ":" + name], cwd=ROOT,
                                      check=True, capture_output=True).stdout for name in PRODUCT}
    scenarios = [("H3_SPACE_FULL_P_WITHDRAWN", withdrawn,
                  {"H3_SOURCE_SCOPE_INCLUDES_DERIVED", "H3_NATIVE_WORLD_BOUNDS_FOLLOW_REPLY",
                   "H3_MALFORMED_NATIVE_REFUSES:missing", "H3_UPDATE_DERIVED_CANDIDATE",
                   "H3_LABEL_TRUE_DERIVED_HOST", "H3_DERIVED_EDGE_SUPPORTED",
                   "H3_FRESHNESS_DERIVED_GRAPH_ACCEPTED", "H3_SCHEDULE_NATIVE_GRAPH_ACCEPTED"})]
    for name, filename, before, after, markers in MUTATIONS:
        raw = originals[filename]
        if raw.count(before.encode()) != 1:
            raise AssertionError("H3_WITHDRAWAL_UNIQUE_ANCHOR:" + name)
        sources = dict(originals)
        sources[filename] = raw.replace(before.encode(), after.encode())
        scenarios.append((name, sources, markers))
    summaries = []
    with tempfile.TemporaryDirectory(prefix="h3-space-withdrawal-") as temporary:
        work = Path(temporary)
        for filename in (*PRODUCT, *DEPENDENCIES, TEST):
            (work / filename).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / filename, work / filename)
        for name, sources, markers in scenarios:
            rows = [run_phase(work, out / name / phase, content)
                    for phase, content in (("present", originals), ("withdrawn", sources),
                                           ("restored", originals))]
            good = all(row["exit"] == 0 and row["tests"] == 9 and not row["failures"] and
                       not row["skipped"] for row in (rows[0], rows[2]))
            failures = rows[1]["failures"]
            named = bool(failures) and all("AssertionError" in item["text"] and
                any(marker in item["text"] for marker in markers) for item in failures)
            unchanged = (ROOT / TEST).read_bytes() == test and all(
                (ROOT / name).read_bytes() == raw for name, raw in originals.items())
            valid = good and named and rows[1]["exit"] == 1 and rows[1]["tests"] == 9 and not rows[1]["skipped"] and unchanged
            summary = {"name": name, "exits": [row["exit"] for row in rows],
                       "namedOnly": named, "failedTests": [item["test"] for item in failures],
                       "expectedAssertions": sorted(markers), "workingFilesUnchanged": unchanged,
                       "valid": valid}
            summaries.append(summary)
            save(out / "summary.json", {"formalEvidence": False, "base": base,
                 "productSha256": {name: digest(raw) for name, raw in originals.items()},
                 "testSha256": digest(test), "withdrawals": summaries})
            print(json.dumps(summary, ensure_ascii=False), flush=True)
            if not valid:
                raise AssertionError("H3_INVALID_WITHDRAWAL:" + name)


if __name__ == "__main__":
    main()
