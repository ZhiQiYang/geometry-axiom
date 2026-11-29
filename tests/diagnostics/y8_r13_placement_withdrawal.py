#!/usr/bin/env python3
"""Five bounded single-change withdrawals against the shipped R13 DOM adapter.

Only the exact named ERR_ASSERTION failures below count. Build/import/timeout,
skips, altered counts, or any unrelated failure are not accepted as red.
The source checkout is never modified; the test reads a private product copy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "geometry-web/reconstruction-workspace.js"
SUITE = "tests/test_y8_r13_placement_handoff.js"
TESTS = [
    "Y8 R13 unplaced room reaches the existing placement form without a write",
    "Y8 R13 mobile placement opens the existing right panel",
    "Y8 R13 explicit placement return keeps the selected record and confirmed values",
    "Y8 R13 already placed room retains the original adoption path",
    "Y8 R13 unconfirmed height cannot enter either placement handoff or 3D",
    "Y8 R13 stale face pane cannot navigate another room placement form",
    "Y8 R13 previous project pane cannot navigate the next project",
    "Y8 R13 outstanding operation still blocks handoff",
    "Y8 R13 placement focus survives the existing inspector redraw on tab change",
    "Y8 R13 unplaced handoff keeps a saved distance basis note without a write",
]
MUTATIONS = [
    ("Y8_R13_ROUTE", "fiShowTab('prop');", "void 0; /* withdrawn navigation */",
     [TESTS[0], TESTS[1], TESTS[2], TESTS[8], TESTS[9]],
     ["Y8_R13_UNPLACED_OPENS_PLACEMENT", "Y8_R13_MOBILE_PLACEMENT_TAB", "Y8_R13_RETURN_STARTS_FROM_PLACEMENT", "Y8_R13_REDRAW_REACHES_PLACEMENT",
      "Y8_R13_NOTED_DISTANCE_REACHES_PLACEMENT"]),
    ("Y8_R13_FACE_OWNER",
     "if(!pane||Number(pane.dataset.bid)!==binding.bid||Number(submit?.dataset.bid)!==binding.bid||!input)",
     "if(!pane||!submit||!input)", [TESTS[5]], ["Y8_R13_PLACEMENT_FACE_OWNER"]),
    ("Y8_R13_MOBILE_PANEL",
     "if(window.innerWidth<=680)openPanel('right',document.getElementById('workspaceToggleRight'));",
     "void 0; /* withdrawn mobile panel visibility */", [TESTS[1]], ["Y8_R13_MOBILE_PLACEMENT_VISIBLE"]),
    ("Y8_R13_CURRENT_INPUT", "const currentInput=pane.querySelector('#placeOX');",
     "const currentInput=input;", [TESTS[8]], ["Y8_R13_FOCUS_CURRENT_PLACEMENT_INPUT"]),
    # L518-1 / P468-1: collect() must keep the saved distance basis note.
    ("Y8_R13_DISTANCE_BASIS",
     ":base?.fields?.[key]?.basis?clone(base.fields[key].basis):{kind:'distance',note:''}};",
     ":{kind:'distance',note:''}};", [TESTS[9]], ["Y8_R13_NOTED_DISTANCE_ZERO_HISTORY"]),
]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(out: Path, product: Path, expected_failures: list[str], markers: list[str]) -> dict:
    out.mkdir()
    node = shutil.which("node")
    if not node:
        raise RuntimeError("node is required")
    argv = [node, "--test", "--test-reporter=tap", SUITE]
    environment = {"GEOMETRY_Y8_R13_UI_SOURCE": str(product)}
    start = time.monotonic()
    process = subprocess.run(argv, cwd=ROOT, env={**os.environ, **environment},
                             capture_output=True, timeout=30)
    elapsed = time.monotonic() - start
    (out / "stdout.log").write_bytes(process.stdout)
    (out / "stderr.log").write_bytes(process.stderr)
    tap = process.stdout.decode("utf-8", errors="strict")
    rows = re.findall(r"^(not ok|ok) \d+ - (.+)$", tap, flags=re.MULTILINE)
    failed = [name for status, name in rows if status == "not ok"]
    counts = {key: int(re.search(r"^# " + key + r" (\d+)$", tap, flags=re.MULTILINE).group(1))
              for key in ["tests", "pass", "fail", "cancelled", "skipped", "todo"]}
    result = {"argv": argv, "cwd": str(ROOT), "env": environment,
              "exit": process.returncode, "seconds": elapsed, "failed": failed,
              "counts": counts, "source_sha256": digest(product.read_bytes()),
              "suite_sha256": digest((ROOT / SUITE).read_bytes()),
              "stdout_sha256": digest(process.stdout), "stderr_sha256": digest(process.stderr)}
    (out / "command.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    assert process.returncode == (1 if expected_failures else 0), "Y8_WITHDRAWAL_EXIT"
    assert [name for _, name in rows] == TESTS, "Y8_WITHDRAWAL_TEST_INVENTORY"
    assert failed == expected_failures, "Y8_WITHDRAWAL_UNRELATED_FAILURE"
    assert counts == {"tests":len(TESTS), "pass":len(TESTS)-len(expected_failures), "fail":len(expected_failures),
                      "cancelled":0, "skipped":0, "todo":0}, "Y8_WITHDRAWAL_EXACT_COUNTS"
    assert len(re.findall(r"^  code: 'ERR_ASSERTION'$", tap, flags=re.MULTILINE)) == len(expected_failures), "Y8_WITHDRAWAL_ASSERTION_ONLY"
    assert process.stderr == b"", "Y8_WITHDRAWAL_UNEXPECTED_STDERR"
    for marker in markers:
        assert marker in tap, "Y8_WITHDRAWAL_NAMED_ASSERTION: " + marker
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    original = SOURCE.read_bytes()
    text = original.decode("utf-8")
    rows = []
    for name, anchor, replacement, failures, markers in MUTATIONS:
        if text.count(anchor) != 1:
            raise RuntimeError("Y8_WITHDRAWAL_ANCHOR_COUNT: " + name)
        folder = out / name
        folder.mkdir()
        private = folder / "reconstruction-workspace.withdrawn.js"
        private.write_bytes(text.replace(anchor, replacement).encode("utf-8"))
        phases = [run(folder / "before", SOURCE, [], []),
                  run(folder / "withdrawn", private, failures, markers),
                  run(folder / "restored", SOURCE, [], [])]
        assert SOURCE.read_bytes() == original, "Y8_WITHDRAWAL_CHANGED_CHECKOUT"
        rows.append({"name":name, "exit":[row["exit"] for row in phases], "phases":phases})
        print(name + ": 0/1/0", flush=True)
    summary = {"status":"passed", "source_sha256":digest(original), "mutations":rows}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
