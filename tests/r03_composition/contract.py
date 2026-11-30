"""Explicit scalar/input contract; contains no framing or output construction.

All dimensions are integer millimetres on the existing D1 lattice. X retains
its exact positive rational value. Research capability is never product consent.
"""
from copy import deepcopy

SCHEMA = "r03-composition/1"
D1 = 100_000_000
HARD_LIMITS = {"members": 512, "panels": 4225, "seams_per_axis": 64}
TOP_FIELDS = {"schema", "room", "obstacles", "ceiling_z", "parameters",
              "threshold", "layout", "policies", "limits"}
PARAMETERS = {"P", "L", "gap", "w", "h", "t", "M", "min_piece"}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def integer(value, bound=D1):
    return type(value) is int and abs(value) <= bound


def rectangle(value):
    return (isinstance(value, list) and len(value) == 4
            and all(integer(x) for x in value)
            and value[0] < value[2] and value[1] < value[3])


def validate(case):
    """Return an independent copy; do not supply missing facts or upgrade input."""
    require(isinstance(case, dict) and set(case) == TOP_FIELDS, "Z2_INPUT_FIELDS")
    require(case["schema"] == SCHEMA, "Z2_SCHEMA_VERSION")
    room = case["room"]
    require(isinstance(room, dict) and set(room) == {"outer"}, "Z2_ROOM_FIELDS")
    ring = room["outer"]
    require(isinstance(ring, list) and 4 <= len(ring) <= 256, "Z2_ROOM_VERTICES")
    require(all(isinstance(p, list) and len(p) == 2 and all(integer(x) for x in p)
                for p in ring), "Z2_INTEGER_ROOM")
    edges = list(zip(ring, ring[1:] + ring[:1]))
    require(all((p[0] == q[0]) != (p[1] == q[1]) for p, q in edges),
            "Z2_ORTHOGONAL_NONZERO_EDGE")
    for i, (p, q) in enumerate(edges):
        u, v = edges[(i + 1) % len(edges)]
        if (p[0] == q[0]) == (u[0] == v[0]):
            require((q[0]-p[0])*(v[0]-u[0]) + (q[1]-p[1])*(v[1]-u[1]) > 0,
                    "Z2_ADJACENT_BACKTRACK")
        for j in range(i + 1, len(edges)):
            if j in ((i + 1) % len(edges), (i - 1) % len(edges)):
                continue
            s, t = edges[j]
            crosses = (max(min(p[0], q[0]), min(s[0], t[0])) <=
                       min(max(p[0], q[0]), max(s[0], t[0])) and
                       max(min(p[1], q[1]), min(s[1], t[1])) <=
                       min(max(p[1], q[1]), max(s[1], t[1])))
            require(not crosses, "Z2_SIMPLE_ROOM")
    require(sum(p[0]*q[1]-q[0]*p[1] for p, q in edges) != 0, "Z2_ROOM_AREA")
    p = case["parameters"]
    require(isinstance(p, dict) and set(p) == PARAMETERS, "Z2_PARAMETER_FIELDS")
    require(all(integer(v) and (v >= 0 if k == "gap" else v > 0)
                for k, v in p.items()), "Z2_POSITIVE_DIMENSIONS")
    require(p["w"] <= p["M"] and p["min_piece"] >= p["w"], "Z2_PARAMETER_GEOMETRY")
    require(integer(case["ceiling_z"]) and integer(case["ceiling_z"] + p["t"] + p["h"]),
            "Z2_LAYER_RANGE")
    x = case["threshold"]
    require(isinstance(x, dict) and set(x) == {"num", "den"}
            and all(integer(v, 2**63-1) and v > 0 for v in x.values()),
            "Z2_EXACT_THRESHOLD")
    require(x["num"] <= p["w"] * x["den"], "Z2_THRESHOLD_WITHIN_WIDTH")
    layout = case["layout"]
    require(isinstance(layout, dict) and set(layout) == {"corner", "lengthAlong"}
            and layout["corner"] in ("min-min", "max-min", "min-max", "max-max")
            and layout["lengthAlong"] in ("u", "v"), "Z2_LAYOUT")
    policies = case["policies"]
    require(isinstance(policies, dict) and set(policies) ==
            {"seam_retreat", "r_butt", "mark_mode", "opening_rule"}, "Z2_POLICY_FIELDS")
    require(policies["seam_retreat"] in ("none", "ft02")
            and type(policies["r_butt"]) is bool
            and policies["mark_mode"] in ("fixed_jig", "legacy_common")
            and policies["opening_rule"] in ("reject", "g_research"), "Z2_EXPLICIT_POLICIES")
    limits = case["limits"]
    require(isinstance(limits, dict) and set(limits) == set(HARD_LIMITS)
            and all(type(v) is int and 0 < v <= HARD_LIMITS[k] for k, v in limits.items()),
            "Z2_CAPACITY_CONTRACT")
    obstacles = case["obstacles"]
    require(isinstance(obstacles, list) and len(obstacles) <= 64, "Z2_OBSTACLES")
    ids = set()
    for o in obstacles:
        require(isinstance(o, dict) and isinstance(o.get("id"), str)
                and 0 < len(o["id"]) <= 128 and o["id"] not in ids, "Z2_OBSTACLE_ID")
        ids.add(o["id"])
        require(o.get("type") in ("hole", "column", "beam"), "Z2_OBSTACLE_TYPE")
        require(rectangle(o.get("rect")), "Z2_OBSTACLE_RECT")
        if o["type"] == "hole":
            required = {"id", "type", "subtype", "rect", "classification_source"}
            require(required <= set(o) <= required | {"suspension"}, "Z2_OPENING_FIELDS")
            require(o["subtype"] in ("light_recessed", "large_opening", "loaded_equipment")
                    and isinstance(o["classification_source"], str)
                    and bool(o["classification_source"].strip()), "Z2_OPENING_CLASSIFICATION")
            if "suspension" in o:
                s = o["suspension"]
                require(o["subtype"] == "loaded_equipment" and isinstance(s, dict)
                        and set(s) == {"source", "anchors"} and isinstance(s["source"], str)
                        and bool(s["source"].strip()) and isinstance(s["anchors"], list)
                        and bool(s["anchors"]), "Z2_SUSPENSION_INPUT")
                anchor_ids = set()
                for anchor in s["anchors"]:
                    require(isinstance(anchor, dict) and {"id", "source"} <= set(anchor)
                            <= {"id", "source", "rect"}
                            and all(isinstance(anchor[k], str) and anchor[k].strip() for k in ("id", "source"))
                            and anchor["id"] not in anchor_ids
                            and ("rect" not in anchor or rectangle(anchor["rect"])), "Z2_ANCHOR_INPUT")
                    anchor_ids.add(anchor["id"])
        else:
            require(set(o) == {"id", "type", "rect", "bottom_z", "top_z"}
                    and integer(o["bottom_z"]) and integer(o["top_z"])
                    and o["bottom_z"] < o["top_z"], "Z2_RC_LAYER_INPUT")
    return deepcopy(case)
