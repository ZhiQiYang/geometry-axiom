#!/usr/bin/env python3
"""Render the independent F1 oracle as an exact, standalone SVG plan.

Only Python's standard library is used. This script reads scenario.json and the
already generated oracle.json; it does not import oracle.py or product code,
recompute expected members, modify inputs, or render an App screenshot.

From the repository root:
    python tests/diagnostics/f1-living-room-20261209/render_oracle.py

The main plan and both enlarged details preserve equal x/y scale. Geometry in
the SVG remains in millimetres inside transformed or nested SVG groups. Labels,
leader lines, and warning circles are annotations, not additional timbers.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEFAULT_EVIDENCE = ROOT / "evidence" / HERE.name
NS = "http://www.w3.org/2000/svg"
INK = "#172b43"
MUTED = "#526780"
FAIL = "#bd2735"
PALETTE = {
    ("boundary", 1): ("#88512c", "邊界材 boundary"),
    ("primary", 2): ("#245f98", "主支 primary"),
    ("secondary", 3): ("#378275", "副支 secondary"),
    ("custom", 3): ("#8652a3", "沿凹角 custom 3"),
    ("custom", 4): ("#d18a18", "端接料 custom 4"),
}


def num(value):
    if isinstance(value, int):
        return str(value)
    return format(value, ".6f").rstrip("0").rstrip(".")


def add(parent, tag, text=None, **attrs):
    element = ET.SubElement(parent, tag, {
        name.replace("_", "-"): num(value) if isinstance(value, (int, float)) else str(value)
        for name, value in attrs.items() if value is not None
    })
    if text is not None:
        element.text = str(text)
    return element


def label(parent, x, y, text, size=16, color=INK, **attrs):
    return add(parent, "text", text, x=x, y=y, fill=color, font_size=size, **attrs)


def rect(parent, bounds, **attrs):
    x0, y0, x1, y1 = bounds
    return add(parent, "rect", x=x0, y=y0, width=x1-x0, height=y1-y0, **attrs)


def polygon_path(rings):
    return " ".join("M " + " L ".join(f"{num(x)} {num(y)}" for x, y in ring) + " Z" for ring in rings)


def timber(parent, member, prefix):
    color, _ = PALETTE[(member["role"], member["priority"])]
    node = rect(parent, member["rectMm"], fill=color,
                id=f"{prefix}-oracle-{member['oracleId']}",
                data_oracle_id=member["oracleId"], data_key=member["key"],
                data_role=member["role"], data_priority=member["priority"],
                data_length_mm=member["lengthMm"])
    add(node, "title", f"oracle #{member['oracleId']} · {member['key']}\n"
        f"{member['role']} / priority {member['priority']} · L={member['lengthMm']} mm\n"
        f"足跡 [x0,y0,x1,y1] = {member['rectMm']} mm\n"
        "獨立 oracle ID；不是 App 角材 ID")
    return node


def validate(scenario, oracle):
    if scenario.get("schema") != "f1-living-room-independent-oracle/1":
        raise ValueError("Unsupported scenario schema")
    if oracle.get("schema") != "f1-independent-oracle-result/1":
        raise ValueError("Unsupported oracle schema")
    members = oracle["timbers"]["members"]
    if len(members) != oracle["timbers"]["count"]:
        raise ValueError("Oracle member count disagrees with its summary")
    if sum(member["lengthMm"] for member in members) != oracle["timbers"]["totalLengthMm"]:
        raise ValueError("Oracle member lengths disagree with its summary")
    if len({member["oracleId"] for member in members}) != len(members):
        raise ValueError("Oracle IDs must be unique")
    for member in members:
        x0, y0, x1, y1 = member["rectMm"]
        if not (x1 > x0 and y1 > y0):
            raise ValueError("A member has an empty footprint")
        if (member["role"], member["priority"]) not in PALETTE:
            raise ValueError("Unmapped role/priority; add an explicit legend entry")
    actual_roles = Counter((m["role"], m["priority"]) for m in members)
    declared_roles = {(r["role"], r["priority"]): r["count"] for r in oracle["timbers"]["roleCounts"]}
    if dict(actual_roles) != declared_roles:
        raise ValueError("Role counts disagree with member records")
    failures = oracle["bearing"]["insufficientSegments"]
    if len(failures) != oracle["bearing"]["insufficientSegmentCount"]:
        raise ValueError("Bearing witness count disagrees with its summary")
    if len(failures) != 2 or any(item["axis"] != "v" for item in failures):
        raise ValueError("This F1 page layout requires exactly two horizontal failure witnesses")
    if scenario["layout"]["bearingThresholdMm"] != oracle["bearing"]["thresholdMm"]:
        raise ValueError("Scenario and oracle bearing thresholds disagree")
    if oracle["beamHeightWitness"]["panelIntersects"] or oracle["beamHeightWitness"]["timberIntersects"]:
        raise ValueError("This sourced-height F1 plan requires both layers to pass beneath B1")


def enlarged_detail(root, member_rows, failure, letter, top, gap, threshold, timber_width):
    left, width, height = 1050, 500, 325
    rect(root, (left, top, left+width, top+height), fill="white", stroke="#dfb8bd", rx=12)
    add(root, "circle", cx=left+26, cy=top+27, r=12, fill=FAIL)
    label(root, left+26, top+32, letter, 16, "white", font_weight=700, text_anchor="middle")
    center = failure["centerMm"]
    lo, hi = failure["rangeMm"]
    label(root, left+49, top+33, f"y = {center} mm 的板端縫", 20, font_weight=700)
    label(root, left+24, top+59, f"放大：x ∈ ({lo}, {hi})；缺口 {hi-lo} mm", 16, FAIL)

    # The window is selected around the witness; original member rectangles are
    # merely clipped by this SVG viewport, never shortened in the input data.
    x0, x1 = lo-45, hi+45
    y0, y1 = center-22, center+22
    detail_x, detail_y, scale = left+60, top+76, 4
    detail = add(root, "svg", x=detail_x, y=detail_y, width=(x1-x0)*scale,
                 height=(y1-y0)*scale, viewBox=f"{x0} {y0} {x1-x0} {y1-y0}",
                 preserveAspectRatio="xMidYMid meet", overflow="hidden",
                 id=f"detail-{letter}", aria_label=f"失敗見證 {letter}，等比例放大四像素每毫米")
    detail_defs = add(detail, "defs")
    detail_clip = add(detail_defs, "clipPath", id=f"detail-{letter}-clip", clipPathUnits="userSpaceOnUse")
    rect(detail_clip, (x0, y0, x1, y1))
    detail = add(detail, "g", clip_path=f"url(#detail-{letter}-clip)")
    rect(detail, (x0, y0, x1, y1), fill="#f5f7fa")
    rect(detail, (lo, y0, hi, y1), fill="#ffe4e7")
    for member in member_rows:
        a, b, c, d = member["rectMm"]
        if a < x1 and c > x0 and b < y1 and d > y0:
            timber(detail, member, f"detail-{letter}")
    before = center-gap//2
    after = center+(gap-gap//2)
    for edge in (before, after):
        add(detail, "line", x1=x0, y1=edge, x2=x1, y2=edge,
            stroke="#edf4fa", stroke_width=0.35, stroke_dasharray="1.5 1")
        add(detail, "line", x1=x0, y1=edge, x2=x1, y2=edge,
            stroke="#374b60", stroke_width=0.14, stroke_dasharray="1.5 1")
    # The solid red segment is the R43 open interval; white endpoint markers
    # keep the excluded endpoints visually distinct from its positive length.
    add(detail, "line", x1=lo, y1=center, x2=hi, y2=center, stroke=FAIL, stroke_width=0.8)
    for x in (lo, hi):
        add(detail, "circle", cx=x, cy=center, r=0.7, stroke=FAIL, stroke_width=0.4, fill="white")
        add(detail, "line", x1=x, y1=center-16, x2=x, y2=center-12, stroke=FAIL, stroke_width=0.25)
    add(detail, "line", x1=lo, y1=center-14, x2=hi, y2=center-14, stroke=FAIL, stroke_width=0.25)
    label(detail, (lo+hi)/2, center-16, f"{hi-lo} mm", 3.1, FAIL, text_anchor="middle", font_weight=700)
    for x in (lo-timber_width, lo, hi, hi+timber_width):
        label(root, detail_x+(x-x0)*scale, detail_y+(y1-y0)*scale+18,
              str(x), 12, MUTED, text_anchor="middle")
    label(root, left+24, top+286, f"虛線＝板邊 y={before}／{after} mm；中間板縫 {gap} mm", 14, MUTED)
    label(root, left+24, top+311,
          f"d−={failure['negativeMm']}、d+={failure['positiveMm']} mm < X={threshold} mm（R43）",
          17, FAIL, font_weight=700)


def render(scenario, oracle, scenario_bytes, oracle_bytes):
    validate(scenario, oracle)
    geometry = scenario["geometry"]
    layout = scenario["layout"]
    outer, holes = geometry["outer"], geometry["holes"]
    members = oracle["timbers"]["members"]
    failures = oracle["bearing"]["insufficientSegments"]
    count, failure_count = len(members), len(failures)
    root = ET.Element("svg", {"xmlns": NS, "width": "1600", "height": "1240",
        "viewBox": "0 0 1600 1240", "role": "img", "aria-labelledby": "title description"})
    add(root, "title", f"F1 客廳：獨立政策構造，非 App 結果；{count}支，{failure_count}段承接不足", id="title")
    add(root, "desc", "等比例毫米平面圖，直接讀取獨立 oracle 的角材矩形足跡。"
        "顯示來源 L 形輪廓、獨立柱投影、B1 樑投影與兩段承接不足的放大圖。"
        "這不是 App 走查截圖，也不是現場核對或使用者驗收。", id="description")
    add(root, "metadata", json.dumps({
        "schema": "f1-oracle-plan/1", "kind": "independent-oracle-visualization",
        "notAppEvidence": True, "realSiteVerified": False, "units": "mm",
        "scenarioSha256": hashlib.sha256(scenario_bytes).hexdigest(),
        "oracleSha256": hashlib.sha256(oracle_bytes).hexdigest(),
        "memberCount": count, "insufficientSegmentCount": failure_count,
        "mainPixelsPerMm": 0.17, "detailPixelsPerMm": 4,
    }, ensure_ascii=False, sort_keys=True))
    add(root, "style", "text {font-family:'Noto Sans TC','Noto Sans CJK TC','PingFang TC','Microsoft JhengHei',sans-serif;}"
        "#oracle-members rect:hover {filter:brightness(1.25);}")
    defs = add(root, "defs")
    room_path = polygon_path([outer, *holes])
    clip = add(defs, "clipPath", id="room-clip", clipPathUnits="userSpaceOnUse")
    add(clip, "path", d=room_path, fill_rule="evenodd", clip_rule="evenodd")
    hatch = add(defs, "pattern", id="column-hatch", width=40, height=40, patternUnits="userSpaceOnUse")
    add(hatch, "path", d="M 0 40 L 40 0", stroke="#a4b0bd", stroke_width=6)
    rect(root, (0, 0, 1600, 1240), fill="#fbfcfe")
    label(root, 48, 55, "F1 客廳｜獨立政策構造，非 App 結果", 32, font_weight=700)
    label(root, 48, 99, f"{count} 支，{failure_count} 段承接不足", 30, FAIL, font_weight=700)
    label(root, 48, 132, "來源治具尺寸；尚非現場核對。x=u、y=v；角材足跡等比例，標示單位為 mm。", 18, MUTED)
    add(root, "line", x1=48, y1=151, x2=1552, y2=151, stroke="#d9e2ec", stroke_width=1)

    main_x, main_y, scale = 100, 245, 0.17
    px = lambda x: main_x+x*scale
    py = lambda y: main_y+y*scale
    min_x, max_x = min(p[0] for p in outer), max(p[0] for p in outer)
    min_y, max_y = min(p[1] for p in outer), max(p[1] for p in outer)
    label(root, main_x, 180, f"主圖｜面積 {oracle['geometry']['netAreaM2']} m² · 完成長度 {oracle['timbers']['totalLengthMm']:,} mm", 18, font_weight=700)
    label(root, main_x, 202, "紅圈與指線是註記；將滑鼠指向每支角材可讀取 ID、長度及足跡。", 14, MUTED)
    add(root, "line", x1=px(min_x), y1=219, x2=px(max_x), y2=219, stroke=MUTED)
    for x in (min_x, max_x):
        add(root, "line", x1=px(x), y1=213, x2=px(x), y2=235, stroke=MUTED)
    label(root, (px(min_x)+px(max_x))/2, 214, f"{max_x-min_x} mm", 14, MUTED, text_anchor="middle")
    add(root, "line", x1=68, y1=py(min_y), x2=68, y2=py(max_y), stroke=MUTED)
    for y in (min_y, max_y):
        add(root, "line", x1=61, y1=py(y), x2=91, y2=py(y), stroke=MUTED)
    middle_y = (py(min_y)+py(max_y))/2
    label(root, 53, middle_y, f"{max_y-min_y} mm", 14, MUTED,
          transform=f"rotate(-90 53 {num(middle_y)})", text_anchor="middle")
    label(root, px(min_x), main_y-7, f"({min_x}, {min_y})", 12, MUTED)

    plan = add(root, "g", transform=f"translate({main_x} {main_y}) scale({scale})", id="main-plan")
    add(plan, "path", d=room_path, fill="#eef3f8", fill_rule="evenodd")
    beam = rect(plan, geometry["beam"]["xy"], fill="#b5becb", fill_opacity=0.38, clip_path="url(#room-clip)")
    add(beam, "title", f"B1 樑投影：{geometry['beam']['xy']}；z={geometry['beam']['z']} mm。"
        f"本圖完成高程 {geometry['fixtureFinishHeightMm']}，無板層或木層正體積相交。")
    for hole in holes:
        hole_path = polygon_path([hole])
        add(plan, "path", d=hole_path, fill="#e0e5ec")
        add(plan, "path", d=hole_path, fill="url(#column-hatch)")
    member_group = add(plan, "g", id="oracle-members")
    for member in members:
        timber(member_group, member, "main")
    seams = add(plan, "g", clip_path="url(#room-clip)", id="board-seam-centers")
    for seam in oracle["bearing"]["seams"]:
        for segment in seam["segments"]:
            lo, hi = segment["rangeMm"]
            center = seam["centerMm"]
            points = (center, lo, center, hi) if seam["axis"] == "u" else (lo, center, hi, center)
            add(seams, "line", x1=points[0], y1=points[1], x2=points[2], y2=points[3],
                stroke="#526780", stroke_width=0.7, stroke_dasharray="15 15", vector_effect="non-scaling-stroke")
    add(plan, "path", d=room_path, fill="none", stroke=INK, stroke_width=1.5,
        vector_effect="non-scaling-stroke")

    for hole in holes:
        hx0, hx1 = min(p[0] for p in hole), max(p[0] for p in hole)
        hy0, hy1 = min(p[1] for p in hole), max(p[1] for p in hole)
        cx, cy = px((hx0+hx1)/2), py((hy0+hy1)/2)
        label(root, cx, cy-4, "柱投影", 12, INK, text_anchor="middle", font_weight=700)
        label(root, cx, cy+13, f"{hx1-hx0}×{hy1-hy0}", 11, INK, text_anchor="middle")
    # The source F1 outline's sole re-entrant vertex identifies its omitted
    # corner. This label occupies empty area, without changing the outline.
    notch = outer[3]
    label(root, px((notch[0]+max_x)/2), py((notch[1]+max_y)/2)-9,
          f"凹角 {(max_x-notch[0])}×{(max_y-notch[1])}", 18, MUTED, text_anchor="middle")
    label(root, px((notch[0]+max_x)/2), py((notch[1]+max_y)/2)+16,
          "外輪廓扣除區", 15, MUTED, text_anchor="middle")

    legend_x, legend_y = 1050, 165
    rect(root, (legend_x, legend_y, 1550, 395), fill="white", stroke="#d9e2ec", rx=12)
    label(root, legend_x+24, legend_y+31, "角材角色與數量", 20, font_weight=700)
    a, b = layout["timberSectionMm"]
    label(root, legend_x+24, legend_y+56, f"截面 {a}×{b} · X={layout['bearingThresholdMm']} · 固定治具 {layout['jigStepMm']}", 16, MUTED)
    counts = Counter((m["role"], m["priority"]) for m in members)
    for index, (key, (color, name)) in enumerate(PALETTE.items()):
        y = legend_y+81+27*index
        rect(root, (legend_x+24, y-12, legend_x+47, y+3), fill=color, rx=2)
        label(root, legend_x+60, y+1, name, 16)
        label(root, 1525, y+1, f"{counts[key]} 支", 17, font_weight=700, text_anchor="end")
    label(root, legend_x+24, legend_y+217, "細虛線＝板縫中心；淡灰橫帶＝B1 樑投影", 14, MUTED)

    for index, failure in enumerate(failures):
        letter = chr(ord("A")+index)
        top = 420+index*360
        lo, hi = failure["rangeMm"]
        source_x, source_y = px((lo+hi)/2), py(failure["centerMm"])
        target_y = top+78
        leader = f"M {num(source_x+7)} {num(source_y-7)} L {num(source_x+25)} {num(source_y-25)} H 1008 V {target_y} H 1050"
        add(root, "path", d=leader, fill="none", stroke=FAIL, stroke_width=1.5)
        add(root, "circle", cx=source_x, cy=source_y, r=8, fill="none", stroke="white", stroke_width=5)
        add(root, "circle", cx=source_x, cy=source_y, r=8, fill="none", stroke=FAIL, stroke_width=2)
        label(root, source_x-20, source_y-12, letter, 17, FAIL, font_weight=700)
        enlarged_detail(root, members, failure, letter, top, layout["gapMm"], layout["bearingThresholdMm"], a)

    bar_y = 1101
    add(root, "line", x1=main_x, y1=bar_y, x2=main_x+1000*scale, y2=bar_y, stroke=INK, stroke_width=3)
    for tick in (0, 500, 1000):
        x = main_x+tick*scale
        add(root, "line", x1=x, y1=bar_y-5, x2=x, y2=bar_y+5, stroke=INK, stroke_width=2)
        label(root, x, bar_y+23, str(tick), 13, MUTED, text_anchor="middle")
    label(root, main_x+1000*scale+22, bar_y+5, "mm", 14, MUTED)
    panel_z = oracle["beamHeightWitness"]["panelLayerZMm"]
    timber_z = oracle["beamHeightWitness"]["timberLayerZMm"]
    label(root, 380, bar_y+4, f"B1：板層 z={panel_z[0]}…{panel_z[1]}；木層 z={timber_z[0]}…{timber_z[1]}", 14, MUTED)
    label(root, 380, bar_y+25, "與樑底僅接觸，無正體積相交；本高程不扣 B1。", 14, MUTED)
    add(root, "line", x1=48, y1=1150, x2=1552, y2=1150, stroke="#d9e2ec")
    label(root, 48, 1177, "D44／I54 允許承接不足的合法試排保存；本圖不主張全縫通過，不改 X，也不取代完整原生合法性檢查。", 17)
    label(root, 48, 1203, "幾何資料直接來自 scenario.json 與 oracle.json；所有 oracle ID 均非 App ID。本圖不屬 App 走查或使用者驗收證據。", 15, MUTED)
    label(root, 48, 1226, f"scenario SHA-256 {hashlib.sha256(scenario_bytes).hexdigest()[:16]}…  ·  oracle SHA-256 {hashlib.sha256(oracle_bytes).hexdigest()[:16]}…  ·  完整雜湊保留於 SVG metadata", 12, MUTED)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, default=HERE/"scenario.json")
    parser.add_argument("--oracle", type=Path, default=DEFAULT_EVIDENCE/"oracle.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_EVIDENCE/"oracle-plan.svg")
    args = parser.parse_args()
    scenario_bytes = args.scenario.read_bytes()
    oracle_bytes = args.oracle.read_bytes()
    result = render(json.loads(scenario_bytes), json.loads(oracle_bytes), scenario_bytes, oracle_bytes)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(result)
    print(json.dumps({"output": str(args.out), "bytes": len(result),
                      "sha256": hashlib.sha256(result).hexdigest()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
