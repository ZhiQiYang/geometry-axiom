"""Local, exact Node withdrawals; no official cost/census/browser receipt."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "tests/diagnostics/r03_preview_length_candidate_gate.cjs"
CASES = [
    ("R2054_WITHDRAW_CANDIDATE_ISOLATION", "R2054_OWN_GATE_WITH_PENDING_PEER",
     "return registryFor(root,isolated).load(root);", "return registry.load(root);"),
    ("R2054_WITHDRAW_ZERO_COUNT_BOUNDARY", "R2054_COUNTED_PEER_WITHOUT_COST",
     "row.assertions===0 && row.cost===null", "row.cost===null"),
    ("R2054_WITHDRAW_CANDIDATE_PROVENANCE", "R2054_ADOPTED_PEER_WITHOUT_COST",
     "row.provenance.kind==='candidate' &&", "true /* withdrawn candidate provenance */ &&"),
    ("R2054_WITHDRAW_COMPLETE_PREFLIGHT", "R2054_LEGACY_DRIFT_STILL_CHECKED",
     "registry.load(root,{allowCandidates:true})", "registry.load(root,{allowCandidates:false})"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    original = HELPER.read_bytes()
    report = {"kind": "author-local-diagnostic-not-ci-receipt", "browserExecuted": False,
              "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "sourceSha256": hashlib.sha256(original).hexdigest(), "rows": []}
    deadline = time.monotonic() + 180
    with tempfile.TemporaryDirectory(prefix="r2054-candidate-gate-") as temporary:
        target = Path(temporary) / "candidate-gate.cjs"
        for name, judge, before, after in CASES:
            before, after = before.encode(), after.encode()
            if original.count(before) != 1:
                raise ValueError(name + ": exact source anchor required")
            row = {"name": name, "judge": judge, "phases": []}
            for phase, source in (("baseline", original), ("withdrawn", original.replace(before, after, 1)), ("restored", original)):
                target.write_bytes(source)
                command = ["node", "--test", "--test-reporter=tap", "tests/test_r03_candidate_gate.js"]
                env = {**os.environ, "GEOMETRY_R2054_GATE_HELPER": str(target), "GEOMETRY_R2054_GATE_CASE": judge}
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise RuntimeError("R2054_DIAGNOSTIC_DEADLINE: not a kill")
                result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=min(20, remaining))
                stdout, stderr = name + "." + phase + ".stdout.log", name + "." + phase + ".stderr.log"
                (args.out / stdout).write_bytes(result.stdout)
                (args.out / stderr).write_bytes(result.stderr)
                text = result.stdout.decode("utf-8", errors="replace")
                expected = 1 if phase == "withdrawn" else 0
                accepted = (result.returncode == expected and not result.stderr and
                            all(re.search(r"^# " + field + " " + str(value) + r"$", text, re.M)
                                for field, value in (("tests", 1), ("pass", 1-expected), ("fail", expected),
                                                     ("skipped", 0), ("cancelled", 0), ("todo", 0))))
                accepted = accepted and bool(re.search(r"^" + ("not ok" if expected else "ok") + r" 1 - " + re.escape(judge) + r"$", text, re.M))
                if expected:
                    accepted = accepted and "code: 'ERR_ASSERTION'" in text and "name: 'AssertionError'" in text and ("error: '" + judge + "'") in text
                row["phases"].append({"phase": phase, "command": command, "exit": result.returncode,
                                      "stdout": stdout, "stderr": stderr, "accepted": bool(accepted)})
            row["restoredBytesEqual"] = target.read_bytes() == original and HELPER.read_bytes() == original
            row["ok"] = row["restoredBytesEqual"] and all(phase["accepted"] for phase in row["phases"])
            report["rows"].append(row)
            print(json.dumps({"name": name, "judge": judge, "exits": [phase["exit"] for phase in row["phases"]], "ok": row["ok"]}), flush=True)
            if not row["ok"]:
                break
    report["ok"] = len(report["rows"]) == len(CASES) and all(row["ok"] for row in report["rows"])
    (args.out / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
