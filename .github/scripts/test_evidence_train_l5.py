"""L5 synthetic Git fixtures; not product receipts or CI measurements.

Run from a trusted checkout. The original fixture adapter stays outside every
input repository. New API availability fails at a named assertion on base,
never at import/setup. Existing evidence_train tests remain unchanged.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("l5_original_train_tests",
                                            HERE / "test_evidence_train.py")
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)
git = baseline.git
canonical = baseline.canonical


class TrainL5Tests(unittest.TestCase):
    setUp = baseline.EvidenceTrainTests.setUp
    put_ref = baseline.EvidenceTrainTests.put_ref
    commit = baseline.EvidenceTrainTests.commit
    branch = baseline.EvidenceTrainTests.branch
    independent_heads = baseline.EvidenceTrainTests.independent_heads
    implementation = baseline.EvidenceTrainTests.implementation
    assemble = baseline.EvidenceTrainTests.assemble

    def inspector(self):
        tool, _ = self.implementation()
        method = getattr(tool, "inspect_merge", None)
        self.assertTrue(callable(method), "L5_MERGE_INSPECTION_AVAILABLE")
        return tool, method

    def conflicting_heads(self):
        self.branch("left")
        (self.repo / "shared.txt").write_text("left input\n")
        left = self.commit("left source edit")
        self.branch("right")
        (self.repo / "shared.txt").write_text("right input\n")
        right = self.commit("right source edit")
        return left, right

    def test_clean_merge_report_has_no_resolutions(self):
        tool, inspect = self.inspector()
        self.branch("clean-left")
        (self.repo / "left.txt").write_text("left\n")
        left = self.commit("left")
        self.branch("clean-right")
        (self.repo / "right.txt").write_text("right\n")
        right = self.commit("right")
        before = git(self.repo, "show-ref").stdout
        status = git(self.repo, "status", "--porcelain=v1", "-z").stdout
        result = inspect(self.repo, left, right)
        self.assertTrue(result["clean"], "L5_CLEAN_GIT_MERGE")
        self.assertEqual(result["conflicts"], [], "L5_CLEAN_GIT_MERGE")
        self.assertEqual(result["resolved_conflicts"], [], "L5_NO_AUTOMATIC_RESOLUTIONS")
        self.assertEqual(git(self.repo, "show-ref").stdout, before, "L5_NO_SOURCE_REFS_WRITTEN")
        self.assertEqual(git(self.repo, "status", "--porcelain=v1", "-z").stdout,
                         status, "L5_NO_SOURCE_WORKTREE_WRITTEN")
        self.assertEqual(git(self.repo, "show", result["tree"] + ":left.txt").stdout, b"left\n")
        self.assertEqual(git(self.repo, "show", result["tree"] + ":right.txt").stdout, b"right\n")

    def test_conflict_report_keeps_three_blob_ids_and_hunk(self):
        tool, inspect = self.inspector()
        left, right = self.conflicting_heads()
        result = inspect(self.repo, left, right)
        self.assertFalse(result["clean"], "L5_SOURCE_CONFLICT_NOT_RESOLVED")
        row = next(row for row in result["conflicts"] if row["path"] == "shared.txt")
        for side, revision in (("base", self.main), ("previous", left), ("incoming", right)):
            expected = git(self.repo, "rev-parse", revision + ":shared.txt").stdout.decode().strip()
            self.assertEqual(row[side]["oid"], expected, "L5_THREE_SIDE_BLOB_IDS")
        self.assertTrue(row["blocks"], "L5_CONFLICT_BLOCKS")
        text = "".join(block["text"] for block in row["blocks"])
        for original in ("base", "left input", "right input"):
            self.assertIn(original, text, "L5_CONFLICT_BLOCKS_KEEP_ALL_SIDES")
        self.assertEqual(result["resolved_conflicts"], [], "L5_NO_AUTOMATIC_RESOLUTIONS")

    def test_conflict_after_preview_limit_still_reports_its_hunk(self):
        tool, inspect = self.inspector()
        padding = "unchanged padding 0123456789\n" * 8000
        (self.repo / "late.txt").write_text(padding + "original tail\n")
        self.main = self.commit("large common source")
        self.branch("late-left")
        (self.repo / "late.txt").write_text(padding + "LEFT late change\n")
        left = self.commit("late left change")
        self.branch("late-right")
        (self.repo / "late.txt").write_text(padding + "RIGHT late change\n")
        right = self.commit("late right change")
        result = inspect(self.repo, left, right)
        row = next(row for row in result["conflicts"] if row["path"] == "late.txt")
        self.assertTrue(row["blocks"], "L5_LATE_CONFLICT_BLOCK")
        self.assertGreater(row["blocks"][0]["start_line"], 8000, "L5_LATE_CONFLICT_BLOCK")
        for text in ("original tail", "LEFT late change", "RIGHT late change"):
            self.assertIn(text, row["blocks"][0]["text"], "L5_LATE_CONFLICT_ALL_SIDES")
        self.assertTrue(row["text_truncated"], "L5_CONFLICT_PREVIEW_BOUND")
        self.assertLessEqual(len(row["preview"].encode("utf-8")), 65536, "L5_CONFLICT_PREVIEW_BOUND")

    def test_source_conflict_exception_carries_report(self):
        tool, _ = self.implementation()
        left, right = self.conflicting_heads()
        with self.assertRaisesRegex(ValueError, "SOURCE_CONFLICT") as caught:
            tool.merge_source(self.repo, left, right)
        report = getattr(caught.exception, "inspection", None)
        self.assertIsInstance(report, dict, "L5_CONFLICT_EXCEPTION_REPORT")
        self.assertEqual([row["path"] for row in report["conflicts"]],
                         ["shared.txt"], "L5_CONFLICT_EXCEPTION_REPORT")

    def test_source_conflict_still_publishes_nothing(self):
        left, right = self.conflicting_heads()
        with self.assertRaisesRegex(ValueError, "SOURCE_CONFLICT"):
            self.assemble([left, right])
        self.assertFalse(self.output.exists(), "L5_CONFLICT_NO_PUBLICATION")

    def test_changed_refs_are_reported_without_picking_a_side(self):
        tool, inspect = self.inspector()
        left, right = self.independent_heads()
        result = inspect(self.repo, left, right)
        self.assertFalse(result["clean"], "L5_REFS_CONFLICT_NOT_PICKED")
        row = next(row for row in result["conflicts"]
                   if row["path"] == baseline.STORE + "/refs/A.json")
        self.assertNotEqual(row["previous"]["oid"], row["incoming"]["oid"],
                            "L5_REFS_CONFLICT_NOT_PICKED")
        self.assertEqual(result["resolved_conflicts"], [], "L5_REFS_CONFLICT_NOT_PICKED")

    def test_custom_union_attribute_is_rejected(self):
        tool, inspect = self.inspector()
        self.branch("attribute")
        (self.repo / ".gitattributes").write_text("shared.txt merge=union\n")
        head = self.commit("custom merge attribute")
        with self.assertRaisesRegex(ValueError, "ATTRIBUTES"):
            inspect(self.repo, self.main, head)

    def test_binary_conflict_has_original_blob_ids(self):
        tool, inspect = self.inspector()
        (self.repo / "binary.dat").write_bytes(b"base\0data")
        self.main = self.commit("binary base")
        self.branch("binary-left")
        (self.repo / "binary.dat").write_bytes(b"left\0data")
        left = self.commit("binary left")
        self.branch("binary-right")
        (self.repo / "binary.dat").write_bytes(b"right\0data")
        right = self.commit("binary right")
        result = inspect(self.repo, left, right)
        row = next(row for row in result["conflicts"] if row["path"] == "binary.dat")
        self.assertFalse(result["clean"], "L5_BINARY_CONFLICT_NOT_RESOLVED")
        self.assertEqual(row["preview_kind"], "binary-or-no-merged-path",
                         "L5_BINARY_CONFLICT_NOT_RESOLVED")
        self.assertTrue(all(row[side] for side in ("base", "previous", "incoming")),
                        "L5_BINARY_THREE_SIDE_BLOBS")

    def test_trace_preserves_each_member_head_and_path_union(self):
        left, right = self.independent_heads()
        result = self.assemble([left, right])
        trace = result.get("source_trace")
        self.assertIsInstance(trace, dict, "L5_MEMBER_PATH_TRACE")
        self.assertEqual(trace["comparison"], "path-set-only", "L5_TRACE_NOT_BYTE_PROOF")
        self.assertFalse(trace["content_equivalence_proved"], "L5_TRACE_NOT_BYTE_PROOF")
        self.assertEqual(trace["member_path_union"], ["left.txt", "right.txt"],
                         "L5_MEMBER_PATH_TRACE")
        self.assertEqual(trace["prefix_changed_paths"], ["left.txt", "right.txt"],
                         "L5_MEMBER_PATH_TRACE")
        self.assertEqual([row["head"] for row in trace["members"]], [left, right],
                         "L5_MEMBER_HEAD_TRACE")
        for prefix, member in zip(result["prefixes"], (left, right)):
            actual = git(self.output / "repo", "show", "-s", "--format=%P",
                         prefix["head"]).stdout.decode().split()
            self.assertIn(member, actual, "L5_REAL_MERGE_PARENT")
            self.assertIn("source_trace", prefix, "L5_EVERY_PREFIX_TRACE")

    def test_clean_overlapping_edits_are_reported_and_both_retained(self):
        (self.repo / "many.txt").write_text("".join("line %d\n" % i for i in range(80)))
        self.main = self.commit("separated lines")
        self.branch("overlap-left")
        original = (self.repo / "many.txt").read_text()
        (self.repo / "many.txt").write_text(original.replace("line 0\n", "LEFT\n"))
        left = self.commit("edit first line")
        self.branch("overlap-right")
        (self.repo / "many.txt").write_text(original.replace("line 79\n", "RIGHT\n"))
        right = self.commit("edit last line")
        result = self.assemble([left, right])
        trace = result.get("source_trace")
        self.assertIsInstance(trace, dict, "L5_OVERLAPPING_PATH_TRACE")
        self.assertEqual(trace["overlaps"], [{"path": "many.txt", "prs": [1, 2]}],
                         "L5_OVERLAPPING_PATH_TRACE")
        raw = git(self.output / "repo", "show", result["final_head"] + ":many.txt").stdout
        self.assertIn(b"LEFT\n", raw, "L5_GIT_RETAINS_BOTH_CLEAN_EDITS")
        self.assertIn(b"RIGHT\n", raw, "L5_GIT_RETAINS_BOTH_CLEAN_EDITS")

    def test_cancelled_member_change_is_visible_as_absent_path(self):
        self.branch("edit")
        (self.repo / "shared.txt").write_text("changed\n")
        left = self.commit("member changes a line")
        self.branch("undo", left)
        (self.repo / "shared.txt").write_text("base\n")
        right = self.commit("later member cancels earlier edit")
        result = self.assemble([left, right])
        trace = result.get("source_trace")
        self.assertIsInstance(trace, dict, "L5_CANCELLED_CHANGE_REPORTED")
        self.assertEqual(trace["absent_paths"], ["shared.txt"], "L5_CANCELLED_CHANGE_REPORTED")
        self.assertFalse(trace["same_path_set"], "L5_CANCELLED_CHANGE_REPORTED")
        self.assertFalse(trace["content_equivalence_proved"], "L5_TRACE_NOT_BYTE_PROOF")

    def test_pending_native_and_canvas_are_data_only_work_list(self):
        tool, _ = self.implementation()
        scan = getattr(tool, "measurement_declarations", None)
        self.assertTrue(callable(scan), "L5_MEASUREMENT_DECLARATIONS_AVAILABLE")
        declarations = {
            "tests/suites.d/unittest__new_suite.json": {
                "schema": "geometry-native-suite/1", "name": "unittest:new_suite",
                "expected": {"mode": "pending-ci-census"}},
            "geometry-web/cdp_sections.d/P999.json": {
                "schema": "geometry-canvas-section/1", "id": "P999",
                "execution": {"kind": "module"}, "cost": None},
            "geometry-web/cdp_sections.d/P1.json": {
                "schema": "geometry-canvas-section/1", "id": "P1",
                "execution": {"kind": "legacy"}, "cost": None},
        }
        for relative, value in declarations.items():
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(canonical(value))
        # Branch-owned Python must never be imported by this declaration scan.
        path = self.repo / "tests/native_registry.py"
        path.write_text("raise RuntimeError('branch code must not execute')\n")
        revision = self.commit("synthetic pending declarations")
        result = scan(self.repo, revision)
        self.assertEqual([row["name"] for row in result["native_suites"]],
                         ["unittest:new_suite"], "L5_PENDING_NATIVE_REPORTED")
        self.assertIn("pending-ci-census", result["native_suites"][0]["reasons"],
                      "L5_PENDING_NATIVE_REPORTED")
        self.assertEqual([row["id"] for row in result["canvas_sections"]], ["P999"],
                         "L5_PENDING_CANVAS_NOT_LEGACY")
        self.assertEqual(result["formal_registry_validation"], "未驗",
                         "L5_DECLARATIONS_NOT_FORMAL_VALIDATION")

    def test_unknown_declaration_cannot_be_called_verified(self):
        tool, _ = self.implementation()
        scan = getattr(tool, "measurement_declarations", None)
        self.assertTrue(callable(scan), "L5_MEASUREMENT_DECLARATIONS_AVAILABLE")
        path = self.repo / "tests/suites.d/bad.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"schema":"unknown"}\n')
        result = scan(self.repo, self.commit("unknown declaration"))
        self.assertEqual([row["path"] for row in result["unknown_declarations"]],
                         ["tests/suites.d/bad.json"], "L5_UNKNOWN_DECLARATION_REPORTED")
        self.assertEqual(result["formal_registry_validation"], "未驗",
                         "L5_UNKNOWN_DECLARATION_NOT_VERIFIED")

    def test_every_prefix_has_rerun_plan_without_merge_approval(self):
        result = self.assemble(self.independent_heads())
        for prefix in result["prefixes"]:
            plan = prefix.get("rerun_plan")
            self.assertIsInstance(plan, dict, "L5_EVERY_PREFIX_RERUN_PLAN")
            self.assertEqual(plan["mutation_ids"], prefix["mutations"]["rerun_ids"],
                             "L5_RERUN_IDS_MATCH_ORIGINAL_JUDGE")
            self.assertFalse(plan["partial_results_may_be_combined"], "L5_NO_PARTIAL_RUN_COMBINATION")
            self.assertTrue(plan["integration_and_independent_review_required"],
                            "L5_RERUN_PLAN_IS_NOT_APPROVAL")
        self.assertFalse(result["merge_ready"], "L5_RERUN_PLAN_IS_NOT_APPROVAL")
        self.assertTrue(result["review_required"], "L5_RERUN_PLAN_IS_NOT_APPROVAL")

    def migration_assembler(self):
        import inspect
        tool, patches = self.implementation()
        self.assertIn("original_heads", inspect.signature(tool.assemble).parameters,
                      "L5_ORIGINAL_HEADS_API")
        return tool, patches

    def prepare_migration(self, original, name):
        self.branch(name, original)
        tool, _ = self.implementation()
        result = tool.run_adapter(self.adapter, "migrate", self.repo)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return self.commit("synthetic official migration adapter")

    def test_migrated_heads_keep_original_as_direct_merge_parent(self):
        tool, patches = self.migration_assembler()
        left, right = self.independent_heads()
        prepared_left = self.prepare_migration(left, "prepared-left")
        prepared_right = self.prepare_migration(right, "prepared-right")
        with patches:
            result = tool.assemble(self.repo, self.main,
                                   [(1, prepared_left), (2, prepared_right)], self.output,
                                   original_heads={1: left, 2: right})
        for row, original, prepared in zip(result["prefixes"], (left, right),
                                           (prepared_left, prepared_right)):
            parents = git(self.output / "repo", "show", "-s", "--format=%P",
                          row["head"]).stdout.decode().split()
            self.assertIn(original, parents, "L5_ORIGINAL_HEAD_DIRECT_PARENT")
            self.assertIn(prepared, parents, "L5_MIGRATION_HEAD_DIRECT_PARENT")
            self.assertEqual(row["pr_head"], original, "L5_ORIGINAL_HEAD_TRACE")
            self.assertEqual(row["prepared_head"], prepared, "L5_PREPARED_HEAD_TRACE")
            self.assertTrue(row["strict_clean_merge"], "L5_PREPARED_MERGE_MUST_BE_CLEAN")
        self.assertEqual([row["head"] for row in result["members"]], [left, right],
                         "L5_ORIGINAL_HEAD_TRACE")

    def test_migration_commit_cannot_change_source(self):
        tool, patches = self.migration_assembler()
        self.branch("original")
        (self.repo / "feature.txt").write_text("feature\n")
        original = self.commit("original")
        (self.repo / "feature.txt").write_text("hidden source change\n")
        prepared = self.commit("not a migration")
        with patches, self.assertRaisesRegex(
                ValueError, "MIGRATION_SCOPE", msg="L5_MIGRATION_SCOPE_REQUIRED"):
            tool.assemble(self.repo, self.main, [(1, prepared)], self.output,
                          original_heads={1: original})
        self.assertFalse(self.output.exists(), "L5_MIGRATION_SCOPE_NO_PUBLICATION")

    def test_migration_commit_must_have_original_as_only_direct_parent(self):
        tool, patches = self.migration_assembler()
        self.branch("original")
        original = self.main
        (self.repo / "one.txt").write_text("first\n")
        self.commit("intervening commit")
        (self.repo / "two.txt").write_text("second\n")
        prepared = self.commit("two hops")
        with patches, self.assertRaisesRegex(ValueError, "MIGRATION_PARENT"):
            tool.assemble(self.repo, self.main, [(1, prepared)], self.output,
                          original_heads={1: original})
        self.assertFalse(self.output.exists(), "L5_MIGRATION_PARENT_NO_PUBLICATION")

    def test_original_mapping_must_exactly_cover_prs(self):
        tool, patches = self.migration_assembler()
        left, right = self.independent_heads()
        with patches, self.assertRaisesRegex(ValueError, "ORIGINAL_HEADS"):
            tool.assemble(self.repo, self.main, [(1, left), (2, right)], self.output,
                          original_heads={1: left})
        self.assertFalse(self.output.exists(), "L5_ORIGINAL_MAPPING_NO_PUBLICATION")

    def test_strict_mode_refuses_even_evidence_only_git_conflict(self):
        tool, patches = self.migration_assembler()
        left, right = self.independent_heads()
        with patches, self.assertRaisesRegex(
                ValueError, "MIGRATED_MERGE_CONFLICT",
                msg="L5_STRICT_REFS_NEVER_PICK_SIDE") as caught:
            tool.assemble(self.repo, self.main, [(1, left), (2, right)], self.output,
                          original_heads={1: left, 2: right})
        inspection = caught.exception.inspection
        self.assertIn(baseline.STORE + "/refs/A.json",
                      [row["path"] for row in inspection["conflicts"]],
                      "L5_STRICT_REFS_NEVER_PICK_SIDE")
        self.assertFalse(self.output.exists(), "L5_STRICT_REFS_NO_PUBLICATION")


if __name__ == "__main__":
    unittest.main()
