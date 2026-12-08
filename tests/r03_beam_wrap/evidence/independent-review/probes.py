#!/usr/bin/env python3
"""Independent review probes; never mutate oracle or hand-written fixtures.

Run with Python -B. Expected observations below were specified manually from
D14 and D41/R41 arithmetic; this script does not read fixture expected values.
The original 48 interactive probes are made reproducible here and rerun.
"""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else
            "/workspace/scratch/7fc8b8152ac3/geometry-axiom").resolve()
HERE = ROOT / "tests/r03_beam_wrap"
FILES = ["oracle.py", "cases.json", "test_r03_beam_wrap_geometry_oracle.py", "README.md"]
CASES = {c["id"]: c["input"] for c in json.loads((HERE / "cases.json").read_text())}
SPEC = importlib.util.spec_from_file_location("independent_review_subject", HERE / "oracle.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
EVALUATE = MODULE.evaluate
RESULTS = []


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def snapshot():
    return {
        "head": git("rev-parse", "HEAD"),
        "git_blobs": {name: git("hash-object", str(HERE / name)) for name in FILES},
        "sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in FILES},
    }


SOURCE_BEFORE = snapshot()


def value(case="narrow-26-explicit-bottom-26"):
    return deepcopy(CASES[case])


def get_path(result, path):
    for key in path.split("."):
        result = result[key]
    return result


def exact_equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return set(actual) == set(expected) and all(exact_equal(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(exact_equal(a, e) for a, e in zip(actual, expected))
    return actual == expected


def valid(name, candidate, expected):
    before = deepcopy(candidate)
    actual = EVALUATE(candidate)
    if candidate != before:
        raise AssertionError(name + ": input mutated")
    checked = {}
    for path, target in expected.items():
        got = get_path(actual, path)
        if not exact_equal(got, target):
            raise AssertionError(name + ": " + path + " expected=" + repr(target) + " actual=" + repr(got))
        checked[path] = got
    for key in ("members", "support_relations"):
        if actual[key] is not None:
            raise AssertionError(name + ": unknown result became a member/support claim")
    for key in ("complete_wrap", "product_authorized", "native_validated"):
        if actual[key] is not False:
            raise AssertionError(name + ": authorization/completion claim")
    if actual["status"] != "underdetermined":
        raise AssertionError(name + ": loss of underdetermined status")
    RESULTS.append({"name": name, "kind": "valid", "result": "pass", "input_unchanged": True,
                    "input": before, "expected": expected, "observed": checked})


def invalid(name, candidate, code):
    before = deepcopy(candidate)
    try:
        EVALUATE(candidate)
    except ValueError as exc:
        message = str(exc)
        if message.split(":", 1)[0] != code:
            raise AssertionError(name + ": expected " + code + " got " + message)
    else:
        raise AssertionError(name + ": invalid input accepted")
    if candidate != before:
        raise AssertionError(name + ": rejected input mutated")
    RESULTS.append({"name": name, "kind": "invalid", "result": "rejected", "code": code,
                    "input_unchanged": True, "input": before, "error": message})


# 1. Same physical bottom plane with negative N and negative structure side.
x = value()
x["face"].update(origin=[1800, 1487, 2361], U=[-1, 0, 0], V=[0, 1, 0], N=[0, 0, -1], side=-1)
valid("horizontal_negative_N_and_side", x, {
    "geometry.face.projected_beam": {"u": [0, 1800], "v": [0, 26], "q": [39, 339]},
    "geometry.face.board_back_bounds": [0, -26, 1800, 0],
    "geometry.face.board_back_frame": {"origin": [1800, 1487, 2367], "U": [-1, 0, 0], "V": [0, -1, 0], "N": [0, 0, 1]},
})
# 2. Width need not be local v; swap local axes with a valid handedness.
x = value()
x["face"].update(U=[0, 1, 0], V=[1, 0, 0], N=[0, 0, -1], side=-1,
                 bounds=[0, 0, 26, 1800], width_axis="u")
valid("transverse_width_u_signed_frame", x, {
    "geometry.face.projected_beam": {"u": [0, 26], "v": [0, 1800], "q": [39, 339]},
    "geometry.face.board_back_bounds": [0, -1800, 26, 0],
    "geometry.face.stock_width_check.face_width": 26,
})
# 3. y-directed beam; a side plane measures normal distance along -x.
x = value("y-beam-negative-coordinates")
x["face"] = {"kind": "side", "origin": [-10, -200, 2400], "U": [0, 1, 0], "V": [0, 0, 1],
             "N": [1, 0, 0], "side": -1, "bounds": [0, 0, 1800, 300],
             "panel_thickness": 6, "timber_depth": 33, "width_axis": None}
valid("y_beam_negative_x_side_tangent", x, {
    "geometry.face.projected_beam": {"u": [0, 1800], "v": [0, 300], "q": [39, 140]},
    "geometry.face.board_back_frame": {"origin": [-16, -200, 2400], "U": [0, 1, 0], "V": [0, 0, -1], "N": [-1, 0, 0]},
    "geometry.face.board_intersects": False, "geometry.face.timber_intersects": False,
})
# 4. Beam's upper end at q=6 occupies board, only touches timber.
x = value(); x["beam"].update(top=2367, depth=300)
valid("board_only_at_interface", x, {
    "geometry.face.projected_beam.q": [-294, 6],
    "geometry.face.board_intersects": True, "geometry.face.timber_intersects": False,
})
# 5. Beam top at q=0 only contacts the front of the board layer.
x = value(); x["beam"].update(top=2361, depth=300)
valid("beam_touches_design_plane", x, {
    "geometry.face.projected_beam.q": [-300, 0],
    "geometry.face.board_intersects": False, "geometry.face.timber_intersects": False,
})
# 6. q=5..305 has positive overlap with both 0..6 and 6..39.
x = value(); x["beam"].update(top=2666, depth=300)
valid("both_layers_positive", x, {
    "geometry.face.projected_beam.q": [5, 305],
    "geometry.face.board_intersects": True, "geometry.face.timber_intersects": True,
})
# 7. Rectangles meet only at one planar corner; q overlap cannot create volume.
x = value("planar-touch-no-layer-cut")
x["face"].update(origin=[-100, 1350, 2500], bounds=[0, 0, 100, 100])
valid("planar_corner_touch", x, {
    "geometry.face.planar_relation": "touching", "geometry.face.board_intersects": False,
    "geometry.face.timber_intersects": False,
})
# 8. One planar direction touches, the other is separated by 1 mm.
x = value("planar-touch-no-layer-cut")
x["face"].update(origin=[-101, 1350, 2500], bounds=[0, 0, 100, 100])
valid("one_axis_touch_other_separate", x, {
    "geometry.face.planar_relation": "separated", "geometry.face.board_intersects": False,
    "geometry.face.timber_intersects": False,
})
# 9. Room inclusion is observed, not treated as a formal World affiliation.
x = value("room-center-x"); x["beam"].update(center=-10, width=100)
valid("outside_room_is_observation", x, {
    "geometry.beam.room_footprint_inside": False,
    "geometry.beam.transverse_clearances": [-60, 2960],
})
# 10. Negative heights remain signed integers.
x = value("room-center-x"); x["room"]["min"][2] = -1000; x["beam"].update(top=-100, depth=300)
valid("negative_elevations", x, {
    "geometry.beam.bottom": -400, "geometry.beam.world_min": [0, 1450, -400],
    "geometry.beam.world_max": [1800, 1550, -100],
})
# 11. Width=1 at negative center allocates its extra millimetre to the positive side.
x = value("room-center-x"); x["beam"].update(center=-1, width=1)
valid("one_mm_odd_width_negative_center", x, {
    "geometry.beam.world_min": [0, -1, 2400], "geometry.beam.world_max": [1800, 0, 2700],
})

# 37 negative probes, all independent of fixture expected geometry.
CHANGES = [
    ("room", {"unknown": 0}, "S2_SCHEMA"),
    ("beam", {"unknown": 0}, "S2_SCHEMA"),
    ("face", {"unknown": 0}, "S2_SCHEMA"),
    ("beam", {"width": -1}, "S2_BEAM_SIZE"),
    ("beam", {"depth": -1}, "S2_BEAM_SIZE"),
    ("beam", {"depth": 0}, "S2_BEAM_SIZE"),
    ("beam", {"width": 1.0}, "S2_INTEGER"),
    ("beam", {"width": True}, "S2_INTEGER"),
    ("beam", {"start": 0, "end": 0}, "S2_BEAM_SIZE"),
    ("beam", {"start": -100000000, "end": 100000000}, "S2_RANGE"),
    ("beam", {"top": -99999999, "depth": 2}, "S2_RANGE"),
    ("beam", {"center": -100000000, "width": 3}, "S2_RANGE"),
    ("beam", {"center": 100000000, "width": 1}, "S2_RANGE"),
    ("room", {"min": [-100000000, 0, 0], "max": [100000000, 3000, 2800]}, "S2_RANGE"),
    ("room", {"min": [False, 0, 0]}, "S2_INTEGER"),
    ("face", {"side": True}, "S2_INTEGER"),
    ("face", {"side": 0}, "S2_SIDE"),
    ("face", {"side": 2}, "S2_SIDE"),
    ("face", {"U": [True, 0, 0]}, "S2_INTEGER"),
    ("face", {"origin": [0.0, 1487, 2361]}, "S2_INTEGER"),
    ("face", {"bounds": [0, 0, 1800, True]}, "S2_INTEGER"),
    ("face", {"bounds": [-100000000, 0, 100000000, 26]}, "S2_RANGE"),
    ("face", {"panel_thickness": -1}, "S2_FACE_SIZE"),
    ("face", {"timber_depth": 0}, "S2_FACE_SIZE"),
    ("face", {"panel_thickness": 60000000, "timber_depth": 60000000}, "S2_RANGE"),
    ("face", {"origin": [100000000, 0, 2361]}, "S2_RANGE"),
    ("face", {"origin": [0, 1487, 99999990]}, "S2_RANGE"),
    ("face", {"V": [1, 0, 0]}, "S2_FRAME"),
    ("face", {"N": [0, 0, -1]}, "S2_FRAME"),
    ("face", {"kind": "side", "width_axis": None}, "S2_FACE_KIND"),
    ("face", {"kind": "independent", "width_axis": "u"}, "S2_WIDTH_AXIS"),
]
for group, change, code in CHANGES:
    x = value(); x[group].update(change)
    invalid(group + ":" + json.dumps(change, sort_keys=True), x, code)
invalid("root-array", [], "S2_SCHEMA")
x = value(); x["face"] = []; invalid("face-array", x, "S2_SCHEMA")
x = value(); x["beam"] = []; invalid("beam-array", x, "S2_SCHEMA")
x = value(); del x["face"]; invalid("root-missing-face", x, "S2_REQUIRED_INPUT")
x = value(); x["extra"] = 0; invalid("root-extra", x, "S2_SCHEMA")
x = value(); x["timber_width"] = -27; invalid("stock-negative", x, "S2_TIMBER_SIZE")

SOURCE_AFTER = snapshot()
if SOURCE_BEFORE["git_blobs"] != SOURCE_AFTER["git_blobs"]:
    raise AssertionError("source contents changed during review")
valid_count = sum(x["kind"] == "valid" for x in RESULTS)
invalid_count = sum(x["kind"] == "invalid" for x in RESULTS)
assert (valid_count, invalid_count, len(RESULTS)) == (11, 37, 48)
print(json.dumps({
    "schema": "r03-wrap-independent-review/2",
    "run_utc": datetime.now(timezone.utc).isoformat(),
    "repo": str(ROOT),
    "source_before": SOURCE_BEFORE,
    "source_after": SOURCE_AFTER,
    "probes_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "scope": "partial geometry research oracle; no product/native/App acceptance",
    "valid": valid_count, "invalid": invalid_count, "passed": len(RESULTS),
    "checks": RESULTS,
}, ensure_ascii=False, indent=2))
