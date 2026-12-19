"""H3(a) 真實事件接線及拒絕契約的作者端具名撤回。

逐位元組保存真 app.js，對每個撤回實跑 P／撤回／還原，finally 還原。
這是 Node VM 執行 shipping handler，並非真 Chromium 或正式 Mutation evidence。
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
    ("H3_DRAFT_GATE_REFUSAL_GUARD", "H3_DRAFT_GATE_REFUSAL_CANNOT_REPLACE_SKELETON_PICK",
     "tests/test_h3_skeleton_ui.js", "H3_DRAFT_REFUSAL_PRESERVES_PICK",
     '  if (selectObject(c.kind === "space" ? "space" : c.kind, c.id, c.additive) === false) return;',
     '  selectObject(c.kind === "space" ? "space" : c.kind, c.id, c.additive);'),
    ("H3_CARD_SHARED_NATIVE_CONTRACT", "H3_CARD_AND_FACE_REJECT_THE_SAME_INCOMPLETE_NATIVE_HOST",
     "tests/test_h3_skeleton_ui.js", "H3_CARD_COMPLETE_NATIVE_CONTRACT",
     '    const valid = faceDerivedHostVerified(host);', '    const valid = true;'),
    ("H3_SHIPPING_POINTERDOWN", "H3_POINTERDOWN_UP_AND_WINDOW_DELETE_USE_SHIPPING_EVENT_WIRING",
     "tests/test_h3_skeleton_ui.js", "H3_POINTERDOWN_RECORDS_TIMBER_HIT",
     'skeleton: e.target?.closest?.("[data-skeleton-timber]")?.dataset.skeletonTimber ?? null,',
     'skeleton: null,'),
    ("H3_SHIPPING_WINDOW_DELETE", "H3_POINTERDOWN_UP_AND_WINDOW_DELETE_USE_SHIPPING_EVENT_WIRING",
     "tests/test_h3_skeleton_ui.js", "H3_DELETE_EVENT_ZERO_WRITE", GUARD, ""),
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
