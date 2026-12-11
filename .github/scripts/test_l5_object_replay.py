"""Git-object replay tests using local Git as a mock objects API.

No GitHub request is made.  These tests verify request contents, object hashes,
parent order and refusal handling, not the behaviour of the real GitHub API.
The migration payloads are synthetic text/binary files, not evidence receipts.
"""
from __future__ import annotations

import base64
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
TOOL = HERE / "l5_continuation.py"
IDENTITY = {"name": "Geometry evidence train", "email": "evidence-train@example.invalid",
            "date": "2000-01-01T00:00:00+00:00"}


def git(root, *args, input=None, check=True, extra=None):
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                        "GIT_DEFAULT_HASH": "sha1", "GIT_TERMINAL_PROMPT": "0"})
    for role in ("AUTHOR", "COMMITTER"):
        for key, value in IDENTITY.items():
            environment["GIT_" + role + "_" + key.upper()] = value
    environment.update(extra or {})
    result = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull,
                             "-c", "commit.gpgsign=false", *args], cwd=root, env=environment,
                            input=input, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    if check and result.returncode:
        raise AssertionError("L5_OBJECT_FIXTURE_GIT: " + result.stderr.decode("utf-8", "replace"))
    return result


def text(root, *args, **kwargs):
    return git(root, *args, **kwargs).stdout.decode("utf-8").strip()


class LocalObjectsAPI:
    """Independently write API payloads using Git, never returning a copied SHA."""
    def __init__(self, root, wrong=None):
        self.root = root
        self.wrong = wrong
        self.calls = []

    def __call__(self, path, token, method="GET", body=None):
        if method != "POST" or path not in ("/git/blobs", "/git/trees", "/git/commits"):
            raise AssertionError("L5_OBJECT_NO_REFS: " + method + " " + path)
        event = {"path": path, "method": method, "body": body}
        self.calls.append(event)
        if path == "/git/blobs":
            if body["encoding"] != "base64":
                raise AssertionError("L5_OBJECT_BASE64_REQUIRED")
            raw = base64.b64decode(body["content"], validate=True)
            oid = text(self.root, "hash-object", "-w", "--stdin", input=raw)
        elif path == "/git/trees":
            # A separate index applies the API's base tree and path delta.  No
            # source tree SHA is supplied to this mock as an expected result.
            index = self.root.parent / "api-tree.index"
            index.unlink(missing_ok=True)
            environment = {"GIT_INDEX_FILE": str(index)}
            git(self.root, "read-tree", body["base_tree"], extra=environment)
            records = []
            for item in body["tree"]:
                if item["type"] != "blob":
                    raise AssertionError("L5_OBJECT_REGULAR_BLOB_REQUIRED")
                if item["sha"] is None:
                    records.append("0 " + "0" * 40 + "\t" + item["path"] + "\0")
                else:
                    if text(self.root, "cat-file", "-t", item["sha"]) != "blob":
                        raise AssertionError("L5_OBJECT_BLOB_BEFORE_TREE")
                    records.append(item["mode"] + " " + item["sha"] + "\t" + item["path"] + "\0")
            git(self.root, "update-index", "-z", "--index-info",
                input="".join(records).encode("utf-8"), extra=environment)
            oid = text(self.root, "write-tree", extra=environment)
        else:
            if text(self.root, "cat-file", "-t", body["tree"]) != "tree":
                raise AssertionError("L5_OBJECT_TREE_BEFORE_COMMIT")
            arguments = ["commit-tree", body["tree"]]
            for parent in body["parents"]:
                if text(self.root, "cat-file", "-t", parent) != "commit":
                    raise AssertionError("L5_OBJECT_PARENT_BEFORE_CHILD")
                arguments += ["-p", parent]
            environment = {}
            for role in ("author", "committer"):
                for key, value in body[role].items():
                    environment["GIT_" + role.upper() + "_" + key.upper()] = value
            oid = text(self.root, *arguments, input=body["message"].encode("utf-8"), extra=environment)
        event["actual_sha"] = oid
        event["reported_sha"] = "0" * 40 if path == self.wrong else oid
        return {"sha": event["reported_sha"]}


class ObjectReplayTests(unittest.TestCase):
    def require_tool(self, marker):
        self.assertTrue(TOOL.is_file(), marker)
        spec = importlib.util.spec_from_file_location("_l5_object_controller_under_test", TOOL)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def fixture(self):
        temporary = tempfile.TemporaryDirectory(prefix="l5-object-api-")
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        source, server = folder / "source", folder / "server"
        source.mkdir()
        server.mkdir()
        git(source, "init", "-q", "-b", "main")
        (source / "keep.txt").write_bytes(b"unchanged fixture\n")
        (source / "obsolete.txt").write_bytes(b"removed by fixture migration\n")
        (source / "mode.txt").write_bytes(b"mode-only fixture\n")
        (source / "migration.txt").write_bytes(b"legacy fixture\n")
        git(source, "add", "-A")
        git(source, "commit", "-qm", "synthetic root")
        base = text(source, "rev-parse", "HEAD")
        git(source, "checkout", "-qb", "feature", base)
        (source / "feature.txt").write_bytes(b"original PR input\n")
        git(source, "add", "-A")
        git(source, "commit", "-qm", "original member")
        feature = text(source, "rev-parse", "HEAD")
        git(source, "checkout", "-q", "main")
        (source / "main.txt").write_bytes(b"advanced main input\n")
        git(source, "add", "-A")
        git(source, "commit", "-qm", "advanced main")
        main = text(source, "rev-parse", "HEAD")
        git(source, "checkout", "-q", "feature")
        (source / "migration.txt").write_bytes("immutable fixture 版本二\n".encode("utf-8"))
        binary = bytes(range(256)) + b"\0\xff\r\n"
        (source / "candidate.bin").write_bytes(binary)
        (source / "copy.bin").write_bytes(binary)
        nested = source / "nested" / "objects"
        nested.mkdir(parents=True)
        (nested / "payload.bin").write_bytes(binary)
        (source / "obsolete.txt").unlink()
        git(source, "add", "-A")
        git(source, "update-index", "--chmod=+x", "mode.txt")
        migration_tree = text(source, "write-tree")
        migration = text(source, "commit-tree", migration_tree, "-p", feature,
                         input="synthetic migration：保留原件\n".encode("utf-8"))
        merged_tree = text(source, "merge-tree", "--write-tree", main, migration)
        parents = [main, feature, migration]
        arguments = ["commit-tree", merged_tree]
        for parent in parents:
            arguments += ["-p", parent]
        head = text(source, *arguments, input="synthetic unreviewed merge\n\nthree parents\n".encode())
        git(server, "init", "-q")
        git(server, "fetch", "-q", "--no-tags", "--no-write-fetch-head", str(source), main, feature)
        self.assertNotEqual(git(server, "cat-file", "-e", head, check=False).returncode, 0,
                            "L5_OBJECT_REMOTE_STARTS_WITH_INPUTS_ONLY")
        self.assertNotEqual(git(server, "cat-file", "-e", migration, check=False).returncode, 0,
                            "L5_OBJECT_REMOTE_STARTS_WITH_INPUTS_ONLY")
        return {"source": source, "server": server, "inputs": [main, feature],
                "migration": migration, "head": head, "parents": parents, "binary": binary}

    def refs(self, root):
        return git(root, "for-each-ref", "--format=%(refname) %(objectname)").stdout

    def test_upload_reconstructs_blob_tree_commit_and_multi_parent_order(self):
        tool = self.require_tool("L5_OBJECT_REPLAY_EXACT")
        data = self.fixture()
        before = {name: self.refs(data[name]) for name in ("source", "server")}
        remote = LocalObjectsAPI(data["server"])
        with mock.patch.object(tool, "api", side_effect=remote):
            tool.upload_objects(data["source"], data["head"], data["inputs"], "synthetic-token")
        commits = [event for event in remote.calls if event["path"] == "/git/commits"]
        self.assertEqual([event["actual_sha"] for event in commits], [data["migration"], data["head"]],
                         "L5_OBJECT_PARENT_UPLOAD_ORDER")
        self.assertEqual(commits[-1]["body"]["parents"], data["parents"], "L5_OBJECT_ALL_PARENTS")
        for commit in (data["migration"], data["head"]):
            self.assertEqual(git(data["server"], "cat-file", "commit", commit).stdout,
                             git(data["source"], "cat-file", "commit", commit).stdout, "L5_OBJECT_REPLAY_EXACT")
        self.assertEqual(text(data["server"], "rev-parse", data["head"] + "^{tree}"),
                         text(data["source"], "rev-parse", data["head"] + "^{tree}"), "L5_OBJECT_REPLAY_EXACT")
        self.assertEqual(git(data["server"], "show", data["head"] + ":candidate.bin").stdout,
                         data["binary"], "L5_OBJECT_BINARY_BYTES")
        self.assertEqual(git(data["server"], "show", data["head"] + ":nested/objects/payload.bin").stdout,
                         data["binary"], "L5_OBJECT_NESTED_DELTA")
        self.assertTrue(text(data["server"], "ls-tree", data["head"], "mode.txt").startswith("100755 "),
                        "L5_OBJECT_MODE_DELTA")
        self.assertEqual(text(data["server"], "ls-tree", data["head"], "obsolete.txt"), "", "L5_OBJECT_DELETE_DELTA")
        blobs = [event["actual_sha"] for event in remote.calls if event["path"] == "/git/blobs"]
        self.assertEqual(len(blobs), len(set(blobs)), "L5_OBJECT_BLOB_DEDUPLICATION")
        self.assertEqual({name: self.refs(data[name]) for name in before}, before, "L5_OBJECT_NO_REF_UPDATE")

    def wrong_sha(self, tool, kind, marker):
        data = self.fixture()
        before = {name: self.refs(data[name]) for name in ("source", "server")}
        remote = LocalObjectsAPI(data["server"], "/git/" + kind)
        with mock.patch.object(tool, "api", side_effect=remote):
            with self.assertRaisesRegex(ValueError, "L5_OBJECT", msg=marker):
                tool.upload_objects(data["source"], data["head"], data["inputs"], "synthetic-token")
        self.assertEqual(remote.calls[-1]["path"], "/git/" + kind, marker)
        self.assertEqual(remote.calls[-1]["reported_sha"], "0" * 40, marker)
        self.assertEqual({name: self.refs(data[name]) for name in before}, before, "L5_OBJECT_NO_REF_UPDATE")

    def test_wrong_blob_sha_refuses_without_ref_update(self):
        tool = self.require_tool("L5_OBJECT_BLOB_SHA_REQUIRED")
        self.wrong_sha(tool, "blobs", "L5_OBJECT_BLOB_SHA_REQUIRED")

    def test_wrong_tree_sha_refuses_without_ref_update(self):
        tool = self.require_tool("L5_OBJECT_TREE_SHA_REQUIRED")
        self.wrong_sha(tool, "trees", "L5_OBJECT_TREE_SHA_REQUIRED")

    def test_wrong_commit_sha_refuses_without_ref_update(self):
        tool = self.require_tool("L5_OBJECT_COMMIT_SHA_REQUIRED")
        self.wrong_sha(tool, "commits", "L5_OBJECT_COMMIT_SHA_REQUIRED")


if __name__ == "__main__":
    unittest.main()
