"""Independent input oracles for rejection contracts not inferable from snapshots.

Uses the existing bounded Bridge and legal scene generator; no product validator,
no hand-authored census/cost/evidence, no new unittest count. The mutation cases
run the same functions as the fixed CI test, in the existing manual 0/1/0 tool.
"""
from __future__ import annotations

from pathlib import Path
import secrets
import tempfile

from .driver import Bridge, require
from .scenarios import generate_case, scene_text


SCHEMA = "z5-rejection-case/1"
ALL = ("I3", "I8", "I13", "I23", "I70", "I72")


def case_for(clause):
    return {"schema": SCHEMA, "clause": clause, "seed": 49205}


def _load(bridge, path, text):
    path.write_bytes(text.encode("utf-8"))
    return bridge.command("loadfile " + str(path))


def _same(bridge, before, label):
    after = bridge.snapshot()
    require(after == before, "Z5_I8", {"case": label, "before": before, "after": after})


def _reject(bridge, command, clause):
    before = bridge.snapshot()
    reply = bridge.command(command)
    preview = reply.get("preview")
    if isinstance(preview, dict):
        # Before confirmation, even an invalid staged candidate is read-only.
        _same(bridge, before, clause + ":preview")
        # Distinguish a false valid preview from an actual illegal commit.
        # A later refusal does not make the earlier preview valid, but must
        # not be counted as a successful target-clause mutation kill.
        confirmed = bridge.command("line confirm " + str(preview["token"]))
        require(confirmed.get("ok") is False, "Z5_" + clause, confirmed)
        require(preview.get("valid") is False, "Z5_INVALID_PREVIEW_OFFERED",
                {"clause": clause, "command": command, "reply": reply})
        _same(bridge, before, clause + ":invalid-confirm")
        require(bridge.command("line cancel-preview").get("ok") is True,
                "Z5_REJECTION_CLEANUP", clause)
    else:
        # This is an input oracle, not a post-hoc snapshot coverage count:
        # the independently constructed command is illegal even if silently
        # repaired/canonicalised to a legal World by the product.
        require(reply.get("ok") is False, "Z5_" + clause,
                {"command": command, "reply": reply})
    _same(bridge, before, clause)
    return reply


def _fixity(value):
    # The native boundary read is distinct from dump's omission shorthand.
    if type(value) is bool or type(value) is int:
        if value in (0, 1):
            return "F" if value else "X"
    if type(value) is str and value in ("F", "X", "FIXED", "FREE"):
        return {"F": "F", "X": "X", "FIXED": "F", "FREE": "X"}[value]
    require(False, "Z5_I3", {"unknown_native_fixity": value})


def _assert_fixities(bridge, case):
    # Expected values come from the authored input, never from the dump parser.
    p = case["parameters"]
    x, y, w, h = (p[k] for k in ("x", "y", "width", "height"))
    other = [[0, 0], [800, 0], [800, 640], [0, 640]]
    if p["shape"] == "notch":
        other = [[0, 0], [800, 0], [800, 320], [400, 320], [400, 640], [0, 640]]
    expected = {
        1: [([[x, y], [x+w, y], [x+w, y+h], [x, y+h]], ["F"]*4)],
        3: [([[0, 0], [400, 0], [400, 400], [0, 400]], ["F", "F", "X", "F"])],
        8: [(other, ["F"]*len(other))],
    }
    if p["shape"] == "hole":
        expected[8].append(([[300, 240], [500, 240], [500, 400], [300, 400]], ["F"]*4))
    for bid, rings in expected.items():
        result = bridge.command("boundary " + str(bid))
        require(result.get("ok") is True and isinstance(result.get("loops"), list),
                "Z5_SETUP_BOUNDARY_READ", result)
        loops = result["loops"]
        require(len(loops) == len(rings), "Z5_I3", result)
        for index in range(len(rings)):
            verts, fixity = rings[index]
            ring = loops[index]
            actual = ring.get("fixity")
            require(ring.get("loop") == index-1 and ring.get("verts") == verts,
                    "Z5_I3", {"boundary": bid, "loop": ring, "expected_vertices": verts})
            require(isinstance(actual, list) and len(actual) == len(verts) == len(fixity),
                    "Z5_I3", {"boundary": bid, "loop": ring})
            require([_fixity(v) for v in actual] == fixity, "Z5_I3", ring)


def _run(bridge, directory, seed, clauses):
    case = generate_case(seed)
    p = case["parameters"]
    # Guide 3 deliberately lies along U, but its numerical offset equals
    # guide 1's. Both guide definitions are independently legal (I7 permits
    # an invisible line). Changing only the anchor id keeps the candidate
    # width, span, host, role and support geometry unchanged if I13 is lost.
    # D6a forbids a naked millimetre literal; the same named scalar is legal
    # on the perpendicular guide and keeps exactly the intended offset.
    text = scene_text(case) + "guide 3 1 u spec:xpos\n"
    scene = directory / "reject-contract.scene"
    require(_load(bridge, scene, text).get("ok") is True, "Z5_SETUP_REJECTION_SCENE", text)
    require(bridge.command("identity-epoch " + secrets.token_hex(16)).get("ok") is True,
            "Z5_SETUP_REJECTION_EPOCH", seed)
    require(bridge.command("line identity-ledger activate").get("ok") is True,
            "Z5_SETUP_REJECTION_LEDGER", seed)
    baseline = bridge.snapshot()
    if "I3" in clauses:
        _assert_fixities(bridge, case)
        _reject(bridge, "line boundary 99 outline 0,0 80,0 80,80 0,80 fixity F X F", "I3")
    if "I8" in clauses:
        # Failed whole-file replacement must preserve bytes, marks, revision
        # and the next redo/undo entry, not merely return ok:false.
        marked = bridge.command("line spec z5_reject_contract_history 1")
        require(marked.get("ok") is True and marked.get("history_changed") is True,
                "Z5_SETUP_I8_MARKER", marked)
        marker = bridge.snapshot()
        require(bridge.command("line undo").get("ok") is True, "Z5_SETUP_I8_UNDO", marked)
        before = bridge.snapshot()
        bad = directory / "invalid-frame.scene"
        bad.write_text("surface 4 origin 0 0 0 u +x v +x outline 0,0 80,0 80,80 0,80\n", encoding="utf-8")
        _reject(bridge, "loadfile " + str(bad), "I8")
        require(bridge.command("line redo").get("ok") is True, "Z5_I8", "redo lost on failed load")
        redone = bridge.snapshot()
        require(redone["dump"]["text"] == marker["dump"]["text"] and
                redone["identity"]["marks"] == marker["identity"]["marks"], "Z5_I8", "wrong redo target")
        require(bridge.command("line undo").get("ok") is True, "Z5_I8", "undo lost on failed load")
        undone = bridge.snapshot()
        require(undone["dump"]["text"] == before["dump"]["text"] and
                undone["identity"]["marks"] == before["identity"]["marks"], "Z5_I8", "wrong undo target")
    if "I13" in clauses:
        _reject(bridge, "line place 1 on 1 at-line guide 3 +v +n", "I13")
    if "I23" in clauses:
        # Add a line AFTER both boundaries of the child's existing cell. Its
        # bounds, exact division and all existing referenced indices remain
        # unchanged; only the forbidden finite-parent cardinality changes.
        x, w = p["x"], p["width"]
        left, right = x+w//4, x+3*w//4
        _reject(bridge, f"line grid 1 on 1 main-along v u {left} {right} {right+80}", "I23")
    if "I70" in clauses or "I72" in clauses:
        full = bridge.snapshot()["dump"]["text"]
        lines = full.splitlines(keepends=True)
        marks = [i for i, line in enumerate(lines) if line.startswith("identity ")]
        requires = [i for i, line in enumerate(lines) if line == "requires identity-ledger/1\n"]
        require(len(marks) >= 2 and len(requires) == 1, "Z5_SETUP_REJECTION_MARKS", full)
        bad = directory / "invalid-identity.scene"
        if "I70" in clauses:
            # Different, existing keys; identical, syntactically valid mark.
            # I72 incorporates I70, so this is one shared invariant, not two
            # independent rejection mechanisms.
            duplicate = lines[:]
            duplicate[marks[1]] = lines[marks[1]].rsplit(None, 1)[0] + " " + lines[marks[0]].split()[-1] + "\n"
            bad.write_bytes("".join(duplicate).encode("utf-8"))
            _reject(bridge, "loadfile " + str(bad), "I70")
        if "I72" in clauses:
            # Remove precisely the capability declaration, leaving all keys
            # and marks intact. Silent capability inference is also failure.
            bad.write_bytes("".join(line for i, line in enumerate(lines) if i != requires[0]).encode("utf-8"))
            _reject(bridge, "loadfile " + str(bad), "I72")
    final = bridge.snapshot()
    require(final["dump"]["text"] == baseline["dump"]["text"] and
            final["identity"]["marks"] == baseline["identity"]["marks"], "Z5_I8", "final World differs")
    return {"rejection_contracts": list(clauses), "domain_gaps": []}


def run_case(executable, case=None, *, seconds=12):
    if case is None:
        seed, clauses = 49205, ALL
    else:
        require(case.get("schema") == SCHEMA and case.get("clause") in ALL + ("I5", "I11"),
                "Z5_SETUP_REJECTION_CASE", case)
        seed, clauses = case["seed"], (case["clause"],)
    with tempfile.TemporaryDirectory(prefix="z5-rejection-contract-") as directory:
        with Bridge(executable, directory, seconds=seconds) as bridge:
            from .witnesses import free_edge_witness, geometry_witness, isolated_inputs
            if clauses[0] in ("I5", "I11"):
                row = geometry_witness(bridge, Path(directory), clauses[0])
                return {"rejection_contracts": list(clauses), "domain_gaps": [], "witnesses": [row]}
            result = _run(bridge, Path(directory), seed, clauses)
            if case is None:
                result["isolated_inputs"] = isolated_inputs(bridge, Path(directory))
                result["witnesses"] = [geometry_witness(bridge, Path(directory), clause)
                                       for clause in ("I5", "I11")]
                result["free_branches"] = [free_edge_witness(bridge, Path(directory), branch)
                                           for branch in ("u-end", "u-start", "v-end", "between")]
            return result


# Actual product-source anchors, not checker corruptions. These are manual
# candidate mutations; only a clean compile and exact 0/1/0 may certify them.
_WOOD = "geometry-templates/woodworking/native/"
_ID = "geometry-app/native/identity_ledger.inc"
_BRIDGE = "geometry-web/web_bridge.c"
MUTATIONS = {
    "Z5_M09_HOLE_CROSSING_ACCEPTED": {
        "code": "Z5_I5", "case": lambda: case_for("I5"),
        "edits": [("geometry-core/kernel/geometry.c",
                   b'!geo_loop_contains_rect(&b->outline, min_u, min_v, max_u, max_v)) {\n        return false;\n    }\n\n    for (size_t h = 0; h < b->hole_count; ++h)',
                   b'!geo_loop_contains_rect(&b->outline, min_u, min_v, max_u, max_v)) {\n        return false;\n    }\n\n    for (size_t h = 0; h < 0; ++h)', 1)]},
    "Z5_M10_PARALLEL_OVERLAP_ACCEPTED": {
        "code": "Z5_I11", "case": lambda: case_for("I11"),
        # Preserve cross-axis boundary obstacles; only the parallel obstacle
        # and the two independent final pair checks are neutralised.
        "edits": [("geometry-core/kernel/geometry.c",
                   b'if(geo_rect_overlap_positive(&cell,&obstacles[k]))ok=false;',
                   b'if(geo_rect_overlap_positive(&cell,&obstacles[k])&&(along_v?obstacles[k].max_u-obstacles[k].min_u>=obstacles[k].max_v-obstacles[k].min_v:obstacles[k].max_v-obstacles[k].min_v>=obstacles[k].max_u-obstacles[k].min_u))ok=false;', 1),
                  (_WOOD+"world_validation.c",
                   b'host_confirmed=true;\n            if(geo_rect_overlap_positive(&left,&right))return false;',
                   b'host_confirmed=true;\n            if(0)return false;', 1),
                  ("geometry-core/references.inc",
                   b'if (uv_rects_overlap(f.min_u,f.min_v,f.max_u,f.max_v,other.min_u,other.min_v,other.max_u,other.max_v)) {',
                   b'if (0) {', 1)]},
    "Z5_M04_FAILED_LOAD_ADVANCES_REVISION": {
        "code": "Z5_I8", "case": lambda: case_for("I8"),
        "edits": [(_BRIDGE,
                   b'    } else {\n        fputs("{\\\"ok\\\":false,\\\"error\\\":", stdout);\n        js_string(scene_last_error());\n        fputs(",\\\"status\\\":",stdout);js_string(g_fs_diagnostic',
                   b'    } else {\n        ++g_definition_revision;\n        fputs("{\\\"ok\\\":false,\\\"error\\\":", stdout);\n        js_string(scene_last_error());\n        fputs(",\\\"status\\\":",stdout);js_string(g_fs_diagnostic', 1)]},
    "Z5_M05_WRONG_GUIDE_AXIS_ACCEPTED": {
        "code": "Z5_I13", "case": lambda: case_for("I13"),
        "edits": [(_WOOD+"member_reference.c", b"||g.along_v!=along)", b")", 1)]},
    "Z5_M06_PARENT_CARDINALITY_CHANGE_ACCEPTED": {
        "code": "Z5_I23", "case": lambda: case_for("I23"),
        "edits": [(_WOOD+"grid_cells.c", b"if (on!=n) {", b"if (0) {", 1)]},
    "Z5_M07_DUPLICATE_INCARNATION_ACCEPTED": {
        "code": "Z5_I70", "case": lambda: case_for("I70"),
        "edits": [(_ID, b"if (!memcmp(marks[earlier].epoch, marks[j].epoch, 16) && marks[earlier].serial == marks[j].serial) {",
                   b"if (0) {", 1)]},
    "Z5_M08_INFER_MISSING_IDENTITY_CAPABILITY": {
        "code": "Z5_I72", "case": lambda: case_for("I72"),
        "edits": [(_ID, '    if (!g_identity_requires_seen) {\n        scene_error(path, line_no, "I72: 記號行缺少 requires identity-ledger/1");'.encode("utf-8"),
                   '    if (!g_identity_requires_seen) g_identity_requires_seen = true;\n    if (!g_identity_requires_seen) {\n        scene_error(path, line_no, "I72: 記號行缺少 requires identity-ledger/1");'.encode("utf-8"), 1)]},
}
