"""Validate the delivered audit joins, source freeze and raw file availability."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[3]
SOURCE_BASE = "16f64b652bf9100c8db1d563dbba5b1c7f42a459"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    rows = read(HERE / "coverage.json")
    assert len(rows) == len({row["id"] for row in rows}) == 228
    assert Counter(row["id"][0] for row in rows) == {"D": 78, "I": 84, "R": 66}
    for row in rows:
        if row["status"] != "unimplemented":
            assert any(o["existing"] in ("red", "green") for o in row["observations"]), row["id"]
    raw = set()
    receipt_paths = set()
    new_observations = {}
    for row in rows:
        for observation in row["observations"]:
            if observation["existing"] in ("red", "green"):
                assert observation.get("raw"), (row["id"], observation["id"])
            raw.update(observation.get("raw", []))
            receipt_paths.add(observation["receipt"])
            receipt_paths.update(observation.get("evidence_sources", []))
            if observation.get("new_guard"):
                new_observations[(observation["receipt"], observation["id"])] = observation
    for path in raw | receipt_paths:
        assert (BASE / path).is_file(), path
    checked_tests = {}
    for owner, default_file in (("core", None), ("persistence", "tests/integration/axiom_gaps_persistence.cjs"),
                                ("inventory/drafts-results.json", "tests/integration/axiom_gaps_drafts.cjs")):
        path = BASE / owner if owner.endswith(".json") else BASE / owner / "results.json"
        for row in read(path):
            expected = row["new_test_sha256"]
            expected = expected if isinstance(expected, dict) else {default_file: expected}
            for name, digest in expected.items():
                assert sha(ROOT / name) == digest, (row["id"], name)
                checked_tests[name] = digest
    summary = read(BASE / "persistence/import-summary.json")
    name = "tests/integration/axiom_gaps_import.py"
    assert sha(ROOT / name) == summary["new_test_sha256"]
    checked_tests[name] = summary["new_test_sha256"]
    source_paths = ["current_geometry.c", "geometry-core", "geometry-web", "geometry-app", "geometry-templates", "公理層.md"]
    changed_product = subprocess.check_output(["git", "diff", "--name-only", SOURCE_BASE, "--", *source_paths], cwd=ROOT, text=True).splitlines()
    assert not changed_product, changed_product
    protected = [":(top,glob)tests/*.py", ":(top,glob)tests/*.c", ":(top,glob)tests/*.scene"]
    changed_protected = subprocess.check_output(["git", "diff", "--name-only", SOURCE_BASE, "--", *protected], cwd=ROOT, text=True).splitlines()
    assert not changed_protected, changed_protected
    assert len(new_observations) == 21, len(new_observations)
    new_clauses = [row["id"] for row in rows if row["has_new_guard"]]
    assert len(new_clauses) == 20, new_clauses
    report = {
        "source_base": SOURCE_BASE, "total_clauses": 228,
        "executed_clause_count": sum(any(o["existing"] in ("red", "green") for o in row["observations"]) for row in rows),
        "statuses": dict(Counter(row["status"] for row in rows)),
        "raw_files_checked": len(raw), "receipt_files_checked": len(receipt_paths),
        "new_named_test_observations": len(new_observations), "new_guarded_clauses": new_clauses,
        "current_integration_test_hashes": checked_tests,
        "product_and_ssot_unchanged_from_base": True, "protected_top_level_tests_unchanged_from_base": True,
        "checks_passed": True,
    }
    (HERE / "integrity-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
