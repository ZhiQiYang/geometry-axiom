"""Consolidate this directory's individually persisted runs without losing batches."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
manifest = json.loads((HERE / "existing_mutations.json").read_text())
results = []
for definition in manifest:
    # New test receipts are separately joined to their existing green evidence
    # in drafts-results.json, never mislabeled as pre-existing guards.
    if definition["id"].startswith("NEW-"):
        continue
    path = HERE / "raw" / definition["id"] / "result.json"
    if not path.exists():
        continue
    row = json.loads(path.read_text())
    for key in ("product_relevance", "audit_note"):
        if key in definition: row[key] = definition[key]
    row["test_sha256"] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                          for name in definition["tests"]}
    row["baseline_commit"] = "16f64b652bf9100c8db1d563dbba5b1c7f42a459"
    row["execution_mode"] = "private-source-copy; product source untouched; existing tests copied verbatim"
    results.append(row)
(HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"experiments": len(results), "verdicts": {
    status: sum(row["verdict"] == status for row in results)
    for status in sorted({row["verdict"] for row in results})}}, sort_keys=True))
