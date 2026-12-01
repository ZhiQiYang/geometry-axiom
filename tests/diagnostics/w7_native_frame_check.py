#!/usr/bin/env python3
"""Check W7 local u/v projection against actual native world vertices.

Example: python -B tests/diagnostics/w7_native_frame_check.py \
    --bridge /path/to/bridge --out /path/to/receipt.json
The test imports no product geometry implementation into its expected values.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback


def require(condition, marker, detail=None):
    if not condition:
        raise AssertionError(marker + (": " + repr(detail) if detail is not None else ""))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--bridge", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve(); bridge = args.bridge.resolve(); output = args.out.resolve()
    sys.path.insert(0, str(repo / "tests"))
    import test_r03_beam_native as test
    from r03_composition import api
    from r03_composition.beam_cases import beam_case

    os.environ["GEOMETRY_TEST_BRIDGE"] = str(bridge)
    test.BeamNative.setUpClass()
    harness = test.BeamNative("test_N02_split_both_axes_and_four_corners_every_member")
    harness.setUp()
    records = dict(schema="geometry-w7-native-frame-check/1", repo=str(repo), binary=str(bridge),
                   binarySha256=hashlib.sha256(bridge.read_bytes()).hexdigest(), cases=[], valid=False)
    try:
        for u, v, U, V in (("+x", "+y", (1, 0), (0, 1)), ("+y", "-x", (0, 1), (-1, 0)),
                            ("-x", "-y", (-1, 0), (0, -1)), ("-y", "+x", (0, -1), (1, 0))):
            for transpose in (False, True):
                case = beam_case(transpose=transpose)
                outer = case["room"]["outer"]; r = case["obstacles"][0]["rect"]
                origin = (10000, -12000)

                def world(x, y):
                    return tuple(origin[k] + x * U[k] + y * V[k] for k in (0, 1))

                points = " ".join(",".join(map(str, p)) for p in outer)
                harness.ok("reset")
                harness.ok(f"line surface 1 origin {origin[0]} {origin[1]} 2500 u {u} v {v} outline {points}")
                harness.seed_sources()
                corners = [world(x, y) for x in (r[0], r[2]) for y in (r[1], r[3])]
                lo = [min(q[k] for q in corners) for k in (0, 1)]
                hi = [max(q[k] for q in corners) for k in (0, 1)]
                axis = 0 if hi[0] - lo[0] > hi[1] - lo[1] else 1
                other = 1 - axis
                harness.ok(f'line beam 20 along {"xy"[axis]} from {lo[axis]} to {hi[axis]} at {(lo[other]+hi[other])//2} width {hi[other]-lo[other]} depth 300 top 2700')
                harness.selected = ["b20"]
                before = harness.snapshot()
                reply = harness.preview(corner=case["layout"]["corner"], along=case["layout"]["lengthAlong"])
                require(reply.get("ok") and reply.get("preview", {}).get("valid"), "W7_LOCAL_FRAME_VALID", (u, v, transpose, reply))
                expected = api.evaluate(case); actual = reply["preview"]
                require(expected["status"] == "geometry_ok", "W7_LOCAL_FRAME_ORACLE")
                require(expected["seams"] == actual["seams"] and expected["marks"] == actual["marks"], "W7_LOCAL_FRAME_GLOBAL_LINES")
                require(actual["beam"]["projectedRect"] == r, "W7_LOCAL_FRAME_PROJECTED_BEAM", (actual["beam"], r))
                require(len(actual["members"]) == len(expected["members"]), "W7_LOCAL_FRAME_FULL_COUNT")
                for member, wanted in zip(actual["members"], expected["members"]):
                    require(member["rect"] == wanted["rect"], "W7_LOCAL_FRAME_LOCAL_FOOTPRINT")
                    mr = wanted["rect"]
                    want = sorted((*world(x, y), z) for x in (mr[0], mr[2]) for y in (mr[1], mr[3]) for z in wanted["z"])
                    require(want == test.vertices(member["geometry"]), "W7_LOCAL_FRAME_WORLD_EIGHT_VERTICES")
                require(harness.snapshot() == before, "W7_LOCAL_FRAME_PREVIEW_ZERO_WRITE")
                require(harness.terminal(reply, cancel=True).get("cancelled"), "W7_LOCAL_FRAME_CANCEL")
                require(harness.snapshot() == before, "W7_LOCAL_FRAME_CANCEL_ZERO_WRITE")
                records["cases"].append(dict(u=u, v=v, transpose=transpose, memberCount=len(actual["members"]),
                    projectedRect=actual["beam"]["projectedRect"], components=actual["beam"]["components"],
                    everyEightVertices=True, previewAndCancelZeroWrite=True))
        records["valid"] = len(records["cases"]) == 8
    except Exception as exc:
        records["error"] = type(exc).__name__ + ": " + str(exc)
        traceback.print_exc()
    finally:
        harness.doCleanups()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print(json.dumps(dict(valid=records["valid"], cases=len(records["cases"]), receipt=str(output))))
    return 0 if records["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
