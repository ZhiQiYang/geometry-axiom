"""U4：已確認交丁鋪排的矩形骨架研究 oracle。

來源是 D42/D43 的明示鋪排；不把 straight/2 的 FT01 偏好改成新公理。
各 band 的 FT04 必需記號取聯集，所有可放料的跨共用它（保留 C9）。
本檔建構候選；接受與否由另一個、不 import 本檔的 checker 決定。
沒有產品 World 寫入，不載入舊 oracle，也不更改既有 byte pin。
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import time


SCHEMA = "r03-stagger/1"
D1 = 100_000_000
FIELDS = {"schema", "bounds", "panel", "gap", "width", "depth", "maximum",
          "length_axis", "start_max", "stagger_axis", "delta", "threshold",
          "limits"}
HARD_LIMITS = {"members": 512, "guides": 16, "seams_per_axis": 64, "panels": 4225}


def example_case():
    """明示的固定測試向量，並非產品預設。"""
    return dict(schema=SCHEMA, bounds=[0, 0, 3740, 3000], panel=[915, 1830],
                gap=2, width=27, depth=33, maximum=367, length_axis=1,
                start_max=[False, False], stagger_axis=1, delta=916,
                threshold={"num": 8, "den": 1}, limits=dict(HARD_LIMITS))


def validate(case):
    if not isinstance(case, dict) or set(case) != FIELDS or case["schema"] != SCHEMA:
        raise ValueError("U4_INPUT_FIELDS")
    def scalar(value):
        return type(value) is int and abs(value) <= D1
    if (not isinstance(case["bounds"], list) or len(case["bounds"]) != 4
            or not all(scalar(x) for x in case["bounds"])
            or any(case["bounds"][i] >= case["bounds"][i+2] for i in (0, 1))):
        raise ValueError("U4_BOUNDS")
    if (not isinstance(case["panel"], list) or len(case["panel"]) != 2
            or not all(scalar(x) and x > 0 for x in case["panel"])
            or not all(scalar(case[k]) and case[k] > 0 for k in ("width", "depth", "maximum"))
            or not scalar(case["gap"]) or case["gap"] < 0):
        raise ValueError("U4_DIMENSIONS")
    if (type(case["length_axis"]) is not int or case["length_axis"] not in (0, 1)
            or type(case["stagger_axis"]) is not int
            or case["stagger_axis"] != case["length_axis"]):
        raise ValueError("U4_STAGGER_PRIMARY_AXIS_UNSUPPORTED")
    if (not isinstance(case["start_max"], list) or len(case["start_max"]) != 2
            or any(type(x) is not bool for x in case["start_max"])):
        raise ValueError("U4_CORNER")
    if any(not scalar(case["bounds"][i+2]-case["panel"][i] if case["start_max"][i]
                      else case["bounds"][i]) for i in (0, 1)):
        raise ValueError("U4_ORIGIN_D1")
    if (not scalar(case["delta"]) or not case["delta"]
            or case["delta"] % (case["panel"][case["stagger_axis"]] + case["gap"]) == 0):
        raise ValueError("U4_D10B_COINCIDENT_ROWS")
    x = case["threshold"]
    if (not isinstance(x, dict) or set(x) != {"num", "den"}
            or any(type(v) is not int or not 0 < v <= 2**63-1 for v in x.values())):
        raise ValueError("U4_THRESHOLD")
    limits = case["limits"]
    if (not isinstance(limits, dict) or set(limits) != set(HARD_LIMITS)
            or any(type(v) is not int or not 0 < v <= HARD_LIMITS[k] for k, v in limits.items())):
        raise ValueError("U4_LIMITS")
    return deepcopy(case)


def _seams(lo, hi, origin, panel, gap, shift, limit):
    pitch, base = panel + gap, origin + panel + gap // 2 + shift
    first = (lo + gap // 2 - base) // pitch + 1
    last = (hi - (gap - gap // 2) - base - 1) // pitch
    if last-first+1 > limit:
        raise ValueError("U4_SEAM_CAPACITY")
    return [dict(k=k, coordinate=base+k*pitch) for k in range(first, last+1)]


def _bodies(lo, hi, origin, panel, gap, shift):
    pitch = panel + gap
    first = (lo-panel-origin-shift)//pitch+1
    last = (hi-origin-shift-1)//pitch
    if last-first+1 > 66:
        raise ValueError("U4_PANEL_CAPACITY")
    return [(k, max(lo, origin+shift+k*pitch), min(hi, origin+shift+k*pitch+panel))
            for k in range(first, last+1)]


def _marks(case, seams, band):
    b, w, maximum = case["length_axis"], case["width"], case["maximum"]
    lo, hi = case["bounds"][b], case["bounds"][b+2]
    ends = [(lo, None)] + [(row["coordinate"], row["k"]) for row in seams] + [(hi, None)]
    answer = []
    for (begin, left), (end, right) in zip(ends, ends[1:]):
        forward = (not case["start_max"][b] if left is not None and right is not None
                   else True if left is not None else False if right is not None
                   else not case["start_max"][b])
        anchor, anchor_k, terminal = (begin, left, end) if forward else (end, right, begin)
        terminal_k = right if forward else left
        direction = 1 if forward else -1
        length = end-begin
        count = max(1, (length+maximum-1)//maximum)
        if count > 65:
            raise ValueError("U4_MARK_CAPACITY")
        for j in range(1, count):
            distance = maximum*j
            if j == count-1:
                c = anchor+direction*distance
                if terminal_k is not None:
                    occupied = (terminal-w//2, terminal+w-w//2)
                else:
                    occupied = (terminal-w, terminal) if forward else (terminal, terminal+w)
                if c+w-w//2 > occupied[0] and c-w//2 < occupied[1]:
                    remainder = length-maximum*(count-1)
                    distance = maximum*(count-2)+(maximum+remainder+1)//2
            at = anchor+direction*distance
            answer.append(dict(coordinate=at, anchor=anchor, delta=at-anchor,
                               k=anchor_k, band=band, anchored=anchor_k is not None))
    return answer


def construct(case):
    """完整建構；不以建構成功冒充每條板邊已承接。"""
    case = validate(case)
    bounds, panels, g, w = case["bounds"], case["panel"], case["gap"], case["width"]
    b, a = case["length_axis"], 1-case["length_axis"]
    origin = [bounds[i+2]-panels[i] if case["start_max"][i] else bounds[i] for i in (0, 1)]
    result = dict(schema="r03-stagger-result/1", origin=origin, members=[], panels=[],
                  bands=[], marks=[], diagnostics=[], status="candidate", scope="research_only",
                  product_authorized=False, native_world_validation="not_run",
                  structural_validation="outside_scope")
    try:
        a_seams = _seams(bounds[a], bounds[a+2], origin[a], panels[a], g, 0, case["limits"]["seams_per_axis"])
        a_bodies = _bodies(bounds[a], bounds[a+2], origin[a], panels[a], g, 0)
        all_marks = {}
        for p, p0, p1 in a_bodies:
            shift = case["delta"] if p & 1 else 0
            short = _seams(bounds[b], bounds[b+2], origin[b], panels[b], g, shift,
                           case["limits"]["seams_per_axis"])
            cuts = [origin[a]+(p-1)*(panels[a]+g)+panels[a]+g//2,
                    origin[a]+p*(panels[a]+g)+panels[a]+g//2]
            marks = _marks(case, short, p)
            for mark in marks:
                all_marks.setdefault(mark["coordinate"], mark)
            result["bands"].append(dict(band=p, span=cuts, body=[p0, p1], seams=short, marks=marks))
            for k, q0, q1 in _bodies(bounds[b], bounds[b+2], origin[b], panels[b], g, shift):
                rect = [p0, q0, p1, q1] if a == 0 else [q0, p0, q1, p1]
                ij = [p, k] if a == 0 else [k, p]
                result["panels"].append(dict(board=ij, band=p, rect=rect))
        result["marks"] = [all_marks[c] for c in sorted(all_marks)]
        def add(kind, axis, rect, center, source=None):
            result["members"].append(dict(kind=kind, axis=axis, rect=rect, center=center,
                                          source=source, length=rect[axis+2]-rect[axis]))
        def rect(a0, b0, a1, b1):
            return [a0, b0, a1, b1] if a == 0 else [b0, a0, b1, a1]
        A0, A1, B0, B1 = bounds[a], bounds[a+2], bounds[b], bounds[b+2]
        add(0, a, rect(A0, B0, A1, B0+w), B0)
        add(0, a, rect(A0, B1-w, A1, B1), B1)
        for seam in a_seams:
            c = seam["coordinate"]
            add(1, b, rect(c-w//2, B0+w, c+w-w//2, B1-w), c,
                dict(k=seam["k"], axis=a, band=None))
        add(2, b, rect(A0, B0+w, A0+w, B1-w), A0)
        add(2, b, rect(A1-w, B0+w, A1, B1-w), A1)
        for band in result["bands"]:
            p = band["band"]
            left = max(A0+w, band["span"][0]+w-w//2)
            right = min(A1-w, band["span"][1]-w//2)
            if right-left < w:
                continue
            seam_at = {s["coordinate"]: s for s in band["seams"]}
            for mark in result["marks"]:
                c = mark["coordinate"]
                if c not in seam_at:
                    add(3, a, rect(left, c-w//2, right, c+w-w//2), c, deepcopy(mark))
            for c, seam in seam_at.items():
                add(4, a, rect(left, c-w//2, right, c+w-w//2), c,
                    dict(k=seam["k"], axis=b, band=p))
        result["members"].sort(key=lambda m: (m["kind"], *m["rect"]))
        for i, member in enumerate(result["members"]):
            member["id"] = i
        short_coordinates = {s["coordinate"] for band in result["bands"] for s in band["seams"]}
        if len(short_coordinates) > case["limits"]["seams_per_axis"]:
            result["diagnostics"].append(dict(code="U4_SEAM_CAPACITY", count=len(short_coordinates),
                                               limit=case["limits"]["seams_per_axis"], scope="coordinate_union"))
        if len(result["members"]) > case["limits"]["members"]:
            result["diagnostics"].append(dict(code="U4_MEMBER_CAPACITY", count=len(result["members"])))
        if len(result["marks"]) > case["limits"]["guides"]:
            result["diagnostics"].append(dict(code="U4_GUIDE_CAPACITY", count=len(result["marks"])))
        if len(result["panels"]) > case["limits"]["panels"]:
            result["diagnostics"].append(dict(code="U4_PANEL_CAPACITY", count=len(result["panels"])))
    except ValueError as exc:
        result["diagnostics"].append(dict(code=str(exc)))
        result["status"] = "not_constructed"
    return result


_CHECKER = None


def evaluate(case):
    """供 #501 產品測試及 #497 統一入口使用的同一個接受入口。"""
    global _CHECKER
    if _CHECKER is None:
        path = Path(__file__).with_name("u4_stagger_checker.py")
        spec = importlib.util.spec_from_file_location("u4_stagger_independent_checker", path)
        _CHECKER = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_CHECKER)
    try:
        result = construct(case)
    except ValueError as exc:
        return dict(schema="r03-stagger-result/1", status="rejected", scope="research_only",
                    diagnostics=[dict(code=str(exc))], independent_failures=[],
                    independent_check_status="not_constructed", members=[], panels=[],
                    product_authorized=False)
    checked = result["status"] != "not_constructed"
    failures = _CHECKER.check(case, result) if checked else []
    result["independent_failures"] = failures
    result["independent_check_status"] = "checked" if checked else "not_constructed"
    result["status"] = "geometry_ok" if checked and not failures and not result["diagnostics"] else "rejected"
    return result


def geometry_rows(result):
    """逐支比較固定有序的實幾何；來源引用另由 checker 及原生測試驗。"""
    return [[m["kind"], m["axis"], *m["rect"], m["center"], m["length"]]
            for m in result["members"]]


def scan(out, case=None):
    """完整掃描正負一個週期的每個合法 1 mm 位移；不抽樣。"""
    case = example_case() if case is None else validate(case)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    period = case["panel"][case["stagger_axis"]] + case["gap"]
    expected = 2*(period-1)
    sources = [Path(__file__), Path(__file__).with_name("u4_stagger_checker.py")]
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    started, accepted, rejected, codes = time.monotonic(), 0, 0, {}
    with (out/"rows.jsonl").open("w", encoding="utf-8") as stream:
        for delta in range(-period+1, period):
            if not delta:
                continue
            if time.monotonic()-started > 1200:
                raise TimeoutError("U4_SCAN_1200_SECONDS")
            item = deepcopy(case)
            item["delta"] = delta
            result = evaluate(item)
            failures = result["diagnostics"] + result["independent_failures"]
            for code in {x["code"] for x in failures}:
                codes[code] = codes.get(code, 0)+1
            accepted += result["status"] == "geometry_ok"
            rejected += result["status"] != "geometry_ok"
            row = dict(delta=delta, status=result["status"], members=len(result["members"]),
                       guides=len(result.get("marks", [])), failures=failures,
                       result_sha256=hashlib.sha256(json.dumps(result, sort_keys=True, separators=(",", ":")).encode()).hexdigest())
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True)+"\n")
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    summary = dict(schema="u4-stagger-scan/1", case=case, expected=expected,
                   observed=accepted+rejected, accepted=accepted, rejected=rejected,
                   codes=codes, seconds=time.monotonic()-started,
                   source_sha256=before, complete=before == after and accepted+rejected == expected)
    (out/"summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan-out")
    parser.add_argument("--delta", type=int, default=916)
    args = parser.parse_args()
    if args.scan_out:
        summary = scan(args.scan_out)
        print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
        raise SystemExit(0 if summary["complete"] else 1)
    case = example_case()
    case["delta"] = args.delta
    print(json.dumps(evaluate(case), ensure_ascii=False, indent=2))
