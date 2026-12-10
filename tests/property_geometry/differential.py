"""Z5 black-box differential cases; all expectations are independent of C.

The driver supplies a bounded ``command(str) -> dict`` callback.  Each case
starts from reset, uses the public protocol, and can be replayed as plain JSON.
No product module, native geometry builder, or serialized product result is
used to calculate an expected value.  Framing alone imports the pre-existing
test-only oracle; its independent checker must accept the expected layout.

Covered domains are explicit: exact REPEAT/REPEAT_PANEL source subdivisions
(including large signed binding-cell identities), rectangular straight panel
fills, and flat-ceiling/2 rectangles that need neither seam retreat nor R-butt.
These bounded domains do not claim coverage of all legal native Worlds.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import random
from typing import Callable, Iterator


ROOT = Path(__file__).resolve().parents[2]
POLICY_A = "3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58"
Command = Callable[[str], dict]
_FRAMING_ORACLE = None


class DifferentialFailure(AssertionError):
    """A named numerical/protocol assertion, never an import/build failure."""

    def __init__(self, code: str, case: dict, expected, actual):
        self.code, self.case = code, deepcopy(case)
        self.expected, self.actual = expected, actual
        super().__init__(code + ": " + json.dumps(
            {"case": case, "expected": expected, "actual": actual},
            ensure_ascii=False, sort_keys=True))


def _equal(case, code, expected, actual):
    if expected != actual:
        raise DifferentialFailure(code, case, expected, actual)


def _ok(command, case, text):
    result = command(text)
    if not result.get("ok"):
        raise DifferentialFailure("Z5_DIFFERENTIAL_SETUP", case,
                                  {"command": text, "ok": True}, result)
    return result


def _commit(command, case, text):
    result = command("line " + text)
    if "preview" in result:
        if not result["preview"].get("valid"):
            raise DifferentialFailure("Z5_DIFFERENTIAL_LEGAL_INPUT", case,
                                      {"command": text, "valid": True}, result)
        return _ok(command, case, "line confirm " + str(result["preview"]["token"]))
    if not result.get("ok"):
        raise DifferentialFailure("Z5_DIFFERENTIAL_LEGAL_INPUT", case,
                                  {"command": text, "ok": True}, result)
    return result


def _packet(command, directory, name, value):
    path = Path(directory) / "z5-differential-request.json"
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return command(name + " " + str(path))


def _seed_material(command, directory, case, width, length, thickness=6):
    revision = _ok(command, case, "engineering-read")["revision"]
    value = {"schema": "engineering-transaction/1", "expectedRevision": revision,
             "operations": [
                 {"op": "publish-material", "value": {
                     "id": "z5-board", "version": 1, "kind": "panel",
                     "name": "Z5 明選面材", "width": width, "length": length,
                     "thickness": str(thickness)}},
                 {"op": "put-parameter", "value": {
                     "id": 90, "name": "Z5 門檻", "fields": [
                         {"id": 1, "name": "X", "type": "dimension", "input": "8"}]}}]}
    result = _packet(command, directory, "engineering-preview", value)
    _equal(case, "Z5_DIFFERENTIAL_MATERIAL_PREVIEW", True,
           result.get("ok") and result.get("preview", {}).get("valid"))
    _ok(command, case, "engineering-confirm " + str(result["preview"]["token"]))


def _grid_expected(case):
    """D19a/I25a exact division, using Fraction rather than native arithmetic."""
    bounds = []
    for index, axis in enumerate(case["axes"]):
        pitch = axis["pitch"]
        if case.get("binding"):
            binding = case["binding"]
            anchor = Fraction(*binding["anchor"][index])
            cell_delta = int(case["cell"][index]) - int(binding["cell"][index])
            lower = binding["vertex"][index] + (cell_delta - anchor) * pitch
        else:
            first = axis["origin"]
            if axis["kind"] == "repeat-panel":
                first += axis["panel"] + axis["gap"] // 2
            lower = first + int(case["cell"][index]) * pitch
        if Fraction(lower).denominator != 1:
            raise ValueError("generator produced nonintegral binding coordinate")
        bounds.append((int(lower), int(lower + pitch)))
    lines = []
    for index, axis in enumerate(case["axes"]):
        step = Fraction(axis["pitch"], axis["division"])
        if step.denominator != 1:
            raise ValueError("generator produced nonintegral source subdivision")
        for inner in range(axis["division"] - 1):
            coordinate = int(bounds[index][0] + (inner + 1) * step)
            endpoints = ([[coordinate, bounds[1][0]], [coordinate, bounds[1][1]]]
                         if index == 0 else
                         [[bounds[0][0], coordinate], [bounds[0][1], coordinate]])
            segments = [endpoints]
            if case.get("binding"):
                vertex = case["binding"]["vertex"]
                other = 1 - index
                low = max(bounds[other][0], vertex[other])
                high = min(bounds[other][1], vertex[other] + 2000)
                if not vertex[index] <= coordinate <= vertex[index] + 2000 or low >= high:
                    segments = []
                else:
                    segments = ([[[coordinate, low], [coordinate, high]]]
                                if index == 0 else [[[low, coordinate], [high, coordinate]]])
            lines.append({"axis": "uv"[index], "innerIndex": inner,
                          "coordinate": coordinate, "segments": segments, "ref": None})
    return {"ok": True, "systemId": 0, "ruleKey": 1,
            "cell": list(case["cell"]),
            "bounds": [bounds[0][0], bounds[1][0], bounds[0][1], bounds[1][1]],
            "lines": lines}


def _grid_case(command, case, directory):
    _ok(command, case, "reset")
    axes = []
    for axis in case["axes"]:
        if axis["kind"] == "repeat-panel":
            axes.append(f"repeat-panel {axis['panel']} gap {axis['gap']} from {axis['origin']}")
        else:
            axes.append(f"repeat {axis['origin']} {axis['pitch']}")
    _commit(command, case,
            f"grid-system 0 name-hex 5a35 main-along none u {axes[0]} v {axes[1]}")
    du, dv = (axis["division"] for axis in case["axes"])
    _commit(command, case,
            f"grid-source-rule 0 create name-hex 5a35 selector all-cells divide {du} {dv}")
    kind = "system"
    if case.get("binding"):
        binding = case["binding"]
        x, y = binding["vertex"]
        _commit(command, case,
                f"boundary 1 outline {x},{y} {x+2000},{y} {x+2000},{y+2000} {x},{y+2000}")
        fingerprint = _ok(command, case, "boundary 1")["geometryFingerprint"]
        anchors = " ".join(str(value) for pair in binding["anchor"] for value in pair)
        cells = " ".join(binding["cell"])
        _commit(command, case,
                f"grid-binding 0 on-boundary 1 from-system 0 vertex outer 0 "
                f"geometry-hash {fingerprint} cell {cells} anchor {anchors}")
        kind = "binding"
    before = _ok(command, case, "dump")["text"]
    result = command(f"grid-rule-query {kind} 0 rule 1 cell {' '.join(case['cell'])}")
    expected = _grid_expected(case)
    _equal(case, "Z5_GRID_ALL_VALUES", expected, result)
    _equal(case, "Z5_GRID_QUERY_ZERO_WRITE", before, _ok(command, case, "dump")["text"])
    return {"domain": "grid", "cases": 1, "comparedLines": len(expected["lines"]),
            "comparedCells": 1, "comparisons": 2}


def panel_oracle(case):
    """D43/R42 rectangle intersection from half-open material intervals.

    This is not the production scan-line/clipping implementation: each lattice
    cell has one axis-aligned intersection, whose four vertices and area follow
    directly from independent min/max interval intersection.
    """
    x0, y0, x1, y1 = case["room"]
    sizes = ([case["length"], case["width"]] if case["along"] == "u"
             else [case["width"], case["length"]])
    origins = case["origin"]
    pitches = [value + case["gap"] for value in sizes]
    ranges = [range((lo - origin) // pitch - 1, (hi - origin) // pitch + 2)
              for lo, hi, origin, pitch in zip((x0, y0), (x1, y1), origins, pitches)]
    tiles = []
    for i in ranges[0]:
        for j in ranges[1]:
            left, bottom = origins[0] + i * pitches[0], origins[1] + j * pitches[1]
            body = [left, bottom, left + sizes[0], bottom + sizes[1]]
            a, b, c, d = max(left, x0), max(bottom, y0), min(body[2], x1), min(body[3], y1)
            if a >= c or b >= d:
                continue
            fragment = {"key": [1, i, j, 0], "area": (c - a) * (d - b),
                        "outer": [[a, b], [c, b], [c, d], [a, d]], "holes": []}
            tiles.append({"key": [1, i, j], "i": i, "j": j, "body": body,
                          "whole": c - a == sizes[0] and d - b == sizes[1],
                          "fragments": [fragment]})
    seam_lines = []
    for axis in range(2):
        lo, hi = (x0, x1) if axis == 0 else (y0, y1)
        first = origins[axis] + sizes[axis] + case["gap"] // 2
        for k in range((lo - first) // pitches[axis] - 1,
                       (hi - first) // pitches[axis] + 2):
            coordinate = first + k * pitches[axis]
            if lo <= coordinate <= hi:
                seam_lines.append({"axis": "uv"[axis], "k": k, "coordinate": coordinate})
    whole = sum(tile["whole"] for tile in tiles)
    return {"tileCount": len(tiles), "fragmentCount": len(tiles),
            "wholeCount": whole, "cutCount": len(tiles) - whole,
            "thickness": case["thickness"], "tiles": tiles,
            "seamLines": seam_lines, "obstacles": []}


def _panel_case(command, case, directory):
    _ok(command, case, "reset")
    x0, y0, x1, y1 = case["room"]
    _commit(command, case,
            f"boundary 1 outline {x0},{y0} {x1},{y0} {x1},{y1} {x0},{y1}")
    _seed_material(command, directory, case, case["width"], case["length"], case["thickness"])
    finish = {"id": 1, "name": "Z5 完成面", "boundaryId": 1,
              "frame": {"origin": [0, 0, 2500], "U": "+X", "V": "+Y", "N": "+Z"},
              "structureSide": 1, "obstacles": []}
    fill = {"id": 1, "finishSurfaceId": 1, "panel": {"id": "z5-board", "version": 1},
            "lengthAlong": case["along"], "origin": case["origin"], "gap": case["gap"],
            "pattern": "straight", "threshold": {"parameterId": 90, "fieldId": 1}}
    revision = _ok(command, case, "panel-fill-read")["revision"]
    result = _packet(command, directory, "panel-fill-preview", {
        "schema": "panel-fill-transaction/1", "expectedRevision": revision,
        "operations": [{"op": "put-finish-surface", "value": finish},
                       {"op": "put-panel-fill", "value": fill}]})
    _equal(case, "Z5_PANEL_LEGAL_PREVIEW", True,
           result.get("ok") and result.get("preview", {}).get("valid"))
    _ok(command, case, "panel-fill-confirm " + str(result["preview"]["token"]))
    result = _ok(command, case, "panel-fill-read")["state"]["panelFills"][0]["derived"]
    expected = panel_oracle(case)
    actual = {key: result.get(key) for key in expected}
    # Tile identity is (fill,i,j), not output-array order. Preserve all field
    # values and multiplicities while normalizing only that ordering.
    actual["tiles"] = sorted(actual["tiles"], key=lambda row: (row["i"], row["j"]))
    actual["seamLines"] = sorted(actual["seamLines"], key=lambda row: (row["axis"], row["k"]))
    _equal(case, "Z5_PANEL_ALL_GEOMETRY_VALUES", expected, actual)
    return {"domain": "panel", "cases": 1, "comparedTiles": len(expected["tiles"]),
            "comparedLines": len(expected["seamLines"]), "comparisons": 1}


def _framing_oracle():
    global _FRAMING_ORACLE
    if _FRAMING_ORACLE is None:
        path = ROOT / "geometry-core/framing-template/oracle/framing_oracle.py"
        spec = importlib.util.spec_from_file_location("z5_independent_framing_oracle", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _FRAMING_ORACLE = module
    return _FRAMING_ORACLE


def framing_expected(case):
    x, y = case["origin"]
    room = {"outer": [[x, y], [x + case["width"], y],
                       [x + case["width"], y + case["height"]], [x, y + case["height"]]]}
    starts = case["corner"].split("-")
    along = case["along"]
    layout = {"A": "x" if along == "v" else "y",
              "a_start": starts[0 if along == "v" else 1],
              "b_start": starts[1 if along == "v" else 0]}
    parameters = {"P": 915, "L": 1830, "gap": 2, "w": 27, "M": 367,
                  "X": 8, "min_piece": 27}
    oracle = _framing_oracle()
    result = oracle.build(room, layout, parameters)
    check = oracle.check(result, parameters)
    if result["conflicts"] or result["core_limits"] or check:
        raise DifferentialFailure("Z5_FRAMING_ORACLE_ADMISSION", case,
                                  {"conflicts": [], "core_limits": [], "check": []},
                                  {"conflicts": result["conflicts"],
                                   "core_limits": result["core_limits"], "check": check})
    members = []
    for member in result["timbers"]:
        kind = member["kind"] + (":" + member["role"] if member["kind"] == "secondary" else "")
        rect = member["rect"]
        members.append([kind, list(rect), max(rect[2] - rect[0], rect[3] - rect[1])])
    seams = {"u" if along == "v" else "v": sorted(result["seams_a"]),
             along: sorted(result["seams_b"])}
    marks = sorted({row["at"] for row in result["timbers"]
                    if row["kind"] == "secondary" and row.get("role") == "mark"})
    return {"members": sorted(members), "seams": seams, "marks": marks}


def _framing_case(command, case, directory):
    expected = framing_expected(case)
    _ok(command, case, "reset")
    x, y = case["origin"]
    w, h = case["width"], case["height"]
    _commit(command, case,
            f"surface 1 origin 0 0 2500 u +x v +y outline {x},{y} {x+w},{y} {x+w},{y+h} {x},{y+h}")
    _seed_material(command, directory, case, 915, 1830)
    template = {"id": "flat-ceiling", "version": 2, "policyFingerprint": POLICY_A}
    read = _packet(command, directory, "framing-template-read", {
        "schema": "framing-template-read/2", "boundaryId": 1, "template": template})
    _equal(case, "Z5_FRAMING_READ", True, read.get("ok"))
    request = {"schema": "framing-template-generate/1", "expectedRevision": read["revision"],
               "contextKey": read["contextKey"], "definitionFingerprint": read["definitionFingerprint"],
               "boundaryId": 1, "on": 1, "template": template,
               "parameters": {"panelWidth": 915, "panelLength": 1830, "gap": 2,
                              "timberWidth": 27, "timberDepth": 33, "maxSecondarySpacing": 367},
               "sources": {"panel": {"id": "z5-board", "version": 1},
                           "threshold": {"parameterId": 90, "fieldId": 1}},
               "layout": {"corner": case["corner"], "lengthAlong": case["along"]},
               "material": {"boundary": "rc", "timber": "literal"}}
    before = _ok(command, case, "dump")["text"]
    preview = _packet(command, directory, "framing-template-preview", request)
    _equal(case, "Z5_FRAMING_LEGAL_PREVIEW", True,
           preview.get("ok") and preview.get("preview", {}).get("valid"))
    _equal(case, "Z5_FRAMING_PREVIEW_ZERO_WRITE", before, _ok(command, case, "dump")["text"])
    rows = preview["preview"]["members"]
    actual = {"members": [[row["kind"], row["rect"], row["length"]] for row in rows],
              "seams": preview["preview"]["seams"], "marks": preview["preview"]["marks"]}
    _equal(case, "Z5_FRAMING_ALL_VALUES", expected, actual)
    for row in rows:
        geometry = row["geometry"]
        vertices = [[geometry["origin"][d] + i * geometry["length"] * geometry["axes"][0][d]
                     + j * 27 * geometry["axes"][1][d] + k * 33 * geometry["axes"][2][d]
                     for d in range(3)] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        bounds = [min(point[d] for point in vertices) for d in range(3)]
        bounds += [max(point[d] for point in vertices) for d in range(3)]
        _equal(case, "Z5_FRAMING_SOLID_EIGHT_VERTICES",
               [row["rect"][0], row["rect"][1], 2506, row["rect"][2], row["rect"][3], 2539], bounds)
        _equal(case, "Z5_FRAMING_EXPLICIT_SECTION", [27, 33, "+n"],
               [geometry["A"], geometry["B"], geometry["side"]])
        expected_role = ("boundary" if row["kind"] == "boundary" else
                         "secondary" if row["kind"].startswith("secondary:") else "primary")
        _equal(case, "Z5_FRAMING_NATIVE_ROLE", expected_role, row["role"])
        _equal(case, "Z5_FRAMING_DEPTH_AXIS", [0, 0, 1], geometry["axes"][2])
        _equal(case, "Z5_FRAMING_NATIVE_LENGTH", row["length"], geometry["length"])
    token = preview["preview"]["token"]
    cancelled = _ok(command, case, f"framing-template-cancel {token} {preview['ownerKey']}")
    _equal(case, "Z5_FRAMING_CANCELLED", True, cancelled.get("cancelled"))
    _equal(case, "Z5_FRAMING_PREVIEW_CANCEL_ZERO_WRITE", before, _ok(command, case, "dump")["text"])
    return {"domain": "framing", "cases": 1, "comparedMembers": len(rows),
            "comparedLines": sum(len(v) for v in expected["seams"].values()) + len(expected["marks"]),
            "comparedSolidVertices": 8 * len(rows), "comparisons": 4 + 5 * len(rows)}


def evaluate_case(command: Command, case: dict, directory: Path) -> dict:
    """Run one JSON case. The caller owns deadlines, process cleanup and logs."""
    Path(directory).mkdir(parents=True, exist_ok=True)
    return {"grid": _grid_case, "panel": _panel_case,
            "framing": _framing_case}[case["kind"]](command, case, directory)


def generate_cases(seed: int, count: int) -> list[dict]:
    """Deterministic fixed-budget distribution, not success-filtered sampling."""
    rng = random.Random(seed)
    cases = []
    for index in range(count):
        kind = ("grid", "panel", "framing")[index % 3]
        case = {"kind": kind, "seed": seed, "index": index}
        if kind == "grid":
            axes = []
            divisions = [rng.randint(2, 9), rng.randint(1, 9)]
            for division in divisions:
                pitch = division * rng.randint(2, 65) * 2
                gap = rng.randint(0, min(7, pitch - 1))
                axes.append({"kind": rng.choice(["repeat", "repeat-panel"]),
                             "division": division, "pitch": pitch, "panel": pitch - gap,
                             "gap": gap, "origin": rng.randint(-1000, 1000)})
            case.update(axes=axes, cell=[str(rng.randint(-20, 20)), str(rng.randint(-20, 20))])
            if index % 2 == 0:
                cells = [rng.choice([9007199254740993, -9007199254740995]), rng.randint(-20, 20)]
                case["binding"] = {"cell": list(map(str, cells)),
                                   "vertex": [rng.randint(-500, 500), rng.randint(-500, 500)],
                                   "anchor": [rng.choice([[0, 1], [1, 2], [1, 1]]) for _ in range(2)]}
                case["cell"] = [str(value + rng.randint(-2, 2)) for value in cells]
        elif kind == "panel":
            x, y = rng.randint(-80, 80), rng.randint(-80, 80)
            width, length = rng.randint(10, 90), rng.randint(10, 90)
            case.update(room=[x, y, x + rng.randint(20, 180), y + rng.randint(20, 180)],
                        width=width, length=length, gap=rng.randint(0, 7),
                        origin=[rng.randint(-100, 100), rng.randint(-100, 100)],
                        along=rng.choice(["u", "v"]), thickness=rng.randint(1, 12))
        else:
            along = rng.choice(["u", "v"])
            a = 917 * rng.randint(1, 4) + rng.randint(100, 800)
            b = 1832 * rng.randint(0, 2) + rng.randint(500, 1600)
            case.update(width=a if along == "v" else b,
                        height=b if along == "v" else a,
                        origin=[rng.randint(-500, 500), rng.randint(-500, 500)],
                        along=along, corner=rng.choice(["min-min", "min-max", "max-min", "max-max"]))
        cases.append(case)
    return cases


def shrink_candidates(case: dict) -> Iterator[dict]:
    """Finite, strictly simpler candidate sequence; root rechecks failure code.

    No assertion is weakened by shrinking. Invalid-input candidates are rejected
    by the same oracle/setup assertions and cannot count as the original failure.
    """
    if case["kind"] == "grid":
        for index in range(2):
            if case["axes"][index]["origin"]:
                smaller = deepcopy(case); smaller["axes"][index]["origin"] = 0
                yield smaller
            axis = case["axes"][index]
            for divisor in range(1, axis["division"]):
                if axis["pitch"] % divisor or (divisor == 1 and case["axes"][1-index]["division"] == 1):
                    continue
                smaller = deepcopy(case); smaller["axes"][index]["division"] = divisor
                yield smaller
        if case.get("binding"):
            for index in range(2):
                if case["binding"]["vertex"][index]:
                    smaller = deepcopy(case); smaller["binding"]["vertex"][index] = 0
                    yield smaller
                if int(case["binding"]["cell"][index]):
                    delta = int(case["cell"][index]) - int(case["binding"]["cell"][index])
                    smaller = deepcopy(case)
                    smaller["binding"]["cell"][index] = "0"
                    smaller["cell"][index] = str(delta)
                    yield smaller
                if case["binding"]["anchor"][index] != [0, 1]:
                    smaller = deepcopy(case); smaller["binding"]["anchor"][index] = [0, 1]
                    yield smaller
        else:
            for index in range(2):
                if int(case["cell"][index]):
                    smaller = deepcopy(case); smaller["cell"][index] = "0"
                    yield smaller
    elif case["kind"] == "panel":
        for index in range(2):
            if case["origin"][index]:
                smaller = deepcopy(case); smaller["origin"][index] = 0
                yield smaller
        for axis in range(2):
            span = case["room"][axis + 2] - case["room"][axis]
            for new_span in sorted({1, max(1, span // 2), span - 1}):
                if new_span < span:
                    smaller = deepcopy(case); smaller["room"][axis + 2] = smaller["room"][axis] + new_span
                    yield smaller
    else:
        for index in range(2):
            if case["origin"][index]:
                smaller = deepcopy(case); smaller["origin"][index] = 0
                yield smaller
        for field, decrement in (("width", 917 if case["along"] == "v" else 1832),
                                 ("height", 1832 if case["along"] == "v" else 917)):
            if case[field] - decrement > 400:
                smaller = deepcopy(case); smaller[field] -= decrement
                yield smaller
