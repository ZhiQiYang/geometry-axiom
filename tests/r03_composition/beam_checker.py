"""Independent W7 geometry checker. No constructor/product/oracle imports.

The checker derives obligations from the selected input, checks each real member
against its complete source span, then proves inventory, overlap, end support,
secondary clear span and exact two-board bearing by interval sections.
"""
from fractions import Fraction
from itertools import product

from .beam_contract import validate


def _merge(intervals):
    merged = []
    for lo, hi in sorted(intervals):
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    return merged


def _input_geometry(case):
    ring, p = case["room"]["outer"], case["parameters"]
    bounds = [min(q[0] for q in ring), min(q[1] for q in ring),
              max(q[0] for q in ring), max(q[1] for q in ring)]
    if len(ring) != 4 or set(map(tuple, ring)) != set(product(bounds[::2], bounds[1::2])):
        return None
    b = 0 if case["layout"]["lengthAlong"] == "u" else 1
    a, w = 1-b, p["w"]
    starts = case["layout"]["corner"].split("-")
    seams = [[], []]
    for axis in (0, 1):
        size = p["L"] if axis == b else p["P"]
        pitch = size+p["gap"]
        origin = bounds[axis] if starts[axis] == "min" else bounds[axis+2]-size
        # Enumerate real board-body pairs in the unchanged global F lattice.
        for index in range(-((bounds[axis+2]-bounds[axis])//pitch)-2,
                           (bounds[axis+2]-bounds[axis])//pitch+3):
            left_end = origin+index*pitch+size
            right_start = left_end+p["gap"]
            if bounds[axis] < left_end and right_start < bounds[axis+2]:
                seams[axis].append(left_end+p["gap"]//2)
        seams[axis] = sorted(set(seams[axis]))
    marks = {}
    endpoints = [bounds[b], *seams[b], bounds[b+2]]
    for index in range(len(endpoints)-1):
        low, high = endpoints[index:index+2]
        use_low = (starts[b] == "min") if index > 0 and index < len(endpoints)-2 else index > 0
        if len(endpoints) == 2:
            use_low = starts[b] == "min"
        origin, direction = (low, 1) if use_low else (high, -1)
        length = high-low
        n = max(1, (length-1)//p["M"]+1)
        for j in range(1, n):
            step = j*p["M"]
            if j == n-1:
                end = high if use_low else low
                end_is_seam = index < len(endpoints)-2 if use_low else index > 0
                end_min = end-w//2 if end_is_seam else end-w if use_low else end
                end_max = end+w-w//2 if end_is_seam else end if use_low else end+w
                candidate = origin+direction*step
                if candidate-w//2 < end_max and candidate+w-w//2 > end_min:
                    step = (n-2)*p["M"] + (p["M"]+length-(n-1)*p["M"]+1)//2
            center = origin+direction*step
            marks[center] = {"at": center, "anchor": origin, "delta": center-origin}
    components = [bounds]
    if case["obstacles"]:
        if len(case["obstacles"]) != 1 or case["obstacles"][0]["type"] != "beam":
            return None
        beam = case["obstacles"][0]
        r = beam["rect"]
        candidates = [i for i in (0, 1) if r[i] <= bounds[i] and r[i+2] >= bounds[i+2]
                      and bounds[1-i] < r[1-i] < r[3-i] < bounds[3-i]]
        if len(candidates) != 1:
            return None
        z = case["ceiling_z"]
        hits = [max(lo, beam["bottom_z"]) < min(hi, beam["top_z"])
                for lo, hi in [(z, z+p["t"]), (z+p["t"], z+p["t"]+p["h"])]]
        if hits[0] != hits[1]:
            return None
        if all(hits):
            across = 1-candidates[0]
            first, second = bounds[:], bounds[:]
            first[across+2] = r[across]
            second[across] = r[across+2]
            components = [first, second]
    return bounds, a, b, seams, marks, components


def check(value, output):
    """A failure is a named geometric obligation, not an execution exception."""
    case = validate(value)
    errors = []
    if case["policies"] != dict(seam_retreat="none", r_butt=False,
                                mark_mode="fixed_jig", opening_rule="reject"):
        return [{"code": "W7_CHECK_POLICY"}]

    def demand(ok, code, **detail):
        if not ok:
            errors.append(dict(code=code, **detail))

    geometry = _input_geometry(case)
    if geometry is None:
        return [{"code": "W7_CHECK_UNSUPPORTED_INPUT"}]
    bounds, a, b, seams, marks, components = geometry
    p, rows = case["parameters"], output.get("members")
    demand(output.get("product_authorized") is False, "W7_RESEARCH_NOT_PRODUCT_CONSENT")
    expected_origin = [bounds[k] if case["layout"]["corner"].split("-")[k] == "min"
                       else bounds[k+2]-(p["L"] if k == b else p["P"]) for k in (0, 1)]
    demand(output.get("origin") == expected_origin, "W7_GLOBAL_FILL_ORIGIN")
    if case["obstacles"]:
        source = case["obstacles"][0]
        z, t, h = case["ceiling_z"], p["t"], p["h"]
        panel_hit = max(z, source["bottom_z"]) < min(z+t, source["top_z"])
        wood_hit = max(z+t, source["bottom_z"]) < min(z+t+h, source["top_z"])
        expected_beam = dict(id=source["id"], projectedRect=source["rect"], boardIntersects=panel_hit,
                             timberIntersects=wood_hit, mode="split" if panel_hit else "clear", components=components)
        demand(output.get("beam") == expected_beam, "W7_BEAM_LAYER_REPORT")
    else:
        demand(output.get("beam") is None, "W7_NO_IMPLICIT_BEAM")
    demand(isinstance(rows, list), "W7_MEMBER_ARRAY")
    if not isinstance(rows, list):
        return errors
    demand(output.get("components") == components, "W7_NATIVE_COMPONENTS_EXACT")
    demand(output.get("seams") == {"u": seams[0], "v": seams[1]}, "W7_GLOBAL_SEAM_PHASE")
    w, half = p["w"], p["w"]//2
    kinds = ("boundary", "main", "rc_parallel", "secondary:mark", "secondary:seam")
    roles = dict(zip(kinds, ("boundary", "primary", "primary", "secondary", "secondary")))
    expected_inventory, actual_inventory = set(), set()
    actual_marks = set()
    for ci, c in enumerate(components):
        ranges = [(c[a], c[a]+w)] + [(s-half, s+w-half) for s in seams[a] if c[a] < s < c[a+2]] + [(c[a+2]-w, c[a+2])]
        gaps = [(left[1], right[0]) for left, right in zip(ranges, ranges[1:]) if right[0]-left[1] >= w]
        expected_inventory.update((ci, "boundary", edge, c[a], c[a+2]) for edge in (c[b], c[b+2]))
        expected_inventory.update((ci, "rc_parallel", edge, c[b]+w, c[b+2]-w) for edge in (c[a], c[a+2]))
        expected_inventory.update((ci, "main", s, c[b]+w, c[b+2]-w) for s in seams[a] if c[a] < s < c[a+2])
        for kind, centers in (("secondary:mark", sorted(marks)), ("secondary:seam", seams[b])):
            expected_inventory.update((ci, kind, s, low, high) for s in centers if c[b] < s < c[b+2] for low, high in gaps)
    well_formed = []
    for index, row in enumerate(rows):
        good = (isinstance(row, dict) and set(row) == {"kind", "role", "axis", "rect", "length", "center", "z"}
                and row.get("kind") in kinds and row.get("axis") in ("x", "y")
                and isinstance(row.get("rect"), list) and len(row["rect"]) == 4
                and all(type(v) is int for v in row["rect"]+[row.get("length"), row.get("center")])
                and row["rect"][0] < row["rect"][2] and row["rect"][1] < row["rect"][3])
        demand(good, "W7_MEMBER_SCHEMA", row=index)
        if not good:
            continue
        r, axis, kind = row["rect"], "xy".index(row["axis"]), row["kind"]
        own = [i for i, c in enumerate(components) if all(c[k] <= r[k] < r[k+2] <= c[k+2] for k in (0, 1))]
        demand(len(own) == 1, "W7_NO_BEAM_PENETRATION", row=index)
        if len(own) != 1:
            continue
        ci, center = own[0], row["center"]
        c = components[ci]
        demand(row["role"] == roles[kind], "W7_ROLE", row=index)
        minimum = p["min_piece"] if len(components) == 2 else 1
        demand(row["length"] == r[axis+2]-r[axis] and row["length"] >= minimum
               and r[3-axis]-r[1-axis] == w, "W7_REAL_LENGTH_SECTION", row=index)
        demand(row["z"] == [case["ceiling_z"]+p["t"], case["ceiling_z"]+p["t"]+p["h"]], "W7_FINISH_HEIGHT", row=index)
        if kind == "boundary":
            demand(axis == a and center in (c[b], c[b+2])
                   and [r[b], r[b+2]] == ([c[b], c[b]+w] if center == c[b] else [c[b+2]-w, c[b+2]]),
                   "W7_BOUNDARY_FACE", row=index)
        elif kind == "rc_parallel":
            demand(axis == b and center in (c[a], c[a+2])
                   and [r[a], r[a+2]] == ([c[a], c[a]+w] if center == c[a] else [c[a+2]-w, c[a+2]]),
                   "W7_RC_PARALLEL_FACE", row=index)
        else:
            normal = a if kind == "main" else b
            demand(axis == 1-normal and [r[normal], r[normal+2]] == [center-half, center+w-half],
                   "W7_SOURCE_CENTER", row=index)
            if kind == "secondary:mark":
                actual_marks.add(center)
        key = (ci, kind, center, r[axis], r[axis+2])
        demand(key not in actual_inventory, "W7_DUPLICATE_MEMBER", row=index)
        actual_inventory.add(key)
        well_formed.append(row)
    demand(actual_inventory == expected_inventory, "W7_COMPLETE_UNCUT_INVENTORY",
           missing=sorted(expected_inventory-actual_inventory), extra=sorted(actual_inventory-expected_inventory))
    demand(output.get("marks") == sorted(actual_marks), "W7_ACTUAL_MARK_UNION")
    demand(output.get("mark_sources") == [marks[s] for s in sorted(actual_marks) if s in marks], "W7_MARK_ANCHOR_NOT_REPHASED")
    demand(len(rows) <= case["limits"]["members"], "W7_CAPACITY")
    demand(rows == sorted(rows, key=lambda r: (kinds.index(r["kind"]), r["rect"])) if len(rows) == len(well_formed) else False,
           "W7_ORDER")
    for i, left in enumerate(well_formed):
        l = left["rect"]
        for right in well_formed[i+1:]:
            r = right["rect"]
            demand(not all(max(l[k], r[k]) < min(l[k+2], r[k+2]) for k in (0, 1)), "W7_NO_TIMBER_OVERLAP")
        if left["kind"] != "boundary":
            axis = "xy".index(left["axis"])
            other = 1-axis
            for end in (0, 1):
                plane = l[axis+2*end]
                neighbors = [m["rect"] for m in well_formed if m is not left
                             and m["rect"][axis+2*(1-end)] == plane]
                spans = _merge([(max(l[other], r[other]), min(l[other+2], r[other+2]))
                                for r in neighbors if max(l[other], r[other]) < min(l[other+2], r[other+2])])
                demand(spans == [[l[other], l[other+2]]], "W7_END_FACE_ON_TIMBER", row=i, end=end)
    for c in components:
        # Between each pair of complete main/RC-parallel strips, inspect all
        # transverse wood spans; the clear distance cannot exceed M-w.
        primary = sorted((r["rect"][a], r["rect"][a+2]) for r in well_formed
                         if r["kind"] in ("main", "rc_parallel")
                         and all(c[k] <= r["rect"][k] and r["rect"][k+2] <= c[k+2] for k in (0, 1)))
        for left, right in zip(primary, primary[1:]):
            if right[0]-left[1] < w:
                continue
            mid = Fraction(left[1]+right[0], 2)
            spans = _merge([(r["rect"][b], r["rect"][b+2]) for r in well_formed
                            if r["rect"][a] < mid < r["rect"][a+2]
                            and c[b] <= r["rect"][b] < r["rect"][b+2] <= c[b+2]])
            demand(all(next_[0]-prior[1] <= p["M"]-w for prior, next_ in zip(spans, spans[1:])),
                   "W7_SECONDARY_CLEAR_SPAN", component=c, span=[left[1], right[0]])
    # Exact R43: at each true two-board seam, cut the entire other axis into
    # intervals where the wood cross section is constant; test each separately.
    threshold = Fraction(case["threshold"]["num"], case["threshold"]["den"])
    for c in components:
        owned = [m["rect"] for m in well_formed if all(c[k] <= m["rect"][k] and m["rect"][k+2] <= c[k+2] for k in (0, 1))]
        for normal in (0, 1):
            parallel = 1-normal
            ticks = sorted({c[parallel], c[parallel+2], *(x for r in owned for x in (r[parallel], r[parallel+2]))})
            for center in seams[normal]:
                left_edge, right_edge = center-p["gap"]//2, center+p["gap"]-p["gap"]//2
                if not (c[normal] < left_edge and right_edge < c[normal+2]):
                    continue
                for start, end in zip(ticks, ticks[1:]):
                    mid = Fraction(start+end, 2)
                    sections = _merge([(r[normal], r[normal+2]) for r in owned if r[parallel] <= mid <= r[parallel+2]])
                    ld = max((left_edge-lo for lo, hi in sections if lo <= left_edge <= hi), default=0)
                    rd = max((hi-right_edge for lo, hi in sections if lo <= right_edge <= hi), default=0)
                    demand(ld >= threshold and rd >= threshold, "W7_R43_EXACT_BEARING",
                           axis=normal, seam=center, span=[start, end], left=ld, right=rd)
    return errors
