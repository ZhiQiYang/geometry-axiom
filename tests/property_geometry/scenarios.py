"""Seeded legal scenes and operations; no product constructors are imported."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import random
import secrets
import tempfile
import time

from .driver import Bridge, CheckFailure, InfrastructureError, require
from .predicates import check_snapshot


def generate_case(seed, steps=8):
    rng = random.Random(seed)
    width, height = rng.randrange(20, 51)*80, rng.randrange(20, 41)*80
    axes = rng.choice([("+x", "+y"), ("+y", "+z"), ("+z", "+x"),
                       ("-x", "+y"), ("+x", "-y")])
    params = {"width": width, "height": height, "x": rng.randrange(-8, 9)*80,
              "y": rng.randrange(-8, 9)*80, "axes": axes,
              "origin": [rng.randrange(-100, 101), rng.randrange(-100, 101), 2500],
              "A": rng.choice([20, 21, 27, 28]), "B": rng.choice([30, 33, 35]),
              "shape": rng.choice(["rectangle", "notch", "hole"])}
    # Every case exercises each lifecycle family; random extra events and order
    # cover combinations. Epochs are fresh per execution and recorded in its
    # transcript, never derived from a reusable geometry seed (D61/I71).
    events = [{"kind": k} for k in ("edit-spec", "edit-grid", "edit-timber",
                                    "metadata", "object-cycle", "cancel", "reject", "reopen")]
    events += [{"kind": rng.choice(["edit-spec", "edit-grid", "edit-timber", "metadata",
                                   "object-cycle", "cancel", "reject", "reopen"])}
               for _ in range(max(0, steps-len(events)))]
    rng.shuffle(events)
    for event in events:
        event["value"] = rng.randrange(1, 10)
    return {"schema": "z5-scene-case/1", "seed": seed, "parameters": params,
            "events": events}


def scene_text(case):
    p = case["parameters"]
    w, h, x, y, a, b = (p[k] for k in ("width", "height", "x", "y", "A", "B"))
    o = " ".join(map(str, p["origin"]))
    outline = f"{x},{y} {x+w},{y} {x+w},{y+h} {x},{y+h}"
    other = "0,0 800,0 800,640 0,640"
    if p["shape"] == "notch":
        other = "0,0 800,0 800,320 400,320 400,640 0,640"
    elif p["shape"] == "hole":
        other += " hole 300,240 500,240 500,400 300,400"
    # Host 3 carries one FREE edge that no timber end touches. Without a FREE
    # edge in the World the I6 predicate has nothing it could ever reject.
    free = f"{p['origin'][0]} {p['origin'][1]} {p['origin'][2]+3500}"
    lines = [
        f"surface 1 origin {o} u {p['axes'][0]} v {p['axes'][1]} outline {outline}",
        f"surface 3 origin {free} u {p['axes'][0]} v {p['axes'][1]} "
        f"outline {FREE_HOST} fixity F F X F",
        f"boundary 8 outline {other} kind room_plan",
        f"grid 1 on 1 main-along v u {x+w//4} {x+3*w//4} v {y+h//4} {y+3*h//4}",
        "subgrid 2 parent 1 cell u line:0 line:1 v line:0 line:1 divisions u 2 v 2",
        f"spec xpos {x+w//4}", "guide 1 1 v spec:xpos", "guide 2 1 v grid:2:u:0",
        f"timber 90 {a} {b} role boundary", "place 90 on 1 at-face e0 +u +n",
        f"timber 91 {a} {b} role boundary", "place 91 on 1 at-face e2 +u +n",
        f"timber 1 {a} {b} role primary", "place 1 on 1 at-line guide 1 +v +n",
        f"timber 2 {a} {b} role primary", "place 2 on 1 at-line guide 2 +v +n",
        f"timber 92 {a} {b} role boundary", "place 92 on 3 at-face e0 +u +n"]
    return "\n".join(lines) + "\n"


FREE_HOST = "0,0 400,0 400,400 0,400"


def illegal_attempts(case, snapshot, value):
    """(clause, line) operations built so that accepting one breaks that clause.

    The seeded scene and the lifecycle events are all legal, so on their own
    they never give the product a chance to violate a rejection rule: a product
    that dropped the rule would still satisfy every snapshot predicate.  Each
    line below is constructed from the case parameters and from positions read
    in the current committed observation (inputs only, never an expected
    result) so that accepting it contradicts the named clause; where the
    resulting World shows that, the predicate of that clause fails by name.
    The judges remain the independent predicates and the I8 rejection /
    zero-write check; no product verdict is trusted.

    Where a clause can be broken on its own, the line breaks only that
    clause; every other input is legal.  Two clauses cannot be isolated in
    this product: R6(b) derives every auto span from cells whose whole strip
    lies inside the effective region and clear of placed timbers, which is
    the I5 containment and the I11 overlap test restated, so their lines
    are necessarily R6(b) violations too.  I9's own rule (a timber still
    unplaced when a file ends) needs a whole-file load and is a rejection
    contract in rejections.py.
    """
    p = case["parameters"]
    w, h, x, y, a, b = (p[k] for k in ("width", "height", "x", "y", "A", "B"))
    refs = snapshot["references"]
    grid = next(g for g in refs["grids"] if g["id"] == 1)
    left, right = grid["u"][0], grid["u"][-1]
    other = next(g for g in refs["guides"] if g["id"] == 2)["off"]
    mine = next(g for g in refs["guides"] if g["id"] == 1)["off"]
    middle = y+h//2
    # A 40 x 80 hole whose left edge lies strictly inside timber 1's width
    # strip (guide 1 stays about w/4 >= 380 mm from guide 2 and the outline).
    # The hole itself is legal (I2); only timber 1's footprint would enter it.
    hole = f"{mine},{middle-40} {mine+40},{middle-40} {mine+40},{middle+40} {mine},{middle+40}"
    outline = f"{x},{y} {x+w},{y} {x+w},{y+h} {x},{y+h}"
    child = "subgrid 2 parent 1 cell u line:0 line:1 v line:0 line:1 divisions"
    return [
        ("I1", "surface 4 origin 0 0 0 u +x v -x outline 0,0 80,0 80,80 0,80"),
        ("I2", "boundary 99 outline 0,0 80,0 80,80 40,80 40,-40 0,-40"),
        ("I2", "boundary 99 outline 0,0 400,0 400,400 0,400 hole 300,300 500,300 500,350 300,350"),
        ("I3", "boundary 99 outline 0,0 80,0 80,80 0,80 fixity F F F"),
        # Host 1 gains a hole that part of timber 1's width would cross.  The
        # timber keeps both full-width end stops (timbers 90 and 91), so only
        # containment (I5, restated by R6(b)) can reject it.
        ("I5", f"boundary 1 outline {outline} hole {hole}"),
        # Timber 92 ends on e1 / would end on e2: both become or are FREE.
        ("I6", f"boundary 3 outline {FREE_HOST} fixity F X X F"),
        ("I6", "place 92 on 3 at-face e3 +v +n"),
        # Only the host is missing: a named spec, the axis and D1 are legal.
        ("I7", "guide 3 77 v spec:xpos"),
        # Delete protection (R20), not I9: if accepted, the I9 predicate sees
        # a placement whose boundary is gone.
        ("R20", "delete boundary 1"),
        # Host 3 has no grid and nothing depends on one there: only the strict
        # increase of the u sequence is broken (both values inside the host).
        ("I10", "grid 3 on 3 main-along v u 300 100"),
        ("I10", f"grid 1 on 1 main-along v u {x-80*value} {right}"),
        ("I10", f"grid 3 on 1 main-along v u {left} {right}"),
        # Guide 1 lands within one timber width of guide 2: timbers 1 and 2
        # overlap (I11, restated by R6(b)'s collision test).
        ("I11", f"spec xpos {other+value}"),
        ("I12", f"place 1 on 1 at {left} {y+h//2} +v +n"),
        ("I14", "canvas-pos boundary 77 0 0"),
        ("I18", f"timber 1 {a} {b} role invalid"),
        ("I18", f"timber 1 {a} {b} role custom"),
        ("I18", f"timber 1 {a} {b} role primary priority 3"),
        # Timber 1 runs along the primary axis kept by timber 2.
        ("I21", f"timber 1 {a} {b} role secondary"),
        ("I25", f"{child} u 66 v 2"),
        ("I33", "spec xpos 100000001"),
    ]


def seed_derived(bridge):
    """An actual panel-fill transaction, not a hand-authored derived geometry."""
    operations = [
        {"op": "publish-material", "value": {"id": "z5-board", "version": 1,
          "kind": "panel", "name": "屬性測試板", "width": 915, "length": 1830, "thickness": "6"}},
        {"op": "put-parameter", "value": {"id": 90, "name": "測試門檻", "fields": [
          {"id": 1, "name": "X", "type": "dimension", "input": "8"}]}}]
    revision = bridge.command("engineering-read")["revision"]
    r = bridge.packet("engineering-preview", {"schema": "engineering-transaction/1",
                       "expectedRevision": revision, "operations": operations})
    require(r.get("ok") and r.get("preview", {}).get("valid"), "Z5_SETUP_ENGINEERING", r)
    require(bridge.command("engineering-confirm " + str(r["preview"]["token"])).get("ok"),
            "Z5_SETUP_ENGINEERING_CONFIRM", r)
    operations = [
        {"op": "put-finish-surface", "value": {"id": 1, "name": "測試完成面", "boundaryId": 8,
          "frame": {"origin": [8000, 0, 2000], "U": "+X", "V": "+Y", "N": "+Z"},
          "structureSide": 1, "obstacles": []}},
        {"op": "put-panel-fill", "value": {"id": 1, "finishSurfaceId": 1,
          "panel": {"id": "z5-board", "version": 1}, "lengthAlong": "v", "origin": [0, 0],
          "gap": 2, "pattern": "straight", "threshold": {"parameterId": 90, "fieldId": 1}}},
        {"op": "put-derived-placement", "value": {"id": 10, "fillId": 1, "h": 33}}]
    revision = bridge.command("panel-fill-read")["revision"]
    r = bridge.packet("panel-fill-preview", {"schema": "panel-fill-transaction/1",
                       "expectedRevision": revision, "operations": operations})
    require(r.get("ok") and r.get("preview", {}).get("valid"), "Z5_SETUP_DERIVED", r)
    require(bridge.command("panel-fill-confirm " + str(r["preview"]["token"])).get("ok"),
            "Z5_SETUP_DERIVED_CONFIRM", r)
    key = json.dumps([["e0", 0, 1]], separators=(",", ":")).encode().hex()
    for line in ("history-begin", "timber 100 20 33 role boundary",
                 f"place 100 on 10 at-face key-hex:{key} +u +n", "history-end"):
        r = bridge.command("line " + line)
        require(r.get("ok"), "Z5_SETUP_DERIVED_TIMBER", r)


def evaluate_case(executable, case, directory, *, seconds=25, transcript=None):
    require(case.get("schema") == "z5-scene-case/1", "Z5_CASE_SCHEMA", case.get("schema"))
    counts, kinds = Counter(), Counter()
    gaps = {}
    exercised = set()
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    p = case["parameters"]
    deadline = time.monotonic() + seconds
    with Bridge(executable, directory, seconds=seconds) as bridge:
        if transcript is not None:
            transcript["commands"] = bridge.receipts

        def inspect(before=None, event=None):
            now = bridge.snapshot()
            report = check_snapshot(now, before, event)
            counts.update(report["checks"])
            for gap in report["domain_gaps"]:
                gaps[json.dumps(gap, sort_keys=True)] = gap
            exercised.update(k for k, yes in report["exercised"].items() if yes)
            return now

        def apply(line, *, metadata=False):
            old = inspect()
            result = bridge.command("line " + line)
            if "preview" in result:
                inspect(old, "preview")
                require(result["preview"].get("valid"), "Z5_LEGAL_OPERATION_REJECTED", {"line": line, "reply": result})
                result = bridge.command("line confirm " + str(result["preview"]["token"]))
            require(result.get("ok"), "Z5_LEGAL_OPERATION_REJECTED", {"line": line, "reply": result})
            new = inspect(old, "metadata" if metadata else None)
            # canvas-pos is display metadata, explicitly outside native World
            # history. It is checked by I14, not treated as an undoable edit.
            if not metadata and old["dump"]["text"] != new["dump"]["text"]:
                require(result.get("history_changed"), "Z5_COMMIT_MISSING_HISTORY", line)
                require(bridge.command("line undo").get("ok"), "Z5_UNDO_REJECTED", line)
                undone = inspect(new, {"kind": "undo", "expected": old})
                require(undone["identity"]["nextSerial"] == new["identity"]["nextSerial"],
                        "Z5_UNDO_SERIAL", line)
                require(bridge.command("line redo").get("ok"), "Z5_REDO_REJECTED", line)
                redone = inspect(undone, {"kind": "redo", "expected": new})
                require(redone["identity"] == new["identity"], "Z5_REDO_IDENTITY", line)
                kinds["undo"] += 1
                kinds["redo"] += 1

        def reject(line):
            old = inspect()
            # Seed an observable redo entry, then verify that rejection leaves
            # it reachable and that one undo restores the previous World.
            # This probes that path, not raw history-stack bytes or every
            # possible deeper no-op entry; history_changed:false alone is weaker.
            marker = bridge.command("line spec z5_reject_history 1")
            require(marker.get("ok") and marker.get("history_changed"), "Z5_HISTORY_PROBE_SETUP", marker)
            marked = inspect()
            require(bridge.command("line undo").get("ok"), "Z5_HISTORY_PROBE_UNDO", line)
            inspect(marked, {"kind": "undo", "expected": old})
            before_rejection = inspect()
            result = bridge.command("line " + line)
            require(not result.get("ok") and not result.get("preview", {}).get("valid"),
                    "Z5_INVALID_OPERATION_ACCEPTED", {"line": line, "reply": result})
            require(not result.get("history_changed", False), "Z5_REJECT_HISTORY_CHANGED", line)
            inspect(before_rejection, "rejected")
            require(bridge.command("line redo").get("ok"), "Z5_REJECT_DESTROYED_REDO", line)
            redone = inspect(before_rejection, {"kind": "redo", "expected": marked})
            require(bridge.command("line undo").get("ok"), "Z5_REJECT_INSERTED_HISTORY", line)
            inspect(redone, {"kind": "undo", "expected": old})
            kinds["rejection-history-probe"] += 1

        def attempt(clause, line, before):
            """One illegal attempt; the outcome is judged, not assumed."""
            result = bridge.command("line " + line)
            preview = result.get("preview")
            if isinstance(preview, dict) and preview.get("valid"):
                result = bridge.command("line confirm " + str(preview["token"]))
            if result.get("ok"):
                # Accepted: let the independent predicates name the broken
                # clause on the new World first, then report the acceptance.
                inspect(before)
                raise CheckFailure("Z5_ILLEGAL_ATTEMPT_ACCEPTED",
                                   {"clause": clause, "line": line, "reply": result})
            require(not result.get("history_changed", False), "Z5_REJECT_HISTORY_CHANGED", line)
            kinds["illegal-attempt"] += 1
            return inspect(before, "rejected")

        require(bridge.command("reset").get("ok"), "Z5_SETUP_RESET", "reset")
        source = directory / "initial.scene"
        source.write_bytes(scene_text(case).encode())
        result = bridge.command("loadfile " + str(source))
        require(result.get("ok"), "Z5_SETUP_SCENE", result)
        first = inspect()
        require("boundary 1 " in first["dump"]["text"], "Z5_SETUP_NOT_SERIALIZED", first["dump"])
        seed_derived(bridge)
        inspect()
        require(bridge.command("identity-epoch " + secrets.token_hex(16)).get("ok"), "Z5_SETUP_EPOCH", "epoch")
        apply("identity-ledger activate")
        for event in case["events"]:
            kind, value = event["kind"], event["value"]
            kinds[kind] += 1
            if kind == "edit-spec":
                apply(f"spec xpos {p['x']+p['width']//4+value*2}")
            elif kind == "edit-grid":
                apply(f"grid 1 on 1 main-along v u {p['x']+p['width']//4} {p['x']+3*p['width']//4+value*4}")
            elif kind == "edit-timber":
                apply(f"timber 90 {20+value} {p['B']} role boundary")
            elif kind == "metadata":
                apply(f"canvas-pos boundary 1 {value*13} {-value*17}", metadata=True)
            elif kind == "object-cycle":
                apply("boundary 99 outline 0,0 80,0 80,80 0,80")
                apply(f"boundary 99 outline 0,0 {80+value},0 {80+value},80 0,80")
                apply("delete boundary 99")
            elif kind == "cancel":
                old = inspect()
                result = bridge.command(f"line preview spec xpos {p['x']+p['width']//4+40+value}")
                require(result.get("preview", {}).get("valid"), "Z5_CANCEL_PREVIEW_VALID", result)
                inspect(old, "preview")
                require(bridge.command("line cancel-preview").get("ok"), "Z5_CANCEL_FAILED", result)
                inspect(old, "cancel")
            elif kind == "reject":
                for line in ("delete grid 1", "delete placement 1", "identity-ledger activate",
                             "subgrid 2 parent 1 cell u line:0 line:1 v line:0 line:1 divisions u 0 v 2",
                             "surface 1 origin 0 0 0 u +x v +x outline 0,0 100,0 100,100 0,100"):
                    reject(line)
                current = inspect()
                for clause, line in illegal_attempts(case, current, value):
                    current = attempt(clause, line, current)
            elif kind == "reopen":
                old = inspect()
                saved = directory / "saved.scene"
                saved.write_bytes(old["dump"]["text"].encode("utf-8"))
                result = bridge.command("loadfile " + str(saved))
                require(result.get("ok"), "Z5_REOPEN_REJECTED", result)
                new = inspect(old, "reopen")
                require(not new["identity"]["epochSet"], "Z5_REOPEN_EPOCH", new["identity"])
                require(new["identity"]["nextSerial"] == old["identity"]["nextSerial"],
                        "Z5_REOPEN_SERIAL", new["identity"])
                require(bridge.command("identity-epoch " + secrets.token_hex(16)).get("ok"), "Z5_REOPEN_NEW_EPOCH", event)
            else:
                raise ValueError("unknown event " + kind)
        final = inspect()
        saved = directory / "cold.scene"
        saved.write_bytes(final["dump"]["text"].encode("utf-8"))
    # A new native process excludes an in-memory cache from the round-trip proof.
    remaining = deadline-time.monotonic()
    if remaining <= 0:
        raise InfrastructureError("Z5_CASE_DEADLINE_BEFORE_COLD_REOPEN")
    with Bridge(executable, directory, seconds=min(5, remaining)) as cold:
        require(cold.command("loadfile " + str(saved)).get("ok"), "Z5_COLD_REOPEN_REJECTED", str(saved))
        after = cold.snapshot()
        report = check_snapshot(after, final, "reopen")
        counts.update(report["checks"])
        for gap in report["domain_gaps"]:
            gaps[json.dumps(gap, sort_keys=True)] = gap
        exercised.update(k for k, yes in report["exercised"].items() if yes)
        if transcript is not None:
            transcript["cold_commands"] = cold.receipts
    return {"seed": case["seed"], "checks": dict(counts), "events": dict(kinds),
            "exercised": sorted(exercised), "domain_gaps": [gaps[k] for k in sorted(gaps)],
            "scene_sha256": final["bytes_sha256"]}


def shrink_candidates(case):
    """Dependency-preserving numeric shrink and deletion of whole operations."""
    events = case["events"]
    size = max(1, len(events)//2)
    while size:
        for start in range(0, len(events), size):
            candidate = deepcopy(case)
            candidate["events"] = events[:start] + events[start+size:]
            yield candidate
        size //= 2
    for key in ("x", "y"):
        if case["parameters"][key]:
            candidate = deepcopy(case)
            candidate["parameters"][key] = 0
            yield candidate
    for key in ("width", "height"):
        value = case["parameters"][key]
        if value > 1600:
            candidate = deepcopy(case)
            candidate["parameters"][key] = max(1600, value//160*80)
            yield candidate
    for i, event in enumerate(events):
        if event["value"] > 1:
            candidate = deepcopy(case)
            candidate["events"][i]["value"] = 1
            yield candidate
