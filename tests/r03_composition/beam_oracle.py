"""Test-only W7 construction on the shared r03-composition/2 input.

Global panel seams and jig marks are established before the RC cut. Rectangular
components receive complete members; no phase is restarted at a beam edge.
This module imports no product code and is not imported by the checker.
"""
from copy import deepcopy

from .beam_contract import validate

KINDS = ("boundary", "main", "rc_parallel", "secondary:mark", "secondary:seam")
ROLES = ("boundary", "primary", "primary", "secondary", "secondary")


class Refusal(ValueError):
    pass


def _need(ok, code):
    if not ok:
        raise Refusal(code)


def _box(case):
    points = case["room"]["outer"]
    x = sorted(set(p[0] for p in points))
    y = sorted(set(p[1] for p in points))
    _need(len(points) == 4 and len(x) == len(y) == 2
          and set(map(tuple, points)) == {(u, v) for u in x for v in y}, "BEAM_SCOPE")
    return [x[0], y[0], x[1], y[1]]


def _phases(case, bounds):
    p = case["parameters"]
    b = "uv".index(case["layout"]["lengthAlong"])
    a = 1-b
    high = [part == "max" for part in case["layout"]["corner"].split("-")]
    sizes = [p["P"], p["P"]]
    sizes[b] = p["L"]
    w, gap = p["w"], p["gap"]
    _need(all(bounds[k+2]-bounds[k] > 2*w for k in (0, 1)), "BEAM_SCOPE")
    seams, origins = [], []
    for k in (0, 1):
        distance = bounds[k+2]-bounds[k]
        near_half = gap-gap//2 if high[k] else gap//2
        steps = range(sizes[k]+near_half, distance, sizes[k]+gap)
        offsets = [d for d in steps if d+gap-near_half < distance]
        _need(all(2*d <= 2*distance-3*w for d in offsets), "POLICY_RULE_CONFLICT")
        _need(len(offsets) <= case["limits"]["seams_per_axis"], "CAPACITY")
        seams.append(sorted(bounds[k+2]-d if high[k] else bounds[k]+d for d in offsets))
        origins.append(bounds[k+2]-sizes[k] if high[k] else bounds[k])
    marks = []
    cuts = [bounds[b], *seams[b], bounds[b+2]]
    for i, (lo, hi) in enumerate(zip(cuts, cuts[1:])):
        left, right = i > 0, i < len(cuts)-2
        forward = (not high[b]) if left == right else left
        anchor, end, sign = (lo, hi, 1) if forward else (hi, lo, -1)
        length = hi-lo
        count = (length+p["M"]-1)//p["M"]
        _need(count <= 65, "CAPACITY")
        distances = list(range(p["M"], p["M"]*count, p["M"]))
        if distances:
            position = anchor+sign*distances[-1]
            end_seam = right if forward else left
            support = ([end-w//2, end+(w-w//2)] if end_seam
                       else [end-w, end] if forward else [end, end+w])
            if position+(w-w//2) > support[0] and position-w//2 < support[1]:
                remainder = length-p["M"]*(count-1)
                distances[-1] = p["M"]*(count-2)+(p["M"]+remainder+1)//2
        for delta in distances:
            at = anchor+sign*delta
            _need(bounds[b]+w <= at-w//2 and at+(w-w//2) <= bounds[b+2]-w,
                  "POLICY_RULE_CONFLICT")
            marks.append({"at": at, "anchor": anchor, "delta": at-anchor})
    _need(len(marks) <= 64, "CAPACITY")
    return a, b, origins, seams, sorted(marks, key=lambda row: row["at"])


def _layers(case, bounds):
    obstacles = case["obstacles"]
    _need(not any(o["type"] != "beam" for o in obstacles), "BEAM_COMBINATION")
    _need(len(obstacles) <= 1, "BEAM_MULTIPLE")
    if not obstacles:
        return [bounds], None
    o = obstacles[0]
    r = o["rect"]
    through = [k for k in (0, 1) if r[k] <= bounds[k] and r[k+2] >= bounds[k+2]
               and bounds[1-k] < r[1-k] < r[3-k] < bounds[3-k]]
    _need(len(through) == 1, "BEAM_SCOPE")
    along = through[0]
    across = 1-along
    z, t, h = case["ceiling_z"], case["parameters"]["t"], case["parameters"]["h"]
    board = max(z, o["bottom_z"]) < min(z+t, o["top_z"])
    timber = max(z+t, o["bottom_z"]) < min(z+t+h, o["top_z"])
    _need(board == timber, "BEAM_LAYER_MISMATCH")
    components = [bounds[:]]
    if board:
        first, second = bounds[:], bounds[:]
        first[across+2], second[across] = r[across], r[across+2]
        components = [first, second]
    return components, dict(id=o["id"], projectedRect=r[:], boardIntersects=board,
                            timberIntersects=timber, mode="split" if board else "clear",
                            components=deepcopy(components))


def construct(value):
    case = validate(value)
    result = dict(schema="r03-composition-result/2", input=deepcopy(case), scope="research_only",
                  product_authorized=False, members=[], seams={"u": [], "v": []}, marks=[],
                  mark_sources=[], components=[], beam=None, diagnostics=[], status="rejected",
                  native_world_validation="not_run", structural_validation="outside_scope")
    try:
        _need(case["policies"] == dict(seam_retreat="none", r_butt=False,
              mark_mode="fixed_jig", opening_rule="reject"), "BEAM_POLICY_UNSUPPORTED")
        p, bounds = case["parameters"], _box(case)
        _need(p["min_piece"] == p["w"], "BEAM_POLICY_UNSUPPORTED")
        components, beam = _layers(case, bounds)
        a, b, origins, seams, marks = _phases(case, bounds)
        result.update(components=components, beam=beam, origin=origins,
                      seams={"u": seams[0], "v": seams[1]})
        w, left_half, right_half = p["w"], p["w"]//2, p["w"]-p["w"]//2
        rows, used_marks = [], set()

        def add(kind, axis, a0, b0, a1, b1, center):
            rect = [a0, b0, a1, b1] if a == 0 else [b0, a0, b1, a1]
            # Clear/no-beam is the unchanged /2 common domain. Its historical
            # positive-length behavior must not be silently narrowed by /7.
            minimum = p["min_piece"] if beam and beam["mode"] == "split" else 1
            _need(rect[axis+2]-rect[axis] >= minimum, "BEAM_RULE_CONFLICT")
            rows.append(dict(kind=KINDS[kind], role=ROLES[kind], axis="xy"[axis],
                             rect=rect, length=rect[axis+2]-rect[axis], center=center,
                             z=[case["ceiling_z"]+p["t"], case["ceiling_z"]+p["t"]+p["h"]]))

        for c in components:
            A0, A1, B0, B1 = c[a], c[a+2], c[b], c[b+2]
            _need(A1-A0 > 2*w and B1-B0 > 2*w, "BEAM_RULE_CONFLICT")
            primary = [s for s in seams[a] if A0 < s < A1]
            secondary = [(3, m["at"]) for m in marks if B0 < m["at"] < B1]
            secondary += [(4, s) for s in seams[b] if B0 < s < B1]
            _need(all(A0+w <= s-left_half and s+right_half <= A1-w for s in primary)
                  and all(B0+w <= s-left_half and s+right_half <= B1-w for _, s in secondary),
                  "BEAM_RULE_CONFLICT")
            add(0, a, A0, B0, A1, B0+w, B0)
            add(0, a, A0, B1-w, A1, B1, B1)
            for s in primary:
                add(1, b, s-left_half, B0+w, s+right_half, B1-w, s)
            add(2, b, A0, B0+w, A0+w, B1-w, A0)
            add(2, b, A1-w, B0+w, A1, B1-w, A1)
            supports = [(A0, A0+w), *[(s-left_half, s+right_half) for s in primary], (A1-w, A1)]
            for left, right in zip(supports, supports[1:]):
                if right[0]-left[1] < w:
                    continue
                for kind, s in secondary:
                    add(kind, a, left[1], s-left_half, right[0], s+right_half, s)
                    if kind == 3:
                        used_marks.add(s)
        rows.sort(key=lambda row: (KINDS.index(row["kind"]), row["rect"]))
        _need(len(rows) <= case["limits"]["members"], "CAPACITY")
        result.update(members=rows, marks=sorted(used_marks),
                      mark_sources=[m for m in marks if m["at"] in used_marks], status="candidate")
    except Refusal as error:
        result["diagnostics"].append({"code": str(error)})
    return result
