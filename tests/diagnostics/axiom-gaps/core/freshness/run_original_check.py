#!/usr/bin/env python3
"""Read the complete referenced Git CAS and invoke the unmodified freshness CLIs.

This is orchestration only. No candidate is filtered by applicability; all Git
refs and candidates are included, together with every object/origin/ledger they
reference. The original materializer and mutation judge choose and validate.
"""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[5]
HERE = Path(__file__).resolve().parent
PREFIX = ".github/evidence/mutations/"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def read_blobs(tree, paths):
    child = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for path in paths:
            child.stdin.write((tree[path]["git_blob"] + "\n").encode())
            child.stdin.flush()
            oid, kind, size = child.stdout.readline().decode().split()
            assert oid == tree[path]["git_blob"] and kind == "blob"
            assert int(size) == tree[path]["bytes"]
            raw = child.stdout.read(int(size))
            assert len(raw) == int(size) and child.stdout.read(1) == b"\n"
            assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == oid
            yield path, raw
    finally:
        child.stdin.close()
        child.stdout.close()
        assert child.wait() == 0


def run(argv, label):
    started = time.monotonic()
    stdout, stderr = HERE / (label + ".stdout"), HERE / (label + ".stderr")
    print("RUN", label, flush=True)
    error = None
    with stdout.open("wb") as out, stderr.open("wb") as err:
        try:
            result = subprocess.run(argv, cwd=ROOT, stdout=out, stderr=err,
                                    timeout=600, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            code = result.returncode
        except subprocess.TimeoutExpired:
            code, error = 124, "timeout"
    receipt = {"command": argv, "cwd": str(ROOT), "exit_code": code,
               "seconds": time.monotonic() - started, "error": error,
               "stdout": str(stdout.relative_to(ROOT)), "stderr": str(stderr.relative_to(ROOT)),
               "stdout_sha256": sha(stdout.read_bytes()), "stderr_sha256": sha(stderr.read_bytes())}
    write(HERE / (label + ".receipt.json"), receipt)
    print("DONE", label, code, flush=True)
    return receipt


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    tree = {}
    for line in git("ls-tree", "-r", "-l", head, PREFIX).decode().splitlines():
        metadata, path = line.split("\t")
        mode, kind, oid, size = metadata.split()
        assert mode == "100644" and kind == "blob"
        tree[path[len(PREFIX):]] = {"git_blob": oid, "bytes": int(size)}
    indices = sorted(p for p in tree if p == "seed.json" or p.startswith(("refs/", "candidates/")))
    needed = set(indices)
    for path, raw in read_blobs(tree, indices):
        value = json.loads(raw)
        if "object_sha256" in value:
            needed.update(("objects/" + value["object_sha256"] + ".json",
                           "origins/" + value["origin_summary_sha256"] + ".json",
                           "ledgers/" + value["origin_ledger_sha256"] + ".json.gz"))
    assert needed <= tree.keys()
    total = sum(tree[path]["bytes"] for path in needed)
    available = shutil.disk_usage("/tmp").free
    assert available > total + 100 * 1024 * 1024, (total, available)
    tools = (".github/scripts/evidence_records.py", "tests/mutate.py",
             "tests/mutation_bridge.py", "tests/run_tests.py", "tests/binaries.py")
    protected_before = {path: sha((ROOT / path).read_bytes()) for path in tools}
    seed = ROOT / "tests/mutants_results.json"
    seed_before = sha(seed.read_bytes())
    assert seed.read_bytes() == git("show", head + ":tests/mutants_results.json")
    manifest = {"schema": "axiom-freshness-store-extraction/1", "head": head,
                "git_store_prefix": PREFIX, "all_git_reference_and_candidate_files": indices,
                "required_files": {p: tree[p] for p in sorted(needed)},
                "required_bytes": total, "available_bytes_before": available,
                "selection": "Complete refs/candidates index and its direct CAS provenance closure; no freshness filtering."}
    write(HERE / "store-manifest.json", manifest)
    record = {"schema": "axiom-original-mutation-freshness/1", "head": head,
              "protected_tools_before": protected_before, "seed_sha256_before": seed_before,
              "stored_reference_and_candidate_count": len(indices), "extracted_bytes": total,
              "executed_mutations": False, "binary_bytes_reverified": False}
    with tempfile.TemporaryDirectory(prefix="axiom-freshness-cas-", dir="/tmp") as directory:
        temporary = Path(directory)
        store = temporary / "store"
        for path, raw in read_blobs(tree, sorted(needed)):
            destination = store / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
        print("EXTRACTED", len(needed), "files", total, "bytes", flush=True)
        view = temporary / "materialized.json"
        backup = temporary / "original-seed.json"
        record["materialize"] = run([sys.executable, "-B", ".github/scripts/evidence_records.py",
                                     "materialize", "--root", str(ROOT), "--store", str(store),
                                     "--destination", str(view)], "materialize")
        if record["materialize"]["exit_code"] == 0:
            record["materialized_sha256"] = sha(view.read_bytes())
            record["materialized_records"] = len(json.loads(view.read_bytes()))
            # Preserve the original file itself, including its timestamps/mode.
            os.replace(seed, backup)
            try:
                os.replace(view, seed)
                record["original_check"] = run([sys.executable, "-B", "tests/mutate.py", "--check"], "mutate-check")
            finally:
                os.replace(backup, seed)
        else:
            record["original_check"] = {"executed": False, "reason": "Original materializer rejected or failed; no valid view available."}
    record["protected_tools_after"] = {path: sha((ROOT / path).read_bytes()) for path in tools}
    record["seed_sha256_after"] = sha(seed.read_bytes())
    record["seed_restored_exactly"] = record["seed_sha256_after"] == seed_before
    record["protected_tools_unchanged"] = record["protected_tools_after"] == protected_before
    record["status"] = "fresh" if record.get("original_check", {}).get("exit_code") == 0 else "blocked_or_rejected"
    assert record["seed_restored_exactly"] and record["protected_tools_unchanged"]
    write(HERE / "result.json", record)
    print(json.dumps({k: record[k] for k in ("status", "seed_restored_exactly", "protected_tools_unchanged")}), flush=True)
    return 0 if record["status"] == "fresh" else 1


if __name__ == "__main__":
    raise SystemExit(main())
