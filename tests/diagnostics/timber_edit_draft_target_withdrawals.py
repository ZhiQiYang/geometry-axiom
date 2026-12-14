"""角材編修表單目標守門的具名撤回；不改任何測試或原生定義。

每個撤回把 geometry-web/app.js 的一小段改回沒有守門的寫法，跑指定測試，確認指定斷言變紅，
再還原並確認回綠。每項的結束碼序列必須是 [0, 1, 0]，產品檔前後雜湊相同。

    python tests/diagnostics/timber_edit_draft_target_withdrawals.py --out /tmp/timber-edit-withdrawals
    GEOMETRY_BRIDGE=/absolute/current/bridge python tests/diagnostics/timber_edit_draft_target_withdrawals.py --browser --out DIR

--browser 另跑真 Chromium 的 tests/diagnostics/timber_edit_selection_draft_browser.cjs（1400 與 390），
只含列有瀏覽器斷言的撤回；需要 Playwright 與當前樹建出的橋接器。
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
PRODUCT = ROOT / "geometry-web/app.js"
NODE = ["node", "--test", "--test-reporter=spec", "tests/test_timber_edit_draft_target.js"]
BROWSER = ["node", "tests/diagnostics/timber_edit_selection_draft_browser.cjs"]

SCOPE = '    if (/^tbEdit/.test(id) && state.timberEditTarget !== timberEditTarget) continue;\n'
TARGET = ('  return JSON.stringify([timber.id, timber.A ?? null, timber.B ?? null, timber.dir ?? null, timber.side ?? null,\n'
          '    timber.role ?? null, d && [d.anchor ?? null, d.selector ?? null, d.priority ?? null]]);\n')
GUARD = ('  if (!editTimber || $("faceInspectorContent")?.querySelector("#tbEditForm")?.dataset.timberEditTarget '
         '!== timberEditDraftTarget(editTimber)) {\n')
REREAD = '沒有送出。已重新讀取，請核對後再套用。`);\n    renderFaceInspector();\n'
STAMP = ' data-timber-edit-target="${esc(timberEditDraftTarget(t2))}"'
CAPTURE = '    timberEditTarget: pane.querySelector("#tbEditForm")?.dataset.timberEditTarget,\n'

# name, original text, withdrawn text, node kill assertion, browser kill assertion (None = node only)
WITHDRAWALS = [
    ("TBEDIT_WITHDRAW_RESTORE_SCOPE", SCOPE, "",
     "TBEDIT_SWITCH_SHOWS_NEW_TIMBER_ONLY", "TBEDIT_BROWSER_SWITCH_SHOWS_NEW_TIMBER_ONLY"),
    ("TBEDIT_WITHDRAW_BASE_CONTENT", TARGET, "  return JSON.stringify([timber.id]);\n",
     "TBEDIT_CHANGED_BASE_SHOWS_CURRENT_A", "TBEDIT_BROWSER_CHANGED_DEFINITION_SHOWS_CURRENT"),
    ("TBEDIT_WITHDRAW_APPLY_GUARD", GUARD, "  if (!editTimber) {\n",
     "TBEDIT_APPLY_STALE_FORM_REFUSED", "TBEDIT_BROWSER_STALE_FORM_NO_DIALOG"),
    ("TBEDIT_WITHDRAW_KEEP_SAME_TARGET", SCOPE, "    if (/^tbEdit/.test(id)) continue;\n",
     "TBEDIT_SAME_TARGET_REDRAW_KEEPS_INPUT", "TBEDIT_BROWSER_SAME_TARGET_REDRAW_KEEPS_INPUT"),
    ("TBEDIT_WITHDRAW_GUARD_REREAD", REREAD, '沒有送出。已重新讀取，請核對後再套用。`);\n',
     "TBEDIT_APPLY_STALE_FORM_REREAD", "TBEDIT_BROWSER_STALE_FORM_REREAD"),
    ("TBEDIT_WITHDRAW_FORM_STAMP", STAMP, "",
     "TBEDIT_SWITCH_SHOWS_NEW_TIMBER_ONLY", None),
    ("TBEDIT_WITHDRAW_CAPTURE", CAPTURE, "",
     "TBEDIT_SAME_TARGET_REDRAW_KEEPS_INPUT", None),
    ("TBEDIT_WITHDRAW_NARROW_SCOPE", SCOPE, SCOPE.replace("/^tbEdit/", "/^tb/"),
     "TBEDIT_OTHER_DRAFTS_UNAFFECTED", None),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--only", action="append", default=[])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.browser and not os.environ.get("GEOMETRY_BRIDGE"):
        raise SystemExit("--browser needs GEOMETRY_BRIDGE (a bridge built from this tree)")
    before = PRODUCT.read_bytes()
    kind = "browser" if args.browser else "node"
    command = BROWSER if args.browser else NODE
    selected = [row for row in WITHDRAWALS if (not args.only or row[0] in args.only) and (row[4] if args.browser else True)]
    unknown = set(args.only) - {row[0] for row in WITHDRAWALS}
    if unknown or not selected:
        raise SystemExit("unknown or empty selection: " + ", ".join(sorted(unknown)))
    receipt = {"kind": kind, "command": command, "sourceBeforeSha256": hashlib.sha256(before).hexdigest(),
               "testSha256": hashlib.sha256((ROOT / command[-1]).read_bytes()).hexdigest(), "withdrawals": []}

    def run(label):
        began = time.monotonic()
        extra = ["--out", str(args.out / (label + "-browser"))] if args.browser else []
        result = subprocess.run(command + extra, cwd=ROOT, capture_output=True, timeout=1500 if args.browser else 120)
        (args.out / (label + ".stdout")).write_bytes(result.stdout)
        (args.out / (label + ".stderr")).write_bytes(result.stderr)
        return {"label": label, "exit": result.returncode, "seconds": round(time.monotonic() - began, 1),
                "sourceSha256": hashlib.sha256(PRODUCT.read_bytes()).hexdigest()}, result.stdout + result.stderr

    failures = []
    try:
        for name, original, withdrawn, node_kill, browser_kill in selected:
            kill = browser_kill if args.browser else node_kill
            if before.count(original.encode()) != 1:
                raise RuntimeError(name + ": withdrawal anchor must match the real implementation exactly once")
            green, _ = run(name + ".green")
            PRODUCT.write_bytes(before.replace(original.encode(), withdrawn.encode()))
            try:
                mutant, output = run(name + ".withdrawn")
            finally:
                PRODUCT.write_bytes(before)
            restored, _ = run(name + ".restored")
            row = {"name": name, "killAssertion": kill, "killed": kill.encode() in output,
                   "exitSequence": [green["exit"], mutant["exit"], restored["exit"]], "runs": [green, mutant, restored]}
            row["verified"] = (row["exitSequence"] == [0, 1, 0] and row["killed"]
                               and green["sourceSha256"] == restored["sourceSha256"] == receipt["sourceBeforeSha256"]
                               and mutant["sourceSha256"] != receipt["sourceBeforeSha256"])
            receipt["withdrawals"].append(row)
            print(name, row["exitSequence"], "killed=" + str(row["killed"]), kill, flush=True)
            if not row["verified"]:
                failures.append(name)
    finally:
        PRODUCT.write_bytes(before)
        receipt["sourceAfterSha256"] = hashlib.sha256(PRODUCT.read_bytes()).hexdigest()
        receipt["verified"] = (not failures and len(receipt["withdrawals"]) == len(selected)
                               and receipt["sourceBeforeSha256"] == receipt["sourceAfterSha256"])
        (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if not receipt["verified"]:
        raise SystemExit("withdrawals not verified: " + ", ".join(failures))


if __name__ == "__main__":
    main()
