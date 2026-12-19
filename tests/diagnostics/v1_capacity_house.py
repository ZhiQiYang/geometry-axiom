#!/usr/bin/env python3
"""Repeatable capacity planning model; this is not a native success test.

The frozen oracle constructs geometry and runs its independent checks. Counting
guide projections here records a proposed persistent spelling for future shapes;
it does not assert that the current native R03 bridge accepts those shapes/RC.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import types

BASE = "f9c911cb17028e1fac633f15a0823f839de00ede"
ORACLE = "geometry-core/framing-template/oracle/framing_oracle.py"
ROOMS = "geometry-core/framing-template/oracle/rooms.json"


def frozen(repo, ref, path):
    return subprocess.check_output(["git", "-C", str(repo), "show", f"{ref}:{path}"])


def rectangle(width, height):
    return {"outer": [[0, 0], [width, 0], [width, height], [0, height]]}


def quantities(result, params):
    # A is across main supports; B is across secondary supports. Axis belongs
    # in the key: identical numeric coordinates on different axes are not one
    # guide. A shifted main split by a hole still needs only one shared line.
    secondary = sorted({t["at"] for t in result["timbers"]
                        if t["kind"] == "secondary"
                        and (t.get("role") != "seam"
                             or t["at"] not in result["seams_b"])})
    shifted = sorted({t["rect"][result["a"]] + params["w"] // 2
                      for t in result["timbers"]
                      if t["kind"] == "main" and t.get("shift", 0) != 0})
    return {
        "timbers": len(result["timbers"]),
        "secondary_offset_lines": secondary,
        "shifted_main_lines": shifted,
        "guide_projection": len(secondary) + len(shifted),
        "spec_projection": len(secondary) + len(shifted),
        "seams_a": list(result["seams_a"]),
        "seams_b": list(result["seams_b"]),
    }


def run_case(module, name, room, params):
    layouts = []
    for index, layout in enumerate(module.LAYOUTS):
        result = module.build(room, layout, params)
        failures = module.check(result, params)
        verdict, problems = module.verdict(result, params, failures)
        item = {"layout_index": index, "layout": layout,
                "verdict": verdict, "check_failures": failures,
                "verdict_problems": problems, "conflicts": result["conflicts"],
                "core_limits": result["core_limits"], **quantities(result, params)}
        layouts.append(item)
    return {"name": name, "input": room, "layouts": layouts,
            "max_timbers": max(item["timbers"] for item in layouts),
            "max_secondary_lines": max(len(item["secondary_offset_lines"]) for item in layouts),
            "max_guide_projection": max(item["guide_projection"] for item in layouts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--ref", default=BASE,
                        help="Freeze oracle and case inputs at this git revision")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    revision = subprocess.check_output(
        ["git", "-C", str(args.repo), "rev-parse", "--verify", args.ref], text=True).strip()
    source, raw_rooms = (frozen(args.repo, revision, path) for path in (ORACLE, ROOMS))
    module = types.ModuleType("capacity_frozen_oracle")
    module.__file__ = ORACLE
    exec(compile(source, ORACLE, "exec"), module.__dict__)
    spec = json.loads(raw_rooms)
    params = spec["params"]
    cases = dict(spec["rooms"])
    cases.update({"F6餐廳": rectangle(3740, 3301),
                  "F7第三臥室": rectangle(3000, 3301),
                  "F8衛浴": rectangle(1800, 2200)})
    rooms = [run_case(module, name, room, params) for name, room in cases.items()]
    scenarios = []
    for count in (6, 7, 8):
        selected = rooms[:count]
        geometry_guides = sum(room["max_guide_projection"] for room in selected)
        helpers = {"room_reference_lines": count * 2,
                   "beam_edge_lines": 12 * 2, "column_axis_lines": 6 * 2}
        scenarios.append({
            "ceilings": count,
            "timber_upper_sum": sum(room["max_timbers"] for room in selected),
            "guide_projection_upper_sum": geometry_guides,
            "helper_line_planning_assumptions": helpers,
            "guide_budget": geometry_guides + sum(helpers.values()),
            "guide_candidate_limit": 128,
            "guide_headroom": 128 - geometry_guides - sum(helpers.values()),
            "native_framing_record_projection": {
                "source_boundaries": count, "source_placements": count,
                "derived_placements": count, "placement_total": 2 * count,
                "finish_surfaces": count, "panel_fills": count,
                "grid_applications": count},
            "separate_rectangular_six_face_spaces_projection": {
                "spaces": count, "boundaries": 6 * count,
                "placements_plus_framing_hosts": 7 * count,
                "one_extra_source_host_placement": 7 * count + 1},
        })
    single = rooms[5]["layouts"][0]
    bad = [{"room": room["name"], "layout_index": item["layout_index"],
            "verdict": item["verdict"], "check_failures": item["check_failures"]}
           for room in rooms for item in room["layouts"]
           if item["verdict"] != "buildable" or item["check_failures"]]
    report = {
        "schema": "world-capacity-house-model/1", "revision": revision,
        "inputs": [{"path": path, "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest()}
                   for path, raw in ((ORACLE, source), (ROOMS, raw_rooms))],
        "params": params, "room_count": len(rooms), "layout_count": 8,
        "checked_combinations": sum(len(room["layouts"]) for room in rooms),
        "all_buildable_with_no_check_failures": not bad,
        "invalid_cases": bad, "rooms": rooms, "scenarios": scenarios,
        "actual_3740_by_3301_left_top_long_axis_y": single,
        "notes": [
            "F1-F5 are the pinned oracle cases; F6-F8 are explicit planning inputs, not observations of the user's entire house.",
            "Maxima are per-room/component upper sums; timber and guide maxima may use different layouts.",
            "Guide projection counts non-grid secondary centers and shifted-main centers as shared authored lines; another valid reference spelling may need fewer guides.",
            "One generated spec per projected guide follows current framing persistence style; increasing guides alone does not lift named-spec capacity64.",
            "Helper allocation is 2 reference lines/room, 2 edge lines/beam for12 beams, 2 axes/column for6 columns. It is a planning budget, not extra native RC construction.",
            "Native R03 currently rejects a World containing RC; hole outlines in the oracle are not native RC records.",
            "The separate six-face-space projection is for rectangular enclosures only. Polygonal rooms cannot be made valid merely by increasing enclosure member capacity.",
            "Panel tiles are derived geometry, not one persistent placement per tile.",
            "This script does not measure native World bytes, runtime, saves, browser behavior, or mutation withdrawals.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for room in rooms:
        compact = [[item["timbers"], len(item["secondary_offset_lines"]),
                    item["guide_projection"], item["verdict"]] for item in room["layouts"]]
        print(room["name"], json.dumps(compact, ensure_ascii=False),
              "max", room["max_timbers"], room["max_secondary_lines"], room["max_guide_projection"])
    print(json.dumps({"output": str(args.output), "checked_combinations": report["checked_combinations"],
                      "all_buildable_with_no_check_failures": not bad,
                      "scenarios": scenarios}, ensure_ascii=False))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
