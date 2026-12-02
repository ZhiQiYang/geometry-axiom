#!/usr/bin/env python3
"""L3 探針契約測試：真 Git 資料；Docker 介面使用 mock，未驗真容器。"""
from __future__ import annotations

import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

PRODUCT_PATH = Path(__file__).with_name("merge_readiness_probe.py")
probe = None
if PRODUCT_PATH.is_file():
    SPEC = importlib.util.spec_from_file_location("merge_readiness_probe", PRODUCT_PATH)
    probe = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(probe)
IMAGE = "sha256:" + "a" * 64


class ProbeEntrypointTests(unittest.TestCase):
    def test_product_entrypoint_present(self):
        self.assertTrue(PRODUCT_PATH.is_file(), "MR_PROBE_PRODUCT_ENTRYPOINT_PRESENT: 缺少合併就緒探針入口")


class GitFixture:
    """Only hashes data; no fixture script is ever executed on the host."""
    def __init__(self, directory):
        self.directory = Path(directory)
        subprocess.run(["git", "init", "--quiet", "--bare", str(self.directory)], check=True,
                       capture_output=True, env=probe.ENV)
        self.git = probe.GitData(self.directory)
        self.files = {path: b"fixture tool bytes; never execute\n" for paths in probe.TOOLS.values() for path in paths}
        self.files[probe.READER] = b"base reader\n"
        self.files["tests/native-costs.d/example.json"] = b'{"source":"base"}\n'
        self.files[".github/evidence/mutations/refs/example.json"] = b'{"source":"base"}\n'
        self.files[".github/evidence/architecture/example.json"] = b'{"source":"base"}\n'
        self.files["current_geometry.c"] = b"raw\r\nbytes\x00\r\n"
        self.base = self.commit(self.files, [])

    def blob(self, raw):
        return self.git.read("hash-object", "-w", "--stdin", input_bytes=raw).decode().strip()

    def tree(self, files):
        nested = {}
        for path, raw in files.items():
            node = nested
            parts = path.split("/")
            for name in parts[:-1]:
                node = node.setdefault(name, {})
            node[parts[-1]] = raw

        def make(node):
            entries = []
            for name, item in sorted(node.items()):
                if isinstance(item, dict):
                    mode, kind, oid = "040000", "tree", make(item)
                elif isinstance(item, tuple):
                    mode, kind, oid = item
                else:
                    mode, kind, oid = "100644", "blob", self.blob(item)
                entries.append((mode + " " + kind + " " + oid + "\t" + name).encode() + b"\0")
            return self.git.read("mktree", "-z", input_bytes=b"".join(entries)).decode().strip()
        return make(nested)

    def commit(self, files, parents):
        raw = ("tree " + self.tree(files) + "\n" + "".join("parent " + sha + "\n" for sha in parents)
               + "author Fixture <fixture@example.invalid> 1700000000 +0000\n"
               + "committer Fixture <fixture@example.invalid> 1700000000 +0000\n\nfixture\n").encode()
        return self.git.read("hash-object", "-w", "-t", "commit", "--stdin", input_bytes=raw).decode().strip()

    def change(self, changes):
        files = dict(self.files)
        for path, raw in changes.items():
            if raw is None:
                files.pop(path, None)
            else:
                files[path] = raw
        head = self.commit(files, [self.base])
        merge = self.commit(files, [self.base, head])
        return head, merge, files


def worker_result(plan, *, rc=0, different=False, timeout=False, truncated=False):
    value = {key: plan[key] for key in ("schema", "base", "head", "merge", "merge_tree", "tool_base", "group")}
    value["commands"] = []
    for argv in probe.command_plan(plan["group"], plan["base"]):
        row = {"argv": argv, "rc": rc, "timeout": timeout, "truncated": truncated}
        for stream, raw in (("stdout", b"original\x00stdout\r\n"), ("stderr", b"original stderr\n")):
            row[stream] = probe.digest(raw)
            row[stream + "_base64"] = base64.b64encode(raw).decode()
        value["commands"].append(row)
    value["outputs"] = []
    for path in plan["outputs"]:
        before = plan["before"][path]
        after = probe.digest(b"rebuilt\n") if different else before
        value["outputs"].append({"path": path, "before": before, "after": after, "equal": before == after})
    return value


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="l3-probe-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.fixture = GitFixture(self.root / "bare.git")
        self.logs = self.root / "logs"
        self.calls = []

    def fake_docker(self, *, rc=0, different=False, timeout=False, truncated=False,
                    docker_rc=0, mutate=None):
        def run(argv, **kwargs):
            self.calls.append(argv)
            self.assertEqual(argv[:2], ["docker", "run"])
            mount = argv[argv.index("--mount") + 1]
            source = mount.split("src=", 1)[1].split(",dst=", 1)[0]
            plan = json.loads((Path(source) / "plan.json").read_bytes())
            self.assertEqual((Path(source) / "objects.pack").read_bytes()[:4], b"PACK")
            self.assertEqual(os.stat(Path(source) / "driver.py").st_mode & 0o777, 0o444)
            value = worker_result(plan, rc=rc, different=different, timeout=timeout, truncated=truncated)
            if mutate:
                mutate(value)
            return {"rc": docker_rc, "stdout": probe.json_bytes(value), "stderr": b"docker raw log\n",
                    "timeout": False, "truncated": False, "launch_error": False}
        return run

    def execute(self, changes, runner=None, image=IMAGE):
        head, merge, _ = self.fixture.change(changes)
        with mock.patch.object(probe, "bounded_run", side_effect=runner or self.fake_docker()):
            result = probe.probe(self.fixture.directory, self.fixture.base, head, merge, image, self.logs)
        return result

    def group(self, report, name="reader"):
        return next(item for item in report["groups"] if item["id"] == name)

    def missing_reader_blob(self, remote=None):
        raw = b"candidate partial-clone reader\n"
        head, merge, _ = self.fixture.change({probe.READER: raw})
        oid = self.fixture.git.tree(merge)[probe.READER]["oid"]
        (self.fixture.directory / "objects" / oid[:2] / oid[2:]).unlink()
        self.fixture.git._available = None
        self.fixture.git.read("config", "remote.origin.url", remote or probe.FIXED_REMOTE)
        return head, merge, oid, raw

    def fake_blob_network(self, raw, *, fail=False, omit=False):
        real_run = probe.bounded_run
        def run(argv, **kwargs):
            if "fetch" not in argv:
                return real_run(argv, **kwargs)
            self.calls.append(argv)
            self.assertIn(probe.FIXED_REMOTE, argv)
            self.assertIn("--stdin", argv)
            self.assertEqual(kwargs["timeout"], probe.MAX_FETCH_SECONDS)
            self.assertTrue(kwargs["fetch_limits"])
            self.assertNotIn("GH_TOKEN", kwargs["env"])
            self.assertNotIn("GITHUB_TOKEN", kwargs["env"])
            staged = Path(argv[argv.index("--git-dir") + 1])
            self.assertNotEqual(staged, self.fixture.directory)
            self.assertNotIn("example.invalid", (staged / "config").read_text())
            if not fail and not omit:
                imported = probe.GitData(staged).read("hash-object", "-w", "--stdin", input_bytes=raw).decode().strip()
                self.assertEqual(kwargs["input_bytes"], (imported + "\n").encode())
            return {"rc": 128 if fail else 0, "stdout": b"fixture network stdout\n", "stderr": b"fixture network stderr\n",
                    "timeout": False, "truncated": False, "launch_error": False}
        return run

    def test_missing_blob_prefetches_once_before_no_image_plan(self):
        head, merge, oid, raw = self.missing_reader_blob()
        self.fixture.git.read("config", "url.https://example.invalid/.insteadOf", "https://github.com/")
        with mock.patch.dict(os.environ, {"GH_TOKEN": "fixture-token", "GITHUB_TOKEN": "fixture-token"}), \
                mock.patch.object(probe, "bounded_run", side_effect=self.fake_blob_network(raw)), \
                mock.patch.object(probe, "make_snapshot") as snapshot:
            result = probe.probe(self.fixture.directory, self.fixture.base, head, merge, "", self.logs)
        self.assertEqual(self.group(result)["reason"], "immutable_docker_image_unavailable")
        self.assertEqual(result["blob_fetch"]["status"], "available")
        self.assertEqual(result["blob_fetch"]["requested_blob_count"], 1)
        self.assertEqual(len(self.calls), 1)
        snapshot.assert_not_called()
        self.assertEqual(probe.GitData(self.fixture.directory).read("cat-file", "blob", oid), raw)
        self.assertEqual((self.logs / "blob-fetch.stdout").read_bytes(), b"fixture network stdout\n")

    def test_missing_blob_untrusted_remote_is_rejected_before_network(self):
        head, merge, _, _ = self.missing_reader_blob("https://example.invalid/other.git")
        with mock.patch.object(probe, "bounded_run") as runner:
            result = probe.probe(self.fixture.directory, self.fixture.base, head, merge, "", self.logs)
        self.assertEqual(self.group(result)["reason"], "untrusted_blob_remote")
        self.assertEqual(result["blob_fetch"]["status"], "unverified")
        runner.assert_not_called()

    def test_offline_missing_blob_does_not_fetch_or_start_container(self):
        head, merge, _, _ = self.missing_reader_blob()
        with mock.patch.object(probe, "bounded_run") as runner:
            result = probe.probe(self.fixture.directory, self.fixture.base, head, merge, IMAGE, self.logs, offline=True)
        self.assertEqual(self.group(result)["reason"], "offline_missing_required_blobs")
        runner.assert_not_called()

    def test_bounded_blob_transfer_failure_stays_unverified_with_raw_logs(self):
        head, merge, _, raw = self.missing_reader_blob()
        with mock.patch.object(probe, "bounded_run", side_effect=self.fake_blob_network(raw, fail=True)):
            result = probe.probe(self.fixture.directory, self.fixture.base, head, merge, "", self.logs)
        self.assertEqual(self.group(result)["reason"], "bounded_blob_fetch_failed_or_exhausted")
        self.assertEqual(result["blob_fetch"]["commands"][0]["rc"], 128)
        self.assertEqual((self.logs / "blob-fetch.stderr").read_bytes(), b"fixture network stderr\n")

    def test_success_exit_without_requested_blob_is_not_accepted(self):
        head, merge, _, raw = self.missing_reader_blob()
        with mock.patch.object(probe, "bounded_run", side_effect=self.fake_blob_network(raw, omit=True)):
            result = probe.probe(self.fixture.directory, self.fixture.base, head, merge, "", self.logs)
        self.assertEqual(self.group(result)["reason"], "fetched_blob_identity_or_type_mismatch")

    def test_missing_blob_request_budget_is_checked_before_fetch(self):
        head, merge, _, _ = self.missing_reader_blob()
        with mock.patch.object(probe, "MAX_FETCH_OIDS", 0), mock.patch.object(probe, "bounded_run") as runner:
            result = probe.probe(self.fixture.directory, self.fixture.base, head, merge, "", self.logs)
        self.assertEqual(self.group(result)["reason"], "bounded_blob_fetch_scope_exceeded")
        runner.assert_not_called()

    def test_reader_three_commands_and_original_logs_bound_to_real_merge(self):
        result = self.execute({probe.READER: b"candidate reader\n"})
        item = self.group(result)
        self.assertEqual(item["status"], "reproduced")
        self.assertEqual(len(item["commands"]), 3)
        self.assertEqual(result["merge_tree"], self.fixture.git.commit(result["merge"])["tree"])
        self.assertEqual(result["tool_base"], self.fixture.base)
        self.assertFalse(result["formal_gate"])
        self.assertFalse(result["authorship_proven"])
        log = self.logs / item["commands"][0]["stdout"]["path"]
        self.assertEqual(log.read_bytes(), b"original\x00stdout\r\n")
        self.assertEqual(item["commands"][0]["stdout_sha256"], probe.digest(log.read_bytes())["sha256"])
        self.assertEqual(item["outputs"][0]["before"], probe.digest(b"candidate reader\n"))

    def test_reader_different_bytes_are_reported_without_claiming_authorship(self):
        item = self.group(self.execute({probe.READER: b"candidate\n"}, self.fake_docker(different=True)))
        self.assertEqual(item["status"], "different")
        self.assertFalse(item["outputs"][0]["equal"])

    def test_nonzero_command_is_unverified_not_manual_generation_proof(self):
        item = self.group(self.execute({probe.READER: b"candidate\n"}, self.fake_docker(rc=1)))
        self.assertEqual(item["status"], "unverified")
        self.assertIn("no_authorship_conclusion", item["reason"])
        self.assertEqual(item["commands"][0]["rc"], 1)

    def test_timeout_and_truncated_logs_cannot_pass(self):
        for option in ({"timeout": True}, {"truncated": True}):
            with self.subTest(option=option):
                item = self.group(self.execute({probe.READER: b"candidate\n"}, self.fake_docker(**option)))
                self.assertEqual(item["status"], "unverified")

    def test_validator_success_does_not_claim_regeneration(self):
        for path, name in (("tests/native-costs.d/example.json", "native_registry"),
                           (".github/evidence/mutations/refs/example.json", "mutation_evidence"),
                           (".github/evidence/architecture/example.json", "architecture_evidence")):
            with self.subTest(group=name):
                item = self.group(self.execute({path: b'{"new":1}\n'}), name)
                self.assertEqual(item["status"], "validated")
                self.assertIn("not_regeneration_or_authorship_proof", item["reason"])

    def test_new_native_origin_without_network_stays_unverified(self):
        result = self.execute({"tests/native-costs.d/example.json": b'{"new":1}\n'}, self.fake_docker(rc=1))
        item = self.group(result, "native_registry")
        self.assertEqual(item["status"], "unverified")
        self.assertEqual(item["commands"][0]["argv"],
                         ["python3", "-I", "-B", "tests/native_registry.py", "--root", ".", "--verify-ci",
                          "--trusted-base", self.fixture.base])

    def test_readonly_checker_output_mutation_is_not_validated(self):
        result = self.execute({".github/evidence/architecture/example.json": b'{"new":1}\n'},
                              self.fake_docker(different=True))
        self.assertEqual(self.group(result, "architecture_evidence")["status"], "unverified")

    def test_irrelevant_change_never_starts_docker(self):
        result = self.execute({"geometry-web/app.js": b"product data\n"})
        self.assertEqual({item["status"] for item in result["groups"]}, {"not_applicable"})
        self.assertEqual(self.calls, [])

    def test_changed_trusted_reader_tool_is_recorded_and_not_executed(self):
        result = self.execute({probe.READER: b"candidate\n", "geometry-guide/sync_axiom_reader.py": b"changed\n"})
        item = self.group(result)
        self.assertEqual(item["status"], "unverified")
        self.assertEqual(item["tool_changes"][0]["path"], "geometry-guide/sync_axiom_reader.py")
        self.assertNotEqual(item["tool_changes"][0]["base"]["oid"], item["tool_changes"][0]["merge"]["oid"])
        self.assertEqual(self.calls, [])

    def test_new_runtime_sibling_module_is_not_treated_as_trusted_base_tool(self):
        result = self.execute({probe.READER: b"candidate\n", "geometry-guide/new_helper.py": b"new helper data\n"})
        self.assertEqual(self.group(result)["status"], "unverified")
        self.assertEqual(self.calls, [])

    def test_transitive_runtime_paths_and_native_extensions_are_unverified(self):
        for path in ("geometry-core/helpers/new.py", "geometry-web/node_modules/new/index.js",
                     ".github/scripts/new.pth", "tests/new.so", "anywhere/new.pyc", "anywhere/new.ts", "anywhere/new.wasm"):
            with self.subTest(path=path):
                result = self.execute({".github/evidence/architecture/example.json": b"new evidence data\n",
                                       path: b"inert fixture bytes\n"})
                item = self.group(result, "architecture_evidence")
                self.assertEqual(item["status"], "unverified")
                self.assertEqual(item["tool_changes"][0]["path"], path)
        self.assertEqual(self.calls, [])

    def test_executable_mode_change_without_known_extension_is_unverified(self):
        executable = ("100755", "blob", self.fixture.blob(b"inert fixture bytes\n"))
        result = self.execute({probe.READER: b"candidate\n", "new-command": executable})
        self.assertEqual(self.group(result)["status"], "unverified")
        self.assertEqual(self.calls, [])

    def test_reader_json_data_change_can_reproduce_but_script_change_cannot(self):
        old = (b'<script id="clause-data" type="application/json">{"value":1}</script>'
               b'<script id="reader-script">const unchanged = 1;</script>')
        data_change = old.replace(b'"value":1', b'"value":2')
        code_change = old.replace(b'unchanged = 1', b'unchanged = 2')
        self.assertEqual(probe.reader_code_identity(old), probe.reader_code_identity(data_change))
        self.assertNotEqual(probe.reader_code_identity(old), probe.reader_code_identity(code_change))
        self.fixture.files[probe.READER] = old
        self.fixture.base = self.fixture.commit(self.fixture.files, [])
        self.assertEqual(self.group(self.execute({probe.READER: data_change}))["status"], "reproduced")
        item = self.group(self.execute({probe.READER: code_change}))
        self.assertEqual(item["status"], "unverified")
        self.assertEqual(item["tool_changes"][0]["reason"], "embedded_executable_script_changed")

    def test_reader_regex_surface_in_comments_or_data_cannot_hide_code_changes(self):
        base = (b'<script id="clause-data" type="application/json">{}</script>'
                b'<script id="reader-script">const fixed = 1;</script>')
        variants = [b'<!-- <script id="reader-script">fixture text</script> -->' + base,
                    base.replace(b'>{}</script>', b'><script id="reader-script">fixture text</script>', 1),
                    base.replace(b'id="clause-data"', b'id="clause-data" id="reader-script"', 1)]
        for value in variants:
            with self.subTest(value=value):
                self.assertNotEqual(probe.reader_code_identity(base), probe.reader_code_identity(value))

    def test_registry_test_code_change_is_conservative_unverified(self):
        result = self.execute({"tests/native-costs.d/example.json": b"new data\n", "tests/test_new.py": b"new test data\n"})
        self.assertEqual(self.group(result, "native_registry")["status"], "unverified")
        self.assertEqual(self.calls, [])

    def test_missing_required_tool_does_not_fall_back_to_candidate(self):
        result = self.execute({probe.READER: b"candidate\n", "tests/test_axiom_reader.py": None})
        self.assertEqual(self.group(result)["missing_tools"], ["tests/test_axiom_reader.py"])
        self.assertEqual(self.calls, [])

    def test_floating_or_missing_image_is_unverified_and_never_pulled(self):
        for image in ("", "python:latest", "sha256:bad"):
            with self.subTest(image=image):
                self.assertEqual(self.group(self.execute({probe.READER: b"candidate\n"}, image=image))["status"], "unverified")
        self.assertEqual(self.calls, [])

    def test_local_image_id_and_registry_digest_are_accepted(self):
        for image in (IMAGE, "ghcr.io/example/tool@" + IMAGE):
            argv = probe.docker_argv(image, self.root, "fixture")
            self.assertIn(image, argv)
            self.assertIn("--pull=never", argv)

    def test_docker_flags_remove_credentials_network_and_host_write_mounts(self):
        argv = probe.docker_argv(IMAGE, self.root, "fixture")
        for option in ("--network=none", "--read-only", "--user=65532:65532", "--cap-drop=ALL",
                       "--security-opt=no-new-privileges:true", "--pids-limit=128", "--memory=1024m",
                       "--memory-swap=1024m", "--cpus=1", "--ipc=none"):
            self.assertIn(option, argv)
        self.assertEqual(argv.count("--mount"), 1)
        self.assertTrue(argv[argv.index("--mount") + 1].endswith(",dst=/input,readonly"))
        self.assertNotIn("--privileged", argv)
        self.assertNotIn("--env", argv)
        self.assertNotIn("--env-file", argv)
        self.assertNotIn("/var/run/docker.sock", " ".join(argv))
        self.assertEqual(argv[argv.index(IMAGE) + 1], "-i")
        self.assertNotIn("GH_TOKEN", " ".join(argv))
        self.assertNotIn("GITHUB_TOKEN", " ".join(argv))

    def test_invalid_mount_path_is_rejected(self):
        with self.assertRaisesRegex(probe.Unverified, "unsafe_mount"):
            probe.docker_argv(IMAGE, self.root / "comma,name", "fixture")

    def test_docker_unavailable_is_unverified_but_report_survives(self):
        result = self.execute({probe.READER: b"candidate\n"}, self.fake_docker(docker_rc=125))
        self.assertEqual(self.group(result)["status"], "unverified")
        self.assertEqual(self.group(result)["container"]["rc"], 125)
        self.assertEqual(self.group(result, "native_registry")["status"], "not_applicable")

    def test_worker_wrong_merge_tree_is_not_accepted(self):
        result = self.execute({probe.READER: b"candidate\n"},
                              self.fake_docker(mutate=lambda value: value.update(merge_tree="0" * 40)))
        self.assertEqual(self.group(result)["reason"], "worker_identity_mismatch")

    def test_worker_wrong_log_hash_is_not_accepted(self):
        def corrupt(value):
            value["commands"][0]["stdout"]["sha256"] = "0" * 64
        result = self.execute({probe.READER: b"candidate\n"}, self.fake_docker(mutate=corrupt))
        self.assertEqual(self.group(result)["reason"], "worker_log_identity")

    def test_worker_cannot_substitute_command_or_omit_a_reader_phase(self):
        def substitute(value):
            value["commands"][0]["argv"] = ["python3", "other.py"]
        for mutate, reason in ((substitute, "worker_command_mismatch"),
                               (lambda value: value["commands"].pop(), "worker_command_coverage")):
            with self.subTest(reason=reason):
                result = self.execute({probe.READER: b"candidate\n"}, self.fake_docker(mutate=mutate))
                self.assertEqual(self.group(result)["reason"], reason)

    def test_worker_input_digest_is_bound_to_host_git_merge_bytes(self):
        def corrupt(value):
            output = value["outputs"][0]
            output["before"] = output["after"] = probe.digest(b"unrelated\n")
        result = self.execute({probe.READER: b"candidate\n"}, self.fake_docker(mutate=corrupt))
        self.assertEqual(self.group(result)["reason"], "worker_input_not_merge_tree_bytes")

    def test_worker_cannot_label_different_bytes_equal(self):
        def corrupt(value):
            value["outputs"][0]["equal"] = True
        result = self.execute({probe.READER: b"candidate\n"}, self.fake_docker(different=True, mutate=corrupt))
        self.assertEqual(self.group(result)["reason"], "worker_byte_comparison_mismatch")

    def test_worker_malformed_output_remains_a_reported_unverified_result(self):
        for change in (lambda value: value.update(outputs=[None]),
                       lambda value: value["outputs"][0].pop("before"),
                       lambda value: value["outputs"][0].update(unexpected="data")):
            with self.subTest(change=change):
                result = self.execute({probe.READER: b"candidate\n"}, self.fake_docker(mutate=change))
                self.assertEqual(self.group(result)["reason"], "worker_output_coverage")

    def test_docker_timeout_forcibly_removes_named_container(self):
        calls = []
        def unavailable(argv, **kwargs):
            calls.append(argv)
            return {"rc": -9, "stdout": b"", "stderr": b"", "timeout": argv[1] == "run",
                    "truncated": False, "launch_error": False}
        result = self.execute({probe.READER: b"candidate\n"}, unavailable)
        self.assertEqual(self.group(result)["status"], "unverified")
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1], ["docker", "rm", "-f", calls[0][calls[0].index("--name") + 1]])

    def test_duplicate_json_keys_and_nonfinite_values_are_rejected(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
            with self.subTest(raw=raw), self.assertRaises(probe.Unverified):
                probe.strict_json(raw)

    def test_unrelated_commit_cannot_be_presented_as_test_merge(self):
        head, _, _ = self.fixture.change({probe.READER: b"candidate\n"})
        with mock.patch.object(probe, "bounded_run") as runner:
            result = probe.probe(self.fixture.directory, self.fixture.base, head, head, IMAGE, self.logs)
        self.assertIn("test_merge_parents", result["error"])
        runner.assert_not_called()

    def test_linked_or_submodule_snapshot_is_unverified_without_execution(self):
        for item in (("120000", "blob", self.fixture.blob(b"ordinary-target")),
                     ("160000", "commit", self.fixture.base)):
            with self.subTest(item=item):
                result = self.execute({probe.READER: b"candidate\n", "special": item})
                self.assertIn("linked_or_special_tree_entry", result["error"])
        self.assertEqual(self.calls, [])

    def test_snapshot_has_only_explicit_objects_and_restores_exact_crlf_bytes(self):
        head, merge, files = self.fixture.change({probe.READER: b"candidate\n", ".gitattributes": b"*.c text eol=lf\n"})
        shas = {"base": self.fixture.base, "head": head, "merge": merge}
        commits = {key: self.fixture.git.commit(sha) for key, sha in shas.items()}
        trees = {key: self.fixture.git.tree(sha) for key, sha in shas.items()}
        exported = self.root / "input"
        exported.mkdir()
        metadata = probe.make_snapshot(self.fixture.git, commits, trees, exported)
        self.assertIn("other history unavailable", metadata["history"])
        plan = {**shas, "merge_tree": commits["merge"]["tree"]}
        restored = self.root / "restored"
        probe.restore_snapshot(plan, restored, exported / "objects.pack")
        self.assertEqual((restored / "current_geometry.c").read_bytes(), files["current_geometry.c"])
        self.assertEqual(probe.GitData(restored / ".git").commit(merge)["tree"], plan["merge_tree"])
        config = (restored / ".git/config").read_text()
        self.assertNotIn("remote", config)
        self.assertNotIn("extraheader", config.lower())

    def test_reader_thin_snapshot_keeps_tree_but_omits_unrelated_evidence_blobs(self):
        changes = {probe.READER: b"candidate\n", "evidence/unrelated.bin": b"unrelated evidence payload\n",
                   "geometry-core/unused.h": b"unused header\n", "root.scene": b"scene\n",
                   "geometry-guide/witness/example.svg": b"witness\n",
                   "current_geometry.c": b'#include "geometry-core/unusual.data"\r\n',
                   "geometry-core/unusual.data": b"included source text\n"}
        head, merge, files = self.fixture.change(changes)
        shas = {"base": self.fixture.base, "head": head, "merge": merge}
        commits = {key: self.fixture.git.commit(sha) for key, sha in shas.items()}
        trees = {key: self.fixture.git.tree(sha) for key, sha in shas.items()}
        selected = probe.reader_paths(self.fixture.git, trees["merge"])
        self.assertIn("geometry-core/unused.h", selected)
        self.assertIn("geometry-core/unusual.data", selected)
        self.assertIn("root.scene", selected)
        self.assertIn("geometry-guide/witness/example.svg", selected)
        self.assertNotIn("evidence/unrelated.bin", selected)
        exported = self.root / "thin-input"
        exported.mkdir()
        metadata = probe.make_snapshot(self.fixture.git, commits, trees, exported, selected)
        self.assertFalse(metadata["complete_blob_snapshot"])
        self.assertLess(metadata["selected_blob_count"], metadata["total_blob_count"])
        restored = self.root / "thin-restored"
        probe.restore_snapshot({**shas, "merge_tree": commits["merge"]["tree"], "included_paths": selected},
                               restored, exported / "objects.pack")
        self.assertEqual((restored / "current_geometry.c").read_bytes(), files["current_geometry.c"])
        self.assertFalse((restored / "evidence/unrelated.bin").exists())
        restored_git = probe.GitData(restored / ".git")
        self.assertEqual(restored_git.commit(merge)["tree"], commits["merge"]["tree"])
        with self.assertRaises(probe.Unverified):
            restored_git.read("show", merge + ":evidence/unrelated.bin")

    def test_complete_snapshot_failure_does_not_block_reader_probe(self):
        original = probe.make_snapshot
        def controlled(git, commits, trees, destination, selected_paths=None):
            if selected_paths is None:
                raise probe.Unverified("fixture_complete_snapshot_over_budget")
            return original(git, commits, trees, destination, selected_paths)
        with mock.patch.object(probe, "make_snapshot", side_effect=controlled):
            result = self.execute({probe.READER: b"candidate\n", "tests/native-costs.d/example.json": b"new cost data\n"})
        self.assertEqual(self.group(result)["status"], "reproduced")
        self.assertEqual(self.group(result, "native_registry")["status"], "unverified")
        self.assertIn("complete_snapshot_over_budget", self.group(result, "native_registry")["reason"])

    def test_private_worker_refuses_host_execution_before_reading_plan(self):
        with mock.patch.object(probe.os, "getuid", return_value=0):
            with self.assertRaisesRegex(probe.Unverified, "private_worker_requires"):
                probe.worker(self.root / "absent-plan.json")

    def test_snapshot_budget_failure_preserves_unaffected_not_applicable_groups(self):
        with mock.patch.object(probe, "MAX_SNAPSHOT_BYTES", 4096):
            result = self.execute({probe.READER: b"x" * 10000})
        self.assertEqual(self.group(result)["status"], "unverified")
        self.assertEqual(self.group(result, "native_registry")["status"], "not_applicable")
        self.assertEqual(self.calls, [])

    def test_bounded_child_logs_are_real_bytes_and_limits_are_fail_closed(self):
        normal = probe.bounded_run([sys.executable, "-I", "-c", "import sys;sys.stdout.buffer.write(b'raw\\x00log')"])
        self.assertEqual(normal["stdout"], b"raw\x00log")
        self.assertFalse(normal["truncated"])
        overflow = probe.bounded_run([sys.executable, "-I", "-c", "print('x'*1000)"], limit=10)
        self.assertEqual(len(overflow["stdout"]), 10)
        self.assertTrue(overflow["truncated"])
        timed = probe.bounded_run([sys.executable, "-I", "-c", "import time;time.sleep(1)"], timeout=0.05)
        self.assertTrue(timed["timeout"])
        self.assertNotEqual(timed["rc"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
