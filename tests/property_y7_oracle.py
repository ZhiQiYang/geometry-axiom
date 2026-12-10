"""Y7: exact differential adapter for main's two immutable R03 tuples.

The independent Z2 source is issue 205 comment 7239751136, T then P,
with its pinned f9c911c Policy A dependency.  It is never rewritten here.
The default is the bundled offline source archive; GEOMETRY_Y7_ORACLE_ROOT
can explicitly select another identical restored copy. Missing or changed oracle bytes are an
infrastructure error, never a skip or an accepted differential case.

This adapter performs no native calls, compilation, search or retry.  The
caller must reset a fresh one-face World, seed the returned explicit sources,
then retain every case, oracle result and native response, including failures.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import base64
import hashlib
import importlib
import importlib.util
import io
from itertools import product
import json
import os
from pathlib import Path
import re
import sys
import tarfile
import tempfile

from tests.property_y7_support import assert_support_matches


MAIN = "8d1134c2219964f151e51df096c4914fe7e7c79b"
Z2_INDEX = "https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7239751136"
POLICIES = {
    1: "21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83",
    2: "3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58",
}
KINDS = ("boundary", "main", "rc_parallel", "secondary:mark", "secondary:seam")
CHAIN = ["finish-surface", "panel-fill", "derived-placement", "from-fill", "guide", "timber", "place"]
PINS = {
    "tests/r03_composition/__init__.py": "44f2425dc3a741e7fe4c5d8f35454e00ce80d6e1b51c240614dfaa20808a5e5c",
    "tests/r03_composition/api.py": "8be626c271678d4c157acf233e3cf313b0f59e8bf82d4802948e23455ffd9855",
    "tests/r03_composition/contract.py": "b419fcf4ccc5895f9be013e7e42abca20bdc10dfc7f5c2d8ff64f027bd98e111",
    "tests/r03_composition/generator.py": "0dae38aae1871d0741e3d7611958a73df029b7c96b32696af5e32a6a4bb24e4f",
    "tests/r03_composition/checker.py": "b2471fde0ef1a020893c40aae0d5f5f242017f7803b013e98bba3d37b8caf465",
    "tests/r03_composition/checker_geometry.py": "c158c4fe3c4c500716c42e4d58a07d3736e769486c2c6966e0b25f5e69102f59",
    "tests/r03_composition/geometry_helpers.py": "b2c4abe5033c2236c121a793ee59b7b9dff65f7fc75cc9fd64a18d4892d2cde2",
    "geometry-core/framing-template/oracle/framing_oracle.py": "7aa56990aa36abab695aee816c64710ffa60974cf1880879634885259406b359",
}
_APIS = {}
_BUNDLE_TEMP = None
BUNDLE_SHA256 = "5cbd745d88014ccd45d6616c8e62495288b1cd7f6accf6a82130a5a0c3a88ea0"


class OracleInfrastructureError(RuntimeError):
    """A missing, altered or unloadable independent oracle is not a test skip."""


def restore_bundled_oracle():
    """Verify and restore exact source bytes without network, git or extraction shortcuts."""
    global _BUNDLE_TEMP
    if _BUNDLE_TEMP is not None:
        return Path(_BUNDLE_TEMP.name)
    bundle = Path(__file__).parent / "property_y7_vendor" / "z2-runtime.tar.xz.b64"
    try:
        data = base64.b64decode(b"".join(bundle.read_bytes().split()), validate=True)
    except (OSError, ValueError) as exc:
        raise OracleInfrastructureError(f"Y7_ORACLE_BUNDLE_MISSING_OR_INVALID: {bundle}") from exc
    if hashlib.sha256(data).hexdigest() != BUNDLE_SHA256:
        raise OracleInfrastructureError("Y7_ORACLE_BUNDLE_CHANGED")
    temporary = tempfile.TemporaryDirectory(prefix="geometry-y7-z2-")
    root = Path(temporary.name)
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as archive:
            members = archive.getmembers()
            names = [member.name for member in members]
            if len(names) != len(set(names)):
                raise OracleInfrastructureError("Y7_ORACLE_BUNDLE_DUPLICATE")
            manifest = json.loads(archive.extractfile("Y7-SOURCE.json").read())
            if set(names) != set(manifest["files"]) | {"Y7-SOURCE.json"}:
                raise OracleInfrastructureError("Y7_ORACLE_BUNDLE_INVENTORY")
            for member in members:
                relative = Path(member.name)
                if not member.isfile() or relative.is_absolute() or ".." in relative.parts:
                    raise OracleInfrastructureError("Y7_ORACLE_BUNDLE_UNSAFE_PATH")
                content = archive.extractfile(member).read()
                if member.name != "Y7-SOURCE.json":
                    pin = manifest["files"][member.name]
                    if len(content) != pin["bytes"] or hashlib.sha256(content).hexdigest() != pin["sha256"]:
                        raise OracleInfrastructureError(f"Y7_ORACLE_BUNDLE_FILE_CHANGED: {member.name}")
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
    except Exception as exc:
        temporary.cleanup()
        if isinstance(exc, OracleInfrastructureError):
            raise
        raise OracleInfrastructureError(f"Y7_ORACLE_BUNDLE_RESTORE: {exc}") from exc
    _BUNDLE_TEMP = temporary
    return root


def _api(oracle_root=None):
    selected = oracle_root or os.environ.get("GEOMETRY_Y7_ORACLE_ROOT")
    root = Path(selected).resolve() if selected else restore_bundled_oracle()
    if root in _APIS:
        return _APIS[root]
    for relative, expected in PINS.items():
        path = root / relative
        if not path.is_file():
            raise OracleInfrastructureError(f"Y7_ORACLE_MISSING: {path}; restore Z2 T/P and its pinned core")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise OracleInfrastructureError(f"Y7_ORACLE_CHANGED: {relative}: {actual} != {expected}")
    name = "_y7_z2_" + hashlib.sha256(str(root).encode()).hexdigest()[:16]
    package = root / "tests" / "r03_composition"
    spec = importlib.util.spec_from_file_location(name, package / "__init__.py",
                                                 submodule_search_locations=[str(package)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
        api = importlib.import_module(name + ".api")
    except Exception as exc:
        raise OracleInfrastructureError(f"Y7_ORACLE_IMPORT: {root}: {exc}") from exc
    _APIS[root] = api
    return api


def make_case(rng, index):
    """Construct one bounded case from RNG state, without checking or rerolling it.

    Most cases construct ample rectangle margins and a whole number of jig
    steps. Other predetermined families exercise both panel axes, exact X and
    documented no-retreat/legacy-common rejection boundaries.  The family is
    chosen before any product or oracle evaluation.
    """
    family = index % 20
    w = rng.choice((25, 27, 28, 30, 33))
    h = rng.choice((25, 30, 33, 40, 45))
    gap = rng.randrange(5)
    M = rng.choice((180, 240, 300, 367, 400, 450))
    P = rng.randrange(450, 1001)
    b_size = M * rng.randrange(2, 6)
    L = b_size + rng.randrange(80, 501)
    a_size = (P + gap) * rng.randrange(1, 4) + rng.randrange(3*w, P)
    version = 1 if family < 6 else 2
    label = "whole-jig-spans"
    if 12 <= family <= 17:
        label = "two-panel-axes"
        L = M * rng.randrange(2, 5) - gap // 2
        b_size = L + gap + rng.randrange(3*w, L)
    elif family == 18:
        label = "no-retreat-boundary"
        a_size = P + gap // 2 + rng.choice((w, w + w//2, 2*w, 3*w))
    elif family == 19:
        label = "exact-bearing-boundary"
        L = M * rng.randrange(2, 5) - gap // 2
        b_size = L + gap + 4*w
    denominator = rng.choice((1, 2, 4))
    upper = max(1, w // 2 - gap - 1)
    numerator = rng.randrange(1, upper * denominator + 1)
    if family == 19:
        numerator = (w // 2 - gap // 2) * denominator + rng.choice((-1, 0, 1))
    threshold = Fraction(numerator, denominator)
    along = rng.choice(("u", "v"))
    width, height = (b_size, a_size) if along == "u" else (a_size, b_size)
    u0, v0 = rng.randrange(-900, 901), rng.randrange(-900, 901)
    origin = [rng.randrange(-2000, 2001), rng.randrange(-2000, 2001), rng.randrange(1800, 4001)]
    thickness = rng.choice((6, 9, 12))
    panel = dict(id="y7-r03-board", version=1, kind="panel", name="Y7 oracle board",
                 width=P, length=L, thickness=str(thickness))
    x_input = str(threshold.numerator) if threshold.denominator == 1 else str(threshold)
    case = dict(schema="y7-r03-case/1", id=f"r03-{index:06d}", index=index, family=label,
                width=width, height=height, bounds=[u0, v0, u0+width, v0+height], origin=origin,
                template=dict(id="flat-ceiling", version=version, policyFingerprint=POLICIES[version]),
                parameters=dict(panelWidth=P, panelLength=L, gap=gap, timberWidth=w,
                                timberDepth=h, maxSecondarySpacing=M),
                layout=dict(corner=rng.choice(("min-min", "max-min", "min-max", "max-max")), lengthAlong=along),
                panel=panel, threshold=dict(num=threshold.numerator, den=threshold.denominator,
                                           input=x_input, parameterId=90, fieldId=1),
                boundary_id=1, placement_id=1, expected_host_id=2)
    ring = [[u0, v0], [u0+width, v0], [u0+width, v0+height], [u0, v0+height]]
    case["outline"] = ring
    case["surface_command"] = ("surface 1 origin " + " ".join(map(str, origin)) +
                               " u +x v +y outline " + " ".join(f"{u},{v}" for u, v in ring))
    case["engineering_operations"] = [
        {"op": "publish-material", "value": deepcopy(panel)},
        {"op": "put-parameter", "value": {"id": 90, "name": "Y7 exact bearing", "fields": [
            {"id": 1, "name": "X", "type": "dimension", "input": x_input}]}},
    ]
    return case


def native_read_request(case):
    request = {"schema": "framing-template-read/1", "boundaryId": case["boundary_id"]}
    if case["template"]["version"] == 2:
        request.update(schema="framing-template-read/2", template=deepcopy(case["template"]))
    return request


def native_request(case, read):
    return dict(schema="framing-template-generate/1", expectedRevision=read["revision"],
                contextKey=read["contextKey"], definitionFingerprint=read["definitionFingerprint"],
                boundaryId=case["boundary_id"], on=case["placement_id"],
                template=deepcopy(case["template"]), parameters=deepcopy(case["parameters"]),
                layout=deepcopy(case["layout"]), material={"boundary": "rc", "timber": "literal"},
                sources={"panel": {"id": case["panel"]["id"], "version": case["panel"]["version"]},
                         "threshold": {k: case["threshold"][k] for k in ("parameterId", "fieldId")}})


def oracle_input(case):
    p = case["parameters"]
    return dict(schema="r03-composition/1", room={"outer": deepcopy(case["outline"])}, obstacles=[],
                ceiling_z=case["origin"][2],
                parameters=dict(P=p["panelWidth"], L=p["panelLength"], gap=p["gap"],
                                w=p["timberWidth"], h=p["timberDepth"], t=int(case["panel"]["thickness"]),
                                M=p["maxSecondarySpacing"], min_piece=p["timberWidth"]),
                threshold={k: case["threshold"][k] for k in ("num", "den")},
                layout=deepcopy(case["layout"]),
                policies=dict(seam_retreat="none", r_butt=False, opening_rule="reject",
                              mark_mode="legacy_common" if case["template"]["version"] == 1 else "fixed_jig"),
                limits=dict(members=512, panels=4225, seams_per_axis=64))


def geometry_vertices(geometry):
    """The eight actual solid vertices, using the submitted three oriented axes."""
    return sorted([geometry["origin"][d] + sum(bit * size * axis[d]
                  for bit, size, axis in zip(bits, (geometry["length"], geometry["A"], geometry["B"]),
                                             geometry["axes"])) for d in range(3)]
                  for bits in product((0, 1), repeat=3))


def _geometry(case, member):
    rect = member["rect"]
    axis = 0 if member["axis"] == "x" else 1
    positive = True
    # Edge direction comes from the supplied CCW source ring. No product plan
    # or footprint is consulted to choose a timber's world orientation.
    if member["kind"] in ("boundary", "rc_parallel"):
        cross = 1-axis
        edge_at = member["rc_line"]
        matches = [(p, q) for p, q in zip(case["outline"], case["outline"][1:]+case["outline"][:1])
                   if p[cross] == q[cross] == edge_at]
        if len(matches) != 1:
            raise AssertionError("Y7_ORACLE_EDGE_SOURCE: expected one exact outline edge")
        positive = matches[0][1][axis] > matches[0][0][axis]
    direction = ("+" if positive else "-") + "uv"[axis]
    vectors = {"+u": ([1, 0, 0], [0, 1, 0], [rect[0], rect[1]]),
               "-u": ([-1, 0, 0], [0, -1, 0], [rect[2], rect[3]]),
               "+v": ([0, 1, 0], [-1, 0, 0], [rect[2], rect[1]]),
               "-v": ([0, -1, 0], [1, 0, 0], [rect[0], rect[3]])}
    length_axis, across, anchor = vectors[direction]
    p = case["parameters"]
    return dict(surface=case["expected_host_id"], centerline=rect[1-axis]+p["timberWidth"]//2,
                length=member["length"], u=anchor[0], v=anchor[1], dir=direction, side="+n",
                A=p["timberWidth"], B=p["timberDepth"],
                origin=[case["origin"][0]+anchor[0], case["origin"][1]+anchor[1], member["z0"]],
                axes=[length_axis, across, [0, 0, 1]])


def _source_range(case, vertices):
    """H3 source range and world box, derived from the case alone (#563 d2 P).

    Every R03 member lives on the derived host made from the fill on the
    finish surface of case["boundary_id"] (CHAIN; D41 keeps a D3 boundary
    reference). Its source boundary is therefore that boundary, and its
    candidate source placements are every ordinary (non-derived) placement on
    it, ascending: the fresh one-face World seeds exactly case["placement_id"].
    worldBounds is the axis-aligned box of the oracle's own eight prism
    vertices, never of the native geometry under test.
    """
    return dict(sourceBoundaryId=case["boundary_id"],
                sourcePlacementIds=[case["placement_id"]],
                worldBounds=dict(min=[min(v[d] for v in vertices) for d in range(3)],
                                 max=[max(v[d] for v in vertices) for d in range(3)]))


def _project(case, result):
    projected = []
    for m in result.get("members", []):
        kind = m["kind"] + (":" + m["mark_role"] if m["kind"] == "secondary" else "")
        if kind not in KINDS:
            raise AssertionError(f"Y7_ORACLE_UNSUPPORTED_MEMBER: {kind}")
        geometry = _geometry(case, m)
        expected_vertices = sorted([case["origin"][0]+u, case["origin"][1]+v, z]
                                   for u, v, z in product((m["rect"][0], m["rect"][2]),
                                                         (m["rect"][1], m["rect"][3]), (m["z0"], m["z1"])))
        if geometry_vertices(geometry) != expected_vertices:
            raise AssertionError("Y7_ORACLE_SOLID_PROJECTION: oriented solid is not the exact oracle prism")
        geometry.update(_source_range(case, expected_vertices))
        projected.append(dict(kind=kind, role=m["role"], rect=m["rect"], length=m["length"],
                              A=geometry["A"], B=geometry["B"], geometry=geometry,
                              priority=m["priority"], vertices=expected_vertices))
    # The external protocol specifies category then lexicographic footprint.
    # Normalize only the independent source. Never sort the native response.
    projected.sort(key=lambda m: (KINDS.index(m["kind"]), m["rect"]))
    for i, member in enumerate(projected):
        member["handle"] = f"new:{i}"
    a = 0 if case["layout"]["lengthAlong"] == "v" else 1
    seams = {"uv"[a]: sorted(result.get("seams_a", [])), "uv"[1-a]: sorted(result.get("seams_b", []))}
    raw = result.get("raw_reference") or {}
    marks = sorted({support[3] for span in raw.get("spans", [])
                    for support in span["supports"] if support[2] == "mark"})
    return dict(members=projected, seams=seams, marks=marks)


def _domain_reasons(case, result, expected):
    """Document the unchanged native subset, not an alternative generator.

    Pins and scope: Z2 INTEGRATION section 2, flat_ceiling.h descriptor,
    framing_template_bridge.inc:113-142,184 (fixed main above).
    """
    reasons = []
    if len(expected["marks"]) > 16:
        reasons.append(dict(code="WORLD_GUIDES_16", native_codes=["NATIVE_INVALID"],
                            detail="Fresh one-face main World has 16 guides; full candidate must be refused"))
    if len(expected["members"]) > 512:
        reasons.append(dict(code="MEMBERS_512", native_codes=["CAPACITY", "NATIVE_INVALID"], detail="Full member capacity"))
    p, bounds = case["parameters"], case["bounds"]
    a = 0 if case["layout"]["lengthAlong"] == "v" else 1
    w, gap = p["timberWidth"], p["gap"]
    x = Fraction(case["threshold"]["num"], case["threshold"]["den"])
    for seam in expected["seams"]["uv"[a]]:
        left = seam - w//2 - bounds[a] - w
        right = bounds[a+2] - w - seam - (w-w//2)
        if ((left > 0 and w-w//2-(gap-gap//2)-left >= x) or
                (right > 0 and w//2-gap//2-right >= x)):
            reasons.append(dict(code="IMMUTABLE_NO_RBUTT", native_codes=["POLICY_RULE_CONFLICT"],
                                detail="R-butt relocation domain is outside both immutable main tuples"))
            break
    return reasons


def evaluate_case(case, oracle_root=None):
    """Return the whole Z2 result plus exact native projection/classification."""
    data = oracle_input(case)
    result = _api(oracle_root).evaluate(data)
    # A source integrity fault cannot become an ordinary oracle rejection.
    codes = [entry.get("code", entry.get("check", ""))
             for key in ("diagnostics", "independent_failures") for entry in result.get(key, [])]
    # Z2_REFERENCE_CONFLICT and Z2_REFERENCE_CORE_LIMIT are semantic results
    # from a successfully loaded reference.build(), not source failures.
    if "Z2_REFERENCE_BYTES_CHANGED" in codes:
        raise OracleInfrastructureError("Y7_ORACLE_EVALUATION: " + repr(codes))
    expected = _project(case, result) if result.get("status") == "geometry_ok" else None
    reasons = _domain_reasons(case, result, expected) if expected else []
    status = "reject" if reasons else "accept" if expected else "oracle_reject"
    return dict(schema="y7-r03-evaluation/1", case_id=case["id"], main=MAIN,
                oracle_source=Z2_INDEX, status=status, input=data, oracle=result,
                oracle_codes=codes, expected=expected, rejection_reasons=reasons)


def _equal(actual, expected, label):
    # bool is an int subclass and 1.0 == 1 in Python. Protocol equality must
    # preserve numeric types, order, multiplicity and every expected field.
    if type(actual) is not type(expected):
        raise AssertionError(f"Y7_R03_{label}: type {type(actual).__name__} != {type(expected).__name__}")
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise AssertionError(f"Y7_R03_{label}: keys {list(actual)} != {list(expected)}")
        for key in expected:
            _equal(actual[key], expected[key], label+"."+key)
    elif isinstance(expected, (list, tuple)):
        if len(actual) != len(expected):
            raise AssertionError(f"Y7_R03_{label}: count {len(actual)} != {len(expected)}")
        for i, value in enumerate(expected):
            _equal(actual[i], value, f"{label}[{i}]")
    elif actual != expected:
        raise AssertionError(f"Y7_R03_{label}: {actual!r} != {expected!r}")


def _rejection_code(reply):
    error = reply.get("error")
    return reply.get("code") or (error.get("code") if isinstance(error, dict) else None)


def assert_evaluation_source(case, evaluation):
    """A wrong or stale oracle input is infrastructure, not a product mismatch."""
    try:
        _equal(evaluation.get("schema"), "y7-r03-evaluation/1", "SOURCE_SCHEMA")
        _equal(evaluation.get("case_id"), case["id"], "SOURCE_CASE")
        _equal(evaluation.get("main"), MAIN, "SOURCE_MAIN")
        _equal(evaluation.get("oracle_source"), Z2_INDEX, "SOURCE_ORACLE")
        _equal(evaluation.get("input"), oracle_input(case), "SOURCE_INPUT")
    except (AssertionError, KeyError, ValueError, TypeError, AttributeError) as error:
        raise OracleInfrastructureError(f"Y7_ORACLE_SOURCE_BINDING: {error}") from error


def assert_preview_matches(case, evaluation, reply):
    """Check a complete framing-template-preview response; never skip a fail."""
    assert_evaluation_source(case, evaluation)
    if reply.get("ok") is not True:
        code = _rejection_code(reply)
        if evaluation["status"] == "accept":
            raise AssertionError(f"Y7_R03_UNEXPECTED_REJECTION: {case['id']}: {reply!r}")
        permitted = {"POLICY_RULE_CONFLICT", "UNSUPPORTED_SCOPE", "NATIVE_INVALID", "CAPACITY"}
        if evaluation["rejection_reasons"]:
            permitted = {c for reason in evaluation["rejection_reasons"] for c in reason["native_codes"]}
        if code not in permitted:
            raise AssertionError(f"Y7_R03_REJECTION_KIND: {case['id']}: {reply!r}")
        if reply.get("preview") is not None:
            raise AssertionError("Y7_R03_REJECTION_HAS_CANDIDATE")
        return dict(classification="documented_rejection" if evaluation["status"] == "reject" else "oracle_rejection",
                    native_code=code, accepted_differential=False, oracle_codes=evaluation["oracle_codes"])
    if evaluation["status"] != "accept":
        raise AssertionError(f"Y7_R03_UNEXPECTED_ACCEPTANCE: {case['id']}: {evaluation['status']}: "
                             f"{evaluation['oracle_codes']!r}: {evaluation['rejection_reasons']!r}")
    expected, preview = evaluation["expected"], reply["preview"]
    _equal(reply.get("history_changed"), False, "PREVIEW_HISTORY_CHANGED")
    _equal(preview.get("schema"), "framing-template-preview/1", "PREVIEW_SCHEMA")
    _equal(preview.get("valid"), True, "PREVIEW_VALID")
    _equal(preview.get("definitionChain"), CHAIN, "DEFINITION_CHAIN")
    _equal(preview.get("supportComplete"), True, "SUPPORT_COMPLETE")
    _equal(preview.get("marks"), expected["marks"], "MARKS_ORDERED")
    _equal(preview.get("seams"), expected["seams"], "SEAMS_ORDERED")
    rows = [{k: m[k] for k in ("handle", "kind", "role", "rect", "length", "A", "B", "geometry")}
            for m in expected["members"]]
    _equal(preview.get("members"), rows, "MEMBERS_ORDERED")
    for i, (actual, wanted) in enumerate(zip(preview["members"], expected["members"])):
        _equal(geometry_vertices(actual["geometry"]), wanted["vertices"], f"MEMBER_{i}_EIGHT_VERTICES")
    _equal(preview.get("sources"), native_request(case, {"revision":"0", "contextKey":"", "definitionFingerprint":""})["sources"], "SOURCES")
    if case["template"]["version"] == 2:
        _equal(preview.get("template"), case["template"], "IMMUTABLE_TUPLE")
        if not re.fullmatch("[0-9a-f]{64}", preview.get("definitionFingerprint", "")):
            raise AssertionError("Y7_R03_CANDIDATE_FINGERPRINT")
    support = assert_support_matches(case, evaluation, preview)
    return dict(classification="accepted_differential", accepted_differential=True,
                members=len(rows), guides=len(expected["marks"]), tuple=case["template"],
                support=support)


def assert_committed_matches(case, evaluation, references):
    """Compare formal guides and each ordered ordinary timber after confirmation.

    Call on the immediate confirmed World, and optionally after undo/redo/cold
    load as appropriate. The runner owns those lifecycle operations.
    """
    assert_evaluation_source(case, evaluation)
    if evaluation["status"] != "accept" or references.get("ok") is not True:
        raise AssertionError("Y7_R03_COMMITTED_WITHOUT_ACCEPTANCE")
    expected = evaluation["expected"]
    timbers = references.get("timbers", [])
    _equal(len(timbers), len(expected["members"]), "FORMAL_MEMBER_COUNT")
    for i, (actual, wanted) in enumerate(zip(timbers, expected["members"])):
        _equal(actual.get("role"), wanted["role"], f"FORMAL_{i}_ROLE")
        _equal(actual.get("geometry"), wanted["geometry"], f"FORMAL_{i}_GEOMETRY")
        _equal(actual.get("definition", {}).get("priority"), wanted["priority"], f"FORMAL_{i}_PRIORITY")
        _equal(geometry_vertices(actual["geometry"]), wanted["vertices"], f"FORMAL_{i}_EIGHT_VERTICES")
    ids = [t["id"] for t in timbers]
    if len(set(ids)) != len(ids) or any(type(i) is not int or i <= 0 for i in ids):
        raise AssertionError("Y7_R03_FORMAL_MEMBER_IDENTITIES")
    guides = references.get("guides", [])
    _equal(len(guides), len(expected["marks"]), "FORMAL_GUIDE_COUNT")
    b = 0 if case["layout"]["lengthAlong"] == "u" else 1
    bounds, origin = case["bounds"], case["origin"]
    z = origin[2]+int(case["panel"]["thickness"])
    for i, (guide, mark) in enumerate(zip(guides, expected["marks"])):
        point = [origin[0], origin[1], z]
        point[b] += mark
        segment = ([[bounds[0], mark], [bounds[2], mark]] if b == 1 else
                   [[mark, bounds[1]], [mark, bounds[3]]])
        wanted = dict(surface=case["expected_host_id"], source="local", datum=0,
                      axis="uv"[1-b], off=mark, worldPoint=point,
                      worldDirection=[1, 0, 0] if b == 1 else [0, 1, 0], segments=[segment])
        _equal({k: guide.get(k) for k in wanted}, wanted, f"FORMAL_GUIDE_{i}")
        if not isinstance(guide.get("expression"), str) or "spec:" not in guide["expression"]:
            raise AssertionError(f"Y7_R03_FORMAL_GUIDE_{i}_SOURCE")
    gids = [g["id"] for g in guides]
    if len(set(gids)) != len(gids) or any(type(i) is not int or i <= 0 for i in gids):
        raise AssertionError("Y7_R03_FORMAL_GUIDE_IDENTITIES")
    guide_by_mark = {g["off"]: g for g in guides}
    specs = {s["name"]: s["value"] for s in references.get("specs", [])}
    grids = references.get("grids", [])
    if len(grids) != 1 or grids[0].get("surface") != case["expected_host_id"] or "fillId" not in grids[0]:
        raise AssertionError("Y7_R03_FORMAL_FROM_FILL_GRID")
    grid_id = grids[0]["id"]
    seams = expected["seams"]["uv"[b]]
    ends = [bounds[b]] + seams + [bounds[b+2]]
    start_low = case["layout"]["corner"].split("-")[b] == "min"
    panel = case["parameters"]["panelLength"]
    gap = case["parameters"]["gap"]
    panel_origin = bounds[b] if start_low else bounds[b+2] - panel
    for i, guide in enumerate(guides):
        mark = guide["off"]
        cells = [(lo, hi) for lo, hi in zip(ends, ends[1:]) if lo < mark < hi]
        if len(cells) != 1:
            raise AssertionError(f"Y7_R03_FORMAL_GUIDE_{i}_UNIQUE_CELL")
        lo, hi = cells[0]
        left_seam, right_seam = lo in seams, hi in seams
        if left_seam and right_seam:
            anchor = lo if start_low else hi
        elif left_seam:
            anchor = lo
        elif right_seam:
            anchor = hi
        else:
            anchor = lo if start_low else hi
        anchored = anchor in seams
        expression = guide["expression"]
        if anchored:
            numerator = anchor-panel_origin-panel-gap//2
            if numerator % (panel+gap):
                raise AssertionError(f"Y7_R03_FORMAL_GUIDE_{i}_SIGNED_GRID_INDEX")
            prefix = f"grid:{grid_id}:{'uv'[b]}:{numerator//(panel+gap)}+spec:"
            if not expression.startswith(prefix):
                raise AssertionError(f"Y7_R03_FORMAL_GUIDE_{i}_LIVE_SEAM_SOURCE")
            name = expression[len(prefix):]
            value = mark-anchor
        else:
            if not expression.startswith("spec:"):
                raise AssertionError(f"Y7_R03_FORMAL_GUIDE_{i}_WALL_SOURCE")
            name = expression[5:]
            value = mark
        _equal(specs.get(name), value, f"FORMAL_GUIDE_{i}_EXACT_SOURCE_VALUE")
    for i, (actual, wanted) in enumerate(zip(timbers, expected["members"])):
        if wanted["kind"] == "secondary:mark":
            mark = wanted["geometry"]["centerline"]
            _equal(actual["definition"].get("anchor"), f"at-line guide {guide_by_mark[mark]['id']}",
                   f"FORMAL_{i}_LIVE_GUIDE_ANCHOR")
    return dict(members=len(timbers), guides=len(guides), formal_geometry_checked=True)
