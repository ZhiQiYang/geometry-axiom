"""Synthetic Git/orchestration tests; these are NOT product mutation receipts.

The trusted fixture adapter exercises process/root binding and immutable union.
It does not implement or weaken the production receipt validator.  Before the
train tool exists the first regression runs an actual ordinary Git merge, whose
selector conflict is an assertion failure rather than an unavailable import.
"""
from __future__ import annotations

import hashlib
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
TOOL = HERE / "evidence_train.py"
STORE = ".github/evidence/mutations"
SCHEMA = "geometry-mutation-record-plan/2"


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(root, *args, input=None, check=True):
    result = subprocess.run(["git", *args], cwd=root, input=input,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and result.returncode:
        raise AssertionError(result.stderr.decode(errors="replace"))
    return result


# Deliberately outside every input repository.  Only the orchestration tests
# replace the trusted production adapters with this executable test double.
FIXTURE_ADAPTER = r'''
import hashlib, json, os, pathlib, subprocess, sys
def digest(raw): return hashlib.sha256(raw).hexdigest()
def encoded(value): return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
def arg(name):
    return pathlib.Path(sys.argv[sys.argv.index(name)+1])
def git(root,*args):
    return subprocess.check_output(["git",*args],cwd=root).decode().strip()
mode=sys.argv[1]
root=arg("--root")
store=arg("--store") if "--store" in sys.argv else root/".github/evidence/mutations"
head=git(root,"rev-parse","HEAD")
tree=git(root,"rev-parse","HEAD^{tree}")
log=os.environ.get("TRAIN_FIXTURE_PROCESS_LOG")
if log:
    with open(log,"a") as f: f.write(json.dumps({"pid":os.getpid(),"mode":mode,"head":head})+"\n")
if mode=="migrate":
    for p in sorted((store/"refs").glob("*.json")):
        raw=p.read_bytes(); ref=json.loads(raw)
        if ref.get("schema")=="geometry-mutation-record-selector/2": continue
        if ref.get("schema")!="fixture-only/ref/1": raise ValueError("fixture source invalid")
        rid=ref["id"]; key=ref["record"]["source_key"]
        target=store/"candidates"/rid/key/(digest(raw)+".json")
        target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(raw)
        p.write_bytes(encoded({"schema":"geometry-mutation-record-selector/2","id":rid}))
    print(json.dumps({"schema":"fixture-only/migration","head":head,"integrity_ok":True}))
elif mode=="check":
    print(json.dumps({"ok":True,"inputKey":digest((root/"A.input").read_bytes()),
                      "origins":[],"fixture_only":True}))
elif mode=="plan":
    ids=json.loads((root/"ids.json").read_bytes())
    table={}; rerun=[]; blocking=[]
    for rid in ids:
        key=digest((root/(rid+".input")).read_bytes())
        candidates=[]
        for p in sorted((store/"candidates"/rid).glob("*/*.json")):
            raw=p.read_bytes()
            if digest(raw)!=p.stem: raise ValueError("fixture candidate hash differs")
            ref=json.loads(raw)
            if ref.get("id")!=rid or ref["record"]["source_key"]!=p.parent.name:
                raise ValueError("fixture candidate source differs")
            verdict="killed" if ref["record"]["source_key"]==key else "stale"
            candidates.append({"candidate_sha256":p.stem,"verdict":verdict,
               "execution_head":ref["record"]["execution_head"],
               "origin_summary_sha256":ref["origin"],
               "record":ref["record"]})
        fresh=[x for x in candidates if x["verdict"]=="killed"]
        same={json.dumps(x["record"],sort_keys=True) for x in fresh}
        if len(same)>1: verdict="ambiguous"; blocking.append(rid); selected=None
        elif fresh: verdict="killed"; selected=fresh[0]
        else: verdict="stale" if candidates else "unrun"; rerun.append(rid); selected=None
        table[rid]={"verdict":verdict,"stale_why":"fixture closure changed" if rid in rerun else None,
                    "expected_input_key":key,"selected":selected,"candidates":candidates}
    if os.environ.get("TRAIN_FIXTURE_WRONG_HEAD"): head="0"*40
    if os.environ.get("TRAIN_FIXTURE_WRITE_UNTRACKED"):
        (root/"ignored-new-input.py").write_text("unexpected source input\n")
    print(json.dumps({"schema":"geometry-mutation-record-plan/2","head":head,"tree":tree,
      "integrity_ok":True,"strict_exit":int(bool(rerun or blocking)),"current_ids":ids,
      "records":table,"rerun_ids":rerun,"blocking_ids":blocking,
      "binary_bytes_reverified":False,"fixture_only":True}))
else: raise ValueError("unexpected fixture operation")
'''


def load_tool():
    spec = importlib.util.spec_from_file_location("evidence_train_under_test", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EvidenceTrainTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="y5-train-fixture-")
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.repo = self.folder / "source"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.name", "Synthetic train fixture")
        git(self.repo, "config", "user.email", "fixture@example.invalid")
        (self.repo / "A.input").write_bytes(b"original dependency\n")
        (self.repo / "ids.json").write_bytes(canonical(["A"]))
        (self.repo / "shared.txt").write_text("base\n")
        (self.repo / STORE / "refs").mkdir(parents=True)
        (self.repo / STORE / "seed.json").write_bytes(canonical({"fixture_only": True}))
        self.put_ref("seed")
        self.main = self.commit("synthetic base")
        self.adapter = self.folder / "trusted_fixture_adapter.py"
        self.adapter.write_text(FIXTURE_ADAPTER)
        self.output = self.folder / "published"

    def put_ref(self, origin, execution="a" * 40):
        record = {"source_key": sha((self.repo / "A.input").read_bytes()),
                  "execution_head": execution, "fixture_only": True}
        ref = {"schema": "fixture-only/ref/1", "id": "A",
               "origin": sha(origin.encode()), "record": record}
        (self.repo / STORE / "refs/A.json").write_bytes(canonical(ref))

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", message)
        return git(self.repo, "rev-parse", "HEAD").stdout.decode().strip()

    def branch(self, name, base=None):
        git(self.repo, "checkout", "-q", "-B", name, base or self.main)

    def independent_heads(self):
        self.branch("left")
        (self.repo / "left.txt").write_text("left source\n")
        self.put_ref("left")
        left = self.commit("left independent source and same-record origin")
        self.branch("right")
        (self.repo / "right.txt").write_text("right source\n")
        self.put_ref("right")
        right = self.commit("right independent source and same-record origin")
        return left, right

    def implementation(self):
        tool = load_tool()
        patches = mock.patch.multiple(tool, RECORDS_TOOL=self.adapter,
                                      ARCHITECTURE_TOOL=self.adapter)
        return tool, patches

    def assemble(self, heads, *, output=True):
        tool, patches = self.implementation()
        with patches:
            return tool.assemble(self.repo, self.main,
                                 [(index + 1, head) for index, head in enumerate(heads)],
                                 self.output if output else None)

    def snapshot_source(self):
        return {p.relative_to(self.repo).as_posix(): sha(p.read_bytes())
                for p in self.repo.rglob("*") if p.is_file() and not p.is_symlink()}

    def test_independent_receipts_union_is_immutable(self):
        left, right = self.independent_heads()
        if not TOOL.exists():
            # Existing behaviour before this tool: actual normal Git merging
            # fails on different refs/A.json even though the source edits and
            # original records are independent/identical, respectively.
            legacy = self.folder / "legacy"
            git(self.folder, "clone", "--no-local", "-q", str(self.repo), str(legacy))
            git(legacy, "config", "user.name", "Synthetic train fixture")
            git(legacy, "config", "user.email", "fixture@example.invalid")
            git(legacy, "checkout", "-q", self.main)
            git(legacy, "merge", "--no-edit", left)
            result = git(legacy, "merge", "--no-edit", right, check=False)
            self.assertEqual(result.returncode, 0,
                             "TRAIN_INDEPENDENT_SOURCE_AND_EVIDENCE_UNION: "
                             + result.stdout.decode(errors="replace")
                             + result.stderr.decode(errors="replace"))
            return
        result = self.assemble([left, right])
        self.assertEqual(len(result["prefixes"]), 2)
        self.assertTrue(self.output.is_dir())
        repo = self.output / "repo"
        final = result["prefixes"][-1]
        for name in ("left.txt", "right.txt"):
            self.assertTrue(git(repo, "cat-file", "-e", final["head"] + ":" + name).returncode == 0)
        names = git(repo, "ls-tree", "-r", "--name-only", final["head"], STORE).stdout.decode()
        self.assertEqual(sum("/candidates/A/" in line for line in names.splitlines()), 3)
        self.assertEqual(final["mutations"]["strict_exit"], 0)
        self.assertFalse(final["merge_ready"])
        self.assertTrue(final["review_required"])
        for origin in ("seed", "left", "right"):
            self.assertIn(sha(origin.encode()), json.dumps(final["mutations"]))

    def test_prefix_cannot_borrow_terminal_receipt(self):
        self.branch("prefix-one")
        (self.repo / "A.input").write_bytes(b"changed dependency\n")
        first = self.commit("source changes before new evidence")
        self.branch("prefix-two", first)
        self.put_ref("fresh-tail", execution="b" * 40)
        second = self.commit("receipt arrives at the tail")
        result = self.assemble([first, second])
        first_result, last_result = result["prefixes"]
        self.assertEqual(first_result["mutations"]["rerun_ids"], ["A"],
                         "TRAIN_PREFIX_CANNOT_BORROW_TERMINAL_RECEIPT")
        self.assertEqual(last_result["mutations"]["rerun_ids"], [])
        self.assertEqual(first_result["mutations"]["strict_exit"], 1)
        self.assertEqual(last_result["mutations"]["strict_exit"], 0)
        self.assertNotEqual(first_result["head"], last_result["head"])
        for prefix in result["prefixes"]:
            self.assertEqual(prefix["mutations"]["head"], prefix["head"])
            self.assertEqual(prefix["mutations"]["tree"], prefix["tree"])

    def test_source_conflict_refuses_without_publication(self):
        self.branch("left")
        (self.repo / "shared.txt").write_text("left\n")
        left = self.commit("left conflicts")
        self.branch("right")
        (self.repo / "shared.txt").write_text("right\n")
        right = self.commit("right conflicts")
        with self.assertRaisesRegex(ValueError, "SOURCE_CONFLICT.*shared.txt"):
            self.assemble([left, right])
        self.assertFalse(self.output.exists(), "TRAIN_SOURCE_CONFLICT_FAILS_WITH_ZERO_PUBLICATION")

    def test_original_checkout_and_objects_unchanged(self):
        heads = self.independent_heads()
        (self.repo / "dirty-untracked.txt").write_text("preserve dirty original\n")
        (self.repo / "shared.txt").write_text("preserve dirty tracked file\n")
        before = self.snapshot_source()
        self.assemble(heads)
        self.assertEqual(before, self.snapshot_source(),
                         "TRAIN_ORIGINAL_CHECKOUT_AND_OBJECTS_UNCHANGED")
        self.assertFalse((self.output / "repo/.git/objects/info/alternates").exists())

    def test_wrong_prefix_status_binding_refuses(self):
        left, right = self.independent_heads()
        with mock.patch.dict(os.environ, TRAIN_FIXTURE_WRONG_HEAD="1"):
            with self.assertRaisesRegex(ValueError, "STATUS_BINDING"):
                self.assemble([left, right])
        self.assertFalse(self.output.exists())

    def test_freshness_uses_distinct_child_processes(self):
        left, right = self.independent_heads()
        log = self.folder / "processes.jsonl"
        with mock.patch.dict(os.environ, TRAIN_FIXTURE_PROCESS_LOG=str(log)):
            result = self.assemble([left, right])
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        plans = [call for call in calls if call["mode"] == "plan"]
        self.assertEqual(len(plans), 2)
        self.assertEqual(len({call["pid"] for call in plans}), 2)
        self.assertEqual([call["head"] for call in plans],
                         [row["head"] for row in result["prefixes"]])

    def test_same_hash_path_with_different_bytes_refuses(self):
        (self.repo / STORE / "objects").mkdir()
        path = self.repo / STORE / "objects" / ("a" * 64 + ".json")
        path.write_bytes(b"base object\n")
        self.main = self.commit("synthetic occupied CAS name")
        self.branch("changed-object")
        path.write_bytes(b"different bytes under same name\n")
        head = self.commit("bad duplicate immutable name")
        with self.assertRaisesRegex(ValueError, "IMMUTABLE_COLLISION|CAS_HASH"):
            self.assemble([head])
        self.assertFalse(self.output.exists())

    def test_linked_evidence_refuses_before_adapter(self):
        self.branch("linked")
        (self.repo / STORE / "linked.json").symlink_to(self.adapter)
        head = self.commit("malicious linked evidence")
        log = self.folder / "processes.jsonl"
        with mock.patch.dict(os.environ, TRAIN_FIXTURE_PROCESS_LOG=str(log)):
            with self.assertRaisesRegex(ValueError, "TREE_MODE|SYMLINK"):
                self.assemble([head])
        self.assertFalse(self.output.exists())
        self.assertFalse(log.exists())

    def test_dry_run_publishes_nothing(self):
        heads = self.independent_heads()
        before = self.snapshot_source()
        result = self.assemble(heads, output=False)
        self.assertFalse(result["published"])
        self.assertEqual(len(result["prefixes"]), 2)
        self.assertFalse(self.output.exists())
        self.assertEqual(before, self.snapshot_source())

    def test_existing_destination_is_not_replaced(self):
        self.output.mkdir()
        marker = self.output / "keep.txt"
        marker.write_text("keep me")
        left, right = self.independent_heads()
        with self.assertRaisesRegex(ValueError, "DESTINATION"):
            self.assemble([left, right])
        self.assertEqual(marker.read_text(), "keep me")
        self.assertEqual(list(self.output.iterdir()), [marker])

    def test_prepublication_io_failure_publishes_nothing(self):
        left, right = self.independent_heads()
        tool, patches = self.implementation()
        with patches, mock.patch.object(tool.os, "rename",
                                        side_effect=OSError("injected before commit point")):
            with self.assertRaisesRegex(OSError, "injected"):
                tool.assemble(self.repo, self.main, [(1, left), (2, right)], self.output)
        self.assertFalse(self.output.exists(), "TRAIN_PRECOMMIT_IO_FAILURE_PUBLISHES_NOTHING")

    def test_competing_publisher_lock_is_not_removed(self):
        left, right = self.independent_heads()
        lock = self.folder / ".published.lock"
        lock.write_text("another publisher owns this lock")
        with self.assertRaisesRegex(ValueError, "DESTINATION_LOCK"):
            self.assemble([left, right])
        self.assertTrue(lock.is_file(), "TRAIN_PUBLISH_LOCK_OWNERSHIP")
        self.assertEqual(lock.read_text(), "another publisher owns this lock",
                         "TRAIN_PUBLISH_LOCK_OWNERSHIP")
        self.assertFalse(self.output.exists())

    def test_postrename_sync_failure_reports_published(self):
        left, right = self.independent_heads()
        tool, patches = self.implementation()
        original_fsync = tool.os.fsync
        def injected(descriptor):
            if self.output.exists():
                raise OSError("injected after rename")
            return original_fsync(descriptor)
        with patches, mock.patch.object(tool.os, "fsync", side_effect=injected):
            result = tool.assemble(self.repo, self.main, [(1, left), (2, right)], self.output)
        self.assertTrue(result["published"], "TRAIN_POSTCOMMIT_FAILURE_MUST_NOT_CLAIM_ZERO_PUBLICATION")
        self.assertFalse(result["parent_directory_synced"])
        self.assertTrue((self.output / "train.json").is_file())

    def test_postcommit_lock_cleanup_failure_reports_published(self):
        left, right = self.independent_heads()
        tool, patches = self.implementation()
        original_unlink = Path.unlink
        lock = self.folder / ".published.lock"
        def injected(path, *args, **kwargs):
            if path == lock and self.output.exists():
                raise OSError("injected publication lock cleanup failure")
            return original_unlink(path, *args, **kwargs)
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = [str(TOOL), "--repo", str(self.repo), "--main", self.main,
                "--pr", "1=" + left, "--pr", "2=" + right, "--output", str(self.output)]
        with patches, mock.patch.object(Path, "unlink", new=injected), \
                mock.patch.object(tool.sys, "argv", argv), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = tool.main()
        self.assertEqual(code, 0, "TRAIN_POSTCOMMIT_CLEANUP_TRUTH: output_exists="
                         + str(self.output.exists()) + "; " + stderr.getvalue())
        result = json.loads(stdout.getvalue())
        self.assertTrue(result["published"], "TRAIN_POSTCOMMIT_CLEANUP_TRUTH")
        self.assertIn("lock cleanup failure", result["cleanup_warning"])
        self.assertTrue((self.output / "train.json").is_file())
        self.assertTrue(lock.exists(), "failed cleanup is reported, not silently hidden")

    def test_bad_candidate_is_not_hidden_by_green(self):
        self.branch("bad-candidate")
        key = sha((self.repo / "A.input").read_bytes())
        candidate = self.repo / STORE / "candidates/A" / key / ("0" * 64 + ".json")
        candidate.parent.mkdir(parents=True)
        candidate.write_bytes((self.repo / STORE / "refs/A.json").read_bytes())
        head = self.commit("unselected malformed candidate beside a valid receipt")
        with self.assertRaisesRegex(ValueError, "CAS_HASH"):
            self.assemble([head])
        self.assertFalse(self.output.exists(), "TRAIN_BAD_CANDIDATE_IS_NOT_HIDDEN_BY_GREEN")

    def test_ambiguous_candidates_refuse_without_publication(self):
        self.branch("ambiguous")
        self.put_ref("same-input-different-execution", execution="b" * 40)
        head = self.commit("another applicable but unequal record")
        with self.assertRaisesRegex(ValueError, "MUTATION_BLOCKED"):
            self.assemble([head])
        self.assertFalse(self.output.exists(), "TRAIN_AMBIGUITY_IS_NOT_A_GREEN_SELECTION")

    def test_immutable_union_compares_original_bytes(self):
        tool, _ = self.implementation()
        current = {".github/evidence/architecture/a/b/raw.stdout": b"first"}
        with self.assertRaisesRegex(ValueError, "IMMUTABLE_COLLISION"):
            tool.union_snapshot(current,
                                {".github/evidence/architecture/a/b/raw.stdout": b"second"},
                                {}, "incoming")
        self.assertEqual(current[".github/evidence/architecture/a/b/raw.stdout"], b"first")

    def test_multiple_merge_bases_use_normal_git_merge(self):
        self.branch("base-left")
        (self.repo / "left-one.txt").write_text("left one\n")
        a = self.commit("left common ancestor")
        self.branch("base-right")
        (self.repo / "right-one.txt").write_text("right one\n")
        b = self.commit("right common ancestor")
        tree = git(self.repo, "merge-tree", "--write-tree", a, b).stdout.decode().strip()
        a2 = git(self.repo, "commit-tree", tree, "-p", a, "-p", b,
                 input=b"first crossing merge\n").stdout.decode().strip()
        b2 = git(self.repo, "commit-tree", tree, "-p", b, "-p", a,
                 input=b"second crossing merge\n").stdout.decode().strip()
        self.branch("tip-left", a2)
        (self.repo / "left-two.txt").write_text("left two\n")
        left = self.commit("left after crossing")
        self.branch("tip-right", b2)
        (self.repo / "right-two.txt").write_text("right two\n")
        right = self.commit("right after crossing")
        bases = git(self.repo, "merge-base", "--all", left, right).stdout.decode().splitlines()
        self.assertEqual(set(bases), {a, b})
        result = self.assemble([left, right])
        final = result["final_head"]
        for name in ("left-one.txt", "right-one.txt", "left-two.txt", "right-two.txt"):
            self.assertEqual(git(self.output / "repo", "show", final + ":" + name).returncode, 0,
                             "TRAIN_MULTIPLE_MERGE_BASES_USE_NORMAL_GIT_MERGE")

    def test_input_cannot_replace_trusted_adapter(self):
        self.branch("untrusted-adapter")
        path = self.repo / ".github/scripts/evidence_records.py"
        path.parent.mkdir(parents=True)
        path.write_text(FIXTURE_ADAPTER.replace('"fixture_only":True', '"fixture_only":False'))
        head = self.commit("PR supplied an untrusted entrypoint")
        result = self.assemble([head])
        self.assertEqual(result["prefixes"][0]["mutations"]["strict_exit"], 0,
                         "TRAIN_ADAPTER_ENTRYPOINT_IS_TRUSTED")
        self.assertTrue(result["prefixes"][0]["mutations"]["fixture_only"],
                        "TRAIN_ADAPTER_ENTRYPOINT_IS_TRUSTED")

    def test_source_merge_union_attribute_is_not_accepted(self):
        self.branch("merge-union")
        (self.repo / ".gitattributes").write_text("shared.txt merge=union\n")
        head = self.commit("attribute would hide source conflicts")
        with self.assertRaisesRegex(ValueError, "ATTRIBUTES"):
            self.assemble([head])
        self.assertFalse(self.output.exists())

    def test_merged_prefix_tree_rejects_cross_pr_case_collision(self):
        self.branch("case-upper")
        (self.repo / "Case.txt").write_text("upper-case source\n")
        left = self.commit("one source spelling")
        self.branch("case-lower")
        (self.repo / "case.txt").write_text("lower-case source\n")
        right = self.commit("another source spelling")
        with self.assertRaisesRegex(ValueError, "PATH_CASE_COLLISION",
                                    msg="TRAIN_MERGED_PREFIX_TREE_SAFETY"):
            self.assemble([left, right])
        self.assertFalse(self.output.exists(), "TRAIN_MERGED_PREFIX_TREE_SAFETY")

    def test_adapter_cannot_add_ignored_source_inputs(self):
        self.branch("ignored-source")
        (self.repo / ".gitignore").write_text("ignored-new-input.py\n")
        head = self.commit("ignored path is still a real source input")
        with mock.patch.dict(os.environ, TRAIN_FIXTURE_WRITE_UNTRACKED="1"):
            with self.assertRaisesRegex(ValueError, "ADAPTER_MUTATION"):
                self.assemble([head])
        self.assertFalse(self.output.exists(), "TRAIN_IGNORED_INPUTS_ARE_NOT_SILENTLY_ADDED")

    def test_path_components_reject_traversal(self):
        tool, _ = self.implementation()
        for path in ("../escape", "a/../escape", "/absolute", "C:/escape",
                     "a\\escape", "a//b", "a/./b", "a/\x00b"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                tool.safe_relative(path)

    def test_review_trace_preserves_every_prefix(self):
        result = self.assemble(self.independent_heads())
        text = (self.output / "review.md").read_text()
        self.assertIn(self.main, text)
        for prefix in result["prefixes"]:
            self.assertIn(prefix["head"], text)
            self.assertIn(prefix["tree"], text)
        self.assertIn("未驗", text)
        self.assertIn("終審", text)
        self.assertFalse(result["merge_ready"])


if __name__ == "__main__":
    unittest.main()
