"""Emit the open list from measured observations, separate from nonimplementation."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def open_observations(row):
    groups = defaultdict(list)
    for observation in row["observations"]:
        key = (observation.get("source"), observation.get("old"), observation.get("new"))
        groups[key].append(observation)
    return [observation for group in groups.values()
            if not any(item["existing"] == "red" or item.get("new_guard") for item in group)
            for observation in group if observation["existing"] == "green"]


def main():
    coverage = json.loads((HERE / "coverage.json").read_text())
    rows = [{"clause": row["id"], "title": row["title"], "observations": open_observations(row)}
            for row in coverage if row["has_remaining_observed_gap"]]
    result = {
        "schema": "axiom-gap-open-list/1", "green_gaps": rows,
        "no_implementation": [row["id"] for row in coverage if row["status"] == "unimplemented"],
        "not_yet_verified": [row["id"] for row in coverage if row["status"] in ("unverified", "blocked", "invalid", "equivalent")],
        "known_partial_or_defective_contracts": [{"clause": row["id"], "note": row["implementation_limitations"]}
            for row in coverage if row.get("implementation_limitations")],
        "warning": "綠僅指列明的既有測試執行範圍；未查證或無實作不是綠。相同條文可能已有別的子義受測試保護。",
    }
    (HERE / "remaining-gaps.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    lines = ["# 剩餘缺口", "", result["warning"], "",
             "## 已實際突變而仍綠", "",
             "| 條文 | 實作位置與被改壞的行為 | 已執行測試範圍 | 原始輸出 |",
             "|---|---|---|---|"]
    for row in rows:
        observations = row["observations"]
        locations = list(dict.fromkeys((o.get("source") or "未確認") + ":" + str(o.get("line", "?")) + " — " + o.get("scope", "") for o in observations))
        tests = list(dict.fromkeys(test for o in observations for test in o.get("tests", [])))
        raw = list(dict.fromkeys(path for o in observations for path in o.get("raw", []) if path.endswith((".stdout", ".stdout.log", ".stderr.log"))))
        cells = [row["clause"], "<br>".join(locations), "<br>".join(tests),
                 "<br>".join("[" + path.rsplit("/", 2)[-2] + "/" + Path(path).name + "](../" + path + ")" for path in raw)]
        lines.append("| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |")
    lines += ["", "## 無實作", "", "、".join(result["no_implementation"]), "",
              "現行 capability／attachment 封閉登錄與模型更新輸入欄位尚未提供這些契約，沒有可改壞的已完成產品路徑。可重跑依據見 `reproduce_existing_defects.cjs` 及 `existing-defects.stdout.log`。", "",
              "## 尚未查證或受阻", "", "、".join(result["not_yet_verified"]) or "無。", "",
              "## 子要求缺實作或原產品缺陷", ""]
    lines += ["- " + row["clause"] + "：" + row["note"] for row in result["known_partial_or_defective_contracts"]]
    (HERE / "remaining-gaps.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({key: len(result[key]) for key in ("green_gaps", "no_implementation", "not_yet_verified")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
