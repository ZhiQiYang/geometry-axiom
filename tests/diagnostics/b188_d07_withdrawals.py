#!/usr/bin/env python3
"""Author-side D07 product withdrawals; not a mutation-registry receipt.

Run from an isolated checkout after applying T then P. Every mutation is a
single unique product-source replacement; tests, deadlines and registry data
stay unchanged. Keep the raw stdout/stderr for every 0/1/0 invocation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
COMMAND = ["node", "--test", "--test-reporter=spec", "tests/test_space_model_loading.js"]
CASES = [
    {
        "name": "D07_W1_false_zero",
        "path": "geometry-web/space-workspace.js",
        "before": '    const count=read.phase==="loading"?"載入中":read.phase==="unavailable"?"未載回":String(models.length+runs);',
        "after": '    const count=String(models.length+runs);',
        "failure": "D07_INITIAL_UNKNOWN BADGE",
    },
    {
        "name": "D07_W2_unowned_finally",
        "path": "geometry-web/reference-workspace.js",
        "before": '    } finally {\n      if(modelRead===reading)modelRead=null;\n      busy=false;busyLabel="";busyShort="處理中";\n      if(indicator)',
        "after": '    } finally {\n      modelRead=null;\n      busy=false;busyLabel="";busyShort="處理中";\n      if(indicator)',
        "failure": "D07_OWNER_KEEPS_ITS_STAGE",
    },
    {
        "name": "D07_W3_stale_context_frame",
        "path": "geometry-web/reference-workspace.js",
        "before": '    if(modelRead && modelRead.context===c && modelRead.frame===history.frame)',
        "after": '    if(modelRead)',
        "failure": "D07_NEW_CONTEXT_SUPPRESSES_OLD_PROGRESS",
    },
    {
        "name": "D07_W4_hidden_mobile_status",
        "path": "geometry-web/reference-workspace.js",
        "before": '    if(typeof connection!=="undefined" && connection.phase==="loading") {',
        "after": '    if(false && typeof connection!=="undefined" && connection.phase==="loading") {',
        "failure": "D07_VISIBLE_LOADING_NOTICE",
    },
    {
        "name": "D07_W5_checkpoint_is_not_read_failure",
        "path": "geometry-web/reference-workspace.js",
        "before": '    if(c.provenance?.kind==="server" && !recoveryReady) {',
        "after": '    if(c.provenance?.kind==="server") {',
        "failure": "D07_PERSIST_FAILURE_KNOWN_MODELS_READY",
    },
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(out, name):
    result = subprocess.run(COMMAND, cwd=ROOT, capture_output=True, check=False)
    (out / (name + ".stdout.txt")).write_bytes(result.stdout)
    (out / (name + ".stderr.txt")).write_bytes(result.stderr)
    return {"exit": result.returncode, "stdout": name + ".stdout.txt", "stderr": name + ".stderr.txt",
            "stdout_sha256": digest(result.stdout), "stderr_sha256": digest(result.stderr)}, result.stdout.decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in CASES:
        path = ROOT / case["path"]
        original = path.read_bytes()
        source = original.decode("utf-8")
        assert source.count(case["before"]) == 1, "D07_UNIQUE_WITHDRAWAL_ANCHOR " + case["name"]
        prefix = case["name"]
        baseline, _ = run(args.out, prefix + ".before")
        assert baseline["exit"] == 0, "D07_BASELINE_GREEN " + prefix
        mutant = source.replace(case["before"], case["after"], 1).encode("utf-8")
        try:
            path.write_bytes(mutant)
            withdrawn, stdout = run(args.out, prefix + ".withdrawn")
        finally:
            path.write_bytes(original)
        restored, _ = run(args.out, prefix + ".restored")
        row = {**case, "anchor_occurrences": 1, "product_sha256": digest(original),
               "mutant_sha256": digest(mutant), "before_run": baseline,
               "withdrawn_run": withdrawn, "restored_run": restored}
        rows.append(row)
        (args.out / "withdrawals.json").write_text(json.dumps({"command": COMMAND, "rows": rows}, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        assert withdrawn["exit"] == 1 and case["failure"] in stdout, "D07_EXPECTED_ASSERTION " + prefix
        assert restored["exit"] == 0 and path.read_bytes() == original, "D07_RESTORED_GREEN " + prefix
        print(prefix, "0/1/0", case["failure"])


if __name__ == "__main__":
    main()
