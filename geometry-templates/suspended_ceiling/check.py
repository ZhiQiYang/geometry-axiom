"""Independent relational checks for the finite Z6 coordination model.

This module imports neither the constructor nor the geometry kernel.  It checks
interval incidence, coverage, panel footprints and suspension inequalities from
the supplied input and output.  It does not reconstruct a particular hanger
schedule, certify joint fabrication, or infer structural capacity.
"""

import hashlib
import json


_COORDINATE_LIMIT = 100_000_000


def _ints(value, count):
    return (isinstance(value, (list, tuple)) and len(value) == count
            and all(type(item) is int for item in value))


def _fields(value, names):
    return isinstance(value, dict) and all(name in value for name in names)


def _positive_fields(value, names):
    return (_fields(value, names)
            and all(type(value[name]) is int and value[name] > 0
                    for name in names))


def _id(value):
    return type(value) is str and bool(value)


def _input_shape(spec):
    if not _fields(spec, ("schema", "room", "module", "grid_origin", "tee",
                          "trim", "panel", "suspension")):
        return False
    if set(spec) != {"schema", "room", "module", "grid_origin", "tee", "trim", "panel", "suspension"}:
        return False
    contracts = {"room": {"width", "depth", "origin"},
                 "tee": {"flange", "web", "height", "flange_thickness"},
                 "trim": {"leg", "height", "thickness"},
                 "panel": {"size", "inset", "thickness", "min_bearing"},
                 "suspension": {"first", "max_spacing", "max_end", "drop"}}
    if any(type(spec[key]) is not dict or set(spec[key]) != names for key, names in contracts.items()):
        return False
    room, tee, trim = spec["room"], spec["tee"], spec["trim"]
    panel, hanging = spec["panel"], spec["suspension"]
    if not (spec["schema"] == "suspended-ceiling-research/1"
            and _positive_fields(room, ("width", "depth"))
            and _ints(room.get("origin"), 3)
            and _ints(spec["module"], 2)
            and tuple(spec["module"]) in ((600, 600), (1200, 600))
            and _ints(spec["grid_origin"], 2)
            and _positive_fields(tee, ("flange", "web", "height", "flange_thickness"))
            and _positive_fields(trim, ("leg", "height", "thickness"))
            and _positive_fields(panel, ("thickness", "min_bearing"))
            and _ints(panel.get("size"), 2)
            and _ints(panel.get("inset"), 2)
            and _positive_fields(hanging, ("first", "max_spacing", "max_end", "drop"))):
        return False
    if (tee["flange"] % 2 or tee["web"] % 2
            or not tee["web"] < tee["flange"]
            or not tee["flange_thickness"] < tee["height"]
            or not trim["thickness"] < min(trim["leg"], trim["height"])):
        return False
    for axis in (0, 1):
        if not (0 < spec["grid_origin"][axis] <= spec["module"][axis]
                and 0 < panel["size"][axis] < spec["module"][axis]
                and 0 <= panel["inset"][axis]
                <= spec["module"][axis] - panel["size"][axis]):
            return False
    # Input version 1 is closed; dimensions retain their D1 units and bounds.
    dimensions = [room["width"], room["depth"],
                  *(tee[name] for name in ("flange", "web", "height", "flange_thickness")),
                  *(trim[name] for name in ("leg", "height", "thickness")),
                  *panel["size"], *panel["inset"], panel["thickness"], panel["min_bearing"],
                  *(hanging[name] for name in ("first", "max_spacing", "max_end", "drop"))]
    if any(value > _COORDINATE_LIMIT for value in dimensions):
        return False
    if any(abs(value) > _COORDINATE_LIMIT for value in room["origin"]):
        return False
    return (hanging["first"] <= hanging["max_end"]
            and hanging["first"] < room["depth"])


def _member_shape(member):
    return (_fields(member, ("id", "kind", "axis", "a", "b", "length", "profile",
                             "world_a", "world_b"))
            and _id(member["id"])
            and member["kind"] in ("main", "cross", "secondary", "perimeter")
            and member["axis"] in ("x", "y")
            and _ints(member["a"], 2) and _ints(member["b"], 2)
            and type(member["length"]) is int
            and _ints(member["world_a"], 3) and _ints(member["world_b"], 3)
            and member["profile"] in ("tee", "trim"))


def _panel_shape(panel):
    sides = ("west", "east", "south", "north")
    return (_fields(panel, ("id", "cell", "bounds", "size", "supports", "bearings",
                            "fixing", "thickness"))
            and _id(panel["id"])
            and _ints(panel["cell"], 4) and _ints(panel["bounds"], 4)
            and _ints(panel["size"], 2)
            and _fields(panel["supports"], sides)
            and set(panel["supports"]) == set(sides)
            and all(_id(panel["supports"][side]) for side in sides)
            and _fields(panel["bearings"], sides)
            and set(panel["bearings"]) == set(sides)
            and all(type(panel["bearings"][side]) is int for side in sides)
            and type(panel["fixing"]) is str
            and type(panel["thickness"]) is int)


def _hanger_shape(hanger):
    return (_fields(hanger, ("id", "member", "at", "lower", "upper", "length"))
            and _id(hanger["id"]) and _id(hanger["member"])
            and _ints(hanger["at"], 2)
            and _ints(hanger["lower"], 3) and _ints(hanger["upper"], 3)
            and type(hanger["length"]) is int)


def _line(member):
    """(axis, constant coordinate, interval start, interval end)."""
    along = 0 if member["axis"] == "x" else 1
    across = 1 - along
    return (along, member["a"][across],
            min(member["a"][along], member["b"][along]),
            max(member["a"][along], member["b"][along]))


def _lattice(lines, extent, first, pitch):
    """Recognize a bounded lattice by local spacing and its two boundary gaps."""
    if (not isinstance(lines, (list, tuple)) or len(lines) < 2
            or any(type(x) is not int for x in lines)
            or lines[0] != 0 or lines[-1] != extent
            or any(a >= b for a, b in zip(lines, lines[1:]))):
        return False
    inside = lines[1:-1]
    if not inside:
        return extent <= first
    return (inside[0] == first and inside[-1] + pitch >= extent
            and all(b - a == pitch for a, b in zip(inside, inside[1:])))


def _world_box_in_range(origin, lower, upper):
    return all(-_COORDINATE_LIMIT <= origin[axis] + lower[axis]
               <= origin[axis] + upper[axis] <= _COORDINATE_LIMIT
               for axis in (0, 1, 2))


def check(spec, layout):
    """Return named violations; an empty list means this finite model passed.

    Shape errors are reported before relational checks.  Alternate list orders
    and any hanger arrangement satisfying the explicit inequalities are valid;
    this is deliberately not a second implementation of the construction loop.
    """
    if not _input_shape(spec):
        return ["Z6_INPUT_SCHEMA: unsupported or malformed research input"]
    try:
        content = json.dumps(spec, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, OverflowError, RecursionError, UnicodeEncodeError):
        return ["Z6_INPUT_SCHEMA: input must have a finite canonical JSON representation"]
    input_digest = hashlib.sha256(content).hexdigest()
    if (not _fields(layout, ("schema", "spec_digest", "grid", "members", "panels", "hangers"))
            or layout["schema"] != "suspended-ceiling-layout/1"
            or not _fields(layout["grid"], ("x", "y", "main_x"))
            or any(type(layout[name]) is not list for name in ("members", "panels", "hangers"))):
        return ["Z6_OUTPUT_SCHEMA: layout containers"]
    if type(layout["spec_digest"]) is not str or layout["spec_digest"] != input_digest:
        return ["Z6_SPEC_DIGEST: layout does not identify the supplied canonical input"]
    if 2 * (len(layout["members"]) + len(layout["panels"])) > 512 or len(layout["hangers"]) > 512:
        return ["Z6_CAPACITY: research profile permits at most 512 geometry nodes and 512 hangers"]
    for name, predicate in (("members", _member_shape), ("panels", _panel_shape),
                            ("hangers", _hanger_shape)):
        for index, record in enumerate(layout[name]):
            if not predicate(record):
                return [f"Z6_OUTPUT_SCHEMA: {name}[{index}]"]

    errors = []

    def fail(code, detail):
        errors.append(code + ": " + detail)

    width, depth = spec["room"]["width"], spec["room"]["depth"]
    origin = spec["room"]["origin"]
    xs, ys, mains = (layout["grid"][name] for name in ("x", "y", "main_x"))
    if not (_lattice(xs, width, spec["grid_origin"][0], spec["module"][0])
            and _lattice(ys, depth, spec["grid_origin"][1], spec["module"][1])):
        return ["Z6_GRID: missing, shifted, duplicated or extra grid line"]
    minimum_span = 2 * max(spec["tee"]["flange"] // 2, spec["trim"]["leg"])
    if any(b - a <= minimum_span for values in (xs, ys) for a, b in zip(values, values[1:])):
        return ["Z6_SCOPE: every cell span must exceed twice the maximum support foot"]
    if (not isinstance(mains, (tuple, list)) or not mains
            or any(type(x) is not int for x in mains)
            or mains[0] != spec["grid_origin"][0]
            or mains[-1] + 1200 < width
            or any(x not in xs[1:-1] for x in mains)
            or any(b - a != 1200 for a, b in zip(mains, mains[1:]))):
        return ["Z6_MAIN_GRID: main runners must occupy the declared 1200 mm lattice"]

    all_ids = [record["id"] for name in ("members", "panels", "hangers")
               for record in layout[name]]
    if len(all_ids) != len(set(all_ids)):
        fail("Z6_IDENTITY", "duplicate object identity")
    members = layout["members"]
    member_by_id = {member["id"]: member for member in members}
    lines = {member["id"]: _line(member) for member in members}
    x_pairs, y_pairs = set(zip(xs, xs[1:])), set(zip(ys, ys[1:]))
    main_boundaries = [0, *mains, width]
    main_pairs = set(zip(main_boundaries, main_boundaries[1:]))
    expected_members = (4 + len(mains) + (len(ys) - 2) * (len(mains) + 1)
                        + (len(xs) - 2 - len(mains)) * (len(ys) - 1))
    expected_panels = (len(xs) - 1) * (len(ys) - 1)
    if 2 * (expected_members + expected_panels) > 512:
        fail("Z6_CAPACITY", "complete lattice needs more than 512 geometry nodes")
    if len(members) != expected_members:
        fail("Z6_MEMBER_COVERAGE", "member count disagrees with lattice incidence")

    for member in members:
        identity = member["id"]
        axis, fixed, start, end = lines[identity]
        along = axis
        if (member["a"][1 - along] != member["b"][1 - along]
                or start == end or member["length"] != end - start
                or any(not 0 <= point[0] <= width or not 0 <= point[1] <= depth
                       for point in (member["a"], member["b"]))):
            fail("Z6_MEMBER_GEOMETRY", identity)
        for local_name, world_name in (("a", "world_a"), ("b", "world_b")):
            point = member[local_name]
            expected = [origin[0] + point[0], origin[1] + point[1], origin[2]]
            if list(member[world_name]) != expected or any(abs(x) > 100_000_000 for x in expected):
                fail("Z6_WORLD", identity + "/" + world_name)
        kind = member["kind"]
        if kind == "main":
            valid = axis == 1 and fixed in mains and (start, end) == (0, depth)
        elif kind == "cross":
            valid = axis == 0 and fixed in ys[1:-1] and (start, end) in main_pairs
        elif kind == "secondary":
            valid = (axis == 1 and spec["module"][0] == 600
                     and fixed in xs[1:-1] and fixed not in mains
                     and (start, end) in y_pairs)
        else:
            valid = ((axis == 0 and fixed in (0, depth) and (start, end) == (0, width))
                     or (axis == 1 and fixed in (0, width) and (start, end) == (0, depth)))
        if not valid or member["profile"] != ("trim" if kind == "perimeter" else "tee"):
            fail("Z6_MEMBER_ROLE", identity)
        lower, upper = [0, 0, 0], [0, 0, 0]
        lower[axis], upper[axis] = start, end
        if member["profile"] == "tee":
            lower[1 - axis] = fixed - spec["tee"]["flange"] // 2
            upper[1 - axis] = fixed + spec["tee"]["flange"] // 2
            lower[2] = -spec["tee"]["flange_thickness"]
            upper[2] = spec["tee"]["height"] - spec["tee"]["flange_thickness"]
        else:
            lower[1 - axis] = fixed if fixed == 0 else fixed - spec["trim"]["leg"]
            upper[1 - axis] = fixed + spec["trim"]["leg"] if fixed == 0 else fixed
            lower[2] = -spec["trim"]["thickness"]
            upper[2] = spec["trim"]["height"] - spec["trim"]["thickness"]
        if not _world_box_in_range(origin, lower, upper):
            fail("Z6_WORLD", identity + "/profile-bounds")
    actual_mains = [member["a"][0] for member in members if member["kind"] == "main"]
    if sorted(actual_mains) != list(mains):
        fail("Z6_MEMBER_COVERAGE", "main runner identity/position coverage")
    for index, first in enumerate(members):
        a = lines[first["id"]]
        for second in members[index + 1:]:
            b = lines[second["id"]]
            if a[:2] == b[:2] and max(a[2], b[2]) < min(a[3], b[3]):
                fail("Z6_MEMBER_OVERLAP", first["id"] + "/" + second["id"])

    cells = set()
    panel_bounds = []
    panel_spec = spec["panel"]
    insets = {"west": panel_spec["inset"][0], "south": panel_spec["inset"][1],
              "east": spec["module"][0] - panel_spec["size"][0] - panel_spec["inset"][0],
              "north": spec["module"][1] - panel_spec["size"][1] - panel_spec["inset"][1]}
    if len(layout["panels"]) != (len(xs) - 1) * (len(ys) - 1):
        fail("Z6_PANEL_COVERAGE", "one panel is required in every cell")
    for panel in layout["panels"]:
        identity = panel["id"]
        x0, y0, x1, y1 = panel["cell"]
        cell = tuple(panel["cell"])
        if (x0, x1) not in x_pairs or (y0, y1) not in y_pairs or cell in cells:
            fail("Z6_PANEL_COVERAGE", identity)
        cells.add(cell)
        left, bottom, right, top = panel["bounds"]
        actual_insets = {"west": left - x0, "east": x1 - right,
                         "south": bottom - y0, "north": y1 - top}
        if (actual_insets != insets or list(panel["size"]) != [right - left, top - bottom]
                or not 0 <= left < right <= width or not 0 <= bottom < top <= depth
                or panel["thickness"] != panel_spec["thickness"]):
            fail("Z6_PANEL_NET", identity)
        if panel["fixing"] != "lay-in":
            fail("Z6_FIXING", identity)
        if not _world_box_in_range(origin, (left, bottom, 0),
                                   (right, top, panel["thickness"])):
            fail("Z6_WORLD", identity + "/panel-bounds")
        panel_bounds.append((identity, (left, bottom, right, top)))
        sides = {"west": (1, x0, y0, y1), "east": (1, x1, y0, y1),
                 "south": (0, y0, x0, x1), "north": (0, y1, x0, x1)}
        for side, edge in sides.items():
            eligible = [member for member in members
                        if lines[member["id"]][:2] == edge[:2]
                        and lines[member["id"]][2] <= edge[2]
                        and lines[member["id"]][3] >= edge[3]]
            if len(eligible) != 1 or eligible[0]["id"] != panel["supports"][side]:
                fail("Z6_PANEL_SUPPORT", identity + "/" + side)
                continue
            support = eligible[0]
            at_wall = ((side == "west" and x0 == 0) or (side == "east" and x1 == width)
                       or (side == "south" and y0 == 0) or (side == "north" and y1 == depth))
            if (support["kind"] == "perimeter") != at_wall:
                fail("Z6_PANEL_SUPPORT", identity + "/" + side + "/role")
            foot = spec["trim"]["leg"] if at_wall else spec["tee"]["flange"] // 2
            web = spec["trim"]["thickness"] if at_wall else spec["tee"]["web"] // 2
            low, high = (left, right) if side in ("west", "east") else (bottom, top)
            line = edge[1]
            support_low, support_high = ((line, line + foot) if side in ("west", "south")
                                         else (line - foot, line))
            bearing = max(0, min(high, support_high) - max(low, support_low))
            if (panel["bearings"][side] != bearing or bearing < panel_spec["min_bearing"]
                    or actual_insets[side] < web):
                fail("Z6_PANEL_BEARING", identity + "/" + side)
    for index, (first_id, first) in enumerate(panel_bounds):
        for second_id, second in panel_bounds[index + 1:]:
            if (max(first[0], second[0]) < min(first[2], second[2])
                    and max(first[1], second[1]) < min(first[3], second[3])):
                fail("Z6_PANEL_OVERLAP", first_id + "/" + second_id)

    suspension = spec["suspension"]
    hanger_positions = {}
    seen_points = set()
    for hanger in layout["hangers"]:
        identity = hanger["id"]
        u, v = hanger["at"]
        member = member_by_id.get(hanger["member"])
        if (member is None or member["kind"] != "main"
                or u != member["a"][0] or not 0 < v < depth):
            fail("Z6_HANGER_ATTACHMENT", identity)
        if (u, v) in seen_points:
            fail("Z6_HANGER_DUPLICATE", identity)
        seen_points.add((u, v))
        hanger_positions.setdefault(hanger["member"], []).append(v)
        lower = [origin[0] + u, origin[1] + v,
                 origin[2] + spec["tee"]["height"] - spec["tee"]["flange_thickness"]]
        upper = [lower[0], lower[1], lower[2] + suspension["drop"]]
        if (list(hanger["lower"]) != lower or list(hanger["upper"]) != upper
                or hanger["length"] != suspension["drop"]
                or any(abs(x) > 100_000_000 for x in lower + upper)):
            fail("Z6_WORLD", identity + "/hanger")
    for member in members:
        if member["kind"] != "main":
            continue
        positions = sorted(hanger_positions.get(member["id"], []))
        if (not positions or positions[0] > suspension["max_end"]
                or depth - positions[-1] > suspension["max_end"]
                or any(b - a > suspension["max_spacing"] for a, b in zip(positions, positions[1:]))):
            fail("Z6_HANGER_SPACING", member["id"])
    return errors
