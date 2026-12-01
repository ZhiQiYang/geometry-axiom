"""Ordered, field-complete comparisons with immutable R03 source witnesses.

This module does not construct unified geometry.  A caller supplies the new
constructor; every legacy module is loaded in a separate module namespace.
Historical acceptance and current physical validation are reported separately:
the old short-gap bridge exception is not an R43 approval.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
LEGACY = HERE / "legacy"
REFERENCE_ROOT = LEGACY / "repo"
REFERENCE_PATH = "geometry-core/framing-template/oracle/framing_oracle.py"
_MODULES = {}
KINDS = ("boundary", "main", "rc_parallel", "secondary:mark", "secondary:seam")
CORNERS = ("min-min", "max-min", "min-max", "max-max")


def json_value(value):
    """Only serialization conversion; never round or sort material rows."""
    if isinstance(value, Fraction):
        return value.numerator if value.denominator == 1 else {"num": value.numerator, "den": value.denominator}
    if isinstance(value, dict):
        return {key: json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    return value


def canonical(value):
    return json.dumps(json_value(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def verify_sources():
    manifest = json.loads((LEGACY / "manifest.json").read_text(encoding="utf-8"))
    records = []
    for row in manifest["files"]:
        data = (LEGACY / row["path"]).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if len(data) != row["bytes"] or actual != row["sha256"]:
            raise AssertionError("R03_COMPOSITION_REFERENCE_BYTES_CHANGED: " + row["path"])
        records.append(dict(path=row["path"], bytes=len(data), sha256=actual, sources=row["sources"]))
    return records


def _module(name, path):
    if name not in _MODULES:
        spec = importlib.util.spec_from_file_location("r03_composition_immutable_" + name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MODULES[name] = module
    return _MODULES[name]


def references():
    verify_sources()
    return dict(
        main=_module("main", REFERENCE_ROOT / REFERENCE_PATH),
        notch=_module("notch", REFERENCE_ROOT / "tests/diagnostics/r03_notch_oracle.py"),
        butt=_module("butt", REFERENCE_ROOT / "tests/diagnostics/r03_retreat_oracle.py"),
        g=_module("g", LEGACY / "g/obstacle_oracle.py"),
        g_check=_module("g_check", LEGACY / "g/obstacle_check.py"),
        fixtures=_module("g_fixtures", LEGACY / "g/fixtures.py"),
    )


def from_g(case, *, seam_retreat="ft02", r_butt=True, mark_mode="fixed_jig", opening_rule="g_research"):
    """Explicit input adapter; the old G X integer is kept exact."""
    case = deepcopy(case)
    p = case["params"]
    a = 0 if case["layout"]["A"] == "x" else 1
    sides = [None, None]
    sides[a] = case["layout"]["a_start"]
    sides[1 - a] = case["layout"]["b_start"]
    return dict(schema="r03-composition/1", room={"outer": case["outer"]},
                obstacles=case["obstacles"], parameters={k: v for k, v in p.items() if k != "X"},
                threshold={"num": p["X"], "den": 1}, ceiling_z=case["ceiling_z"],
                layout={"corner": "-".join(sides), "lengthAlong": "uv"[1 - a]},
                policies={"seam_retreat": seam_retreat, "r_butt": r_butt,
                          "mark_mode": mark_mode, "opening_rule": opening_rule},
                limits={"members": 512, "panels": 4225, "seams_per_axis": 64})


def from_butt(case):
    p = case["parameters"]
    box = case["bounds"]
    return dict(schema="r03-composition/1",
                room={"outer": [[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]]},
                obstacles=[], ceiling_z=2500,
                parameters={"P": p["panelWidth"], "L": p["panelLength"], "gap": p["gap"],
                            "w": p["timberWidth"], "h": p["timberDepth"], "t": 6,
                            "M": p["maxSecondarySpacing"], "min_piece": p["timberWidth"]},
                threshold=deepcopy(case["threshold"]), layout=deepcopy(case["layout"]),
                policies={"seam_retreat": case["seam_retreat"], "r_butt": case["r_butt"],
                          "mark_mode": "fixed_jig", "opening_rule": "reject"},
                limits={"members": 512, "panels": 4225, "seams_per_axis": 64})


def _layout(corner, along):
    a = 0 if along == "v" else 1
    sides = corner.split("-")
    return {"A": "xy"[a], "a_start": sides[a], "b_start": sides[1 - a]}


def _g_rectangle(width, height, corner, along):
    return dict(outer=[[0, 0], [width, 0], [width, height], [0, height]],
                layout=_layout(corner, along),
                params=dict(P=915, L=1830, gap=2, w=27, h=33, t=6, M=367, X=8, min_piece=27),
                ceiling_z=2500, obstacles=[])


def conformance_cases():
    """Finite declared inputs; no feedback filter on which candidates pass."""
    ref = references()
    cases = []

    def add(family, name, source, case, **metadata):
        cases.append(dict(family=family, name=name, source_input=deepcopy(source), case=case, **metadata))

    for width, height in ((3740, 3301), (3740, 2000), (2500, 3000)):
        for along in ("u", "v"):
            for corner in CORNERS:
                source = _g_rectangle(width, height, corner, along)
                add("main_rectangle_fixed_jig", f"{width}x{height}/{corner}/{along}", source, from_g(source))
    for shape, room in (("L", ref["notch"].L_ROOM), ("U", ref["notch"].U_ROOM)):
        for along in ("u", "v"):
            for corner in CORNERS:
                source = _g_rectangle(3740, 3301, corner, along)
                source["outer"] = deepcopy(room["outer"])
                add("notch", f"{shape}/{corner}/{along}", source, from_g(source))
    for name, source in ref["fixtures"].cases().items():
        if any(o["type"] == "hole" for o in source["obstacles"]):
            add("g_hole", name, source, from_g(source))
        if any(o["type"] == "column" for o in source["obstacles"]) and not any(o["type"] == "hole" for o in source["obstacles"]):
            for along in ("u", "v"):
                for corner in CORNERS:
                    oriented = deepcopy(source)
                    oriented["layout"] = _layout(corner, along)
                    add("c1_column", name + "/" + corner + "/" + along, oriented, from_g(oriented))
    for name, source in ref["butt"].cases().items():
        add("rbutt", name, source, from_butt(source))
    for along in ("u", "v"):
        for corner in CORNERS:
            source = ref["butt"].make_case(3709, corner=corner, along=along, seam_retreat="none")
            add("rbutt", "all-layouts/" + corner + "/" + along, source, from_butt(source))
    # Refusal domains are separately named: a complete diagnostic candidate
    # rejected by its checker is not an input-schema rejection.
    source = ref["butt"].make_case(3700, seam_retreat="none")
    add("refusal", "FT02-disabled", source, from_butt(source), reference="butt", refusal="policy")
    source = ref["fixtures"].rectangle()
    source["obstacles"] = [dict(id="untyped", type="hole", rect=[200, 500, 280, 580])]
    add("refusal", "opening-without-classification", source, from_g(source), reference="g", refusal="schema")
    for height, expected in ((2000, "candidate"), (3301, "refused")):
        source = _g_rectangle(3740, height, "min-min", "v")
        add("legacy_common", f"3740x{height}", source,
            from_g(source, seam_retreat="none", r_butt=False, mark_mode="legacy_common", opening_rule="reject"),
            expected=expected)
    return cases


def _first_difference(expected, actual, path="$", *, normalized=False):
    if not normalized:
        expected, actual = json_value(expected), json_value(actual)
    if type(expected) is not type(actual):
        return {"path": path, "expected_type": type(expected).__name__, "actual_type": type(actual).__name__}
    if isinstance(expected, dict):
        if set(expected) != set(actual):
            return {"path": path, "missing_fields": sorted(set(expected) - set(actual)),
                    "extra_fields": sorted(set(actual) - set(expected))}
        for key in expected:
            diff = _first_difference(expected[key], actual[key], path + "." + str(key), normalized=True)
            if diff:
                return diff
    elif isinstance(expected, list):
        if len(expected) != len(actual):
            return {"path": path, "expected_length": len(expected), "actual_length": len(actual)}
        for index, (want, got) in enumerate(zip(expected, actual)):
            diff = _first_difference(want, got, path + f"[{index}]", normalized=True)
            if diff:
                return diff
    elif expected != actual:
        return {"path": path, "expected": expected, "actual": actual}
    return None


def _compare(name, expected, actual):
    diff = _first_difference(expected, actual)
    return dict(field=name, equal=diff is None, difference=diff,
                expected_sha256=hashlib.sha256(canonical(expected).encode()).hexdigest(),
                actual_sha256=hashlib.sha256(canonical(actual).encode()).hexdigest())


def _raw_view(raw):
    # Preserve Region's input facts rather than serializing a Python object.
    # Every row, id, outer/edge/ext/span/priority field and trace order survives.
    result = {key: value for key, value in raw.items() if key != "region"}
    result["region"] = {"outer": raw["region"].rings[0], "holes": raw["region"].rings[1:]}
    return json_value(result)


def _new_construct(construct, case):
    try:
        output = construct(deepcopy(case))
    except ValueError as exc:
        return None, str(exc)
    if not isinstance(output, dict):
        raise AssertionError("R03_COMPOSITION_RESULT_OBJECT")
    return output, None


def _source_g(ref, source):
    output = ref["g"].construct(deepcopy(source), REFERENCE_ROOT)
    failures = ref["g_check"].check(source, output)
    status = "conflict" if output["diagnostics"] else "checker_rejected" if failures else "geometry_ok"
    return output, status, failures


def _input_raw(source, ref, flags=()):
    p = {key: source["params"][key] for key in ("P", "L", "gap", "w", "M", "X", "min_piece")}
    room = ref["g"].projected_room(source["outer"], [])
    return ref["main"].build(room, source["layout"], p, mut=frozenset(flags))


def _notch_projection(raw):
    """Map actual full rows to PR477's documented serialization, no builder."""
    a, b = raw["a"], raw["b"]
    rows = []
    for t in raw["timbers"]:
        rect = list(t["rect"])
        along = b if t["kind"] in ("main", "rc_parallel", "doubling") else a
        cross = 1 - along
        center = rect[cross] + (rect[cross + 2] - rect[cross]) // 2
        ends = [[rect[along], center], [rect[along + 2], center]]
        if along == 1:
            ends = [[v[1], v[0]] for v in ends]
        role, priority = (("custom", t["priority"]) if t.get("core_role") == "custom" else
                          ("boundary", 1) if t["kind"] == "boundary" else
                          ("primary", 2) if t["kind"] in ("main", "rc_parallel") else ("secondary", 3))
        rows.append(dict(id=t["id"], kind=t["kind"], role=role, priority=priority, rect=rect,
                         axis="xy"[along], endpoints=ends, length=rect[along + 2] - rect[along],
                         **{key: t[key] for key in ("seam", "at", "rc_line", "edge", "ext", "shift") if key in t}))
    return json_value(rows)


def _butt_projection(source, output):
    """Strict rectangle projection from observed rows and effective seams.

    The G serialization never saved signed keys or jig anchors. Their derived
    view below is explicit; it is not evidence of a native saved source chain.
    Native-order sorting is required by PR478's protocol and retains every one
    of its fields. The separate raw-reference comparison pins historical order.
    """
    box, p, layout = source["bounds"], source["parameters"], source["layout"]
    b = 0 if layout["lengthAlong"] == "u" else 1
    a = 1 - b
    sides = layout["corner"].split("-")
    sizes = [p["panelWidth"], p["panelWidth"]]
    sizes[b] = p["panelLength"]
    gap = p["gap"]
    origin = [box[q + 2] - sizes[q] if sides[q] == "max" else box[q] for q in (0, 1)]
    observed = [None, None]
    observed[a] = list(output["seams_a"])
    observed[b] = list(output["seams_b"])
    seams = {"uv"[q]: sorted(observed[q]) for q in (0, 1)}
    seam_rows, source_keys = [], [{}, {}]
    for q in (0, 1):
        values = seams["uv"[q]]
        for ordinal, center in enumerate(values):
            key = ordinal - len(values) if sides[q] == "max" else ordinal
            baseline = origin[q] + key * (sizes[q] + gap) + sizes[q] + gap // 2
            row = {"axis": "uv"[q], "k": key, "baseline": baseline, "center": center,
                   "retreat": center - baseline if sides[q] == "max" else baseline - center}
            seam_rows.append(row)
            source_keys[q][center] = key
    rows = []
    for member in output["members"]:
        kind = member["kind"]
        if kind == "secondary":
            kind += ":" + member["mark_role"]
        if kind not in KINDS:
            raise AssertionError("R03_COMPOSITION_RBUTT_EXTRA_MEMBER_KIND: " + kind)
        axis = "xy".index(member["axis"])
        cross = 1 - axis
        rect = list(member["rect"])
        key, shift = None, 0
        if kind == "main":
            center = rect[cross] + p["timberWidth"] // 2
            key = source_keys[cross][member["seam"]]
            shift = member["shift"]
        elif kind.startswith("secondary:"):
            center = member["at"]
            if kind == "secondary:seam":
                key = source_keys[cross][center]
        else:
            center = member["rc_line"]
        rows.append(dict(kind=kind, axis="uv"[axis], center=center, rect=rect,
                         length=member["length"], seam_key=key, shift=shift))
    rows.sort(key=lambda row: (KINDS.index(row["kind"]), row["rect"]))
    # Verify observed mark material rather than inventing a mark position.
    marks = sorted({row["center"] for row in rows if row["kind"] == "secondary:mark"})
    cuts = [box[b]] + seams["uv"[b]] + [box[b + 2]]
    mark_rows = []
    for center in marks:
        left, right = next((lo, hi) for lo, hi in zip(cuts, cuts[1:]) if lo < center < hi)
        left_seam, right_seam = left != box[b], right != box[b + 2]
        forward = (sides[b] == "min") if left_seam == right_seam else left_seam
        anchor = left if forward else right
        mark_rows.append(dict(center=center, anchor=anchor, delta=center - anchor))
    panels = []
    for panel in output["panels"]:
        if len(panel["cells"]) != 1 or panel["cells"][0] != panel["nominal"]:
            raise AssertionError("R03_COMPOSITION_RBUTT_RECTANGLE_PANEL_CHANGED")
        key = list(panel["key"])
        for q in (0, 1):
            if sides[q] == "max":
                key[q] -= len(seams["uv"[q]])
        panels.append(dict(i=key[0], j=key[1], rect=list(panel["cells"][0])))
    return dict(schema="r03-retreat-oracle/1", origin=origin, seams=seams, seam_rows=seam_rows,
                marks=marks, mark_rows=mark_rows, members=rows, panels=panels)


def _legacy_common_expected(source):
    """The released v1 common-domain rule, independent of the constructor."""
    p, lay = source["params"], source["layout"]
    b = 1 if lay["A"] == "x" else 0
    lo, hi = min(q[b] for q in source["outer"]), max(q[b] for q in source["outer"])
    reverse = lay["b_start"] == "max"
    count = (hi - lo - 1) // (p["L"] + p["gap"])
    half = p["gap"] - p["gap"] // 2 if reverse else p["gap"] // 2
    distances = [k * (p["L"] + p["gap"]) + p["L"] + half for k in range(count)]
    seams = sorted(hi - d if reverse else lo + d for d in distances)
    cuts = [lo] + seams + [hi]
    for left, right in zip(cuts, cuts[1:]):
        span = right - left
        n = max(1, (span + p["M"] - 1) // p["M"])
        m = (span + n - 1) // n
        left_seam, right_seam = left != lo, right != hi
        forward = (not reverse) if left_seam == right_seam else left_seam
        anchor, end, direction = (left, right, 1) if forward else (right, left, -1)
        for j in range(1, n):
            fixed = j * p["M"]
            if j == n - 1:
                center = anchor + direction * fixed
                end_seam = right_seam if forward else left_seam
                end_low, end_high = ((end - p["w"] // 2, end + p["w"] - p["w"] // 2) if end_seam else
                                     (end - p["w"], end) if forward else (end, end + p["w"]))
                if center + p["w"] - p["w"] // 2 > end_low and center - p["w"] // 2 < end_high:
                    fixed = (n - 2) * p["M"] + (p["M"] + span - p["M"] * (n - 1) + 1) // 2
            if m * j != fixed:
                return "refused"
    return "candidate"


def run_conformance(construct=None, checker=None, families=None):
    if construct is None:
        try:
            from .generator import construct
        except ModuleNotFoundError as exc:
            if exc.name in ("r03_composition.generator", __package__ + ".generator"):
                raise AssertionError("R03_COMPOSITION_IMPLEMENTATION_REQUIRED") from None
            raise
    ref = references()
    rows = []
    for item in conformance_cases():
        family, name, source, case = item["family"], item["name"], item["source_input"], item["case"]
        if families is not None and family not in families:
            continue
        row = dict(family=family, case=name, input_sha256=hashlib.sha256(canonical(case).encode()).hexdigest(),
                   comparisons=[], source_status=None, source_checks=[], new_checks=[], new_refusal=None,
                   compatibility_scope="test oracle geometry; no native/App/save claim")
        output, refusal = _new_construct(construct, case)
        row["new_refusal"] = refusal
        row["new_return_kind"] = "input_exception" if output is None else output.get("status", "candidate")
        declined = refusal is not None or (output is not None and output.get("status") == "rejected")
        row["new_diagnostics"] = [] if output is None else output.get("diagnostics", [])
        if output is not None and checker is not None:
            row["new_checks"] = json_value(checker(case, output))
        if family == "refusal":
            try:
                if item["reference"] == "butt":
                    ref["butt"].build(source)
                else:
                    ref["g"].construct(source, REFERENCE_ROOT)
            except ValueError as exc:
                row["source_status"], row["source_refusal"] = "input_or_policy_refused", str(exc)
            else:
                row["source_status"], row["source_refusal"] = "candidate", None
            row["comparisons"].append(_compare("refusal_not_partial_success", True,
                                               row["source_refusal"] is not None and declined))
            if name == "FT02-disabled":
                row["comparisons"].append(_compare("named_FT02_policy_refusal", True,
                    output is not None and any(d.get("code") == "POLICY_SEAM_RETREAT_REQUIRED"
                                               for d in output.get("diagnostics", []))))
            elif name == "opening-without-classification":
                row["comparisons"].append(_compare("named_opening_schema_refusal", "Z2_OPENING_FIELDS", refusal))
        elif family == "legacy_common":
            expected = _legacy_common_expected(source)
            row["source_status"] = "v1_" + expected
            row["comparisons"].append(_compare("declared_v1_domain", item["expected"], expected))
            row["comparisons"].append(_compare("v1_common_domain", expected,
                                               "refused" if declined else "candidate"))
            if expected == "candidate" and output is not None:
                raw = _input_raw(source, ref, ("no_sliver", "no_seam_retreat", "no_main_band_depth", "no_r_butt"))
                row["comparisons"].append(_compare("raw_reference_all_fields_ordered", _raw_view(raw), output["raw_reference"]))
        elif output is None:
            row["source_status"] = "candidate_comparison_required"
            row["comparisons"].append(_compare("complete_candidate_available", True, False))
        elif family == "rbutt":
            expected = ref["butt"].build(source)
            failures = ref["butt"].check(source, expected)
            row["source_status"] = "checker_rejected" if failures else "geometry_ok"
            row["source_checks"] = failures
            projected = _butt_projection(source, output)
            for key in expected:
                row["comparisons"].append(_compare(key, expected[key], projected[key]))
            row["source_metadata_limit"] = "signed keys and mark anchors derived from actual geometry plus explicit input; no native saved-chain claim"
            p = case["parameters"]
            g_case = dict(outer=case["room"]["outer"], layout=_layout(case["layout"]["corner"], case["layout"]["lengthAlong"]),
                          params=dict(p, X=Fraction(case["threshold"]["num"], case["threshold"]["den"])),
                          ceiling_z=case["ceiling_z"], obstacles=[])
            flags = set()
            if case["policies"]["seam_retreat"] == "none":
                flags.update(("no_sliver", "no_seam_retreat", "no_main_band_depth"))
            if not case["policies"]["r_butt"]:
                flags.add("no_r_butt")
            raw = _input_raw(g_case, ref, flags)
            row["comparisons"].append(_compare("raw_reference_all_fields_ordered", _raw_view(raw), output["raw_reference"]))
        else:
            old, status, failures = _source_g(ref, source)
            row["source_status"], row["source_checks"] = status, failures
            # G's complete material rows include ids, source metadata and four
            # contact faces. All board cells, real edges and bearings are kept.
            for key in ("members", "panels", "policy_a_members", "seams_a", "seams_b", "moved_a", "moved_b",
                        "effective_rc_room", "requirements", "layer_observations"):
                row["comparisons"].append(_compare(key, old[key], output[key]))
            if family == "main_rectangle_fixed_jig":
                raw = _input_raw(source, ref)
                row["comparisons"].append(_compare("raw_reference_all_fields_ordered", _raw_view(raw), output["raw_reference"]))
            elif family == "notch":
                p = {key: source["params"][key] for key in ("P", "L", "gap", "w", "M", "X", "min_piece")}
                notch, raw = ref["notch"].construct({"outer": source["outer"]}, source["layout"], p)
                row["comparisons"].append(_compare("notch_all_timbers_ordered", notch["timbers"], _notch_projection(output["raw_reference"])))
                row["comparisons"].append(_compare("raw_reference_all_fields_ordered", _raw_view(raw), output["raw_reference"]))
                row["notch_source_checks"] = notch["independent_failures"]
        row["ok"] = all(part["equal"] for part in row["comparisons"])
        # Different validity layers are deliberately visible. They never turn
        # a material mismatch into a pass, and source greens waive no new rule.
        row["new_status"] = "refused" if declined else "checker_rejected" if row["new_checks"] else "candidate"
        rows.append(row)
    if not rows:
        raise ValueError("R03_COMPOSITION_EMPTY_CONFORMANCE_DOMAIN")
    counts = {}
    for row in rows:
        counts.setdefault(row["family"], {"cases": 0, "equal": 0, "different": 0})
        counts[row["family"]]["cases"] += 1
        counts[row["family"]]["equal" if row["ok"] else "different"] += 1
    return dict(schema="r03-composition-conformance/1", ok=all(row["ok"] for row in rows),
                cases=len(rows), counts=counts, rows=rows, sources=verify_sources(),
                note="Full ordered rows are compared. Source rejection, current rejection and immutable product scope are distinct.")
