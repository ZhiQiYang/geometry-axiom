"""Reject deletion or rewriting of immutable mutation-evidence candidates.

The v2 candidate store is append-only.  This gate compares two committed Git
trees; it does not inspect the working tree and it does not decide freshness.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
PREFIX = ".github/evidence/mutations/candidates/"
CANDIDATE = re.compile(
    r"\.github/evidence/mutations/candidates/"
    r"[A-Za-z0-9][A-Za-z0-9_.-]*/[0-9a-f]{64}/[0-9a-f]{64}\.json"
)
FULL_SHA = re.compile(r"[0-9a-f]{40}")


def _git(root, *arguments):
    return subprocess.run(
        ["git", *arguments], cwd=root, text=False, capture_output=True, check=False
    )


def _commit(root, value, label):
    if not isinstance(value, str) or FULL_SHA.fullmatch(value) is None:
        raise ValueError(f"{label} must be a full lowercase Git commit SHA")
    result = _git(root, "rev-parse", "--verify", "--quiet", value + "^{commit}")
    if result.returncode != 0:
        raise ValueError(f"{label} commit is unavailable: {value}")
    commit = result.stdout.decode("ascii").strip()
    if FULL_SHA.fullmatch(commit) is None:
        raise ValueError(f"{label} did not resolve to a commit")
    return commit


def _tree(root, revision):
    result = _git(
        root,
        "ls-tree",
        "-r",
        "-z",
        "--full-tree",
        revision,
        "--",
        PREFIX[:-1],
    )
    if result.returncode != 0:
        raise ValueError(
            "cannot read candidate tree at "
            + revision
            + ": "
            + result.stderr.decode("utf-8", "replace").strip()
        )
    entries = {}
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        try:
            metadata, encoded_path = raw.split(b"\t", 1)
            mode, kind, oid = metadata.decode("ascii").split(" ")
            path = encoded_path.decode("utf-8")
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError("invalid git ls-tree candidate entry") from exc
        if not path.startswith(PREFIX):
            continue
        if CANDIDATE.fullmatch(path) is None:
            raise ValueError("invalid candidate path in committed tree: " + path)
        if mode != "100644" or kind != "blob" or re.fullmatch(r"[0-9a-f]{40,64}", oid) is None:
            raise ValueError("candidate must be a regular Git blob: " + path)
        if path in entries:
            raise ValueError("duplicate candidate path in committed tree: " + path)
        entries[path] = (mode, kind, oid)
    return entries


def check(root=ROOT, base=None, head=None):
    root = Path(root).resolve()
    base_commit = _commit(root, base, "base")
    head_commit = _commit(root, head, "head")
    base_entries = _tree(root, base_commit)
    head_entries = _tree(root, head_commit)
    deleted = sorted(path for path in base_entries if path not in head_entries)
    changed = sorted(
        path
        for path in base_entries.keys() & head_entries.keys()
        if base_entries[path] != head_entries[path]
    )
    if deleted or changed:
        details = []
        if deleted:
            details.append("deleted=" + ",".join(deleted))
        if changed:
            details.append("changed=" + ",".join(changed))
        raise ValueError(
            "Y5_CANDIDATE_SUBSET: head must retain every immutable base candidate byte-for-byte; "
            + "; ".join(details)
        )
    return {
        "schema": "geometry-mutation-candidate-monotonic/1",
        "base": base_commit,
        "head": head_commit,
        "base_candidates": len(base_entries),
        "head_candidates": len(head_entries),
        "added_candidates": len(set(head_entries) - set(base_entries)),
        "base_is_subset": True,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args(argv)
    try:
        result = check(args.root, args.base, args.head)
    except (OSError, ValueError) as exc:
        print("Y5_CANDIDATE_SUBSET_REFUSED: " + str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
