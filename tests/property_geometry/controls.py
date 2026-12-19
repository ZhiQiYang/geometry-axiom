"""Twenty named observation-corruption controls for the Z5 predicates.

These corrupt a captured reply, never the product or its source.  Their
0/1/0 vectors are predicate outcomes, not child-process exit codes and not
native mutation evidence.  The caller supplies a real committed snapshot;
this module neither constructs a World nor reads a fixture from disk.
"""
from __future__ import annotations

from copy import deepcopy
import re

from .predicates import CLAUSES, LIMIT, PropertyViolation, check_snapshot


class ControlFailure(AssertionError):
    """The checker failed to detect its named corruption (or failed elsewhere)."""


def _require(condition, detail):
    if not condition:
        raise ControlFailure("Z5_CHECKER_CONTROL: " + detail)


def _line(snapshot, kind, identifier):
    prefix = f"{kind} {identifier} "
    matches = [line for line in snapshot["dump"]["text"].splitlines() if line.startswith(prefix)]
    _require(len(matches) == 1, f"control fixture needs one {kind} {identifier} line")
    return matches[0]


def _replace_line(snapshot, old, new):
    lines = snapshot["dump"]["text"].splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.rstrip("\n") == old]
    _require(len(matches) == 1, "the selected serialized definition must occur once")
    lines[matches[0]] = new + "\n"
    snapshot["dump"]["text"] = "".join(lines)


def _first_free(snapshot, kind):
    used = {int(line.split()[1]) for line in snapshot["dump"]["text"].splitlines()
            if line.startswith(kind + " ") and len(line.split()) > 1 and line.split()[1].isdigit()}
    for value in range(1, 1025):
        if value not in used:
            return value
    raise ControlFailure("Z5_CHECKER_CONTROL: no small spare object id")


def _select(snapshot):
    """Choose named records, without computing the predicate's expected result.

    Preconditions are exactly the Z5 committed seed families: a rectangular
    direct host with a guide-anchored primary and an e0/e2 boundary, an explicit
    main grid and a manual child, and an active ledger with at least two marks.
    Extra hosts (including concave, holed or derived ones) are allowed.
    """
    refs = snapshot["references"]
    for t in refs["timbers"]:
        anchor = t["definition"]["anchor"].split()
        if t["role"] != "primary" or anchor[:2] != ["at-line", "guide"]:
            continue
        host = t["geometry"]["surface"]
        direct = [line for line in snapshot["dump"]["text"].splitlines()
                  if line.startswith(f"placement {host} on boundary ")]
        if not direct:
            continue
        placement = direct[0].split()
        boundary_id = int(placement[4])
        boundary = _line(snapshot, "boundary", boundary_id).split()
        vertices = boundary[3:]
        if len(vertices) != 4 or not all(re.fullmatch(r"-?\d+,-?\d+", p) for p in vertices):
            continue
        points = [tuple(map(int, p.split(","))) for p in vertices]
        x0, y0 = points[0]
        x1, y1 = points[2]
        if points != [(x0, y0), (x1, y0), (x1, y1), (x0, y1)] or x0 >= x1 or y0 >= y1:
            continue
        boundaries = [b for b in refs["timbers"] if b["geometry"]["surface"] == host
                      and b["role"] == "boundary" and b["geometry"]["dir"] == "+u"
                      and b["definition"]["anchor"] in ("at-face e0", "at-face e2")]
        if boundaries:
            break
    else:
        raise ControlFailure("Z5_CHECKER_CONTROL: seed lacks the required direct rectangular timber family")
    mains = [g for g in refs["grids"] if g["kind"] == "main"
             and g["surface"] == host and g["uDefinition"].get("source") == "explicit"
             and len(g["u"]) >= 2]
    _require(mains, "seed lacks a nonempty explicit main grid")
    main = mains[0]
    children = [g for g in refs["grids"] if g["kind"] == "subgrid" and g["parentId"] == main["id"]]
    _require(children, "seed lacks a manual child grid")
    _require(snapshot["identity"]["active"] and len(snapshot["identity"]["marks"]) >= 2,
             "seed needs an active ledger with multiple marks")
    return {"timber": t["id"], "boundary_timber": boundaries[0]["id"], "host": host,
            "boundary": boundary_id, "guide": int(anchor[2]), "main": main["id"], "child": children[0]["id"],
            "U": placement[placement.index("u")+1], "vertices": vertices}


def _record(snapshot, collection, identifier):
    return next(row for row in snapshot["references"][collection] if row["id"] == identifier)


def _corrupt(snapshot, clause, selected):
    t = _record(snapshot, "timbers", selected["timber"])
    if clause == "I1":
        old = _line(snapshot, "placement", selected["host"])
        words = old.split()
        words[words.index("v")+1] = words[words.index("u")+1]
        _replace_line(snapshot, old, " ".join(words))
    elif clause in ("I2", "I3", "I6"):
        old = _line(snapshot, "boundary", selected["boundary"])
        vertices = selected["vertices"]
        if clause == "I2":
            vertices = [vertices[i] for i in (0, 2, 1, 3)]
            suffix = ""
        elif clause == "I3":
            suffix = " fixity F"
        else:
            suffix = " fixity F X F F"
        _replace_line(snapshot, old, f"boundary {selected['boundary']} outline " + " ".join(vertices) + suffix)
    elif clause == "I5":
        axis = selected["U"].lower()
        component = "xyz".index(axis[1])
        t["geometry"]["origin"][component] += (1 if axis[0] == "+" else -1)*3*LIMIT
    elif clause == "I7":
        _record(snapshot, "guides", selected["guide"])["worldPoint"][0] += 1
    elif clause == "I8":
        snapshot["dump"]["revision"] += 1
    elif clause == "I9":
        key = _first_free(snapshot, "timber")
        snapshot["dump"]["text"] += f"timber {key} 20 20 role custom priority 9\n"
    elif clause == "I10":
        _record(snapshot, "grids", selected["main"])["u"].reverse()
    elif clause == "I11":
        key = _first_free(snapshot, "timber")
        copied = deepcopy(t)
        copied["id"] = key
        snapshot["references"]["timbers"].append(copied)
        for kind in ("timber", "place"):
            words = _line(snapshot, kind, selected["timber"]).split()
            words[1] = str(key)
            snapshot["dump"]["text"] += " ".join(words) + "\n"
    elif clause == "I12":
        t["definition"]["anchor"] = "at 0 0"
    elif clause == "I13":
        t["geometry"]["centerline"] += 1
    elif clause == "I14":
        key = _first_free(snapshot, "boundary")
        snapshot["dump"]["text"] += f"canvas-pos boundary {key} 0 0\n"
    elif clause == "I18":
        old = _line(snapshot, "timber", selected["timber"])
        _replace_line(snapshot, old, old.replace("role primary", "role invalid", 1))
    elif clause == "I21":
        key = selected["boundary_timber"]
        old = _line(snapshot, "timber", key)
        _replace_line(snapshot, old, old.replace("role boundary", "role primary", 1))
        _record(snapshot, "timbers", key)["role"] = "primary"
    elif clause == "I23":
        _record(snapshot, "grids", selected["main"])["uDefinition"]["coordinates"][0] += 1
    elif clause == "I25":
        divisions = _record(snapshot, "grids", selected["child"])["divisions"]
        divisions["u"] = 3 if divisions["u"] != 3 else 2
    elif clause == "I33":
        t["geometry"]["B"] = LIMIT+1
    elif clause == "I70":
        marks = snapshot["identity"]["marks"]
        marks[1]["mark"] = marks[0]["mark"]
    elif clause == "I72":
        snapshot["bare"]["text"] += "\n"
    else:
        raise ControlFailure(f"Z5_CHECKER_CONTROL: no corruption for {clause}")


def check_controls(snapshot):
    """Run baseline / exact-clause failure / restoration for all 20 clauses.

    The caller's snapshot is never changed. Missing fixture prerequisites, a
    surviving corruption, an unrelated exception, or a domain gap all fail the
    control; none is accepted as the requested red.
    """
    pristine = deepcopy(snapshot)
    baseline = check_snapshot(pristine)
    _require(not baseline["domain_gaps"], f"baseline domain gaps: {baseline['domain_gaps']}")
    selected = _select(pristine)
    rows = []
    for clause in CLAUSES:
        kwargs = {"previous": pristine, "event": "reject"} if clause == "I8" else {}
        before = check_snapshot(pristine, **kwargs)
        _require(not before["domain_gaps"], f"{clause} baseline has domain gaps")
        changed = deepcopy(pristine)
        _corrupt(changed, clause, selected)
        try:
            result = check_snapshot(changed, **kwargs)
        except PropertyViolation as error:
            _require(error.clause == clause,
                     f"{clause} corruption failed in unrelated {error.clause}: {error}")
            message = str(error)
        else:
            raise ControlFailure(f"Z5_CHECKER_CONTROL: {clause} corruption survived: {result}")
        restored = check_snapshot(pristine, **kwargs)
        _require(not restored["domain_gaps"], f"{clause} restored baseline has domain gaps")
        rows.append({"clause": clause, "baseline": "pass", "corrupted": "target-clause-failed",
                     "restored": "pass", "outcomes": [0, 1, 0], "failure": message})
    _require(snapshot == pristine, "controls changed the caller's observation")
    return {"schema": "z5-checker-controls/1", "checker_corruptions": len(rows),
            "product_mutations": 0, "outcome_meaning": "predicate outcomes, not process exit codes",
            "rows": rows}
