"""Engineering capability boundaries and exact known-axiom compatibility."""
from copy import deepcopy
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "geometry-core"))
import modeling
from modeling import ModelError, ModelWorld, build_package, verify_package
from modeling.base import load_base
from modeling.common import canonical_bytes, digest, scene_required_capabilities

LEGACY_VERSION = ("494660068ceb884c1a96884a2b704e3bcf5d24ca", "bc01cf0db266f97255156e28e40fb235833031fb95f1f234ad6d90a9f08240f8")
ENGINEERING_VERSION = ("5698f8501d539ed3a6f0644dab854e62e3bafb1a", "1843e3e9f6a3a6db07ceaa8f62fad693039296d519791af98c2a433554308bcf")
FINITE_GRID_VERSION = ("b4fe75f7f03ed81b4bc9f85a044282f91bd27cb6", "2d31868524cb2776c2c405367fa69087b8f43371f320f12f3405fb14ce9fdf28")
CLARIFIED_MAIN_VERSION = ("a393a0f01284433ca20fe8b10d9f21111026e7f1", "b06ffecf4f3b7a907a50d329f2073799d9514daa26b9056380f62ad37e5725ee")
K3_MAIN_VERSION = ('d1db88ae99ca9b6858b0ada34d082e902f00c9f9', '9d4f90aacbc863941c1065a6b962f760e7e842c4d7dda55a56c4dc321f9a0f93')
PRE_CARD_REFERENCE_MAIN_VERSION = ("651c661b2c4c224c58bb4a2ed0a42ed929a16aa6", "ab31dc36d5416762ac44932940a94f6142b72e831ceb62c0bc67375512109004")
PRE_ONE_AXIS_STAGGER_MAIN_VERSION = ("e744f5316fd7c896275bdee4c34ad22ae97d9d8e", "18a9a75bcf4a5d5fed28c6c5f5cb9702d173198d7d0cd198ffad9936a4b94fa5")
D64_ADOPTION_MAIN_VERSION = ("b3c79615d0cde89bbdca72c1223d214324bc5f8f", "e5e43ec5da2030669c9ecd7a67f8b250cfb7290cf663365b2b66c51814bb77b9")
# main's executor pair from the #260 adoption until #318 (reading A) merges.
PRE_READING_A_MAIN_VERSION = ("a00ba9e95fa9be65339af167d4ab611083d269f5", "7794a7782ea87347c8b1b2f3721287c954ee3a3fa74caab570f87f066d1f892d")
# The exact executor pair released on main before the R14 wording adoption.
# Its D64/I74/R60 text remains byte-identical; do not derive this oracle from modeling.
PRE_R14_MAIN_VERSION = ("0fd8cacf799ed6ddf0fa7588243aa4e4bbb94c18", "c66c48e50e0caceef42721c79700365f090f5c48d297abba41993eeb40dba9b7")
# Fixed pre-R17 producer main 343a8abe declared this exact pair. The approved
# R17 adoption does not alter any of D64/I74/R60; independently pinned below.
PRE_BOUNDARY_PAIR_MAIN_VERSION = ("0fd8cacf799ed6ddf0fa7588243aa4e4bbb94c18", "c66c48e50e0caceef42721c79700365f090f5c48d297abba41993eeb40dba9b7")
BOUNDARY_PAIR_ADOPTION_VERSION = ("347bb01d411c9a656cae213d5cec81409445cf14", "13ff6cec70900b55271d9350ca31119f31ad9b20245204d67f49576ca5219712")
R14_ON_R17_ADOPTION_VERSION = ("42ac2f737828e04b301cbbfa97f7f57a18ceb050", "41bb139fdb4767327e542eb96912437c8060c1ad84f044a7d2a30ecdb13ab4ad")
# R03 adopts the approved §十 text only; the executor retains its current capabilities.
R03_ADOPTION_VERSION = ("73f31618a84d4feb6fdb526a9f419c24270a0d90", "323de5e3ffdecef5019be784e8dd263f135f244ba0761ddfd89a59f1a3b823b3")
# R13 C/D (#43) adopts the approved text only; the executor retains its current capabilities.
R13_ADOPTION_VERSION = ("fd52705bbcbc387679b02b8bef0bb80db174a6e9", "3628b16ba37fc84e193a57fb8523a6290882c8e4a005382beb74faba392645a0")
# R09b (#44, Q1-A + Q2-A) adopts the approved text only; the executor retains its current capabilities.
R09B_ADOPTION_VERSION = ("4423f5b76ed37db71edf28f7d22c97358711efe4", "480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd")
J8_ADOPTION_VERSION = ("3255c089bbefbe92dc1545eca24e9ca4f5558967", "1ad22e43f20db11e1305c95f376151129e6323ba859320ebb3602b49884b1594")
# I8b (2026-12-20) adopts the host-contract preview-scheduling text only; geometry, formats and
# capabilities are unchanged and the released J8 pair stays accepted with every source-era gate.
I8B_ADOPTION_VERSION = ("e5dbd7317ed4baf90a493e3cba4e55204fdf4dd8", "b81124125ac4559bad4bb4ea12746d206a2e3c3437a89ce9e81aba6e2f9834c7")
# The #309 commit's executor pair (#260 A/B text). #309 reaches main only as the second parent
# of a merge commit, so no first-parent state of main ever declared it (P-181): like the
# interim digests listed in modeling/__init__.py it is deliberately NOT an accepted version.
NEVER_DECLARED_309_AB_VERSION = ("0d9015bc5a83fbb0b39e52555ce2da78f1c668ea", "f10ef7ca8a4c1e5154fc705116f30be31e7d9374dd963b9f99d9c2268d34981c")
# Every accepted pair whose axiom text already contains the adopted D64/I74/R60
# contract. Spelled out here (not read back from modeling) so that dropping a
# pair from CARD_REFERENCE_AXIOM_VERSIONS cannot also shrink the list that checks it.
POST_D64_MAIN_VERSIONS = (D64_ADOPTION_MAIN_VERSION, PRE_ONE_AXIS_STAGGER_MAIN_VERSION,
                          PRE_READING_A_MAIN_VERSION, PRE_R14_MAIN_VERSION, PRE_BOUNDARY_PAIR_MAIN_VERSION,
                          BOUNDARY_PAIR_ADOPTION_VERSION, R14_ON_R17_ADOPTION_VERSION, R03_ADOPTION_VERSION,
                          R13_ADOPTION_VERSION, R09B_ADOPTION_VERSION, J8_ADOPTION_VERSION)
# SHA-256 of the D64 / I74 / R60 blocks of 公理層.md (see card_clause_sha256), recorded per
# revision from the committed 公理層.md bytes (LF). The pairs that may carry
# grid-card-reference/1 -- b3c79615 (adoption), e744f531 (GEO-261 release), a00ba9e9 (#260)
# 0fd8cacf (#318), 1a211e5b (R14) and 347bb01d (R17) -- hold byte-identical clause text,
# independently verified across source commits (D64: 6 blocks, I74/R60: 1 each).
# This is what makes the preceding pairs safe to
# list in CARD_REFERENCE_AXIOM_VERSIONS. If the current text of these clauses ever changes,
# the pinned current entry goes red and every listed pair has to be re-verified.
_CARD_CLAUSES = {
    'D64': 'e490bb7ecf9cd9630a7a32071e1fd51d368b731de1ec61fff7d21482e5abf6cf',
    'I74': '9925536849dd62c9f52a7d2e02c49c88c820b29be4404ca39d952b404adba551',
    'R60': '8c1513dfa65831b34a54a53ad3d6000b3234d4d09945a43071fe5992e70d50e7',
}
CARD_CLAUSE_SHA256 = {
    D64_ADOPTION_MAIN_VERSION[0]: _CARD_CLAUSES,
    PRE_ONE_AXIS_STAGGER_MAIN_VERSION[0]: _CARD_CLAUSES,
    'a00ba9e95fa9be65339af167d4ab611083d269f5': _CARD_CLAUSES,
    '0fd8cacf799ed6ddf0fa7588243aa4e4bbb94c18': _CARD_CLAUSES,
    '347bb01d411c9a656cae213d5cec81409445cf14': _CARD_CLAUSES,
    '42ac2f737828e04b301cbbfa97f7f57a18ceb050': _CARD_CLAUSES,
    '73f31618a84d4feb6fdb526a9f419c24270a0d90': _CARD_CLAUSES,
    'fd52705bbcbc387679b02b8bef0bb80db174a6e9': _CARD_CLAUSES,
    '4423f5b76ed37db71edf28f7d22c97358711efe4': _CARD_CLAUSES,
    # Keep the exact broad-block pin. The legacy extractor also collects D64
    # references inside I38 and R33; J8 A43/A29 change those neighbouring clauses.
    '3255c089bbefbe92dc1545eca24e9ca4f5558967': {
        'D64': 'aa15eddcf4e6e78b8f9aa26bb3b58526b024cb14215f72d52975a6ff4edde3f0',
        'I74': '9925536849dd62c9f52a7d2e02c49c88c820b29be4404ca39d952b404adba551',
        'R60': '8c1513dfa65831b34a54a53ad3d6000b3234d4d09945a43071fe5992e70d50e7',
    },
    # I8b touches none of D64/I74/R60 or I38/R33; recorded as actually committed.
    'e5dbd7317ed4baf90a493e3cba4e55204fdf4dd8': {
        'D64': 'aa15eddcf4e6e78b8f9aa26bb3b58526b024cb14215f72d52975a6ff4edde3f0',
        'I74': '9925536849dd62c9f52a7d2e02c49c88c820b29be4404ca39d952b404adba551',
        'R60': '8c1513dfa65831b34a54a53ad3d6000b3234d4d09945a43071fe5992e70d50e7',
    },
}
# Revisions whose text already carries the J8 A29/A43 neighbours (current broad-block hashes).
POST_J8_CARD_REVISIONS = frozenset({J8_ADOPTION_VERSION[0], I8B_ADOPTION_VERSION[0]})


def card_clause_sha256(text):
    """SHA-256 per clause id of every block that starts with D64 / I74 / R60.

    A block runs from its first line to the line before the next clause head
    ('D12 ', '**D12 ', 'I74 ', 'R60 ' ...) or the next '## ' heading. `text` is LF-normalised.
    """
    start = re.compile(r'^(?:\*\*)?([DIR]\d+[a-z]?)[ \u3000（(：:*]')
    lines = text.split('\n')
    marks = []
    for number, line in enumerate(lines):
        found = start.match(line)
        if found:
            marks.append((number, found.group(1)))
        elif line.startswith('## '):
            marks.append((number, '##'))
    blocks = {clause: [] for clause in ('D64', 'I74', 'R60')}
    for index, (number, clause) in enumerate(marks):
        if clause in blocks:
            end = marks[index + 1][0] if index + 1 < len(marks) else len(lines)
            blocks[clause].append('\n'.join(lines[number:end]))
    return {clause: hashlib.sha256('\n'.join(parts).encode('utf-8')).hexdigest()
            for clause, parts in blocks.items()}
# Frozen, unmodified build_package output of main e980cb0d (the GEO-261 release),
# produced natively by make_fixture.sh in a clean clone with that main's own adapter;
# see each fixture's provenance.  Pin the SHA-256 the producer recorded when committing.
PRE_ONE_AXIS_STAGGER_FIXTURES = {
    "model-package-main-e980cb0d-profile.json": "34682e2fa04c734e361c1518276d404dc8219343162086ee4f83b3f5f5db6080",
    "model-package-main-e980cb0d-stagger.json": "fd60c8c5d5e052a504e304b0e870ac8bd4033f22e623c89e4a510503526492b8",
}
PRE_ONE_AXIS_STAGGER_READY = all((ROOT / "tests/fixtures" / name).is_file() for name in PRE_ONE_AXIS_STAGGER_FIXTURES)
CASE = json.loads((ROOT / "geometry-core/modeling-cases.json").read_text())["cases"][0]


class EngineeringAdapterProtocol(unittest.TestCase):
    def snapshot(self, scene="", capabilities=None):
        value = {"ok": True, "schema": "geometry-base-snapshot/1", "base_scene": scene,
                 "specs": [], "placements": [], "solids": [], "unplaced_timbers": [], "dependencies": []}
        if capabilities is not None:
            value["required_capabilities"] = capabilities
        return value

    def adapter(self, source, snapshot):
        output = SimpleNamespace(stdout=canonical_bytes(snapshot), returncode=0)
        # This is a protocol fixture; the native process and its binary identity
        # are both supplied at the same mocked boundary.
        with mock.patch("modeling.base.subprocess.run", return_value=output), \
                mock.patch("geometry_app.source_closure.binary_identity", return_value=("test-only-adapter",)):
            return load_base(source, executable="test-only-adapter")

    def test_old_snapshot_protocol_is_accepted_for_legacy_sources_only(self):
        self.adapter("", self.snapshot())
        with self.assertRaises(ModelError) as caught:
            self.adapter("requires engineering-spec/1\n", self.snapshot())
        self.assertEqual(caught.exception.code, "BASE_PROTOCOL")

    def test_adapter_must_preserve_source_marker_and_required_capabilities(self):
        source = "requires engineering-spec/1\nengineering material encoded-source\n"
        self.adapter(source, self.snapshot(source, ["engineering-spec/1"]))
        for snapshot in [self.snapshot(source), self.snapshot("", ["engineering-spec/1"]),
                         self.snapshot(source, ["engineering-spec/2"]),
                         self.snapshot(source, ["engineering-spec/1", "engineering-spec/1"])]:
            with self.subTest(snapshot=snapshot), self.assertRaises(ModelError):
                self.adapter(source, snapshot)

    def test_unknown_required_schema_and_stripped_markers_never_hide_sources(self):
        with self.assertRaises(ModelError) as caught:
            load_base("requires engineering-spec/9\n", executable="never-executed")
        self.assertEqual(caught.exception.code, "CAPABILITY")
        self.assertEqual(scene_required_capabilities("# requires engineering-spec/9\n"), set())
        self.assertEqual(scene_required_capabilities("engineering grid payload\n"), {"engineering-spec/1"})


class EngineeringModelCompatibility(unittest.TestCase):
    def build(self):
        return build_package(deepcopy(CASE["definitions"]), deepcopy(CASE["request"]))

    def saved_main_package(self):
        # Unmodified build_package output from main 2004c6c; see fixture provenance.
        package = json.loads((ROOT / "tests/fixtures/model-package-main-a393a0f0.json").read_bytes())
        manifest = package["manifest"]
        self.assertEqual((manifest["axiom_revision"], manifest["axiom_sha256"]),
                         CLARIFIED_MAIN_VERSION)
        return package

    def test_released_main_package_reopens_and_rebuilds_geometry(self):
        package = self.saved_main_package()
        original = deepcopy(package)
        try:
            rebuilt = verify_package(package)
        except ModelError as exc:
            self.fail("released main package must reopen and rebuild: "
                      f"{exc.status}/{exc.code} ({exc.clause})")
        self.assertEqual(package, original, "opening must preserve the saved package")
        for key in ("definitions", "request", "derived"):
            self.assertEqual(rebuilt[key], original[key], key)
        self.assertEqual(rebuilt["manifest"]["geometry_sha256"],
                         original["manifest"]["geometry_sha256"])
        self.assertEqual(rebuilt["manifest"]["capabilities"],
                         original["manifest"]["capabilities"])
        self.assertEqual(rebuilt["manifest"]["axiom_revision"], modeling.AXIOM_REVISION)
        self.assertNotIn("identity-ledger/1", rebuilt["manifest"]["capabilities"])

    def test_released_k3_profile_package_reopens_and_rebuilds_geometry(self):
        # Unmodified build_package output from released main caf49852.
        package = json.loads((ROOT / "tests/fixtures/model-package-main-d1db88ae-profile.json").read_bytes())
        manifest = package["manifest"]
        self.assertEqual((manifest["axiom_revision"], manifest["axiom_sha256"]), K3_MAIN_VERSION)
        self.assertIn("section-profile/1", manifest["capabilities"])
        self.assertIn("requires section-profile/1", package["definitions"]["base_scene"])
        original = deepcopy(package)
        try:
            rebuilt = verify_package(package)
        except ModelError as exc:
            self.fail("released K3 profile package must reopen and rebuild: "
                      f"{exc.status}/{exc.code} ({exc.clause})")
        self.assertEqual(package, original, "opening must preserve the saved K3 package")
        for key in ("definitions", "request", "derived"):
            self.assertEqual(rebuilt[key], original[key], key)
        for key in ("geometry_sha256", "capabilities"):
            self.assertEqual(rebuilt["manifest"][key], original["manifest"][key], key)
        self.assertEqual(rebuilt["manifest"]["axiom_revision"], modeling.AXIOM_REVISION)
        self.assertEqual(rebuilt["manifest"]["axiom_sha256"], modeling.AXIOM_SHA256)
        self.assertNotIn("identity-ledger/1", rebuilt["manifest"]["capabilities"])
        for version in ((K3_MAIN_VERSION[0], modeling.AXIOM_SHA256),
                        (modeling.AXIOM_REVISION, K3_MAIN_VERSION[1])):
            altered = deepcopy(package)
            altered["manifest"]["axiom_revision"], altered["manifest"]["axiom_sha256"] = version
            with self.subTest(version=version), self.assertRaises(ModelError) as caught:
                verify_package(altered)
            self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def saved_pre_card_reference_package(self):
        # Frozen, unmodified build_package output from main 839063b9; see provenance.
        raw = (ROOT / "tests/fixtures/model-package-main-839063b9-profile.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "c83643807a10bf580998508ffff0dd45a99d594a97183242ea30bb56359e34aa")
        package = json.loads(raw)
        manifest = package["manifest"]
        self.assertEqual((manifest["axiom_revision"], manifest["axiom_sha256"]),
                         PRE_CARD_REFERENCE_MAIN_VERSION)
        self.assertIn("section-profile/1", manifest["capabilities"])
        self.assertIn("requires section-profile/1", package["definitions"]["base_scene"])
        return package

    def test_released_pre_card_reference_package_reopens_and_only_updates_axiom_version(self):
        package = self.saved_pre_card_reference_package()
        original = deepcopy(package)
        try:
            rebuilt = verify_package(package)
        except ModelError as exc:
            self.fail("released pre-card-reference package must reopen and rebuild: "
                      f"{exc.status}/{exc.code} ({exc.clause})")
        self.assertEqual(package, original, "opening must preserve the saved package")
        self.assertNotEqual(original["manifest"]["axiom_revision"], modeling.AXIOM_REVISION)
        self.assertNotEqual(original["manifest"]["axiom_sha256"], modeling.AXIOM_SHA256)
        expected = deepcopy(original)
        expected["manifest"]["axiom_revision"] = modeling.AXIOM_REVISION
        expected["manifest"]["axiom_sha256"] = modeling.AXIOM_SHA256
        self.assertEqual(rebuilt, expected,
                         "rebuild may change only axiom_revision and axiom_sha256")

    def test_pre_card_reference_package_rejects_unknown_and_mixed_axiom_versions(self):
        package = self.saved_pre_card_reference_package()
        revision, sha256 = PRE_CARD_REFERENCE_MAIN_VERSION
        for version in (("0" * 40, "0" * 64), ("0" * 40, sha256),
                        (revision, "0" * 64), (revision, modeling.AXIOM_SHA256),
                        (modeling.AXIOM_REVISION, sha256),
                        (revision, K3_MAIN_VERSION[1]), (K3_MAIN_VERSION[0], sha256)):
            altered = deepcopy(package)
            altered["manifest"]["axiom_revision"], altered["manifest"]["axiom_sha256"] = version
            with self.subTest(version=version), self.assertRaises(ModelError) as caught:
                verify_package(altered)
            self.assertEqual(caught.exception.code, "AXIOM_VERSION")
        self.assertEqual(package, self.saved_pre_card_reference_package())

    def pre_card_reference_versions(self):
        # Accepted minus current minus the post-adoption pairs (GEO-261 retired b3c79615,
        # which already contains D64/I74/R60); shared with the verifier itself.
        current = (modeling.AXIOM_REVISION, modeling.AXIOM_SHA256)
        return sorted(modeling._pre_card_reference_versions(current))

    def assert_card_requires_adopted_axioms(self, package, label):
        original = deepcopy(package)
        for version in self.pre_card_reference_versions():
            altered = deepcopy(package)
            altered['manifest']['axiom_revision'], altered['manifest']['axiom_sha256'] = version
            with self.subTest(version=version, path=label):
                with self.assertRaises(ModelError, msg=label) as caught:
                    verify_package(altered)
                self.assertEqual(caught.exception.code, 'AXIOM_VERSION', label)
                self.assertEqual(caught.exception.status, 'UNSUPPORTED', label)
                self.assertIn('grid-card-reference/1', caught.exception.message, label)
                self.assertEqual(altered['definitions'], original['definitions'],
                                 label + ': reject must not rewrite source')
        self.assertEqual(package, original)

    def test_pre_card_axioms_reject_manifest_card_capability(self):
        package = self.build()
        package['manifest']['capabilities'].append('grid-card-reference/1')
        self.assert_card_requires_adopted_axioms(package, 'CARD_AXIOM_MANIFEST')

    def test_pre_card_axioms_reject_scene_card_capability_before_rebuild(self):
        package = self.build()
        package['definitions']['base_scene'] += 'requires grid-card-reference/1\n'
        package['manifest']['source_sha256'] = digest(package['definitions'])
        self.assert_card_requires_adopted_axioms(package, 'CARD_AXIOM_SOURCE')

    def card_reference_package(self):
        definitions = deepcopy(CASE['definitions'])
        def encoded(value):
            return base64.b64encode(canonical_bytes(value)).decode('ascii')
        lines = ['requires parameters/1', 'parameters begin',
                 'parameters card ' + encoded({'id': 10, 'name': 'P', 'nextFieldId': 9})]
        for identifier, value in ((3, '12'), (8, '30')):
            lines.append('parameters field ' + encoded({
                'parameterId': 10, 'id': identifier, 'name': str(identifier), 'type': 0,
                'expression': {'op': 'literal', 'num': value, 'den': '1', 'unit': 'mm'},
            }))
        lines += ['parameters end', 'requires grid-card-reference/1',
                  'grid-system 4 name-hex 47 main-along none card-reference 10 3 8 u repeat -5 card v repeat 7 card']
        definitions['base_scene'] += '\n'.join(lines) + '\n'
        return build_package(definitions, deepcopy(CASE['request']))

    def test_pre_card_axioms_reject_card_syntax_with_stripped_declarations(self):
        package = self.card_reference_package()
        self.assertEqual(verify_package(package), package, 'CARD_AXIOM_SYNTAX current control')
        package['manifest']['capabilities'].remove('grid-card-reference/1')
        package['definitions']['base_scene'] = package['definitions']['base_scene'].replace(
            'requires grid-card-reference/1\n', '')
        package['manifest']['source_sha256'] = digest(package['definitions'])
        self.assert_card_requires_adopted_axioms(package, 'CARD_AXIOM_SYNTAX')

    def test_adopted_card_axioms_roundtrip_current_capability_and_sources(self):
        package = self.card_reference_package()
        self.assertIn('grid-card-reference/1', package['manifest']['capabilities'])
        self.assertIn('card-reference 10 3 8', package['definitions']['base_scene'])
        self.assertEqual((package['manifest']['axiom_revision'], package['manifest']['axiom_sha256']),
                         (modeling.AXIOM_REVISION, modeling.AXIOM_SHA256))
        self.assertEqual(verify_package(package), package, 'CARD_AXIOM_CURRENT')

    def card_claim_fixture(self):
        # Untouched a898ad6e producer output at b3c79615 (the D64 adoption, now
        # PRE_DECOUPLING); appending the card claim is a deliberate probe.
        package = json.loads((ROOT / 'tests/fixtures/domain-decoupling-main-a898ad6e/parameter.json').read_bytes())
        package['manifest']['capabilities'].append('grid-card-reference/1')
        return package

    def test_card_axiom_era_partition_matches_the_frozen_pre_adoption_allowlist(self):
        current = (modeling.AXIOM_REVISION, modeling.AXIOM_SHA256)
        accepted, pre = modeling._accepted_axiom_versions(current), modeling._pre_card_reference_versions(current)
        # a898ad6e pinned the D64 adoption itself, so its frozen noncurrent families are
        # exactly the versions older than D64/I74/R60 (an independent oracle).
        frozen = json.loads((ROOT / 'tests/fixtures/domain-decoupling-main-a898ad6e/historical-versions.json').read_bytes())
        self.assertEqual(frozenset(tuple(pair) for pairs in frozen.values() for pair in pairs), pre, 'CARD_AXIOM_ERA')
        # b3c79615 adopted D64/I74/R60; the #260 adoption retired e744f531, whose D64/I74/R60
        # text is byte-identical to the current revision's (CARD_CLAUSE_SHA256 below).
        self.assertEqual(frozenset(POST_D64_MAIN_VERSIONS), modeling.CARD_REFERENCE_AXIOM_VERSIONS,
                         'CARD_AXIOM_ERA: expected ' + repr(sorted(POST_D64_MAIN_VERSIONS)) +
                         ' but CARD_REFERENCE_AXIOM_VERSIONS is ' + repr(sorted(modeling.CARD_REFERENCE_AXIOM_VERSIONS)))
        self.assertEqual(accepted, pre | modeling.CARD_REFERENCE_AXIOM_VERSIONS | {current}, 'CARD_AXIOM_ERA')
        self.assertNotIn(NEVER_DECLARED_309_AB_VERSION, accepted,
                         'CARD_AXIOM_ERA: %s was never declared by a main executor (P-181)' % (NEVER_DECLARED_309_AB_VERSION,))
        self.assertFalse(pre & modeling.CARD_REFERENCE_AXIOM_VERSIONS, 'CARD_AXIOM_ERA')
        self.assertNotIn(current, pre, 'CARD_AXIOM_ERA')

    def test_card_claims_split_exactly_at_the_d64_adoption_before_rebuild(self):
        class Reached(Exception):
            pass
        current = (modeling.AXIOM_REVISION, modeling.AXIOM_SHA256)
        with mock.patch.object(modeling, 'build_package', side_effect=Reached):
            for version in sorted(modeling._pre_card_reference_versions(current)):
                package = self.card_claim_fixture()
                package['manifest']['axiom_revision'], package['manifest']['axiom_sha256'] = version
                with self.subTest(version=version):
                    try:
                        verify_package(package)
                    except ModelError as error:
                        self.assertEqual(('UNSUPPORTED', 'AXIOM_VERSION'), (error.status, error.code), 'CARD_AXIOM_ERA')
                        self.assertIn('grid-card-reference/1', error.message, 'CARD_AXIOM_ERA')
                    except Reached:
                        self.fail('CARD_AXIOM_ERA: pre-D64 card claim reached the rebuild')
                    else:
                        self.fail('CARD_AXIOM_ERA: pre-D64 card claim was accepted')
            # The frozen producer's own pair is the D64 adoption: its card claim is not refused.
            package = self.card_claim_fixture()
            try:
                verify_package(package)
            except Reached:
                pass
            except ModelError as error:
                self.fail('CARD_AXIOM_ERA: post-adoption card claim was refused: ' + json.dumps(error.as_dict()))
            else:
                self.fail('CARD_AXIOM_ERA: rebuild was not reached')

    def test_post_adoption_previous_revision_card_package_rebuilds(self):
        for version in POST_D64_MAIN_VERSIONS:
            package = self.card_reference_package()
            package['manifest']['axiom_revision'], package['manifest']['axiom_sha256'] = version
            supplied = deepcopy(package)
            with self.subTest(version=version):
                try:
                    rebuilt = verify_package(package)
                except ModelError as error:
                    self.fail('CARD_AXIOM_ERA: card package under %s was refused: %s' % (version, json.dumps(error.as_dict())))
                expected = deepcopy(supplied)
                expected['manifest']['axiom_revision'], expected['manifest']['axiom_sha256'] = modeling.AXIOM_REVISION, modeling.AXIOM_SHA256
                self.assertEqual(expected, rebuilt, 'CARD_AXIOM_ERA: %s already defines D64/I74/R60' % (version,))
                self.assertEqual(supplied, package, 'CARD_AXIOM_ERA: verification must not upgrade provenance in place')

    def test_card_packages_under_every_post_d64_pair_pass_the_version_gate(self):
        # Pure Python: stop at the rebuild. Each accepted pair that already carries
        # D64/I74/R60 -- including e744f531, which the #260 adoption retired -- must pass
        # the card gate; a refusal names the pair, so a dropped pair is identifiable.
        class Reached(Exception):
            pass
        with mock.patch.object(modeling, 'build_package', side_effect=Reached):
            for version in POST_D64_MAIN_VERSIONS:
                package = self.card_claim_fixture()
                package['manifest']['axiom_revision'], package['manifest']['axiom_sha256'] = version
                with self.subTest(version=version):
                    try:
                        verify_package(package)
                    except Reached:
                        continue
                    except ModelError as error:
                        self.fail('CARD_AXIOM_ERA: card claim under %s was refused as %s/%s: %s' % (
                            version, error.status, error.code, error.message))
                    self.fail('CARD_AXIOM_ERA: the rebuild was not reached under %s' % (version,))

    def test_the_never_declared_309_pair_is_refused_as_an_unknown_axiom_revision(self):
        # 0d9015bc was only ever the executor of the #309 commit, a second parent of the train's
        # merge commit; main never declared it (P-181), so it is not an accepted version at all --
        # neither for plain packages nor for card claims -- and the refusal is the generic one,
        # not the card gate's (which would mean the pair had been accepted as pre-D64).
        class Reached(Exception):
            pass
        current = (modeling.AXIOM_REVISION, modeling.AXIOM_SHA256)
        self.assertNotIn(NEVER_DECLARED_309_AB_VERSION, modeling._accepted_axiom_versions(current),
                         'AXIOM_309_UNDECLARED: %s must stay unlisted' % (NEVER_DECLARED_309_AB_VERSION,))
        plain = json.loads((ROOT / 'tests/fixtures/domain-decoupling-main-a898ad6e/parameter.json').read_bytes())
        for label, package in (('plain', plain), ('card claim', self.card_claim_fixture())):
            package['manifest']['axiom_revision'], package['manifest']['axiom_sha256'] = NEVER_DECLARED_309_AB_VERSION
            original = deepcopy(package)
            with self.subTest(package=label), mock.patch.object(modeling, 'build_package', side_effect=Reached):
                try:
                    verify_package(package)
                except Reached:
                    self.fail('AXIOM_309_UNDECLARED: %s package under %s reached the rebuild' % (label, NEVER_DECLARED_309_AB_VERSION))
                except ModelError as error:
                    self.assertEqual(('UNSUPPORTED', 'AXIOM_VERSION', 'I32'), (error.status, error.code, error.clause),
                                     'AXIOM_309_UNDECLARED: %s under %s' % (label, NEVER_DECLARED_309_AB_VERSION))
                    self.assertIn('does not implement the supplied axiom revision', error.message,
                                  'AXIOM_309_UNDECLARED: %s under %s' % (label, NEVER_DECLARED_309_AB_VERSION))
                else:
                    self.fail('AXIOM_309_UNDECLARED: %s package under %s was accepted' % (label, NEVER_DECLARED_309_AB_VERSION))
            self.assertEqual(package, original, 'a refusal must not rewrite the supplied package')

    def test_card_clause_text_is_pinned_for_every_pair_that_may_carry_card_references(self):
        ssot = (ROOT / '公理層.md').read_bytes().replace(b'\r\n', b'\n').decode('utf-8')
        current = modeling.AXIOM_REVISION
        self.assertIn(current, CARD_CLAUSE_SHA256,
                      'CARD_CLAUSE_PIN: current revision needs independently verified D64/I74/R60 hashes')
        self.assertEqual(CARD_CLAUSE_SHA256[current], card_clause_sha256(ssot),
                         'CARD_CLAUSE_TEXT: D64/I74/R60 changed in 公理層.md; the pairs in '
                         'CARD_REFERENCE_AXIOM_VERSIONS %s were verified against the old text -- '
                         're-verify them (git show <revision>:公理層.md) before updating the pin' %
                         (sorted(modeling.CARD_REFERENCE_AXIOM_VERSIONS),))
        listed = {revision for revision, _ in modeling.CARD_REFERENCE_AXIOM_VERSIONS} | {current}
        self.assertEqual(listed, set(CARD_CLAUSE_SHA256),
                         'CARD_CLAUSE_TEXT: every pair that may carry card references needs recorded clause hashes '
                         '(and only those): listed %s, recorded %s' % (sorted(listed), sorted(CARD_CLAUSE_SHA256)))
        proof_path = ROOT / 'geometry-core/card-reference/axiom_compatibility.py'
        self.assertTrue(proof_path.is_file(),
                        'CARD_COMPAT_PROOF: J8 A29/A43 require a closed, reproducible compatibility proof')
        spec = importlib.util.spec_from_file_location('card_axiom_compatibility', proof_path)
        proof_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(proof_module)
        delta = json.loads((ROOT / 'tests/fixtures/j8-approved-delta.json').read_bytes())
        proof = proof_module.prove_compatibility(ssot, delta)
        self.assertEqual(proof['change_ids'], ['A29', 'A43'], 'CARD_COMPAT_EXACT_APPROVALS')
        self.assertEqual(proof['affected_clauses'], ['R33', 'I38'], 'CARD_COMPAT_REAL_OWNERS')
        self.assertEqual(proof['current_hashes'], card_clause_sha256(ssot), 'CARD_COMPAT_CURRENT_BYTES')
        self.assertEqual(proof['formal_hashes'], {
            'D64': 'fa425a344f04245d5e5894f0d2fef8e8d1edbf903ef3794dbe5efd16b93098b1',
            'I74': '3f9095d5c5fc6071d43c57bf2bdd30b69e4cef36b776256da72f0c9282463fd9',
            'R60': '1b1a6848b73d39e02baa720388e36a2fd9bb8eb188a20821af3e3358c0b4cf10',
        }, 'CARD_COMPAT_FORMAL_CLAUSES_UNCHANGED')
        for revision, hashes in CARD_CLAUSE_SHA256.items():
            proved = proof['current_hashes'] if revision in POST_J8_CARD_REVISIONS else proof['legacy_hashes']
            self.assertEqual(proved, hashes,
                             'CARD_CLAUSE_TEXT: %s has no exact approved D64/I74/R60 compatibility proof' % revision)
        self.assertEqual(proof_module.prove_compatibility(ssot.replace('\n', '\r\n'), delta), proof,
                         'CARD_COMPAT_LINE_ENDINGS_ARE_NOT_SEMANTICS')

        changes = {row['label']: row for row in delta['blocks'] if row['label'] in {'A29', 'A43'}}
        # No deletion of an old pin, broad whitespace normalization, omitted
        # paragraph, duplicate approval, or arbitrary source edit can pass.
        bad_sources = {
            'missing-high-water': ssot.replace(changes['A43']['new'], changes['A43']['old']),
            'missing-release': ssot.replace(changes['A29']['new'], changes['A29']['old']),
            'duplicate-release': ssot.replace(changes['A29']['new'], changes['A29']['new'] + '\n' + changes['A29']['new']),
            'formal-contract': ssot.replace('兩欄必須屬於該卡且身分不同。', '兩欄可以屬於不同卡。'),
            'extra-space': ssot.replace(changes['A43']['new'], changes['A43']['new'] + ' '),
            'unreviewed-source': ssot + '\n未核可的新條文\n',
        }
        for label, changed in bad_sources.items():
            self.assertNotEqual(ssot, changed, 'CARD_COMPAT_NEGATIVE_FIXTURE: ' + label)
            with self.subTest(card_source=label), self.assertRaises(ValueError,
                    msg='CARD_COMPAT_REJECT_UNREVIEWED_SOURCE: ' + label):
                proof_module.prove_compatibility(changed, delta)
        for label in ('A29', 'A43'):
            for mutation in ('old', 'new', 'op', 'item', 'duplicate', 'missing'):
                changed = deepcopy(delta)
                row = next(value for value in changed['blocks'] if value['label'] == label)
                if mutation == 'duplicate':
                    changed['blocks'].append(deepcopy(row))
                elif mutation == 'missing':
                    changed['blocks'].remove(row)
                elif mutation == 'item':
                    row[mutation] = 1
                else:
                    row[mutation] += ' 未核可'
                with self.subTest(card_approval=(label, mutation)), self.assertRaises(ValueError,
                        msg='CARD_COMPAT_REJECT_UNREVIEWED_DELTA: ' + label + '/' + mutation):
                    proof_module.prove_compatibility(ssot, changed)

    def test_pre_card_axioms_ignore_card_words_in_source_comments(self):
        package = self.build()
        definitions = deepcopy(package['definitions'])
        definitions['base_scene'] += '# requires grid-card-reference/1 card-reference card\n'
        package = build_package(definitions, deepcopy(CASE['request']))
        self.assertNotIn('grid-card-reference/1', package['manifest']['capabilities'])
        for version in self.pre_card_reference_versions():
            altered = deepcopy(package)
            altered['manifest']['axiom_revision'], altered['manifest']['axiom_sha256'] = version
            with self.subTest(version=version):
                self.assertEqual(verify_package(altered)['derived'], package['derived'],
                                 'CARD_AXIOM_COMMENT: older sources without capability remain supported')

    def saved_pre_one_axis_stagger_packages(self):
        packages = {}
        for name, pinned in PRE_ONE_AXIS_STAGGER_FIXTURES.items():
            raw = (ROOT / "tests/fixtures" / name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), pinned,
                             f"{name}: pin the SHA-256 recorded by make_fixture.sh")
            package = json.loads(raw)
            manifest = package["manifest"]
            self.assertEqual((manifest["axiom_revision"], manifest["axiom_sha256"]),
                             PRE_ONE_AXIS_STAGGER_MAIN_VERSION)
            packages[name] = package
        profile = packages["model-package-main-e980cb0d-profile.json"]
        self.assertIn("section-profile/1", profile["manifest"]["capabilities"])
        self.assertIn(" stagger 400", packages["model-package-main-e980cb0d-stagger.json"]["definitions"]["base_scene"])
        return packages

    @unittest.skipUnless(PRE_ONE_AXIS_STAGGER_READY, "e980cb0d fixtures not committed yet (make_fixture.sh)")
    def test_released_pre_one_axis_stagger_packages_reopen_and_only_update_axiom_version(self):
        for name, package in self.saved_pre_one_axis_stagger_packages().items():
            with self.subTest(fixture=name):
                original = deepcopy(package)
                try:
                    rebuilt = verify_package(package)
                except ModelError as exc:
                    self.fail("released pre-one-axis-stagger package must reopen and rebuild: "
                              f"{exc.status}/{exc.code} ({exc.clause})")
                self.assertEqual(package, original, "opening must preserve the saved package")
                self.assertNotEqual(original["manifest"]["axiom_revision"], modeling.AXIOM_REVISION)
                self.assertNotEqual(original["manifest"]["axiom_sha256"], modeling.AXIOM_SHA256)
                expected = deepcopy(original)
                expected["manifest"]["axiom_revision"] = modeling.AXIOM_REVISION
                expected["manifest"]["axiom_sha256"] = modeling.AXIOM_SHA256
                self.assertEqual(rebuilt, expected, "rebuild may change only axiom_revision and axiom_sha256")

    @unittest.skipUnless(PRE_ONE_AXIS_STAGGER_READY, "e980cb0d fixtures not committed yet (make_fixture.sh)")
    def test_pre_one_axis_stagger_packages_reject_unknown_and_mixed_axiom_versions(self):
        packages = self.saved_pre_one_axis_stagger_packages()
        revision, sha256 = PRE_ONE_AXIS_STAGGER_MAIN_VERSION
        for name, package in packages.items():
            for version in (("0" * 40, "0" * 64), ("0" * 40, sha256),
                            (revision, "0" * 64), (revision, modeling.AXIOM_SHA256),
                            (modeling.AXIOM_REVISION, sha256),
                            (revision, PRE_CARD_REFERENCE_MAIN_VERSION[1]),
                            (PRE_CARD_REFERENCE_MAIN_VERSION[0], sha256)):
                altered = deepcopy(package)
                altered["manifest"]["axiom_revision"], altered["manifest"]["axiom_sha256"] = version
                with self.subTest(fixture=name, version=version), self.assertRaises(ModelError) as caught:
                    verify_package(altered)
                self.assertEqual(caught.exception.code, "AXIOM_VERSION")
        self.assertEqual(packages, self.saved_pre_one_axis_stagger_packages())

    def test_released_main_package_rejects_rehashed_false_geometry(self):
        package = self.saved_main_package()
        package["derived"]["objects"][0]["vertices_mm"][0][0] += 1
        package["manifest"]["geometry_sha256"] = digest(package["derived"])
        with self.assertRaises(ModelError) as caught:
            verify_package(package)
        self.assertEqual(caught.exception.code, "SNAPSHOT_MISMATCH")

    def test_released_main_package_does_not_gain_identity_capability(self):
        package = self.saved_main_package()
        package["definitions"]["base_scene"] += "requires identity-ledger/1\n"
        package["manifest"]["source_sha256"] = digest(package["definitions"])
        with self.assertRaises(ModelError) as caught:
            verify_package(package)
        self.assertEqual(caught.exception.code, "CAPABILITY")

    def test_released_main_revision_requires_its_exact_hash_pair(self):
        for version in ((CLARIFIED_MAIN_VERSION[0], modeling.AXIOM_SHA256),
                        (modeling.AXIOM_REVISION, CLARIFIED_MAIN_VERSION[1])):
            package = self.saved_main_package()
            package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
            with self.subTest(version=version), self.assertRaises(ModelError) as caught:
                verify_package(package)
            self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def test_legacy_definitions_do_not_gain_engineering_capability(self):
        package = self.build()
        self.assertNotIn("engineering-spec/1", package["manifest"]["capabilities"])
        self.assertEqual(verify_package(package)["derived"], package["derived"])

    def test_exact_known_legacy_revision_rebuilds_without_mutating_saved_package(self):
        package = self.build()
        package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = LEGACY_VERSION
        original = deepcopy(package)
        rebuilt = verify_package(package)
        self.assertEqual(package, original)
        for key in ("definitions", "request", "derived"):
            self.assertEqual(rebuilt[key], package[key])
        self.assertIn(LEGACY_VERSION, modeling.LEGACY_AXIOM_VERSIONS)

    def test_exact_pre_generation_revision_still_rebuilds_existing_package(self):
        package=self.build();package['manifest']['axiom_revision'],package['manifest']['axiom_sha256']=next(iter(modeling.PRE_GENERATION_AXIOM_VERSIONS))
        self.assertEqual(package['derived'],verify_package(package)['derived'])

    def test_generation_sources_are_gated_before_unsupported_model_adapter_runs(self):
        for scene in ['requires assembly-timber-generation/1\n','owned 1 1 timber 1 27 33 role primary\n']:
            self.assertIn('assembly-timber-generation/1',scene_required_capabilities(scene))
            with self.assertRaises(ModelError) as caught:load_base(scene,executable='must-not-execute')
            self.assertEqual('CAPABILITY',caught.exception.code)

    def test_unknown_revision_or_mixed_revision_hash_pair_is_rejected(self):
        for version in [("0" * 40, LEGACY_VERSION[1]), (LEGACY_VERSION[0], "0" * 64),
                        ("0" * 40, "0" * 64), (LEGACY_VERSION[0], modeling.AXIOM_SHA256),
                        (modeling.AXIOM_REVISION, LEGACY_VERSION[1]),
                        (ENGINEERING_VERSION[0], modeling.AXIOM_SHA256),
                        (modeling.AXIOM_REVISION, ENGINEERING_VERSION[1]),
                        (ENGINEERING_VERSION[0], LEGACY_VERSION[1])]:
            package = self.build()
            package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
            with self.subTest(version=version), self.assertRaises(ModelError) as caught:
                verify_package(package)
            self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def test_exact_previous_engineering_package_retains_real_material_sources(self):
        material = {"id": "panel-a", "version": 1, "kind": "panel", "name": "面材",
                    "width": 915, "length": 1830, "thickness": "6.50", "notes": None}
        record = {"value": material, "fingerprint": digest(material)}
        definitions = deepcopy(CASE["definitions"])
        definitions["base_scene"] += "requires engineering-spec/1\nengineering material " + base64.b64encode(canonical_bytes(record)).decode() + "\n"
        package = build_package(definitions, deepcopy(CASE["request"]))
        package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = ENGINEERING_VERSION
        original = deepcopy(package)
        rebuilt = verify_package(package)
        self.assertEqual(package, original)
        self.assertIn(ENGINEERING_VERSION, modeling.ENGINEERING_AXIOM_VERSIONS)
        self.assertNotIn(ENGINEERING_VERSION, modeling.LEGACY_AXIOM_VERSIONS)
        self.assertIn("engineering-spec/1", rebuilt["manifest"]["capabilities"])
        for key in ("definitions", "request", "derived"):
            self.assertEqual(rebuilt[key], original[key])
        package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = LEGACY_VERSION
        with self.assertRaises(ModelError) as caught:
            verify_package(package)
        self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def test_finite_grid_sources_roundtrip_but_reject_pre_grid_axioms(self):
        definitions = deepcopy(CASE["definitions"])
        definitions["base_scene"] += ("grid-system 0 name-hex e585b1e794a8 main-along none u series 100 100 3 v none\n"
                                      "grid 0 on 1 from-system 0 origin 0 0\n")
        package = build_package(definitions, deepcopy(CASE["request"]))
        rebuilt = verify_package(package)
        self.assertEqual(rebuilt["definitions"], package["definitions"])
        self.assertEqual(rebuilt["derived"], package["derived"])
        self.assertIn("grid-system 0 name-hex", rebuilt["definitions"]["base_scene"])
        self.assertIn("grid 0 on 1 from-system 0 origin 0 0", rebuilt["definitions"]["base_scene"])
        previous = deepcopy(package)
        previous["manifest"]["axiom_revision"], previous["manifest"]["axiom_sha256"] = FINITE_GRID_VERSION
        original = deepcopy(previous)
        old_rebuilt = verify_package(previous)
        self.assertEqual(previous, original, "verification cannot silently upgrade a saved finite package")
        self.assertEqual(old_rebuilt["definitions"], original["definitions"])
        self.assertEqual(old_rebuilt["derived"], original["derived"])
        self.assertIn("u series 100 100 3", old_rebuilt["definitions"]["base_scene"])
        for version in (LEGACY_VERSION, ENGINEERING_VERSION):
            old = deepcopy(package)
            old["manifest"]["axiom_revision"], old["manifest"]["axiom_sha256"] = version
            with self.subTest(version=version), self.assertRaises(ModelError) as caught:
                verify_package(old)
            self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def test_old_revision_gate_cannot_hide_new_syntax_by_removing_definition(self):
        package = self.build()
        for version in (LEGACY_VERSION, ENGINEERING_VERSION):
            for source in ("grid 0 on 1 from-system 0 origin 0 0\n",
                           "\ufeffgrid-system 0 name-hex 61 main-along none u 0 v none\n",
                           "canvas-pos grid-system 0 0 0\n"):
                bad = deepcopy(package)
                bad["manifest"]["axiom_revision"], bad["manifest"]["axiom_sha256"] = version
                bad["definitions"]["base_scene"] = source + bad["definitions"]["base_scene"]
                bad["manifest"]["source_sha256"] = digest(bad["definitions"])
                with self.subTest(version=version, source=source), self.assertRaises(ModelError) as caught:
                    verify_package(bad)
                self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def test_known_finite_revision_cannot_claim_any_infinite_or_vertex_key_syntax(self):
        package = self.build()
        syntaxes = [
            "grid-system 0 name-hex 61 main-along none u repeat 0 600 v repeat 0 400\n",
            "grid-system 0 name-hex 61 main-along none u repeat-panel 600 gap 3 from 0 v none\n",
            "grid-binding 0 on-boundary 1 from-system 0 vertex-key 1 cell -2 1 anchor 0 1 0 1\n",
            "boundary-keyed 1 geometry-hash " + "0" * 64 + " outline 1:0,0 2:100,0 3:100,100 4:0,100\n",
            "boundary-vertex-keys 1 outer 1 2 3 4 next-key 5\n",
            "grid 0 on 1 from-binding 0\n",
            "subgrid 1 parent 0 lattice-cell -2 1 divisions u 2 v 2\n",
            "canvas-pos grid-binding 0 10 20\n",
        ]
        for source in syntaxes:
            bad = deepcopy(package)
            bad["manifest"]["axiom_revision"], bad["manifest"]["axiom_sha256"] = FINITE_GRID_VERSION
            bad["definitions"]["base_scene"] = source + bad["definitions"]["base_scene"]
            bad["manifest"]["source_sha256"] = digest(bad["definitions"])
            with self.subTest(source=source), self.assertRaises(ModelError) as caught:
                verify_package(bad)
            self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def test_current_infinite_binding_package_keeps_signed_indices_and_vertex_keys(self):
        definitions = deepcopy(CASE["definitions"])
        definitions["base_scene"] += (
            "boundary-vertex-keys 1 outer 1 2 3 4 hole 5 6 7 8 next-key 9\n"
            "grid-system 0 name-hex e784a1e99990 main-along none u repeat 0 600 v repeat 0 400\n"
            "grid-binding 0 on-boundary 1 from-system 0 vertex-key 1 cell -2 1 anchor 1 2 1 2\n"
            "grid 0 on 1 from-binding 0\n"
        )
        package = build_package(definitions, deepcopy(CASE["request"]))
        original = deepcopy(package)
        rebuilt = verify_package(package)
        self.assertEqual(original, package)
        self.assertEqual(rebuilt["definitions"], original["definitions"])
        self.assertEqual(rebuilt["derived"], original["derived"])
        scene = rebuilt["definitions"]["base_scene"]
        for text in ("next-key 9", "vertex-key 1 cell -2 1 anchor 1 2 1 2", "grid 0 on 1 from-binding 0"):
            self.assertIn(text, scene)

    def test_rehashed_legacy_snapshot_corruption_still_rebuilds_and_rejects(self):
        package = self.build()
        package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = LEGACY_VERSION
        package["derived"]["objects"][0]["vertices_mm"][0][0] += 1
        package["manifest"]["geometry_sha256"] = digest(package["derived"])
        with self.assertRaises(ModelError) as caught:
            verify_package(package)
        self.assertEqual(caught.exception.code, "SNAPSHOT_MISMATCH")

    def test_engineering_sources_cannot_claim_the_known_legacy_axioms(self):
        package = self.build()
        package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = LEGACY_VERSION
        # Simulate a future additive current version while keeping this test valid
        # during the synchronized SSOT transition. The old source cannot opt in.
        with mock.patch.object(modeling, "AXIOM_REVISION", "1" * 40), mock.patch.object(modeling, "_axiom_hash", return_value="2" * 64):
            for change in ("source", "capability"):
                bad = deepcopy(package)
                if change == "source":
                    bad["definitions"]["base_scene"] = "requires engineering-spec/1\n" + bad["definitions"]["base_scene"]
                    bad["manifest"]["source_sha256"] = digest(bad["definitions"])
                else:
                    bad["manifest"]["capabilities"].append("engineering-spec/1")
                with self.subTest(change=change), self.assertRaises(ModelError) as caught:
                    verify_package(bad)
                self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def test_base_required_capability_reaches_manifest_and_cannot_be_removed(self):
        from tests.test_geometry_source_runtime import decode, envelope
        base = load_base(CASE["definitions"]["base_scene"])
        base["base_scene"] = "requires engineering-spec/1\n" + base["base_scene"]
        base["required_capabilities"] = ["engineering-spec/1"]
        definitions = deepcopy(CASE["definitions"])
        definitions["base_scene"] = base["base_scene"]
        # Only adapter transport is substituted here; actual engineering source
        # evaluation is covered by native core fixtures, not this boundary test.
        with mock.patch("modeling.base.load_candidate", return_value=decode(envelope(base))):
            package = build_package(definitions, CASE["request"])
            self.assertIn("engineering-spec/1", package["manifest"]["capabilities"])
            self.assertEqual(package["definitions"]["base_scene"], base["base_scene"])
            with self.assertRaises(ModelError) as caught:
                build_package(definitions, CASE["request"], capabilities=[c for c in modeling.CAPABILITIES if c != "engineering-spec/1"])
            self.assertEqual(caught.exception.code, "CAPABILITY")


class BoundaryPairAdoptionCompatibility(unittest.TestCase):
    """Real previous-main artifacts; no fabricated provenance or optional skips."""
    FIXTURES = {
        "profile": (35777, "fdb8bac718acb0534ec37fa30b4c86ec8a0336d430f9984bb9993ce65a0e84fb"),
        "stagger": (3962, "aea91c046bee429c4b04fef724c3f27754949059bc1ef58c2f74f73a25fabf66"),
        "card": (14935, "98a0b5b927ff56afe06d722ffd932ca193db9f81b1c24b8dce1d627f4e370952"),
    }

    def saved(self):
        packages = {}
        for name, (size, pinned) in self.FIXTURES.items():
            raw = (ROOT / "tests/fixtures/r17-main-343a8abe" / (name + ".json")).read_bytes()
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, pinned),
                             "R17_REAL_PRODUCER_BYTES: " + name)
            package = json.loads(raw)
            self.assertEqual((package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"]),
                             PRE_BOUNDARY_PAIR_MAIN_VERSION, "R17_REAL_PRODUCER_PAIR: " + name)
            packages[name] = package
        self.assertIn("section-profile/1", packages["profile"]["manifest"]["capabilities"])
        self.assertIn(" stagger 400", packages["stagger"]["definitions"]["base_scene"])
        self.assertIn("card-reference 10 3 8", packages["card"]["definitions"]["base_scene"])
        self.assertIn("parameters/1", packages["card"]["manifest"]["capabilities"])
        return packages

    def test_r17_adopted_source_pair_and_executor_scope_are_exact(self):
        self.assertEqual((modeling.AXIOM_REVISION, modeling.AXIOM_SHA256),
                         I8B_ADOPTION_VERSION, "I8B_APPROVED_SOURCE_PAIR")
        self.assertEqual(modeling._axiom_hash(), I8B_ADOPTION_VERSION[1])
        self.assertEqual(getattr(modeling, "PRE_I8B_AXIOM_VERSIONS", frozenset()),
                         frozenset({J8_ADOPTION_VERSION}), "J8_RELEASED_SOURCE_PAIR")
        self.assertEqual(getattr(modeling, "PRE_J8_AXIOM_VERSIONS", frozenset()),
                         frozenset({R09B_ADOPTION_VERSION}), "R09B_APPROVED_SOURCE_PAIR")
        self.assertEqual(getattr(modeling, "PRE_SOURCE_REASSOCIATION_AXIOM_VERSIONS", frozenset()),
                         frozenset({R13_ADOPTION_VERSION}), "R13_APPROVED_SOURCE_PAIR")
        self.assertEqual(getattr(modeling, "PRE_RECONSTRUCTION_AXIOM_VERSIONS", frozenset()),
                         frozenset({R03_ADOPTION_VERSION}), "R03_APPROVED_SOURCE_PAIR")
        self.assertEqual(getattr(modeling, "PRE_FLAT_TIMBER_AXIOM_VERSIONS", frozenset()),
                         frozenset({R14_ON_R17_ADOPTION_VERSION}), "R14_R17_APPROVED_SOURCE_PAIR")
        self.assertEqual(modeling.PRE_R14_AXIOM_VERSIONS,
                         frozenset({PRE_R14_MAIN_VERSION, BOUNDARY_PAIR_ADOPTION_VERSION}),
                         "R17_RELEASED_PRODUCER_MUST_SURVIVE_R14")
        self.assertNotIn("1a211e5b2cfabb62de9c68e351459113ff75e719",
                         {revision for revision, _ in modeling._accepted_axiom_versions(R14_ON_R17_ADOPTION_VERSION)},
                         "R14_ONLY_CANDIDATE_WAS_NEVER_RELEASED_ON_MAIN")
        self.assertEqual(getattr(modeling, "PRE_BOUNDARY_PAIR_AXIOM_VERSIONS", frozenset()),
                         frozenset({PRE_BOUNDARY_PAIR_MAIN_VERSION}), "R17_RELEASED_PAIR_ONLY")
        self.assertEqual(modeling.CAPABILITIES,
                         ("extrusion/1", "shell/1", "composite-space/1", "solid-composition/1", "model-export/1",
                          "engineering-spec/1", "parameters/1", "section-profile/1", "grid-card-reference/1"),
                         "R17_L1_MUST_NOT_ADVERTISE_NEW_PRODUCT_CAPABILITIES")
        self.assertEqual((modeling.SCHEMA, modeling.PROFILE, modeling.GENERATOR),
                         ("geometry-model-package/1", "orthogonal-model/1",
                          {"name": "geometry-axiom-reference", "version": "1.4.0"}))

    R03_PREVIOUS_FIXTURES = {'profile': (96374, 'fb98aae35fd202bb35fe4e5cea13b2293a73e3dcfe6db44e5effdd01e0aeae80'), 'stagger': (8826, 'b5009a1566eaa7a682c3a0d0bcb69def385a1e4cdbcb8c3fd418405184ac02c4'), 'card': (37934, '423bbaf561cea10a1cd8f393f6e9369efcb0a75ec985e299262ec21d90593938')}

    def check_r03_previous_main_packages(self):
        """Use frozen outputs from the real previous main executor, not restamping."""
        for name, (size, pin) in self.R03_PREVIOUS_FIXTURES.items():
            with self.subTest(r03_previous=name):
                raw = (ROOT / "tests/fixtures/r03-main-f3ee80cf" / (name + ".json")).read_bytes()
                self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, pin), "R03_REAL_PRODUCER_BYTES")
                package = json.loads(raw)
                self.assertEqual((package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"]),
                                 R14_ON_R17_ADOPTION_VERSION, "R03_REAL_PRODUCER_PAIR")
                before = deepcopy(package)
                rebuilt = verify_package(package)
                expected = deepcopy(package)
                expected["manifest"]["axiom_revision"], expected["manifest"]["axiom_sha256"] = I8B_ADOPTION_VERSION
                self.assertEqual(rebuilt, expected, "R03_REOPEN_PRESERVES_FULL_PACKAGE")
                self.assertEqual(package, before, "R03_REOPEN_READONLY")

    def check_r03_cross_pairs_and_unsupported_capabilities(self):
        class ReachedRebuild(Exception):
            pass
        previous, current = R14_ON_R17_ADOPTION_VERSION, R03_ADOPTION_VERSION
        for version in ((previous[0], current[1]), (current[0], previous[1]), ("0" * 40, current[1])):
            package = deepcopy(self.saved()["card"])
            package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
            with self.subTest(r03_cross_pair=version), mock.patch.object(modeling, "build_package", side_effect=ReachedRebuild):
                with self.assertRaises(ModelError, msg="R03_CROSS_PAIR_REJECTED") as caught:
                    verify_package(package)
                self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                 ("UNSUPPORTED", "AXIOM_VERSION", "I32"), "R03_CROSS_PAIR_REJECTED")
                self.assertIn("does not implement the supplied axiom revision", caught.exception.message)
        for version in (previous, current):
            for capability in ("framing-template-recipes/1", "panel-fill-seam-overrides/1"):
                package = deepcopy(self.saved()["card"])
                package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
                package["definitions"]["base_scene"] += "requires " + capability + "\n"
                package["manifest"]["source_sha256"] = digest(package["definitions"])
                with self.subTest(r03_unsupported=(version, capability)):
                    with self.assertRaises(ModelError, msg="R03_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY") as caught:
                        verify_package(package)
                    self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                     ("UNSUPPORTED", "CAPABILITY", "I32"), "R03_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY")

    R13_PREVIOUS_FIXTURES = {'profile': (96374, '5db918f51d0dd5cf628a00c9b53971fe885db4c2e3e3ac63b2b5b037a3875246'), 'stagger': (8826, 'f986e1113c2b27586ea5bdcfecb516ea4730729a5911c021c3dd64473b8efa0e'), 'card': (37934, 'f270d4148ea193082e03d0f97cdb4a82c5419ef6197c5ec3f6209f366236c261')}

    def check_r13_previous_main_packages(self):
        """Frozen outputs of the real R03 main executor (3ef07683); see provenance.json."""
        for name, (size, pin) in self.R13_PREVIOUS_FIXTURES.items():
            with self.subTest(r13_previous=name):
                raw = (ROOT / "tests/fixtures/r13-main-3ef07683" / (name + ".json")).read_bytes()
                self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, pin), "R13_REAL_PRODUCER_BYTES")
                package = json.loads(raw)
                self.assertEqual((package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"]),
                                 R03_ADOPTION_VERSION, "R13_REAL_PRODUCER_PAIR")
                before = deepcopy(package)
                rebuilt = verify_package(package)
                expected = deepcopy(package)
                expected["manifest"]["axiom_revision"], expected["manifest"]["axiom_sha256"] = I8B_ADOPTION_VERSION
                self.assertEqual(rebuilt, expected, "R13_REOPEN_PRESERVES_FULL_PACKAGE")
                self.assertEqual(package, before, "R13_REOPEN_READONLY")

    def check_r13_cross_pairs_and_unsupported_capabilities(self):
        class ReachedRebuild(Exception):
            pass
        previous, current = R03_ADOPTION_VERSION, R13_ADOPTION_VERSION
        for version in ((previous[0], current[1]), (current[0], previous[1]), ("0" * 40, current[1])):
            package = deepcopy(self.saved()["card"])
            package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
            with self.subTest(r13_cross_pair=version), mock.patch.object(modeling, "build_package", side_effect=ReachedRebuild):
                with self.assertRaises(ModelError, msg="R13_CROSS_PAIR_REJECTED") as caught:
                    verify_package(package)
                self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                 ("UNSUPPORTED", "AXIOM_VERSION", "I32"), "R13_CROSS_PAIR_REJECTED")
                self.assertIn("does not implement the supplied axiom revision", caught.exception.message)
        # I63c names reconstruction-data/1; adopting the text does not implement it.
        for version in (previous, current):
            for capability in ("reconstruction-data/1", "framing-template-recipes/1", "panel-fill-seam-overrides/1"):
                package = deepcopy(self.saved()["card"])
                package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
                package["definitions"]["base_scene"] += "requires " + capability + "\n"
                package["manifest"]["source_sha256"] = digest(package["definitions"])
                with self.subTest(r13_unsupported=(version, capability)):
                    with self.assertRaises(ModelError, msg="R13_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY") as caught:
                        verify_package(package)
                    self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                     ("UNSUPPORTED", "CAPABILITY", "I32"), "R13_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY")

    I8B_PREVIOUS_FIXTURES = {'profile': (96374, 'd03e279b2e7cfc095ba39fd75af9ca90999ddcd9c8e9af38339f8b9cd6612852'), 'stagger': (8826, '07868936412074dab0e7f7948a23942e2f4195880fef7d82ca9051ce03493574'), 'card': (37934, '4410f70cb436e338383f7a008eb5f2e2ac757e6ec5411b1777558310003dc268')}

    def check_i8b_previous_main_packages(self):
        """Frozen outputs of the real J8 main executor (8e2af989); see provenance.json."""
        for name, (size, pin) in self.I8B_PREVIOUS_FIXTURES.items():
            with self.subTest(i8b_previous=name):
                raw = (ROOT / "tests/fixtures/i8b-main-8e2af989" / (name + ".json")).read_bytes()
                self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, pin), "I8B_REAL_PRODUCER_BYTES")
                package = json.loads(raw)
                self.assertEqual((package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"]),
                                 J8_ADOPTION_VERSION, "I8B_REAL_PRODUCER_PAIR")
                before = deepcopy(package)
                rebuilt = verify_package(package)
                expected = deepcopy(package)
                expected["manifest"]["axiom_revision"], expected["manifest"]["axiom_sha256"] = I8B_ADOPTION_VERSION
                self.assertEqual(rebuilt, expected, "I8B_REOPEN_PRESERVES_FULL_PACKAGE")
                self.assertEqual(package, before, "I8B_REOPEN_READONLY")

    def check_i8b_cross_pairs_and_unsupported_capabilities(self):
        class ReachedRebuild(Exception):
            pass
        previous, current = J8_ADOPTION_VERSION, I8B_ADOPTION_VERSION
        for version in ((previous[0], current[1]), (current[0], previous[1]), ("0" * 40, current[1])):
            package = deepcopy(self.saved()["card"])
            package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
            with self.subTest(i8b_cross_pair=version), mock.patch.object(modeling, "build_package", side_effect=ReachedRebuild):
                with self.assertRaises(ModelError, msg="I8B_CROSS_PAIR_REJECTED") as caught:
                    verify_package(package)
                self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                 ("UNSUPPORTED", "AXIOM_VERSION", "I32"), "I8B_CROSS_PAIR_REJECTED")
                self.assertIn("does not implement the supplied axiom revision", caught.exception.message)
        # I8b is a host scheduling clause; it adopts no package capability.
        for version in (previous, current):
            for capability in ("cutting-plan/2", "timber-takeoff-sets/1"):
                package = deepcopy(self.saved()["card"])
                package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
                package["definitions"]["base_scene"] += "requires " + capability + "\n"
                package["manifest"]["source_sha256"] = digest(package["definitions"])
                with self.subTest(i8b_unsupported=(version, capability)):
                    with self.assertRaises(ModelError, msg="I8B_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY") as caught:
                        verify_package(package)
                    self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                     ("UNSUPPORTED", "CAPABILITY", "I32"), "I8B_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY")

    J8_PREVIOUS_FIXTURES = {'profile': (96374, 'ff45733a9f8769319d139044853535cbebf5384deef9dad333bf3ebb6de427ce'), 'stagger': (8826, '5fa9236a31a865eafea8fdc0e0328f08bf05c0bf37d69fb4362e9bfb964ed9f3'), 'card': (37934, '2034cbdf609cb44475ff02d5da97025317776723b67243262058bad3ea139e8e')}

    def check_j8_previous_main_packages(self):
        """Frozen outputs of the real R09b main executor (43d7e01f); see provenance.json."""
        for name, (size, pin) in self.J8_PREVIOUS_FIXTURES.items():
            with self.subTest(j8_previous=name):
                raw = (ROOT / "tests/fixtures/j8-main-43d7e01f" / (name + ".json")).read_bytes()
                self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, pin), "J8_REAL_PRODUCER_BYTES")
                package = json.loads(raw)
                self.assertEqual((package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"]),
                                 R09B_ADOPTION_VERSION, "J8_REAL_PRODUCER_PAIR")
                before = deepcopy(package)
                rebuilt = verify_package(package)
                expected = deepcopy(package)
                expected["manifest"]["axiom_revision"], expected["manifest"]["axiom_sha256"] = I8B_ADOPTION_VERSION
                self.assertEqual(rebuilt, expected, "J8_REOPEN_PRESERVES_FULL_PACKAGE")
                self.assertEqual(package, before, "J8_REOPEN_READONLY")

    def check_j8_cross_pairs_and_unsupported_capabilities(self):
        class ReachedRebuild(Exception):
            pass
        previous, current = R09B_ADOPTION_VERSION, J8_ADOPTION_VERSION
        for version in ((previous[0], current[1]), (current[0], previous[1]), ("0" * 40, current[1])):
            package = deepcopy(self.saved()["card"])
            package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
            with self.subTest(j8_cross_pair=version), mock.patch.object(modeling, "build_package", side_effect=ReachedRebuild):
                with self.assertRaises(ModelError, msg="J8_CROSS_PAIR_REJECTED") as caught:
                    verify_package(package)
                self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                 ("UNSUPPORTED", "AXIOM_VERSION", "I32"), "J8_CROSS_PAIR_REJECTED")
                self.assertIn("does not implement the supplied axiom revision", caught.exception.message)
        # I62 names cutting-plan/2 and timber-takeoff-sets/1; adopting the text does not implement them.
        for version in (previous, current):
            for capability in ("cutting-plan/2", "timber-takeoff-sets/1"):
                package = deepcopy(self.saved()["card"])
                package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
                package["definitions"]["base_scene"] += "requires " + capability + "\n"
                package["manifest"]["source_sha256"] = digest(package["definitions"])
                with self.subTest(j8_unsupported=(version, capability)):
                    with self.assertRaises(ModelError, msg="J8_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY") as caught:
                        verify_package(package)
                    self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                     ("UNSUPPORTED", "CAPABILITY", "I32"), "J8_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY")

    R09B_PREVIOUS_FIXTURES = {'profile': (96374, 'd1ab44676b3d5abdec86d92db29ead0e252baecd0495f9737a5ca9da6fb12a06'), 'stagger': (8826, '5aab8d78cd1ec32ea52bf3bf9689abd30d15780389ae86b44c6de802caa9650c'), 'card': (37934, '57e0e8c1d64b141eed50d4318db550d4a44cfcb756d5fd0660d51cea984cd17a')}

    def check_r09b_previous_main_packages(self):
        """Frozen outputs of the real R13 main executor (883e6868); see provenance.json."""
        for name, (size, pin) in self.R09B_PREVIOUS_FIXTURES.items():
            with self.subTest(r09b_previous=name):
                raw = (ROOT / "tests/fixtures/r09b-main-883e6868" / (name + ".json")).read_bytes()
                self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, pin), "R09B_REAL_PRODUCER_BYTES")
                package = json.loads(raw)
                self.assertEqual((package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"]),
                                 R13_ADOPTION_VERSION, "R09B_REAL_PRODUCER_PAIR")
                before = deepcopy(package)
                rebuilt = verify_package(package)
                expected = deepcopy(package)
                expected["manifest"]["axiom_revision"], expected["manifest"]["axiom_sha256"] = I8B_ADOPTION_VERSION
                self.assertEqual(rebuilt, expected, "R09B_REOPEN_PRESERVES_FULL_PACKAGE")
                self.assertEqual(package, before, "R09B_REOPEN_READONLY")

    def check_r09b_cross_pairs_and_unsupported_capabilities(self):
        class ReachedRebuild(Exception):
            pass
        previous, current = R13_ADOPTION_VERSION, R09B_ADOPTION_VERSION
        for version in ((previous[0], current[1]), (current[0], previous[1]), ("0" * 40, current[1])):
            package = deepcopy(self.saved()["card"])
            package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
            with self.subTest(r09b_cross_pair=version), mock.patch.object(modeling, "build_package", side_effect=ReachedRebuild):
                with self.assertRaises(ModelError, msg="R09B_CROSS_PAIR_REJECTED") as caught:
                    verify_package(package)
                self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                 ("UNSUPPORTED", "AXIOM_VERSION", "I32"), "R09B_CROSS_PAIR_REJECTED")
                self.assertIn("does not implement the supplied axiom revision", caught.exception.message)
        # I72 names source-reassociation/1 and model-carrier-edit/1; adopting the text does not implement them.
        for version in (previous, current):
            for capability in ("source-reassociation/1", "model-carrier-edit/1", "reconstruction-data/1"):
                package = deepcopy(self.saved()["card"])
                package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
                package["definitions"]["base_scene"] += "requires " + capability + "\n"
                package["manifest"]["source_sha256"] = digest(package["definitions"])
                with self.subTest(r09b_unsupported=(version, capability)):
                    with self.assertRaises(ModelError, msg="R09B_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY") as caught:
                        verify_package(package)
                    self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                     ("UNSUPPORTED", "CAPABILITY", "I32"), "R09B_TEXT_ADOPTION_IS_NOT_PRODUCT_CAPABILITY")

    def test_r17_previous_main_packages_reopen_without_losing_any_source_or_geometry(self):
        self.check_i8b_previous_main_packages()
        self.check_j8_previous_main_packages()
        self.check_r09b_previous_main_packages()
        self.check_r13_previous_main_packages()
        self.check_r03_previous_main_packages()
        for name, package in self.saved().items():
            with self.subTest(fixture=name):
                original = deepcopy(package)
                try:
                    rebuilt = verify_package(package)
                except ModelError as error:
                    self.fail("R17_RELEASED_PACKAGE_REOPEN: " + name + ": " + str(error.as_dict()))
                expected = deepcopy(original)
                expected["manifest"]["axiom_revision"], expected["manifest"]["axiom_sha256"] = I8B_ADOPTION_VERSION
                self.assertEqual(rebuilt, expected, "R17_ONLY_TWO_VERSION_FIELDS_MAY_CHANGE: " + name)
                self.assertEqual(package, original, "R17_REOPEN_MUST_NOT_REWRITE_PRODUCER_INPUT: " + name)

    def test_r17_unknown_and_cross_paired_versions_are_rejected_before_rebuild(self):
        self.check_i8b_cross_pairs_and_unsupported_capabilities()
        self.check_j8_cross_pairs_and_unsupported_capabilities()
        self.check_r09b_cross_pairs_and_unsupported_capabilities()
        self.check_r13_cross_pairs_and_unsupported_capabilities()
        self.check_r03_cross_pairs_and_unsupported_capabilities()
        class ReachedRebuild(Exception):
            pass
        revision, sha256 = PRE_BOUNDARY_PAIR_MAIN_VERSION
        current_revision, current_sha = R14_ON_R17_ADOPTION_VERSION
        versions = (("0" * 40, "0" * 64), ("0" * 40, sha256), (revision, "0" * 64),
                    (revision, current_sha), (current_revision, sha256),
                    (BOUNDARY_PAIR_ADOPTION_VERSION[0], current_sha),
                    (current_revision, BOUNDARY_PAIR_ADOPTION_VERSION[1]),
                    (revision, PRE_READING_A_MAIN_VERSION[1]), (PRE_READING_A_MAIN_VERSION[0], sha256))
        with mock.patch.object(modeling, "build_package", side_effect=ReachedRebuild):
            for name, package in self.saved().items():
                for version in versions:
                    altered = deepcopy(package)
                    altered["manifest"]["axiom_revision"], altered["manifest"]["axiom_sha256"] = version
                    original = deepcopy(altered)
                    with self.subTest(fixture=name, version=version):
                        with self.assertRaises(ModelError, msg="R17_CROSS_PAIR_REJECT") as caught:
                            verify_package(altered)
                        self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                         ("UNSUPPORTED", "AXIOM_VERSION", "I32"), "R17_CROSS_PAIR_REJECT")
                        self.assertIn("does not implement the supplied axiom revision", caught.exception.message)
                        self.assertEqual(altered, original)

    def test_r17_previous_main_retains_each_existing_source_era_permission(self):
        class ReachedRebuild(Exception):
            pass
        packages = self.saved()
        # The real packages cover Q38, card references, parameters, stagger,
        # infinite and finite grid gates. Subdivision remains unsupported by the
        # model adapter: only its already-adopted source era is retained here.
        subdivision = deepcopy(packages["stagger"])
        subdivision["definitions"]["base_scene"] += "requires grid-subdivision-rules/1\n"
        subdivision["manifest"]["source_sha256"] = digest(subdivision["definitions"])
        packages["subdivision-era-only"] = subdivision
        # The newly retired R14/R17 pair keeps those same permissions. Use the
        # real f3ee80cf producer outputs already byte-pinned by the reopen check.
        for name in self.R03_PREVIOUS_FIXTURES:
            packages["r03-previous-" + name] = json.loads(
                (ROOT / "tests/fixtures/r03-main-f3ee80cf" / (name + ".json")).read_bytes())
        subdivision = deepcopy(packages["r03-previous-stagger"])
        subdivision["definitions"]["base_scene"] += "requires grid-subdivision-rules/1\n"
        subdivision["manifest"]["source_sha256"] = digest(subdivision["definitions"])
        packages["r03-previous-subdivision-era-only"] = subdivision
        # The newly retired R03 pair keeps the same permissions (real 3ef07683 outputs).
        for name in self.R13_PREVIOUS_FIXTURES:
            packages["r13-previous-" + name] = json.loads(
                (ROOT / "tests/fixtures/r13-main-3ef07683" / (name + ".json")).read_bytes())
        subdivision = deepcopy(packages["r13-previous-stagger"])
        subdivision["definitions"]["base_scene"] += "requires grid-subdivision-rules/1\n"
        subdivision["manifest"]["source_sha256"] = digest(subdivision["definitions"])
        packages["r13-previous-subdivision-era-only"] = subdivision
        # The newly retired R13 pair keeps the same permissions (real 883e6868 outputs).
        for name in self.R09B_PREVIOUS_FIXTURES:
            packages["r09b-previous-" + name] = json.loads(
                (ROOT / "tests/fixtures/r09b-main-883e6868" / (name + ".json")).read_bytes())
        subdivision = deepcopy(packages["r09b-previous-stagger"])
        subdivision["definitions"]["base_scene"] += "requires grid-subdivision-rules/1\n"
        subdivision["manifest"]["source_sha256"] = digest(subdivision["definitions"])
        packages["r09b-previous-subdivision-era-only"] = subdivision
        # The newly retired R09b pair keeps the same permissions (real 43d7e01f outputs).
        for name in self.J8_PREVIOUS_FIXTURES:
            packages["j8-previous-" + name] = json.loads(
                (ROOT / "tests/fixtures/j8-main-43d7e01f" / (name + ".json")).read_bytes())
        subdivision = deepcopy(packages["j8-previous-stagger"])
        subdivision["definitions"]["base_scene"] += "requires grid-subdivision-rules/1\n"
        subdivision["manifest"]["source_sha256"] = digest(subdivision["definitions"])
        packages["j8-previous-subdivision-era-only"] = subdivision
        # The newly retired J8 pair keeps the same permissions (real 8e2af989 outputs).
        for name in self.I8B_PREVIOUS_FIXTURES:
            packages["i8b-previous-" + name] = json.loads(
                (ROOT / "tests/fixtures/i8b-main-8e2af989" / (name + ".json")).read_bytes())
        subdivision = deepcopy(packages["i8b-previous-stagger"])
        subdivision["definitions"]["base_scene"] += "requires grid-subdivision-rules/1\n"
        subdivision["manifest"]["source_sha256"] = digest(subdivision["definitions"])
        packages["i8b-previous-subdivision-era-only"] = subdivision
        with mock.patch.object(modeling, "build_package", side_effect=ReachedRebuild):
            for name, package in packages.items():
                with self.subTest(fixture=name):
                    try:
                        verify_package(package)
                    except ReachedRebuild:
                        continue
                    except ModelError as error:
                        self.fail("R17_SOURCE_ERA: " + name + ": " + str(error.as_dict()))
                    self.fail("R17_SOURCE_ERA: rebuild was not reached: " + name)

    def test_r17_adoption_does_not_enable_unsupported_capabilities(self):
        original = self.saved()["card"]
        for version in (PRE_BOUNDARY_PAIR_MAIN_VERSION, BOUNDARY_PAIR_ADOPTION_VERSION,
                        R14_ON_R17_ADOPTION_VERSION, R03_ADOPTION_VERSION, R13_ADOPTION_VERSION):
            for capability in ("boundary-pair/1", "boundary-pair/999", "grid-subdivision-rules/1", "identity-ledger/1"):
                package = deepcopy(original)
                package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
                package["definitions"]["base_scene"] += "requires " + capability + "\n"
                package["manifest"]["source_sha256"] = digest(package["definitions"])
                before = deepcopy(package)
                with self.subTest(version=version, capability=capability):
                    with self.assertRaises(ModelError, msg="R17_CAPABILITY_STILL_UNSUPPORTED") as caught:
                        verify_package(package)
                    self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                                     ("UNSUPPORTED", "CAPABILITY", "I32"), "R17_CAPABILITY_STILL_UNSUPPORTED")
                    self.assertEqual(package, before)

    def test_r17_unsupported_group_syntax_without_declaration_is_not_ignored(self):
        package = self.saved()["stagger"]
        package["definitions"]["base_scene"] += "boundary-pair begin 501 502\nboundary-pair end\n"
        package["manifest"]["source_sha256"] = digest(package["definitions"])
        before = deepcopy(package)
        with self.assertRaises(ModelError, msg="R17_GROUP_SYNTAX_MUST_REJECT") as caught:
            verify_package(package)
        self.assertEqual((caught.exception.status, caught.exception.code, caught.exception.clause),
                         ("INVALID", "BASE_SOURCE", "I9"), "R17_GROUP_SYNTAX_MUST_REJECT")
        self.assertEqual(package, before)

    def test_r17_previous_main_rehashed_false_geometry_is_still_rejected(self):
        package = self.saved()["stagger"]
        package["derived"]["objects"][0]["vertices_mm"][0][0] += 1
        package["manifest"]["geometry_sha256"] = digest(package["derived"])
        with self.assertRaises(ModelError, msg="R17_REHASH_MUST_NOT_HIDE_FALSE_GEOMETRY") as caught:
            verify_package(package)
        self.assertEqual((caught.exception.status, caught.exception.code),
                         ("INVALID", "SNAPSHOT_MISMATCH"), "R17_REHASH_MUST_NOT_HIDE_FALSE_GEOMETRY")


class StaggerModelCompatibility(unittest.TestCase):
    """Exercise the real native adapter before granting the D10b axiom version."""
    def scene(self, delta="400", band=0):
        # Move the carrier into the chosen unshifted u band. The v binding is
        # anchored at an even band so its translation is independent of delta.
        lo, hi = band * 2000, (band + 1) * 2000
        stagger = "" if delta is None else " stagger " + delta
        return (f"surface 1 origin 0 0 0 u +x v +y outline {lo},0 {hi},0 {hi},4000 {lo},4000\n"
                "boundary-vertex-keys 1 outer 1 2 3 4 next-key 5\n"
                f"grid-system 0 name-hex 61 main-along none u repeat 0 2000 v repeat 0 1830{stagger}\n"
                f"grid-binding 0 on-boundary 1 from-system 0 vertex-key 1 cell {band} 0 anchor 0 1 0 1\n"
                "grid 10 on 1 from-binding 0\n"
                "timber 90 20 33 role boundary\nplace 90 on 1 at-face e3 +v +n\n"
                "timber 91 20 33 role boundary\nplace 91 on 1 at-face e1 +v +n\n"
                "timber 1 27 33 role primary\n"
                f"place 1 on 1 at-line grid 10 v 1" + (f" band {band}" if delta is not None else "") + " +u +n\n")

    def definitions(self, scene):
        return {"base_scene": scene, "extensions": []}

    def request(self):
        return {"roots": [{"kind": "timber", "id": 1}], "role": "geometry", "target": "solid-set", "allow_partial": False}

    def build(self, scene=None):
        return build_package(self.definitions(scene or self.scene()), self.request())

    def test_actual_adapter_preserves_stagger_band_and_exact_mesh_roundtrip(self):
        for band in (-2, -1, 0, 1, 2):
            with self.subTest(band=band):
                package = self.build(self.scene(band=band))
                source = package["definitions"]["base_scene"]
                self.assertIn("v repeat 0 1830 stagger 400", source)
                self.assertIn(f"at-line grid 10 v 1 band {band}", source)
                # Binding follows the same odd-band offset, canceling it at
                # the anchored boundary; the local line remains at v=1830.
                obj = package["derived"]["objects"][0]
                self.assertEqual(obj["volume_mm3"], str(1960 * 27 * 33))
                self.assertEqual(sorted({p[1] for p in obj["vertices_mm"]}), [1817, 1844])
                original = deepcopy(package)
                rebuilt = verify_package(json.loads(json.dumps(package)))
                self.assertEqual(package, original)
                self.assertEqual(rebuilt, package)

    def test_adapter_rejects_literal_zero_multiples_missing_extra_and_outside_band(self):
        sources = [self.scene(delta=v) for v in ("0", "-0", "1830", "-3660")]
        sources += [self.scene().replace(" band 0 +u", " +u"),
                    self.scene(None).replace("v 1 +u", "v 1 band 0 +u"),
                    self.scene().replace("band 0 +u", "band 1 +u"),
                    self.scene() + "subgrid 11 parent 10 lattice-cell 0 0 divisions u 2 v 2\n"]
        for source in sources:
            with self.subTest(source=source), self.assertRaises(ModelError) as caught:
                self.build(source)
            self.assertEqual(caught.exception.status, "INVALID")

    def test_blank_is_unset_and_negative_offset_stays_exact(self):
        plain = self.build(self.scene(None))
        self.assertNotIn("stagger", plain["definitions"]["base_scene"])
        self.assertNotIn("band", plain["definitions"]["base_scene"])
        negative = self.build(self.scene("-400"))
        self.assertIn("stagger -400", verify_package(negative)["definitions"]["base_scene"])

    def test_parameter_stagger_preserves_reference_and_rejects_evaluated_zero(self):
        def record(kind, value):
            return "parameters " + kind + " " + base64.b64encode(canonical_bytes(value)).decode() + "\n"
        for value in ("400", "-400", "0", "1830"):
            parameters = ("requires parameters/1\nparameters begin\n" +
                          record("card", {"id": 1, "name": "Phase", "nextFieldId": 2}) +
                          record("field", {"parameterId": 1, "id": 1, "name": "delta", "type": 0,
                                           "expression": {"op": "literal", "num": value, "den": "1", "unit": "mm"}}) +
                          "parameters end\n")
            source = parameters + self.scene("param:1:1")
            with self.subTest(value=value):
                if value in ("0", "1830"):
                    with self.assertRaises(ModelError) as caught:
                        self.build(source)
                    self.assertEqual(caught.exception.status, "INVALID")
                else:
                    package = self.build(source)
                    self.assertIn("stagger param:1:1", package["definitions"]["base_scene"])
                    self.assertIn("parameters/1", package["manifest"]["capabilities"])
                    self.assertEqual(verify_package(package), package)

    def test_engineering_example_space_preview_retains_all_seven_timbers(self):
        sys.path.insert(0, str(ROOT / "geometry-web"))
        from space_modeling import preview
        with zipfile.ZipFile(ROOT / "geometry-web/examples/engineering-spec-v1.gcanvas") as archive:
            manifest = json.loads(archive.read("manifest.json"))
        model = manifest["models"][0]
        source = deepcopy(model["input"])
        result = preview(source)
        self.assertEqual(source, model["input"])
        self.assertEqual(result["summary"]["timber_volume_mm3"], "18494487")
        self.assertEqual(len(result["timbers"]["derived"]["objects"]), 7)
        for key in ("space", "volume", "clearance", "timbers"):
            self.assertEqual(verify_package(result[key])["derived"], result[key]["derived"])
            self.assertIn("engineering-spec/1", result[key]["manifest"]["capabilities"])

    def test_known_pre_stagger_package_rebuilds_without_upgrading_input(self):
        for version in modeling.PARAMETER_AXIOM_VERSIONS:
            package = self.build(self.scene(None))
            package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
            original = deepcopy(package)
            rebuilt = verify_package(package)
            self.assertEqual(package, original)
            self.assertEqual(rebuilt["derived"], package["derived"])

    def test_all_pre_stagger_versions_reject_stagger_and_band_before_replay(self):
        versions = (modeling.LEGACY_AXIOM_VERSIONS | modeling.ENGINEERING_AXIOM_VERSIONS |
                    modeling.FINITE_GRID_AXIOM_VERSIONS | modeling.INFINITE_GRID_AXIOM_VERSIONS |
                    modeling.PARAMETER_AXIOM_VERSIONS)
        for version in versions:
            for scene in (self.scene(), self.scene().replace(" stagger 400", "")):
                package = self.build()
                package["definitions"]["base_scene"] = "\ufeff" + scene
                package["manifest"]["source_sha256"] = digest(package["definitions"])
                package["manifest"]["axiom_revision"], package["manifest"]["axiom_sha256"] = version
                with self.subTest(version=version, scene=scene), self.assertRaises(ModelError) as caught:
                    verify_package(package)
                self.assertEqual(caught.exception.code, "AXIOM_VERSION")

    def test_invalid_stagger_preview_rolls_back_model_world_and_pending_token(self):
        world = ModelWorld(self.definitions(self.scene()), self.request())
        original = world.package
        pending = world.preview(self.definitions(self.scene("-400")))
        with self.assertRaises(ModelError):
            world.preview(self.definitions(self.scene("0")))
        self.assertEqual(world.package, original)
        with self.assertRaises(ModelError) as caught:
            world.confirm(pending["token"])
        self.assertEqual(caught.exception.code, "STALE_PREVIEW")
        fresh = world.preview(self.definitions(self.scene("-400")))
        self.assertIn("stagger -400", world.confirm(fresh["token"])["definitions"]["base_scene"])


if __name__ == "__main__":
    unittest.main()
