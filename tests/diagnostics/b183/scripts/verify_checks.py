#!/usr/bin/env python3
"""核對 18-3 走查輸出；不是成本、正式 CI 或突變收據產生器。"""
import argparse
import json
from pathlib import Path

REQUIRED = {
    "A": [
        "S5_FINISH_FRAME_FROM_FACE_PLACEMENT",
        "S5_MATERIAL_RETURNS_TO_FINISH_FORM",
        "S5_THRESHOLD_RETURN_KEEPS_DRAFT",
        "S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON",
        "SAVE_A_FILE_MENU_CLICKABLE_IN_FACE",
    ],
    "B": ["B0_CARD_ENTER_BUTTON_CLICKABLE"],
    "C": [],
}
COUNTS = {"A": 18, "B": 24, "C": 5}


def validate(rows, expected_false=None):
    """預設兩寬全部為是；撤回僅接受逐名、逐寬指定的精確失敗集合。"""
    expected_false = set(expected_false or [])
    problems, seen = [], set()
    allowed_false = {(width, code) for width in (1400, 390) for codes in REQUIRED.values() for code in codes}
    if not expected_false <= allowed_false:
        problems.append("不明撤回 marker 或寬度")
    for row in rows:
        phase, viewport = row.get("phase"), row.get("viewport", {})
        width, height = viewport.get("width"), viewport.get("height")
        if phase not in REQUIRED or width not in (1400, 390) or height != (844 if width == 390 else 900):
            problems.append("不明階段或viewport")
            continue
        key = (phase, width)
        if key in seen:
            problems.append(f"重複階段 {key}")
        seen.add(key)
        checks = row.get("checks", [])
        codes = [check.get("code") for check in checks]
        if len(checks) != COUNTS[phase] or len(set(codes)) != len(codes):
            problems.append(f"{key} 核對數不符或重複")
        if row.get("fatal") or any(str(error).startswith("PAGEERR ") for error in row.get("errors", [])):
            problems.append(f"{key} 有執行錯誤")
        for check in checks:
            code, value = check.get("code"), check.get("pass")
            expected = (width, code) not in expected_false
            if not isinstance(value, bool) or value is not expected:
                problems.append(f"{key} {code}: expected {expected}, got {value}")
        for code in REQUIRED[phase]:
            matches = [check for check in checks if check.get("code") == code]
            if len(matches) != 1:
                problems.append(f"{key} 缺少或重複 {code}")
        should_pass = not any((width, code) in expected_false for code in codes)
        if row.get("pass") is not should_pass:
            problems.append(f"{key} exit verdict 不符逐項核對")
    if seen != {(phase, width) for phase in REQUIRED for width in (1400, 390)}:
        problems.append("必須包含 A/B/C × 1400/390 六份原結果")
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--expect-false", action="append", default=[], metavar="WIDTH:MARKER")
    args = parser.parse_args()
    expected = []
    for item in args.expect_false:
        width, code = item.split(":", 1)
        expected.append((int(width), code))
    rows = [json.loads((args.directory / f"walk_flow.{phase}-{width}.result.json").read_text())
            for width in (1400, 390) for phase in REQUIRED]
    problems = validate(rows, expected)
    print(json.dumps({"ok": not problems, "problems": problems, "expected_false": expected}, ensure_ascii=False))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
