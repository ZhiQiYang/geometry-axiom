"""G2-4 作者端 Node 具名撤回；不是正式 Mutation evidence。

每次直接修改真 app.js，保存原始 stdout/stderr 與命令、退出碼；finally
逐位元組還原。瀏覽器版 Delete/pointerdown 撤回另跑 P5121，不能以此冒充。
用法：python3 -B tests/diagnostics/g2_w1_withdrawals.py --out <checkout 外目錄>
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "geometry-web/app.js"
GUARD = '''  if (skeletonPickFor(oc.sel.kind, oc.sel.id)) {
    e.preventDefault(); toast("確認後骨架為唯讀；不刪除角材或宿主"); return true;
  }
'''
CASES = [
    ("G2_W1_GLOBAL_DISCLOSURE", "G2_W1_DISCLOSURE_OPEN_STATE_BELONGS_TO_EACH_CARD",
     "tests/test_g2_w1_followup.js", "G2_W1_OTHER_CARD_STAYS_CLOSED",
     "return JSON.stringify([ReferenceWorkspace.context().id, cardKey]);",
     "return JSON.stringify([ReferenceWorkspace.context().id]);"),
    ("G2_W1_CONTEXT_REMOVED", "G2_W1_DISCLOSURE_CONTEXT_ISOLATES_REUSED_TYPED_IDS",
     "tests/test_g2_w1_followup.js", "G2_W1_NEW_PROJECT_DEFAULT_CLOSED",
     "return JSON.stringify([ReferenceWorkspace.context().id, cardKey]);",
     "return JSON.stringify([cardKey]);"),
    ("G2_W1_TOGGLE_WRONG_OWNER", "G2_W1_TOGGLE_RECORDS_THE_RENDERED_CARD_NOT_NEW_SELECTION",
     "tests/test_g2_w1_followup.js", "G2_W1_TOGGLE_USES_DOM_OWNER",
     "skeletonTechnicalKey(list.dataset.skeletonList)",
     'skeletonTechnicalKey(oc.sel.kind + ":" + oc.sel.id)'),
    ("G2_W1_POINTERDOWN_FORGETS_MEMBER", "G2_W1_POINTERDOWN_RETAINS_MEMBER_THROUGH_CARD_SELECTION",
     "tests/test_g2_w1_followup.js", "G2_W1_POINTERDOWN_RECORDS_MEMBER",
     'skeleton: e.target?.closest?.("[data-skeleton-timber]")?.dataset.skeletonTimber ?? null,',
     'skeleton: null,'),
    ("G2_W1_DELETE_GUARD_REMOVED", "W1_UI_DELETE_ON_PICKED_MEMBER_DELETES_NOTHING",
     "tests/test_w1_skeleton_presentation.js", "W1_UI_DELETE_READONLY_GUARD", GUARD, ""),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error("原始輸出須放在 checkout 外")
    out.mkdir(parents=True, exist_ok=True)
    original = APP.read_bytes()
    rows = []
    try:
        for name, test, file, marker, old, new in CASES:
            source = original.decode("utf-8")
            if source.count(old) != 1:
                raise RuntimeError(name + ": 撤回錨點不唯一")
            cmd = ["node", "--test", "--test-reporter=spec", "--test-name-pattern=^" + test + "$", file]
            phases = []
            for phase in ("baseline", "withdrawn", "restored"):
                APP.write_bytes(source.replace(old, new).encode("utf-8") if phase == "withdrawn" else original)
                p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=60)
                stem = out / (name + "-" + phase)
                stem.with_suffix(".stdout").write_bytes(p.stdout)
                stem.with_suffix(".stderr").write_bytes(p.stderr)
                output = (p.stdout + p.stderr).decode("utf-8", errors="replace")
                result = {"phase": phase, "command": cmd, "exit": p.returncode,
                          "assertion": marker, "namedAssertionError": "AssertionError [ERR_ASSERTION]: " + marker in output}
                stem.with_suffix(".command.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
                phases.append(result)
            exits = [phase["exit"] for phase in phases]
            ok = exits == [0, 1, 0] and phases[1]["namedAssertionError"] and APP.read_bytes() == original
            row = {"name": name, "exits": exits, "named": marker, "ok": ok}
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    finally:
        APP.write_bytes(original)
    report = {"formalEvidence": False, "sourceSha256": hashlib.sha256(original).hexdigest(),
              "restoredBytesExact": APP.read_bytes() == original, "rows": rows,
              "ok": bool(rows) and all(row["ok"] for row in rows)}
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
