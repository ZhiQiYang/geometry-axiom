#!/usr/bin/env python3
"""L2：合成 GitHub API 驗真合流樹與自動採入 CI 的授權邊界。"""
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.parse
import zipfile

HERE = Path(__file__).resolve().parent
MAIN, HEAD, MERGE, SOURCE = (x * 40 for x in "abcd")
REPO = "ZhiQiYang/geometry-axiom"
OWNER = {"id": 59477728, "login": "ZhiQiYang", "type": "User"}
BOT = {"id": 41898282, "login": "github-actions[bot]", "type": "Bot"}


class Fixture:
    def __init__(self):
        self.env = {"GITHUB_REPOSITORY": REPO, "GITHUB_EVENT_NAME": "workflow_dispatch",
                    "GITHUB_REF": "refs/heads/main", "GITHUB_SHA": MAIN,
                    "GITHUB_WORKFLOW_REF": REPO + "/.github/workflows/integration-tests.yml@refs/heads/main",
                    "GITHUB_ACTOR": "ZhiQiYang", "GITHUB_TRIGGERING_ACTOR": "ZhiQiYang",
                    "GITHUB_RUN_ID": "902", "GITHUB_RUN_ATTEMPT": "1"}
        self.event = {"inputs": {"pr_number": "536", "expected_head": HEAD}, "sender": OWNER}
        self.repo = {"id": 27, "full_name": REPO, "fork": False}
        self.pr = {"number": 536, "state": "open", "merged": False,
                   "head": {"sha": HEAD, "ref": "feature/l2", "repo": self.repo},
                   "base": {"sha": MAIN, "ref": "main", "repo": self.repo},
                   "merge_commit_sha": MERGE}
        self.api_data = {
            "": self.repo, "/pulls/536": self.pr,
            "/git/commits/" + MERGE: {"sha": MERGE, "parents": [{"sha": MAIN}, {"sha": HEAD}]},
            "/git/commits/" + HEAD: {"sha": HEAD, "parents": [{"sha": SOURCE}]},
            "/actions/runs/902": {"id": 902, "run_attempt": 1, "actor": OWNER, "triggering_actor": OWNER},
        }
        self.downloads, self.calls = {}, []

    def api(self, path):
        self.calls.append(path)
        if path not in self.api_data:
            raise AssertionError("unexpected API path: " + path)
        return copy.deepcopy(self.api_data[path])

    def download(self, artifact):
        return self.downloads[artifact["id"]]

    def bot_dispatch(self):
        self.env["GITHUB_ACTOR"] = self.env["GITHUB_TRIGGERING_ACTOR"] = "github-actions[bot]"
        self.event["sender"] = BOT
        self.event["inputs"].update(parent_run_id="901", parent_run_attempt="2")
        self.api_data["/actions/runs/902"].update(actor=BOT, triggering_actor=BOT)
        self.api_data["/actions/runs/901"] = {
            "id": 901, "run_attempt": 2, "event": "workflow_dispatch", "head_branch": "main",
            "path": ".github/workflows/evidence-adopt.yml", "head_sha": MAIN,
            "repository": self.repo, "head_repository": self.repo,
            "actor": OWNER, "triggering_actor": OWNER, "status": "in_progress", "conclusion": None}
        self.api_data["/actions/runs/901/attempts/2/jobs?per_page=100&page=1"] = {
            "total_count": 1, "jobs": [{"id": 5, "name": "Publish adopted evidence", "run_id": 901,
                                         "status": "completed", "conclusion": "success"}]}
        self.receipt = {"schema": "geometry-evidence-publication/1", "pr_number": 536,
                        "source_head": SOURCE, "adopted_head": HEAD, "branch": "feature/l2",
                        "base_sha": MAIN, "run_id": 901, "run_attempt": 2}
        self.archive()
        return self

    def archive(self, entries=None):
        memory = io.BytesIO()
        with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, body in (entries or [("published.json", json.dumps(self.receipt))]):
                archive.writestr(name, body)
        raw = memory.getvalue()
        artifact = {"id": 8, "name": "l2-published-901-2", "expired": False,
                    "digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
                    "workflow_run": {"id": 901, "repository_id": 27, "head_repository_id": 27,
                                     "head_branch": "main", "head_sha": MAIN}}
        self.api_data["/actions/runs/901/artifacts?per_page=100&page=1"] = {"total_count": 1, "artifacts": [artifact]}
        self.downloads[8] = raw


class IntegrationContextTests(unittest.TestCase):
    def context(self):
        path = HERE / "l2_integration_context.py"
        self.assertTrue(path.is_file(), "P536L2_CI_CONTEXT_IMPLEMENTED")
        spec = importlib.util.spec_from_file_location("l2_integration_context_under_test", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def resolve(self, fixture):
        return self.context().resolve(fixture.env, fixture.event, fixture.api, fixture.download)

    def rejected(self, fixture, marker):
        module = self.context()
        with self.assertRaisesRegex(module.Refusal, marker, msg=marker):
            module.resolve(fixture.env, fixture.event, fixture.api, fixture.download)

    def test_owner_dispatch_executes_real_merge(self):
        got = self.resolve(Fixture())
        self.assertEqual(got, {"execution_sha": MERGE, "pr_head": HEAD, "base_sha": MAIN,
                               "event_name": "workflow_dispatch"}, "P536L2_CI_REAL_MERGE")

    def test_original_pr_and_push_contexts_are_unchanged(self):
        f = Fixture(); f.env.update(GITHUB_EVENT_NAME="pull_request", GITHUB_SHA=MERGE, GITHUB_REF="refs/pull/536/merge")
        f.event = {"pull_request": f.pr}
        got = self.resolve(f)
        self.assertEqual(got["execution_sha"], MERGE, "P536L2_CI_ORIGINAL_PR")
        self.assertEqual(got["pr_head"], HEAD, "R367_CANVAS_PR_HEAD_BINDING")
        self.assertEqual(got["event_name"], "pull_request", "P536L2_CI_ORIGINAL_PR")
        self.assertEqual(f.calls, [], "P536L2_CI_ORIGINAL_EVENT_NO_API")
        f.env.update(GITHUB_EVENT_NAME="push", GITHUB_SHA=MAIN); f.event = {"before": SOURCE}
        self.assertEqual(self.resolve(f), {"execution_sha": MAIN, "pr_head": "", "base_sha": SOURCE,
                                          "event_name": "push"}, "P536L2_CI_ORIGINAL_PUSH")

    def test_untrusted_workflow_or_actor_is_rejected(self):
        for key, value, marker in [
            ("GITHUB_REF", "refs/heads/feature/l2", "P536L2_CI_TRUSTED_WORKFLOW"),
            ("GITHUB_WORKFLOW_REF", REPO + "/.github/workflows/other.yml@refs/heads/main", "P536L2_CI_TRUSTED_WORKFLOW"),
            ("GITHUB_ACTOR", "someone", "P536L2_CI_OWNER_OR_PROVEN_BOT"),
            ("GITHUB_TRIGGERING_ACTOR", "someone", "P536L2_CI_OWNER_OR_PROVEN_BOT")]:
            with self.subTest(key=key):
                f = Fixture(); f.env[key] = value; self.rejected(f, marker)

    def test_open_same_repo_non_main_pr_required(self):
        for field, marker in [("closed", "P536L2_CI_OPEN_PR"), ("fork", "P536L2_CI_SAME_REPOSITORY"),
                              ("main", "P536L2_CI_BRANCH"), ("moved", "P536L2_CI_CURRENT_HEAD")]:
            with self.subTest(field=field):
                f = Fixture()
                if field == "closed": f.pr["state"] = "closed"
                if field == "fork": f.pr["head"]["repo"] = {"id": 9, "full_name": "other/fork", "fork": True}
                if field == "main": f.pr["head"]["ref"] = "main"
                if field == "moved": f.pr["head"]["sha"] = SOURCE
                self.rejected(f, marker)

    def test_merge_parents_cannot_be_wrong_reordered_or_incomplete(self):
        for parents in [[HEAD, MAIN], [MAIN, SOURCE], [MAIN], [MAIN, HEAD, SOURCE]]:
            with self.subTest(parents=parents):
                f = Fixture(); f.api_data["/git/commits/" + MERGE]["parents"] = [{"sha": x} for x in parents]
                self.rejected(f, "P536L2_CI_REAL_MERGE_PARENTS")

    def test_bot_requires_owner_parent_and_published_head(self):
        self.assertEqual(self.resolve(Fixture().bot_dispatch())["execution_sha"], MERGE, "P536L2_CI_PROVEN_BOT")
        f = Fixture().bot_dispatch(); f.api_data["/actions/runs/901"]["actor"] = BOT
        self.rejected(f, "P536L2_CI_PARENT_OWNER")
        f = Fixture().bot_dispatch(); f.receipt["adopted_head"] = SOURCE; f.archive()
        self.rejected(f, "P536L2_CI_PUBLICATION_BINDING")

    def test_parent_attempt_workflow_and_job_are_verified(self):
        for field, value, marker in [
            ("run_attempt", 1, "P536L2_CI_PARENT_ATTEMPT"),
            ("path", ".github/workflows/other.yml", "P536L2_CI_PARENT_WORKFLOW"),
            ("head_branch", "feature/l2", "P536L2_CI_PARENT_WORKFLOW"),
            ("conclusion", "failure", "P536L2_CI_PARENT_STATE")]:
            with self.subTest(field=field):
                f = Fixture().bot_dispatch(); f.api_data["/actions/runs/901"][field] = value
                self.rejected(f, marker)
        f = Fixture().bot_dispatch()
        f.api_data["/actions/runs/901/attempts/2/jobs?per_page=100&page=1"]["jobs"][0]["conclusion"] = "failure"
        self.rejected(f, "P536L2_CI_PUBLISH_JOB_SUCCEEDED")

    def test_receipt_artifact_provenance_digest_and_exact_members(self):
        f = Fixture().bot_dispatch()
        f.api_data["/actions/runs/901/artifacts?per_page=100&page=1"]["artifacts"][0]["workflow_run"]["id"] = 900
        self.rejected(f, "P536L2_CI_ARTIFACT_PROVENANCE")
        f = Fixture().bot_dispatch(); f.downloads[8] += b"changed"
        self.rejected(f, "P536L2_CI_ARTIFACT_DIGEST")
        f = Fixture().bot_dispatch(); f.archive([("../published.json", json.dumps(f.receipt))])
        self.rejected(f, "P536L2_CI_ARTIFACT_MEMBERS")

    def test_adopted_commit_is_one_direct_child(self):
        f = Fixture().bot_dispatch()
        f.api_data["/git/commits/" + HEAD]["parents"] = [{"sha": SOURCE}, {"sha": MAIN}]
        self.rejected(f, "P536L2_CI_PUBLICATION_PARENT")

    def test_no_checkout_fallback_when_merge_is_missing(self):
        f = Fixture(); f.pr["merge_commit_sha"] = None
        self.rejected(f, "P536L2_CI_MERGE_SHA")

    def test_registry_dispatch_rechecks_actual_checkout_and_parents(self):
        f, mod = Fixture(), self.context()
        self.assertEqual(mod.registry_base(f.env, f.event, f.api, f.download, MERGE, [MAIN, HEAD]),
                         {"sha": MAIN, "source": "verified-owner-dispatch-test-merge-first-parent"},
                         "P536L2_CI_REGISTRY_REAL_BASE")
        for actual, parents in [(MAIN, [MAIN, HEAD]), (MERGE, [HEAD, MAIN]), (MERGE, [MAIN])]:
            with self.subTest(actual=actual, parents=parents):
                with self.assertRaisesRegex(mod.Refusal, "P536L2_CI_REGISTRY_ACTUAL_MERGE", msg="P536L2_CI_REGISTRY_ACTUAL_MERGE"):
                    mod.registry_base(f.env, f.event, f.api, f.download, actual, parents)
        self.assertEqual(f.env["GITHUB_SHA"], MAIN, "P536L2_CI_EVENT_SHA_NOT_REWRITTEN")

    def test_original_registry_event_guards_remain(self):
        path = HERE.parent.parent / "tests/registry_migrate.py"
        spec = importlib.util.spec_from_file_location("l2_registry_original_guards", path)
        registry = importlib.util.module_from_spec(spec); spec.loader.exec_module(registry)
        env = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "pull_request", "GITHUB_SHA": MERGE, "PR_HEAD": HEAD}
        def answer(argv, **kwargs):
            return HEAD if argv[-1] == 'HEAD^2' else MAIN
        with patch.dict(os.environ, env, clear=True), patch.object(registry, 'git_head', return_value=MERGE), patch.object(registry, 'run', side_effect=answer):
            self.assertEqual(registry.trusted_base(Path('/synthetic')),
                             {"sha": MAIN, "source": "verified-test-merge-first-parent"}, "P536L2_CI_ORIGINAL_REGISTRY_BASE")
            os.environ['GITHUB_SHA'] = MAIN
            with self.assertRaisesRegex(ValueError, 'R386_CI_CHECKOUT_DIFFERS_FROM_EVENT'):
                registry.trusted_base(Path('/synthetic'))
            os.environ['GITHUB_SHA'], os.environ['PR_HEAD'] = MERGE, SOURCE
            with self.assertRaisesRegex(ValueError, 'R386_CI_TEST_MERGE_SECOND_PARENT'):
                registry.trusted_base(Path('/synthetic'))

    def test_registry_entry_on_real_synthetic_git_merge(self):
        self.context()
        registry_path = HERE.parent.parent / "tests/registry_migrate.py"
        spec = importlib.util.spec_from_file_location("l2_registry_under_test", registry_path)
        registry = importlib.util.module_from_spec(spec); spec.loader.exec_module(registry)
        with tempfile.TemporaryDirectory(prefix="l2-ci-context-") as directory:
            root = Path(directory) / "repo"; root.mkdir()
            runner = Path(directory) / "runner"; runner.mkdir()

            def git(*args):
                result = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-C", str(root), *args],
                                        capture_output=True, text=True, check=True)
                return result.stdout.strip()

            git("init", "-q", "--initial-branch=main")
            git("config", "user.name", "L2 synthetic fixture")
            git("config", "user.email", "l2@example.invalid")
            helper_bytes = (HERE / "l2_integration_context.py").read_bytes()
            stored = root / ".github/scripts/l2_integration_context.py"; stored.parent.mkdir(parents=True)
            stored.write_bytes(helper_bytes)
            git("add", "."); git("commit", "-qm", "synthetic trusted main")
            git("checkout", "-qb", "feature/l2")
            (root / "feature.txt").write_text("feature\n")
            git("add", "."); git("commit", "-qm", "synthetic PR")
            head = git("rev-parse", "HEAD")
            git("checkout", "-q", "main")
            (root / "main.txt").write_text("main\n")
            git("add", "."); git("commit", "-qm", "synthetic main advance")
            main = git("rev-parse", "HEAD")
            git("merge", "-q", "--no-ff", "feature/l2", "-m", "synthetic merge")
            merge = git("rev-parse", "HEAD")
            f = Fixture()
            f.env["GITHUB_SHA"] = main
            f.event["inputs"]["expected_head"] = head
            f.pr["head"]["sha"], f.pr["base"]["sha"], f.pr["merge_commit_sha"] = head, main, merge
            f.api_data["/git/commits/" + merge] = {"sha": merge, "parents": [{"sha": main}, {"sha": head}]}
            helper = runner / "l2-integration-context.py"; helper.write_bytes(helper_bytes)
            event_file = runner / "event.json"; event_file.write_text(json.dumps(f.event))
            f.env.update(GITHUB_ACTIONS="true", RUNNER_TEMP=str(runner), L2_TRUSTED_CONTEXT=str(helper),
                         GITHUB_EVENT_PATH=str(event_file), GH_TOKEN="synthetic-read-token", PATH=os.environ["PATH"])

            class Opener:
                def open(self, request, timeout):
                    route = urllib.parse.urlparse(request.full_url).path.split("/repos/" + REPO, 1)[1]
                    return io.BytesIO(json.dumps(f.api(route)).encode())

            with patch.dict(os.environ, f.env, clear=True), patch("urllib.request.build_opener", return_value=Opener()):
                self.assertEqual(registry.trusted_base(root),
                                 {"sha": main, "source": "verified-owner-dispatch-test-merge-first-parent"},
                                 "P536L2_CI_REGISTRY_REAL_GIT")
                self.assertEqual(os.environ["GITHUB_SHA"], main, "P536L2_CI_REGISTRY_KEEPS_EVENT_SHA")
                helper.write_bytes(helper_bytes + b"# modified\n")
                with self.assertRaisesRegex(ValueError, "P536L2_CI_REGISTRY_TRUSTED_HELPER", msg="P536L2_CI_REGISTRY_TRUSTED_HELPER"):
                    registry.trusted_base(root)

    def test_workflow_routes_every_original_job_through_context(self):
        workflow = (HERE.parent / "workflows/integration-tests.yml").read_text()
        self.assertTrue("workflow_dispatch:" in workflow, "P536L2_CI_DISPATCH_ENTRY")
        self.assertEqual(workflow.count("ref: ${{ needs.integration-context.outputs.execution_sha }}"), 8,
                         "P536L2_CI_ALL_CHECKOUTS_PINNED")
        self.assertIn("P536L2_CI_REGISTRY_CONTEXT", workflow, "P536L2_CI_REGISTRY_CONTEXT")
        self.assertNotIn("--force", workflow, "P536L2_CI_NO_FORCE")
        permissions = workflow.split('permissions:', 1)[1].split('concurrency:', 1)[0]
        self.assertIn('actions: read', permissions, 'P536L2_CI_READ_ONLY_JOBS')
        self.assertNotIn('write', permissions, 'P536L2_CI_READ_ONLY_JOBS')
        self.assertNotIn('GITHUB_SHA=', workflow, 'P536L2_CI_NO_EVENT_SHA_SPOOF')


def withdrawals(output):
    """Named 0/1/0 controls; always restore the original product bytes."""
    output.mkdir(parents=True, exist_ok=True)
    context = HERE / "l2_integration_context.py"
    registry = HERE.parent.parent / "tests/registry_migrate.py"
    cases = [
        ("merge-parents", context,
         '[p.get("sha") for p in merge.get("parents", [])] == [base_sha, expected_head]',
         'isinstance(merge.get("parents"), list)',
         'test_merge_parents_cannot_be_wrong_reordered_or_incomplete', 'P536L2_CI_REAL_MERGE_PARENTS'),
        ("parent-owner", context,
         'identity(parent.get("actor"), OWNER) and identity(parent.get("triggering_actor"), OWNER)',
         'True', 'test_bot_requires_owner_parent_and_published_head', 'P536L2_CI_PARENT_OWNER'),
        ("parent-attempt", context,
         'parent.get("id") == run_id and parent.get("run_attempt") == attempt',
         'parent.get("id") == run_id', 'test_parent_attempt_workflow_and_job_are_verified', 'P536L2_CI_PARENT_ATTEMPT'),
        ("artifact-digest", context,
         'artifact.get("digest") == "sha256:" + hashlib.sha256(raw).hexdigest()',
         'True', 'test_receipt_artifact_provenance_digest_and_exact_members', 'P536L2_CI_ARTIFACT_DIGEST'),
        ("registry-actual-merge", context,
         'actual_head == context["execution_sha"] and actual_parents == [context["base_sha"], context["pr_head"]]',
         'True', 'test_registry_dispatch_rechecks_actual_checkout_and_parents', 'P536L2_CI_REGISTRY_ACTUAL_MERGE'),
        ("registry-trusted-helper", registry,
         "original.returncode == 0 and hashlib.sha256(original.stdout).digest()\n                == hashlib.sha256(helper.read_bytes()).digest()",
         'True', 'test_registry_entry_on_real_synthetic_git_merge', 'P536L2_CI_REGISTRY_TRUSTED_HELPER'),
    ]
    summary = []
    for name, path, old, new, test, marker in cases:
        original = path.read_bytes()
        text = original.decode()
        if text.count(old) != 1:
            raise AssertionError("P536L2_CI_WITHDRAWAL_ANCHOR: " + name)
        command = [sys.executable, '-B', str(Path(__file__).resolve()), 'IntegrationContextTests.' + test]

        def run(stage):
            process = subprocess.run(command, capture_output=True, text=True, check=False, timeout=30)
            raw = process.stdout + process.stderr
            (output / (name + '-' + stage + '.log')).write_text(raw)
            return process.returncode, raw

        before, _ = run('before')
        try:
            path.write_text(text.replace(old, new), newline='\n')
            withdrawn, raw = run('withdrawn')
        finally:
            path.write_bytes(original)
        restored, _ = run('restored')
        if [before, withdrawn, restored] != [0, 1, 0] or marker not in raw or 'FAIL:' not in raw or 'ERROR:' in raw:
            raise AssertionError('P536L2_CI_WITHDRAWAL_JUDGE: ' + name)
        summary.append({'name': name, 'command': command, 'exit_codes': [before, withdrawn, restored], 'assertion': marker})
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == '--withdrawals':
        withdrawals(Path(sys.argv[2]).resolve())
    else:
        unittest.main(verbosity=2)
