"""Read the existing immutable mutation seed; never read a materialized view."""
import hashlib
import json
import os
import pathlib
import subprocess

# Exactly the existing evidence_records.FROZEN_SEED bytes; not a new receipt.
SEED_SHA256 = "0066e4c0f027edfddb0edd4a9d851596a33ff92e4b5abacffd09086bf8b01ad0"
SEED_BYTES = 13985837


def frozen_mutation_owners(root):
    """Derive the fixed historical cohort from Git, even after materialize."""
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "show", "HEAD:tests/mutants_results.json"],
        cwd=pathlib.Path(root), env=env, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, check=False)
    if result.returncode != 0:
        raise AssertionError("L4_MUTATION_HISTORY_UNAVAILABLE: " +
                             result.stderr.decode("utf-8", "replace"))
    raw = result.stdout
    if len(raw) != SEED_BYTES or hashlib.sha256(raw).hexdigest() != SEED_SHA256:
        raise AssertionError("L4_MUTATION_HISTORY_BYTES_PIN")
    records = json.loads(raw)
    return {mid: record["source_file"] for mid, record in records.items()}
