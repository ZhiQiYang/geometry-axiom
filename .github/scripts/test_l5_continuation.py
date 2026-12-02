"""Synthetic L5 orchestration tests; no remote writes or production receipts."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
import urllib.error

import test_evidence_train as fixture

HERE = Path(__file__).resolve().parent
TOOL = HERE / "l5_continuation.py"
WORKFLOW = HERE.parent / "workflows" / "l5-continuation.yml"


class ContinuationTests(unittest.TestCase):
    def require_tool(self, marker):
        self.assertTrue(TOOL.is_file(), marker)
        spec = importlib.util.spec_from_file_location("_l5_continuation_under_test", TOOL)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        return tool

    def synthetic_repo(self, tool):
        data = fixture.EvidenceTrainTests("test_independent_receipts_union_is_immutable")
        data.setUp()
        self.addCleanup(data.doCleanups)
        replacement = mock.patch.multiple(tool.train, RECORDS_TOOL=data.adapter,
                                          ARCHITECTURE_TOOL=data.adapter)
        replacement.start()
        self.addCleanup(replacement.stop)
        return data

    def snapshot(self, tool, main="a" * 40, heads=None):
        heads = heads or ["b" * 40]
        return {"schema": tool.SCHEMA, "repository": tool.REPOSITORY, "main": main,
                "prs": [{"number": index, "head": head, "ref": "fixture/pr-" + str(index),
                         "head_repo": tool.REPOSITORY, "base_ref": "main", "state": "open",
                         "draft": False} for index, head in enumerate(heads, 1)]}

    def authorized(self, tool, main="a" * 40):
        return {"GITHUB_REPOSITORY": tool.REPOSITORY, "GITHUB_REPOSITORY_OWNER_ID": "59477728",
                "GITHUB_ACTOR": "ZhiQiYang", "GITHUB_TRIGGERING_ACTOR": "ZhiQiYang",
                "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main",
                "GITHUB_SHA": main,
                "GITHUB_WORKFLOW_REF": tool.REPOSITORY +
                    "/.github/workflows/l5-continuation.yml@refs/heads/main"}

    def package(self, tool, snapshot):
        new, tree = "c" * 40, "d" * 40
        old = snapshot["prs"][0]["head"]
        expected = {"new": new, "tree": tree, "target": "fixture/pr-1", "old": old,
                    "migrations": [], "prefixes": [{"head": new, "tree": tree,
                                                     "parents": [snapshot["main"], old]}]}
        package = {"schema": tool.PACKAGE_SCHEMA, "repository": tool.REPOSITORY,
                   "main": snapshot["main"], "mode": "resume", "numbers": [1], "run_id": "12-1",
                   "merge_ready": False, "review_required": True, **copy.deepcopy(expected)}
        return package, expected

    def write_package(self, tool, folder, snapshot, package):
        packages = folder / "packages"
        (packages / "1").mkdir(parents=True)
        tool.save_json(packages / "1" / "package.json", package)
        tool.save_json(packages / "index.json", {
            "schema": "geometry-l5-index/1", "snapshot": snapshot, "mode": "resume",
            "selection": "1", "run_id": "12-1",
            "accepted": [{"directory": "1", "numbers": [1], "new": package["new"]}], "refused": []})
        return packages

    def test_prepare_and_independent_replay_preserve_head_tree_and_parents(self):
        tool = self.require_tool("L5_PREPARE_REPLAY_EXACT")
        data = self.synthetic_repo(tool)
        left, _ = data.independent_heads()
        snapshot = self.snapshot(tool, data.main, [left])
        original = data.snapshot_source()
        package = tool.prepare_one(data.repo, snapshot, [1], "resume", data.output, "12-1")
        stage = data.folder / "replay"
        stage.mkdir()
        expected = tool.replay_data(data.repo, snapshot, [1], "resume", "12-1", stage / "repo", stage)
        tool.verify_package(package, expected, snapshot, [1], "resume", "12-1")
        self.assertEqual(package["new"], expected["new"], "L5_PREPARE_REPLAY_EXACT")
        self.assertEqual(package["tree"], expected["tree"], "L5_PREPARE_REPLAY_EXACT")
        self.assertIn(left, expected["prefixes"][0]["parents"], "L5_ORIGINAL_MEMBER_PARENT")
        self.assertTrue((data.output / "candidate.bundle").is_file(), "L5_CANDIDATE_BUNDLE")
        self.assertEqual(data.snapshot_source(), original, "L5_SOURCE_REPO_UNCHANGED")

    def test_ordered_train_keeps_every_member_as_merge_parent(self):
        tool = self.require_tool("L5_ORDERED_TRAIN_PARENTS")
        data = self.synthetic_repo(tool)
        left, right = data.independent_heads()
        snapshot = self.snapshot(tool, data.main, [left, right])
        package = tool.prepare_one(data.repo, snapshot, [2, 1], "train", data.output, "12-1")
        self.assertEqual(package["numbers"], [2, 1], "L5_ORDERED_TRAIN_PARENTS")
        for prefix, head in zip(package["prefixes"], (right, left)):
            self.assertIn(head, prefix["parents"], "L5_ORDERED_TRAIN_PARENTS")
        self.assertTrue(package["target"].startswith("l5/train/12-1-"), "L5_TRAIN_FIXED_PREFIX")
        self.assertFalse(package["merge_ready"], "L5_NO_MERGE_APPROVAL")

    def test_changed_protected_main_file_blocks_resume(self):
        tool = self.require_tool("L5_PROTECTED_MAIN_IMPORT")
        data = self.synthetic_repo(tool)
        left, _ = data.independent_heads()
        data.branch("new-main")
        path = data.repo / ".github" / "workflows" / "fixture.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("name: synthetic fixture\n")
        new_main = data.commit("main-only protected change")
        snapshot = self.snapshot(tool, new_main, [left])
        with self.assertRaisesRegex(ValueError, "L5_PROTECTED", msg="L5_PROTECTED_MAIN_IMPORT"):
            tool.prepare_one(data.repo, snapshot, [1], "resume", data.output, "12-1")
        self.assertFalse(data.output.exists(), "L5_PROTECTED_NO_PUBLICATION")

    def test_source_conflict_produces_report_without_candidate(self):
        tool = self.require_tool("L5_CONFLICT_ZERO_PUBLICATION")
        data = self.synthetic_repo(tool)
        data.branch("left")
        (data.repo / "shared.txt").write_text("left conflict\n")
        left = data.commit("left source conflict")
        data.branch("right")
        (data.repo / "shared.txt").write_text("right conflict\n")
        right = data.commit("right source conflict")
        snapshot = self.snapshot(tool, data.main, [left, right])
        with mock.patch.object(tool, "api") as remote:
            result = tool.prepare(data.repo, snapshot, "1,2", "train", data.output, "12-1")
        self.assertEqual(result["accepted"], [], "L5_CONFLICT_ZERO_PUBLICATION")
        self.assertEqual(len(result["refused"]), 1, "L5_CONFLICT_ZERO_PUBLICATION")
        self.assertFalse((data.output / "train").exists(), "L5_CONFLICT_ZERO_PUBLICATION")
        remote.assert_not_called()

    def test_owner_and_rerun_actor_are_both_required(self):
        tool = self.require_tool("L5_OWNER_AND_RERUN")
        good = self.authorized(tool)
        tool.authorize(good, "a" * 40)
        for key in ("GITHUB_ACTOR", "GITHUB_TRIGGERING_ACTOR", "GITHUB_REPOSITORY_OWNER_ID",
                    "GITHUB_REPOSITORY", "GITHUB_EVENT_NAME", "GITHUB_REF",
                    "GITHUB_WORKFLOW_REF", "GITHUB_SHA"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "L5_OWNER",
                                                              msg="L5_OWNER_AND_RERUN"):
                tool.authorize({**good, key: "not-authorized"}, "a" * 40)

    def test_fork_is_rejected_before_assembly(self):
        tool = self.require_tool("L5_NO_FORK")
        snapshot = self.snapshot(tool)
        snapshot["prs"][0]["head_repo"] = "someone/geometry-axiom"
        with self.assertRaisesRegex(ValueError, "L5_FORK", msg="L5_NO_FORK"):
            tool.ordered_members(snapshot, [1])

    def test_main_and_unsafe_branch_names_are_rejected(self):
        tool = self.require_tool("L5_NO_MAIN_TARGET")
        for name in ("main", "MAIN", "../main", "a//b", "x.lock", "-option", "x;false", "a/.hidden"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "L5_TARGET",
                                                               msg="L5_NO_MAIN_TARGET"):
                tool.branch(name)
        self.assertEqual(tool.branch("claude/fixture-1"), "claude/fixture-1", "L5_VALID_TARGET")

    def test_resume_api_explicitly_disables_force(self):
        tool = self.require_tool("L5_NO_FORCE_UPDATE")
        package = {"mode": "resume", "target": "fixture/pr-1", "old": "b" * 40, "new": "c" * 40}
        def answer(path, token, method, body):
            value = body.get("variables", {}).get("input", {})
            return {"data": {"updateRefs": {"clientMutationId": value.get("clientMutationId")}}}
        with mock.patch.object(tool, "api", side_effect=answer) as remote:
            result = tool.publish_ref(package, "synthetic-token")
        self.assertTrue(result["published"], "L5_NO_FORCE_UPDATE")
        self.assertEqual(remote.call_args.args[0], "/graphql", "L5_NO_FORCE_UPDATE")
        self.assertEqual(remote.call_args.args[2], "POST", "L5_NO_FORCE_UPDATE")
        updates = remote.call_args.args[3]["variables"]["input"]["refUpdates"]
        self.assertEqual(len(updates), 1, "L5_NO_FORCE_UPDATE")
        self.assertIs(updates[0]["force"], False, "L5_NO_FORCE_UPDATE")
        self.assertEqual(updates[0]["beforeOid"], package["old"], "L5_NO_FORCE_UPDATE")

    def test_train_uses_create_only_and_existing_ref_rejects(self):
        tool = self.require_tool("L5_CREATE_ONLY")
        package = {"mode": "train", "target": "l5/train/12-1-aaaaaaaaaaaa", "new": "c" * 40}
        error = urllib.error.HTTPError("https://example.invalid", 422, "already exists", {}, None)
        with mock.patch.object(tool, "api", side_effect=error) as remote:
            result = tool.publish_ref(package, "synthetic-token")
        self.assertEqual(remote.call_args.args[0], "/git/refs", "L5_CREATE_ONLY")
        self.assertEqual(remote.call_args.args[2], "POST", "L5_CREATE_ONLY")
        self.assertNotIn("force", remote.call_args.args[3], "L5_CREATE_ONLY")
        self.assertIs(result["published"], False, "L5_CREATE_ONLY")
        self.assertEqual(result["outcome"], "rejected", "L5_CREATE_ONLY")

    def test_publication_network_loss_is_unknown(self):
        tool = self.require_tool("L5_UNKNOWN_PUBLICATION")
        package = {"mode": "resume", "target": "fixture/pr-1", "old": "b" * 40, "new": "c" * 40}
        for error in (OSError("synthetic connection lost"),
                      urllib.error.HTTPError("https://example.invalid", 500, "server error", {}, None)):
            with self.subTest(error=type(error).__name__), mock.patch.object(tool, "api", side_effect=error):
                result = tool.publish_ref(package, "synthetic-token")
            self.assertIsNone(result["published"], "L5_UNKNOWN_PUBLICATION")
            self.assertEqual(result["outcome"], "unknown", "L5_UNKNOWN_PUBLICATION")

    def test_main_head_and_complete_census_drift_reject(self):
        tool = self.require_tool("L5_SNAPSHOT_DRIFT")
        before = self.snapshot(tool, heads=["b" * 40, "c" * 40])
        mutations = []
        main = copy.deepcopy(before)
        main["main"] = "d" * 40
        mutations.append(main)
        for key, value in (("head", "d" * 40), ("ref", "different"),
                           ("head_repo", "someone/fork"), ("base_ref", "different")):
            after = copy.deepcopy(before)
            after["prs"][1][key] = value
            mutations.append(after)
        fewer = copy.deepcopy(before)
        fewer["prs"].pop()
        mutations.append(fewer)
        for index, after in enumerate(mutations):
            with self.subTest(case=index), self.assertRaisesRegex(ValueError, "L5_DRIFT",
                                                                 msg="L5_SNAPSHOT_DRIFT"):
                tool.snapshot_matches(before, after, [1])

    def test_selected_parameters_reject_injection_boolean_duplicates(self):
        tool = self.require_tool("L5_SELECTION_STRICT")
        snapshot = self.snapshot(tool)
        for value in (True, "1;echo bad", "1\n", "1,1", "0", "-1", "2", " 1"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "L5_SELECTION",
                                                                  msg="L5_SELECTION_STRICT"):
                tool.selected(value, snapshot)
        with self.assertRaisesRegex(ValueError, "L5_ORDER", msg="L5_TRAIN_EXPLICIT_ORDER"):
            tool.selected("all", snapshot, "train")

    def test_snapshot_boolean_pr_number_is_rejected(self):
        tool = self.require_tool("L5_PR_NUMBER_EXACT_INT")
        snapshot = self.snapshot(tool)
        snapshot["prs"][0]["number"] = True
        with self.assertRaisesRegex(ValueError, "L5_SNAPSHOT", msg="L5_PR_NUMBER_EXACT_INT"):
            tool.validate_snapshot(snapshot)

    def test_artifact_forged_tree_head_parents_or_target_reject(self):
        tool = self.require_tool("L5_ARTIFACT_REPLAY")
        snapshot = self.snapshot(tool)
        package, expected = self.package(tool, snapshot)
        tool.verify_package(package, expected, snapshot, [1], "resume", "12-1")
        for key in ("tree", "new", "target", "old"):
            mutated = copy.deepcopy(package)
            mutated[key] = "e" * 40
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "L5_REPLAY",
                                                              msg="L5_ARTIFACT_REPLAY"):
                tool.verify_package(mutated, expected, snapshot, [1], "resume", "12-1")
        mutated = copy.deepcopy(package)
        mutated["prefixes"][0]["parents"] = ["e" * 40]
        with self.assertRaisesRegex(ValueError, "L5_REPLAY", msg="L5_ARTIFACT_REPLAY"):
            tool.verify_package(mutated, expected, snapshot, [1], "resume", "12-1")

    def test_artifact_cannot_claim_merge_approval(self):
        tool = self.require_tool("L5_NO_MERGE_APPROVAL")
        snapshot = self.snapshot(tool)
        package, expected = self.package(tool, snapshot)
        for key, value in (("merge_ready", True), ("review_required", False)):
            mutated = {**package, key: value}
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "L5_PACKAGE",
                                                              msg="L5_NO_MERGE_APPROVAL"):
                tool.verify_package(mutated, expected, snapshot, [1], "resume", "12-1")

    def test_non_object_prefix_is_a_named_rejection(self):
        tool = self.require_tool("L5_PREFIX_TYPE_REJECTION")
        snapshot = self.snapshot(tool)
        package, expected = self.package(tool, snapshot)
        for prefix in (None, [], "not an object", True):
            mutated = {**package, "prefixes": [prefix]}
            failure = None
            try:
                tool.verify_package(mutated, expected, snapshot, [1], "resume", "12-1")
            except Exception as error:
                failure = error
            with self.subTest(prefix=prefix):
                self.assertIsInstance(failure, ValueError, "L5_PREFIX_TYPE_REJECTION")
                self.assertIn("L5_REPLAY", str(failure), "L5_PREFIX_TYPE_REJECTION")

    def test_malformed_prefix_preserves_prior_publication_and_unattempted_groups(self):
        tool = self.require_tool("L5_PARTIAL_MALFORMED_ARTIFACT")
        snapshot = self.snapshot(tool, heads=["b" * 40, "e" * 40, "f" * 40])
        package1, expected1 = self.package(tool, snapshot)
        expected2 = {"new": "1" * 40, "tree": "2" * 40, "target": "fixture/pr-2", "old": "e" * 40,
                     "migrations": [], "prefixes": [{"head": "1" * 40, "tree": "2" * 40,
                                                     "parents": [snapshot["main"], "e" * 40]}]}
        package2 = {**package1, **copy.deepcopy(expected2), "numbers": [2], "prefixes": [None]}
        updated = copy.deepcopy(snapshot)
        updated["prs"][0]["head"] = expected1["new"]
        outcome = {"published": True, "target": expected1["target"],
                   "head": expected1["new"], "outcome": "accepted"}
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            for number, package in ((1, package1), (2, package2)):
                tool.save_json(folder / str(number) / "package.json", package)
            accepted = [{"directory": str(number), "numbers": [number], "new": head}
                        for number, head in ((1, expected1["new"]), (2, expected2["new"]), (3, "3" * 40))]
            tool.save_json(folder / "index.json", self.publication_index(tool, snapshot, accepted, []))
            result, unexpected = None, None
            with mock.patch.dict(os.environ, self.authorized(tool), clear=True), \
                    mock.patch.object(tool, "capture", side_effect=[snapshot, snapshot, updated]), \
                    mock.patch.object(tool, "replay_data", side_effect=[expected1, expected2]), \
                    mock.patch.object(tool, "upload_objects") as upload, \
                    mock.patch.object(tool, "publish_ref", return_value=outcome) as publish:
                try:
                    result = tool.publish(folder, snapshot, "all", "resume", "12-1", folder, "synthetic-token")
                except Exception as error:
                    unexpected = error
            self.assertIsNone(unexpected, "L5_PARTIAL_MALFORMED_ARTIFACT: " + str(unexpected))
            self.assertFalse(result["ok"], "L5_PARTIAL_MALFORMED_ARTIFACT")
            self.assertEqual(result["published"], [outcome], "L5_PARTIAL_MALFORMED_ARTIFACT")
            self.assertTrue(result["partial_publication"], "L5_PARTIAL_MALFORMED_ARTIFACT")
            self.assertEqual(result["failed_numbers"], [2], "L5_PARTIAL_MALFORMED_ARTIFACT")
            self.assertEqual(result["not_attempted"], [[3]], "L5_PARTIAL_MALFORMED_ARTIFACT")
            upload.assert_called_once()
            publish.assert_called_once()

    def test_malformed_publication_response_has_unknown_outcome(self):
        tool = self.require_tool("L5_MALFORMED_PUBLICATION_UNKNOWN")
        # REST create-ref shape remains covered; atomic resume has a separate
        # no-errors/request-binding contract in the hardening suite.
        package = {"mode": "train", "target": "fixture/pr-1", "new": "c" * 40}
        for value in (None, [], "not an object", True):
            result, unexpected = None, None
            with mock.patch.object(tool, "api", return_value={"object": value}):
                try:
                    result = tool.publish_ref(package, "synthetic-token")
                except Exception as error:
                    unexpected = error
            with self.subTest(value=value):
                self.assertIsNone(unexpected, "L5_MALFORMED_PUBLICATION_UNKNOWN: " + str(unexpected))
                self.assertIsNone(result["published"], "L5_MALFORMED_PUBLICATION_UNKNOWN")
                self.assertEqual(result["outcome"], "unknown", "L5_MALFORMED_PUBLICATION_UNKNOWN")

    def test_symlink_collection_refuses_before_output_exists(self):
        tool = self.require_tool("L5_COLLECT_REGULAR_ONLY")
        snapshot = self.snapshot(tool)
        with tempfile.TemporaryDirectory(prefix="l5-collect-fixture-") as folder:
            folder = Path(folder)
            incoming = folder / "incoming"
            incoming.mkdir()
            tool.save_json(incoming / "index.json", {"schema": "geometry-l5-index/1",
                "snapshot": snapshot, "mode": "resume", "selection": "1", "run_id": "12-1", "accepted": [],
                "refused": [{"numbers": [1], "error": "synthetic source conflict"}]})
            (incoming / "report.json").write_text("{}\n")
            outside = folder / "outside.txt"
            outside.write_text("synthetic private data\n")
            (incoming / "report.md").symlink_to(outside)
            output = folder / "output"
            with mock.patch.object(tool.shutil, "copyfile", side_effect=AssertionError(
                    "L5_COLLECT_REGULAR_ONLY: collection reached copying before validating all paths")) as copying:
                with self.assertRaisesRegex(ValueError, "SYMLINK", msg="L5_COLLECT_REGULAR_ONLY"):
                    tool.collect(incoming, output, snapshot, "1", "resume", "12-1")
            copying.assert_not_called()
            self.assertFalse(output.exists(), "L5_COLLECT_ZERO_PUBLICATION")

    def test_without_credentials_restores_parent_only_after_exit(self):
        tool = self.require_tool("L5_NO_CREDENTIALS")
        secrets = {"GITHUB_TOKEN": "synthetic-token", "ACTIONS_RUNTIME_TOKEN": "synthetic-runtime",
                   "OPENAI_API_KEY": "synthetic-not-a-real-key", "PYTHONPATH": "/untrusted"}
        with mock.patch.dict(os.environ, secrets):
            with tool.without_credentials():
                self.assertTrue(all(key not in os.environ for key in secrets), "L5_NO_CREDENTIALS")
                self.assertEqual(os.environ["GIT_CONFIG_GLOBAL"], os.devnull, "L5_NO_CREDENTIALS")
            self.assertTrue(all(os.environ[key] == value for key, value in secrets.items()),
                            "L5_PARENT_ENV_RESTORED")

    def publication_index(self, tool, snapshot, accepted, refused):
        return {"schema": "geometry-l5-index/1", "snapshot": snapshot, "mode": "resume",
                "selection": "all", "run_id": "12-1", "accepted": accepted, "refused": refused}

    def test_empty_index_cannot_silently_omit_selected_prs(self):
        tool = self.require_tool("L5_REVIEW_INDEX_COVERAGE")
        snapshot = self.snapshot(tool)
        index = self.publication_index(tool, snapshot, [], [])
        with self.assertRaises(ValueError, msg="L5_REVIEW_INDEX_COVERAGE"):
            tool.package_groups(index, snapshot, "all", "resume", "12-1")

    def test_all_refused_is_not_complete_publication_success(self):
        tool = self.require_tool("L5_REVIEW_ALL_REFUSED_VISIBLE")
        snapshot = self.snapshot(tool)
        refused = [{"numbers": [1], "error": "SOURCE_CONFLICT: shared.txt"}]
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            tool.save_json(folder / "index.json", self.publication_index(tool, snapshot, [], refused))
            with mock.patch.dict(os.environ, self.authorized(tool), clear=True), \
                    mock.patch.object(tool, "api") as api:
                result = tool.publish(folder, snapshot, "all", "resume", "12-1", folder, "synthetic-token")
            api.assert_not_called()
            self.assertFalse(result["ok"], "L5_REVIEW_ALL_REFUSED_VISIBLE")
            self.assertEqual(result.get("refused"), refused, "L5_REVIEW_ALL_REFUSED_VISIBLE")

    def test_mixed_publication_keeps_refusal_and_partial_status(self):
        tool = self.require_tool("L5_REVIEW_PARTIAL_REFUSAL_VISIBLE")
        snapshot = self.snapshot(tool, heads=["b" * 40, "e" * 40])
        package, expected = self.package(tool, snapshot)
        refused = [{"numbers": [2], "error": "L5_PROTECTED: .github/workflows/example.yml"}]
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "1").mkdir()
            tool.save_json(folder / "1/package.json", package)
            tool.save_json(folder / "index.json", self.publication_index(tool, snapshot,
                           [{"directory": "1", "numbers": [1], "new": expected["new"]}], refused))
            outcome = {"published": True, "target": expected["target"],
                       "head": expected["new"], "outcome": "accepted"}
            with mock.patch.dict(os.environ, self.authorized(tool), clear=True), \
                    mock.patch.object(tool, "capture", return_value=snapshot), \
                    mock.patch.object(tool, "replay_data", return_value=expected), \
                    mock.patch.object(tool, "upload_objects"), \
                    mock.patch.object(tool, "publish_ref", return_value=outcome):
                result = tool.publish(folder, snapshot, "all", "resume", "12-1", folder, "synthetic-token")
            self.assertFalse(result["ok"], "L5_REVIEW_PARTIAL_REFUSAL_VISIBLE")
            self.assertTrue(result.get("partial_publication"), "L5_REVIEW_PARTIAL_REFUSAL_VISIBLE")
            self.assertEqual(result.get("refused"), refused, "L5_REVIEW_PARTIAL_REFUSAL_VISIBLE")

    def test_index_refusals_reject_wrong_groups_types_and_overlap(self):
        tool = self.require_tool("L5_INDEX_REFUSAL_SHAPE")
        snapshot = self.snapshot(tool, heads=["b" * 40, "e" * 40])
        accepted = [{"directory": "1", "numbers": [1], "new": "c" * 40}]
        good = self.publication_index(tool, snapshot, accepted,
                                      [{"numbers": [2], "error": "synthetic conflict"}])
        self.assertEqual(tool.package_groups(good, snapshot, "all", "resume", "12-1"),
                         [("1", [1])], "L5_INDEX_REFUSAL_POSITIVE_CONTROL")
        variants = [
            [{"numbers": [1], "error": "overlaps accepted"}],
            [{"numbers": [3], "error": "unknown PR"}],
            [{"numbers": [True], "error": "boolean PR"}],
            [{"numbers": [2, 2], "error": "duplicate PR"}],
            [{"numbers": [], "error": "empty group"}],
            [{"numbers": [2], "error": False}],
            [{"numbers": [2], "error": ""}],
            [{"numbers": [2], "error": "wrong target", "directory": "../elsewhere"}],
            [{"numbers": [2], "error": "bad inspection", "inspection": []}],
            [{"numbers": [2], "error": "duplicate"}, {"numbers": [2], "error": "duplicate"}],
        ]
        for refused in variants:
            with self.subTest(refused=refused), self.assertRaises(ValueError, msg="L5_INDEX_REFUSAL_SHAPE"):
                tool.package_groups({**good, "refused": refused}, snapshot, "all", "resume", "12-1")

    def test_publication_replays_without_credentials_then_updates_exact_target(self):
        tool = self.require_tool("L5_PUBLISH_REPLAY_WITHOUT_TOKEN")
        snapshot = self.snapshot(tool)
        package, expected = self.package(tool, snapshot)
        with tempfile.TemporaryDirectory(prefix="l5-publish-fixture-") as folder:
            folder = Path(folder)
            packages = self.write_package(tool, folder, snapshot, package)
            seen = []
            def replay(*args):
                seen.append("GITHUB_TOKEN" in os.environ)
                return expected
            outcome = {"published": True, "target": expected["target"], "head": expected["new"],
                       "outcome": "accepted"}
            environment = {**self.authorized(tool), "GITHUB_TOKEN": "synthetic-token"}
            with mock.patch.dict(os.environ, environment, clear=True), \
                    mock.patch.object(tool, "capture", return_value=snapshot), \
                    mock.patch.object(tool, "replay_data", side_effect=replay), \
                    mock.patch.object(tool, "upload_objects") as upload, \
                    mock.patch.object(tool, "publish_ref", return_value=outcome) as publish:
                result = tool.publish(folder, snapshot, "1", "resume", "12-1", packages, "synthetic-token")
            self.assertTrue(result["ok"], "L5_PUBLISH_REPLAY_WITHOUT_TOKEN")
            self.assertEqual(seen, [False], "L5_PUBLISH_REPLAY_WITHOUT_TOKEN")
            upload.assert_called_once()
            self.assertEqual(publish.call_args.args[0]["target"], "fixture/pr-1", "L5_EXACT_PUBLISH_TARGET")

    def test_movement_after_object_upload_still_prevents_ref_update(self):
        tool = self.require_tool("L5_LAST_MOMENT_DRIFT")
        snapshot = self.snapshot(tool)
        package, expected = self.package(tool, snapshot)
        moved = copy.deepcopy(snapshot)
        moved["prs"][0]["head"] = "e" * 40
        with tempfile.TemporaryDirectory(prefix="l5-publish-fixture-") as folder:
            folder = Path(folder)
            packages = self.write_package(tool, folder, snapshot, package)
            with mock.patch.dict(os.environ, self.authorized(tool), clear=True), \
                    mock.patch.object(tool, "capture", side_effect=[snapshot, moved]), \
                    mock.patch.object(tool, "replay_data", return_value=expected), \
                    mock.patch.object(tool, "upload_objects") as upload, \
                    mock.patch.object(tool, "publish_ref") as publish:
                result = tool.publish(folder, snapshot, "1", "resume", "12-1", packages, "synthetic-token")
            self.assertFalse(result["ok"], "L5_LAST_MOMENT_DRIFT")
            self.assertEqual(result["published"], [], "L5_LAST_MOMENT_DRIFT")
            self.assertIn("L5_DRIFT", result["error"], "L5_LAST_MOMENT_DRIFT")
            upload.assert_called_once()
            publish.assert_not_called()

    def test_report_distinguishes_git_conflict_from_merge_approval(self):
        tool = self.require_tool("L5_REPORT_CONFLICT_BLOCKS")
        data = self.synthetic_repo(tool)
        data.branch("topic")
        (data.repo / "shared.txt").write_text("topic\n")
        head = data.commit("topic change")
        data.branch("new-main")
        (data.repo / "shared.txt").write_text("main change\n")
        main = data.commit("main conflict")
        result = tool.report(data.repo, self.snapshot(tool, main, [head]), "all")
        self.assertEqual(result["rows"][0]["status"], "source-conflict", "L5_REPORT_CONFLICT_BLOCKS")
        self.assertFalse(result["rows"][0]["automatic"], "L5_REPORT_CONFLICT_BLOCKS")
        self.assertFalse(result["merge_ready"], "L5_NO_MERGE_APPROVAL")

    def test_report_borrows_objects_without_fetching_or_changing_source(self):
        tool = self.require_tool("L5_REPORT_READ_ONLY_OBJECTS")
        data = self.synthetic_repo(tool)
        left, _ = data.independent_heads()
        snapshot = self.snapshot(tool, data.main, [left])
        original = data.snapshot_source()
        calls, actual_git = [], tool.train.git
        def record_git(root, *args, **kwargs):
            calls.append(args)
            return actual_git(root, *args, **kwargs)
        with mock.patch.object(tool.train, "git", side_effect=record_git):
            result = tool.report(data.repo, snapshot, "all")
        self.assertFalse(any(args[0] == "fetch" for args in calls), "L5_REPORT_READ_ONLY_OBJECTS")
        self.assertEqual(data.snapshot_source(), original, "L5_REPORT_SOURCE_UNCHANGED")
        self.assertEqual(len(result["rows"]), 1, "L5_REPORT_READ_ONLY_OBJECTS")

    def test_one_unsupported_pr_does_not_hide_other_report_rows(self):
        tool = self.require_tool("L5_REPORT_FAILURE_ISOLATION")
        data = self.synthetic_repo(tool)
        left, _ = data.independent_heads()
        data.branch("unsupported")
        (data.repo / ".gitattributes").write_text("*.txt merge=untrusted-driver\n")
        bad = data.commit("unsupported attributes need review")
        error, result = None, None
        try:
            result = tool.report(data.repo, self.snapshot(tool, data.main, [left, bad]), "all")
        except ValueError as failure:
            error = str(failure)
        self.assertIsNotNone(result, "L5_REPORT_FAILURE_ISOLATION: " + str(error))
        self.assertEqual([row["pr"] for row in result["rows"]], [1, 2], "L5_REPORT_FAILURE_ISOLATION")
        self.assertNotEqual(result["rows"][0]["status"], "blocked", "L5_REPORT_FAILURE_ISOLATION")
        self.assertEqual(result["rows"][1]["status"], "blocked", "L5_REPORT_FAILURE_ISOLATION")
        self.assertIn("ATTRIBUTES", result["rows"][1]["error"], "L5_REPORT_FAILURE_ISOLATION")

    def test_current_main_does_not_hide_advanced_base_pr(self):
        tool = self.require_tool("L5_CURRENT_MAIN_ADVANCED_BASE")
        data = self.synthetic_repo(tool)
        data.branch("upstream")
        (data.repo / "upstream.txt").write_text("upstream old\n")
        old = data.commit("upstream old")
        data.branch("downstream", old)
        (data.repo / "downstream.txt").write_text("downstream\n")
        downstream = data.commit("downstream based on old upstream")
        data.branch("upstream", old)
        (data.repo / "advanced.txt").write_text("upstream advanced\n")
        current = data.commit("upstream advanced")
        snapshot = self.snapshot(tool, data.main, [current, downstream])
        snapshot["prs"][1]["base_ref"] = snapshot["prs"][0]["ref"]
        with mock.patch.object(tool, "legacy_refs", return_value=[]):
            result = tool.report(data.repo, snapshot, "2")
        row = result["rows"][0]
        self.assertEqual([entry["pr"] for entry in row["stale_dependencies"]], [1],
                         "L5_CURRENT_MAIN_ADVANCED_BASE_CONTROL")
        self.assertEqual(row["status"], "dependency-advanced", "L5_CURRENT_MAIN_ADVANCED_BASE")
        self.assertFalse(row["automatic"], "L5_CURRENT_MAIN_ADVANCED_BASE")

    def test_workflow_retains_owner_isolation_and_last_step_token(self):
        self.require_tool("L5_WORKFLOW_ISOLATION")
        self.assertTrue(WORKFLOW.is_file(), "L5_WORKFLOW_ISOLATION")
        source = WORKFLOW.read_text(encoding="utf-8")
        for token in ("permissions: {}", "workflow_dispatch:", "github.triggering_actor == 'ZhiQiYang'",
                      "--network none", "--cap-drop ALL", "--security-opt no-new-privileges",
                      "--user 65534:65534", "--read-only", "environment: l5-publication",
                      'test "$GITHUB_TRIGGERING_ACTOR" = ZhiQiYang', "without credential persistence"):
            self.assertIn(token, source, "L5_WORKFLOW_ISOLATION")
        self.assertNotIn("pull_request_target:", source, "L5_WORKFLOW_ISOLATION")
        self.assertNotIn("OPENAI_API_KEY", source, "L5_WORKFLOW_ISOLATION")
        writer = source.split("\n  publish:\n", 1)[1]
        self.assertEqual(writer.count("GITHUB_TOKEN: ${{ github.token }}"), 1, "L5_WRITER_TOKEN_LAST_STEP")
        self.assertNotIn("--force", source, "L5_NO_FORCE_UPDATE")


if __name__ == "__main__":
    unittest.main()
