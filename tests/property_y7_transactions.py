"""Z5-S2/Y7: bounded generated transaction histories against the real bridge.

The seeded plan is fixed before observing the product. Failures are collected,
never retried until green. Setup, transport and deadlines are infrastructure;
only a completed semantic comparison is a property failure. Native candidates
are not called browser leases: the real JS lease probe is a separate test.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random
import time

from tests.property_geometry.driver import Bridge, InfrastructureError
from tests import property_y7_oracle as oracle

FAMILIES = ("r02", "pf6", "r03")
SOFT_REPLACEABLE = frozenset(("r02", "engineering"))
MODES = ("cancel", "confirm-undo-redo-reopen", "wrong-confirm", "edit-stale",
         "undo-redo-stale", "reopen-stale", "save-cancel", "cross-two",
         "cross-three", "reject-edit")


def replacement_retires_cancel(previous_family, *, incoming_family, accepted):
    """Y3 rule 5: only an accepted soft-to-soft preview retires the old cancel."""
    return bool(accepted and previous_family in SOFT_REPLACEABLE
                and incoming_family in SOFT_REPLACEABLE)


class InvalidPlan(ValueError):
    """A reducer deleted a required producer; this is not a product failure."""


def make_case(seed, index):
    rng = random.Random((int(seed) << 32) ^ int(index))
    # Decouple geometry families from lifecycle modes; changing seeds changes
    # their pairing rather than pinning, e.g., two-axis rooms away from confirm.
    geometry = oracle.make_case(rng, index * 20 + rng.randrange(20))
    family = FAMILIES[(index // len(MODES) + seed) % len(FAMILIES)]
    mode = MODES[index % len(MODES)]
    plan = [{"op": "preview", "family": family, "slot": "owner"}]
    cancel = {"op": "cancel", "slot": "owner", "reachable": True}
    if mode == "cancel":
        plan += [cancel]
    elif mode == "confirm-undo-redo-reopen":
        plan += [{"op": "confirm", "slot": "owner"}, {"op": "cold-reopen"}]
    elif mode == "wrong-confirm":
        plan += [{"op": "wrong-confirm", "slot": "owner"}, cancel]
    elif mode == "edit-stale":
        plan += [{"op": "edit", "value": rng.randrange(1, 1000)},
                 {"op": "stale-confirm", "slot": "owner"},
                 {"op": "cancel", "slot": "owner", "reachable": False}]
    elif mode == "undo-redo-stale":
        plan += [{"op": "undo-redo"}, {"op": "stale-confirm", "slot": "owner"},
                 {"op": "cancel", "slot": "owner", "reachable": False}]
    elif mode == "reopen-stale":
        plan += [{"op": "warm-reopen"}, {"op": "stale-confirm", "slot": "owner"},
                 {"op": "cancel", "slot": "owner", "reachable": False},
                 {"op": "cold-reopen"}]
    elif mode == "save-cancel":
        plan += [{"op": "save"}, cancel, {"op": "cold-reopen"}]
    elif mode in ("cross-two", "cross-three"):
        others = [f for f in (*FAMILIES, "engineering") if f != family]
        rng.shuffle(others)
        for n, later in enumerate(others[:1 if mode == "cross-two" else 2]):
            plan.append({"op": "preview", "family": later, "slot": f"later{n}",
                         "allow_rejection": True})
        plan.append(cancel)
        for n in reversed(range(1 if mode == "cross-two" else 2)):
            plan.append({"op": "cancel", "slot": f"later{n}",
                         "reachable": False, "optional": True})
    elif mode == "reject-edit":
        plan += [{"op": "reject-edit"}, cancel]
    case = {"schema": "y7-transaction-case/1", "seed": seed, "index": index,
            "family": family, "mode": mode, "geometry": geometry,
            "panel": {"width": rng.choice((90, 100, 110)),
                      "length": rng.choice((100, 120, 150)),
                      "gap": rng.choice((1, 2, 3, 4)),
                      "room": rng.choice((280, 300, 320)),
                      "offset": [rng.randrange(1, 9), rng.randrange(0, 5)],
                      "A": rng.choice((20, 21, 27)), "B": rng.choice((30, 33))},
            "ledger": bool(rng.getrandbits(1)), "plan": plan}
    # Y522-1: the identity epoch is part of the saved native input. Draw it
    # last so every earlier field of existing seeds is unchanged, and never
    # from an unrecorded source: replay and reduction must send the same bytes.
    case["identity_epoch"] = ("%032x" % (rng.getrandbits(128) | 1)) if case["ledger"] else None
    return case


def fill(case, *, changed=False):
    p = case["panel"]
    return {"op": "put-panel-fill", "value": {"id": 1, "finishSurfaceId": 1,
            "panel": {"id": "y7-pf-board", "version": 1}, "lengthAlong": "v",
            "origin": p["offset"] if changed else [0, 0], "gap": p["gap"],
            "pattern": "straight", "threshold": {"parameterId": 91, "fieldId": 1}}}


def _setup_ok(reply, name):
    if not reply.get("ok") or ("preview" in reply and not reply["preview"].get("valid")):
        raise InfrastructureError(f"Y7_FIXTURE_{name}: {reply}")
    return reply


def validate_plan(case):
    available = {}
    revision = 0
    allowed = {"preview", "cancel", "confirm", "wrong-confirm", "stale-confirm",
               "edit", "undo-redo", "reject-edit", "save", "warm-reopen", "cold-reopen"}
    for event in case["plan"]:
        if event["op"] not in allowed:
            raise InvalidPlan("unknown operation")
        if event["op"] == "preview":
            if event["family"] not in (*FAMILIES, "engineering"):
                raise InvalidPlan("unknown family")
            available[event["slot"]] = revision
        elif event["op"] in ("cancel", "confirm", "wrong-confirm", "stale-confirm"):
            if event["slot"] not in available and not event.get("optional"):
                raise InvalidPlan("missing producer " + event["slot"])
            if event["op"] == "stale-confirm" and available.get(event["slot"]) == revision:
                raise InvalidPlan("stale-confirm requires an intervening revision event")
            if event["op"] == "confirm":
                revision += 1
        elif event["op"] in ("edit", "undo-redo", "warm-reopen"):
            revision += 1


def prepare(bridge, case):
    """Create only via public commands, then reset/load to bound active history."""
    _setup_ok(bridge.command("reset"), "RESET")
    _setup_ok(bridge.command("line " + case["geometry"]["surface_command"]), "SURFACE")
    room = case["panel"]["room"]
    _setup_ok(bridge.command(f"line boundary 8 outline 0,0 {room},0 {room},{room} 0,{room} kind room_plan"), "BOUNDARY")
    operations = deepcopy(case["geometry"]["engineering_operations"])
    operations += [
        {"op": "publish-material", "value": {"id": "y7-pf-board", "version": 1,
         "kind": "panel", "name": "Y7 PF board", "width": case["panel"]["width"],
         "length": case["panel"]["length"], "thickness": "9"}},
        {"op": "put-parameter", "value": {"id": 91, "name": "PF threshold", "fields": [
         {"id": 1, "name": "X", "type": "dimension", "input": "8"}]}}]
    revision = _setup_ok(bridge.command("engineering-read"), "READ")["revision"]
    preview = _setup_ok(bridge.packet("engineering-preview", {
        "schema": "engineering-transaction/1", "expectedRevision": revision,
        "operations": operations}), "MATERIALS")
    _setup_ok(bridge.command(f"engineering-confirm {preview['preview']['token']}"), "MATERIALS_CONFIRM")
    revision = _setup_ok(bridge.command("panel-fill-read"), "READ")["revision"]
    preview = _setup_ok(bridge.packet("panel-fill-preview", {
        "schema": "panel-fill-transaction/1", "expectedRevision": revision,
        "operations": [{"op": "put-finish-surface", "value": {
            "id": 1, "name": "Y7 PF finish", "boundaryId": 8,
            "frame": {"origin": [0, 0, 0], "U": "+X", "V": "+Y", "N": "+Z"},
            "structureSide": 1, "obstacles": []}}, fill(case)]}), "FINISH")
    _setup_ok(bridge.command(f"panel-fill-confirm {preview['preview']['token']}"), "FINISH_CONFIRM")
    source = bridge.directory / "fixture.scene"
    source.write_text(_setup_ok(bridge.command("dump"), "DUMP")["text"], encoding="utf-8")
    _setup_ok(bridge.command("reset"), "RESET_HISTORY")
    _setup_ok(bridge.command(f"loadfile {source}"), "RELOAD")
    if case["ledger"]:
        epoch = case.get("identity_epoch")
        if not isinstance(epoch, str) or len(epoch) != 32:
            raise InfrastructureError("Y7_CASE_IDENTITY_EPOCH_MISSING: saved case predates Y522-1")
        _setup_ok(bridge.command("identity-epoch " + epoch), "EPOCH")
        _setup_ok(bridge.command("line identity-ledger activate"), "LEDGER")


def terminal(bridge, family, candidate, action, *, wrong=False):
    stem = {"r02": "panel-fill", "pf6": "pf6", "r03": "framing-template",
            "engineering": "engineering"}[family]
    token = candidate["preview"]["token"] + (1000000 if wrong else 0)
    args = str(token)
    if family == "r03":
        args += " " + candidate["ownerKey"]
    return bridge.command(f"{stem}-{action} {args}")


def evaluate_case(executable, case, directory, *, oracle_root=None, seconds=20):
    if case.get("schema") != "y7-transaction-case/1":
        raise InvalidPlan("Y7 case schema")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    deadline = started + seconds
    report = {"schema": "y7-transaction-result/1", "case": case, "status": "pass",
              "failures": [], "counts": Counter(), "commands": [], "cold_commands": [],
              "oracle": None, "oracle_comparisons": []}
    slots = {}
    slot_revisions = {}
    slot_state = {}
    cold_text = None
    saved_text = None
    saved_path = None

    def check(condition, code, detail):
        report["counts"][code] += 1
        if not condition:
            report["failures"].append({"code": code, "event": event_index, "detail": detail})

    event_index = -1
    try:
        validate_plan(case)
        with Bridge(executable, directory, seconds=seconds, command_seconds=3) as bridge:
            report["commands"] = bridge.receipts
            prepare(bridge, case)

            def capture():
                return _setup_ok(bridge.command("y7-capture"), "OBSERVER_CAPTURE")

            def unchanged(kind, *, pending=True):
                comparison = _setup_ok(bridge.command("y7-compare"), "OBSERVER_COMPARE")
                check(comparison["world_equal"], f"Y7_{kind}_WORLD_BYTES", comparison)
                check(comparison["history_equal"], f"Y7_{kind}_HISTORY_BYTES", comparison)
                check(comparison["revision_equal"], f"Y7_{kind}_REVISION", comparison)
                check(comparison["identity_session_equal"], f"Y7_{kind}_IDENTITY_SESSION", comparison)
                if pending:
                    # Y522-2: reserved identity serials are process state that
                    # shapes the next allocation; a no-op path must keep them.
                    check(comparison["identity_pending_equal"], f"Y7_{kind}_IDENTITY_PENDING", comparison)
                return comparison

            def snapshot():
                return _setup_ok(bridge.command("dump"), "OBSERVE_DUMP")["text"]

            def preview(family, *, allow_rejection=False):
                if family == "r03":
                    read = _setup_ok(bridge.packet("framing-template-read",
                        oracle.native_read_request(case["geometry"])), "R03_READ")
                    request = oracle.native_request(case["geometry"], read)
                    response = bridge.packet("framing-template-preview", request)
                    # A busy peer may reject a later preview. If it accepts,
                    # that candidate still owes the complete Z2 comparison.
                    if not allow_rejection or (response.get("ok") is True and
                                               response.get("preview", {}).get("valid") is True):
                        if report["oracle"] is None:
                            report["oracle"] = oracle.evaluate_case(case["geometry"], oracle_root)
                        try:
                            result = oracle.assert_preview_matches(case["geometry"], report["oracle"], response)
                            report["oracle_comparisons"].append(result)
                            check(True, "Y7_R03_UNIFIED_ORACLE", result)
                        except AssertionError as error:
                            check(False, "Y7_R03_UNIFIED_ORACLE", str(error))
                    return response
                revision = _setup_ok(bridge.command("engineering-read"), "OBSERVE_REVISION")["revision"]
                if family == "r02":
                    return bridge.packet("panel-fill-preview", {
                        "schema": "panel-fill-transaction/1", "expectedRevision": revision,
                        "operations": [fill(case, changed=True)]})
                if family == "engineering":
                    return bridge.packet("engineering-preview", {
                        "schema": "engineering-transaction/1", "expectedRevision": revision,
                        "operations": [{"op": "publish-material", "value": {
                            "id": "y7-later-board", "version": 1, "kind": "panel",
                            "name": "Later candidate", "width": 100, "length": 100, "thickness": "9"}}]})
                if family == "pf6":
                    p = case["panel"]
                    suggestion = bridge.packet("pf6-suggest", {
                        "schema": "panel-fill-builder-suggest/1", "expectedRevision": str(revision),
                        "input": {"fillId": 1, "A": {"kind": "literal", "value": p["A"]},
                                  "B": {"kind": "literal", "value": p["B"]},
                                  "roles": {"u": "secondary", "v": "primary"}}, "pre": [], "post": []})
                    if not suggestion.get("ok") or not suggestion.get("valid"):
                        return suggestion
                    if not suggestion.get("entries"):
                        check(False, "Y7_PF6_NONEMPTY_FIXTURE", suggestion)
                        return suggestion
                    # A public suggestion deliberately also lists omitted or
                    # rejected entries. Select precisely its valid selectable keys;
                    # never resample geometry in response to those entries.
                    selected = [row["key"] for row in suggestion["entries"]
                                if row.get("selectable") and row.get("valid")]
                    check(bool(selected), "Y7_PF6_SELECTABLE_NONEMPTY", suggestion)
                    return bridge.packet("pf6-select", {
                        "schema": "panel-fill-builder-select/1", "expectedRevision": suggestion["revision"],
                        "setKey": suggestion["setKey"], "generation": suggestion["generation"],
                        "selected": selected})
                raise InvalidPlan(f"unknown family {family}")

            for event_index, event in enumerate(case["plan"]):
                op = event["op"]
                report["counts"]["event:" + op] += 1
                if op == "preview":
                    before_preview = capture()
                    result = preview(event["family"], allow_rejection=event.get("allow_rejection", False))
                    previewed = unchanged("PREVIEW", pending=False)
                    valid = bool(result.get("ok") and result.get("preview", {}).get("valid"))
                    if not valid:
                        # A refused preview may not reserve identity serials.
                        check(previewed["identity_pending_equal"], "Y7_PREVIEW_REJECTED_IDENTITY_PENDING", previewed)
                    if valid:
                        live_soft = [(slot, previous_family, previous) for slot, (previous_family, previous) in slots.items()
                                     if slot_state.get(slot) == "live" and previous_family in SOFT_REPLACEABLE]
                        if live_soft:
                            # Exclusive-over-soft is rejected by the Y3 policy table.
                            # An erroneous native acceptance must not erase the old obligation.
                            check(event["family"] in SOFT_REPLACEABLE,
                                  "Y7_SOFT_REPLACEMENT_POLICY",
                                  {"previous": [family for _, family, _ in live_soft],
                                   "incoming": event["family"]})
                        retired = []
                        for slot, previous_family, previous in live_soft:
                            if replacement_retires_cancel(previous_family, incoming_family=event["family"], accepted=True):
                                slot_state[slot] = "replacement"
                                retired.append({"slot": slot, "family": previous_family,
                                                "token": previous["preview"]["token"]})
                        if retired:
                            check(all(row["token"] != result["preview"]["token"] for row in retired),
                                  "Y7_SOFT_REPLACEMENT_FRESH_TOKEN",
                                  {"retired": retired, "replacement": result["preview"]["token"]})
                            check(all(previewed[field] for field in
                                      ("world_equal", "history_equal", "revision_equal", "identity_session_equal")),
                                  "Y7_SOFT_REPLACEMENT_ZERO_WRITE", previewed)
                        slots[event["slot"]] = (event["family"], result)
                        slot_revisions[event["slot"]] = before_preview["revision"]
                        slot_state[event["slot"]] = "live"
                        report["counts"]["preview:" + event["family"]] += 1
                    elif event.get("allow_rejection"):
                        report["counts"]["cross_preview_rejected"] += 1
                    elif event["family"] == "r03" and report["oracle"] and report["oracle"].get("status") in ("reject", "oracle_reject"):
                        report["counts"]["r03_documented_rejection"] += 1
                        report["plan_stopped_at_documented_rejection"] = True
                        report["unexecuted_events"] = len(case["plan"]) - event_index - 1
                        break
                    else:
                        check(False, "Y7_INITIAL_CANDIDATE_ACCEPTED", {"family": event["family"], "reply": result})
                        break
                elif op in ("cancel", "confirm", "wrong-confirm", "stale-confirm"):
                    if event["slot"] not in slots:
                        if event.get("optional"):
                            continue
                        raise InvalidPlan(f"missing producer {event['slot']}")
                    family, candidate = slots[event["slot"]]
                    before_text = snapshot() if op == "confirm" else None
                    before = capture()
                    if op == "stale-confirm" and before["revision"] == slot_revisions[event["slot"]]:
                        # A failed earlier edit is already reported. Do not
                        # turn a still-fresh legal confirmation into a second
                        # supposed stale-token counterexample.
                        report["counts"]["not_exercised:stale_confirm"] += 1
                        continue
                    cancel_reachable = bool(event.get("reachable") and slot_state.get(event["slot"], "live") == "live")
                    retired_by_replacement = bool(op == "cancel" and slot_state.get(event["slot"]) == "replacement")
                    result = terminal(bridge, family, candidate,
                                      "cancel" if op == "cancel" else "confirm", wrong=op == "wrong-confirm")
                    if op == "confirm" and result.get("ok"):
                        slot_state[event["slot"]] = "terminal"
                        after = _setup_ok(bridge.command("y7-history"), "HISTORY")
                        check(after["undo_count"] == before["undo_count"] + 1 and after["redo_count"] == 0,
                              "Y7_CONFIRM_EXACTLY_ONE_HISTORY", {"before": before, "after": after, "reply": result})
                        check(not (after["preview"]["ready"] and after["preview"]["token"] == candidate["preview"]["token"]),
                              "Y7_CONFIRM_RELEASED_CANDIDATE", after)
                        after_text = snapshot()
                        check(after_text != before_text, "Y7_NONEMPTY_CONFIRM_CHANGED_WORLD", result)
                        if family == "r03" and report["oracle"]:
                            try:
                                oracle.assert_committed_matches(case["geometry"], report["oracle"], bridge.command("references"))
                                check(True, "Y7_R03_COMMITTED_ORACLE", "all published members/guides")
                            except AssertionError as error:
                                check(False, "Y7_R03_COMMITTED_ORACLE", str(error))
                        undone = bridge.command("line undo")
                        check(undone.get("ok") and snapshot() == before_text,
                              "Y7_CONFIRM_UNDO_WHOLE", undone)
                        check(bridge.command("y7-compare").get("world_equal"),
                              "Y7_CONFIRM_UNDO_WORLD_BYTES", "complete World restored; history and serial high-water are separate")
                        redone = bridge.command("line redo")
                        check(redone.get("ok") and snapshot() == after_text,
                              "Y7_CONFIRM_REDO_WHOLE", redone)
                    else:
                        compared = unchanged("CANCEL" if op == "cancel" else "REJECT", pending=op != "cancel")
                        cancelled_now = op == "cancel" and result.get("ok") and result.get("cancelled") is True
                        if op == "cancel" and not cancelled_now:
                            # An ineffective cancel is a no-op and keeps reservations.
                            check(compared["identity_pending_equal"], "Y7_CANCEL_IDENTITY_PENDING", compared)
                        if cancelled_now:
                            slot_state[event["slot"]] = "terminal"
                            # Once no candidate remains, nothing may stay reserved.
                            ended = _setup_ok(bridge.command("y7-history"), "HISTORY")
                            if not ended["pending"]:
                                check(ended["identity_session"]["pending_count"] == "0",
                                      "Y7_CANCEL_IDENTITY_PENDING_DROPPED", ended)
                        if op == "cancel" and cancel_reachable:
                            state = bridge.command("y7-history")
                            check(result.get("ok") and result.get("cancelled") is True,
                                  "Y7_OWNER_CANCEL_REACHABLE", {"family": family, "reply": result,
                                   "native_after": state})
                            check(not (state["preview"]["ready"] and state["preview"]["token"] == candidate["preview"]["token"]),
                                  "Y7_CANCEL_RELEASED_CANDIDATE", state)
                        elif retired_by_replacement:
                            state = bridge.command("y7-history")
                            check(not cancelled_now, "Y7_SOFT_REPLACEMENT_RETIRES_OLD_CANCEL",
                                  {"family": family, "reply": result, "native_after": state})
                            check(not (state["preview"]["ready"] and state["preview"]["token"] == candidate["preview"]["token"]),
                                  "Y7_SOFT_REPLACEMENT_RETIRES_OLD_TOKEN", state)
                        elif op == "confirm":
                            check(False, "Y7_CONFIRM_ACCEPTED", {"family": family, "reply": result})
                        elif op in ("wrong-confirm", "stale-confirm"):
                            check(not result.get("ok"), "Y7_REJECT_WRONG_OR_STALE_TOKEN", result)
                elif op == "edit":
                    result = bridge.command("line spec y7_edit " + str(event["value"]))
                    check(result.get("ok") and result.get("history_changed"), "Y7_ORDINARY_EDIT", result)
                elif op == "undo-redo":
                    before_text = snapshot()
                    result = bridge.command("line undo")
                    check(result.get("ok"), "Y7_ORDINARY_UNDO", result)
                    result = bridge.command("line redo")
                    check(result.get("ok") and snapshot() == before_text, "Y7_ORDINARY_REDO", result)
                elif op == "reject-edit":
                    capture()
                    result = bridge.command("line surface 99 origin 0 0 0 u +x v +x outline 0,0 100,0 100,100 0,100")
                    check(not result.get("ok"), "Y7_INVALID_EDIT_REJECTED", result)
                    unchanged("REJECT")
                elif op in ("save", "warm-reopen", "cold-reopen"):
                    capture()
                    if op != "cold-reopen" or saved_path is None:
                        saved_text = snapshot()
                        saved_path = directory / ("saved-%02d.scene" % event_index)
                        saved_path.write_text(saved_text, encoding="utf-8")
                    unchanged("SAVE")
                    if op == "warm-reopen":
                        result = bridge.command(f"loadfile {saved_path}")
                        check(result.get("ok") and snapshot() == saved_text, "Y7_WARM_REOPEN", result)
                    elif op == "cold-reopen":
                        cold_text = saved_text
                else:
                    raise InvalidPlan(f"unknown operation {op}")
        if cold_text is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise InfrastructureError("Y7_COLD_DEADLINE")
            with Bridge(executable, directory, seconds=min(5, remaining)) as cold:
                report["cold_commands"] = cold.receipts
                # Reopen the original saved file; never silently replace it
                # with a post-cancel snapshot.
                result = cold.command(f"loadfile {saved_path}")
                check(result.get("ok"), "Y7_COLD_REOPEN_ACCEPTED", result)
                if result.get("ok"):
                    check(cold.command("dump").get("text") == cold_text,
                          "Y7_COLD_REOPEN_EXACT", "canonical saved definitions including identity ledger")
    except InvalidPlan as error:
        report["status"], report["error"] = "invalid_plan", str(error)
    except (InfrastructureError, OSError, RuntimeError, KeyError, ValueError, AssertionError, TypeError, ImportError) as error:
        report["status"], report["error"] = "infrastructure", f"{type(error).__name__}: {error}"
    if report["status"] == "pass" and report["failures"]:
        report["status"] = "fail"
    report["seconds"] = time.monotonic() - started
    report["counts"] = dict(sorted(report["counts"].items()))
    report["transcript_sha256"] = hashlib.sha256(json.dumps(
        {"commands": report["commands"], "cold_commands": report["cold_commands"]},
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return report


def minimize(executable, case, code, directory, *, oracle_root=None, max_trials=60, seconds=90):
    """Bounded operation deletion; preserve the exact completed semantic marker.

    Claims 1-minimal operation sequence only after a complete final deletion
    pass and replay. Structural invalidity is a ruled-out deletion; an
    infrastructure fault is inconclusive. No claim of smallest room is made.
    """
    best = deepcopy(case)
    deadline = time.monotonic() + seconds
    trials = []
    exhausted = False
    inconclusive = False

    def replay(candidate, label):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return {"status": "infrastructure", "error": "Y7_MINIMIZE_DEADLINE", "failures": []}
        path = Path(directory) / label
        result = evaluate_case(executable, candidate, path,
            oracle_root=oracle_root, seconds=min(20, remaining))
        (path / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return result

    def preserves(result):
        return result["status"] == "fail" and any(f["code"] == code for f in result["failures"])

    baseline = replay(best, "baseline")
    if not preserves(baseline):
        return {"schema": "y7-minimization/1", "code": code, "case": best,
                "operation_1_minimal": False, "baseline_reproduced": False,
                "baseline_status": baseline["status"], "trials": [], "geometry_global_minimum": False}
    while True:
        changed = False
        for index in range(len(best["plan"])):
            if len(trials) >= max_trials or time.monotonic() >= deadline:
                exhausted = True
                break
            candidate = deepcopy(best)
            del candidate["plan"][index]
            result = replay(candidate, str(len(trials)))
            preserved = preserves(result)
            inconclusive |= result["status"] == "infrastructure"
            trials.append({"removed": index, "status": result["status"], "preserved": preserved,
                           "failures": result["failures"], "error": result.get("error")})
            if preserved:
                best, changed = candidate, True
                break
        if exhausted or not changed:
            break
    final = replay(best, "final")
    return {"schema": "y7-minimization/1", "code": code, "case": best,
            "operation_1_minimal": not exhausted and not inconclusive and preserves(final),
            "baseline_reproduced": True, "final_reproduced": preserves(final),
            "inconclusive": inconclusive, "exhausted": exhausted, "trials": trials,
            "geometry_global_minimum": False}
