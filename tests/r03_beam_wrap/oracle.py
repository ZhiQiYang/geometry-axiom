"""Independent, partial R03 beam/explicit-face geometry witness.

This is not a framing generator or a native validator. It does not choose a
finish, attach an obstacle reference, cut F into G, infer RC fixity, or emit
members. board_back_bounds is the mapping of UNCUT input F, never effective G.
Only exact integer arithmetic is used. The module has no product dependencies.
"""
import json
import sys


LIMIT = 100000000


def _fail(code, detail):
    raise ValueError(code + ": " + detail)


def _keys(value, required, where):
    if not isinstance(value, dict):
        _fail("S2_SCHEMA", where + " must be an object")
    missing = set(required) - set(value)
    if missing:
        _fail("S2_REQUIRED_INPUT", where + " missing " + ",".join(sorted(missing)))
    extra = set(value) - set(required)
    if extra:
        _fail("S2_SCHEMA", where + " has unknown fields " + ",".join(sorted(extra)))


def _range(value, where):
    if not -LIMIT <= value <= LIMIT:
        _fail("S2_RANGE", where + " exceeds D1 integer range")
    return value


def _integer(value, where):
    if type(value) is not int:
        _fail("S2_INTEGER", where + " must be an integer, without coercion")
    return _range(value, where)


def _vector(value, size, where):
    if not isinstance(value, list) or len(value) != size:
        _fail("S2_SCHEMA", where + " has the wrong vector shape")
    return [_integer(v, where) for v in value]


def _positive(value, where, code):
    value = _integer(value, where)
    if value <= 0:
        _fail(code, where + " must be positive")
    return value


def _axis(value, where):
    v = _vector(value, 3, where)
    if sum(abs(x) for x in v) != 1:
        _fail("S2_FRAME", where + " must be a signed coordinate unit axis")
    return v


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def _project(lo, hi, origin, axis):
    # The validated signed unit axis has exactly one nonzero coordinate.
    k = next(i for i in range(3) if axis[i])
    ends = [_range((x - origin[k]) * axis[k], "projected endpoint")
            for x in (lo[k], hi[k])]
    return [min(ends), max(ends)]


def _positive_overlap(a, b):
    return max(a[0], b[0]) < min(a[1], b[1])  # S2_OPEN_INTERVAL_CONTACT


def _face_geometry(face, beam, lo, hi, timber_width):
    _keys(face, {"kind", "origin", "U", "V", "N", "side", "bounds",
                 "panel_thickness", "timber_depth", "width_axis"}, "face")
    if face["kind"] not in ("bottom", "side", "independent"):
        _fail("S2_FACE_KIND", "unknown explicit face kind")
    origin = _vector(face["origin"], 3, "face.origin")
    u, v, normal = [_axis(face[key], "face." + key) for key in ("U", "V", "N")]
    if _cross(u, v) != normal:
        _fail("S2_FRAME", "U cross V must equal N")
    side = _integer(face["side"], "face.side")
    if side not in (-1, 1):
        _fail("S2_SIDE", "structure side must be explicitly -1 or +1")
    n = [side * x for x in normal]  # S2_STRUCTURE_NORMAL
    bounds = _vector(face["bounds"], 4, "face.bounds")
    if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
        _fail("S2_FACE_RECT", "explicit design rectangle must have positive area")
    for i in range(2):
        _range(bounds[i + 2] - bounds[i], "face side length")
    t = _positive(face["panel_thickness"], "panel thickness", "S2_FACE_SIZE")
    h = _positive(face["timber_depth"], "timber depth", "S2_FACE_SIZE")
    far = _range(t + h, "combined normal interval endpoint")
    # Check every extreme of the uncut layer box; no rounded/transformed value
    # is allowed to escape D1 merely because each original scalar was in range.
    for uu in (bounds[0], bounds[2]):
        for vv in (bounds[1], bounds[3]):
            for qq in (0, far):
                for i in range(3):
                    _range(origin[i] + uu * u[i] + vv * v[i] + qq * n[i],
                           "explicit face layer world endpoint")
    if face["kind"] == "side" and normal[2] != 0:
        _fail("S2_FACE_KIND", "a declared side face must have a horizontal normal")
    width_check = None
    if face["kind"] == "bottom":
        width_axis = face["width_axis"]
        beam_axis = 0 if beam["axis"] == "x" else 1
        if width_axis not in ("u", "v") or abs(normal[2]) != 1:
            _fail("S2_WIDTH_AXIS", "a bottom width needs an explicit horizontal face axis")
        k = 0 if width_axis == "u" else 1
        selected = u if k == 0 else v
        if selected[beam_axis] != 0 or abs(selected[1 - beam_axis]) != 1:
            _fail("S2_WIDTH_AXIS", "selected bottom width axis must be transverse to the beam")
        width = bounds[k + 2] - bounds[k]
        width_check = {
            "scope": "selected_bare_bottom_only", "axis": width_axis,
            "face_width": width, "timber_width": timber_width,
            "can_fit_full_width": width >= timber_width,  # S2_SELECTED_FACE_WIDTH
            "sufficient_for_skeleton": False,
        }
    elif face["width_axis"] is not None:
        _fail("S2_WIDTH_AXIS", "only the explicitly selected bottom face receives this width observation")
    pu = _project(lo, hi, origin, u)
    pv = _project(lo, hi, origin, v)
    pq = _project(lo, hi, origin, n)
    du = min(pu[1], bounds[2]) - max(pu[0], bounds[0])
    dv = min(pv[1], bounds[3]) - max(pv[0], bounds[1])
    relation = ("interior-overlap" if du > 0 and dv > 0 else
                "touching" if du >= 0 and dv >= 0 else "separated")
    planar_interior = relation == "interior-overlap"
    back_origin = [_range(origin[i] + t * n[i], "board back origin") for i in range(3)]
    # R41's right-handed (U, sV, n) mapping of the input design rectangle F.
    # This is deliberately NOT G_timber after obstacle subtraction.
    mapped_design_bounds = ([bounds[0], bounds[1], bounds[2], bounds[3]] if side == 1 else
                            [bounds[0], -bounds[3], bounds[2], -bounds[1]])
    return {
        "projected_beam": {"u": pu, "v": pv, "q": pq},
        "planar_relation": relation,
        "board_layer": [0, t], "timber_layer": [t, far],
        "board_intersects": planar_interior and _positive_overlap(pq, [0, t]),
        "timber_intersects": planar_interior and _positive_overlap(pq, [t, far]),
        "board_back_frame": {"origin": back_origin, "U": u,
                             "V": [side * x for x in v], "N": n},
        "board_back_bounds": mapped_design_bounds,
        "stock_width_check": width_check,
    }


def evaluate(value):
    """Return only determined geometry, with all framing results still unknown.

    The beam is the explicit input of this arithmetic comparison. That does not
    create or prove a D41 typed obstacle selection or any formal World object.
    """
    _keys(value, {"schema", "room", "beam", "timber_width", "face"}, "input")
    if value["schema"] != "r03-beam-wrap-geometry/1":
        _fail("S2_SCHEMA", "unsupported input schema")
    room, beam = value["room"], value["beam"]
    _keys(room, {"min", "max"}, "room")
    rlo, rhi = _vector(room["min"], 3, "room.min"), _vector(room["max"], 3, "room.max")
    if any(rlo[i] >= rhi[i] for i in range(3)):
        _fail("S2_ROOM_AABB", "room AABB must have three positive spans")
    for i in range(3):
        _range(rhi[i] - rlo[i], "room span")
    _keys(beam, {"axis", "start", "end", "center", "width", "top", "depth"}, "beam")
    if beam["axis"] not in ("x", "y"):
        _fail("S2_BEAM_AXIS", "D14 beam axis must be x or y")
    start, end, center, top = [_integer(beam[k], "beam." + k)
                               for k in ("start", "end", "center", "top")]
    width = _positive(beam["width"], "beam.width", "S2_BEAM_SIZE")
    depth = _positive(beam["depth"], "beam.depth", "S2_BEAM_SIZE")
    if start >= end:
        _fail("S2_BEAM_SIZE", "beam start must be less than end")
    _range(end - start, "beam length")
    timber_width = _positive(value["timber_width"], "timber_width", "S2_TIMBER_SIZE")
    bottom = _range(top - depth, "beam bottom")
    lower = _range(center - width // 2, "beam negative side")
    upper = _range(center + width - width // 2, "beam positive side")  # S2_ODD_WIDTH_POSITIVE
    a = 0 if beam["axis"] == "x" else 1
    c = 1 - a
    lo, hi = [0, 0, bottom], [0, 0, top]
    lo[a], hi[a], lo[c], hi[c] = start, end, lower, upper
    beam_result = {
        "world_min": lo, "world_max": hi, "bottom": bottom,
        "room_footprint_inside": all(rlo[i] <= lo[i] and hi[i] <= rhi[i] for i in (0, 1)),
        "transverse_clearances": [_range(lower - rlo[c], "negative transverse clearance"),
                                  _range(rhi[c] - upper, "positive transverse clearance")],
    }
    face_result = (None if value["face"] is None else
                   _face_geometry(value["face"], beam, lo, hi, timber_width))
    return {
        "schema": "r03-beam-wrap-geometry-result/1", "status": "underdetermined",
        "geometry": {"beam": beam_result, "face": face_result},
        "members": None, "support_relations": None,  # S2_UNKNOWN_NOT_ZERO
        "complete_wrap": False, "product_authorized": False, "native_validated": False,
        "missing": ["complete_explicit_finish_set", "per_face_layout_and_material_sources",
                    "same_host_stop_definitions", "corner_joint_definitions"],
    }


def main():
    try:
        result = evaluate(json.load(sys.stdin))
    except (ValueError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
