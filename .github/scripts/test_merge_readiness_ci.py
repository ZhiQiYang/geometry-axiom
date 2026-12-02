#!/usr/bin/env python3
"""L3 CI 契約測試：合成 REST/Git 資料，不接觸遠端寫入。"""
from __future__ import annotations
import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "merge_readiness_ci.py"
SUT = None
if SOURCE.is_file():
    spec = importlib.util.spec_from_file_location("merge_readiness_ci", SOURCE)
    SUT = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(SUT)
REPO = "ZhiQiYang/geometry-axiom"
BASE, HEAD, MERGE, TREE, NEXT = (c * 40 for c in "12345")


def pr(number=536):
    return {"number": number, "state": "open", "title": "L3 合併就緒報告", "body": "明列檔案與未驗項。",
            "base": {"ref": "main", "sha": BASE, "repo": {"full_name": REPO}},
            "head": {"ref": "topic", "sha": HEAD, "repo": {"full_name": REPO}},
            "merge_commit_sha": MERGE}


class FakeAPI:
    def __init__(self):
        self.pr = pr()
        self.main, self.parents, self.tree = BASE, [BASE, HEAD], TREE
        self.comments, self.writes, self.open_prs, self.commits = [], [], [], []
        self.other_pr, self.on_read, self.pr_reads = None, None, 0

    def get(self, suffix):
        if suffix == "pulls/536":
            self.pr_reads += 1
            if self.on_read:
                self.on_read(self)
            return copy.deepcopy(self.pr)
        if suffix == "pulls/533" and self.other_pr:
            return copy.deepcopy(self.other_pr)
        if suffix == "git/ref/heads/main":
            return {"object": {"sha": self.main}}
        if suffix == "git/commits/" + MERGE:
            return {"parents": [{"sha": p} for p in self.parents], "tree": {"sha": self.tree}}
        raise AssertionError("未宣告的測試 API：" + suffix)

    def pages(self, suffix):
        if suffix == "issues/536/comments":
            return copy.deepcopy(self.comments)
        if suffix == "pulls?state=open":
            return copy.deepcopy(self.open_prs)
        if suffix == "pulls/533/commits":
            return copy.deepcopy(self.commits)
        raise AssertionError("未宣告的測試分頁：" + suffix)

    def request(self, method, path, payload=None):
        self.writes.append((method, path, payload))
        raise AssertionError("唯讀摘要禁止 GitHub 寫入")


class ReadinessCITests(unittest.TestCase):
    def sut(self):
        self.assertIsNotNone(SUT, "L3CI_PRODUCT_ENTRYPOINT_PRESENT")
        return SUT

    def data(self):
        sut, api = self.sut(), FakeAPI()
        event = {"repository": {"full_name": REPO}, "pull_request": copy.deepcopy(api.pr)}
        metadata = {"schema": sut.INPUT_SCHEMA, "repository": REPO, "number": 536,
                    "base": {"sha": BASE}, "head": {"sha": HEAD}, "main_sha": BASE,
                    "merge_sha": MERGE, "merge_tree": TREE, "claims_sha256": sut.claims_hash(api.pr)}
        report = {"schema": sut.REPORT_SCHEMA, "advisory": True, "repository": REPO, "pr": 536,
                  "base": BASE, "head": HEAD, "main": BASE, "merge": MERGE, "merge_tree": TREE,
                  "checks": [{"id": item, "status": "observed", "findings": []} for item in sut.CHECKS],
                  "summary": {}, "limitations": ["原生、Chromium 未驗。"]}
        return sut, api, event, metadata, report

    def plan_fixture(self, sut, metadata, root):
        plan = {"schema": "geometry-merge-readiness-probe/1", "base": metadata["base"]["sha"],
                "head": metadata["head"]["sha"], "merge": metadata["merge_sha"],
                "merge_tree": metadata["merge_tree"], "tool_base": metadata["base"]["sha"],
                "groups": [{"id": name, "status": "unverified", "reason": "immutable_docker_image_unavailable",
                            "changed_paths": [name + ".json"], "tool_changes": [], "commands": [], "outputs": []}
                           for name in ("reader", "native_registry", "mutation_evidence", "architecture_evidence")]}
        sut.write_json(root / "probes.json", plan)
        return plan



    def test_product_entrypoint_present(self):
        self.assertTrue(SOURCE.is_file(), "L3CI_PRODUCT_ENTRYPOINT_PRESENT")

    def test_current_merge_binds_both_parents(self):
        sut, api, _, _, _ = self.data()
        value = sut.live_snapshot(api, 536)
        self.assertEqual((value["base"], value["head"], value["merge"], value["merge_tree"]),
                         (BASE, HEAD, MERGE, TREE), "L3CI_CURRENT_MERGE_IDENTITY")
        self.assertEqual(value["merge_parents"], [BASE, HEAD], "L3CI_MERGE_PARENTS")

    def test_wrong_merge_parent_is_unverified(self):
        sut, api, _, _, _ = self.data()
        api.parents = [BASE, NEXT]
        value = sut.live_snapshot(api, 536)
        self.assertIsNone(value["merge"], "L3CI_WRONG_MERGE_NOT_ACCEPTED")
        self.assertIn("parents", value["merge_error"], "L3CI_WRONG_MERGE_DIAGNOSTIC")

    def test_fork_is_explicitly_unverified(self):
        sut, api, event, _, _ = self.data()
        api.pr["head"]["repo"]["full_name"] = "other/repo"
        with tempfile.TemporaryDirectory() as tmp:
            sut.prepare(api, event, Path(tmp) / "git", Path(tmp) / "out")
            report = sut.read_json(Path(tmp) / "out/report.json")
        self.assertTrue(all(c["status"] == "unverified" for c in report["checks"]), "L3CI_FORK_NEVER_PASSES")
        self.assertIn("fork", report["checks"][0]["findings"][0]["message"], "L3CI_FORK_REASON")

    def test_head_changes_during_snapshot_are_rejected(self):
        sut, api, _, _, _ = self.data()
        api.on_read = lambda x: x.pr["head"].update(sha=NEXT) if x.pr_reads == 2 else None
        with self.assertRaisesRegex(sut.Refusal, "head/base", msg="L3CI_MIXED_SNAPSHOT_REJECTED"):
            sut.live_snapshot(api, 536)

    def test_base_main_mismatch_is_rejected(self):
        sut, api, _, _, _ = self.data()
        api.main = NEXT
        with self.assertRaisesRegex(sut.Refusal, "base/main", msg="L3CI_MAIN_MISMATCH_REJECTED"):
            sut.live_snapshot(api, 536)

    def test_each_attempt_gets_its_own_summary(self):
        sut, api, event, metadata, report = self.data()
        first = sut.snapshot_summary(api, event, report, metadata, 100, 1)
        second = sut.snapshot_summary(api, event, report, metadata, 100, 2)
        self.assertEqual(first["state"], "current", "L3CI_FIRST_SUMMARY")
        self.assertIn("attempts/1", first["body"], "L3CI_FIRST_ATTEMPT")
        self.assertIn("attempts/2", second["body"], "L3CI_NEW_ATTEMPT")
        self.assertNotEqual(first["body"], second["body"], "L3CI_IMMUTABLE_ATTEMPTS")
        self.assertEqual(api.writes, [], "L3CI_NO_COMMENT_SPAM")

    def test_human_marker_is_not_overwritten(self):
        sut, api, event, metadata, report = self.data()
        api.comments = [{"id": 123, "body": "human text"}]
        with mock.patch.object(api, "pages", side_effect=AssertionError("不得依賴留言")):
            sut.snapshot_summary(api, event, report, metadata, 100, 1)
        self.assertEqual(api.comments, [{"id": 123, "body": "human text"}], "L3CI_DO_NOT_EDIT_HUMAN")
        self.assertEqual(api.writes, [], "L3CI_READ_ONLY")

    def test_duplicate_comments_are_left_untouched(self):
        sut, api, event, metadata, report = self.data()
        api.comments = [{"id": n, "user": {"type": "Bot"}, "body": "duplicate"} for n in (1, 2)]
        before = copy.deepcopy(api.comments)
        sut.snapshot_summary(api, event, report, metadata, 100, 1)
        self.assertEqual(api.comments, before, "L3CI_DUPLICATE_NO_OVERWRITE")
        self.assertEqual(api.writes, [], "L3CI_DUPLICATE_NO_WRITE")

    def test_old_run_never_overwrites_new_run(self):
        sut, api, event, metadata, report = self.data()
        newer = sut.snapshot_summary(api, event, report, metadata, 101, 1)
        older = sut.snapshot_summary(api, event, report, metadata, 100, 99)
        self.assertIn("/101/attempts/1", newer["body"], "L3CI_NEWER_RUN_PRESERVED")
        self.assertIn("/100/attempts/99", older["body"], "L3CI_OLDER_RUN_OWN_OUTPUT")
        self.assertEqual(api.writes, [], "L3CI_OLDER_RUN_NO_WRITE")

    def test_changed_head_is_stale_not_success(self):
        sut, api, event, metadata, report = self.data()
        api.pr["head"]["sha"], api.parents = NEXT, [BASE, NEXT]
        result = sut.snapshot_summary(api, event, report, metadata, 100, 1)
        self.assertEqual(result["state"], "stale", "L3CI_HEAD_FRESHNESS")
        self.assertIn("報告已過期", result["body"], "L3CI_STALE_VISIBLE")
        self.assertNotIn("已核對機械事實", result["body"], "L3CI_STALE_NOT_SUCCESS")

    def test_changed_main_is_stale_not_success(self):
        sut, api, event, metadata, report = self.data()
        api.pr["base"]["sha"], api.main, api.parents = NEXT, NEXT, [NEXT, HEAD]
        result = sut.snapshot_summary(api, event, report, metadata, 100, 1)
        self.assertEqual(result["state"], "stale", "L3CI_BASE_FRESHNESS")

    def test_changed_body_invalidates_same_head_report(self):
        sut, api, event, metadata, report = self.data()
        sut.snapshot_summary(api, event, report, metadata, 100, 1)
        api.pr["body"] = "修改宣稱"
        result = sut.snapshot_summary(api, event, report, metadata, 101, 1)
        self.assertEqual(result["state"], "stale", "L3CI_BODY_FRESHNESS")
        self.assertIn("宣稱核對過期", result["body"], "L3CI_BODY_STALE_VISIBLE")


    def test_current_report_survives_late_stale_retry(self):
        sut, api, event, old_meta, old_report = self.data()
        api.pr["head"]["sha"], api.parents = NEXT, [BASE, NEXT]
        new_meta, new_report = copy.deepcopy(old_meta), copy.deepcopy(old_report)
        new_meta["head"]["sha"], new_report["head"] = NEXT, NEXT
        new = sut.snapshot_summary(api, event, new_report, new_meta, 100, 1)
        count = len(api.writes)
        result = sut.snapshot_summary(api, event, old_report, old_meta, 101, 1)
        self.assertEqual(new["state"], "current", "L3CI_CURRENT_IDENTITY_PRESERVED")
        self.assertEqual(result["state"], "stale", "L3CI_RETRY_IDENTIFIED_AS_STALE")
        self.assertEqual(len(api.writes), count, "L3CI_CURRENT_IDENTITY_NO_WRITE")

    def test_closed_pr_is_not_modified(self):
        sut, api, event, metadata, report = self.data()
        api.pr["state"] = "closed"
        result = sut.snapshot_summary(api, event, report, metadata, 100, 1)
        self.assertEqual(result["state"], "skipped_closed", "L3CI_CLOSED_NO_COMMENT")
        self.assertEqual(api.writes, [], "L3CI_CLOSED_NO_WRITE")

    def test_report_identity_mismatch_is_rejected(self):
        sut, api, event, metadata, report = self.data()
        report["merge_tree"] = NEXT
        with self.assertRaisesRegex(sut.Refusal, "merge_tree", msg="L3CI_ARTIFACT_IDENTITY"):
            sut.snapshot_summary(api, event, report, metadata, 100, 1)
        self.assertEqual(api.writes, [], "L3CI_WRONG_IDENTITY_NO_WRITE")

    def test_wrong_repo_or_pr_is_rejected(self):
        sut, api, event, metadata, report = self.data()
        for key, value in (("repository", "other/repo"), ("pr", 123)):
            wrong = copy.deepcopy(report)
            wrong[key] = value
            with self.assertRaises(sut.Refusal, msg="L3CI_WRONG_REPORT_TARGET"):
                sut.snapshot_summary(api, event, wrong, metadata, 100, 1)
        self.assertEqual(api.writes, [], "L3CI_OTHER_PR_NO_WRITE")

    def test_missing_category_and_gate_claim_are_rejected(self):
        sut, _, _, _, report = self.data()
        wrong = copy.deepcopy(report)
        wrong["checks"].pop()
        with self.assertRaisesRegex(sut.Refusal, "必要", msg="L3CI_COMPLETE_REPORT_REQUIRED"):
            sut.validate_report(wrong, 536)
        wrong = copy.deepcopy(report)
        wrong["advisory"] = False
        with self.assertRaisesRegex(sut.Refusal, "守門", msg="L3CI_REPORT_CANNOT_GRANT_MERGE"):
            sut.validate_report(wrong, 536)


    def test_comment_data_is_escaped_and_bounded(self):
        sut, _, _, _, report = self.data()
        message = "<標記> @person [文字](https://example.test) " + "測" * 8000
        report["checks"][0]["findings"] = [{"code": "DATA", "path": "x.md", "line": 1, "message": message}] * 100
        body = sut.render_summary(report, 100, 1)
        self.assertNotIn("<標記>", body, "L3CI_HTML_AS_DATA")
        self.assertNotIn("@person", body, "L3CI_NO_MENTION")
        self.assertNotIn("[文字](https://example.test)", body, "L3CI_MARKDOWN_AS_DATA")
        self.assertLess(len(body), 60000, "L3CI_COMMENT_BOUNDED")
        self.assertIn("原件沒有省略", body, "L3CI_TRUNCATION_DECLARED")

    def test_transport_refuses_all_writes_including_comments(self):
        sut = self.sut()
        api = sut.GitHub(opener=mock.Mock(side_effect=AssertionError("不應連線")))
        for method, path in (("DELETE", "issues/536"), ("POST", "git/refs"),
                             ("PATCH", "contents/x.py"), ("PUT", "pulls/536/merge"),
                             ("POST", "issues/536/comments"), ("PATCH", "issues/comments/900")):
            with self.assertRaises(sut.Refusal, msg="L3CI_API_WRITE_SCOPE"):
                api.request(method, "/repos/" + REPO + "/" + path, {})
        with self.assertRaises(sut.Refusal, msg="L3CI_NO_GET_BODY"):
            api.request("GET", "/repos/" + REPO + "/pulls/536", {})
        api.opener.assert_not_called()

    def test_api_redirect_does_not_forward_credentials(self):
        sut = self.sut()
        with self.assertRaisesRegex(sut.Refusal, "重新導向", msg="L3CI_NO_API_REDIRECT"):
            sut.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.test")

    def test_pagination_reads_all_pages_or_refuses(self):
        sut = self.sut()
        api = sut.GitHub()
        with mock.patch.object(api, "get", side_effect=[list(range(100)), [100]]):
            self.assertEqual(len(api.pages("issues/536/comments")), 101, "L3CI_COMPLETE_PAGINATION")
        with mock.patch.object(sut, "MAX_PAGES", 2), mock.patch.object(api, "get", return_value=list(range(100))):
            with self.assertRaisesRegex(sut.Refusal, "上限", msg="L3CI_TRUNCATED_IS_UNVERIFIED"):
                api.pages("issues/536/comments")

    def test_git_subprocess_drops_credentials_and_hooks(self):
        sut = self.sut()
        result = subprocess.CompletedProcess([], 0, HEAD + "\n", "")
        secrets = {"READINESS_GITHUB_TOKEN": "fixture", "GH_TOKEN": "fixture", "GITHUB_TOKEN": "fixture"}
        with mock.patch.dict(os.environ, secrets), mock.patch.object(sut.subprocess, "run", return_value=result) as run:
            self.assertEqual(sut.git("/tmp/example", "rev-parse", "HEAD"), HEAD, "L3CI_GIT_READ_RESULT")
        argv, kwargs = run.call_args.args[0], run.call_args.kwargs
        self.assertTrue(all(key not in kwargs["env"] for key in secrets), "L3CI_NO_TOKEN_TO_GIT")
        self.assertIn("core.hooksPath=" + os.devnull, argv, "L3CI_NO_HOOKS")
        self.assertNotIn("shell", kwargs, "L3CI_NO_SHELL")


    def test_failed_checker_produces_all_unverified(self):
        sut, _, _, metadata, _ = self.data()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            (root / "checker.py").write_text("raise SystemExit(9)\n", encoding="utf-8")
            sut.analyze(root / "checker.py", root, root)
            report = sut.read_json(root / "report.json")
            command = sut.read_json(root / "checker-command.json")
        self.assertTrue(all(c["status"] == "unverified" for c in report["checks"]), "L3CI_CHECKER_FAILURE_UNVERIFIED")
        self.assertEqual(command["exit_code"], 9, "L3CI_RAW_EXIT_CODE")
        self.assertIn("9", report["checks"][0]["findings"][0]["message"], "L3CI_FAILURE_DIAGNOSTIC")

    def test_empty_successful_checker_is_not_empty_pass(self):
        sut, _, _, metadata, _ = self.data()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            (root / "checker.py").write_text("pass\n", encoding="utf-8")
            sut.analyze(root / "checker.py", root, root)
            report = sut.read_json(root / "report.json")
        self.assertTrue(all(c["status"] == "unverified" for c in report["checks"]), "L3CI_MISSING_REPORT_UNVERIFIED")



    def test_collection_keeps_api_history_limits_visible(self):
        sut, api, _, _, _ = self.data()
        api.other_pr = pr(533)
        api.open_prs = [api.other_pr]
        api.commits = [{"sha": HEAD}] * 250
        def fake_git(_repo, *args):
            if args[0] == "rev-parse":
                return TREE if args[1].endswith("^{tree}") else args[1].split("^")[0]
            if args[0] == "show":
                return BASE + " " + HEAD
            return ""
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sut, "git", side_effect=fake_git):
            metadata = sut.collect(api, 536, Path(tmp) / "git", Path(tmp) / "meta.json")
        self.assertEqual(metadata["open_prs"][0]["commits"], [], "L3CI_NO_PARTIAL_HISTORY")
        self.assertEqual(metadata["errors"][0]["code"], "OPEN_PR_HISTORY_UNVERIFIED", "L3CI_HISTORY_LIMIT_VISIBLE")

    def test_docker_missing_preserves_unverified_groups(self):
        sut, _, _, metadata, _ = self.data()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            with mock.patch.object(sut, "probe_plan", return_value=self.plan_fixture(sut, metadata, root)), \
                    mock.patch.object(sut.subprocess, "run", side_effect=FileNotFoundError("Docker 未提供")):
                sut.probe(root / "probe.py", root / "Dockerfile", root, root)
            probes = sut.read_json(root / "probes.json")
        self.assertEqual(len(probes["groups"]), 4, "L3CI_ALL_PROBE_GROUPS_PRESENT")
        self.assertTrue(all(g["status"] == "unverified" for g in probes["groups"]), "L3CI_NO_DOCKER_NOT_GREEN")

    def test_mutable_image_identity_never_runs_probe(self):
        sut, _, _, metadata, _ = self.data()
        results = [subprocess.CompletedProcess([], 0, "", ""),
                   subprocess.CompletedProcess([], 0, "node:24\n", "")]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            with mock.patch.object(sut, "probe_plan", return_value=self.plan_fixture(sut, metadata, root)), \
                    mock.patch.object(sut.subprocess, "run", side_effect=results) as run:
                sut.probe(root / "probe.py", root / "Dockerfile", root, root)
            probes = sut.read_json(root / "probes.json")
        self.assertEqual(run.call_count, 2, "L3CI_MUTABLE_IMAGE_NOT_EXECUTED")
        self.assertTrue(all(g["status"] == "unverified" for g in probes["groups"]), "L3CI_MUTABLE_IMAGE_NOT_GREEN")

    def test_workflow_uses_trusted_code_and_separates_permissions(self):
        workflow = ROOT.parent / "workflows/merge-readiness.yml"
        self.assertTrue(workflow.is_file(), "L3CI_WORKFLOW_PRESENT")
        source = workflow.read_text(encoding="utf-8")
        self.assertIn("pull_request_target:", source, "L3CI_TRUSTED_EVENT")
        self.assertNotIn("contents: write", source, "L3CI_NO_CONTENTS_WRITE")
        self.assertNotIn("secrets.", source, "L3CI_NO_API_KEYS")
        self.assertEqual(source.count("persist-credentials: false"), 2, "L3CI_NO_PERSISTED_CREDENTIALS")
        analysis, summary = source.split("\n  summary:", 1)
        self.assertNotIn("pull-requests: write", analysis, "L3CI_ANALYSIS_READ_ONLY")
        self.assertNotRegex(source, r"(?m)^\s+[-a-z]+:\s*write\s*$", "L3CI_NO_WRITE_PERMISSION")
        self.assertNotIn(" publish", source, "L3CI_NO_PUBLISH_COMMAND")
        self.assertIn('>> "$GITHUB_STEP_SUMMARY"', summary, "L3CI_RUN_SUMMARY")
        self.assertNotIn("merge_readiness_probe.py", summary, "L3CI_PUBLISH_NEVER_RUNS_PR")
        self.assertEqual(source.count("ref: " + chr(36) + "{{ github.sha }}"), 2, "L3CI_TRUSTED_SHA_PIN")



    def test_collection_reads_real_synthetic_merge_objects(self):
        sut, api, _, _, _ = self.data()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            def raw_git(folder, *args):
                return subprocess.check_output(["git", "-C", str(folder), *args], text=True, stderr=subprocess.DEVNULL).strip()
            raw_git(source, "init", "-b", "main")
            raw_git(source, "config", "user.name", "fixture")
            raw_git(source, "config", "user.email", "fixture@example.invalid")
            (source / "file.txt").write_text("base\n", encoding="utf-8")
            raw_git(source, "add", "file.txt")
            raw_git(source, "commit", "-m", "base")
            base = raw_git(source, "rev-parse", "HEAD")
            raw_git(source, "checkout", "-b", "topic")
            (source / "file.txt").write_text("candidate\n", encoding="utf-8")
            raw_git(source, "commit", "-am", "candidate")
            head = raw_git(source, "rev-parse", "HEAD")
            raw_git(source, "checkout", "main")
            raw_git(source, "merge", "--no-ff", "topic", "-m", "synthetic merge")
            merge = raw_git(source, "rev-parse", "HEAD")
            tree = raw_git(source, "rev-parse", "HEAD^{tree}")
            api.pr["base"]["sha"], api.pr["head"]["sha"], api.pr["merge_commit_sha"] = base, head, merge
            api.main, api.parents, api.tree = base, [base, head], tree
            old_get = api.get
            api.get = lambda suffix: ({"parents": [{"sha": p} for p in [base, head]], "tree": {"sha": tree}}
                                      if suffix == "git/commits/" + merge else old_get(suffix))
            real_git = sut.git
            def transport(folder, *args):
                if args[:3] == ("remote", "add", "origin"):
                    return raw_git(folder, "remote", "add", "origin", str(source))
                if args[0] == "fetch":
                    return raw_git(folder, "fetch", "--quiet", "--no-tags", "origin", args[-1])
                return real_git(folder, *args)
            with mock.patch.object(sut, "git", side_effect=transport):
                metadata = sut.collect(api, 536, root / "objects", root / "metadata.json")
            self.assertEqual(metadata["merge_tree"], tree, "L3CI_REAL_GIT_TREE")
            self.assertEqual(metadata["merge_parents"], [base, head], "L3CI_REAL_GIT_PARENTS")
            self.assertEqual(metadata["errors"], [], "L3CI_COLLECTION_POSITIVE")
            self.assertFalse((root / "objects/file.txt").exists(), "L3CI_NEVER_CHECKOUT_CANDIDATE")



    def test_probe_timeout_keeps_raw_output_and_is_unverified(self):
        sut, _, _, metadata, _ = self.data()
        failure = subprocess.TimeoutExpired(["docker"], 1, output=b"partial-out\n", stderr=b"partial-err\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            with mock.patch.object(sut, "probe_plan", return_value=self.plan_fixture(sut, metadata, root)), \
                    mock.patch.object(sut.subprocess, "run", side_effect=failure):
                sut.probe(root / "probe.py", root / "Dockerfile", root, root)
            self.assertIn("partial-out", (root / "image-build.stdout").read_text(), "L3CI_TIMEOUT_STDOUT")
            self.assertIn("partial-err", (root / "image-build.stderr").read_text(), "L3CI_TIMEOUT_STDERR")
            records = sut.read_json(root / "probe-commands.json")
            self.assertIsNone(records[0]["exit_code"], "L3CI_TIMEOUT_NOT_FAKE_EXIT")
            self.assertTrue(records[0]["timeout"], "L3CI_TIMEOUT_RECORDED")
            probes = sut.read_json(root / "probes.json")
        self.assertTrue(all(g["status"] == "unverified" for g in probes["groups"]), "L3CI_TIMEOUT_NOT_GREEN")



    def test_product_only_pr_never_builds_probe_image(self):
        sut, _, _, metadata, _ = self.data()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            plan = self.plan_fixture(sut, metadata, root)
            for item in plan["groups"]:
                item.update(status="not_applicable", reason="no_changed_derived_files", changed_paths=[])
            sut.write_json(root / "probes.json", plan)
            with mock.patch.object(sut, "probe_plan", return_value=copy.deepcopy(plan), create=True), \
                    mock.patch.object(sut.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as run:
                sut.probe(root / "probe.py", root / "Dockerfile", root, root)
            self.assertEqual(run.call_count, 0, "L3CI_PRODUCT_SKIP_DOCKER")
            self.assertEqual(sut.read_json(root / "probes.json"), plan, "L3CI_PRODUCT_PLAN_PRESERVED")

    def test_changed_tools_never_build_probe_image(self):
        sut, _, _, metadata, _ = self.data()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            plan = self.plan_fixture(sut, metadata, root)
            for item in plan["groups"]:
                item["tool_changes"] = [{"path": "generator.py", "base": BASE, "merge": HEAD}]
            sut.write_json(root / "probes.json", plan)
            with mock.patch.object(sut, "probe_plan", return_value=copy.deepcopy(plan), create=True), \
                    mock.patch.object(sut.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as run:
                sut.probe(root / "probe.py", root / "Dockerfile", root, root)
            self.assertEqual(run.call_count, 0, "L3CI_CHANGED_TOOL_SKIP_DOCKER")
            self.assertEqual(sut.read_json(root / "probes.json"), plan, "L3CI_TOOL_UNVERIFIED_PRESERVED")

    def test_only_eligible_derived_group_builds_and_replays(self):
        sut, _, _, metadata, _ = self.data()
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            plan = self.plan_fixture(sut, metadata, root)
            for item in plan["groups"][1:]:
                item.update(status="not_applicable", reason="no_changed_derived_files", changed_paths=[])
            sut.write_json(root / "probes.json", plan)
            final = copy.deepcopy(plan)
            final["groups"][0].update(status="reproduced", reason="equal")
            def command(argv, **kwargs):
                calls.append(argv)
                output = ""
                if argv[:3] == ["docker", "image", "inspect"]:
                    output = "sha256:" + "a" * 64
                elif argv[0] != "docker":
                    sut.write_json(root / "probes.json", final)
                return subprocess.CompletedProcess(argv, 0, output, "")
            with mock.patch.object(sut, "probe_plan", return_value=copy.deepcopy(plan), create=True), \
                    mock.patch.object(sut.subprocess, "run", side_effect=command):
                sut.probe(root / "probe.py", root / "Dockerfile", root, root)
            self.assertEqual([c[:2] for c in calls[:2]], [["docker", "build"], ["docker", "image"]],
                             "L3CI_ELIGIBLE_IMAGE_BUILT")
            self.assertIn("--image", calls[2], "L3CI_IMMUTABLE_IMAGE_REPLAY")
            self.assertIn("sha256:" + "a" * 64, calls[2], "L3CI_PINNED_IMAGE_ID")
            self.assertEqual(sut.read_json(root / "probes.json"), final, "L3CI_REPLAY_RESULT_PRESERVED")

    def test_first_probe_call_has_no_image_and_can_finish_without_docker(self):
        sut, _, _, metadata, _ = self.data()
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            plan = self.plan_fixture(sut, metadata, root)
            for item in plan["groups"]:
                item.update(status="not_applicable", reason="no_changed_derived_files", changed_paths=[])
            def command(argv, **kwargs):
                calls.append(argv)
                sut.write_json(root / "probes.json", plan)
                return subprocess.CompletedProcess(argv, 0, "", "")
            with mock.patch.object(sut.subprocess, "run", side_effect=command):
                sut.probe(root / "probe.py", root / "Dockerfile", root, root)
            self.assertEqual(len(calls), 1, "L3CI_ONE_LIGHTWEIGHT_PLAN")
            self.assertNotEqual(calls[0][0], "docker", "L3CI_PLAN_BEFORE_DOCKER")
            self.assertNotIn("--image", calls[0], "L3CI_PLAN_HAS_NO_IMAGE")
            self.assertEqual(sut.read_json(root / "probes.json"), plan, "L3CI_LIGHTWEIGHT_PLAN_RESULT")


    def test_infrastructure_budget_reserves_workflow_tail(self):
        sut = self.sut()
        names = ("COLLECT_TIMEOUT", "PLAN_TIMEOUT", "BUILD_TIMEOUT", "INSPECT_TIMEOUT",
                 "PROBE_TIMEOUT", "CHECKER_TIMEOUT")
        self.assertEqual([getattr(sut, name, None) for name in names], [180, 45, 180, 15, 300, 120],
                         "L3CI_TOTAL_WORK_BUDGET")
        self.assertEqual(sum(getattr(sut, name) for name in names), 840, "L3CI_BOUNDED_STAGE_SUM")
        self.assertEqual(sut.COLLECT_REAP_TIMEOUT, 5, "L3CI_BOUNDED_COLLECT_REAP")
        workflow = (ROOT.parent / "workflows/merge-readiness.yml").read_text(encoding="utf-8")
        analysis, summary = workflow.split("\n  summary:", 1)
        self.assertEqual(re.findall(r"^    timeout-minutes: (\d+)$", analysis, re.M), ["25"],
                         "L3CI_JOB_BUDGET_UNCHANGED")
        steps = [int(value) for value in re.findall(r"^        timeout-minutes: (\d+)$", analysis, re.M)]
        self.assertEqual(steps, [2, 3, 4, 10, 3, 2], "L3CI_STEPS_HAVE_BOUNDED_ENVELOPES")
        self.assertEqual(sum(steps), 24, "L3CI_ONE_MINUTE_RUNNER_MARGIN")
        self.assertRegex(analysis, r"name: Preserve report and raw commands\n        if: always\(\)",
                         "L3CI_ARTIFACT_AFTER_FAILURE")
        self.assertEqual(sum(map(int, re.findall(r"^        timeout-minutes: (\d+)$", summary, re.M))), 4,
                         "L3CI_SUMMARY_HAS_SEPARATE_MARGIN")

    def test_collection_worker_success_keeps_metadata_and_raw(self):
        sut, _, event, metadata, _ = self.data()
        self.assertTrue(callable(getattr(sut, "prepare_bounded", None)), "L3CI_COLLECT_WORKER_REQUIRED")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "event.json", event)
            process = mock.Mock(returncode=0, pid=123456)
            def start(argv, **kwargs):
                sut.write_json(root / "out/metadata.json", metadata)
                kwargs["stdout"].write(b"worker-complete\n")
                return process
            with mock.patch.object(sut.subprocess, "Popen", side_effect=start) as popen:
                result = sut.prepare_bounded(root / "event.json", root / "git", root / "out")
            self.assertEqual(result, metadata, "L3CI_COMPLETE_COLLECTION_PRESERVED")
            self.assertFalse((root / "out/report.json").exists(), "L3CI_COLLECTION_NOT_FAKE_FAILURE")
            self.assertEqual((root / "out/collect.stdout").read_bytes(), b"worker-complete\n", "L3CI_COLLECT_RAW_SUCCESS")
            record = sut.read_json(root / "out/collect-command.json")
        self.assertEqual(record["exit_code"], 0, "L3CI_COLLECT_RAW_EXIT")
        self.assertFalse(record["timeout"], "L3CI_COLLECT_FINISHED")
        self.assertTrue(popen.call_args.kwargs["start_new_session"], "L3CI_COLLECT_PROCESS_GROUP")
        self.assertIn("_prepare-worker", popen.call_args.args[0], "L3CI_ONLY_TRUSTED_COLLECTOR")
        self.assertEqual(process.wait.call_args_list, [mock.call(timeout=180)], "L3CI_COLLECTION_SHARED_BUDGET")

    def test_collection_timeout_preserves_raw_and_rejects_partial_metadata(self):
        sut, _, event, _, _ = self.data()
        self.assertTrue(callable(getattr(sut, "prepare_bounded", None)), "L3CI_COLLECT_WORKER_REQUIRED")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "event.json", event)
            process = mock.Mock(returncode=-signal.SIGKILL, pid=123456)
            process.wait.side_effect = [subprocess.TimeoutExpired(["worker"], 180), -signal.SIGKILL]
            def start(argv, **kwargs):
                (root / "out/metadata.json").write_bytes(b'{"partial":')
                kwargs["stdout"].write(b"partial-collect-out\n")
                kwargs["stderr"].write(b"partial-collect-err\n")
                return process
            with mock.patch.object(sut.subprocess, "Popen", side_effect=start), mock.patch.object(sut.os, "killpg") as kill:
                sut.prepare_bounded(root / "event.json", root / "git", root / "out")
            report = sut.read_json(root / "out/report.json")
            record = sut.read_json(root / "out/collect-command.json")
            self.assertEqual((root / "out/collect.stdout").read_bytes(), b"partial-collect-out\n",
                             "L3CI_COLLECT_TIMEOUT_RAW_STDOUT")
            self.assertEqual((root / "out/collect.stderr").read_bytes(), b"partial-collect-err\n",
                             "L3CI_COLLECT_TIMEOUT_RAW_STDERR")
        self.assertEqual(process.wait.call_args_list, [mock.call(timeout=180), mock.call(timeout=5)],
                         "L3CI_COLLECT_HARD_BUDGET")
        self.assertEqual(kill.call_args, mock.call(123456, signal.SIGKILL), "L3CI_COLLECT_STOPS_ALL_CHILDREN")
        self.assertTrue(record["timeout"], "L3CI_COLLECT_TIMEOUT_RECORDED")
        self.assertEqual(record["exit_code"], -signal.SIGKILL, "L3CI_COLLECT_SIGNAL_NOT_FAKE_SUCCESS")
        self.assertEqual(report["head"], HEAD, "L3CI_PARTIAL_METADATA_EVENT_FALLBACK")
        self.assertIsNone(report["merge"], "L3CI_PARTIAL_MERGE_NOT_TRUSTED")
        self.assertTrue(all(c["status"] == "unverified" for c in report["checks"]), "L3CI_COLLECT_TIMEOUT_NEVER_COMPLETED")

    def test_prepare_cli_uses_bounded_worker(self):
        sut, _, event, metadata, _ = self.data()
        self.assertTrue(callable(getattr(sut, "prepare_bounded", None)), "L3CI_COLLECT_WORKER_REQUIRED")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "event.json", event)
            with mock.patch.object(sut, "prepare_bounded", return_value=metadata) as bounded, \
                    mock.patch.object(sut, "prepare", side_effect=AssertionError("不可無界收集")), \
                    mock.patch.object(sut.sys, "stdout"):
                code = sut.main(["prepare", "--event", str(root / "event.json"), "--repo", str(root / "git"),
                                 "--out-dir", str(root / "out")])
        self.assertEqual(code, 0, "L3CI_BOUNDED_CLI_SUCCESS")
        self.assertEqual(bounded.call_count, 1, "L3CI_CLI_CANNOT_BYPASS_DEADLINE")

    def test_probe_commands_obey_stage_budgets(self):
        sut, _, _, metadata, _ = self.data()
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            plan = self.plan_fixture(sut, metadata, root)
            def command(argv, **kwargs):
                calls.append((argv, kwargs["timeout"]))
                output = ""
                if argv[:3] == ["docker", "image", "inspect"]:
                    output = "sha256:" + "a" * 64
                elif argv[0] != "docker":
                    result = copy.deepcopy(plan)
                    if "--image" in argv:
                        for item in result["groups"]:
                            item.update(status="reproduced", reason="equal")
                    sut.write_json(root / "probes.json", result)
                return subprocess.CompletedProcess(argv, 0, output, "")
            with mock.patch.object(sut.subprocess, "run", side_effect=command):
                sut.probe(root / "probe.py", root / "Dockerfile", root, root)
            final = sut.read_json(root / "probes.json")
        self.assertEqual([value for _, value in calls], [45, 180, 15, 300], "L3CI_PROBE_STAGE_BUDGETS")
        self.assertTrue(all(g["status"] == "reproduced" for g in final["groups"]),
                        "L3CI_PROBE_COMPLETED_RESULT_PRESERVED")

    def test_checker_timeout_obeys_budget_and_preserves_raw(self):
        sut, _, _, metadata, _ = self.data()
        failure = subprocess.TimeoutExpired(["checker"], 120, output=b"partial-checker\n", stderr=b"partial-error\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sut.write_json(root / "metadata.json", metadata)
            with mock.patch.object(sut.subprocess, "run", side_effect=failure) as run:
                sut.analyze(root / "checker.py", root, root)
            report = sut.read_json(root / "report.json")
            record = sut.read_json(root / "checker-command.json")
            self.assertEqual((root / "checker.stdout").read_bytes(), b"partial-checker\n", "L3CI_CHECKER_TIMEOUT_RAW")
            self.assertIn("partial-error", (root / "checker.stderr").read_text(), "L3CI_CHECKER_TIMEOUT_ERROR_RAW")
        self.assertEqual(run.call_args.kwargs["timeout"], 120, "L3CI_CHECKER_BUDGET")
        self.assertTrue(record["timeout"], "L3CI_CHECKER_TIMEOUT_RECORDED")
        self.assertTrue(all(c["status"] == "unverified" for c in report["checks"]),
                        "L3CI_CHECKER_TIMEOUT_NOT_COMPLETED")

if __name__ == "__main__":
    unittest.main(verbosity=2)
