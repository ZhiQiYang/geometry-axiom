"""H3 反射／viewer 的獨立產品撤回：固定 T，真 native 輸入，0/1/0。

只修改自己的暫存副本；來源檔、native freshness、既有時限不改。
輸出是實跑 argv/stdout/stderr，不是官方 receipt/cost/acceptance。
"""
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tests import binaries

CASES = [
    {"id": "h3_source_v_sign_removed", "path": "geometry-web/app.js",
     "before": "const local = ([u, v]) => [u, host.sourceVSign * v];",
     "after": "const local = ([u, v]) => [u, v];",
     "argv": [sys.executable, "-B", "tests/_unittest_runner.py", "tests/test_h3_reflection.py"],
     "runner": "unittest-file",
     "marker": "H3_REFLECTION_LEGACY_SIDE_EXACT", "tests": 3},
    {"id": "h3_native_mesh_same_count_reused", "path": "geometry-web/model-viewer.js",
     "before": "    function setObjects(objects) {\n      if (destroyed) return;",
     "after": "    function setObjects(objects) {\n      if (objects.length && prepared.objects.length === objects.length) return getState();\n      if (destroyed) return;",
     "argv": [os.environ.get("NODE", "node"), "--test", "tests/test_h3_skeleton_viewer.js"],
     "marker": "H3_VIEWER_DRAW_FOLLOWS_CHANGED_NATIVE_REPLY", "tests": 3},
]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def snapshot(target):
    # Byte-identical code copies: no symlinks/hardlinks to mutable source.
    # Every official native fingerprint input is copied as well.
    files = {path for path in binaries._scan_shared() if path.is_file()}
    files.add(ROOT / "公理層.md")
    suffixes = {".py", ".js", ".cjs", ".mjs", ".json"}
    ignored = {".git", "__pycache__", "node_modules", "registry-evidence", "registry-source-reviews", "native-costs.d", "canvas-registry"}
    for top in ("tests", "geometry-web", "geometry-core", "geometry-app", "geometry-templates"):
        for directory, dirs, names in os.walk(ROOT / top):
            dirs[:] = [name for name in dirs if name not in ignored]
            files.update(Path(directory) / name for name in names if Path(name).suffix in suffixes)
    for path in files:
        destination = target / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    return len(files)


def run(stage, case, folder, out, limit, env):
    start = time.monotonic()
    prefix = out / (case["id"] + "-" + stage)
    argv = list(case["argv"])
    if case.get("runner") == "unittest-file":
        argv.extend(["--json-out", str(prefix.with_suffix(".counts.json")),
                     "--log", str(prefix.with_suffix(".log"))])
    result = subprocess.run(argv, cwd=folder, env=env, capture_output=True, timeout=limit)
    prefix.with_suffix(".stdout").write_bytes(result.stdout)
    prefix.with_suffix(".stderr").write_bytes(result.stderr)
    combined = (result.stdout + result.stderr).decode("utf-8", errors="replace")
    expected = 1 if stage == "withdrawn" else 0
    counts = None
    if case.get("runner") == "unittest-file":
        counts = json.loads(prefix.with_suffix(".counts.json").read_text())
        combined += prefix.with_suffix(".log").read_text()
        count = counts["total"]
        skips = bool(counts["skipped"] or counts["expected_failed"] or counts["run"] != counts["total"])
        error = bool(counts["import_error"] or counts["blocked_by_error"] or counts.get("extra_errors") or
                     any(entry["kind"] != "failure" for entry in counts["failures"]))
        assertion = bool(counts["failures"]) and all(case["marker"] in entry["message"]
                                                    for entry in counts["failures"]) and "AssertionError" in combined
    else:
        node_count = re.search(r"(?:# |ℹ )tests (\d+)", combined)
        count = int(node_count.group(1)) if node_count else None
        skips = bool(re.search(r"skipped=[1-9]|(?:# |ℹ )skipped [1-9]|^setUpClass .*skipped", combined, re.M))
        error = bool(re.search(r"^ERROR:|^ERROR \(|^not ok .*SyntaxError|\bReferenceError:", combined, re.M))
        assertion = case["marker"] in combined and ("AssertionError" in combined or "ERR_ASSERTION" in combined)
    row = {"stage": stage, "argv": argv, "exit": result.returncode,
           "elapsed_seconds": time.monotonic() - start, "tests": count,
           "stdout": prefix.with_suffix(".stdout").name, "stderr": prefix.with_suffix(".stderr").name,
           "named_assertion": assertion, "skips": skips, "errors": error}
    if counts is not None:
        row.update(counts=prefix.with_suffix(".counts.json").name, log=prefix.with_suffix(".log").name,
                   failure_ids=[entry["test"] for entry in counts["failures"]])
    prefix.with_suffix(".json").write_text(json.dumps(row, ensure_ascii=False, indent=2) + "\n")
    if result.returncode != expected or count != case["tests"] or skips or error or stage == "withdrawn" and not assertion:
        raise RuntimeError("H3_WITHDRAWAL_REQUIRED_0_1_0: " + json.dumps(row, ensure_ascii=False))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--only", choices=[case["id"] for case in CASES])
    args = parser.parse_args()
    out = args.out.resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error("--out 須在 checkout 之外")
    out.mkdir(parents=True, exist_ok=False)
    limit = json.loads((ROOT / "tests/suites.d/node__model_viewer.json").read_text())["execution"]["timeout"]
    env = dict(os.environ)
    for name, variable in (("bridge", "GEOMETRY_TEST_BRIDGE"), ("model-base", "GEOMETRY_MODEL_BASE")):
        info = binaries.inspect_one(binaries.BY_NAME[name], path=env.get(variable))
        if info.state != "fresh":
            raise RuntimeError("H3_WITHDRAWAL_FRESH_NATIVE_REQUIRED " + name + ": " + info.reason)
        env[variable] = str(info.path)
    report = {"scope": "local-product-withdrawal", "official_acceptance": False,
              "timeout_seconds": limit, "cases": []}
    for case in CASES:
        if args.only and args.only != case["id"]:
            continue
        original = (ROOT / case["path"]).read_bytes()
        before, after = case["before"].encode(), case["after"].encode()
        if original.count(before) != 1:
            raise RuntimeError("H3_WITHDRAWAL_UNIQUE_PRODUCT_ANCHOR " + case["id"])
        with tempfile.TemporaryDirectory(prefix="h3-withdrawal-") as temporary:
            folder = Path(temporary)
            count = snapshot(folder)
            product = folder / case["path"]
            if product.read_bytes() != original:
                raise RuntimeError("H3_WITHDRAWAL_SOURCE_CHANGED_DURING_SNAPSHOT")
            row = {key: case[key] for key in ("id", "path", "before", "after", "marker")}
            row.update(product_sha256=digest(original), copied_files=count, stages=[])
            row["stages"].append(run("intact", case, folder, out, limit, env))
            try:
                product.write_bytes(original.replace(before, after))
                row["stages"].append(run("withdrawn", case, folder, out, limit, env))
            finally:
                product.write_bytes(original)
            row["stages"].append(run("restored", case, folder, out, limit, env))
            if (ROOT / case["path"]).read_bytes() != original:
                raise RuntimeError("H3_WITHDRAWAL_SHARED_SOURCE_CHANGED")
            report["cases"].append(row)
            (out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
