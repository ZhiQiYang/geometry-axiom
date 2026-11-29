"""Finite suspended-grid research oracle; millimetres, no application state.

Member lengths are coordination spans, not fabrication cut lengths.  Profiles
are explicitly supplied ideal orthogonal sections, not certified products.
The caller makes geometry_kernel available; this module never bootstraps a host.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess

from geometry_kernel import (
    DefinitionValue, DependencyEdge, DependencyKind, EvaluationRequest,
    ExportRoot, ExtrusionDef, FrameDef, Limits, PlacedRegionDef, ProgramBuilder,
    ProvenanceTemplate, RegionDef, SourceContext, SourceDescriptor, SourceKey,
    SourceRef, ValueType, canonical_bytes, digest, evaluate, strict_json_loads,
)


class OracleError(ValueError):
    def __init__(self, code, detail):
        self.code = code
        super().__init__(code + ": " + detail)


def _require(condition, code, detail):
    if not condition:
        raise OracleError(code, detail)


def _keys(value, keys, name):
    _require(type(value) is dict and set(value) == set(keys.split()),
             "Z6_INPUT_SCHEMA", name)


def _number(value, name, positive=True):
    _require(type(value) is int and -100_000_000 <= value <= 100_000_000
             and (not positive or value > 0), "Z6_INTEGER_MM", name)


def _lattice(first, extent, pitch):
    """The existing C K owns sequence expansion; this is transport only."""
    client = os.environ.get("GEOMETRY_Z6_GRID_CLIENT", "")
    _require(bool(client) and Path(client).is_file(), "Z6_GRID_CLIENT",
             "provide the explicitly built public-K client")
    try:
        result = subprocess.run([client, str(first), str(extent), str(pitch), "512"],
                                capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OracleError("Z6_GRID_CLIENT", "client could not finish") from exc
    if result.returncode == 3:
        raise OracleError("Z6_CAPACITY", result.stderr.strip())
    _require(result.returncode == 0, "Z6_GRID_CLIENT", result.stderr.strip())
    try:
        values = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise OracleError("Z6_GRID_PROTOCOL", "expected an exact integer array") from exc
    _require(type(values) is list and len(values) <= 512
             and all(type(value) is int for value in values), "Z6_GRID_PROTOCOL", "integer array")
    return values


def validate(spec):
    _keys(spec, "schema room module grid_origin tee trim panel suspension", "spec")
    _require(spec["schema"] == "suspended-ceiling-research/1", "Z6_INPUT_SCHEMA", "version")
    fields = {
        "room": "width depth origin", "tee": "flange web height flange_thickness",
        "trim": "leg height thickness", "panel": "size inset thickness min_bearing",
        "suspension": "first max_spacing max_end drop",
    }
    for group, names in fields.items():
        _keys(spec[group], names, group)
        for key, value in spec[group].items():
            if key not in ("origin", "size", "inset"):
                _number(value, group + "." + key)
    for name, value, size, positive in (
        ("origin", spec["room"]["origin"], 3, False),
        ("module", spec["module"], 2, True),
        ("grid_origin", spec["grid_origin"], 2, True),
        ("panel.size", spec["panel"]["size"], 2, True),
        ("panel.inset", spec["panel"]["inset"], 2, True),
    ):
        _require(type(value) is list and len(value) == size, "Z6_INPUT_SCHEMA", name)
        for part in value:
            _number(part, name, positive)
    _require(spec["module"] in ([600, 600], [1200, 600]), "Z6_SCOPE_MODULE", "supported layouts")
    room, tee, trim, panel, suspension = (spec[k] for k in fields)
    _require(tee["flange"] % 2 == tee["web"] % 2 == 0
             and tee["flange"] > tee["web"]
             and tee["height"] > tee["flange_thickness"], "Z6_SCOPE_PROFILE", "integer centred T")
    _require(trim["thickness"] < min(trim["leg"], trim["height"]),
             "Z6_SCOPE_PROFILE", "L section")
    for axis in (0, 1):
        pitch, start, actual, inset = (spec["module"][axis], spec["grid_origin"][axis],
                                     panel["size"][axis], panel["inset"][axis])
        gap = pitch - actual
        _require(0 < start <= pitch and 0 < inset < gap,
                 "Z6_SCOPE_GRID", "explicit phase and clearance split")
        _require(min(inset, gap - inset) >= max(tee["web"] // 2, trim["thickness"]),
                 "Z6_PANEL_CLEARANCE", "panel must clear upright webs")
        _require(min(tee["flange"] // 2, trim["leg"]) - max(inset, gap - inset)
                 >= panel["min_bearing"], "Z6_PANEL_BEARING", "supplied support minimum")
    _require(suspension["first"] <= suspension["max_end"]
             and suspension["first"] < room["depth"], "Z6_HANGER_START", "explicit first point")
    _require(room["width"] > spec["grid_origin"][0], "Z6_SCOPE_MAIN", "at least one main runner")
    # D1 validates the actual room endpoints, including nonzero world origin.
    axes = FrameDef(tuple(room["origin"]), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    for point in ((0, 0), (room["width"], room["depth"])):
        for height in (-max(tee["flange_thickness"], trim["thickness"]),
                       max(tee["height"] + suspension["drop"], trim["height"], panel["thickness"])):
            for coord in axes.world(point, height):
                _number(coord, "world", False)
    return axes


def construct(spec):
    axes = validate(spec)
    room, tee, trim, panel, suspension = (spec[k] for k in ("room", "tee", "trim", "panel", "suspension"))
    w, d = room["width"], room["depth"]
    xs, ys = ([0, *_lattice(first, extent, pitch), extent]
              for first, extent, pitch in zip(spec["grid_origin"], (w, d), spec["module"]))
    _require(2 * (len(xs)-1)*(len(ys)-1) <= Limits().max_nodes, "Z6_CAPACITY", "panel node budget")
    minimum = 2 * max(tee["flange"] // 2, trim["leg"])
    _require(all(b - a > minimum for line in (xs, ys) for a, b in zip(line, line[1:])),
             "Z6_SCOPE_SLIVER", "coordination cells must exceed twice the support reach")
    RegionDef(((0, 0), (w, 0), (w, d), (0, d)))
    mains = _lattice(spec["grid_origin"][0], w, 1200)
    secondary = [x for x in xs[1:-1] if x not in mains]
    members = []

    def member(identity, kind, axis, a, b):
        members.append({"id": identity, "kind": kind, "axis": axis, "a": list(a), "b": list(b),
                        "length": abs(b[0] - a[0]) + abs(b[1] - a[1]),
                        "profile": "trim" if kind == "perimeter" else "tee",
                        "world_a": list(axes.world(a)), "world_b": list(axes.world(b))})

    member("L:west", "perimeter", "y", (0, 0), (0, d))
    member("L:east", "perimeter", "y", (w, 0), (w, d))
    member("L:south", "perimeter", "x", (0, 0), (w, 0))
    member("L:north", "perimeter", "x", (0, d), (w, d))
    for x in mains:
        member(f"M:{x}", "main", "y", (x, 0), (x, d))
    bays = [0, *mains, w]
    for y in ys[1:-1]:
        for x0, x1 in zip(bays, bays[1:]):
            member(f"C:{y}:{x0}:{x1}", "cross", "x", (x0, y), (x1, y))
    for x in secondary:
        for y0, y1 in zip(ys, ys[1:]):
            member(f"S:{x}:{y0}:{y1}", "secondary", "y", (x, y0), (x, y1))
    _require(2 * (len(members) + (len(xs)-1)*(len(ys)-1)) <= Limits().max_nodes,
             "Z6_CAPACITY", "complete scene node budget")
    hangers = []
    positions = _lattice(suspension["first"], d, suspension["max_spacing"])
    if d - positions[-1] > suspension["max_end"]:
        positions.append(d - suspension["max_end"])
    _require(len(positions) * len(mains) <= 512, "Z6_CAPACITY", "hanger count")
    for x in mains:
        for y in positions:
            height = tee["height"] - tee["flange_thickness"]
            hangers.append({"id": f"H:{x}:{y}", "member": f"M:{x}", "at": [x, y],
                            "lower": list(axes.world((x, y), height)),
                            "upper": list(axes.world((x, y), height + suspension["drop"])),
                            "length": suspension["drop"]})
    panels = []
    left, bottom = panel["inset"]
    right, top = [p - a - low for p, a, low in zip(spec["module"], panel["size"], panel["inset"])]
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            bounds = [x0 + left, y0 + bottom, x1 - right, y1 - top]
            supports, bearings = {}, {}
            for side, axis, fixed, start, end, clearance in (
                ("west", "y", x0, y0, y1, left), ("east", "y", x1, y0, y1, right),
                ("south", "x", y0, x0, x1, bottom), ("north", "x", y1, x0, x1, top),
            ):
                i, j = (1, 0) if axis == "y" else (0, 1)
                matches = [m for m in members if m["axis"] == axis and m["a"][j] == fixed
                           and m["a"][i] <= start and end <= m["b"][i]]
                _require(len(matches) == 1, "Z6_SUPPORT_IDENTITY", side)
                m = matches[0]
                supports[side] = m["id"]
                bearings[side] = (trim["leg"] if m["kind"] == "perimeter" else tee["flange"] // 2) - clearance
            panels.append({"id": f"P:{x0}:{y0}", "cell": [x0, y0, x1, y1], "bounds": bounds,
                           "size": [bounds[2]-bounds[0], bounds[3]-bounds[1]],
                           "supports": supports, "bearings": bearings,
                           "fixing": "lay-in", "thickness": panel["thickness"]})
    return {"schema": "suspended-ceiling-layout/1", "spec_digest": digest(spec),
            "grid": {"x": xs, "y": ys, "main_x": mains},
            "members": members, "hangers": hangers, "panels": panels}


def geometry_program(spec, layout):
    """Adapt this provider's coordinated ideal geometry to public K definitions.

    Only the same canonical provider output is admitted, including definition
    identity. Joint overlap is deliberate: connectors, folded lips, stock joints
    and wire solids are not fabricated here. Roots retain component identity.
    """
    axes = validate(spec)
    _require(layout == construct(spec), "Z6_LAYOUT_SOURCE", "layout is not this specification's canonical provider output")
    tee, trim = spec["tee"], spec["trim"]
    f, web, h, t = (tee[k] for k in ("flange", "web", "height", "flange_thickness"))
    t_section = RegionDef(((-f//2, -t), (f//2, -t), (f//2, 0), (web//2, 0),
                           (web//2, h-t), (-web//2, h-t), (-web//2, 0), (-f//2, 0)))
    l, h, t = (trim[k] for k in ("leg", "height", "thickness"))
    l_section = RegionDef(((0, -t), (l, -t), (l, 0), (t, 0), (t, h-t), (0, h-t)))
    components = []
    for m in layout["members"]:
        if m["profile"] == "tee":
            section = t_section
            u, v, n = ((1, 0, 0), (0, 0, 1), (0, -1, 0)) if m["axis"] == "y" else ((0, 1, 0), (0, 0, 1), (1, 0, 0))
        else:
            section = l_section
            across = 0 if m["axis"] == "y" else 1
            low_side = m["a"][across] == 0
            u, v, n = {
                (0, True): ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
                (0, False): ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
                (1, True): ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
                (1, False): ((0, -1, 0), (0, 0, 1), (-1, 0, 0)),
            }[(across, low_side)]
        ends = sorted((m["a"], m["b"]))
        start = ends[1] if min(n) < 0 else ends[0]
        basis = FrameDef(axes.world(start), u, v, n)
        components.append((m["id"], basis, section, m["length"]))
    for p in layout["panels"]:
        x0, y0, x1, y1 = p["bounds"]
        basis = FrameDef(axes.world((x0, y0)), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        section = RegionDef(((0, 0), (x1-x0, 0), (x1-x0, y1-y0), (0, y1-y0)))
        components.append((p["id"], basis, section, p["thickness"]))
    spec_key = SourceKey("suspended-ceiling", ("definition", 1))
    sources = [SourceDescriptor(spec_key, ValueType.DEFINITION, SourceContext(), (),
                                DefinitionValue(spec["schema"], canonical_bytes(spec)))]
    for identity, basis, _, _ in components:
        sources.append(SourceDescriptor(SourceKey("suspended-ceiling", ("frame", identity)),
                       ValueType.FRAME, SourceContext(basis.domain),
                       (DependencyEdge(spec_key, DependencyKind.DEFINITION_REQUIRED),), basis))
    builder = ProgramBuilder(tuple(sources), snapshot_identity=(spec["schema"], digest(spec)))
    roots = []
    for identity, _, section, length in components:
        provenance = ProvenanceTemplate(("suspended-ceiling", identity), (identity,))
        basis = SourceRef(SourceKey("suspended-ceiling", ("frame", identity)), ValueType.FRAME)
        region = builder.add(PlacedRegionDef(basis, section, provenance))
        solid = builder.add(ExtrusionDef(region, 0, length, provenance))
        roots.append(ExportRoot(solid, output_tag=(identity,)))
    return builder.freeze(), EvaluationRequest(tuple(roots))


def evaluate_geometry(spec, layout):
    program, request = geometry_program(spec, layout)
    return evaluate(program, request)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--geometry", action="store_true", help="evaluate all ideal solids; include K bounds and volumes")
    args = parser.parse_args()
    spec = strict_json_loads(args.spec.read_text(encoding="utf-8"))
    layout = construct(spec)
    if args.geometry:
        result = evaluate_geometry(spec, layout)
        layout["ideal_geometry"] = {"status": result.status,
            "components": [{"id": r.output_tag[0], "closure": r.mesh["closure"],
                "volume_mm3": r.mesh["volume_mm3"],
                "bounds_mm": [[min(p[i] for p in r.mesh["vertices_mm"]) for i in range(3)],
                              [max(p[i] for p in r.mesh["vertices_mm"]) for i in range(3)]]}
                for r in result.records]}
    print(json.dumps(layout, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
