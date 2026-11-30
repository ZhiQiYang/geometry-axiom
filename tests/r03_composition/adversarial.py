"""Deterministic wrong-output probes discovered by an independent Z2 audit.

The immutable G report functions refresh only observed geometry metadata after
an intentional bad mutation. They do not construct framing or answer the new
checker. No checker is used while creating the attacks; detection happens only
after the complete wrong output exists. Exceptions never count as detection.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

from .cases import base_case, column
from .conformance import references


def _refresh_reports(case, output):
    witness = references()["g"]
    source = deepcopy(output["case"])
    p, z = source["params"], source["ceiling_z"]
    columns = [o for o in source["obstacles"] if o["type"] == "column"
               and max(z, o["bottom_z"]) < min(z + p["t"], o["top_z"])
               and max(z + p["t"], o["bottom_z"]) < min(z + p["t"] + p["h"], o["top_z"])]
    witness.contact_report(source, output["members"], columns)
    output["panels"] = witness.board_report(source, output["seams_a"], output["seams_b"],
                                            output["members"], columns)


def _off_jig(output, kind):
    changed = 0
    for row in output["members"]:
        if row["kind"] == "secondary" and row.get("mark_role") == "mark" and row["at"] == 363:
            row["kind"] = kind
            row["rect"][1] += 1
            row["rect"][3] += 1
            row["at"] += 1
            changed += 1
    if changed != 5:
        raise AssertionError("Z2_ADVERSARIAL_FIXED_MARK_PRECONDITION")


def _move_main_one(output):
    target = next(row for row in output["members"] if row["kind"] == "main" and row["seam"] == 916)
    old = list(target["rect"])
    target["rect"][0] += 1
    target["rect"][2] += 1
    target["shift"] += 1
    for row in output["members"]:
        if row["kind"] == "secondary":
            if row["rect"][0] == old[2]:
                row["rect"][0] += 1
            if row["rect"][2] == old[0]:
                row["rect"][2] += 1
            row["length"] = row["rect"][2] - row["rect"][0]


def attacks(construct=None):
    """Return explicit attacks; optional constructor is only for baseline."""
    if construct is None:
        from .generator import construct
    case = base_case()
    baseline = construct(case)
    answer = []

    def add(name, expected_code, reason, edit, refresh=False, source_case=None):
        source = case if source_case is None else source_case
        result = deepcopy(baseline) if source_case is None else construct(source)
        edit(result)
        if refresh:
            _refresh_reports(source, result)
        answer.append(dict(name=name, case=deepcopy(source), result=result,
                           expected_code=expected_code, reason=reason))

    add("off-jig-as-doubling", "Z2_MEMBER_SOURCE_KIND",
        "將五支 at=363 的副支移到 364 並冒充 doubling，軸向、角色、長度及實際接觸均完整；不能用 kind 逃過治具來源。",
        lambda out: _off_jig(out, "doubling"), refresh=True)
    add("off-jig-as-boundary", "Z2_MEMBER_SOURCE_KIND",
        "同一批離開治具的室內副支冒充 boundary，仍是 secondary 角色；不是既有合法柱面的 boundary 分類。",
        lambda out: _off_jig(out, "boundary"), refresh=True)
    add("arbitrary-main-shift", "Z2_MAIN_POSITION_POLICY",
        "縫 916 的主支任意平移 +1 並同步重接副支，物理承接仍滿足，但沒有 RC 避碰或 R-butt 貼合來源。",
        _move_main_one, refresh=True)

    def panel_keys(out):
        for panel in out["panels"]:
            panel["key"] = [999, 999]
    add("panel-key-spoof", "Z2_PANEL_KEY",
        "保留全部真板片、裁切與承接，卻把所有板片身分改為重複的 999/999。", panel_keys)
    add("boolean-member-id", "Z2_MEMBER_SCHEMA",
        "把整數 id=0 改成 bool False；Python 的數值相等不能代替 exact integer schema。",
        lambda out: out["members"][0].update(id=False))
    add("panel-nondict", "Z2_CHECK_OUTPUT_SCHEMA",
        "用 list 代替一筆 panel object，必須具名拒絕，AttributeError 不算檢出。",
        lambda out: out["panels"].__setitem__(0, []))

    def alias_sources(out):
        for member in out["members"]:
            if member["kind"] == "main":
                member["seam"] = 916
                member["shift"] = member["rect"][0] + 13 - 916
    add("alias-main-sources", "Z2_MAIN_POSITION_POLICY",
        "幾何保持原樣，四條主支卻共用第一條縫 916 並偽造自洽 shift，不能只驗來源集合包含此縫。",
        alias_sources)

    def relabel_mark(out):
        row = next(m for m in out["members"] if m["kind"] == "secondary" and m.get("mark_role") == "mark")
        row.update(mark_role="seam", at=1831)
    add("relabel-mark-as-seam", "Z2_SECONDARY_SOURCE_SEAM",
        "at=363 的記號料保持原位卻改稱縫 1831 的料，須驗來源與真矩形一致。", relabel_mark)
    add("fake-moved-marker", "Z2_MOVED_REPORT",
        "沒有退縫的輸出偽造 moved_a object；有效縫正確不能免除移位紀錄的 schema 及數值檢查。",
        lambda out: out.update(moved_a={"unrelated": True}))
    add("float-elevation", "Z2_MEMBER_SCHEMA",
        "把整數層高 2506 改為浮點 2506.0；值相等仍違反整數毫米輸出 schema。",
        lambda out: out["members"][0].update(z0=2506.0))

    def custom_jig_role(out):
        member = next(m for m in out["members"] if m["kind"] == "secondary" and m.get("mark_role") == "mark")
        member.update(role="custom", priority=5, core_role="custom")
    add("custom5-jig-role", "Z2_ROLE_POLICY",
        "真記號料冒稱 custom5 卻沒有開孔修邊來源，刷新接觸報告仍不能以較大優先級避開規則。",
        custom_jig_role, refresh=True)
    column_case = base_case()
    column_case["obstacles"] = [column()]
    def custom_column_cap(out):
        member = next(m for m in out["members"] if m["kind"] == "boundary" and m["role"] == "secondary")
        member.update(role="custom", priority=5, core_role="custom")
    add("custom5-column-cap-role", "Z2_ROLE_POLICY",
        "真正柱面 cap 保留原幾何卻升成無來源 custom5，不能冒稱有開孔優先級理由。",
        custom_column_cap, refresh=True, source_case=column_case)
    return answer


def _write(path, value):
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--out", type=Path)
    options = parser.parse_args(argv)
    available = {row["name"]: row for row in attacks()}
    if options.case not in available:
        parser.error("unknown case; choose one of " + ", ".join(available))
    attack = available[options.case]
    from .generator import construct
    from .checker import check
    marker = "Z2_ADVERSARIAL_" + attack["name"]
    baseline = check(attack["case"], construct(attack["case"]))
    report = dict(schema="r03-composition-adversarial/1", marker=marker,
                  name=attack["name"], expected_code=attack["expected_code"],
                  case=attack["case"], mutated_output=attack["result"], reason=attack["reason"],
                  baseline=baseline, failures=[], caught=False, official_receipt=False)
    if baseline:
        report["status"] = "baseline_failed"
        _write(options.out, report)
        raise AssertionError(marker + ": baseline must be []")
    try:
        report["failures"] = check(attack["case"], attack["result"])
    except Exception as exc:
        report.update(status="checker_exception", exception=type(exc).__name__, detail=str(exc))
        _write(options.out, report)
        raise AssertionError(marker + ": checker exception is not detection: " + type(exc).__name__) from None
    codes = sorted({row["code"] for row in report["failures"]})
    report["caught"] = attack["expected_code"] in codes
    report["status"] = "caught" if report["caught"] else "missed"
    _write(options.out, report)
    print(json.dumps({key: report[key] for key in ("marker", "name", "expected_code", "caught", "status")}
                     | {"codes": codes}, ensure_ascii=False, sort_keys=True))
    assert report["caught"], marker + ": missing " + attack["expected_code"]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
