"""Y7 exact R43 projection from the preserved independent Z2 output.

No product, Z2 module or generator is imported. The inputs are a saved Y7 case
and Z2's original members/panels. D43 supplies signed source indices; R43
supplies open-interval continuous bearing and maximal equal-value segments.
This bounded checker supports the current Y7 rectangle/no-obstacle/+N scope.
It does not claim to cover research holes, columns, FT02, stagger or R-butt.

Running this against stored replies is a new offline verification of an old
native execution. It is never labelled as another native execution.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import sys


class SupportInfrastructureError(RuntimeError):
    """The independent expected result cannot be established from these sources."""


class SupportScopeError(SupportInfrastructureError):
    pass


def _integer(value, label):
    if type(value) is not int:
        raise AssertionError(f"Y7_R03_SUPPORT_INTEGER: {label}: {value!r}")
    return value


def _rect(value):
    if not isinstance(value, list) or len(value) != 4:
        raise AssertionError("Y7_R03_SUPPORT_RECT_SHAPE")
    for x in value:
        _integer(x, "rect")
    if value[0] >= value[2] or value[1] >= value[3]:
        raise AssertionError("Y7_R03_SUPPORT_RECT_EMPTY")
    return value


def _source_bodies(case):
    """D43 periodic bodies, clipped to the explicit rectangle; exact signed k."""
    p, bounds = case["parameters"], _rect(case["bounds"])
    length_axis = "uv".index(case["layout"]["lengthAlong"])
    starts = case["layout"]["corner"].split("-")
    gap = _integer(p["gap"], "gap")
    answer = []
    for axis in (0, 1):
        size = _integer(p["panelLength"] if axis == length_axis else p["panelWidth"], "panel size")
        lo, hi = bounds[axis], bounds[axis+2]
        origin = lo if starts[axis] == "min" else hi-size
        pitch = size+gap
        # Positive overlap: origin+k*pitch+size > lo and origin+k*pitch < hi.
        first, last = (lo-origin-size)//pitch+1, (hi-origin-1)//pitch
        bodies = {k: [max(lo, origin+k*pitch), min(hi, origin+k*pitch+size)]
                  for k in range(first, last+1)}
        answer.append(dict(origin=origin, size=size, pitch=pitch, bodies=bodies))
    return answer


def _depth(panel, members, axis, tangent_twice, edge, inward):
    """Walk exact open cells from the true board edge until either material ends.

    This arrangement walk differs from the native implementation's merged
    footprint intervals. It uses no reported support, bearing_runs or widths.
    """
    other = 1-axis
    cells = [r for r in panel["cells"] if 2*r[other] < tangent_twice < 2*r[other+2]]
    wood = [r for r in members if 2*r[other] < tangent_twice < 2*r[other+2]]
    events = {edge}
    for r in cells+wood:
        events.update(x for x in (r[axis], r[axis+2]) if (x-edge)*inward > 0)
    points = sorted(events, reverse=inward < 0)
    reached = edge
    for begin, end in zip(points, points[1:]):
        normal_twice = begin+end
        panel_here = any(2*r[axis] < normal_twice < 2*r[axis+2] for r in cells)
        wood_here = any(2*r[axis] < normal_twice < 2*r[axis+2] for r in wood)
        if not panel_here or not wood_here:
            break
        reached = end
    return abs(reached-edge)


def _expected_support(case, evaluation):
    """Return every ordered protocol row and the independently derived flag."""
    result = evaluation["oracle"]
    data = evaluation["input"]
    bounds = case["bounds"]
    ring = [[bounds[0], bounds[1]], [bounds[2], bounds[1]],
            [bounds[2], bounds[3]], [bounds[0], bounds[3]]]
    if (case["outline"] != ring or data["room"]["outer"] != ring or data["obstacles"] or
            data["policies"]["seam_retreat"] != "none" or data["policies"]["r_butt"] or
            case["template"]["id"] != "flat-ceiling" or case["template"]["version"] not in (1, 2)):
        raise SupportScopeError("Y7_R03_SUPPORT_SCOPE: requires current immutable rectangular main subset")
    if result.get("status") != "geometry_ok":
        raise SupportScopeError("Y7_R03_SUPPORT_SCOPE: only checked, accepted Z2 geometry has an exact output projection")
    panels = result["panels"]
    members = [_rect(member["rect"]) for member in result["members"]]
    sources = _source_bodies(case)
    wanted_panels = Counter(tuple([x[0], y[0], x[1], y[1]])
                            for x, y in product(sources[0]["bodies"].values(), sources[1]["bodies"].values()))
    actual_panels = Counter(tuple(_rect(panel["nominal"])) for panel in panels)
    if actual_panels != wanted_panels:
        raise AssertionError("Y7_R03_SUPPORT_SOURCE_PANELS: Z2 panels differ from complete D43 source bodies")
    for panel in panels:
        if panel["cells"] != [panel["nominal"]]:
            raise SupportScopeError("Y7_R03_SUPPORT_SCOPE: current rectangle must retain its exact single board cell")
    threshold = Fraction(case["threshold"]["num"], case["threshold"]["den"])
    rows = []
    for axis, source in enumerate(sources):
        other = 1-axis
        for k in sorted(source["bodies"]):
            if k+1 not in source["bodies"]:
                continue
            left_at = source["origin"]+k*source["pitch"]+source["size"]
            right_at = source["origin"]+(k+1)*source["pitch"]
            left_panels = [p for p in panels if p["nominal"][axis+2] == left_at]
            right_panels = [p for p in panels if p["nominal"][axis] == right_at]
            # Board vertices are essential: tangent gaps are not effective
            # two-panel seams, even when a timber spans across that gap.
            cuts = sorted({x for p in left_panels+right_panels for cell in p["cells"]
                           for x in (cell[other], cell[other+2])} |
                          {x for r in members for x in (r[other], r[other+2])})
            for lo, hi in zip(cuts, cuts[1:]):
                tangent_twice = lo+hi
                left = [p for p in left_panels if any(2*r[other] < tangent_twice < 2*r[other+2]
                                                    and r[axis+2] == left_at for r in p["cells"])]
                right = [p for p in right_panels if any(2*r[other] < tangent_twice < 2*r[other+2]
                                                      and r[axis] == right_at for r in p["cells"])]
                if not left or not right:
                    continue
                if len(left) != 1 or len(right) != 1:
                    raise AssertionError("Y7_R03_SUPPORT_AMBIGUOUS_SOURCE_PANEL")
                dl = _depth(left[0], members, axis, tangent_twice, left_at, -1)
                dr = _depth(right[0], members, axis, tangent_twice, right_at, 1)
                row = dict(axis="uv"[axis], k=str(k), range=[lo, hi], left=dl, right=dr,
                           supported=dl >= threshold and dr >= threshold)
                # Finite cut points do not split equal adjacent values (R43).
                if (rows and rows[-1]["axis"] == row["axis"] and rows[-1]["k"] == row["k"] and
                        rows[-1]["range"][1] == lo and rows[-1]["left"] == dl and rows[-1]["right"] == dr):
                    rows[-1]["range"][1] = hi
                else:
                    rows.append(row)
    return dict(support=rows, supportComplete=all(row["supported"] for row in rows))


def expected_support(case, evaluation):
    """Build the expected result; malformed/unbound source is never a native red.

    This standalone checker verifies case_id. The integrating adapter must
    additionally verify evaluation.main and evaluation.input == oracle_input(case)
    and raise its OracleInfrastructureError before calling this API.
    """
    try:
        if (not isinstance(case, dict) or not isinstance(case.get("id"), str) or
                not isinstance(evaluation, dict) or evaluation.get("case_id") != case["id"]):
            raise SupportInfrastructureError("Y7_R03_SUPPORT_CASE_BINDING")
        return _expected_support(case, evaluation)
    except SupportInfrastructureError:
        raise
    except (AssertionError, KeyError, IndexError, TypeError, ValueError, AttributeError, ArithmeticError) as exc:
        raise SupportInfrastructureError(f"Y7_R03_SUPPORT_EXPECTED_UNRESOLVED: {type(exc).__name__}: {exc}") from exc


def _exact(actual, expected, path="support"):
    if type(actual) is not type(expected):
        raise AssertionError(f"Y7_R03_SUPPORT_TYPE: {path}: {type(actual).__name__} != {type(expected).__name__}")
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise AssertionError(f"Y7_R03_SUPPORT_KEYS: {path}")
        for key in expected:
            _exact(actual[key], expected[key], path+"."+key)
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise AssertionError(f"Y7_R03_SUPPORT_COUNT: {path}: {len(actual)} != {len(expected)}")
        for i, value in enumerate(expected):
            _exact(actual[i], value, f"{path}[{i}]")
    elif actual != expected:
        raise AssertionError(f"Y7_R03_SUPPORT_VALUE: {path}: {actual!r} != {expected!r}")


def assert_support_matches(case, evaluation, preview):
    expected = expected_support(case, evaluation)
    if not isinstance(preview, dict):
        raise AssertionError("Y7_R03_SUPPORT_NATIVE_PREVIEW_SHAPE")
    _exact(preview.get("support"), expected["support"])
    _exact(preview.get("supportComplete"), expected["supportComplete"], "supportComplete")
    return dict(rows=len(expected["support"]), exact_values=True, exact_order=True,
                complete_enumeration=True, source="Z2 members/panels plus explicit D43 inputs")


def check_saved_result(path):
    """Enumerate every framing preview, including cross-family attempts.

    A rejected PENDING reply is a counted rejection. A successful reply without
    its saved oracle is unresolved infrastructure, never a silent skip.
    """
    path = Path(path)
    receipt = dict(path=str(path.resolve()), bytes=None, sha256=None, family=None, original_status=None,
                   all=0, rejected=0, accepted=0, checked=0, matched=0, unresolved=0, rows=0,
                   rejected_codes={}, semantic_failures=[], infrastructure=[], out_of_scope=[])
    try:
        content = path.read_bytes()
        receipt.update(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        record = json.loads(content)
        receipt.update(family=record.get("case", {}).get("family"), original_status=record.get("status"))
        commands = record["commands"]
        if not isinstance(commands, list):
            raise TypeError("commands must be an array")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        receipt["unresolved"] += 1
        receipt["infrastructure"].append(dict(error="Y7_R03_SUPPORT_SAVED_SOURCE: "+str(exc)))
        return receipt
    for index, command in enumerate(commands):
        command_text = command.get("command", "") if isinstance(command, dict) else ""
        if not isinstance(command_text, str) or command_text.split(maxsplit=1)[:1] != ["framing-template-preview"]:
            continue
        receipt["all"] += 1
        reply = command.get("reply")
        if isinstance(reply, dict) and reply.get("ok") is False:
            receipt["rejected"] += 1
            code = str(reply.get("code", "<missing-code>"))
            receipt["rejected_codes"][code] = receipt["rejected_codes"].get(code, 0)+1
            continue
        if not isinstance(reply, dict) or reply.get("ok") is not True:
            receipt["unresolved"] += 1
            receipt["infrastructure"].append(dict(command_index=index, error="Y7_R03_SUPPORT_REPLY_UNRESOLVED"))
            continue
        receipt["accepted"] += 1
        evaluation = command.get("oracle", record.get("oracle"))
        try:
            if evaluation is None:
                raise SupportInfrastructureError("Y7_R03_SUPPORT_MISSING_SAVED_ORACLE")
            try:
                case = record["case"]["geometry"]
            except (KeyError, TypeError) as exc:
                raise SupportInfrastructureError("Y7_R03_SUPPORT_MISSING_SAVED_CASE") from exc
            # Import only the input adapter, not the Z2 evaluator. This call
            # reconstructs the submitted input and verifies source identity;
            # it does not execute native code or the independent oracle.
            try:
                root = str(Path(__file__).resolve().parents[1])
                if root not in sys.path:
                    sys.path.insert(0, root)
                from tests.property_y7_oracle import assert_evaluation_source
                assert_evaluation_source(case, evaluation)
            except (ImportError, RuntimeError) as exc:
                raise SupportInfrastructureError("Y7_R03_SUPPORT_SOURCE_BINDING: " + str(exc)) from exc
            check = assert_support_matches(case, evaluation, reply.get("preview"))
        except SupportScopeError as exc:
            receipt["unresolved"] += 1
            receipt["out_of_scope"].append(dict(command_index=index, error=str(exc)))
        except SupportInfrastructureError as exc:
            receipt["unresolved"] += 1
            receipt["infrastructure"].append(dict(command_index=index, error=str(exc)))
        except AssertionError as exc:
            receipt["checked"] += 1
            receipt["semantic_failures"].append(dict(command_index=index, error=str(exc)))
        else:
            receipt["checked"] += 1
            receipt["matched"] += 1
            receipt["rows"] += check["rows"]
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, action="append", default=[])
    parser.add_argument("--tree", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        print(json.dumps(dict(status="infrastructure", error="Y7_R03_SUPPORT_OUTPUT_EXISTS", path=str(args.output))))
        raise SystemExit(2)
    paths = args.result + (sorted(args.tree.glob("*/result.json")) if args.tree else [])
    source_errors = []
    if not paths:
        source_errors.append("Y7_R03_SUPPORT_EMPTY_SOURCE_SET")
    if len({str(path.resolve()) for path in paths}) != len(paths):
        source_errors.append("Y7_R03_SUPPORT_DUPLICATE_SOURCE_PATH")
    receipts = [check_saved_result(path) for path in paths]
    report = dict(schema="y7-r03-support-offline-verification/2",
                  native_execution="not rerun; original saved responses retained",
                  oracle_execution="not rerun; original saved Z2 output retained",
                  source_binding="case_id, pinned main, original Z2 identity, and exact regenerated input are verified",
                  checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  files=receipts, source_errors=source_errors,
                  **{key: sum(r[key] for r in receipts) for key in
                     ("all", "rejected", "accepted", "checked", "matched", "unresolved", "rows")},
                  semantic_failures=sum(len(r["semantic_failures"]) for r in receipts),
                  infrastructure=sum(len(r["infrastructure"]) for r in receipts),
                  out_of_scope=sum(len(r["out_of_scope"]) for r in receipts))
    if not report["accepted"] and not source_errors:
        source_errors.append("Y7_R03_SUPPORT_NO_ACCEPTED_REPLY_TO_VERIFY")
    report["infrastructure"] += len(source_errors)
    report["unresolved"] += len(source_errors)
    exit_code = 2 if report["unresolved"] else 1 if report["semantic_failures"] else 0
    report.update(status="infrastructure" if exit_code == 2 else "fail" if exit_code == 1 else "pass", exit_code=exit_code)
    # Exclusive creation is atomic: an existing original is never overwritten.
    try:
        with args.output.open("x", encoding="utf-8") as output:
            output.write(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    except OSError as exc:
        print(json.dumps(dict(status="infrastructure", error="Y7_R03_SUPPORT_OUTPUT: "+str(exc))))
        raise SystemExit(2)
    print(json.dumps({k: report[k] for k in ("status", "all", "rejected", "accepted", "checked", "unresolved", "rows", "semantic_failures", "infrastructure", "out_of_scope")}))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
