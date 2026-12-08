#!/usr/bin/env python3
"""Independent, exact arithmetic for the sourced F1 fixture.

No product/core/oracle imports, subprocesses, network requests or golden reads.
Default exit 2 means the requested complete F1 acceptance remains blocked.
The policy construction and its R43 bearing failures are reported separately.
"""
from __future__ import annotations

import argparse
from collections import Counter, deque
import json
from pathlib import Path

LIMIT = 100_000_000


def integer(value, name, minimum=-LIMIT):
    if type(value) is not int or not minimum <= value <= LIMIT:
        raise ValueError(f"{name}: integer in [{minimum}, {LIMIT}] required")
    return value


def polygon_area(ring):
    """Shoelace; all fixtures here are integer orthogonal polygons."""
    if len(ring) < 4:
        raise ValueError("orthogonal ring must have at least four vertices")
    for index, (x, y) in enumerate(ring):
        integer(x, "x")
        integer(y, "y")
        nx, ny = ring[(index + 1) % len(ring)]
        if (x == nx) == (y == ny):
            raise ValueError("zero-length or non-orthogonal edge")
    twice = abs(sum(x * ring[(i + 1) % len(ring)][1] -
                    y * ring[(i + 1) % len(ring)][0]
                    for i, (x, y) in enumerate(ring)))
    if twice % 2:
        raise ValueError("non-integral orthogonal area")
    return twice // 2


def inside_doubled(ring, x2, y2):
    """Integer ray casting at twice the midpoint; no epsilon or float."""
    count = 0
    for i, (x, y) in enumerate(ring):
        nx, ny = ring[(i + 1) % len(ring)]
        if x == nx and min(y, ny) * 2 < y2 < max(y, ny) * 2 and x * 2 > x2:
            count += 1
    return count % 2 == 1


def region_cells(outer, holes, rect, exclusions=()):
    """Exact cells from all input x/y boundaries, retained by midpoint parity.

    Each open cell is wholly inside or wholly outside an orthogonal region.
    A nonzero shared cell edge means interior connectivity; corners do not.
    """
    x0, y0, x1, y1 = rect
    rings = [outer, *holes]
    xs = sorted({x0, x1, *(x for r in rings for x, _ in r if x0 < x < x1),
                 *(x for r in exclusions for x in (r[0], r[2]) if x0 < x < x1)})
    ys = sorted({y0, y1, *(y for r in rings for _, y in r if y0 < y < y1),
                 *(y for r in exclusions for y in (r[1], r[3]) if y0 < y < y1)})
    cells = set()
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x2, y2 = xs[i] + xs[i + 1], ys[j] + ys[j + 1]
            if (inside_doubled(outer, x2, y2)
                    and not any(inside_doubled(h, x2, y2) for h in holes)
                    and not any(2*a < x2 < 2*c and 2*b < y2 < 2*d
                                for a, b, c, d in exclusions)):
                cells.add((i, j))
    return xs, ys, cells


def components(xs, ys, cells):
    remaining = set(cells)
    result = []
    while remaining:
        seed = min(remaining)
        todo = deque([seed])
        remaining.remove(seed)
        group = []
        while todo:
            i, j = todo.popleft()
            group.append((i, j))
            for neighbor in ((i-1, j), (i+1, j), (i, j-1), (i, j+1)):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    todo.append(neighbor)
        area = sum((xs[i+1]-xs[i]) * (ys[j+1]-ys[j]) for i, j in group)
        bounds = [min(xs[i] for i, _ in group), min(ys[j] for _, j in group),
                  max(xs[i+1] for i, _ in group), max(ys[j+1] for _, j in group)]
        result.append({"areaMm2": area, "boundsMm": bounds,
                       "isRectangle": area == (bounds[2]-bounds[0]) * (bounds[3]-bounds[1])})
    return sorted(result, key=lambda row: (row["boundsMm"][0], row["boundsMm"][1]))


def panel_layout(outer, holes, *, pu, pv, gap, origin, exclusions=()):
    integer(pu, "P_u", 1)
    integer(pv, "P_v", 1)
    integer(gap, "gap", 0)
    for ring in [outer, *holes]:
        polygon_area(ring)
    lo_x, hi_x = min(p[0] for p in outer), max(p[0] for p in outer)
    lo_y, hi_y = min(p[1] for p in outer), max(p[1] for p in outer)
    au, av = origin
    integer(au, "origin u")
    integer(av, "origin v")
    tu, tv = pu + gap, pv + gap
    rows = []
    for i in range((lo_x-au)//tu - 1, (hi_x-au)//tu + 2):
        for j in range((lo_y-av)//tv - 1, (hi_y-av)//tv + 2):
            source = [au+i*tu, av+j*tv, au+i*tu+pu, av+j*tv+pv]
            if source[2] <= lo_x or source[0] >= hi_x or source[3] <= lo_y or source[1] >= hi_y:
                continue
            xs, ys, cells = region_cells(outer, holes, source, exclusions)
            parts = components(xs, ys, cells)
            if not parts:
                continue
            area = sum(p["areaMm2"] for p in parts)
            rows.append({"sourceIndex": [i, j], "sourceRectMm": source,
                         "kind": "whole" if area == pu*pv else "cut",
                         "areaMm2": area, "fragmentCount": len(parts), "fragments": parts})
    xs, ys, cells = region_cells(outer, holes, [lo_x, lo_y, hi_x, hi_y], exclusions)
    region_area = sum((xs[i+1]-xs[i]) * (ys[j+1]-ys[j]) for i, j in cells)
    body_area = sum(row["areaMm2"] for row in rows)
    return {"sourcePanelCount": len(rows),
            "fragmentCount": sum(row["fragmentCount"] for row in rows),
            "wholeCount": sum(row["kind"] == "whole" for row in rows),
            "cutCount": sum(row["kind"] == "cut" for row in rows),
            "effectiveRegionAreaMm2": region_area,
            "panelBodyAreaMm2": body_area, "gapAreaMm2": region_area-body_area,
            "panels": rows,
            "purchaseSheetCount": None,
            "purchaseReason": "R42 defines source panels and fragments, not offcut nesting or sheet procurement."}


def layer_intersection(beam_z, finish_height, panel_thickness, timber_height):
    bottom, top = beam_z
    panel = [finish_height, finish_height + panel_thickness]
    timber = [panel[1], panel[1] + timber_height]
    def overlap(interval):
        return max(bottom, interval[0]) < min(top, interval[1])
    return {"beamZMm": beam_z, "panelLayerZMm": panel, "timberLayerZMm": timber,
            "panelIntersects": overlap(panel), "timberIntersects": overlap(timber),
            "highestFinishPassingBelowMm": bottom-panel_thickness-timber_height,
            "finishHeightChanged": False}


def rect_area(rect):
    return (rect[2]-rect[0]) * (rect[3]-rect[1])


def region_area_in_rect(outer, holes, rect):
    xs, ys, cells = region_cells(outer, holes, rect)
    return sum((xs[i+1]-xs[i]) * (ys[j+1]-ys[j]) for i, j in cells)


def merge_intervals(intervals):
    result = []
    for a, b in sorted(intervals):
        if a >= b:
            continue
        if result and a <= result[-1][1]:
            result[-1][1] = max(result[-1][1], b)
        else:
            result.append([a, b])
    return result


def periodic_seams(lo, hi, p, gap, origin):
    return [(k, origin+k*(p+gap)+p+gap//2)
            for k in range((lo-origin)//(p+gap)-1, (hi-origin)//(p+gap)+1)
            if lo < origin+k*(p+gap)+p+gap//2 < hi]


def jig_marks(start, end, seams, step, width):
    """Policy A FT04: restart at seams, fixed jig, resolve last wall collision."""
    cuts = [start, *seams, end]
    bands = []
    for index, (a, b) in enumerate(zip(cuts, cuts[1:])):
        backwards = index == 0 and bool(seams)
        anchor, sign = (b, -1) if backwards else (a, 1)
        far = a if backwards else b
        marks = [anchor+sign*d for d in range(step, b-a, step)]
        before = list(marks)
        if marks:
            last = marks[-1]
            half_neg, half_pos = width//2, width-width//2
            if backwards:
                touches = last-half_neg < far+width
            elif index == len(cuts)-2:
                touches = last+half_pos > far-width
            else:
                touches = b-last < width
            if touches:
                previous = marks[-2] if len(marks) > 1 else anchor
                marks[-1] = previous+sign*((abs(far-previous)+1)//2)
        bands.append({"rangeMm": [a, b], "anchorMm": anchor, "direction": sign,
                      "naiveMarksMm": sorted(before), "marksMm": sorted(marks)})
    return bands


def f1_policy_members(scenario):
    """An explicit interval construction for this pinned F1 input, not a general solver.

    All lengths are differences between independently constructed stop faces.
    No expected timber output, golden file, product object or product ID is read.
    Other shapes/settings must not silently inherit this fixture's construction.
    """
    g, p = scenario["geometry"], scenario["layout"]
    signature = (g["outer"], g["holes"], p["lengthAlong"], p["originMm"],
                 p["widthMm"], p["lengthMm"], p["gapMm"], p["timberSectionMm"],
                 p["jigStepMm"], p["bearingThresholdMm"], p["minimumPieceLengthMm"])
    required = ([[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]],
                [[[2300,1300],[2700,1300],[2700,1700],[2300,1700]]],
                "v", [0,0], 915, 1830, 2, [27,33], 367, 8, 27)
    if signature != required:
        raise ValueError("F1 framing scope mismatch: this explicit construction handles only the pinned sourced F1 and declared layout; do not extrapolate")
    layer = layer_intersection(g["beam"]["z"], g["fixtureFinishHeightMm"],
                               p["thicknessMm"], p["timberSectionMm"][1])
    if layer["timberIntersects"]:
        raise ValueError("F1 construction is below B1; a beam-intersecting construction is not derived here")
    outer, holes = g["outer"], g["holes"]
    x0, y0 = outer[0]
    xmax, notch_y = outer[2]
    notch_x, ymax = outer[4]
    hx0, hy0 = holes[0][0]
    hx1, hy1 = holes[0][2]
    w, h = p["timberSectionMm"]
    neg, pos = w//2, w-w//2
    long_seams = periodic_seams(x0, xmax, p["widthMm"], p["gapMm"], p["originMm"][0])
    end_seams = periodic_seams(y0, ymax, p["lengthMm"], p["gapMm"], p["originMm"][1])
    extension_x = max(c+pos for _, c in long_seams if c+pos <= notch_x)
    members = []
    def add(key, rect, axis, role, priority, source, **extra):
        length = rect[2]-rect[0] if axis == "u" else rect[3]-rect[1]
        members.append(dict(key=key, rectMm=rect, axis=axis, role=role,
                            priority=priority, sectionMm=[w,h], lengthMm=length,
                            source=source, **extra))
    add("boundary-top", [x0,y0,xmax,y0+w], "u", "boundary", 1, "outer top edge")
    add("boundary-bottom", [x0,ymax-w,notch_x,ymax], "u", "boundary", 1, "outer bottom edge")
    add("boundary-concave", [extension_x,notch_y-w,xmax,notch_y], "u", "boundary", 1,
        "concave edge extended to nearest full primary side (R19(e)/I22)",
        fixedRangeMm=[notch_x,xmax], extensionRangeMm=[extension_x,notch_x])
    add("outer-left", [x0,y0+w,x0+w,ymax-w], "v", "primary", 2, "outer edge parallel to primary axis")
    add("outer-right", [xmax-w,y0+w,xmax,notch_y-w], "v", "primary", 2, "outer edge parallel to primary axis")
    add("outer-inner", [notch_x-w,notch_y,notch_x,ymax-w], "v", "custom", 3,
        "start touches boundary extension: effective stop priority 2 (I22)")
    for k, c in long_seams:
        end = ymax-w if c+pos <= notch_x else notch_y-w
        add(f"main-{k}", [c-neg,y0+w,c+pos,end], "v", "primary", 2,
            "D43 long seam; continuous to exterior boundary side", seamIndex=k, centerMm=c)
    add("column-left", [hx0-w,y0+w,hx0,ymax-w], "v", "primary", 2,
        "column-parallel strip extended continuously to exterior boundary sides")
    add("column-right", [hx1,y0+w,hx1+w,ymax-w], "v", "primary", 2,
        "column-parallel strip extended continuously to exterior boundary sides")
    add("column-top", [hx0,hy0-w,hx1,hy0], "u", "secondary", 3,
        "perpendicular column edge between column-parallel timber side faces")
    add("column-bottom", [hx0,hy1,hx1,hy1+w], "u", "secondary", 3,
        "perpendicular column edge between column-parallel timber side faces")
    bands = jig_marks(y0, ymax, [c for _, c in end_seams], p["jigStepMm"], w)
    marks = sorted(c for band in bands for c in band["marksMm"])
    rows = sorted(set(marks+[c for _, c in end_seams]))
    verticals = sorted((m for m in members if m["axis"] == "v"), key=lambda m: m["rectMm"][0])
    omitted = []
    for center in rows:
        low, high = center-neg, center+pos
        stops = [m for m in verticals if m["rectMm"][1] <= low and high <= m["rectMm"][3]]
        for left, right in zip(stops, stops[1:]):
            rect = [left["rectMm"][2], low, right["rectMm"][0], high]
            length = rect[2]-rect[0]
            if length < p["minimumPieceLengthMm"]:
                omitted.append({"centerMm": center, "rectMm": rect, "lengthMm": length,
                                "reason": "R-nosliver: shorter than explicitly selected minimum"})
                continue
            if region_area_in_rect(outer, holes, rect) != rect_area(rect):
                omitted.append({"centerMm": center, "rectMm": rect, "lengthMm": length,
                                "reason": "inside sourced column hole"})
                continue
            priority = max(left["priority"], right["priority"])+1
            add(f"row-{center}-{rect[0]}-{rect[2]}", rect, "u",
                "secondary" if priority == 3 else "custom", priority,
                "board-end seam" if center in [c for _, c in end_seams] else "367 jig mark",
                centerMm=center, stopKeys=[left["key"],right["key"]])
    members.sort(key=lambda m: m["key"])
    for sequence, member in enumerate(members, 1):
        member["oracleId"] = sequence
    checks = verify_member_geometry(members, outer, holes, w)
    lengths = Counter(m["lengthMm"] for m in members)
    roles = Counter((m["role"], m["priority"]) for m in members)
    total = sum(m["lengthMm"] for m in members)
    return {"status": "POLICY_CONSTRUCTION_WITH_R43_FAILURES",
            "count": len(members), "lengthsMm": [m["lengthMm"] for m in members],
            "totalLengthMm": total, "volumeMm3": total*w*h,
            "idNamespace": "independent-oracle-only; these are not App timber IDs",
            "lengthHistogram": [{"lengthMm": length, "count": count} for length, count in sorted(lengths.items())],
            "roleCounts": [{"role": role, "priority": priority, "count": count}
                           for (role, priority), count in sorted(roles.items())],
            "jigBands": bands, "rowCentersMm": rows,
            "longSeamCentersMm": [c for _, c in long_seams],
            "endSeamCentersMm": [c for _, c in end_seams],
            "omittedSegments": omitted, "members": members,
            "independentGeometryChecks": checks, "productCoreValidated": False,
            "materialIdentity": "source template timber; product material ID not asserted"}


def verify_member_geometry(members, outer, holes, width):
    """Independent containment, overlap, unique full endpoints and priority checks."""
    errors = []
    for member in members:
        rect = member["rectMm"]
        cross_width = rect[3]-rect[1] if member["axis"] == "u" else rect[2]-rect[0]
        if cross_width != width or member["lengthMm"] <= 0:
            errors.append(["SECTION", member["key"]])
        if region_area_in_rect(outer, holes, rect) != rect_area(rect):
            errors.append(["OUTSIDE_OR_HOLE", member["key"]])
    for index, left in enumerate(members):
        a,b,c,d = left["rectMm"]
        for right in members[index+1:]:
            e,f,g,h = right["rectMm"]
            if max(a,e) < min(c,g) and max(b,f) < min(d,h):
                errors.append(["OVERLAP", left["key"], right["key"]])
    for member in members:
        axis = 0 if member["axis"] == "u" else 1
        cross = 1-axis
        rect = member["rectMm"]
        endpoints = []
        for end in (0,1):
            coordinate = rect[axis+2*end]
            cross_lo, cross_hi = rect[cross], rect[cross+2]
            candidates = []
            for stop in members:
                if stop is member or stop["axis"] == member["axis"]:
                    continue
                sr = stop["rectMm"]
                if (sr[axis+2*(1-end)] == coordinate and
                        sr[cross] <= cross_lo and cross_hi <= sr[cross+2]):
                    priority = stop["priority"]
                    extension = stop.get("extensionRangeMm")
                    if extension and extension[0] <= cross_lo and cross_hi <= extension[1]:
                        priority = 2
                    candidates.append({"kind": "timber", "key": stop["key"], "priority": priority})
            if not candidates:
                for ri, ring in enumerate([outer, *holes]):
                    for i, p in enumerate(ring):
                        q = ring[(i+1) % len(ring)]
                        if (p[axis] == q[axis] == coordinate and
                                min(p[cross],q[cross]) <= cross_lo and cross_hi <= max(p[cross],q[cross])):
                            candidates.append({"kind": "outer" if ri == 0 else "hole",
                                               "key": f"ring-{ri}-edge-{i}", "priority": 0})
            if len(candidates) != 1:
                errors.append(["NON_UNIQUE_OR_MISSING_ENDPOINT", member["key"], end, candidates])
            else:
                stop = candidates[0]
                boundary_extension = member["role"] == "boundary" and member.get("extensionRangeMm") and end == 0
                if stop["priority"] >= member["priority"] and not boundary_extension:
                    errors.append(["PRIORITY", member["key"], end, stop])
                if stop["kind"] == "outer" and member["role"] != "boundary":
                    errors.append(["NON_BOUNDARY_EXTERIOR_ENDPOINT", member["key"], end])
                endpoints.append(dict(end="start" if end == 0 else "end", coordinateMm=coordinate, stop=stop))
        member["endpoints"] = endpoints
    return {"status": "PASS" if not errors else "FAIL", "errors": errors,
            "memberCount": len(members), "pairwiseOverlapComparisons": len(members)*(len(members)-1)//2,
            "scope": "Independent interval checks only; not a native D7/DAG acceptance claim"}


def cross_section_region(outer, holes, axis, at2, lo, hi):
    """Region intervals along axis, at an exact doubled midpoint on the other axis."""
    cuts = sorted({lo,hi,*(p[axis] for ring in [outer,*holes] for p in ring if lo < p[axis] < hi)})
    intervals = []
    for a,b in zip(cuts,cuts[1:]):
        point = (a+b,at2) if axis == 0 else (at2,a+b)
        if inside_doubled(outer,*point) and not any(inside_doubled(h,*point) for h in holes):
            intervals.append([a,b])
    return merge_intervals(intervals)


def bearing_diagnostics(scenario, members):
    """R43 independently: split at every panel/region/footprint boundary, then merge.

    Runs on this explicit C=2361 construction; it never treats a short unsupported
    interval as a point or assumes that 'panel bridges it' changes R43.
    """
    g,p = scenario["geometry"], scenario["layout"]
    outer,holes = g["outer"],g["holes"]
    dimensions = [p["widthMm"],p["lengthMm"]]
    gap, threshold = p["gapMm"],p["bearingThresholdMm"]
    results = []
    for axis in (0,1):
        along = 1-axis
        cross_lo,cross_hi = min(v[axis] for v in outer),max(v[axis] for v in outer)
        along_lo,along_hi = min(v[along] for v in outer),max(v[along] for v in outer)
        period_along = dimensions[along]+gap
        origin_cross,origin_along = p["originMm"][axis],p["originMm"][along]
        along_panel_edges = [origin_along+k*period_along+edge
                             for k in range((along_lo-origin_along)//period_along-1,
                                            (along_hi-origin_along)//period_along+2)
                             for edge in (0,dimensions[along])]
        cuts = sorted({along_lo,along_hi,
                       *(v[along] for ring in [outer,*holes] for v in ring),
                       *(m["rectMm"][along+offset] for m in members for offset in (0,2)),
                       *(c for c in along_panel_edges if along_lo < c < along_hi)})
        for index,center in periodic_seams(cross_lo,cross_hi,dimensions[axis],gap,origin_cross):
            negative_edge,positive_edge = center-gap//2,center+(gap-gap//2)
            negative_start = origin_cross+index*(dimensions[axis]+gap)
            positive_end = positive_edge+dimensions[axis]
            segments = []
            for a,b in zip(cuts,cuts[1:]):
                at2 = a+b
                if not along_lo*2 < at2 < along_hi*2:
                    continue
                # Both adjacent panels must exist at this along-coordinate.
                remainder2 = (at2-2*origin_along) % (2*period_along)
                if remainder2 >= 2*dimensions[along]:
                    continue
                negative = [r for r in cross_section_region(outer,holes,axis,at2,negative_start,negative_edge)
                            if r[1] == negative_edge]
                positive = [r for r in cross_section_region(outer,holes,axis,at2,positive_edge,positive_end)
                            if r[0] == positive_edge]
                if not negative or not positive:
                    continue
                wood = merge_intervals([ [m["rectMm"][axis],m["rectMm"][axis+2]] for m in members
                                         if 2*m["rectMm"][along] < at2 < 2*m["rectMm"][along+2] ])
                dn = max([negative_edge-max(start,negative[0][0]) for start,end in wood
                          if start < negative_edge <= end] or [0])
                dp = max([min(end,positive[0][1])-positive_edge for start,end in wood
                          if start <= positive_edge < end] or [0])
                if segments and segments[-1]["rangeMm"][1] == a and segments[-1]["negativeMm"] == dn and segments[-1]["positiveMm"] == dp:
                    segments[-1]["rangeMm"][1] = b
                else:
                    segments.append({"rangeMm": [a,b], "negativeMm": dn,"positiveMm": dp,
                                     "supported": dn >= threshold and dp >= threshold})
            if segments:
                results.append({"axis": "u" if axis == 0 else "v", "sourceSeamIndex": index,
                                "centerMm": center, "segments": segments})
    insufficient = [dict(axis=seam["axis"],centerMm=seam["centerMm"],sourceSeamIndex=seam["sourceSeamIndex"],**segment)
                    for seam in results for segment in seam["segments"] if not segment["supported"]]
    return {"status": "INSUFFICIENT" if insufficient else "SUPPORTED", "thresholdMm": threshold,
            "insufficientSegmentCount": len(insufficient), "insufficientSegments": insufficient,
            "seams": results, "fullTemplateAcceptance": not insufficient,
            "legalTrialMayBeSaved": True,
            "interpretation": "R43 has no positive-length short-gap exception. Policy R-nosliver does not change R43. D44 still allows a legal red trial to be saved."}


def cut_plan(demands, *, stock_length, kerf, allowance, end_trim, min_keep, remnants):
    """One explicitly declared material/section group; R48/R49 from arithmetic.

    demands: [{id: integer typed timber id, lengthMm: independently derived L}].
    remnants: [{key: positive integer, lengthMm: R, startTrimMm: h, endTrimMm: t}].
    This function never reads App rows or manufactures F1 timber lengths.
    """
    values = {"stockLengthMm": stock_length, "kerfMm": kerf, "allowanceMm": allowance,
              "endTrimMm": end_trim, "minKeepMm": min_keep, "declaredRemnants": remnants}
    missing = [key for key, value in values.items() if value is None]
    if demands is None:
        missing.insert(0, "independentlyDerivedTimberDemands")
    if missing:
        return {"status": "INCOMPLETE", "diagnostics": [{"code": "MISSING_INPUT", "fields": missing}],
                "newStockCount": None, "boards": None}
    integer(stock_length, "stock_length", 1)
    integer(kerf, "kerf", 1)
    integer(allowance, "allowance", 0)
    integer(end_trim, "end_trim", 0)
    integer(min_keep, "min_keep", 1)
    if stock_length <= 2*end_trim:
        raise ValueError("stock_length must be greater than twice end_trim")
    unique = {}
    for demand in demands:
        timber_id, length = demand["id"], demand["lengthMm"]
        if type(timber_id) is not int or not 0 <= timber_id <= 0xffffffff:
            raise ValueError("typed timber id must be uint32")
        integer(length, "L", 1)
        integer(length + allowance, "C", 1)
        if timber_id in unique and unique[timber_id] != length:
            raise ValueError("same timber id has conflicting lengths")
        unique[timber_id] = length
    stocks, remnant_keys = [], set()
    for remnant in remnants:
        key = remnant["key"]
        if type(key) is not int or not 1 <= key <= 0xffffffff or key in remnant_keys:
            raise ValueError("remnant keys must be unique nonzero uint32")
        remnant_keys.add(key)
        length = integer(remnant["lengthMm"], "R", 1)
        h = integer(remnant["startTrimMm"], "h", 0)
        t = integer(remnant["endTrimMm"], "t", 0)
        if length-h-t < 1:
            raise ValueError("declared remnant has no usable length")
        stocks.append({"label": f"R{key}", "key": key, "lengthMm": length,
                       "h": h, "t": t, "isNew": False, "pieces": []})
    stocks.sort(key=lambda s: (s["lengthMm"]-s["h"]-s["t"], s["key"]))
    max_usable = max([stock_length-2*end_trim] + [s["lengthMm"]-s["h"]-s["t"] for s in stocks])
    over = [{"code": "OVER_LENGTH", "id": tid, "C": length+allowance, "M": max_usable}
            for tid, length in sorted(unique.items()) if length+allowance > max_usable]
    if over:
        return {"status": "INVALID", "diagnostics": over, "newStockCount": None, "boards": None}
    opened = 0
    for timber_id, length in sorted(unique.items(), key=lambda item: (-item[1], item[0])):
        c = length + allowance
        for stock in stocks:
            x = stock["pieces"][-1]["endMm"]+kerf if stock["pieces"] else stock["h"]
            if x+c <= stock["lengthMm"]-stock["t"]:
                break
        else:
            if c > stock_length-2*end_trim:
                return {"status": "INCOMPLETE", "diagnostics": [{"code": "REMNANT_EXHAUSTED", "id": timber_id}],
                        "newStockCount": None, "boards": None}
            opened += 1
            stock = {"label": f"S1-N{opened}", "lengthMm": stock_length,
                     "h": end_trim, "t": end_trim, "isNew": True, "pieces": []}
            stocks.append(stock)
            x = end_trim
        stock["pieces"].append({"id": timber_id, "lengthMm": length, "roughLengthMm": c,
                                "startMm": x, "endMm": x+c})
    used, unused = [], []
    for stock in stocks:
        if not stock["pieces"]:
            unused.append(stock["label"])
            continue
        y = stock["pieces"][-1]["endMm"]
        at_trim = y == stock["lengthMm"]-stock["t"]
        terminal = stock["t"] if at_trim else min(kerf, stock["lengthMm"]-y)
        remainder = stock["lengthMm"]-y-terminal
        usable = max(0, remainder-stock["t"])
        total_c = sum(piece["roughLengthMm"] for piece in stock["pieces"])
        internal = (len(stock["pieces"])-1)*kerf
        assert stock["lengthMm"] == stock["h"]+total_c+internal+terminal+remainder
        stock.update(terminalLossMm=terminal, remainingMm=remainder, usableRemainingMm=usable,
                     remainingKind="none" if remainder == 0 else "reusable" if usable >= min_keep else "waste",
                     sawLossMm=internal+(0 if at_trim else terminal),
                     trimLossMm=stock["h"]+(stock["t"] if at_trim else 0),
                     cutCount=int(stock["h"] > 0)+len(stock["pieces"])-1+(int(stock["t"] > 0) if at_trim else 1),
                     conservation=True)
        used.append(stock)
    return {"status": "COMPLETE", "label": "本次找到的方案", "optimalityClaim": False,
            "newStockCount": opened, "unusedRemnants": unused, "boards": used,
            "finishedPieceCount": len(unique), "finishedLengthMm": sum(unique.values())}


def evaluate(scenario):
    g, layout = scenario["geometry"], scenario["layout"]
    if layout["mode"] != "straight-periodic-no-seam-overrides":
        raise ValueError("this independent panel oracle only handles declared periodic straight layout")
    pu, pv = (layout["widthMm"], layout["lengthMm"]) if layout["lengthAlong"] == "v" else (layout["lengthMm"], layout["widthMm"])
    args = dict(pu=pu, pv=pv, gap=layout["gapMm"], origin=layout["originMm"])
    base = panel_layout(g["outer"], g["holes"], **args)
    area = polygon_area(g["outer"])-sum(polygon_area(hole) for hole in g["holes"])
    assert area == base["effectiveRegionAreaMm2"]
    beam = g["beam"]
    layers = layer_intersection(beam["z"], g["fixtureFinishHeightMm"], layout["thicknessMm"], layout["timberSectionMm"][1])
    selected_beam = panel_layout(g["outer"], g["holes"], exclusions=[beam["xy"]] if layers["panelIntersects"] else [], **args)
    counter_layers = layer_intersection(beam["z"], g["globalBaselineFinishHeightMm"], layout["thicknessMm"], layout["timberSectionMm"][1])
    counter_panels = panel_layout(g["outer"], g["holes"], exclusions=[beam["xy"]] if counter_layers["panelIntersects"] else [], **args)
    cut = scenario["cutting"]
    timbers = f1_policy_members(scenario)
    bearing = bearing_diagnostics(scenario, timbers["members"])
    demands = [{"id": member["oracleId"], "lengthMm": member["lengthMm"]} for member in timbers["members"]]
    cutting = cut_plan(demands,
                       stock_length=cut["stockLengthMm"], kerf=cut["kerfMm"], allowance=cut["allowanceMm"],
                       end_trim=cut["endTrimMm"], min_keep=cut["minKeepMm"], remnants=cut["declaredRemnants"])
    return {"schema": "f1-independent-oracle-result/1", "status": "BLOCKED",
            "realSiteVerified": scenario["realSiteVerified"], "units": "mm",
            "scope": "Sourced demo fixture, explicit straight layout and policy A timber construction. The complete acceptance is blocked; policy construction is not full template acceptance.",
            "geometry": {"grossAreaMm2": polygon_area(g["outer"]), "holeAreaMm2": sum(polygon_area(h) for h in g["holes"]),
                         "netAreaMm2": area, "netAreaM2": f"{area//1000000}.{area%1000000:06d}"},
            "fixtureWithoutSelectedBeam": base,
            "fixtureWithB1AtSourceHeight": selected_beam,
            "beamHeightWitness": layers,
            "counterexampleAt2500": {"layers": counter_layers, "panels": counter_panels},
            "timbers": timbers,
            "bearing": bearing,
            "billOfMaterials": {"timberSectionMm": layout["timberSectionMm"],
                                "timberPieceCount": timbers["count"],
                                "timberTotalLengthMm": timbers["totalLengthMm"],
                                "timberTotalVolumeMm3": timbers["volumeMm3"],
                                "timberRows": timbers["lengthHistogram"],
                                "panelSizeMm": [layout["widthMm"],layout["lengthMm"],layout["thicknessMm"]],
                                "panelSourceCount": selected_beam["sourcePanelCount"],
                                "panelFragmentCount": selected_beam["fragmentCount"],
                                "purchaseSheetCount": None,
                                "qualification": "Expected material list of the independently constructed policy candidate, which fails two R43 intervals; not a saved App BOM or approved construction plan."},
            "cutting": cutting,
            "missingForEndToEnd": [
                "Verified actual site geometry, openings, column/beam elevations and ceiling conditions",
                "Supported general App construction path for the L-shaped F1 with column hole and B1",
                "A fully supported layout under adopted rules: this 95-piece policy construction has two clear R43 failures and must not be assumed to be full template success; no axiom gap or change is implied",
                "Explicit stock length, saw kerf, allowance, end trimming, keep threshold and remnant inventory"
            ]}


def self_test(scenario):
    checks = []
    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
    square = [[0, 0], [10, 0], [10, 10], [0, 10]]
    one = panel_layout(square, [], pu=10, pv=10, gap=2, origin=[0, 0])
    check("one exact panel", one["sourcePanelCount"] == one["wholeCount"] == 1 and one["panelBodyAreaMm2"] == 100)
    # A 2 mm strip removes 20 mm² and separates the same source panel into two.
    split = panel_layout(square, [], pu=10, pv=10, gap=2, origin=[0, 0], exclusions=[[4, 0, 6, 10]])
    check("source panel and disconnected fragments differ", split["sourcePanelCount"] == 1 and split["fragmentCount"] == 2 and split["panelBodyAreaMm2"] == 80)
    hole = panel_layout(square, [[[4,4],[6,4],[6,6],[4,6]]], pu=10, pv=10, gap=2, origin=[0,0])
    check("interior hole remains one cut fragment", hole["fragmentCount"] == 1 and hole["cutCount"] == 1 and hole["panelBodyAreaMm2"] == 96)
    touch = layer_intersection([2400, 2800], 2361, 6, 33)
    check("open-interval layer contact is not intersection", not touch["panelIntersects"] and not touch["timberIntersects"])
    clash = layer_intersection([2400, 2800], 2500, 6, 33)
    check("fixture beam intersects both layers", clash["panelIntersects"] and clash["timberIntersects"] and clash["highestFinishPassingBelowMm"] == 2361)
    plan = cut_plan([{"id": 1, "lengthMm": 60}, {"id": 2, "lengthMm": 37}], stock_length=100, kerf=3, allowance=0, end_trim=0, min_keep=1, remnants=[])
    check("exact factory end needs no last cut", plan["newStockCount"] == 1 and plan["boards"][0]["cutCount"] == 1 and plan["boards"][0]["sawLossMm"] == 3 and plan["boards"][0]["remainingMm"] == 0)
    last = cut_plan([{"id": 1, "lengthMm": 99}], stock_length=100, kerf=3, allowance=0, end_trim=0, min_keep=1, remnants=[])
    check("last cut may consume less than nominal kerf", last["boards"][0]["terminalLossMm"] == 1 and last["boards"][0]["remainingMm"] == 0)
    exhausted = cut_plan([{"id":1,"lengthMm":90},{"id":2,"lengthMm":90}], stock_length=80, kerf=3, allowance=0, end_trim=0, min_keep=1,
                         remnants=[{"key":1,"lengthMm":100,"startTrimMm":0,"endTrimMm":0}])
    check("remnant exhaustion returns no partial plan", exhausted["status"] == "INCOMPLETE" and exhausted["boards"] is None and exhausted["diagnostics"][0]["code"] == "REMNANT_EXHAUSTED")
    missing = cut_plan(None, stock_length=None, kerf=None, allowance=None, end_trim=None, min_keep=None, remnants=None)
    check("missing declarations cannot become zero purchase", missing["status"] == "INCOMPLETE" and missing["newStockCount"] is None)
    unique = cut_plan([{"id":1,"lengthMm":60},{"id":1,"lengthMm":60}], stock_length=100, kerf=3, allowance=0, end_trim=0, min_keep=1, remnants=[])
    check("same typed demand id counted once", unique["finishedPieceCount"] == 1)
    check("all emitted stock rows conserve length", all(row["conservation"] for p in (plan, last, unique) for row in p["boards"]))
    # Separate agents obtained these hand witnesses before seeing this program.
    f1 = f1_policy_members(scenario)
    bearing = bearing_diagnostics(scenario, f1["members"])
    hand_histogram = {375:8,400:14,409:5,426:13,876:13,890:29,1773:1,
                      2236:1,2946:3,3200:1,4746:6,5000:1}
    check("F1 agrees with independent blind hand length histogram",
          {row["lengthMm"]: row["count"] for row in f1["lengthHistogram"]} == hand_histogram)
    check("F1 hand count, length and volume", (f1["count"],f1["totalLengthMm"],f1["volumeMm3"]) == (95,102904,91687464))
    check("F1 all footprints and both endpoints pass independent geometry checks",
          f1["independentGeometryChecks"]["status"] == "PASS")
    check("F1 last naive jig mark hits boundary and is redistributed",
          f1["jigBands"][-1]["naiveMarksMm"] == [4030,4397,4764] and
          f1["jigBands"][-1]["marksMm"] == [4030,4397,4599])
    failures = bearing["insufficientSegments"]
    check("R43 retains both positive-length 10 mm unsupported intervals",
          [(r["axis"],r["centerMm"],r["rangeMm"],r["negativeMm"],r["positiveMm"])
           for r in failures] == [("v",1831,[2727,2737],0,0),("v",3663,[2727,2737],0,0)])
    check("red trial is saveable but not full template acceptance",
          bearing["legalTrialMayBeSaved"] and not bearing["fullTemplateAcceptance"])
    original_count = len(failures)
    missing_piece = [m for m in f1["members"] if m["key"] != "row-1831-27-903"]
    check("R43 notices a removed seam support independently of construction",
          bearing_diagnostics(scenario,missing_piece)["insufficientSegmentCount"] > original_count)
    changed = json.loads(json.dumps(scenario))
    changed["layout"]["originMm"] = [1,0]
    rejected = False
    try:
        f1_policy_members(changed)
    except ValueError:
        rejected = True
    check("unsupported fixture change is refused instead of extrapolated", rejected)
    return {"status": "PASS", "count": len(checks), "checks": checks,
            "scope": "Independent arithmetic, F1 hand witnesses and geometric diagnostics; synthetic cutting examples are not F1 procurement declarations."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, default=Path(__file__).with_name("scenario.json"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
    result = self_test(scenario) if args.self_test else evaluate(scenario)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if args.self_test else 2


if __name__ == "__main__":
    raise SystemExit(main())
