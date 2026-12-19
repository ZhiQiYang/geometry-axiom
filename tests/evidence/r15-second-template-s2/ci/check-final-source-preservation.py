#!/usr/bin/env python3
"""Read-only byte comparison against the fixed main, after formal CI adoption."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

BASE = "16f64b652bf9100c8db1d563dbba5b1c7f42a459"
repo = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2]).resolve()

def git(*args):
    return subprocess.run(["git", *args], cwd=repo, stdout=subprocess.PIPE, check=True).stdout

def digest(data):
    return hashlib.sha256(data).hexdigest()

def tree(prefix):
    raw = git("ls-tree", "-r", "-z", BASE, "--", prefix)
    result = {}
    for item in raw.split(b"\0"):
        if not item:
            continue
        info, path = item.split(b"\t", 1)
        mode, kind, oid = info.decode().split()
        if kind == "blob":
            result[path.decode()] = oid
    return result

cat = subprocess.Popen(["git", "cat-file", "--batch"], cwd=repo,
                       stdin=subprocess.PIPE, stdout=subprocess.PIPE)

def blob(oid):
    cat.stdin.write(oid.encode() + b"\n")
    cat.stdin.flush()
    header = cat.stdout.readline().decode().split()
    assert len(header) == 3 and header[1] == "blob", header
    data = cat.stdout.read(int(header[2]))
    assert cat.stdout.read(1) == b"\n"
    return data

def compare(path, oid):
    old = blob(oid)
    file = repo / path
    current = file.read_bytes() if file.is_file() else None
    return {"path": path, "base_bytes": len(old), "base_sha256": digest(old),
            "current_bytes": len(current) if current is not None else None,
            "current_sha256": digest(current) if current is not None else None,
            "same_bytes": current == old}

original = json.loads((repo / "tests/evidence/r15-second-template-s2/source-preservation.json").read_text())
assert original["base"] == BASE
kernel_tree = tree("geometry-core")
kernel = [compare(row["path"], kernel_tree[row["path"]]) for row in original["kernel_sources"]]
assert len(kernel) == 70 and all(row["same_bytes"] for row in kernel)

wood_tree = tree("geometry-templates/woodworking")
wood = [compare(path, oid) for path, oid in sorted(wood_tree.items())]
assert all(row["same_bytes"] for row in wood)

all_test_tree = tree("tests")
test_tree = {path: oid for path, oid in all_test_tree.items() if not path.startswith("tests/evidence/")}
base_digest = hashlib.sha256()
current_digest = hashlib.sha256()
unchanged_digest = hashlib.sha256()
changes = []
by_test_path = {}
for path, oid in sorted(test_tree.items()):
    row = compare(path, oid)
    by_test_path[path] = row
    base_digest.update((path + "\0" + row["base_sha256"] + "\n").encode())
    current_digest.update((path + "\0" + str(row["current_sha256"]) + "\n").encode())
    if row["same_bytes"]:
        unchanged_digest.update((path + "\0" + row["base_sha256"] + "\n").encode())
    else:
        changes.append(row)
assert [row["path"] for row in changes] == ["tests/test_unittest_runner.py"], changes

selection = json.loads((repo / "tests/evidence/r15-second-template-s2/regression/selection.json").read_text())
selected_paths = sorted({path for suite in selection["suites"] for path in suite["files"]})
selected = [by_test_path[path] for path in selected_paths]
assert len(selected) == 30 and all(row["same_bytes"] for row in selected)

axiom_oid = tree("公理層.md")["公理層.md"]
axiom = compare("公理層.md", axiom_oid)
old_axiom = blob(axiom_oid)
new_axiom = (repo / "公理層.md").read_bytes()
axiom["base_lf_sha256"] = digest(old_axiom.replace(b"\r\n", b"\n"))
axiom["current_lf_sha256"] = digest(new_axiom.replace(b"\r\n", b"\n"))
axiom["same_lf_bytes"] = old_axiom.replace(b"\r\n", b"\n") == new_axiom.replace(b"\r\n", b"\n")
assert axiom["same_bytes"] and axiom["same_lf_bytes"]

cat.stdin.close()
assert cat.wait() == 0
scope_path = repo / "tests/evidence/r15-second-template-s2/registry/P-scope.json"
if not scope_path.is_file():
    scope_path = Path("/tmp/r15-research/registry/P-scope.json")
scope = json.loads(scope_path.read_text())
assert changes[0]["current_sha256"] == scope["source_sha256"]
report = {
    "schema": "r15-final-source-preservation/1",
    "kind": "New read-only verification after formal measurement and exact registry ownership adoption",
    "base": BASE,
    "observed_local_head": git("rev-parse", "HEAD").decode().strip(),
    "working_tree_comparison": True,
    "original_P_source_preservation_rewritten": False,
    "command": [sys.executable, str(Path(__file__).resolve()), str(repo), str(output)],
    "verifier_sha256": digest(Path(__file__).read_bytes()),
    "kernel_sources": kernel,
    "kernel_count": len(kernel),
    "kernel_all_same_bytes": True,
    "axiom": axiom,
    "woodworking_template_sources": wood,
    "woodworking_template_count": len(wood),
    "woodworking_all_same_bytes": True,
    "baseline_selected_test_entry_files": selected,
    "baseline_selected_test_entry_count": len(selected),
    "baseline_selected_test_entries_all_same_bytes": True,
    "existing_tests_and_fixtures_excluding_historical_evidence": {
        "path_count": len(test_tree),
        "same_bytes_count": len(test_tree) - len(changes),
        "changed_count": len(changes),
        "changes": changes,
        "base_path_sha256_aggregate": base_digest.hexdigest(),
        "current_path_sha256_aggregate": current_digest.hexdigest(),
        "unchanged_path_sha256_aggregate": unchanged_digest.hexdigest(),
        "aggregate_encoding": "sorted UTF-8 path + NUL + lowercase content SHA-256 + LF",
        "scope": "Every blob path tracked under tests/ at the fixed base except tests/evidence/ historical artifacts; all compared paths were read from the working tree; new paths are outside this equality claim",
        "excluded_historical_evidence_paths": len(all_test_tree) - len(test_tree),
        "exclusion_reason": "Historical evidence is not a test implementation and is sparsely omitted in this checkout; no missing evidence is presented as a source-byte mismatch",
    },
    "sole_existing_test_change": {
        "path": "tests/test_unittest_runner.py",
        "purpose": "Exact R15 suite name/order/count/cost ownership for two independently measured additions",
        "scope_receipt": "registry/P-scope.json",
        "changed_methods": scope["changed_methods"],
        "historical_constants_unchanged": scope["historical_constants_unchanged"],
        "no_woodworking_or_product_oracle_changed": True,
    },
    "all_assertions_passed": True,
    "does_not_claim_test_execution": True,
}
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"kernel": len(kernel), "woodworking_template":len(wood),
                  "selected_test_entries":len(selected), "baseline_test_paths":len(test_tree),
                  "same_existing_test_paths":len(test_tree)-len(changes),
                  "changed_existing_test_paths":[row["path"] for row in changes],
                  "axiom_raw_and_lf_equal":True, "output_sha256":digest(output.read_bytes())}, ensure_ascii=False))
