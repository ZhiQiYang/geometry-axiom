"""U3 Node read-model withdrawals in isolated files, never the working product.

Runs the unchanged test file against P, a named withdrawal, and P again.
These author-side results are not formal Mutation/Architecture receipts.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "geometry-web/app.js"
TEST = ROOT / "tests/test_u3_face_skeleton.js"
MUTATIONS = [
    ("U3_UI_SOURCE_USES_HOST_UV", "hostId == null ? t.sourceRect : t.rect", "t.rect",
     {"U3_SOURCE_RECT_IS_NATIVE_VALUE", "U3_DRAW_NATIVE_RECT_EXACT"}),
    ("U3_UI_LENGTH_FROM_FOOTPRINT", "function faceSkeletonDetailHTML(member) {",
     "function faceSkeletonDetailHTML(member) {\n  member={...member,length:member.rect[3]-member.rect[1]};",
     {"U3_INSPECTOR_NATIVE_LENGTH"}),
    ("U3_UI_OMIT_MEMBERS", "for (const member of fe.skeleton?.members || []) {",
     "for (const member of []) {", {"U3_ALL_HOST_MEMBERS_DRAWN"}),
    ("U3_UI_LOSE_EDGE_IDENTITY", "function faceDerivedEdgeKey(edge) { return JSON.stringify(edge.key); }",
     "function faceDerivedEdgeKey(edge) { return String(edge.key); }", {"U3_NATIVE_ARRAY_EDGE_KEY_ROUND_TRIP"}),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_phase(work, directory, content):
    directory.mkdir(parents=True)
    target = work / "geometry-web/app.js"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    argv = ["node", "--test", "--test-reporter=junit", str(TEST)]
    result = subprocess.run(argv, cwd=ROOT, env=dict(os.environ, U3_UI_ROOT=str(work)),
                            capture_output=True, timeout=30)
    (directory / "stdout.xml").write_bytes(result.stdout)
    (directory / "stderr.log").write_bytes(result.stderr)
    tree = ET.fromstring(result.stdout)
    cases = list(tree.iter("testcase"))
    failures = [{"test": case.get("name"), "text": " ".join("".join(f.itertext()) for f in case.findall("failure"))}
                for case in cases if case.findall("failure")]
    row = {"argv": argv, "env": {"U3_UI_ROOT": str(work)}, "exit": result.returncode,
           "sourceSha256": sha(content), "tests": len(cases), "failures": failures,
           "skipped": sum(len(c.findall("skipped")) for c in cases)}
    save(directory / "command.json", row)
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base", required=True, help="完整且已核對的整合基底 SHA")
    args = parser.parse_args()
    base = subprocess.run(["git", "rev-parse", "--verify", args.base + "^{commit}"], cwd=ROOT,
                          check=True, capture_output=True, text=True).stdout.strip()
    if base != args.base:
        parser.error("--base must be the full commit SHA")
    out = args.out.resolve()
    if out.exists() or out == ROOT or ROOT in out.parents:
        parser.error("--out must be a new directory outside the checkout")
    out.mkdir(parents=True)
    original = SOURCE.read_bytes()
    baseline = subprocess.run(["git", "show", base + ":geometry-web/app.js"], cwd=ROOT,
                              check=True, capture_output=True).stdout
    scenarios = [("U3_UI_FULL_P_WITHDRAWN", baseline, {"U3_NATIVE_FACE_READ_MODEL_MISSING"})]
    for name, old, replacement, expected in MUTATIONS:
        if original.count(old.encode()) != 1:
            raise AssertionError("U3_UNIQUE_WITHDRAWAL_ANCHOR: " + name)
        scenarios.append((name, original.replace(old.encode(), replacement.encode()), expected))
    summaries = []
    with tempfile.TemporaryDirectory(prefix="u3-node-withdrawal-") as temp:
        for name, mutant, expected in scenarios:
            rows = [run_phase(Path(temp), out / name / label, data)
                    for label, data in (("present", original), ("withdrawn", mutant), ("restored", original))]
            valid = all(r["exit"] == 0 and r["tests"] > 0 and not r["failures"] and not r["skipped"]
                        for r in (rows[0], rows[2]))
            failures = rows[1]["failures"]
            named = bool(failures) and all(any(marker in f["text"] for marker in expected) for f in failures)
            valid = valid and rows[1]["exit"] == 1 and named and not rows[1]["skipped"]
            summary = {"name": name, "exits": [r["exit"] for r in rows], "namedOnly": named,
                       "failedTests": [f["test"] for f in failures], "expectedAssertions": sorted(expected),
                       "workingSourceUnchanged": SOURCE.read_bytes() == original, "valid": valid}
            summaries.append(summary)
            save(out / "summary.json", {"formalEvidence": False, "base": base,
                 "productSha256": sha(original), "testSha256": sha(TEST.read_bytes()), "withdrawals": summaries})
            print(json.dumps(summary, ensure_ascii=False))
            if not valid or not summary["workingSourceUnchanged"]:
                raise AssertionError("U3_INVALID_WITHDRAWAL: " + name)


if __name__ == "__main__":
    main()
