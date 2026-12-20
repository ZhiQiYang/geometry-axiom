"""Deterministic orthogonal models, backed by the authoritative C scene parser.

The Python executor is a reference implementation; it does not add new DSL
commands to the existing C World or advertise that the canvas supports them.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import secrets

from .common import (ModelError, canonical_bytes, digest, strict_json_loads,
                     ENGINEERING_CAPABILITY, PARAMETER_CAPABILITY, GRID_CARD_CAPABILITY, SECTION_PROFILE_CAPABILITY, PANEL_FILL_CAPABILITY,
                     scene_required_capabilities)

# The source commit contains the adopted axiom bytes identified by this digest.
# Update only after committing the corresponding SSOT change (MODELING-CONTRACT).
AXIOM_REVISION = "e5dbd7317ed4baf90a493e3cba4e55204fdf4dd8"
AXIOM_SHA256 = "b81124125ac4559bad4bb4ea12746d206a2e3c3437a89ce9e81aba6e2f9834c7"
# GEO-261 separates general geometry from the default woodworking template;
# it does not change these saved packages' geometry, formats or capabilities.
# Preserve the exact released pre-adoption pair, including every source-era gate.
PRE_DECOUPLING_AXIOM_VERSIONS = frozenset({
    ("b3c79615d0cde89bbdca72c1223d214324bc5f8f", "e5e43ec5da2030669c9ecd7a67f8b250cfb7290cf663365b2b66c51814bb77b9"),
})
# #260 (2026-10-18) allows a stagger on at most one axis per grid system for new
# commits only (D10b/I24 template text) and clarifies I5/R18 wording. Whole-World
# replacement and isolated replay never compare stagger axes, and this executor's
# geometry, formats and capabilities are unchanged; released GEO-261 main packages
# keep every source-era gate.
PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS = frozenset({
    ("e744f5316fd7c896275bdee4c34ad22ae97d9d8e", "18a9a75bcf4a5d5fed28c6c5f5cb9702d173198d7d0cd198ffad9936a4b94fa5"),
})
# #318 reading A (2026-10-23/24) only adds I19 exception three and its R6(d)(e)
# check for boundary fixed-segment ends (D11 scopes the full-face sentence); a
# World accepted before stays accepted, and geometry, formats and capabilities are
# unchanged. a00ba9e9 is the pair main declared until #318 merges, so packages built
# under it keep every source-era gate.
PRE_READING_A_AXIOM_VERSIONS = frozenset({
    ("a00ba9e95fa9be65339af167d4ab611083d269f5", "7794a7782ea87347c8b1b2f3721287c954ee3a3fa74caab570f87f066d1f892d"),
})
# R14 adopts grid-subdivision-rules/2 wording without implementing /2 in this
# executor. The exact released main 83d4ca22 pair retains every previous
# source-era permission; formats, geometry, generator and capabilities do not
# change.
PRE_R14_AXIOM_VERSIONS = frozenset({
    ("0fd8cacf799ed6ddf0fa7588243aa4e4bbb94c18", "c66c48e50e0caceef42721c79700365f090f5c48d297abba41993eeb40dba9b7"),
    # R17 was released on main before R14; its packages keep the old capability gates.
    ("347bb01d411c9a656cae213d5cec81409445cf14", "13ff6cec70900b55271d9350ca31119f31ad9b20245204d67f49576ca5219712"),
})
# R17 adopts the explicit D16a group without implementing boundary-pair/1 in
# this executor. The exact released main 343a8abe pair retains every previous
# source-era permission; formats, geometry, generator and capabilities do not
# change. Actual old-producer fixtures cover profile, stagger and card sources;
# arbitrary or cross-paired revisions remain refused.
PRE_BOUNDARY_PAIR_AXIOM_VERSIONS = frozenset({
    ("0fd8cacf799ed6ddf0fa7588243aa4e4bbb94c18", "c66c48e50e0caceef42721c79700365f090f5c48d297abba41993eeb40dba9b7"),
})
# R03 §十 adopts finite seam overrides and saved template recipes. This
# executor implements neither new capability. Preserve the exact previous
# released pair, its geometry and every existing source-era permission.
PRE_FLAT_TIMBER_AXIOM_VERSIONS = frozenset({
    ("42ac2f737828e04b301cbbfa97f7f57a18ceb050", "41bb139fdb4767327e542eb96912437c8060c1ad84f044a7d2a30ecdb13ab4ad"),
})
# R13 C/D (#43) adopts reconstruction records, adoption receipts and model
# review records as text only. This executor implements none of them. Preserve
# the exact previous released R03 pair, its geometry and every source-era gate.
PRE_RECONSTRUCTION_AXIOM_VERSIONS = frozenset({
    ("73f31618a84d4feb6fdb526a9f419c24270a0d90", "323de5e3ffdecef5019be784e8dd263f135f244ba0761ddfd89a59f1a3b823b3"),
})
# R09b (#44, Q1-A + Q2-A) adopts source reassociation and editable model
# carriers (source-reassociation/1, model-carrier-edit/1) as text only. This
# executor implements neither. Preserve the exact previous released R13 pair,
# its geometry and every source-era gate.
PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS = frozenset({
    ("fd52705bbcbc387679b02b8bef0bb80db174a6e9", "3628b16ba37fc84e193a57fb8523a6290882c8e4a005382beb74faba392645a0"),
})
# J8 (#508 items 1, 2, 5, 6, 8 and 26, approved 2026-12-02) adopts cutting-plan/2
# and timber-takeoff-sets/1 wording, R⟨FT2⟩, the beam-wrap text, FTG1, the
# A01-A59 audit revisions and the 1A one-time copy (D41a/I52a/R41a, D9/D63
# add-ons; saved-space-finish-copy/1) as text only. This executor implements none of them.
# Preserve the exact previous released R09b pair, its geometry and every source-era gate.
PRE_J8_AXIOM_VERSIONS = frozenset({
    ("4423f5b76ed37db71edf28f7d22c97358711efe4", "480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd"),
})
# I8b (2026-12-20, full text approved) schedules pending preview candidates in
# the host contract (H): one candidate slot, exclusive candidates, PENDING
# refusals, exact settlement and recovery. It is a host-contract scheduling
# clause and changes no saved geometry, package format or capability. The J8
# pair 3255c089 was declared by main's executor (released), so preserve it
# exactly, with its geometry and every source-era gate.
PRE_I8B_AXIOM_VERSIONS = frozenset({
    ("3255c089bbefbe92dc1545eca24e9ca4f5558967", "1ad22e43f20db11e1305c95f376151129e6323ba859320ebb3602b49884b1594"),
})
# The #260 A/B text of 0d9015bc (the #309 commit: one staggered axis per grid
# system, I5/R18 wording) appeared only mid-train: #309 reaches main as a second
# parent of a merge commit, so no first-parent state of main ever declared that
# pair in its executor. Like the interim digests below it is deliberately not
# listed as a compatible version (P-181), and packages stamped with it are
# refused with AXIOM_VERSION.
# grid-card-reference/1 needs D64/I74/R60, adopted at b3c79615 (#256) and kept by
# GEO-261. Besides the current revision, only these accepted pairs contain that
# contract; every other accepted pair predates it. A later adoption that retires the
# current pair must add it here, otherwise its card packages fail closed. The
# #260 adoption retired e744f531 (the GEO-261 release); its D64/I74/R60 text is
# byte-identical to the current revision's. The historical test extractor also
# pins neighbouring I38/R33 paragraphs beginning with a D64 reference. J8 A43
# and A29 change those neighbours, not D64/I74/R60 themselves; the closed proof
# in card-reference/axiom_compatibility.py retains every old broad-block pin and
# checks only those exact approved replacements. Package replay is unchanged:
# no stamp rewriting, field-id reconstruction, flattening or migration.
# I8b retires the J8 pair 3255c089; it touches none of D64/I74/R60 or the
# I38/R33 neighbours, so that pair stays listed with the same proof.
CARD_REFERENCE_AXIOM_VERSIONS = (PRE_DECOUPLING_AXIOM_VERSIONS | PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS |
                                 PRE_READING_A_AXIOM_VERSIONS | PRE_R14_AXIOM_VERSIONS | PRE_BOUNDARY_PAIR_AXIOM_VERSIONS | PRE_FLAT_TIMBER_AXIOM_VERSIONS | PRE_RECONSTRUCTION_AXIOM_VERSIONS | PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS | PRE_J8_AXIOM_VERSIONS | PRE_I8B_AXIOM_VERSIONS)
# The P-046 amendment (2026-10-11: I68 flag sentence aligned with R54's in-window undo)
# replaced the ff18cb6 text before it reached main; that interim digest was never
# declared by a main executor, so it is deliberately not listed as a compatible version.
# The P-045 amendment (2026-10-11: D51 wording, D54 fail-closed sentence) replaced
# the ee7c441 text before it reached main; that interim digest was never declared
# by a main executor, so it is deliberately not listed as a compatible version.
# The D48 label-format fix (P-044, 2026-10-11) replaced the c24ec08 and 2818289
# texts before they reached main; those interim digests were never declared by a
# main executor, so they are deliberately not listed as compatible versions.
# The K2b texts of ee7c441 (before the P-045 amendment) and a2f8c89 (before
# following K1's P-047 fix) never reached main; those interim digests were never
# declared by a main executor, so they are deliberately not listed as compatible versions.
# The K1 fixes of 2026-10-11 (P-044 D48 label format; P-047 undo semantics) replaced
# the c24ec08, 2818289 and 7c5485b texts before they reached main; those interim
# digests were never declared by a main executor, so they are deliberately not
# listed as compatible versions.
# The R43 amendment (PF-0 r2.1, 2026-10-11) replaced the a93bb34 text before it
# reached main; that interim digest was never declared by a main executor, so it
# is deliberately not listed as a compatible version.
# GEO-262 implements grid-card-reference/1 under the adopted D64/I74/R60 text.
# Pin the revision to its committed adoption source (submission A). Pre-adoption
# packages remain compatible only without card-reference capabilities or sources.
PRE_CARD_REFERENCE_AXIOM_VERSIONS = frozenset({
    ("651c661b2c4c224c58bb4a2ed0a42ed929a16aa6", "ab31dc36d5416762ac44932940a94f6142b72e831ceb62c0bc67375512109004"),
})
# Q38j adds saved-space snapshot rules without implementing /3 output.
# Existing K3 packages keep the same geometry capabilities and source gates.
PRE_SPACE_MERGE_AXIOM_VERSIONS = frozenset({
    # Released K3 main keeps its existing geometry and section-profile capabilities.
    ("d1db88ae99ca9b6858b0ada34d082e902f00c9f9", "9d4f90aacbc863941c1065a6b962f760e7e842c4d7dda55a56c4dc321f9a0f93"),
    ("9371378439563f8e2512e12299fa072c95615e9e", "604413cb9fefeedb3d8fb76ac4baa71ba751a874e36060c6fc7714a7cc122d5e"),
})
# K3 adopts identity-ledger/1 without implementing it or widening model inputs.
# Packages from the clarified stack keep the existing geometry capabilities.
PRE_IDENTITY_TRACE_AXIOM_VERSIONS = frozenset({
    ("6992607d0463bba8fae4c409af57a61066dafca2", "c878c355c0c233119686ee1ca2b0ddd2c2fbdb7eb2c8b88896a3a8a6d37cb6ad"),
    # Main's P-063/P-064 clarification release retains the same model capabilities.
    ("a393a0f01284433ca20fe8b10d9f21111026e7f1", "b06ffecf4f3b7a907a50d329f2073799d9514daa26b9056380f62ad37e5725ee"),
})
# P-049 clarifies the adopted stack without changing this executor's supported
# geometry semantics or capabilities. Packages from the followed K2a text remain valid.
PRE_STACK_CLARIFY_AXIOM_VERSIONS = frozenset({
    ("e04a63cb3e1280715cd6c24504a37f3522fa43c7", "2c20fd3d401e4246e59191f72f978c0a81a6ad34d3a297fe54abf4783e666c20"),
})
# D56-D58 / I68-I69 / R54-R55 (K2a) only add editor drafts (grid-editor-drafts/1) and
# repeated-bay assembly instances (assembly-bay-repeat/1), and amend D34 / I42 / R35 and the
# first sentence of D53 for them; this executor implements neither capability, so packages
# built under the previous adopted text (K2b incl. P-045 and K1's P-047) stay valid.
PRE_DRAFTS_TOPOLOGY_AXIOM_VERSIONS = frozenset({
    ("d787146d501b98931cc66caccdbed0006c5ca25f", "2348373fa4182f984489c068b1762725f3d9eaa4087418b0ffb5182c763213e4"),
})
# D51-D55 / I63-I67 / R51-R53 (K2b) only add project-level data, room-candidate-drafts/1
# and definition-import/1, which this executor does not implement; packages built
# under the previous adopted text (K1) stay valid.
PRE_ZERO_ROOM_AXIOM_VERSIONS = frozenset({
    ("ca3790ce7e87e1a9190cb17fb63bbe42f501f7a5", "267a308698954ca610814d3956b5b837463ccaec8d4d074236de9f9df7f8a050"),
})
# D46-D50 / I58-I62 / R47-R50 only add cutting-plan/1, which this executor does
# not implement; packages built under the previous adopted text stay valid.
PRE_CUTTING_PLAN_AXIOM_VERSIONS = frozenset({
    ("8a8b56424407bb758de0d16e66c94e21eb79aa41", "d8a0b4a1c108197f4abb5c67d73fa22aa7fa4288769f605a5a9372fd93aa7b52"),
})
# D41-D45 / I52-I57 / R41-R46 only add panel-fill/1, which this executor does
# not implement; packages built under the previous adopted text stay valid.
PRE_PANEL_FILL_AXIOM_VERSIONS = frozenset({
    ("3ad8012b6f01f9f46795a28a410ee444c5cce1a0", "29ad0c657e53d364347862fddac23ba26a248a4fd8f83487d86f9e648bd1eaf2"),
})
# The Q38 extension is additive; packages under the prior text remain supported
# only when they do not claim or contain section-profile/1 definitions.
PRE_SECTION_PROFILE_AXIOM_VERSIONS = frozenset({
    ("73b9ba1d417c1b6c9885951b24139b67f8550312", "d4bd69cd3dcbcef10802dd401a66b293afdaa09abccc6853d7a39f478cefe29a"),
})
PRE_SUBDIVISION_AXIOM_VERSIONS = frozenset({
    ("cc6adff4c9c783ce78bcbd849754b69254690cab", "d5eb43d077e7408fb032ee09f552795215fbf5fb7b097b57f7ac7ef6f2ed08f7"),
})
PRE_GENERATION_AXIOM_VERSIONS = frozenset({
    ("ccbec5fe9e4b056bcd5673fb9f69a54e888ea4e6", "264d8c5d2fa4e513418fbd611f2ef6f8d597def51d89805a75e9e21d0d24e8fe"),
})
PARAMETER_AXIOM_VERSIONS = frozenset({
    ("802f9bda1b1b8ab046f059e115dbf05a44da10df", "b19009682ba5b3e7150341ae1b5190629cb03985d500d382aa918438fb548c0b"),
    ("82074011fabdccb5918a580eef737aa227536d01", "8b3afe498b0050a50b020a3a6fc3018abfecf9f9502fccf742a32e0bc499cc03"),
})
# Known pre-engineering specification. These exact sources remain supported by
# the additive executor; arbitrary old hashes or engineering definitions do not.
LEGACY_AXIOM_VERSIONS = frozenset({
    ("494660068ceb884c1a96884a2b704e3bcf5d24ca", "bc01cf0db266f97255156e28e40fb235833031fb95f1f234ad6d90a9f08240f8"),
})
# The previous engineering release supports D26-D28, but not D29 grid systems.
# Keep it separate: adding this tuple must not grant engineering to LEGACY.
ENGINEERING_AXIOM_VERSIONS = frozenset({
    ("5698f8501d539ed3a6f0644dab854e62e3bafb1a", "1843e3e9f6a3a6db07ceaa8f62fad693039296d519791af98c2a433554308bcf"),
})
FINITE_GRID_AXIOM_VERSIONS = frozenset({
    ("b4fe75f7f03ed81b4bc9f85a044282f91bd27cb6", "2d31868524cb2776c2c405367fa69087b8f43371f320f12f3405fb14ce9fdf28"),
})
INFINITE_GRID_AXIOM_VERSIONS = frozenset({
    ("f34c0aeb56a4d2c639be924b289e3572756807d8", "b2b3ebde32f693e3853ace3d39a8618e5717d42e437019510505b3453ae87c75"),
})
SCHEMA = "geometry-model-package/1"
PROFILE = "orthogonal-model/1"
GENERATOR = {"name": "geometry-axiom-reference", "version": "1.4.0"}
SPACE_GENERATOR = {"name": "geometry-axiom-space-panel-fill", "version": "1.0.0"}
CAPABILITIES = ("extrusion/1", "shell/1", "composite-space/1",
                "solid-composition/1", "model-export/1", ENGINEERING_CAPABILITY, PARAMETER_CAPABILITY,
                SECTION_PROFILE_CAPABILITY, GRID_CARD_CAPABILITY)
_AXIOM_PATH = Path(__file__).resolve().parents[2] / "公理層.md"


def _axiom_hash():
    """條文的雜湊。行尾先正規化——CRLF/LF 是簽出方式,不是條文內容。

    GEO-153:公理層.md 在 git 裡存 LF,`.gitattributes` 沒把它標成 `-text`,
    所以 Windows 簽出來是 CRLF;直接雜湊原始 bytes 的話,AXIOM_SHA256
    (在 LF bytes 上算出來的)永遠對不上,**每一次建模都被擋成「公理變了」**。
    正規化之後這個值才是跨平台同一個,manifest 裡的 axiom_sha256 才談得上可重現。
    與 `geometry-guide/witness.py::_sha` 同一個判斷。
    """
    try:
        raw = _AXIOM_PATH.read_bytes()
    except OSError as exc:
        raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "The supported axiom source is unavailable") from exc
    actual = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
    if actual != AXIOM_SHA256:
        raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "Axiom source changed without a corresponding executor version")
    return actual


def _scene_uses_grid_system(scene):
    """Gate new source syntax before rebuilding a package claiming older axioms."""
    for index, raw in enumerate(scene.splitlines()):
        if not index:
            raw = raw.removeprefix("\ufeff")
        tokens = raw.split("#", 1)[0].split()
        if tokens and (tokens[0] == "grid-system" or
                       tokens[0] == "grid" and "from-system" in tokens[1:] or
                       tokens[:2] == ["canvas-pos", "grid-system"]):
            return True
    return False


def _scene_uses_infinite_grid(scene):
    """Old finite-grid snapshots cannot claim the new lattice/key contract."""
    for raw in scene.removeprefix("\ufeff").splitlines():
        tokens = raw.split("#", 1)[0].split()
        if not tokens:
            continue
        if (tokens[0] in {"grid-binding", "boundary-vertex-keys", "boundary-keyed"} or
                tokens[0] == "grid-system" and any(t in {"repeat", "repeat-panel"} for t in tokens[1:]) or
                tokens[0] == "grid" and "from-binding" in tokens[1:] or
                tokens[0] == "subgrid" and "lattice-cell" in tokens[1:] or
                tokens[:2] in (["canvas-pos", "grid-binding"], ["delete", "grid-binding"])):
            return True
    return False


def _scene_uses_stagger(scene):
    """D10b axis sources and band identities cannot claim pre-stagger axioms."""
    for raw in scene.removeprefix("\ufeff").splitlines():
        tokens = raw.split("#", 1)[0].split()
        if tokens and ((tokens[0] == "grid-system" and "stagger" in tokens[1:]) or
                       (tokens[0] == "place" and "at-line" in tokens[1:] and "band" in tokens[1:])):
            return True
    return False


def build_package(definitions, request, *, capabilities=None, max_cells=200000,
                  base_executable=None, presentation=None, space_panel_fill=False):
    """Validate and evaluate sources; return a complete, empty or explicit partial package.

    Invalid or unsupported input, and incomplete requests without allow_partial,
    raise ModelError. Input dictionaries are never modified.
    """
    from .engine import evaluate
    canonical_bytes(definitions)
    canonical_bytes(request)
    if type(max_cells) is not int or max_cells < 1:
        raise ModelError("INVALID", "CONFIG", "I33", "max_cells must be a positive integer")
    if type(space_panel_fill) is not bool:
        raise ModelError("INVALID", "CONFIG", "I32", "Saved-space source admission must be explicit")
    catalog = (*CAPABILITIES, PANEL_FILL_CAPABILITY) if space_panel_fill else CAPABILITIES
    available = list(catalog) if capabilities is None else capabilities
    result = evaluate(copy.deepcopy(definitions), copy.deepcopy(request),
                      capabilities=available, max_cells=max_cells,
                      base_executable=base_executable, space_panel_fill=space_panel_fill)
    # evaluate checks known definition contradictions before capability errors.
    active = [c for c in catalog if c in available and
              (c not in (ENGINEERING_CAPABILITY, PARAMETER_CAPABILITY, GRID_CARD_CAPABILITY, SECTION_PROFILE_CAPABILITY, PANEL_FILL_CAPABILITY) or c in result["required_capabilities"])]
    package = {
        "manifest": {"schema": SCHEMA, "profile": PROFILE,
                     "axiom_revision": AXIOM_REVISION,
                     "axiom_sha256": _axiom_hash(),
                     "generator": dict(SPACE_GENERATOR if space_panel_fill else GENERATOR), "capabilities": active,
                     "units": "mm",
                     "coordinate_system": {"handedness": "right", "up": "+Z"},
                     "source_sha256": digest(result["definitions"]),
                     "geometry_sha256": digest(result["derived"])},
        "definitions": result["definitions"], "request": result["request"],
        "derived": result["derived"], "diagnostics": result["diagnostics"],
    }
    if presentation is not None:
        canonical_bytes(presentation)
        package["presentation"] = copy.deepcopy(presentation)
    canonical_bytes(package)
    return package


def _accepted_axiom_versions(current_version):
    """The verifier and compatibility regressions share the exact allowlist."""
    return frozenset({
            current_version, *LEGACY_AXIOM_VERSIONS, *ENGINEERING_AXIOM_VERSIONS,
            *FINITE_GRID_AXIOM_VERSIONS, *INFINITE_GRID_AXIOM_VERSIONS, *PARAMETER_AXIOM_VERSIONS, *PRE_GENERATION_AXIOM_VERSIONS, *PRE_SUBDIVISION_AXIOM_VERSIONS,
            *PRE_SECTION_PROFILE_AXIOM_VERSIONS, *PRE_PANEL_FILL_AXIOM_VERSIONS,
            *PRE_CUTTING_PLAN_AXIOM_VERSIONS, *PRE_ZERO_ROOM_AXIOM_VERSIONS,
            *PRE_DRAFTS_TOPOLOGY_AXIOM_VERSIONS,
            *PRE_STACK_CLARIFY_AXIOM_VERSIONS,
            *PRE_IDENTITY_TRACE_AXIOM_VERSIONS,
            *PRE_SPACE_MERGE_AXIOM_VERSIONS,
            *PRE_CARD_REFERENCE_AXIOM_VERSIONS,
            *PRE_DECOUPLING_AXIOM_VERSIONS,
            *PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS,
            *PRE_READING_A_AXIOM_VERSIONS, *PRE_R14_AXIOM_VERSIONS, *PRE_BOUNDARY_PAIR_AXIOM_VERSIONS, *PRE_FLAT_TIMBER_AXIOM_VERSIONS, *PRE_RECONSTRUCTION_AXIOM_VERSIONS, *PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS, *PRE_J8_AXIOM_VERSIONS, *PRE_I8B_AXIOM_VERSIONS})


def _pre_card_reference_versions(current_version):
    """Accepted versions whose axiom text predates D64/I74/R60 (shared with the regressions)."""
    return _accepted_axiom_versions(current_version) - {current_version} - CARD_REFERENCE_AXIOM_VERSIONS


def verify_package(package, *, max_cells=200000, base_executable=None, space_panel_fill=None):
    """Rebuild from definitions and reject any altered or incompatible snapshot."""
    canonical_bytes(package)
    keys = {"manifest", "definitions", "request", "derived", "diagnostics"}
    if not isinstance(package, dict) or not keys <= package.keys() or set(package) - keys - {"presentation"}:
        raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Unexpected or missing package fields")
    manifest = package["manifest"]
    required = {"schema", "profile", "axiom_revision", "axiom_sha256", "generator",
                "capabilities", "units", "coordinate_system", "source_sha256", "geometry_sha256"}
    if not isinstance(manifest, dict) or set(manifest) != required:
        raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Unexpected or missing manifest fields")
    if manifest["schema"] != SCHEMA or manifest["profile"] != PROFILE:
        raise ModelError("UNSUPPORTED", "VERSION", "I32", "Unsupported package schema or modeling profile")
    current_version = (AXIOM_REVISION, _axiom_hash())
    supplied_version = (manifest["axiom_revision"], manifest["axiom_sha256"])
    if not all(type(part) is str for part in supplied_version) or supplied_version not in _accepted_axiom_versions(current_version):
        raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "This executor does not implement the supplied axiom revision")
    if supplied_version != current_version:
        definitions = package["definitions"]
        if (not isinstance(definitions, dict) or type(definitions.get("base_scene")) is not str):
            raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Expected complete source definitions")
        # Accepted versions older than the D64/I74/R60 adoption cannot carry card
        # references. Inspect source syntax as well as declarations so stripping
        # either capability marker cannot grant the new semantics.
        if supplied_version in _pre_card_reference_versions(current_version):
            if (GRID_CARD_CAPABILITY in scene_required_capabilities(definitions["base_scene"]) or
                    isinstance(manifest["capabilities"], list) and GRID_CARD_CAPABILITY in manifest["capabilities"]):
                raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "grid-card-reference/1 requires the adopted D64/I74/R60 axiom revision")
        if supplied_version not in PRE_PANEL_FILL_AXIOM_VERSIONS | PRE_CUTTING_PLAN_AXIOM_VERSIONS | PRE_ZERO_ROOM_AXIOM_VERSIONS | PRE_DRAFTS_TOPOLOGY_AXIOM_VERSIONS | PRE_STACK_CLARIFY_AXIOM_VERSIONS | PRE_IDENTITY_TRACE_AXIOM_VERSIONS | PRE_SPACE_MERGE_AXIOM_VERSIONS | PRE_CARD_REFERENCE_AXIOM_VERSIONS | PRE_DECOUPLING_AXIOM_VERSIONS | PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS | PRE_READING_A_AXIOM_VERSIONS | PRE_R14_AXIOM_VERSIONS | PRE_BOUNDARY_PAIR_AXIOM_VERSIONS | PRE_FLAT_TIMBER_AXIOM_VERSIONS | PRE_RECONSTRUCTION_AXIOM_VERSIONS | PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS | PRE_J8_AXIOM_VERSIONS | PRE_I8B_AXIOM_VERSIONS and (
                SECTION_PROFILE_CAPABILITY in scene_required_capabilities(definitions["base_scene"]) or
                isinstance(manifest["capabilities"], list) and SECTION_PROFILE_CAPABILITY in manifest["capabilities"]):
            raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "Section profiles require the adopted Q38 axiom revision")
        if supplied_version not in PRE_SECTION_PROFILE_AXIOM_VERSIONS | PRE_PANEL_FILL_AXIOM_VERSIONS | PRE_CUTTING_PLAN_AXIOM_VERSIONS | PRE_ZERO_ROOM_AXIOM_VERSIONS | PRE_DRAFTS_TOPOLOGY_AXIOM_VERSIONS | PRE_STACK_CLARIFY_AXIOM_VERSIONS | PRE_IDENTITY_TRACE_AXIOM_VERSIONS | PRE_SPACE_MERGE_AXIOM_VERSIONS | PRE_CARD_REFERENCE_AXIOM_VERSIONS | PRE_DECOUPLING_AXIOM_VERSIONS | PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS | PRE_READING_A_AXIOM_VERSIONS | PRE_R14_AXIOM_VERSIONS | PRE_BOUNDARY_PAIR_AXIOM_VERSIONS | PRE_FLAT_TIMBER_AXIOM_VERSIONS | PRE_RECONSTRUCTION_AXIOM_VERSIONS | PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS | PRE_J8_AXIOM_VERSIONS | PRE_I8B_AXIOM_VERSIONS and "grid-subdivision-rules/1" in scene_required_capabilities(definitions["base_scene"]):
            raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "Source subdivision requires its adopted axiom revision")
        if supplied_version not in PRE_GENERATION_AXIOM_VERSIONS | PRE_SUBDIVISION_AXIOM_VERSIONS | PRE_SECTION_PROFILE_AXIOM_VERSIONS | PRE_PANEL_FILL_AXIOM_VERSIONS | PRE_CUTTING_PLAN_AXIOM_VERSIONS | PRE_ZERO_ROOM_AXIOM_VERSIONS | PRE_DRAFTS_TOPOLOGY_AXIOM_VERSIONS | PRE_STACK_CLARIFY_AXIOM_VERSIONS | PRE_IDENTITY_TRACE_AXIOM_VERSIONS | PRE_SPACE_MERGE_AXIOM_VERSIONS | PRE_CARD_REFERENCE_AXIOM_VERSIONS | PRE_DECOUPLING_AXIOM_VERSIONS | PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS | PRE_READING_A_AXIOM_VERSIONS | PRE_R14_AXIOM_VERSIONS | PRE_BOUNDARY_PAIR_AXIOM_VERSIONS | PRE_FLAT_TIMBER_AXIOM_VERSIONS | PRE_RECONSTRUCTION_AXIOM_VERSIONS | PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS | PRE_J8_AXIOM_VERSIONS | PRE_I8B_AXIOM_VERSIONS and _scene_uses_stagger(definitions["base_scene"]):
            raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "Stagger sources and band anchors require the stagger axiom revision")
        if supplied_version not in PARAMETER_AXIOM_VERSIONS | PRE_GENERATION_AXIOM_VERSIONS | PRE_SUBDIVISION_AXIOM_VERSIONS | PRE_SECTION_PROFILE_AXIOM_VERSIONS | PRE_PANEL_FILL_AXIOM_VERSIONS | PRE_CUTTING_PLAN_AXIOM_VERSIONS | PRE_ZERO_ROOM_AXIOM_VERSIONS | PRE_DRAFTS_TOPOLOGY_AXIOM_VERSIONS | PRE_STACK_CLARIFY_AXIOM_VERSIONS | PRE_IDENTITY_TRACE_AXIOM_VERSIONS | PRE_SPACE_MERGE_AXIOM_VERSIONS | PRE_CARD_REFERENCE_AXIOM_VERSIONS | PRE_DECOUPLING_AXIOM_VERSIONS | PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS | PRE_READING_A_AXIOM_VERSIONS | PRE_R14_AXIOM_VERSIONS | PRE_BOUNDARY_PAIR_AXIOM_VERSIONS | PRE_FLAT_TIMBER_AXIOM_VERSIONS | PRE_RECONSTRUCTION_AXIOM_VERSIONS | PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS | PRE_J8_AXIOM_VERSIONS | PRE_I8B_AXIOM_VERSIONS and (PARAMETER_CAPABILITY in scene_required_capabilities(definitions["base_scene"]) or PARAMETER_CAPABILITY in manifest["capabilities"]):
            raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "Parameter sources require the parameter axiom revision")
        if supplied_version not in INFINITE_GRID_AXIOM_VERSIONS | PARAMETER_AXIOM_VERSIONS | PRE_GENERATION_AXIOM_VERSIONS | PRE_SUBDIVISION_AXIOM_VERSIONS | PRE_SECTION_PROFILE_AXIOM_VERSIONS | PRE_PANEL_FILL_AXIOM_VERSIONS | PRE_CUTTING_PLAN_AXIOM_VERSIONS | PRE_ZERO_ROOM_AXIOM_VERSIONS | PRE_DRAFTS_TOPOLOGY_AXIOM_VERSIONS | PRE_STACK_CLARIFY_AXIOM_VERSIONS | PRE_IDENTITY_TRACE_AXIOM_VERSIONS | PRE_SPACE_MERGE_AXIOM_VERSIONS | PRE_CARD_REFERENCE_AXIOM_VERSIONS | PRE_DECOUPLING_AXIOM_VERSIONS | PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS | PRE_READING_A_AXIOM_VERSIONS | PRE_R14_AXIOM_VERSIONS | PRE_BOUNDARY_PAIR_AXIOM_VERSIONS | PRE_FLAT_TIMBER_AXIOM_VERSIONS | PRE_RECONSTRUCTION_AXIOM_VERSIONS | PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS | PRE_J8_AXIOM_VERSIONS | PRE_I8B_AXIOM_VERSIONS and _scene_uses_infinite_grid(definitions["base_scene"]):
            raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "Infinite-grid sources require the infinite-grid axiom revision")
        if supplied_version not in FINITE_GRID_AXIOM_VERSIONS | INFINITE_GRID_AXIOM_VERSIONS | PARAMETER_AXIOM_VERSIONS | PRE_GENERATION_AXIOM_VERSIONS | PRE_SUBDIVISION_AXIOM_VERSIONS | PRE_SECTION_PROFILE_AXIOM_VERSIONS | PRE_PANEL_FILL_AXIOM_VERSIONS | PRE_CUTTING_PLAN_AXIOM_VERSIONS | PRE_ZERO_ROOM_AXIOM_VERSIONS | PRE_DRAFTS_TOPOLOGY_AXIOM_VERSIONS | PRE_STACK_CLARIFY_AXIOM_VERSIONS | PRE_IDENTITY_TRACE_AXIOM_VERSIONS | PRE_SPACE_MERGE_AXIOM_VERSIONS | PRE_CARD_REFERENCE_AXIOM_VERSIONS | PRE_DECOUPLING_AXIOM_VERSIONS | PRE_ONE_AXIS_STAGGER_AXIOM_VERSIONS | PRE_READING_A_AXIOM_VERSIONS | PRE_R14_AXIOM_VERSIONS | PRE_BOUNDARY_PAIR_AXIOM_VERSIONS | PRE_FLAT_TIMBER_AXIOM_VERSIONS | PRE_RECONSTRUCTION_AXIOM_VERSIONS | PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS | PRE_J8_AXIOM_VERSIONS | PRE_I8B_AXIOM_VERSIONS and _scene_uses_grid_system(definitions["base_scene"]):
            raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "Grid-system sources require the grid-system axiom revision")
        if supplied_version in LEGACY_AXIOM_VERSIONS and (
                scene_required_capabilities(definitions["base_scene"]) or
                isinstance(manifest["capabilities"], list) and ENGINEERING_CAPABILITY in manifest["capabilities"]):
            raise ModelError("UNSUPPORTED", "AXIOM_VERSION", "I32", "Engineering sources require the engineering axiom revision")
    generator = manifest["generator"]
    if not isinstance(generator, dict) or set(generator) != {"name", "version"} or any(
            not isinstance(value, str) or not value.strip() for value in generator.values()):
        raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Generator requires nonempty name and version strings")
    if manifest["units"] != "mm" or manifest["coordinate_system"] != {"handedness": "right", "up": "+Z"}:
        raise ModelError("INVALID", "COORDINATE_SYSTEM", "D25", "An explicit adapter is required for other units or axes")
    if type(manifest["capabilities"]) is not list:
        raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Manifest capabilities must be an ordered array")
    expected_space_producer = space_panel_fill
    space_panel_fill = manifest["generator"] == SPACE_GENERATOR
    if expected_space_producer is not None and expected_space_producer is not space_panel_fill:
        raise ModelError("UNSUPPORTED", "CAPABILITY", "I32", "Saved-space producer does not match the supplied package")
    if PANEL_FILL_CAPABILITY in manifest["capabilities"] and (
            not space_panel_fill or supplied_version != current_version):
        raise ModelError("UNSUPPORTED", "CAPABILITY", "I32", "Panel-fill saved models require their explicit producer and adopted source revision")
    if manifest["source_sha256"] != digest(package["definitions"]) or manifest["geometry_sha256"] != digest(package["derived"]):
        raise ModelError("INVALID", "HASH_MISMATCH", "I31", "Package definitions or geometry digest differs")
    rebuilt = build_package(package["definitions"], package["request"],
                            capabilities=manifest["capabilities"], max_cells=max_cells,
                            base_executable=base_executable,
                            presentation=package.get("presentation"), space_panel_fill=space_panel_fill)
    for key in ("definitions", "request", "derived"):
        if canonical_bytes(rebuilt[key]) != canonical_bytes(package[key]):
            raise ModelError("INVALID", "SNAPSHOT_MISMATCH", "I31", "Rebuilt package differs in " + key, path=[key])
    if manifest["capabilities"] != rebuilt["manifest"]["capabilities"]:
        raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Capabilities must be unique and canonically ordered")
    # Another conforming generator can use different diagnostic wording/codes.
    # Validate its records and required root coverage, then return our rebuilt
    # package with our own generator and diagnostic evidence.
    diagnostics = package["diagnostics"]
    if not isinstance(diagnostics, list):
        raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Diagnostics must be an array")
    diagnostic_keys = {"root", "path", "code", "clause", "message"}
    roots = {(r["kind"], r["id"]) for r in rebuilt["request"]["roots"]}
    for item in diagnostics:
        if (not isinstance(item, dict) or not diagnostic_keys <= item.keys()
                or set(item) - diagnostic_keys - {"missing"}
                or any(not isinstance(item[k], str) or not item[k] for k in ("code", "clause", "message"))
                or not isinstance(item["path"], list) or any(not isinstance(p, str) for p in item["path"])):
            raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Unexpected diagnostic fields")
        ref = item["root"]
        if (not isinstance(ref, dict) or set(ref) != {"kind", "id"}
                or not isinstance(ref["kind"], str) or type(ref["id"]) is not int
                or (ref["kind"], ref["id"]) not in roots):
            raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "Diagnostic must identify a requested root")
        if "missing" in item:
            missing = item["missing"]
            valid_ref = (isinstance(missing, dict) and set(missing) == {"kind", "id"}
                         and isinstance(missing["kind"], str) and type(missing["id"]) is int
                         and 0 <= missing["id"] <= 0xFFFFFFFF)
            if not isinstance(missing, str) and not valid_ref:
                raise ModelError("INVALID", "PACKAGE_SCHEMA", "D25", "missing must name a specification or typed reference")
    diagnosed = {(d["root"]["kind"], d["root"]["id"]) for d in diagnostics}
    present = {(o["root"]["kind"], o["root"]["id"]) for o in rebuilt["derived"]["objects"]}
    if not (roots - present) <= diagnosed:
        raise ModelError("INVALID", "SNAPSHOT_MISMATCH", "I31", "Omitted roots require explicit diagnostics")
    for obj in rebuilt["derived"]["objects"]:
        if obj["status"] == "EMPTY" and not any(d["root"] == obj["root"] and d["code"] == "EMPTY_RESULT" for d in diagnostics):
            raise ModelError("INVALID", "SNAPSHOT_MISMATCH", "I31", "Empty roots require EMPTY_RESULT evidence")
    return rebuilt


from geometry_app.model_world import ModelWorld as _HostModelWorld


class ModelWorld(_HostModelWorld):
    """Compatibility wrapper; this module remains the protocol authority."""
    def __init__(self, definitions, request, **options):
        from .base import _build_adapter
        from geometry_app.bootstrap import default_provider
        from geometry_app.model_world import runtime_stamp
        provider = default_provider()
        super().__init__(definitions, request,
            build=lambda *args, **kwargs: build_package(*args, **kwargs),
            verify=lambda *args, **kwargs: verify_package(*args, **kwargs),
            stamp_reader=lambda: runtime_stamp(base_executable=options.get("base_executable"),
                                               resolve_adapter=_build_adapter,
                                               provider_identity=provider.identity),
            options=options)


__all__ = ["build_package", "verify_package", "ModelWorld", "ModelError",
           "canonical_bytes", "strict_json_loads", "CAPABILITIES", "PROFILE"]
