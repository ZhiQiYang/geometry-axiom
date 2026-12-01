"""One test-only R03 construction pipeline, with explicit composition policy.

The immutable main Policy-A geometry engine is the sole RC framing engine.
Typed openings are transformed afterwards; they never enter its RC-hole input.
No historical oracle is imported and no template/version dispatch constructs
different worlds. Acceptance is exclusively the independent checker in api.py.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
from pathlib import Path
import types

from .contract import validate
from .geometry_helpers import (
    add_opening_frame, board_report, contact_report, intersect, old_members,
    outer_cells, projected_room, remaining,
)

REFERENCE_PATH = "geometry-core/framing-template/oracle/framing_oracle.py"
REFERENCE_SHA256 = "7aa56990aa36abab695aee816c64710ffa60974cf1880879634885259406b359"
_ENGINES = {}


def _json_safe(value):
    """Keep exact values; never turn rational geometry/evidence into floats."""
    if isinstance(value, Fraction):
        return value.numerator if value.denominator == 1 else str(value)
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError("Z2_NON_SERIALIZABLE_OUTPUT:" + type(value).__name__)


def _reference(root, r_butt):
    """Load separate namespaces so one case cannot alter another's policy.

    P182 internally uses check() to rank candidates. C11 is conditional on the
    explicit R-butt policy: omitting it when that policy is disabled changes no
    physical predicate. The external checker still rebuilds all obligations.
    """
    path = root / REFERENCE_PATH
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != REFERENCE_SHA256:
        raise ValueError("Z2_REFERENCE_BYTES_CHANGED")
    key = (str(path), r_butt)
    if key not in _ENGINES:
        module = types.ModuleType("r03_composition_policy_a_" + str(int(r_butt)))
        module.__file__ = str(path)
        exec(compile(source, str(path), "exec"), module.__dict__)
        if not r_butt:
            original_check = module.check

            def policy_check(result, parameters, _cand=False):
                return [failure for failure in original_check(result, parameters, _cand)
                        if failure.get("check") != "C11_MAIN_NOT_BUTTED"]

            module.check = policy_check
        _ENGINES[key] = module
    return _ENGINES[key]


def _g_case(case):
    start = case["layout"]["corner"].split("-")
    a = 0 if case["layout"]["lengthAlong"] == "v" else 1
    return dict(outer=deepcopy(case["room"]["outer"]),
                layout=dict(A="xy"[a], a_start=start[a], b_start=start[1-a]),
                params=dict(case["parameters"],
                            X=Fraction(case["threshold"]["num"], case["threshold"]["den"])),
                ceiling_z=case["ceiling_z"], obstacles=deepcopy(case["obstacles"]))


def _empty(case, g, diagnostics):
    return _json_safe(dict(
        schema="r03-composition-result/1", input=deepcopy(case), case=g,
        scope="research_only", product_authorized=False, status="rejected",
        diagnostics=diagnostics, members=[], panels=[], policy_a_members=[],
        seams_a=[], seams_b=[], moved_a=None, moved_b=None,
        effective_rc_room={"outer": g["outer"], "holes": []},
        layer_observations=[], requirements=[], raw_reference=None,
        reference_sha256=REFERENCE_SHA256,
        native_world_validation="not_run", structural_validation="outside_scope"))


def _preflight(case, g):
    """Reject impossible input domains before an expensive full construction."""
    diagnostics = []
    cells = outer_cells(g["outer"])
    obstacles = g["obstacles"]
    for obstacle in obstacles:
        if obstacle["type"] == "hole" and remaining([obstacle["rect"]], cells):
            diagnostics.append(dict(code="Z2_OPENING_OUTSIDE_ROOM", obstacle=obstacle["id"]))
    for i, left in enumerate(obstacles):
        for right in obstacles[i+1:]:
            if left["type"] == right["type"] and intersect(left["rect"], right["rect"]):
                if left["type"] == "column":
                    diagnostics.append(dict(code="Z2_COLUMN_XY_OVERLAP_I15",
                                            obstacles=[left["id"], right["id"]]))
                elif left["type"] == "hole":
                    diagnostics.append(dict(code="Z2_OPENING_UNION_POLICY_UNSUPPORTED",
                                            obstacles=[left["id"], right["id"]]))
    p = g["params"]
    a = 0 if g["layout"]["A"] == "x" else 1
    box = [min(v[0] for v in g["outer"]), min(v[1] for v in g["outer"]),
           max(v[0] for v in g["outer"]), max(v[1] for v in g["outer"])]
    counts = [(box[k+2] - box[k] - 1) // ((p["P"] if k == a else p["L"]) + p["gap"])
              for k in (0, 1)]
    if any(n > case["limits"]["seams_per_axis"] for n in counts):
        diagnostics.append(dict(code="Z2_SEAM_CAPACITY", counts=counts,
                                limit=case["limits"]["seams_per_axis"]))
    # Panel limits count connected material pieces after clipping. A bounding
    # rectangle estimate would wrongly reject L-shaped rooms or removed panels.
    # The seam limit bounds this enumeration; count actual panels afterwards.
    return diagnostics


def _legacy_common(raw, g, case, reference):
    """v1 is the intersection with fixed jig, not an alternate mark builder."""
    if case["policies"]["mark_mode"] != "legacy_common":
        return []
    if (len(g["outer"]) != 4 or g["obstacles"]
            or case["policies"]["seam_retreat"] != "none"
            or case["policies"]["r_butt"]):
        return [dict(code="UNSUPPORTED_LEGACY_COMMON_SCOPE")]
    p = g["params"]
    b = raw["b"]
    low, high = raw["region"].bbox[b], raw["region"].bbox[b+2]
    ends = [(low, "rc")] + [(s, "seam") for s in sorted(raw["seams_b"])] + [(high, "rc")]
    start_low = g["layout"]["b_start"] == "min"
    differences = []
    for (lo, left), (hi, right) in zip(ends, ends[1:]):
        n = max(1, (hi - lo + p["M"] - 1) // p["M"])
        step = (hi - lo + n - 1) // n
        if left == right == "seam":
            anchor, sign = (lo, 1) if start_low else (hi, -1)
        elif left == "seam":
            anchor, sign = lo, 1
        elif right == "seam":
            anchor, sign = hi, -1
        else:
            anchor, sign = (lo, 1) if start_low else (hi, -1)
        legacy = sorted(anchor + sign * step * j for j in range(1, n))
        fixed = reference.jig_marks(lo, left, hi, right, start_low, p["M"], p["w"],
                                    p["w"] // 2, p["w"] - p["w"] // 2)
        if legacy != fixed:
            differences.append(dict(span=[lo, hi], legacy=legacy, fixed_jig=fixed))
    return [dict(code="POLICY_LEGACY_COMMON_CONFLICT", spans=differences)] if differences else []


def _retreat_required(raw, g, case, reference):
    """The released 'none' domain rejects layouts needing an FT02 move.

    Merely switching off motion could otherwise rescue the old domain by a
    main push/doubling. These expectation functions inspect the input outer
    edges; they do not build a second framing candidate or trust moved flags.
    """
    if case["policies"]["seam_retreat"] != "none":
        return []
    p, a, b, layout = g["params"], raw["a"], raw["b"], g["layout"]
    outer = reference.Region(raw["region"].rings[0], [])
    box = raw["region"].bbox
    expected_a = reference.expected_seam_positions(box[a], box[a+2], layout["a_start"],
                                                   p["P"], p["gap"], p["w"], outer, a)
    expected_b = reference.expected_seam_positions(box[b], box[b+2], layout["b_start"],
                                                   p["L"], p["gap"], p["w"], outer, b)
    expected_b = reference.expected_seam_retreat(expected_b, outer, a, b,
                                                layout["b_start"], box[b], box[b+2], p)
    changes = [dict(axis=axis, original=list(raw["seams_"+axis]), required=required)
               for axis, required in (("a", expected_a), ("b", expected_b))
               if list(raw["seams_"+axis]) != list(required)]
    return [dict(code="POLICY_SEAM_RETREAT_REQUIRED", axes=changes)] if changes else []


def construct(case, root=None):
    """Construct one complete research candidate; checker decides validity.

    Scalar/schema errors raise ValueError. Unsupported capabilities and geometric
    conflicts return named rejections with complete diagnostic candidate data.
    """
    case = validate(case)
    g = _g_case(case)
    preflight = _preflight(case, g)
    if preflight:
        return _empty(case, g, preflight)
    root = Path(root).resolve() if root is not None else Path(__file__).resolve().parents[2]
    p, z = g["params"], g["ceiling_z"]
    board_layer, wood_layer = [z, z+p["t"]], [z+p["t"], z+p["t"]+p["h"]]
    diagnostics, requirements, observations = [], [], []
    columns, board_rc, wood_columns = [], [], []
    cells = outer_cells(g["outer"])
    holes = sorted((o for o in g["obstacles"] if o["type"] == "hole"), key=lambda o: o["id"])
    for obstacle in sorted(g["obstacles"], key=lambda o: o["id"]):
        if obstacle["type"] == "hole":
            requirements.append(dict(obstacle=obstacle["id"], kind="opening_classification",
                                     source=obstacle["classification_source"], adoption="candidate_G1"))
            if case["policies"]["opening_rule"] == "reject":
                diagnostics.append(dict(code="UNSUPPORTED_OPENING_POLICY", obstacle=obstacle["id"]))
            if obstacle["subtype"] == "loaded_equipment":
                suspension = obstacle.get("suspension")
                complete = bool(suspension and suspension["source"] and suspension["anchors"])
                requirements.append(dict(obstacle=obstacle["id"], kind="independent_suspension",
                                         declaration_present=complete, details=deepcopy(suspension),
                                         structural_verified=False))
                diagnostics.append(dict(code="UNSUPPORTED_EQUIPMENT_CAPABILITY", obstacle=obstacle["id"]))
                if not complete:
                    diagnostics.append(dict(code="G_EQUIPMENT_INDEPENDENT_SUSPENSION_REQUIRED",
                                            obstacle=obstacle["id"]))
            continue
        area = any(intersect(obstacle["rect"], cell) for cell in cells)
        board = bool(area and max(board_layer[0], obstacle["bottom_z"]) < min(board_layer[1], obstacle["top_z"]))
        wood = bool(area and max(wood_layer[0], obstacle["bottom_z"]) < min(wood_layer[1], obstacle["top_z"]))
        observations.append(dict(id=obstacle["id"], type=obstacle["type"], plan_positive_area=area,
                                 board_intersection=board, frame_intersection=wood))
        if board:
            board_rc.append(obstacle)
        if wood and obstacle["type"] == "column":
            wood_columns.append(obstacle)
        if obstacle["type"] == "beam":
            if board or wood:
                diagnostics.append(dict(code="UNSUPPORTED_FLAT_BEAM_INTERSECTION", obstacle=obstacle["id"],
                                        board=board, frame=wood, below_limit=obstacle["bottom_z"]-p["t"]-p["h"],
                                        required_drop=max(0, z-(obstacle["bottom_z"]-p["t"]-p["h"]))))
        elif board and wood:
            columns.append(obstacle)
        elif board or wood:
            diagnostics.append(dict(code="UNSUPPORTED_PARTIAL_LAYER_COLUMN", obstacle=obstacle["id"],
                                    board=board, frame=wood))
    try:
        room = projected_room(g["outer"], columns)
    except ValueError as exc:
        return _empty(case, g, diagnostics + [dict(code="UNSUPPORTED_RC_DOMAIN", reason=str(exc))])

    reference = _reference(root, case["policies"]["r_butt"])
    switches = set()
    if case["policies"]["seam_retreat"] == "none":
        # FT02 has three distinct entry points. All must be disabled together.
        switches.update(("no_sliver", "no_seam_retreat", "no_main_band_depth"))
    if not case["policies"]["r_butt"]:
        switches.add("no_r_butt")
    # All stored coordinates are D1 integers. For integer depth d,
    # d >= num/den iff d >= ceil(num/den). This exact lattice restriction avoids
    # inventing fractional timber positions; reports/checker retain original X.
    construction_p = dict(p, X=(p["X"].numerator+p["X"].denominator-1)//p["X"].denominator)
    raw = reference.build(room, g["layout"], construction_p, mut=frozenset(switches))
    for conflict in raw["conflicts"]:
        diagnostics.append(dict(code="Z2_REFERENCE_CONFLICT", detail=deepcopy(conflict)))
    for limitation in raw["core_limits"]:
        diagnostics.append(dict(code="Z2_REFERENCE_CORE_LIMIT", detail=deepcopy(limitation)))
    diagnostics.extend(_retreat_required(raw, g, case, reference))
    diagnostics.extend(_legacy_common(raw, g, case, reference))
    members = old_members(raw, reference, *wood_layer)
    baseline = deepcopy(members)
    next_id = max((m["id"] for m in members), default=-1) + 1
    if case["policies"]["opening_rule"] == "g_research":
        for opening in holes:
            if opening["subtype"] != "light_recessed":
                members, next_id = add_opening_frame(members, opening, raw["a"], p,
                                                     next_id, diagnostics)
    panels = board_report(g, raw["seams_a"], raw["seams_b"], members, board_rc)
    for opening in holes:
        if opening["subtype"] != "light_recessed":
            continue
        r = opening["rect"]
        owners = [panel for panel in panels if panel["nominal"][0] < r[0] < r[2] < panel["nominal"][2]
                  and panel["nominal"][1] < r[1] < r[3] < panel["nominal"][3]]
        outer_touch = any(max(min(s[0], t[0]), r[0]) <= min(max(s[0], t[0]), r[2])
                          and max(min(s[1], t[1]), r[1]) <= min(max(s[1], t[1]), r[3])
                          for s, t in zip(g["outer"], g["outer"][1:]+g["outer"][:1]))
        cut_touch = any(max(r[0], o["rect"][0]) <= min(r[2], o["rect"][2])
                        and max(r[1], o["rect"][1]) <= min(r[3], o["rect"][3])
                        for o in board_rc+[h for h in holes if h["id"] != opening["id"]])
        if outer_touch or cut_touch:
            diagnostics.append(dict(code="G_LIGHT_TOUCHES_EXISTING_BOUNDARY", obstacle=opening["id"]))
        if len(owners) != 1 or any(intersect(r, m["rect"]) for m in members) or any(intersect(r, c["rect"]) for c in columns):
            diagnostics.append(dict(code="G_LIGHT_CUT_NOT_IN_ONE_CLEAR_BOARD", obstacle=opening["id"]))
    contact_report(g, members, wood_columns)
    if len(members) > case["limits"]["members"]:
        diagnostics.append(dict(code="Z2_MEMBER_CAPACITY", count=len(members), limit=case["limits"]["members"]))
    panel_pieces = sum(len(panel["components"]) for panel in panels)
    if panel_pieces > case["limits"]["panels"]:
        diagnostics.append(dict(code="Z2_PANEL_CAPACITY", count=panel_pieces, limit=case["limits"]["panels"]))
    raw_reference = {key: deepcopy(value) for key, value in raw.items() if key != "region"}
    raw_reference["region"] = dict(outer=deepcopy(room["outer"]), holes=deepcopy(room["holes"]))
    return _json_safe(dict(
        schema="r03-composition-result/1", input=deepcopy(case), case=g,
        scope="research_only", product_authorized=False,
        status="rejected" if diagnostics else "candidate", diagnostics=diagnostics,
        reference_sha256=REFERENCE_SHA256, reference_switches=sorted(switches),
        exact_threshold=deepcopy(case["threshold"]),
        integer_lattice_bearing_minimum=construction_p["X"],
        members=members, policy_a_members=baseline, panels=panels,
        seams_a=list(raw["seams_a"]), seams_b=list(raw["seams_b"]),
        moved_a=raw["moved_a"], moved_b=raw["moved_b"],
        effective_rc_room=room, raw_reference=raw_reference,
        requirements=requirements, layer_observations=observations,
        native_world_validation="not_run", structural_validation="outside_scope"))
