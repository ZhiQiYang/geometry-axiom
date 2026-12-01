#!/usr/bin/env python3
"""J14 manifest-site proof only; a matching anchor is not a browser kill.

Uses the existing manifest parser/path guard and exact-one replacement rule.
The named withdrawal reads the original manifest bytes from the pinned PR
head. It never edits the checkout and never relaxes the C11 browser oracle.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
BASE = "600d8c1c42e2010254a9c499f3c454e1bcd648ec"
MANIFEST = "geometry-web/timber_reuse_mutations.json"
NAME = "R485_J14_STALE_RECEIPT_ANCHOR"
IDENTIFIER = "J14-unwire-confirm-receipt-id"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--withdraw", choices=[NAME])
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("p485_anchor_parser", ROOT / "geometry-web/browser_mutation_check.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    current = (ROOT / MANIFEST).read_bytes()
    source = subprocess.check_output(["git", "show", BASE + ":" + MANIFEST], cwd=ROOT) if args.withdraw else current
    report = {"schema": "p485-j14-anchor-regression/1", "acceptance": False,
              "scope": "manifest-anchor-only", "withdrawal": args.withdraw,
              "base": BASE, "command": [sys.executable, *sys.argv],
              "manifestSha256": sha(source), "currentManifestSha256": sha(current)}
    try:
        with tempfile.TemporaryDirectory(prefix="p485-j14-anchor-") as temporary:
            directory = Path(temporary)
            manifest_file = directory / "manifest.json"
            manifest_file.write_bytes(source)
            manifest = runner.read_manifest(manifest_file)
            mutation = next(row for row in manifest["mutations"] if row["id"] == IDENTIFIER)
            assert len(mutation["changes"]) == 1, "P485_J14_SINGLE_MUTATION_SITE"
            change = mutation["changes"][0]
            assert change["file"] == "geometry-web/app.js", "P485_J14_REAL_APP_TARGET"
            target = runner.safe_path(ROOT, change["file"])
            original = target.read_bytes()
            before, after = change["before"].encode(), change["after"].encode()
            report.update(targetSha256=sha(original), anchorCount=original.count(before),
                          existingAssertions=mutation["assertions"])
            assert report["anchorCount"] == 1, "P485_J14_ANCHOR_EXACTLY_ONCE"
            removed = b"timber-edit-confirm |"
            assert before.count(removed) == 1, "P485_J14_ONE_CONFIRM_RECEIPT_ENTRY"
            assert after == before.replace(removed, b"", 1), "P485_J14_ONLY_CONFIRM_RECEIPT_REMOVED"
            # This is the existing mutation runner's exact-count/replace-once
            # operation. All other receipt commands remain byte-identical.
            mutated = original.replace(before, after, 1)
            candidate = directory / "app.js"
            candidate.write_bytes(mutated)
            command = ["node", "--check", str(candidate)]
            syntax = subprocess.run(command, capture_output=True)
            report["syntax"] = {"command": command, "exit": syntax.returncode,
                                "stdout": syntax.stdout.decode(), "stderr": syntax.stderr.decode()}
            assert syntax.returncode == 0, "P485_J14_MUTANT_SYNTAX_VALID"
            report.update(mutatedSha256=sha(mutated), removedBytes=len(original)-len(mutated),
                          rootAppUnchanged=target.read_bytes() == original,
                          rootManifestUnchanged=(ROOT / MANIFEST).read_bytes() == current)
            assert report["rootAppUnchanged"] and report["rootManifestUnchanged"], "P485_J14_CHECKOUT_UNCHANGED"
            report["ok"] = True
    except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        report.update(ok=False, failure=str(error))
    print("P485_J14_ANCHOR " + json.dumps(report, ensure_ascii=False, sort_keys=True), flush=True)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
