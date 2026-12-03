"""Pure-Python checks for migrated mutation anchors and recursive injection.

No compiler, executable, scene oracle or mutation runner is launched here.
The fake compiler used for cache checks only writes inert fixture bytes.
"""
import inspect
import pathlib
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import mutate
from historical_mutation_registry import frozen_mutation_owners


class RecursiveMutationInjection(unittest.TestCase):
    MAIN = ('/* main-before */\n'
            ' #include "layer/unity.inc"\n'
            '#include "unrelated.c" // untouched\n'
            'int guard = 1;\n'
            'int main_guard = 1;\n'
            '/* main-after */\n')
    UNITY = ('#ifndef EXTERNAL\n/* unity-before */\n'
             '#include "target/guard.c" /* target suffix */\n'
             ' # include "../sibling.c" /* sibling suffix */\n#endif\n')
    TARGET = ('/* target-before */\n'
              ' # include "helper.h" /* helper suffix */\n'
              '#include <stddef.h>\nint guard = 1;\n/* target-after */')
    EXPECTED = ('/* main-before */\n#ifndef EXTERNAL\n/* unity-before */\n'
                '/* target-before */\n'
                ' # include "layer/target/helper.h" /* helper suffix */\n'
                '#include <stddef.h>\nint guard = 2;\n/* target-after */\n'
                ' /* target suffix */\n'
                ' # include "sibling.c" /* sibling suffix */\n#endif\n\n'
                '#include "unrelated.c" // untouched\n'
                'int guard = 1;\nint main_guard = 1;\n/* main-after */\n')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="geo261-mutation-injection-")
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name) / "repo"
        self.root.mkdir()
        self.write(mutate.MAIN_REL, self.MAIN)
        self.write("layer/unity.inc", self.UNITY)
        self.write("layer/target/guard.c", self.TARGET)
        self.write("layer/target/helper.h", "int helper_must_remain_in_header;\n")
        self.write("sibling.c", "int sibling_must_remain_in_include;\n")
        self.write("unrelated.c", "int guard = 1;\nint unrelated_must_remain_in_include;\n")
        self.m = dict(id="MF", desc="fixture", file="layer/target/guard.c",
                      old="int guard = 1;", new="int guard = 2;")
        no_command = mock.patch.object(mutate, "run_cmd", side_effect=AssertionError("native commands forbidden"))
        no_command.start()
        self.addCleanup(no_command.stop)

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))

    def assert_nested_result(self, result):
        self.assertEqual(self.EXPECTED, result)
        self.assertEqual(1, result.count("int guard = 2;"))
        self.assertEqual(1, result.count("int guard = 1;"))  # same anchor in main is untouched
        for marker in ("helper_must_remain", "sibling_must_remain", "unrelated_must_remain"):
            self.assertNotIn(marker, result)

    def test_nested_target_exact_output_and_original_bytes_unchanged(self):
        src = mutate.Sources(self.root)
        disk = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        snapshot = (dict(src.texts), dict(src.hashes), src.closure)
        self.assert_nested_result(mutate.build_mutant_source(self.m, src))
        self.assertEqual(snapshot, (src.texts, src.hashes, src.closure))
        self.assertEqual(disk, {p.relative_to(self.root): p.read_bytes()
                                for p in self.root.rglob("*") if p.is_file()})

    def test_removing_injection_fails_the_exact_target_oracle(self):
        source = textwrap.dedent(inspect.getsource(mutate.build_mutant_source))
        guard = 'text = text.replace(m["old"], m["new"], 1)'
        self.assertEqual(1, source.count(guard))
        namespace = dict(vars(mutate))
        exec(source.replace(guard, "text = text", 1), namespace)
        removed = namespace["build_mutant_source"](self.m, mutate.Sources(self.root))
        with self.assertRaises(AssertionError):
            self.assert_nested_result(removed)
        self.assertEqual(2, removed.count("int guard = 1;"))

    def test_direct_main_target_leaves_all_includes_intact(self):
        m = dict(id="MAIN", desc="main", old="int main_guard = 1;", new="int main_guard = 0;")
        self.assertEqual(self.MAIN.replace(m["old"], m["new"]),
                         mutate.build_mutant_source(m, mutate.Sources(self.root)))

    def test_missing_or_duplicate_anchor_is_rejected_before_emission(self):
        for text in (self.TARGET.replace("int guard = 1;", "int changed = 1;"),
                     self.TARGET + "\nint guard = 1;\n"):
            with self.subTest(text=text):
                self.write("layer/target/guard.c", text)
                with self.assertRaisesRegex(ValueError, "錨點"):
                    mutate.build_mutant_source(self.m, mutate.Sources(self.root))

    def test_target_included_twice_is_rejected(self):
        for main, unity in ((self.MAIN, self.UNITY + '#include "target/guard.c"\n'),
                            (self.MAIN + '#include "layer/unity.inc"\n', self.UNITY)):
            with self.subTest(main=main, unity=unity):
                self.write(mutate.MAIN_REL, main)
                self.write("layer/unity.inc", unity)
                with self.assertRaisesRegex(ValueError, "included more than once"):
                    mutate.build_mutant_source(self.m, mutate.Sources(self.root))

    def test_two_distinct_include_paths_are_rejected(self):
        self.write(mutate.MAIN_REL, self.MAIN + '#include "layer/second.inc"\n')
        self.write("layer/second.inc", '#include "target/guard.c"\n')
        with self.assertRaisesRegex(ValueError, "included more than once"):
            mutate.build_mutant_source(self.m, mutate.Sources(self.root))

    def test_missing_target_and_unreachable_target_are_rejected(self):
        (self.root / self.m["file"]).unlink()
        src = mutate.Sources(self.root)
        with self.assertRaisesRegex(ValueError, "目標檔"):
            mutate.build_mutant_source(self.m, src)
        self.write("layer/unity.inc", "/* target no longer included */\n")
        src = mutate.Sources(self.root)
        src.texts[self.m["file"]] = self.TARGET
        with self.assertRaisesRegex(ValueError, "not reachable"):
            mutate.build_mutant_source(self.m, src)

    def test_missing_include_inside_emitted_target_is_rejected(self):
        self.write("layer/target/guard.c", self.TARGET + '\n#include "missing.h"\n')
        with self.assertRaisesRegex(ValueError, "include missing"):
            mutate.build_mutant_source(self.m, mutate.Sources(self.root))

    def test_repository_escape_is_rejected(self):
        outside = pathlib.Path(self.tmp.name) / "outside.h"
        outside.write_text("int must_not_be_read;\n", encoding="utf-8")
        for include in ("../../../outside.h", "..\\..\\..\\outside.h", "C:/outside.h"):
            with self.subTest(include=include):
                self.write("layer/target/guard.c", self.TARGET + '\n#include "' + include + '"\n')
                src = mutate.Sources(self.root)
                self.assertNotIn("outside.h", src.texts)
                with self.assertRaisesRegex(ValueError, "include escapes repository"):
                    mutate.build_mutant_source(self.m, src)

    def test_cycle_on_target_path_is_rejected(self):
        self.write("layer/unity.inc", self.UNITY + '#include "../current_geometry.c"\n')
        with self.assertRaisesRegex(ValueError, "include cycle"):
            mutate.build_mutant_source(self.m, mutate.Sources(self.root))

    def test_guarded_cycle_in_unexpanded_sibling_remains_an_include(self):
        self.write("sibling.c", '#ifndef SIBLING\n#define SIBLING\n#include "cycle.h"\n#endif\n')
        self.write("cycle.h", '#include "sibling.c"\n')
        self.assert_nested_result(mutate.build_mutant_source(self.m, mutate.Sources(self.root)))

    def test_nested_dependency_changes_original_closure_hash(self):
        before = mutate.Sources(self.root)
        self.write("layer/target/helper.h", "int helper_must_remain_in_header_changed;\n")
        after = mutate.Sources(self.root)
        self.assertNotEqual(before.closure, after.closure)
        self.assertEqual(before.hashes[self.m["file"]], after.hashes[self.m["file"]])
        self.assertEqual(before.texts[self.m["file"]], after.texts[self.m["file"]])

    def test_generated_source_fingerprint_invalidates_cache_when_emitter_changes(self):
        src = mutate.Sources(self.root)
        calls = []

        def fake_compile(m, exe):
            calls.append(m["id"])
            pathlib.Path(exe).write_bytes(b"inert fake executable fixture")
            return True, ""

        cache = pathlib.Path(self.tmp.name) / "cache"
        compile_sha = "c" * 64
        before = mutate.mutant_fingerprint(self.m, src, compile_sha)
        self.assertEqual("built", mutate.prepare_mutant_exe(self.m, src, cache, fake_compile,
                                                            compile_sha=compile_sha)[0])
        self.assertEqual("cached", mutate.prepare_mutant_exe(self.m, src, cache, fake_compile,
                                                             compile_sha=compile_sha)[0])
        real_emit = mutate.build_mutant_source
        with mock.patch.object(mutate, "build_mutant_source", side_effect=lambda m, s: real_emit(m, s) + "\n/* emitter changed */\n"):
            after = mutate.mutant_fingerprint(self.m, src, compile_sha)
            self.assertNotEqual(before["generated_source_sha256"], after["generated_source_sha256"])
            for key in ("mutant_sha256", "closure_sha256", "compile_sha256"):
                self.assertEqual(before[key], after[key])
            self.assertEqual("built", mutate.prepare_mutant_exe(self.m, src, cache, fake_compile,
                                                                compile_sha=compile_sha)[0])
        self.assertEqual(["MF", "MF"], calls)

    def test_invalid_injection_and_compile_failure_never_become_killed(self):
        self.write("layer/unity.inc", self.UNITY + '#include "target/guard.c"\n')
        compiler = mock.Mock(side_effect=AssertionError("must not compile invalid injection"))
        cache = pathlib.Path(self.tmp.name) / "invalid-cache"
        status, _, message = mutate.prepare_mutant_exe(self.m, mutate.Sources(self.root), cache,
                                                       compiler, compile_sha="c" * 64)
        self.assertEqual("invalid", status)
        self.assertIn("included more than once", message)
        compiler.assert_not_called()
        self.write("layer/unity.inc", self.UNITY)
        status, exe, _ = mutate.prepare_mutant_exe(
            self.m, mutate.Sources(self.root), cache,
            lambda m, p: (False, "編譯失敗: inert fixture"), compile_sha="c" * 64)
        self.assertEqual("invalid", status)
        self.assertFalse(exe.exists())
        self.assertFalse(mutate.sidecar_path(exe).exists())


class LiveMutationAnchorMigration(unittest.TestCase):
    def test_all_fifty_definitions_keep_live_or_retired_targets(self):
        groups = {
            "geometry-core/kernel/geometry.c": ["M%02d" % n for n in range(1, 13)] + ["M39", "M40", "M59", "M60"],
            "geometry-core/kernel/grid.c": ["M31", "M32", "M53", "M54"],
            # M13 follows the live I11 obstacle filter in resolve_auto_span (current_geometry.c);
            # contact_world.c's collision filter has had no caller since 51e9045b.
            "geometry-templates/woodworking/native/contact_world.c": ["M14", "M15"],
            "geometry-templates/woodworking/native/supports.c": ["M16", "M17", "M18", "M57"],
            "geometry-templates/woodworking/native/member_reference.c": ["M%02d" % n for n in range(19, 27)] + ["M28", "M29", "M30", "M33", "M34", "M58"],
            "geometry-templates/woodworking/native/world_validation.c": ["M36", "M37", "M56"],
            "current_geometry.c": ["M13", "M27", "M35", "M38", "M51", "M52", "M55"],
        }
        expected = {mid: path for path, ids in groups.items() for mid in ids}
        self.assertEqual(50, len(expected))
        # main 02baea2c (train 17/18) adds M61-M77; they stay at their current owners.
        added = {"M%02d" % n: "current_geometry.c" for n in range(71, 78)}
        added.update({mid: "geometry-core/parameters.inc" for mid in ("M61", "M62", "M63", "M64", "M65", "M68", "M69", "M70")})
        added.update({mid: "geometry-web/engineering_bridge.inc" for mid in ("M66", "M67")})
        self.assertEqual(17, len(added))
        # main 4b975a3d (#312: GEO-262 #253 and #295) adds M78-M88 at their GEO-261 owners.
        added.update({mid: "geometry-core/parameters.inc" for mid in ("M78", "M79", "M80", "M82", "M84")})
        added.update({mid: "geometry-core/card_reference.inc" for mid in ("M81", "M83")})
        # M85 targets the H coordinate resolver (deleted-card cause only), not the K evaluator.
        added.update({"M85": "geometry-core/grid_systems.inc", "M86": "geometry-core/kernel/geometry.c",
                      "M87": "geometry-templates/woodworking/native/contacts.c",
                      "M88": "geometry-templates/woodworking/native/contacts.c"})
        # #299 (I22 W V_EXTENSION names the edge and the interval): M89-M95 mutate contacts.c's message,
        # M96 mutates contact_world.c's edge report.
        added.update({mid: "geometry-templates/woodworking/native/contacts.c" for mid in ("M89", "M90", "M91", "M92", "M93", "M94", "M95")})
        added["M96"] = "geometry-templates/woodworking/native/contact_world.c"
        # #316 (the two remaining I11 same-surface filters): M97 in H references.inc, M98 in W world_validation.c.
        added.update({"M97": "geometry-core/references.inc",
                      "M98": "geometry-templates/woodworking/native/world_validation.c"})
        self.assertEqual(38, len(added))
        # #314 follows the combined M89-M98 and registers the reviewed W/H
        # submission rules and ordered-evidence guards at their actual owners.
        stagger = {"M%03d" % n: "geometry-templates/woodworking/native/grid_application.c"
                   for n in [*range(101, 108), *range(112, 116)]}
        stagger.update({"M99": "current_geometry.c", "M100": "geometry-core/subgrid_world.inc",
                        "M108": "geometry-core/transactions.inc", "M109": "geometry-web/engineering_bridge.inc",
                        "M110": "current_geometry.c", "M111": "geometry-core/transactions.inc",
                        "M116": "geometry-web/engineering_bridge.inc", "M117": "current_geometry.c",
                        "M118": "geometry-app/native/stagger_facts.inc",
                        "M119": "geometry-app/native/world_candidate.inc",
                        "M120": "geometry-web/engineering_bridge.inc",
                        "M121": "geometry-templates/woodworking/native/grid_application.c"})
        self.assertEqual(23, len(stagger))
        added.update(stagger)
        self.assertEqual(61, len(added))
        reading_a = {"M"+str(n): "geometry-templates/woodworking/native/contact_world.c" for n in range(140, 145)}
        reading_a.update({"M145": "geometry-templates/woodworking/native/member_reference.c",
                          "M146": "geometry-templates/woodworking/native/member_reference.c",
                          "M147": "geometry-templates/woodworking/native/world_validation.c",
                          "M148": "geometry-templates/woodworking/native/world_validation.c"})
        reading_a["M149"] = "geometry-core/references.inc"
        reading_a["M150"] = "geometry-templates/woodworking/native/member_reference.c"
        # RC run rule (2026-10-24): placed members lining the RC plane bound the run.
        reading_a["M151"] = "geometry-templates/woodworking/native/contact_world.c"
        self.assertEqual(12, len(reading_a))
        added.update(reading_a)
        self.assertEqual(73, len(added))
        # #410 R17 / D16a boundary-pair/1 native slice, killed by _ax_d16a_pair_*.scene.
        r17 = {"R17_BP01_CANDIDATE": "geometry-core/references.inc", "R17_BP02_JOINT_CHECK": "current_geometry.c",
               "R17_BP03_FACING": "geometry-core/references.inc", "R17_BP04_CAPABILITY": "geometry-core/transactions.inc"}
        self.assertEqual(4, len(r17))
        added.update(r17)
        self.assertEqual(77, len(added))
        # PF-6's ten live bridge definitions in their declaration order.
        pf6 = {
            "PF6_PARTIAL_SUCCESS_WRITES": "geometry-web/panel_fill_builder_bridge.inc",
            "PF6_UNSELECTED_CREATES": "geometry-app/native/panel_fill_builder.inc",
            "PF6_OMIT_DEPENDENT_REVALIDATION": "geometry-web/panel_fill_builder_bridge.inc",
            "PF6_OWNER_PF6_REJECTS_ENGINEERING_CONFIRM": "geometry-web/engineering_bridge.inc",
            "PF6_OWNER_FRAMING_TEMPLATE_REJECTS_ENGINEERING_CONFIRM": "geometry-web/engineering_bridge.inc",
            "PF6_OWNER_FRAMING_TEMPLATE_REJECTS_LINE_CANCEL": "geometry-core/transactions.inc",
            "PF6_OWNER_SHARED_LOAD_TOKEN": "geometry-web/scene-import-bridge.inc",
            "PF6_OWNER_LOAD_COUNTER_CAPACITY": "geometry-web/scene-import-bridge.inc",
            "PF6_OWNER_PREVIEW_COUNTER_CAPACITY": "geometry-core/transactions.inc",
            "PF6_OWNER_LOAD_CAPACITY_RETAINS_CANDIDATE": "geometry-web/scene-import-bridge.inc",
        }
        self.assertEqual(list(pf6), [m["id"] for m in mutate.MUTANTS if m["id"] in pf6],
                         "PF6_NATIVE_IDS_IN_DECLARATION_ORDER")
        added.update(pf6)
        # #360 / D59-D61, I70-I72: the original 123 owners remain exact.
        # Independently enumerate all 15 official native additions and their
        # real bridge judges; N15/N16 are private fault probes, not ledger rows.
        review = "tests.test_identity_ledger_review.IdentityLedgerReview."
        rebuild = tuple(review + "test_L21_" + route + "_same_key_rebuild"
                        for route in ("engineering", "assembly", "generation", "section"))
        identity = {
            "R09A_N01_ZERO_ID_REOPEN": ("geometry-app/native/identity_ledger.inc",
                                      (review + "test_B1_zero_ids_save_and_reopen_in_a_new_process",)),
            "R09A_N02_EXPLICIT_DELETE": ("geometry-app/native/identity_ledger.inc", rebuild),
            "R09A_N03_COUNT_REBIRTH": ("geometry-app/native/identity_ledger.inc", rebuild),
            "R09A_N04_PREVIEW_DELETIONS": ("geometry-core/transactions.inc", rebuild),
            "R09A_N05_PARAMETER_DELETE": ("geometry-core/parameters.inc", rebuild),
            "R09A_N06_FIELD_DELETE": ("geometry-core/parameters.inc", rebuild),
            "R09A_N07_BATCH_SETTLEMENT": ("geometry-core/transactions.inc", rebuild),
            "R09A_N08_LINE_NOOP_RECEIPT": ("geometry-web/web_bridge.c",
                                         (review + "test_B3_line_noop_receipt_matches_native_undo_active_and_inactive",)),
            "R09A_N09_DRAG_NOOP_RECEIPT": ("geometry-web/reference_bridge.inc",
                                         (review + "test_B3_drag_noop_receipt_does_not_consume_history",)),
            "R09A_N10_REPLACEMENT_EPOCH": ("geometry-app/native/identity_ledger.inc",
                                         (review + "test_S1_whole_replacement_clears_epoch_only_on_success",)),
            "R09A_N11_DERIVED_COVERAGE": ("geometry-app/native/identity_ledger.inc",
                                        (review + "test_S2_derived_placement_covered_and_cold_reopened",)),
            "R09A_N12_DERIVED_DELETE": ("geometry-core/derived_placements.inc",
                                      (review + "test_S2_derived_explicit_delete_rebuild_is_new_incarnation",)),
            "R09A_N13_CHANGED_INCLUDES_MARKS": ("geometry-web/engineering_bridge.inc", rebuild),
            "R09A_N14_CONTINUED_MARKS": ("geometry-app/native/identity_ledger.inc", rebuild),
            "R09A_N17_DEFINITION_IMPORT_SERIAL_COMMIT": (
                "geometry-web/definition_import_bridge.inc",
                ("tests.test_identity_definition_import_merge.IdentityDefinitionImportMerge."
                 "test_successful_import_commits_serials_before_the_next_covered_key",
                 "tests.test_identity_definition_import_merge.IdentityDefinitionImportMerge."
                 "test_undo_of_import_does_not_reuse_its_serials_on_a_new_branch")),
        }
        self.assertEqual(15, len(identity), "R360_NATIVE_IDENTITY_EXACT_INVENTORY")
        # The immutable ledger defines the historical cohort. R17 and PF6 are
        # the already accepted post-seed contracts above; this list never grows
        # when another PR registers a new mutation. All current definitions still
        # pass the original anchor loop and the strict mutate --check gate.
        frozen_owners = frozen_mutation_owners(mutate.ROOT)
        historical_owners = {**expected, **added,
                             **{mid: owner for mid, (owner, _) in identity.items()}}
        self.assertEqual(
            {mid: owner for mid, owner in historical_owners.items()
             if mid not in r17 and mid not in pf6}, frozen_owners,
            "L4_MUTATION_FROZEN_LEDGER_OWNERS_EXACT")
        historical_ids = set(frozen_owners) | set(r17) | set(pf6)
        historical = [m for m in mutate.MUTANTS if m["id"] in historical_ids]
        self.assertEqual(historical_ids, {m["id"] for m in historical},
                         "L4_MUTATION_HISTORICAL_COHORT_COMPLETE")
        self.assertEqual(len(mutate.MUTANTS), len({m["id"] for m in mutate.MUTANTS}),
                         "R360_NATIVE_NO_DUPLICATE_IDS")
        self.assertEqual({**expected, **added},
                         {m["id"]: mutate.mutant_file(m) for m in historical if m["id"] not in identity},
                         "R360_ORIGINAL_123_OWNERS_UNCHANGED")
        additions = {m["id"]: m for m in mutate.MUTANTS if m["id"] in identity}
        self.assertEqual(set(identity), set(additions), "R360_NATIVE_IDENTITY_NO_MISSING_IDS")
        for mid, (owner, judges) in identity.items():
            row = additions[mid]
            self.assertEqual(owner, mutate.mutant_file(row), mid + " native owner")
            self.assertEqual("bridge", row.get("binary"), mid + " must execute the native bridge")
            self.assertEqual(judges, tuple(row.get("tests", ())), mid + " exact behavioral judges")
            self.assertFalse(row.get("retired") or row.get("equivalent"), mid + " must execute, not be exempted")
        self.assertEqual({**expected, **added, **{mid: owner for mid, (owner, _) in identity.items()}},
                         {m["id"]: mutate.mutant_file(m) for m in historical},
                         "R360_NATIVE_COMPLETE_UNION")
        # The ten P-135/P-141 preview-only guards and the eight GEO-262 P-142
        # guards (M78-M85) run on the actual bridge.
        self.assertEqual({"M%02d" % n for n in [*range(61, 71), *range(78, 86)]} | set(stagger) | set(reading_a) | set(identity) | set(pf6),
                         {m["id"] for m in historical if m.get("binary") == "bridge"},
                         "NATIVE_BRIDGE_IDS_EXACT")
        self.assertEqual({"M35", "M51", "M55"}, {m["id"] for m in mutate.MUTANTS if m.get("retired")})
        self.assertEqual({"M09", "M23", "M36", "M56", "M110"}, {m["id"] for m in mutate.MUTANTS if m.get("equivalent")})
        src = mutate.Sources(mutate.ROOT)
        snapshot = (dict(src.texts), dict(src.hashes), src.closure)
        with mock.patch.object(mutate, "run_cmd", side_effect=AssertionError("native commands forbidden")):
            for m in mutate.MUTANTS:
                with self.subTest(mid=m["id"]):
                    kind, _ = mutate.definition_kind(m, src)
                    if m.get("retired"):
                        self.assertEqual("retired", kind)
                        continue
                    self.assertEqual("equivalent" if m.get("equivalent") else "run", kind)
                    if m.get("binary") == "bridge":
                        # Executed in place by tests/mutation_bridge.py on the actual bridge;
                        # the core pass never expands them from current_geometry.c.
                        continue
                    marker = "/* exact-mutation-target:" + m["id"] + " */"
                    marked = dict(m, new=marker + m["new"] + marker)
                    emitted = mutate.build_mutant_source(marked, src)
                    self.assertEqual(2, emitted.count(marker))
                    self.assertTrue(marked["new"] in emitted, m["id"] + " exact injected body missing")
                    for name in mutate.INCLUDE_RE.findall(emitted):
                        self.assertTrue((mutate.ROOT / name).is_file(), name)
                    untouched = ("geometry-app/native/woodworking_unity.inc"
                                 if mutate.mutant_file(m).startswith("geometry-core/kernel/")
                                 else "geometry-core/kernel/kernel_unity.inc")
                    self.assertTrue('#include "' + untouched + '"' in emitted,
                                    m["id"] + " unrelated unity include must remain: " + untouched)
        self.assertEqual(snapshot, (src.texts, src.hashes, src.closure))


if __name__ == "__main__":
    unittest.main()
