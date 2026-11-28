"""Author-side R205D frontend source withdrawals; never a formal ME receipt.

Run after A1 v2 P: python -B tests/diagnostics/derived_host_presentation_mutations.py
  --out <new-output-directory>. Each mutation restores its original bytes in
finally. The original node test is the sole judge; no result/expected rewriting.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from derived_host_node_result import judge

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "geometry-web"
MUTANTS = (
    ("R205D_DERIVED_LABEL_AS_RECT", "app.js", "return host?.derived ? '派生宿主' : host ? '自帶矩形面' : '承載面';", "return '自帶矩形面';", "R205D_CANVAS_MENU_DERIVED_NAME"),
    ("R205D_CANVAS_MENU_RESTORES_RECT_NAME", "canvas-context-menu.js", "kind === 'placement' ? placementKindName(id) : KIND_NAMES[kind]", "kind === 'placement' ? '自帶矩形面' : KIND_NAMES[kind]", "R205D_CANVAS_MENU_DERIVED_NAME"),
    ("R205D_VIEW_MENU_RESTORES_RECT_NAME", "view-context-menu.js", "root.kind === 'placement' ? placementKindName(root.id) : NAMES[root.kind]", "root.kind === 'placement' ? '自帶矩形面' : NAMES[root.kind]", "R205D_VIEW_MENU_DERIVED_NAME"),
    ("R205D_HIDDEN_ROOT_RESTORES_RECT_NAME", "workspace-view.js", "root.kind === 'placement' ? placementKindName(root.id) :", "root.kind === 'placement' ? '自帶矩形面' :", "R205D_HIDDEN_DERIVED_NAME"),
    ("R205D_DERIVED_FOOTER_FOUR_VERTICES", "app.js", "? `${width}×${height} mm · 外框`", "? `${width}×${height} mm · 4 頂點`", "R205D_UNION_SIZE"),
    ("R205D_EMPTY_SENTINEL_DRAWS_RECT", "app.js", "} else if (!f.empty) {", "} else {", "R205D_EMPTY_NO_OUTLINE"),
    ("R205D_UI_REFERENCE_DOUBLE_COUNT", "parameters.js", "return (oc.parameterUses||[]).filter(use=>use.parameterId===id);", "return (oc.parameterUses||[]).filter(use=>use.parameterId===id).concat(cards().flatMap(c=>c.fields.filter(f=>refs(f.expression).some(r=>r.parameterId===id)).map(f=>({kind:'parameter',id:c.id,label:c.name+'.'+f.name}))));", "R205D_ONE_REFERENCE_INVENTORY"),
    ("R205D_USAGE_IGNORES_NAVIGATION_TARGET", "parameters.js", "const target = u.navigationTarget || u;", "const target = u;", "R205D_FILL_BUTTON_TARGET"),
    ("R205D_USAGE_NAVIGATION_WRITES_POSITION", "parameters.js", "await renderObjects({persistPositions:false});if(context!==ReferenceWorkspace.context())return;selectObject(kind,id);", "await renderObjects({persistPositions:true});if(context!==ReferenceWorkspace.context())return;selectObject(kind,id);", "R205D_USE_NO_CANVAS_POS_WRITE"),
    ("R205D_RELATIONS_DUPLICATE_EACH_SLOT", "parameters.js", "if(drawn.has(key))continue;drawn.add(key);", "drawn.add(key);", "R205D_RELATION_ONE_LINE_PER_TARGET"),
    ("R205D_USAGE_CARD_ALWAYS_ONE", "parameters.js", "${o.card.fields.length} 個欄位 · ${usage(o.id).length} 處使用", "${o.card.fields.length} 個欄位 · 1 處使用", "R205D_CARD_THREE_SLOTS"),
    ("R205D_CARD_READ_WRITES_POSITION", "app.js", "function faceCard(f) {", "function faceCard(f) { f.cx += 1;", "R205D_CARD_READ_ZERO_WRITE"),
    ("R205D_PAN_USES_LEFT_BUTTON", "derived_host_workflow_test.js", "button:'middle',buttons:4,clickCount:1", "button:'left',buttons:1,clickCount:1", "R205D_PAN_TRUSTED_MIDDLE_BUTTON"),
)
FAILURES = {
    'R205D_DERIVED_LABEL_AS_RECT': ['R205D_CANVAS_MENU_NAMES_DERIVED_AND_ORDINARY_SEPARATELY','R205D_CANVAS_MULTI_MENU_KEEPS_TYPED_VARIANT_NAMES','R205D_VIEW_MENU_NAMES_DERIVED_HOST','R205D_HIDDEN_ROOT_NAMES_DERIVED_HOST','R205D_THREE_VIEW_PICK_AND_ARIA_KEEP_DERIVED_KIND'],
    'R205D_CANVAS_MENU_RESTORES_RECT_NAME': ['R205D_CANVAS_MENU_NAMES_DERIVED_AND_ORDINARY_SEPARATELY','R205D_CANVAS_MULTI_MENU_KEEPS_TYPED_VARIANT_NAMES'],
    'R205D_VIEW_MENU_RESTORES_RECT_NAME': ['R205D_VIEW_MENU_NAMES_DERIVED_HOST'],
    'R205D_HIDDEN_ROOT_RESTORES_RECT_NAME': ['R205D_HIDDEN_ROOT_NAMES_DERIVED_HOST'],
    'R205D_DERIVED_FOOTER_FOUR_VERTICES': ['R205D_NONRECTANGULAR_CARD_LABEL_AND_FOOTER'],
    'R205D_EMPTY_SENTINEL_DRAWS_RECT': ['R205D_EMPTY_CARD_AND_INSPECTOR_HAVE_NO_FAKE_SIZE'],
    'R205D_UI_REFERENCE_DOUBLE_COUNT': ['R205D_USAGE_NATIVE_SOURCE_NOT_RECOUNTED_BY_FRONTEND'],
    'R205D_USAGE_IGNORES_NAVIGATION_TARGET': ['R205D_USAGE_BUTTONS_USE_TYPED_NAVIGATION_TARGETS'],
    'R205D_USAGE_NAVIGATION_WRITES_POSITION': ['R205D_USAGE_NAVIGATION_BOUNDARY_IS_INSPECTOR_ONLY','R205D_USAGE_NAVIGATION_PLACEMENT_IS_INSPECTOR_ONLY'],
    'R205D_RELATIONS_DUPLICATE_EACH_SLOT': ['R205D_RELATIONS_DEDUP_TARGETS_WITHOUT_DEDUP_SLOTS'],
    'R205D_USAGE_CARD_ALWAYS_ONE': ['R205D_THREE_REAL_SLOTS_AND_CARD_REFERENCE_UNIT'],
    'R205D_CARD_READ_WRITES_POSITION': ['R205D_NONRECTANGULAR_CARD_LABEL_AND_FOOTER','R205D_EMPTY_CARD_AND_INSPECTOR_HAVE_NO_FAKE_SIZE','R205D_ORDINARY_RECTANGLE_AND_TYPED_ID_STAY_COMPATIBLE'],
    'R205D_PAN_USES_LEFT_BUTTON': ['R205D_BROWSER_PAN_USES_TRUSTED_MIDDLE_INPUT_WITHOUT_MUTATING_OBSERVATIONS'],
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    command = ["node", "--test", "--test-reporter=./tests/diagnostics/derived_host_reporter.cjs", "tests/test_derived_host_presentation.js"]
    results = []
    for name, file, old, new, assertion in MUTANTS:
        target = WEB / file
        original = target.read_bytes()
        old_bytes, new_bytes = old.encode(), new.encode()
        if original.count(old_bytes) != 1:
            raise RuntimeError(f"{name}: exact source target count != 1")
        mutated = original.replace(old_bytes, new_bytes)
        runs = []
        try:
            for phase, data in (("baseline", original), ("withdrawn", mutated), ("restored", original)):
                target.write_bytes(data)
                run = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=60)
                for stream in ("stdout", "stderr"):
                    (args.out / f"{name}.{phase}.{stream}").write_bytes(getattr(run, stream))
                outcome=judge(run,total=23,expected_failures=FAILURES[name] if phase=='withdrawn' else (),
                              assertion=assertion if phase=='withdrawn' else None)
                runs.append({"phase": phase, "command": command, "cwd": str(ROOT), "exit": run.returncode,
                             "source_sha256": digest(data), "source_bytes": len(data),
                             "stdout_sha256": digest(run.stdout), "stderr_sha256": digest(run.stderr),
                             "named_assertion": assertion, "node_outcome": outcome})
        finally:
            target.write_bytes(original)
        good = [r["exit"] for r in runs] == [0, 1, 0]
        results.append({"name": name, "path": str(target.relative_to(ROOT)), "ok": good, "runs": runs})
        print(name, "/".join(str(r["exit"]) for r in runs), assertion, "PASS" if good else "FAIL", flush=True)
        (args.out / "report.json").write_text(json.dumps({"schema": "r205d-presentation-author-withdrawals/1", "formalME": False, "results": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not good:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
