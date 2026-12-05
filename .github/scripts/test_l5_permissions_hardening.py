"""L5 permission regressions: local Git, fake HTTP/apt, no network or credentials."""
from __future__ import annotations
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
WORKFLOW = HERE.parent / "workflows" / "l5-continuation.yml"


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()


def job_guard(source, job):
    block = re.search(r"^  " + job + r":\n(.*?)(?=^  [A-Za-z_-]+:|\Z)", source, re.M | re.S).group(1)
    match = re.search(r"^    if: ([^\n]*)\n((?:      [^\n]*\n)*)", block, re.M)
    return (match.group(2) if match.group(1) == ">-" else match.group(1)).strip()


def atom(term, context):
    if term == "inputs.publish":
        return context.get(term) is True
    match = re.fullmatch(r"((?:github|inputs)\.[a-z_]+|vars\.[A-Z0-9_]+)\s*(==|!=)\s*'([^']*)'", term)
    if not match:
        raise AssertionError("L5H_JOB_GUARD_GRAMMAR: " + term)
    key, operator, value = match.groups()
    return (context.get(key) == value) == (operator == "==")


def permits(condition, context):
    # The workflow's grammar is intentionally small: a conjunction whose terms
    # are comparisons or one parenthesised disjunction of comparisons. Unknown
    # syntax fails the contract instead of being evaluated as Python or shell.
    for term in condition.split("&&"):
        term = term.strip()
        if term.startswith("(") and term.endswith(")"):
            if not any(atom(part.strip(), context) for part in term[1:-1].split("||")):
                return False
        elif not atom(term, context):
            return False
    return True


def parsed_guards(source, job):
    # The regex reader above is what CI always runs. When PyYAML is installed,
    # also read the job through a real YAML parser so the two cannot diverge.
    guards = [job_guard(source, job)]
    try:
        import yaml
    except ImportError:
        return guards
    guards.append(yaml.safe_load(source)["jobs"][job]["if"])
    return guards


class PermissionHardeningTests(unittest.TestCase):
    def tool(self):
        spec = importlib.util.spec_from_file_location("l5_permission_subject", HERE / "l5_continuation.py")
        result = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(result)
        return result

    def valid_context(self):
        return {"github.repository": "ZhiQiYang/geometry-axiom", "github.repository_owner_id": "59477728",
                "github.actor": "ZhiQiYang", "github.triggering_actor": "ZhiQiYang",
                "github.ref": "refs/heads/main", "github.event_name": "workflow_dispatch",
                "github.workflow_ref": "ZhiQiYang/geometry-axiom/.github/workflows/l5-continuation.yml@refs/heads/main",
                "inputs.publish": True, "inputs.mode": "resume", "vars.L5_PUBLISH_APPROVED": "true"}

    def test_prepare_and_publish_gate_every_identity_before_runner_allocation(self):
        source = WORKFLOW.read_text()
        for job in ("prepare", "publish"):
            guard = job_guard(source, job)
            self.assertTrue(permits(guard, self.valid_context()), "L5H_JOB_VALID_CONTROL")
            for key, value in self.valid_context().items():
                if not key.startswith("github."):
                    continue
                bad = {**self.valid_context(), key: "untrusted-context"}
                with self.subTest(job=job, key=key):
                    self.assertFalse(permits(guard, bad), "L5H_JOB_IDENTITY: " + job + ":" + key)

    def test_publish_opt_out_and_report_still_have_no_write_job(self):
        guard = job_guard(WORKFLOW.read_text(), "publish")
        for changes in ({"inputs.publish": False}, {"inputs.mode": "report"}):
            self.assertFalse(permits(guard, {**self.valid_context(), **changes}), "L5H_PUBLISH_OPT_OUT")

    def test_publish_stays_off_until_repository_variable_explicitly_approves(self):
        # 決策包 5a（2026-12-05）：准合併但只用報告模式；publish 等審批關卡設好後另准。
        # 未設定的 repo 變數在 GitHub 運算式裡是空字串，因此預設必須關閉寫入工作。
        source = WORKFLOW.read_text()
        guard = job_guard(source, "publish")
        approved = self.valid_context()
        self.assertTrue(permits(guard, approved), "L5H_PUBLISH_REPORT_ONLY: positive control")
        for mode in ("resume", "train"):
            for value in (None, "", "false", "0", "1", "yes"):
                context = {**approved, "inputs.mode": mode}
                if value is None:
                    context.pop("vars.L5_PUBLISH_APPROVED")
                else:
                    context["vars.L5_PUBLISH_APPROVED"] = value
                with self.subTest(mode=mode, value=value):
                    self.assertFalse(permits(guard, context), "L5H_PUBLISH_REPORT_ONLY: " + mode + ":" + repr(value))
        unapproved = {key: value for key, value in approved.items() if not key.startswith("vars.")}
        self.assertTrue(permits(job_guard(source, "prepare"), {**unapproved, "inputs.mode": "report"}),
                        "L5H_REPORT_NEEDS_NO_APPROVAL")
        jobs = re.findall(r"^  ([A-Za-z_-]+):\n", source.split("\njobs:\n", 1)[1], re.M)
        for job in jobs:
            block = re.search(r"^  " + job + r":\n(.*?)(?=^  [A-Za-z_-]+:|\Z)", source, re.M | re.S).group(1)
            if re.search(r"(?m)^\s+contents:\s*write\s*$", block):
                with self.subTest(write_job=job):
                    self.assertFalse(permits(job_guard(source, job), unapproved), "L5H_PUBLISH_REPORT_ONLY: write job " + job)

    def test_resume_and_train_prepare_stay_off_until_publish_is_approved(self):
        # 決策包 5a（2026-12-05）：「准合併但只用報告模式」。resume／train 的準備只為 publish
        # 產生候選，因此和 publish 一樣，要等 repo 變數 L5_PUBLISH_APPROVED 為 true 才執行。
        source = WORKFLOW.read_text()
        approved = {**self.valid_context(), "inputs.publish": False}
        unapproved = {key: value for key, value in approved.items() if not key.startswith("vars.")}
        for guard in parsed_guards(source, "prepare"):
            self.assertTrue(permits(guard, {**unapproved, "inputs.mode": "report"}),
                            "L5H_PREPARE_REPORT_ONLY: report needs no approval")
            for mode in ("resume", "train"):
                self.assertTrue(permits(guard, {**approved, "inputs.mode": mode}),
                                "L5H_PREPARE_REPORT_ONLY: approved " + mode + " control")
                for value in (None, "", "false", "0", "1", "yes"):
                    context = {**approved, "inputs.mode": mode}
                    if value is None:
                        context.pop("vars.L5_PUBLISH_APPROVED")
                    else:
                        context["vars.L5_PUBLISH_APPROVED"] = value
                    with self.subTest(mode=mode, value=value):
                        self.assertFalse(permits(guard, context),
                                         "L5H_PREPARE_REPORT_ONLY: " + mode + ":" + repr(value))
                        self.assertFalse(permits(guard, {**context, "inputs.publish": True}),
                                         "L5H_PREPARE_REPORT_ONLY: " + mode + ":" + repr(value) + ":publish")

    def test_container_base_is_immutable_and_not_build_arg_overrideable(self):
        source = (HERE / "l5-preparation.Dockerfile").read_text()
        bases = re.findall(r"^FROM\s+([^\n]+)", source, re.M)
        self.assertEqual(len(bases), 1, "L5H_IMAGE_ONE_BASE")
        self.assertRegex(bases[0], r"^docker\.io/library/ubuntu:24\.04@sha256:[0-9a-f]{64}$", "L5H_IMAGE_DIGEST")
        self.assertNotRegex(source, r"(?m)^ARG\s", "L5H_IMAGE_NO_OVERRIDE")

    def test_apt_has_only_one_fixed_snapshot_with_archive_signature_check(self):
        path = HERE / "l5-preparation.sources"
        self.assertTrue(path.is_file(), "L5H_APT_SNAPSHOT_REQUIRED")
        source = path.read_text()
        self.assertRegex(source, r"(?m)^URIs: http://snapshot\.ubuntu\.com/ubuntu/[0-9]{8}T[0-9]{6}Z/$", "L5H_APT_SNAPSHOT_REQUIRED")
        self.assertEqual(source.count("URIs:"), 1, "L5H_APT_NO_LIVE_FALLBACK")
        self.assertIn("Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg", source, "L5H_APT_SIGNATURE")
        self.assertNotRegex(source, r"(?i)trusted:\s*yes|trusted=yes|allow-insecure", "L5H_APT_SIGNATURE")
        docker = (HERE / "l5-preparation.Dockerfile").read_text()
        self.assertIn("rm -f /etc/apt/sources.list /etc/apt/sources.list.d/*", docker, "L5H_APT_NO_LIVE_FALLBACK")
        self.assertIn("COPY l5-preparation.sources /etc/apt/sources.list.d/ubuntu.sources", docker, "L5H_APT_SNAPSHOT_REQUIRED")
        self.assertIn("l5-install-packages.sh", docker, "L5H_APT_PINNED_INSTALL_ENTRY")
        lock = HERE / "l5-preparation-releases.sha256"
        self.assertTrue(lock.is_file(), "L5H_APT_RELEASE_BYTES_PINNED")
        rows = lock.read_text().splitlines()
        self.assertEqual(len(rows), 3, "L5H_APT_RELEASE_BYTES_PINNED")
        expected = {"snapshot.ubuntu.com_ubuntu_20261120T000000Z_dists_" + suite + "_InRelease"
                    for suite in ("noble", "noble-updates", "noble-security")}
        self.assertEqual({row.split()[1] for row in rows}, expected, "L5H_APT_RELEASE_BYTES_PINNED")
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}  [A-Za-z0-9_.-]+", row) for row in rows), "L5H_APT_RELEASE_BYTES_PINNED")
        self.assertIn("COPY l5-preparation-releases.sha256 /usr/local/share/l5-preparation/releases.sha256", docker, "L5H_APT_RELEASE_BYTES_PINNED")

    def run_installer(self, missing=False, failed_install=False, empty=False, changed_release=False):
        installer = HERE / "l5-install-packages.sh"
        self.assertTrue(installer.is_file(), "L5H_APT_EXACT_PACKAGE_VERSIONS")
        temporary = tempfile.TemporaryDirectory(prefix="l5-apt-fixture-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        binaries = root / "bin"
        binaries.mkdir()
        log = root / "calls.log"
        indexes = root / "indexes"
        indexes.mkdir()
        release = indexes / "synthetic_InRelease"
        release.write_bytes(b"synthetic index bytes; this is not a production signature\n")
        lock = root / "releases.sha256"
        lock.write_text(hashlib.sha256(release.read_bytes()).hexdigest() + "  synthetic_InRelease\n")
        if changed_release:
            release.write_bytes(b"a different snapshot with different package hashes\n")
        sources = {
            "dpkg": "#!/bin/sh\nprintf '%s\\n' amd64\n",
            "apt-get": "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$L5_FIXTURE_LOG\"\n" +
                       ("[ \"$1\" != install ] || exit 42\n" if failed_install else ""),
            "apt-cache": "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$L5_FIXTURE_LOG\"\nprintf '  Candidate: %s\\n' " + ("''" if empty else "'(none)'" if missing else "'1:2.3-4ubuntu5'") + "\n",
            "dpkg-query": "#!/bin/sh\nprintf '%s\\n' 'fixture=1:2.3-4ubuntu5'\n",
        }
        for name, source in sources.items():
            path = binaries / name
            path.write_text(source)
            path.chmod(0o755)
        result = subprocess.run(["sh", str(installer), str(root / "locks"), str(lock), str(indexes)],
            env={"PATH": str(binaries) + ":/usr/bin:/bin", "L5_FIXTURE_LOG": str(log)},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        return result, log.read_text() if log.exists() else "", root

    def test_exact_versions_are_taken_from_fixed_indexes_and_saved(self):
        result, calls, root = self.run_installer()
        self.assertEqual(result.returncode, 0, "L5H_APT_PINNED_INSTALL_SUCCESS: " + result.stderr.decode())
        expected = [name + "=1:2.3-4ubuntu5" for name in ("python3", "git", "build-essential", "nodejs", "ca-certificates")]
        install = next(line for line in calls.splitlines() if line.startswith("install "))
        for value in expected:
            self.assertIn(value, install.split(), "L5H_APT_EXACT_PACKAGE_VERSIONS")
        self.assertEqual((root / "locks" / "direct.lock").read_text().splitlines(), expected, "L5H_APT_EXACT_PACKAGE_VERSIONS")
        self.assertEqual((root / "locks" / "installed.lock").read_text(), "fixture=1:2.3-4ubuntu5\n", "L5H_APT_TRANSITIVE_MANIFEST")

    def test_absent_version_and_package_install_failure_stop_build(self):
        for options in ({"missing": True}, {"empty": True}):
            result, calls, root = self.run_installer(**options)
            self.assertNotEqual(result.returncode, 0, "L5H_APT_NO_VERSION_NO_BUILD")
            self.assertNotIn("install ", calls, "L5H_APT_NO_VERSION_NO_BUILD")
        result, calls, root = self.run_installer(failed_install=True)
        self.assertNotEqual(result.returncode, 0, "L5H_APT_FAILURE_NO_BUILD")
        self.assertFalse((root / "locks" / "installed.lock").exists(), "L5H_APT_FAILURE_NO_BUILD")

    def test_changed_release_bytes_stop_before_package_resolution(self):
        result, calls, root = self.run_installer(changed_release=True)
        self.assertNotEqual(result.returncode, 0, "L5H_APT_RELEASE_HASH_REQUIRED")
        self.assertNotIn("policy ", calls, "L5H_APT_RELEASE_HASH_REQUIRED")
        self.assertNotIn("install ", calls, "L5H_APT_RELEASE_HASH_REQUIRED")

    def synthetic_history(self):
        temporary = tempfile.TemporaryDirectory(prefix="l5-cas-fixture-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "user.name", "Synthetic test")
        git(root, "config", "user.email", "test@example.invalid")
        heads = []
        for index in range(3):
            (root / "fixture.txt").write_text(str(index) + "\n")
            git(root, "add", "fixture.txt")
            git(root, "commit", "-qm", "synthetic " + str(index))
            heads.append(git(root, "rev-parse", "HEAD"))
        git(root, "update-ref", "refs/heads/fixture/pr-1", heads[0])
        return root, heads

    def fixture_service(self, root, calls):
        def request(path, token=None, method="GET", body=None):
            calls.append((path, method, body))
            if path == "/graphql":
                data = body["variables"]["input"]
                updates = data["refUpdates"]
                self.assertEqual(len(updates), 1, "L5H_CAS_ONE_TARGET")
                update = updates[0]
                self.assertIs(update["force"], False, "L5H_CAS_NEVER_FORCE")
                before = git(root, "rev-parse", update["name"])
                if update.get("beforeOid") != before:
                    return {"data": {"updateRefs": None}, "errors": [{"message": "synthetic expected-old mismatch"}]}
                result = subprocess.run(["git", "merge-base", "--is-ancestor", before, update["afterOid"]], cwd=root)
                if result.returncode:
                    return {"data": {"updateRefs": None}, "errors": [{"message": "synthetic non fast-forward"}]}
                git(root, "update-ref", update["name"], update["afterOid"], update["beforeOid"])
                return {"data": {"updateRefs": {"clientMutationId": data["clientMutationId"]}}}
            # Unsupported API requests are recorded but never change a ref.
            return {"message": "no atomic precondition"}
        return request

    def test_raced_ref_is_rejected_even_when_update_would_be_fast_forward(self):
        root, (old, concurrent, new) = self.synthetic_history()
        tool = self.tool()
        package = {"mode": "resume", "target": "fixture/pr-1", "old": old, "new": new}
        # Another approved writer moved the branch after the last snapshot.
        git(root, "update-ref", "refs/heads/fixture/pr-1", concurrent, old)
        before = git(root, "show-ref")
        calls = []
        with mock.patch.object(tool, "api", side_effect=self.fixture_service(root, calls)):
            result = tool.publish_ref(package, "fixture-token")
        self.assertEqual([(p, m) for p, m, _ in calls], [("/graphql", "POST")], "L5H_EXPECTED_OLD_ATOMIC")
        self.assertEqual(calls[0][2]["variables"]["input"]["refUpdates"][0].get("beforeOid"), old,
                         "L5H_EXPECTED_OLD_ATOMIC")
        self.assertIsNot(result["published"], True, "L5H_EXPECTED_OLD_ATOMIC")
        self.assertEqual(git(root, "show-ref"), before, "L5H_EXPECTED_OLD_ZERO_REF_WRITES")
        self.assertEqual(len(calls), 1, "L5H_CAS_NO_RETRY_OR_FALLBACK")

    def test_matching_old_updates_one_branch_without_force(self):
        root, (old, _, new) = self.synthetic_history()
        tool = self.tool()
        calls = []
        main = git(root, "rev-parse", "refs/heads/main")
        with mock.patch.object(tool, "api", side_effect=self.fixture_service(root, calls)):
            result = tool.publish_ref({"mode": "resume", "target": "fixture/pr-1", "old": old, "new": new}, "fixture-token")
        self.assertIs(result["published"], True, "L5H_MATCHING_OLD_CONTROL")
        self.assertEqual(git(root, "rev-parse", "refs/heads/fixture/pr-1"), new, "L5H_MATCHING_OLD_CONTROL")
        self.assertEqual(git(root, "rev-parse", "refs/heads/main"), main, "L5H_MAIN_UNCHANGED")
        self.assertEqual(calls[0][0], "/graphql", "L5H_ATOMIC_API_REQUIRED")

    def test_graphql_errors_or_unbound_response_are_unknown_and_never_retried(self):
        tool = self.tool()
        package = {"mode": "resume", "target": "fixture/pr-1", "old": "b" * 40, "new": "c" * 40}
        for value in ({"errors": [{"message": "synthetic error"}]},
                      {"data": {"updateRefs": {"clientMutationId": "wrong request"}}},
                      {"data": {"updateRefs": None}}, {"object": {"sha": package["new"]}}):
            with self.subTest(value=value), mock.patch.object(tool, "api", return_value=value) as remote:
                result = tool.publish_ref(package, "fixture-token")
                self.assertIsNone(result["published"], "L5H_CAS_UNCONFIRMED_IS_UNKNOWN")
                self.assertEqual(result["outcome"], "unknown", "L5H_CAS_UNCONFIRMED_IS_UNKNOWN")
                self.assertEqual(remote.call_count, 1, "L5H_CAS_NO_RETRY_OR_FALLBACK")

    def test_missing_or_noncommit_old_is_refused_before_any_api_call(self):
        tool = self.tool()
        for old in (None, "", "0" * 40, "not-an-oid", True):
            package = {"mode": "resume", "target": "fixture/pr-1", "old": old, "new": "c" * 40}
            with self.subTest(old=old), mock.patch.object(tool, "api") as remote:
                with self.assertRaisesRegex(ValueError, "L5_EXPECTED_OLD", msg="L5H_CAS_OLD_REQUIRED"):
                    tool.publish_ref(package, "fixture-token")
                remote.assert_not_called()

    def test_graphql_response_with_success_and_errors_is_still_unknown(self):
        tool = self.tool()
        package = {"mode": "resume", "target": "fixture/pr-1", "old": "b" * 40, "new": "c" * 40}
        def answer(path, token, method, body):
            value = body.get("variables", {}).get("input", {})
            return {"data": {"updateRefs": {"clientMutationId": value.get("clientMutationId")}},
                    "errors": [{"message": "synthetic ambiguous response"}]}
        with mock.patch.object(tool, "api", side_effect=answer):
            result = tool.publish_ref(package, "fixture-token")
        self.assertIsNone(result["published"], "L5H_CAS_ERRORS_NEVER_SUCCESS")

    def test_atomic_request_uses_graphql_endpoint(self):
        tool = self.tool()
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"data": {}}'
        with mock.patch.object(tool.urllib.request, "urlopen", return_value=response) as remote:
            tool.api("/graphql", "fixture-token", "POST", {"query": "fixture"})
        self.assertEqual(remote.call_args.args[0].full_url, "https://api.github.com/graphql", "L5H_CAS_ENDPOINT")

    def test_prepare_replay_object_upload_and_final_race_control_end_to_end(self):
        import test_l5_continuation as continuation_fixture
        import test_l5_object_replay as object_fixture
        for race in (False, True):
            with self.subTest(race=race):
                tool = self.tool()
                helper = continuation_fixture.ContinuationTests("test_prepare_and_independent_replay_preserve_head_tree_and_parents")
                self.addCleanup(helper.doCleanups)
                data = helper.synthetic_repo(tool)
                old, _ = data.independent_heads()
                snapshot = helper.snapshot(tool, data.main, [old])
                package = tool.prepare_one(data.repo, snapshot, [1], "resume", data.output, "12-1")
                packages = helper.write_package(tool, data.folder, snapshot, package)
                server = data.folder / "synthetic-api-repo"
                server.mkdir()
                git(server, "init", "-q")
                git(server, "fetch", "-q", "--no-tags", str(data.repo), data.main, old)
                git(server, "update-ref", "refs/heads/main", data.main)
                git(server, "update-ref", "refs/heads/fixture/pr-1", old)
                objects = object_fixture.LocalObjectsAPI(server)
                refs = []
                update = self.fixture_service(server, refs)
                concurrent = package["migrations"][0]["prepared_head"]
                self.assertNotEqual(concurrent, old, "L5H_E2E_REAL_MIGRATION_PARENT")
                def service(path, token, method="GET", body=None):
                    if path in ("/git/blobs", "/git/trees", "/git/commits"):
                        return objects(path, token, method, body)
                    if race:
                        git(server, "update-ref", "refs/heads/fixture/pr-1", concurrent, old)
                    return update(path, token, method, body)
                with mock.patch.dict(os.environ, helper.authorized(tool, data.main), clear=True), \
                        mock.patch.object(tool, "capture", return_value=snapshot), \
                        mock.patch.object(tool, "api", side_effect=service):
                    result = tool.publish(data.repo, snapshot, "1", "resume", "12-1", packages, "fixture-token")
                self.assertTrue(objects.calls, "L5H_E2E_REAL_OBJECT_REPLAY")
                self.assertEqual(len(refs), 1, "L5H_E2E_SINGLE_REF_ATTEMPT")
                self.assertEqual(refs[0][:2], ("/graphql", "POST"), "L5H_E2E_EXPECTED_OLD")
                self.assertEqual(refs[0][2]["variables"]["input"]["refUpdates"][0].get("beforeOid"), old,
                                 "L5H_E2E_EXPECTED_OLD")
                self.assertEqual(result["ok"], not race, "L5H_E2E_EXPECTED_OLD")
                self.assertEqual(git(server, "rev-parse", "refs/heads/fixture/pr-1"),
                                 concurrent if race else package["new"], "L5H_E2E_EXPECTED_OLD")
                self.assertEqual(git(server, "rev-parse", "refs/heads/main"), data.main, "L5H_E2E_MAIN_UNCHANGED")


if __name__ == "__main__":
    unittest.main()
