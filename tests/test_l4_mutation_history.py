"""L4: the real historical fixture plus the original mutation receipt judge.

No compiler or product mutation is executed. In-memory records are explicit unit
fixtures produced by mutate.make_record, never accepted CI evidence.
"""
import copy
import pathlib
import sys
import unittest
from unittest import mock
from types import SimpleNamespace

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mutate
import test_geo261_mutation_migration as migration


class MutationHistoryL4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = copy.deepcopy(mutate.MUTANTS)
        cls.source = mutate.Sources(mutate.ROOT)

    def run_history(self, rows):
        with mock.patch.object(mutate, "MUTANTS", rows):
            case = migration.LiveMutationAnchorMigration(
                "test_all_fifty_definitions_keep_live_or_retired_targets")
            case.test_all_fifty_definitions_keep_live_or_retired_targets()

    def reject(self, rows, cause, marker):
        with self.assertRaisesRegex(AssertionError, cause, msg=marker):
            self.run_history(rows)

    def changed(self, mid, **changes):
        rows = copy.deepcopy(self.original)
        next(m for m in rows if m["id"] == mid).update(changes)
        return rows

    def unused_id(self, prefix):
        occupied = {m["id"] for m in self.original}
        identity = prefix
        ordinal = 0
        while identity in occupied:
            ordinal += 1
            identity = prefix + "_" + str(ordinal)
        return identity

    def test_new_core_and_pf6_mutants_need_no_history_list_edit(self):
        core = dict(next(m for m in self.original if m["id"] == "M01"),
                    id=self.unused_id("L4_NEW_CORE_FIXTURE"))
        bridge = dict(next(m for m in self.original if m["id"] == "PF6_UNSELECTED_CREATES"),
                      id=self.unused_id("PF6_L4_NEW_BRIDGE_FIXTURE"))
        try:
            self.run_history(self.original + [core, bridge])
        except AssertionError as exc:
            self.fail("L4_MUTATION_ADDITIONS_NO_HISTORY_EDITS: " + str(exc))

    def test_historical_removal_still_rejected(self):
        self.reject([m for m in self.original if m["id"] != "M01"],
                    "L4_MUTATION_HISTORICAL_COHORT_COMPLETE|R360_ORIGINAL_123_OWNERS_UNCHANGED",
                    "L4_MUTATION_HISTORY_MISSING_REJECTED")

    def test_historical_owner_substitution_still_rejected(self):
        self.reject(self.changed("M01", file="current_geometry.c"),
                    "R360_ORIGINAL_123_OWNERS_UNCHANGED",
                    "L4_MUTATION_HISTORY_OWNER_REJECTED")

    def test_duplicate_id_still_rejected(self):
        self.reject(self.original + [copy.deepcopy(self.original[0])],
                    "R360_NATIVE_NO_DUPLICATE_IDS",
                    "L4_MUTATION_DUPLICATE_ID_REJECTED")

    def test_historical_bridge_judge_substitution_still_rejected(self):
        self.reject(self.changed("R09A_N01_ZERO_ID_REOPEN", tests=[]),
                    "R09A_N01_ZERO_ID_REOPEN exact behavioral judges",
                    "L4_MUTATION_HISTORY_JUDGE_REJECTED")

    def test_historical_bridge_demotion_still_rejected(self):
        rows = copy.deepcopy(self.original)
        next(m for m in rows if m["id"] == "M61").pop("binary")
        self.reject(rows, "NATIVE_BRIDGE_IDS_EXACT", "L4_MUTATION_HISTORY_BINARY_REJECTED")

    def test_unreviewed_retired_and_equivalent_exemptions_still_rejected(self):
        for exempt in ("retired", "equivalent"):
            with self.subTest(exempt=exempt):
                self.reject(self.changed("M01", **{exempt: "unreviewed fixture"}), "'M01'",
                            "L4_MUTATION_EXEMPTION_REJECTED")

    def test_pf6_historical_relative_order_still_pinned(self):
        rows = copy.deepcopy(self.original)
        indices = [i for i, m in enumerate(rows) if m["id"].startswith("PF6_")]
        rows[indices[0]], rows[indices[1]] = rows[indices[1]], rows[indices[0]]
        self.reject(rows, "PF6_NATIVE_IDS_IN_DECLARATION_ORDER", "L4_MUTATION_PF6_ORDER_REJECTED")

    def test_new_invalid_anchor_still_checked(self):
        new = dict(next(m for m in self.original if m["id"] == "M01"),
                   id=self.unused_id("L4_NEW_BAD_ANCHOR"), old="L4 no such anchor")
        self.reject(self.original + [new], "'run' != 'invalid'", "L4_MUTATION_NEW_ANCHOR_REJECTED")

    def test_new_without_receipt_is_unrun_in_original_judge(self):
        first = copy.deepcopy(next(m for m in self.original if m["id"] == "M01"))
        new = dict(first, id=self.unused_id("L4_NEW_RECEIPT_FIXTURE"))
        record = mutate.make_record(first, self.source, "killed", "synthetic unit fixture",
                                    "2026-12-02", "unit-oracle", killed_by=["unit.scene"])
        before = mutate.evaluate_table([first], {first["id"]: record}, self.source,
                                       "2026-12-02", "unit-oracle")
        self.assertEqual(0, mutate.exit_code(mutate.tally(before), True),
                         "L4_MUTATION_SYNTHETIC_RECORD_BASELINE")
        after = mutate.evaluate_table([first, new], {first["id"]: record}, self.source,
                                      "2026-12-02", "unit-oracle")
        self.assertIsNone(after[new["id"]], "L4_MUTATION_NEW_RECEIPT_UNRUN")
        self.assertEqual(1, mutate.exit_code(mutate.tally(after), True),
                         "L4_MUTATION_NEW_RECEIPT_REJECTED")
        # The formal judge additionally requires real execution provenance.
        # A unit-only killed record must never become a formal CI receipt.
        strict = mutate.evaluate_table([first, new], {first["id"]: record}, self.source,
                                       "2026-12-02", "unit-oracle", require_execution=True)
        self.assertIsNone(strict[new["id"]], "L4_MUTATION_STRICT_NEW_RECEIPT_UNRUN")
        self.assertEqual("stale", strict[first["id"]]["verdict"],
                         "L4_MUTATION_SYNTHETIC_RECORD_NOT_FORMAL")
        self.assertIn("missing execution receipt", strict[first["id"]]["stale_why"],
                      "L4_MUTATION_EXECUTION_PROVENANCE_REQUIRED")
        self.assertEqual(1, mutate.exit_code(mutate.tally(strict), True),
                         "L4_MUTATION_FORMAL_RECEIPT_REJECTED")

    def test_same_name_replacement_stales_original_receipt(self):
        first = copy.deepcopy(next(m for m in self.original if m["id"] == "M01"))
        record = mutate.make_record(first, self.source, "killed", "synthetic unit fixture",
                                    "2026-12-02", "unit-oracle", killed_by=["unit.scene"])
        changed = dict(first, new=first["new"] + " /* replacement */")
        result = mutate.effective_record(changed, record, self.source,
                                         "2026-12-02", "unit-oracle")
        self.assertEqual("stale", result["verdict"],
                         "L4_MUTATION_SAME_NAME_REPLACEMENT_STALE")
        self.assertEqual(1, mutate.exit_code(mutate.tally({first["id"]: result}), True),
                         "L4_MUTATION_SAME_NAME_REPLACEMENT_REJECTED")

    def test_frozen_seed_bytes_and_missing_git_are_fail_closed(self):
        reader = getattr(migration, "frozen_mutation_owners", None)
        self.assertTrue(callable(reader), "L4_MUTATION_FROZEN_HISTORY_READER_PRESENT")
        module = sys.modules[reader.__module__]
        for result, marker in (
            (SimpleNamespace(returncode=0, stdout=b"{}\n", stderr=b""),
             "L4_MUTATION_HISTORY_BYTES_PIN"),
            (SimpleNamespace(returncode=1, stdout=b"", stderr=b"missing blob"),
             "L4_MUTATION_HISTORY_UNAVAILABLE"),
        ):
            with self.subTest(marker=marker):
                with mock.patch.object(module.subprocess, "run", return_value=result):
                    with self.assertRaisesRegex(AssertionError, marker,
                                                msg="L4_MUTATION_SEED_TAMPER_REJECTED"):
                        reader(mutate.ROOT)


if __name__ == "__main__":
    unittest.main()
