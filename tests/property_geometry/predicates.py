"""Independent, exact observations for Z5's bounded scene language.

No product modules, constructors or validators are imported.  Inputs are raw
bridge replies captured at a committed boundary.  A zero check count means
not exercised, never a passing proof of the whole clause.  Unsupported source
forms are returned as domain gaps; they are not silently treated as valid.
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from itertools import combinations, product
import re


CLAUSES = ("I1", "I2", "I3", "I5", "I6", "I7", "I8", "I9", "I10", "I11",
           "I12", "I13", "I14", "I18", "I21", "I23", "I25", "I33", "I70", "I72")
LIMIT = 100_000_000
_POINT = re.compile(r"^-?\d+,-?\d+$")
_MARK = re.compile(r"^[0-9a-f]{32}:[1-9][0-9]*$")


class PropertyViolation(AssertionError):
    def __init__(self, clause, detail):
        self.clause = clause
        self.detail = detail
        super().__init__(f"Z5_{clause}: {detail}")


class DomainGap(ValueError):
    pass


def _integer(x):
    # The exact panel-fill workspace may encode int64 as decimal strings.
    if type(x) is int:
        return x
    if isinstance(x, str) and re.fullmatch(r"-?\d+", x):
        return int(x)
    raise DomainGap(f"expected exact integer, got {x!r}")


def _axis(word):
    if isinstance(word, (list, tuple)):
        return tuple(_integer(x) for x in word)
    if isinstance(word, str) and word.lower() in ("+x", "-x", "+y", "-y", "+z", "-z"):
        return tuple((1 if word[0] == "+" else -1) if i == "xyz".index(word[1].lower()) else 0
                     for i in range(3))
    raise DomainGap(f"unknown axis {word!r}")


def _dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _edges(ring):
    return list(zip(ring, ring[1:] + ring[:1]))


def _area2(ring):
    return sum(a[0]*b[1]-a[1]*b[0] for a, b in _edges(ring))


def _on_segment(p, a, b):
    return ((b[0]-a[0])*(p[1]-a[1]) == (b[1]-a[1])*(p[0]-a[0])
            and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
            and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))


def _intersects(a, b, c, d):
    def orient(p, q, r):
        return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    o = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if any(v == 0 for v in o):
        return (_on_segment(c, a, b) or _on_segment(d, a, b)
                or _on_segment(a, c, d) or _on_segment(b, c, d))
    return (o[0] > 0) != (o[1] > 0) and (o[2] > 0) != (o[3] > 0)


def _inside(p, ring, *, boundary=True):
    """Exact even/odd ray crossing, including Fraction cell midpoints."""
    for a, b in _edges(ring):
        if _on_segment(p, a, b):
            return boundary
    hits = 0
    for a, b in _edges(ring):
        if (a[1] > p[1]) != (b[1] > p[1]):
            crossing = Fraction(b[0]-a[0], b[1]-a[1])*(p[1]-a[1])+a[0]
            hits += crossing > p[0]
    return bool(hits % 2)


def _region_contains(p, region):
    return _inside(p, region["outline"]) and not any(
        _inside(p, hole, boundary=False) for hole in region["holes"])


def _rect_inside(rect, regions):
    """Partition by every polygon edge: one midpoint per open cell is exact.

    Unlike a corner-only test this detects a thin notch or a hole entirely
    inside the rectangle.  Boundary corners are checked separately.
    """
    x0, y0, x1, y1 = rect
    if x0 >= x1 or y0 >= y1:
        return False
    xs, ys = {x0, x1}, {y0, y1}
    for region in regions:
        for ring in [region["outline"], *region["holes"]]:
            xs.update(x for x, _ in ring if x0 < x < x1)
            ys.update(y for _, y in ring if y0 < y < y1)
    xs, ys = sorted(xs), sorted(ys)
    samples = [(x, y) for x in (x0, x1) for y in (y0, y1)]
    samples += [(Fraction(a+b, 2), Fraction(c+d, 2))
                for a, b in zip(xs, xs[1:]) for c, d in zip(ys, ys[1:])]
    return all(any(_region_contains(p, r) for r in regions) for p in samples)


def _loop(tokens, pos):
    ring = []
    while pos < len(tokens) and _POINT.fullmatch(tokens[pos]):
        ring.append(tuple(map(int, tokens[pos].split(","))))
        pos += 1
    fixity = ["F"] * len(ring)
    if pos < len(tokens) and tokens[pos] == "fixity":
        pos += 1
        fixity = []
        while pos < len(tokens) and tokens[pos] in ("F", "X"):
            fixity.append(tokens[pos])
            pos += 1
    return ring, fixity, pos


def _parse_dump(text):
    result = {"boundaries": {}, "hosts": {}, "declared": defaultdict(set), "placements": set(),
              "timber_roles": {}, "canvas": [], "positions": {}, "guide_hosts": {},
              "lines": text.splitlines()}
    for order, line in enumerate(result["lines"]):
        words = line.split()
        if not words:
            continue
        kind = words[0]
        if len(words) > 1 and words[1].isdigit():
            result["declared"][kind].add(int(words[1]))
            result["positions"][(kind, int(words[1]))] = order
        if kind == "boundary":
            if words[2] != "outline":
                raise DomainGap(f"boundary syntax: {line}")
            outline, fixity, p = _loop(words, 3)
            holes, fixes = [], [fixity]
            while p < len(words):
                if words[p] == "kind":
                    p += 2
                elif words[p] == "hole":
                    ring, fix, p = _loop(words, p+1)
                    holes.append(ring)
                    fixes.append(fix)
                else:
                    raise DomainGap(f"boundary suffix: {words[p:]}")
            result["boundaries"][int(words[1])] = {"outline": outline, "holes": holes, "fixity": fixes}
        elif kind == "placement":
            p = words.index("origin")
            u, v = _axis(words[p+5]), _axis(words[p+7])
            h = {"origin": tuple(map(int, words[p+1:p+4])), "U": u, "V": v, "N": _cross(u, v)}
            if words[2:4] == ["on", "boundary"]:
                h["boundary"] = int(words[4])
            elif "rect" in words:
                q = words.index("rect")
                a, b, c, d = map(int, words[q+1:q+5])
                h["regions"] = [{"outline": [(a, b), (c, b), (c, d), (a, d)], "holes": [],
                                  "fixity": [["F"] * 4]}]
            else:
                raise DomainGap(f"placement syntax: {line}")
            result["hosts"][int(words[1])] = h
        elif kind == "timber":
            if "role" in words:
                j = words.index("role")
                result["timber_roles"][int(words[1])] = (words[j+1], "priority" in words)
            else:
                result["timber_roles"][int(words[1])] = (None, "priority" in words)
        elif kind == "place":
            result["placements"].add(int(words[1]))
        elif kind == "guide" and len(words) > 2 and words[2].isdigit():
            result["guide_hosts"][int(words[1])] = int(words[2])
        elif kind == "canvas-pos":
            result["canvas"].append((words[1], int(words[2])))
    for host in result["hosts"].values():
        if "boundary" in host and host["boundary"] in result["boundaries"]:
            host["regions"] = [result["boundaries"][host["boundary"]]]
    return result


class Observation:
    def __init__(self, snapshot, previous, event):
        self.raw = snapshot
        self.previous = previous
        self.event = {"kind": event} if isinstance(event, str) else (event or {})
        self.checks = dict.fromkeys(CLAUSES, 0)
        self.gaps = []
        self.dump = snapshot["dump"]
        self.scene = _parse_dump(self.dump["text"])
        self.refs = snapshot["references"]
        self.objects = snapshot["objects"]
        self.grids = {g["id"]: g for g in self.refs["grids"]}
        # A saved guide the bridge cannot render (null entry) is judged by
        # I7 below, from the dump, instead of crashing the observation.
        self.guides = {g["id"]: g for g in self.refs["guides"] if isinstance(g, dict)}
        self.unrendered_guides = sum(not isinstance(g, dict) for g in self.refs["guides"])
        self.timbers = {t["id"]: t for t in self.refs["timbers"]}
        self.hosts = self.scene["hosts"]
        for record in snapshot.get("panel", {}).get("state", {}).get("derivedPlacements", []):
            d = record["derived"]
            if d is None:
                raise PropertyViolation("I9", f"derived host {record['id']} has no geometry")
            f = d["frame"]
            h = {"origin": tuple(map(_integer, f["origin"])), **{a: _axis(f[a]) for a in ("U", "V", "N")}, "regions": []}
            for c in d["components"]:
                rings = [[tuple(map(_integer, p)) for p in r] for r in [c["outline"], *c["holes"]]]
                fixes, cursor = [], 0
                for ring in rings:
                    fixes.append(["F" if edge["fixity"] == "FIXED" else "X"
                                  for edge in c["edges"][cursor:cursor+len(ring)]])
                    cursor += len(ring)
                h["regions"].append({"outline": rings[0], "holes": rings[1:], "fixity": fixes})
            self.hosts[record["id"]] = h
        self.rects = {}
        for tid, t in self.timbers.items():
            g = t["geometry"]
            h = self.hosts.get(g["surface"])
            if h is None:
                raise DomainGap(f"host {g['surface']} lacks observed geometry")
            o = tuple(map(_integer, g["origin"]))
            length, width = _integer(g["length"]), _integer(g["A"])
            along, cross, _ = [_axis(a) for a in g["axes"]]
            points = [tuple(o[i]+l*along[i]+w*cross[i]-h["origin"][i] for i in range(3))
                      for l, w in product((0, length), (0, width))]
            local = [(_dot(p, h["U"]), _dot(p, h["V"])) for p in points]
            self.rects[tid] = (min(p[0] for p in local), min(p[1] for p in local),
                               max(p[0] for p in local), max(p[1] for p in local))

    def require(self, clause, truth, detail):
        self.checks[clause] += 1
        if not truth:
            raise PropertyViolation(clause, detail)

    def gap(self, clause, detail):
        self.gaps.append({"clause": clause, "detail": detail})


def _i1(o):
    for key, h in o.hosts.items():
        u, v, n = (h[a] for a in ("U", "V", "N"))
        o.require("I1", all(_dot(a, a) == 1 for a in (u, v, n))
                  and _dot(u, v) == _dot(u, n) == _dot(v, n) == 0 and _cross(u, v) == n,
                  f"host {key}: invalid frame {u, v, n}")


def _regions(o):
    result = list(o.scene["boundaries"].values())
    for h in o.hosts.values():
        if "boundary" not in h:
            result.extend(h.get("regions", []))
    return result


def _i2(o):
    for region in _regions(o):
        rings = [region["outline"], *region["holes"]]
        for ring in rings:
            edges = _edges(ring)
            o.require("I2", len(ring) >= 4 and _area2(ring) != 0, f"degenerate ring {ring}")
            o.require("I2", all((a[0] == b[0]) != (a[1] == b[1]) for a, b in edges), f"non-axis or zero edge {ring}")
            for i in range(len(ring)):
                a, b, c = ring[i-1], ring[i], ring[(i+1) % len(ring)]
                backtracks = ((a[0] == b[0] == c[0] and (b[1]-a[1])*(c[1]-b[1]) < 0)
                              or (a[1] == b[1] == c[1] and (b[0]-a[0])*(c[0]-b[0]) < 0))
                o.require("I2", not backtracks, f"adjacent edges overlap at vertex {i}")
            for i, j in combinations(range(len(edges)), 2):
                if (i-j) % len(edges) in (1, len(edges)-1):
                    continue
                o.require("I2", not _intersects(*edges[i], *edges[j]), f"self intersection edges {i},{j}")
        for hole in region["holes"]:
            o.require("I2", all(_inside(p, rings[0], boundary=False) for p in hole), "hole outside outline")
            o.require("I2", not any(_intersects(a, b, c, d) for a, b in _edges(hole)
                                     for c, d in _edges(rings[0])), "hole crosses outline")
        for a, b in combinations(region["holes"], 2):
            o.require("I2", not any(_intersects(x, y, z, w) for x, y in _edges(a) for z, w in _edges(b))
                      and not _inside(a[0], b) and not _inside(b[0], a), "holes overlap")


def _i3(o):
    for region in _regions(o):
        for ring, fix in zip([region["outline"], *region["holes"]], region["fixity"]):
            o.require("I3", len(fix) == len(ring) and set(fix) <= {"F", "X"}, "fixity does not match edges")


def _i5(o):
    for tid, rect in o.rects.items():
        host = o.hosts[o.timbers[tid]["geometry"]["surface"]]
        o.require("I5", _rect_inside(rect, host["regions"]), f"timber {tid} footprint {rect} leaves host")


def _i6(o):
    for tid, rect in o.rects.items():
        g = o.timbers[tid]["geometry"]
        along = 1 if g["dir"].endswith("v") else 0
        cross = 1-along
        for region in o.hosts[g["surface"]]["regions"]:
            for ring, fix in zip([region["outline"], *region["holes"]], region["fixity"]):
                for (a, b), state in zip(_edges(ring), fix):
                    if a[along] == b[along] and a[along] in (rect[along], rect[along+2]):
                        if max(rect[cross], min(a[cross], b[cross])) < min(rect[cross+2], max(a[cross], b[cross])):
                            o.require("I6", state == "F", f"timber {tid} end touches FREE edge {a,b}")


def _i7(o):
    for key, host in o.scene["guide_hosts"].items():
        o.require("I7", host in o.hosts, f"guide {key}: saved on missing host {host}")
    o.require("I7", not o.unrendered_guides, "references omit the geometry of a saved guide")
    for key, g in o.guides.items():
        o.require("I7", g["surface"] in o.hosts, f"guide {key}: missing host")
        h = o.hosts[g["surface"]]
        along, cross = (h["U"], h["V"]) if g["axis"] == "u" else (h["V"], h["U"])
        off = _integer(g["off"])
        o.require("I7", -LIMIT <= off <= LIMIT, f"guide {key}: offset out of D1")
        o.require("I7", tuple(g["worldDirection"]) == along and tuple(g["worldPoint"]) ==
                  tuple(h["origin"][i]+off*cross[i] for i in range(3)), f"guide {key}: incorrect world projection")
        constant = 1 if g["axis"] == "u" else 0
        for segment in g["segments"]:
            a, b = segment[:2]
            o.require("I7", a[constant] == b[constant] == off, f"guide {key}: displaced segment")


def _i8(o):
    kind = o.event.get("kind")
    if kind in ("reject", "rejected", "cancel", "preview") and o.previous is not None:
        o.require("I8", o.dump == o.previous["dump"], f"{kind} changed dump/revision")
        o.require("I8", o.raw["identity"] == o.previous["identity"], f"{kind} changed identity/allocation state")
    elif kind in ("undo", "redo", "reopen"):
        expected = o.event.get("expected", o.previous if kind == "reopen" else None)
        if expected is None:
            o.gap("I8", f"{kind} needs event.expected checkpoint")
            return
        o.require("I8", o.dump["text"].encode() == expected["dump"]["text"].encode(), f"{kind} changed serialized World bytes")
        o.require("I8", o.raw["identity"]["marks"] == expected["identity"]["marks"], f"{kind} failed to restore marks")


def _i9(o):
    for key, h in o.hosts.items():
        if "boundary" in h:
            o.require("I9", h["boundary"] in o.scene["boundaries"], f"host {key} missing boundary")
            o.require("I9", o.scene["positions"][("boundary", h["boundary"])] <
                      o.scene["positions"][("placement", key)], f"host {key} precedes boundary in dump")
    o.require("I9", o.scene["declared"]["timber"] == o.scene["placements"], "dump contains unplaced or undeclared timber")
    o.require("I9", set(o.timbers) == o.scene["declared"]["timber"], "references omitted a declared timber")
    for key, g in o.grids.items():
        o.require("I9", g["surface"] in o.hosts, f"grid {key} missing host")


def _i10(o):
    o.require("I10", len(o.grids) <= 16, "more than 16 grids")
    main_hosts = [g["surface"] for g in o.grids.values() if g["kind"] == "main"]
    o.require("I10", len(main_hosts) == len(set(main_hosts)), "two main grids share a host")
    for key, g in o.grids.items():
        for axis in ("u", "v"):
            values = list(map(_integer, g[axis]))
            o.require("I10", all(a < b for a, b in zip(values, values[1:])), f"grid {key}.{axis}: not strictly increasing")
            o.require("I10", len(values) <= 64, f"grid {key}.{axis}: over capacity")
            if g.get("geometryExact"):
                lo, hi = map(_integer, g["bounds"][axis])
                o.require("I10", all(lo <= x <= hi for x in values), f"grid {key}.{axis}: outside host")


def _i11(o):
    for a, b in combinations(o.timbers, 2):
        if o.timbers[a]["geometry"]["surface"] != o.timbers[b]["geometry"]["surface"]:
            continue
        p, q = o.rects[a], o.rects[b]
        area = max(0, min(p[2], q[2])-max(p[0], q[0])) * max(0, min(p[3], q[3])-max(p[1], q[1]))
        o.require("I11", area == 0, f"timbers {a},{b} overlap by {area} mm2")


def _i12(o):
    for key, t in o.timbers.items():
        o.require("I12", t["definition"]["anchor"].startswith(("at-line ", "at-face ")),
                  f"timber {key}: forbidden/frozen anchor")


def _i13(o):
    for key, t in o.timbers.items():
        g, anchor, rect = t["geometry"], t["definition"]["anchor"].split(), o.rects[key]
        along = 1 if g["dir"].endswith("v") else 0
        cross = 1-along
        width = _integer(g["A"])
        o.require("I13", rect[cross+2]-rect[cross] == width, f"timber {key}: footprint changed A")
        o.require("I13", rect[along+2]-rect[along] == _integer(g["length"]), f"timber {key}: incorrect footprint length")
        center = rect[cross]+width//2
        o.require("I13", center == _integer(g["centerline"]), f"timber {key}: odd-width +cross rule")
        if anchor[0] != "at-line":
            continue  # at-face containment is I5; this subclause only covers at-line.
        if anchor[1] == "guide":
            guide = o.guides[int(anchor[2])]
            o.require("I13", guide["surface"] == g["surface"] and guide["axis"] == "uv"[along]
                      and center == _integer(guide["off"]), f"timber {key}: not centered on same-host guide")
        elif anchor[1] == "grid":
            grid = o.grids[int(anchor[2])]
            axis, index = anchor[3], int(anchor[4])
            o.require("I13", grid["surface"] == g["surface"] and axis == "uv"[cross], f"timber {key}: wrong grid axis/host")
            if grid.get("indexSpace") == "ordinal":
                o.require("I13", 0 <= index < len(grid[axis]) and center == grid[axis][index], f"timber {key}: not on saved grid index")
            elif "band" not in anchor:
                lattice = grid["lattice"][axis]
                value = _integer(lattice["baseCoordinate"])+(index-int(lattice["baseIndex"]))*_integer(lattice["pitch"])
                o.require("I13", center == value, f"timber {key}: not on signed lattice index")
            else:
                o.gap("I13", f"timber {key}: staggered band not generated by this slice")
            if grid["kind"] == "subgrid":
                b = grid["bounds"]
                o.require("I13", b["u"][0] <= rect[0] <= rect[2] <= b["u"][1]
                          and b["v"][0] <= rect[1] <= rect[3] <= b["v"][1], f"timber {key}: leaves parent cell")
        else:
            o.gap("I13", f"timber {key}: unsupported anchor source {anchor[1]}")


def _i14(o):
    for kind, key in o.scene["canvas"]:
        o.require("I14", key in o.scene["declared"][kind], f"canvas target {kind}:{key} missing")
    if o.event.get("kind") == "metadata" and o.previous:
        def without_positions(text):
            return "".join(x for x in text.splitlines(keepends=True) if not x.startswith("canvas-pos "))
        o.require("I14", without_positions(o.dump["text"]) == without_positions(o.previous["dump"]["text"]),
                  "canvas move changed geometric definitions or identity marks")
        for key in ("guides", "grids", "timbers"):
            o.require("I14", o.refs[key] == o.previous["references"][key], f"canvas move changed {key}")


def _i18(o):
    for key, (role, explicit) in o.scene["timber_roles"].items():
        o.require("I18", role in ("boundary", "primary", "secondary", "custom"), f"timber {key}: missing/unknown role")
        o.require("I18", explicit == (role == "custom"), f"timber {key}: priority must occur exactly for custom")
        if key in o.timbers:
            o.require("I18", o.timbers[key]["role"] == role, f"timber {key}: rendered role differs from definition")


def _i21(o):
    by_host = defaultdict(list)
    for t in o.timbers.values():
        by_host[t["geometry"]["surface"]].append(t)
    for key, ts in by_host.items():
        axes = {t["geometry"]["dir"][-1] for t in ts if t["role"] == "primary"}
        if not axes:
            continue
        o.require("I21", len(axes) == 1, f"host {key}: multiple primary axes")
        for t in ts:
            if t["role"] in ("boundary", "secondary"):
                o.require("I21", t["geometry"]["dir"][-1] not in axes, f"host {key}: {t['role']} parallel to primary")


def _i23(o):
    # Definitions are compared to fresh coordinates; no constructor/helper from
    # product is used.  Coordinate generation is deliberately an elementary sum.
    for key, g in o.grids.items():
        if g["kind"] == "subgrid":
            continue
        for axis in ("u", "v"):
            d = g[axis+"Definition"]
            source = d.get("source", d.get("mode"))
            if source == "explicit":
                expected = d["coordinates"]
            elif source == "series":
                expected = [d["start"]+i*d["step"] for i in range(d["count"])]
            elif source == "none":
                expected = []
            elif source == "from-fill":
                # from-fill is an infinite source. Verify every observed index
                # directly against its advertised exact affine map; this does
                # not claim completeness of the sampled visible-line query.
                lattice = g["lattice"][axis]
                expected = [_integer(lattice["baseCoordinate"])+(int(k)-int(lattice["baseIndex"]))*_integer(lattice["pitch"])
                            for k in g["indices"][axis]]
            else:
                o.gap("I23", f"grid {key}.{axis}: unsupported source {source}")
                continue
            o.require("I23", list(map(_integer, g[axis])) == list(map(_integer, expected)), f"grid {key}.{axis}: stale/rebound coordinates")
    for key, grid in o.grids.items():
        actual = grid.get("dependencies", {}).get("timbers", [])
        expected = [tid for tid, t in o.timbers.items()
                    if t["definition"]["anchor"].split()[:3] == ["at-line", "grid", str(key)]]
        o.require("I23", set(actual) == set(expected), f"grid {key}: wrong saved timber dependency set")


def _i25(o):
    seen = set()
    for key, g in o.grids.items():
        if g["kind"] != "subgrid":
            continue
        parent = o.grids.get(g["parentId"])
        o.require("I25", parent is not None and parent["kind"] == "main" and parent["surface"] == g["surface"],
                  f"subgrid {key}: invalid parent")
        if g.get("cellMode") != "ordinal":
            o.gap("I25", f"subgrid {key}: lattice-cell beyond this first generator")
            continue
        cell = []
        for axis in ("u", "v"):
            separators = [("min", parent["bounds"][axis][0])]
            separators += [("line:"+str(i), v) for i, v in enumerate(parent[axis])]
            separators += [("max", parent["bounds"][axis][1])]
            # D19 normal form keeps min/max if a line coincides with a face
            # bound. The coincident line's ordinal must not become an alias.
            if len(separators) > 2 and separators[0][1] == separators[1][1]:
                separators.pop(1)
            if len(separators) > 2 and separators[-1][1] == separators[-2][1]:
                separators.pop(-2)
            labels = [p[0] for p in separators]
            lo_ref, hi_ref = g["cell"][axis]
            o.require("I25", lo_ref in labels and hi_ref in labels, f"subgrid {key}: missing {axis} boundary")
            i, j = labels.index(lo_ref), labels.index(hi_ref)
            o.require("I25", j == i+1, f"subgrid {key}: nonadjacent {axis} bounds")
            lo, hi = separators[i][1], separators[j][1]
            n = _integer(g["divisions"][axis])
            o.require("I25", lo < hi and 1 <= n <= 65 and (hi-lo) % n == 0, f"subgrid {key}: inexact {axis} division")
            o.require("I25", g["bounds"][axis] == [lo, hi], f"subgrid {key}: stale parent bounds")
            expected = [lo+(hi-lo)*k//n for k in range(1, n)]
            o.require("I25", g[axis] == expected, f"subgrid {key}: wrong exact {axis} lines")
            cell.extend((lo_ref, hi_ref))
        identity = (g["parentId"], *cell)
        o.require("I25", identity not in seen, f"subgrid {key}: duplicate parent cell")
        seen.add(identity)
        o.require("I25", max(g["divisions"].values()) > 1, f"subgrid {key}: no divided axis")
        b = g["bounds"]
        # If its center is outside a concave face, use exact cell partition
        # witnesses. A positive area cell must have some open witness inside F.
        xs, ys = set(b["u"]), set(b["v"])
        regions = o.hosts[g["surface"]]["regions"]
        for region in regions:
            for ring in [region["outline"], *region["holes"]]:
                xs.update(x for x, _ in ring if b["u"][0] < x < b["u"][1])
                ys.update(y for _, y in ring if b["v"][0] < y < b["v"][1])
        xs, ys = sorted(xs), sorted(ys)
        witnesses = [(Fraction(x+y, 2), Fraction(a+c, 2)) for x, y in zip(xs, xs[1:]) for a, c in zip(ys, ys[1:])]
        o.require("I25", any(any(_region_contains(p, r) for r in regions) for p in witnesses),
                  f"subgrid {key}: C intersection F has no positive area")


def _i33(o):
    values = []
    for h in o.hosts.values():
        values.extend(h["origin"])
        for r in h.get("regions", []):
            for ring in [r["outline"], *r["holes"]]:
                values.extend(v for point in ring for v in point)
    for t in o.timbers.values():
        g = t["geometry"]
        values.extend(g[k] for k in ("A", "B", "length", "u", "v", "centerline"))
        values.extend(g["origin"])
    for grid in o.grids.values():
        values.extend(grid["u"]+grid["v"])
    for value in values:
        o.require("I33", type(value) is int and -LIMIT <= value <= LIMIT, f"geometry is not an exact D1 integer: {value!r}")


def _identity_keys(o):
    keys = set()
    for kind in ("boundary", "placement", "column", "beam", "timber"):
        keys.update((kind, key, None) for key in o.scene["declared"][kind])
    keys.update(("placement", key, None) for key in o.scene["declared"]["derived-placement"])
    for row in o.objects.get("parameters", []):
        card = row["card"]
        keys.add(("parameter", row["id"], None))
        keys.update(("parameter-field", row["id"], field["id"]) for field in card["fields"])
    # D34 ownership is observable, but deliberately not generated in this slice.
    if any(line.startswith("owned ") for line in o.scene["lines"]):
        raise DomainGap("assembly-owned timbers are outside Z5 first generator")
    return keys


def _i70(o):
    ledger = o.raw["identity"]
    marks = ledger["marks"]
    if not ledger["active"]:
        o.require("I70", not marks, "inactive World contains identity marks")
        return
    keys = [(m["kind"], m["id"], m.get("fieldId")) for m in marks]
    o.require("I70", len(keys) == len(set(keys)) and set(keys) == _identity_keys(o), "covered-object / mark bijection failed")
    values = [m["mark"] for m in marks]
    o.require("I70", len(values) == len(set(values)), "duplicate incarnation mark")
    for m in values:
        o.require("I70", bool(_MARK.fullmatch(m)) and int(m.split(":")[-1]) <= 2**64-1, f"invalid D59 mark {m}")


def _i72(o):
    full, bare = o.dump["text"], o.raw["bare"]["text"]
    stripped = "".join(line for line in full.splitlines(keepends=True)
                       if not line.startswith("identity ") and line.rstrip("\n") != "requires identity-ledger/1")
    o.require("I72", stripped.encode() == bare.encode(), "deidentification changes nonidentity bytes")
    o.require("I72", "identity " not in bare and "requires identity-ledger/1" not in bare, "deidentified dump leaks marks")
    o.require("I72", o.dump.get("definition_sha256") == o.raw["bare"].get("definition_sha256"), "identity affects definition fingerprint")
    active = o.raw["identity"]["active"]
    o.require("I72", ("requires identity-ledger/1" in full.splitlines()) == active, "identity capability does not match World")
    rows = []
    for line in full.splitlines():
        if line.startswith("identity "):
            words = line.split()
            rows.append((words[1], int(words[2]), int(words[3]) if words[1] == "parameter-field" else None, words[-1]))
    expected = [(m["kind"], m["id"], m.get("fieldId"), m["mark"]) for m in o.raw["identity"]["marks"]]
    o.require("I72", sorted(rows, key=repr) == sorted(expected, key=repr), "dump identity rows differ from ledger")


_PREDICATES = (_i1, _i2, _i3, _i5, _i6, _i7, _i8, _i9, _i10, _i11,
               _i12, _i13, _i14, _i18, _i21, _i23, _i25, _i33, _i70, _i72)


def check_snapshot(snapshot, previous=None, event=None):
    """Validate a committed observation; report non-vacuous assertion counts.

    Required keys: dump, bare, references, objects, identity.  panel is required
    when a derived placement exists.  All values are complete bridge replies.
    event can be a string or {kind, expected}; undo/redo need expected to name
    the checkpoint to restore (not the immediately preceding modified state).
    """
    try:
        o = Observation(snapshot, previous, event)
    except DomainGap as exc:
        return {"checks": dict.fromkeys(CLAUSES, 0), "exercised": dict.fromkeys(CLAUSES, False),
                "domain_gaps": [{"clause": "schema", "detail": str(exc)}]}
    for clause, predicate in zip(CLAUSES, _PREDICATES):
        try:
            predicate(o)
        except DomainGap as exc:
            o.gap(clause, str(exc))
    # Global cardinality assertions also run on empty collections.  Keep their
    # count for diagnostics, but do not count that as feature coverage.
    exercised = {clause: bool(o.checks[clause]) for clause in CLAUSES}
    for clause in ("I1", "I9"):
        exercised[clause] = bool(o.hosts) and exercised[clause]
    # I6 can only be false where a FREE edge exists on a host that carries
    # timbers; an all-FIXED World is not coverage of this clause.
    exercised["I6"] = exercised["I6"] and any(
        "X" in fix for t in o.timbers.values()
        for region in o.hosts[t["geometry"]["surface"]]["regions"] for fix in region["fixity"])
    exercised["I10"] = bool(o.grids)
    exercised["I23"] = bool(o.grids) and exercised["I23"]
    exercised["I70"] = bool(o.raw["identity"]["active"] and o.raw["identity"]["marks"])
    exercised["I72"] = bool(o.raw["identity"]["active"] and o.raw["identity"]["marks"])
    for gap in o.gaps:
        if gap["clause"] in exercised:
            exercised[gap["clause"]] = False
    return {"checks": o.checks, "exercised": exercised, "domain_gaps": o.gaps}
