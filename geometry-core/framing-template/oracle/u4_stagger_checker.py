"""U4 獨立檢查器：只讀明示輸入及候選實體，不載入建構器。

自行按 D43 枚舉 signed 板片及 band，逐邊量連續承接；同時驗 I5/I11、
真端面接觸、完整主支、FT04 必需記號與 C9 全室對齊。
候選自稱的 panels/bands/marks/source 不能授權自己。
"""
from __future__ import annotations

from itertools import combinations


def _inputs(case):
    required = {"schema", "bounds", "panel", "gap", "width", "depth", "maximum",
                "length_axis", "start_max", "stagger_axis", "delta", "threshold", "limits"}
    if not isinstance(case, dict) or set(case) != required or case["schema"] != "r03-stagger/1":
        raise ValueError("input fields")
    b = case["length_axis"]
    if type(b) is not int or b not in (0, 1) or type(case["stagger_axis"]) is not int or case["stagger_axis"] != b:
        raise ValueError("stagger axis must be secondary")
    bounds, panel, gap = case["bounds"], case["panel"], case["gap"]
    if (not isinstance(bounds, list) or len(bounds) != 4 or not isinstance(panel, list) or len(panel) != 2
            or any(type(v) is not int or abs(v) > 100_000_000 for v in bounds+panel)
            or any(bounds[i] >= bounds[i+2] for i in (0, 1)) or min(panel) <= 0):
        raise ValueError("integer rectangle and material")
    if (any(type(case[k]) is not int or not 0 < case[k] <= 100_000_000 for k in ("width", "depth", "maximum"))
            or type(gap) is not int or not 0 <= gap <= 100_000_000
            or type(case["delta"]) is not int or not abs(case["delta"]) <= 100_000_000
            or case["delta"] % (panel[b]+gap) == 0):
        raise ValueError("integer dimensions / noncoincident stagger")
    if (not isinstance(case["start_max"], list) or len(case["start_max"]) != 2
            or any(type(v) is not bool for v in case["start_max"])):
        raise ValueError("explicit corner")
    if any(abs(bounds[i+2]-panel[i] if case["start_max"][i] else bounds[i]) > 100_000_000
           for i in (0, 1)):
        raise ValueError("origin outside D1")
    x = case["threshold"]
    if not isinstance(x, dict) or set(x) != {"num", "den"} or any(type(v) is not int or not 0 < v <= 2**63-1 for v in x.values()):
        raise ValueError("positive exact threshold")
    maxima = {"members": 512, "guides": 16, "seams_per_axis": 64, "panels": 4225}
    if (not isinstance(case["limits"], dict) or set(case["limits"]) != set(maxima)
            or any(type(v) is not int or not 0 < v <= maxima[k] for k, v in case["limits"].items())):
        raise ValueError("finite capacity")
    return 1-b, b


def _derive(case, a, b):
    """由本體索引列板；接縫由兩個相鄰本體的真邊重建。"""
    lo, size, gap = case["bounds"], case["panel"], case["gap"]
    pitch = [size[0]+gap, size[1]+gap]
    origin = [lo[i+2]-size[i] if case["start_max"][i] else lo[i] for i in (0, 1)]
    def strips(axis, shift):
        start = (lo[axis]-origin[axis]-shift)//pitch[axis]-1
        finish = (lo[axis+2]-origin[axis]-shift)//pitch[axis]+1
        if finish-start > 68:
            raise ValueError("capacity before enumeration")
        out = []
        for index in range(start, finish+1):
            first = origin[axis]+index*pitch[axis]+shift
            last = first+size[axis]
            if first < lo[axis+2] and last > lo[axis]:
                out.append((index, max(first, lo[axis]), min(last, lo[axis+2]), first, last))
        return out
    cross = strips(a, 0)
    main_seams = []
    for first, second in zip(cross, cross[1:]):
        if first[0]+1 == second[0]:
            main_seams.append(dict(k=first[0], coordinate=first[4]+gap//2))
    boards, bands = [], []
    for row in cross:
        p = row[0]
        along = strips(b, case["delta"] if p % 2 else 0)
        short = []
        for first, second in zip(along, along[1:]):
            if first[0]+1 == second[0]:
                short.append(dict(k=first[0], coordinate=first[4]+gap//2))
        band_range = [row[3]-(gap-gap//2), row[4]+gap//2]
        bands.append(dict(band=p, span=band_range, body=[row[1], row[2]], seams=short))
        for column in along:
            ij = [p, column[0]] if a == 0 else [column[0], p]
            rect = [row[1], column[1], row[2], column[2]] if a == 0 else [column[1], row[1], column[2], row[2]]
            boards.append(dict(board=ij, band=p, rect=rect))
    return origin, main_seams, bands, boards


def _required_marks(case, band):
    """用距離步進重驗 FT04；不呼叫任何建構器或候選資料。"""
    b, w, step = case["length_axis"], case["width"], case["maximum"]
    events = [(case["bounds"][b], None)]
    events += [(s["coordinate"], s["k"]) for s in band["seams"]]
    events += [(case["bounds"][b+2], None)]
    rows = []
    for index in range(len(events)-1):
        left, right = events[index], events[index+1]
        if left[1] is None and right[1] is not None:
            anchor, stop, sign = right, left, -1
        elif right[1] is None and left[1] is not None:
            anchor, stop, sign = left, right, 1
        elif case["start_max"][b]:
            anchor, stop, sign = right, left, -1
        else:
            anchor, stop, sign = left, right, 1
        length = abs(stop[0]-anchor[0])
        distance, positions = step, []
        while distance < length:
            if len(positions) >= 64:
                raise ValueError("mark capacity before enumeration")
            positions.append(distance)
            distance += step
        if positions:
            center = anchor[0]+sign*positions[-1]
            if stop[1] is not None:
                obstacle = [stop[0]-w//2, stop[0]+(w+1)//2]
            elif sign == 1:
                obstacle = [stop[0]-w, stop[0]]
            else:
                obstacle = [stop[0], stop[0]+w]
            if max(center-w//2, obstacle[0]) < min(center+(w+1)//2, obstacle[1]):
                previous = positions[-2] if len(positions) > 1 else 0
                positions[-1] = previous+(length-previous+1)//2
        for distance in positions:
            coordinate = anchor[0]+sign*distance
            rows.append(dict(coordinate=coordinate, anchor=anchor[0], delta=coordinate-anchor[0],
                             k=anchor[1], band=band["band"], anchored=anchor[1] is not None))
    return rows


def _intersect(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def _exact_data(left, right):
    """輸出證據也必須同型別；True/1、1.0/1 不算同一精確來源。"""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return set(left) == set(right) and all(_exact_data(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_exact_data(x, y) for x, y in zip(left, right))
    return left == right


def _depth(rect, axis, sign, tangent2, members):
    """從板邊向內走木料聯集，遇第一個真空隙便停止；不把離島加總。"""
    along = 1-axis
    at = rect[axis] if sign == -1 else rect[axis+2]
    cap = rect[axis+2]-rect[axis]
    intervals = []
    for member in members:
        r = member["rect"]
        if not 2*r[along] < tangent2 < 2*r[along+2]:
            continue
        low, high = (r[axis]-at, r[axis+2]-at) if sign == -1 else (at-r[axis+2], at-r[axis])
        low, high = max(0, low), min(cap, high)
        if low < high:
            intervals.append((low, high))
    covered = 0
    for low, high in sorted(intervals):
        if low > covered:
            break
        covered = max(covered, high)
    return covered


def check(case, result):
    """回傳完整具名違規；錯誤輸出、checker例外均不能冒充檢查通過。"""
    failures = []
    def fail(code, **details):
        failures.append(dict(code=code, **details))
    try:
        a, b = _inputs(case)
        origin, mains, bands, panels = _derive(case, a, b)
        members = result["members"]
        if not isinstance(members, list):
            raise ValueError("members array")
        for member in members:
            if (not isinstance(member, dict) or not {"id", "kind", "axis", "rect", "center", "length", "source"} <= set(member)
                    or any(type(member[k]) is not int for k in ("id", "kind", "axis", "center", "length"))
                    or member["id"] < 0 or member["kind"] not in range(5) or member["axis"] not in (0, 1)
                    or not isinstance(member["rect"], list) or len(member["rect"]) != 4
                    or any(type(x) is not int for x in member["rect"])
                    or any(member["rect"][i] >= member["rect"][i+2] for i in (0, 1))):
                raise ValueError("exact member schema")
        if len({m["id"] for m in members}) != len(members):
            fail("U4_MEMBER_DUPLICATE_ID")
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError) as exc:
        return [dict(code="U4_CHECK_SCHEMA", detail=str(exc))]
    bounds, w, gap = case["bounds"], case["width"], case["gap"]
    expected_marks = {}
    try:
        for band in bands:
            band["marks"] = _required_marks(case, band)
            for row in band["marks"]:
                expected_marks.setdefault(row["coordinate"], row)
    except ValueError as exc:
        return [dict(code="U4_CHECK_CAPACITY", detail=str(exc))]
    if not _exact_data(result.get("origin"), origin):
        fail("U4_ORIGIN", expected=origin, got=result.get("origin"))
    if not _exact_data(result.get("panels"), panels):
        fail("U4_PANEL_INVENTORY", expected=panels, got=result.get("panels"))
    if not _exact_data(result.get("bands"), bands):
        fail("U4_BAND_REPORT")
    if not _exact_data(result.get("marks"), [expected_marks[k] for k in sorted(expected_marks)]):
        fail("U4_MARK_REPORT")
    for key, count in (("members", len(members)), ("guides", len(expected_marks)), ("panels", len(panels))):
        if count > case["limits"][key]:
            fail("U4_"+key.upper()+"_CAPACITY", count=count, limit=case["limits"][key])
    short_union = set()
    for band in bands:
        short_union.update(seam["coordinate"] for seam in band["seams"])
    if max(len(mains), len(short_union)) > case["limits"]["seams_per_axis"]:
        fail("U4_SEAM_CAPACITY", main_count=len(mains), short_union_count=len(short_union),
             limit=case["limits"]["seams_per_axis"])
    by_band = {row["band"]: row for row in bands}
    main_at = {row["coordinate"]: row for row in mains}
    A0, A1, B0, B1 = bounds[a], bounds[a+2], bounds[b], bounds[b+2]
    for member in members:
        r, kind, axis, c = member["rect"], member["kind"], member["axis"], member["center"]
        if any(r[i] < bounds[i] or r[i+2] > bounds[i+2] for i in (0, 1)):
            fail("U4_I5_FOOTPRINT", member=member["id"], rect=r)
        if member["length"] != r[axis+2]-r[axis] or r[3-axis]-r[1-axis] != w:
            fail("U4_MEMBER_DIMENSIONS", member=member["id"])
        if axis != (a if kind in (0, 3, 4) else b):
            fail("U4_I21_AXIS", member=member["id"])
        if kind == 0:
            legal = member["source"] is None and r[a] == A0 and r[a+2] == A1 and (r[b], r[b+2], c) in ((B0, B0+w, B0), (B1-w, B1, B1))
        elif kind == 2:
            legal = member["source"] is None and r[b] == B0+w and r[b+2] == B1-w and (r[a], r[a+2], c) in ((A0, A0+w, A0), (A1-w, A1, A1))
        elif kind == 1:
            seam = main_at.get(c)
            legal = (seam is not None and r[a] == c-w//2 and r[a+2] == c+(w+1)//2
                     and r[b] == B0+w and r[b+2] == B1-w
                     and _exact_data(member["source"], dict(k=seam["k"], axis=a, band=None)))
        else:
            legal = r[b] == c-w//2 and r[b+2] == c+(w+1)//2
            if kind == 3:
                legal = legal and c in expected_marks and _exact_data(member["source"], expected_marks.get(c))
            else:
                source = member["source"]
                source_band = source.get("band") if isinstance(source, dict) else None
                band = by_band.get(source_band) if type(source_band) is int else None
                legal = (legal and band is not None
                         and any(_exact_data(source, dict(k=s["k"], axis=b, band=band["band"]))
                                 and s["coordinate"] == c for s in band["seams"])
                         and band["span"][0] <= r[a] < r[a+2] <= band["span"][1])
        if not legal:
            fail("U4_MEMBER_SOURCE_OR_WHOLE_SPAN", member=member["id"], kind=kind, source=member["source"])
        if kind in (1, 3, 4):
            for end in (0, 1):
                coordinate = r[axis+2*end]
                supporters = [q for q in members if q["id"] != member["id"]
                              and q["rect"][axis+(2 if end == 0 else 0)] == coordinate
                              and q["rect"][1-axis] <= r[1-axis]
                              and q["rect"][3-axis] >= r[3-axis]
                              and (q["kind"] == 0 if kind == 1 else q["kind"] in (1, 2))]
                if not supporters:
                    fail("U4_TRUE_END_SUPPORT", member=member["id"], end=end, coordinate=coordinate)
    for left, right in combinations(members, 2):
        if _intersect(left["rect"], right["rect"]):
            fail("U4_I11_COLLISION", members=[left["id"], right["id"]],
                 centers=[left["center"], right["center"]], sources=[left["source"], right["source"]])
    for band in bands:
        left = max(A0+w, band["span"][0]+(w+1)//2)
        right = min(A1-w, band["span"][1]-w//2)
        if right-left < w:
            continue
        present = {m["center"] for m in members if m["kind"] in (3, 4)
                   and m["rect"][a] == left and m["rect"][a+2] == right}
        for c in sorted(expected_marks):
            if c not in present:
                fail("U4_C9_COMMON_MARK_MISSING", band=band["band"], coordinate=c, range=[left, right])
        for seam in band["seams"]:
            if seam["coordinate"] not in present:
                fail("U4_BOARD_SEAM_MEMBER_MISSING", band=band["band"], **seam, range=[left, right])
        support = [(B0, B0+w), (B1-w, B1)]
        support += [(m["rect"][b], m["rect"][b+2]) for m in members if m["kind"] in (3, 4)
                    and m["rect"][a] <= left and m["rect"][a+2] >= right]
        end = B0
        for low, high in sorted(support):
            if low-end > case["maximum"]-w:
                fail("U4_SECONDARY_SPACING", band=band["band"], range=[end, low], limit=case["maximum"]-w)
            end = max(end, high)
    # Every actual board edge is rebuilt from inputs. No reported seam or
    # support list authorizes bearing, and no short-bridge exception hides R43.
    for panel in panels:
        r = panel["rect"]
        for axis, sign in ((0, -1), (0, 1), (1, -1), (1, 1)):
            along = 1-axis
            cuts = {r[along], r[along+2]}
            for member in members:
                for value in (member["rect"][along], member["rect"][along+2]):
                    if r[along] < value < r[along+2]:
                        cuts.add(value)
            coordinates = sorted(cuts)
            bad = []
            for low, high in zip(coordinates, coordinates[1:]):
                depth = _depth(r, axis, sign, low+high, members)
                if depth*case["threshold"]["den"] < case["threshold"]["num"]:
                    if bad and bad[-1][1] == low and bad[-1][2] == depth:
                        bad[-1][1] = high
                    else:
                        bad.append([low, high, depth])
            for low, high, depth in bad:
                fail("U4_PANEL_EDGE_SUPPORT", scope="policy_A_all_edges_no_R43_exemption",
                     board=panel["board"], band=panel["band"], axis="uv"[axis], side=sign,
                     coordinate=r[axis] if sign == -1 else r[axis+2], range=[low, high],
                     actual_depth=depth, required=case["threshold"])
    return failures
