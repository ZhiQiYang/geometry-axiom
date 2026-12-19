#!/usr/bin/env python3
"""P485 J10/J14 replay, with exact source withdrawals and real native/CDP.

Runs only the requested cases; never claims the full 17-mutation gate. Every
case uses the unchanged browser_mutation_check parser, 900-second phase limit,
fresh service/profile and owned-group cleanup. Controls must be green and a
mutant must complete with exactly one of its existing named assertions.
No timeout, environment failure or UI_SETTLED failure counts as a kill.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "geometry-web/timber_reuse_mutations.json"
IDENTIFIERS = ("J10-ignore-selection-order", "J14-unwire-confirm-receipt-id")
FIXED_WAIT = "      await wait('C06_RELEASED_PREVIEW_HANDLED',releasedPreviewExpression+\"&&(\"+baseSettleExpression+\")&&((document.getElementById('timberEditConfirm')?.hidden===false&&document.getElementById('timberEditConfirm')?.disabled===false)||ReferenceWorkspace.getEvidenceState().blocked===false)\");"
WITHDRAWALS = ("R485_C06_BLOCKED_SETTLE", "R485_J14_STALE_RECEIPT_ANCHOR")


def load_runner(root):
    spec = importlib.util.spec_from_file_location("p485_browser_mutations", root / "geometry-web/browser_mutation_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def withdraw(root, name, runner):
    if name == "R485_C06_BLOCKED_SETTLE":
        target = root / "geometry-web/timber_reuse_test.js"
        original = target.read_bytes()
        before = FIXED_WAIT.encode()
        if original.count(before) != 1:
            raise ValueError("P485_WAIT_WITHDRAWAL_EXACT_ANCHOR")
        target.write_bytes(original.replace(before, b"      await settled();", 1))
    else:
        target = root / MANIFEST
        original = target.read_bytes()
        manifest = json.loads(original)
        row = next(row for row in manifest["mutations"] if row["id"] == IDENTIFIERS[1])
        # Restore the actual reviewed PR head's local-ID removal. It reaches
        # apiRequest's pre-fetch guard, unlike the fixed wire-only mutation.
        reviewed = json.loads(subprocess.check_output(["git", "show",
            "d02b97941778d2a341cf27ba607be3f9df1283f2:" + MANIFEST], cwd=ROOT))
        previous = next(item for item in reviewed["mutations"] if item["id"] == IDENTIFIERS[1])
        if row["assertions"] != previous["assertions"]:
            raise ValueError("P485_J14_C11_ORACLES_UNCHANGED")
        row["changes"] = previous["changes"]
        target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"name": name, "path": str(target.relative_to(root)),
            "beforeSha256": runner.digest(original), "afterSha256": runner.digest(target.read_bytes())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bridge", type=Path, required=True)
    parser.add_argument("--model-base", type=Path, required=True)
    parser.add_argument("--withdraw", choices=WITHDRAWALS)
    parser.add_argument("ids", nargs="*", default=list(IDENTIFIERS), choices=IDENTIFIERS)
    args = parser.parse_args()
    if len(args.ids) != len(set(args.ids)):
        parser.error("Each mutation must be requested exactly once")
    if args.withdraw and args.ids != [IDENTIFIERS[WITHDRAWALS.index(args.withdraw)]]:
        parser.error("A source withdrawal requires its matching single mutation")
    root, output = args.repo.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    runner = load_runner(root)
    runner.require_process_namespace()
    report = {"schema": "p485-j10-j14-regression/1", "acceptance": False,
              "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
              "command": [sys.executable, *sys.argv], "controllerSha256": runner.digest(Path(__file__).read_bytes()),
              "runnerSha256": runner.digest((root / "geometry-web/browser_mutation_check.py").read_bytes()),
              "nativeSha256": {"bridge": runner.digest(args.bridge.read_bytes()),
                               "model-base": runner.digest(args.model_base.read_bytes())},
              "withdrawal": None, "rows": []}
    options = argparse.Namespace(bridge=args.bridge.resolve(), model_base=args.model_base.resolve(),
                                 python=sys.executable, node="node", timeout=900)
    try:
        with tempfile.TemporaryDirectory(prefix="p485-browser-regression-") as temporary:
            snapshot = Path(temporary) / "source"
            snapshot.mkdir()
            manifest = runner.read_manifest(root / MANIFEST)
            fingerprints = runner.snapshot(root, snapshot, manifest["inputs"])
            (output / "snapshot-sha256.json").write_text(json.dumps(fingerprints, indent=2) + "\n", encoding="utf-8")
            if args.withdraw:
                report["withdrawal"] = withdraw(snapshot, args.withdraw, runner)
                manifest = runner.read_manifest(snapshot / MANIFEST)
            for identifier in args.ids:
                mutation = next(row for row in manifest["mutations"] if row["id"] == identifier)
                row = {"id": identifier, "case": mutation["case"], "status": "unverified", "anchors": []}
                report["rows"].append(row)
                originals = {}
                for change in mutation["changes"]:
                    target = snapshot / change["file"]
                    source = target.read_bytes()
                    originals[target] = source
                    row["anchors"].append({"path": change["file"], "count": source.count(change["before"].encode()),
                                           "sha256": runner.digest(source)})
                if any(anchor["count"] != 1 for anchor in row["anchors"]):
                    row["reason"] = "P485_MUTATION_EXACT_ANCHOR"
                    continue
                row["baseline"] = runner.run_cdp(snapshot, manifest, options, output, identifier + "-baseline", mutation["case"])
                if not row["baseline"]["green"]:
                    row["reason"] = "P485_BASELINE_NOT_GREEN"
                    continue
                try:
                    for change in mutation["changes"]:
                        target = snapshot / change["file"]
                        target.write_bytes(originals[target].replace(change["before"].encode(), change["after"].encode(), 1))
                    row["mutant"] = runner.run_cdp(snapshot, manifest, options, output, identifier + "-mutant", mutation["case"])
                finally:
                    for target, original in originals.items():
                        target.write_bytes(original)
                row["restored"] = runner.run_cdp(snapshot, manifest, options, output, identifier + "-restored", mutation["case"])
                mutant = row["mutant"]
                killed = (mutant["complete"] and not mutant["errors"] and mutant["exitCode"] == 1
                          and len(mutant["assertions"]) == 1 and mutant["assertions"][0] in mutation["assertions"]
                          and mutant["footer"][0]["failedAssertions"] == 1)
                row["exitSequence"] = [row[phase].get("exitCode") for phase in ("baseline", "mutant", "restored")]
                row["restoredBytesEqual"] = all(target.read_bytes() == source for target, source in originals.items())
                row["status"] = "killed" if killed and row["restored"]["green"] and row["restoredBytesEqual"] else "unverified"
                print("P485_BROWSER_CASE " + json.dumps({key: row[key] for key in ("id", "status", "exitSequence")}), flush=True)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        report["error"] = type(error).__name__ + ": " + str(error)
    except KeyboardInterrupt:
        report["error"] = "Interrupted; no completed withdrawal proof."
    report["ok"] = (not report.get("error") and len(report["rows"]) == len(args.ids)
                    and all(row["status"] == "killed" for row in report["rows"]))
    (output / "receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("P485_BROWSER_VERDICT " + json.dumps({"ok": report["ok"], "receipt": str(output / "receipt.json")}), flush=True)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
