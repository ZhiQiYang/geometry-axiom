"""Y5 append-only selection controls, using SYNTHETIC receipts only.

No compiler, product mutation, browser, or official CI run is performed here.
The fixture judge has an explicit A/shared and B/shared dependency graph.  It
does not prove that the production mutation dependency graph can be narrowed.

On the unmodified f9c911c implementation, migrate is intentionally unavailable:
the tests keep using the real legacy load/adopt functions and their single
selector.  New behavior must fail at named assertions, never at an import or a
missing-attribute exception.  Existing guard controls may already be green.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL = HERE / "evidence_records.py"
SPEC = importlib.util.spec_from_file_location("y5_original_record_fixtures", HERE / "test_evidence_records.py")
fixture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)
digest, encoded, seal = fixture.digest, fixture.encoded, fixture.seal


def closed_inputs(root, rid):
    """Known, deliberately synthetic input graph; no dynamic discovery claim."""
    root = Path(root)
    return {name: digest((root / name).read_bytes())
            for name in (rid + ".input", "shared.input")}


class ClosedFixtureJudge(fixture.FixtureJudge):
    def evaluate(self, records):
        table = {}
        for rid in self.ids:
            record = records.get(rid)
            if not isinstance(record, dict):
                table[rid] = None
                continue
            result = copy.deepcopy(record)
            original = record.get("stale_from") if record.get("verdict") == "stale" else record.get("verdict")
            if record.get("record_sha256") != seal(record):
                result["verdict"] = "invalid"
            elif original not in ("killed", "crashed", "survived", "equivalent", "retired"):
                pass
            else:
                expected = {
                    "source_sha256": digest((self.root / (rid + ".input")).read_bytes()),
                    "closure_sha256": digest(encoded(closed_inputs(self.root, rid))),
                    "oracle_sha256": digest((self.root / "oracle.input").read_bytes()),
                    "mutant_sha256": digest(("SYNTHETIC MUTANT " + rid).encode()),
                }
                wrong = [name for name, value in expected.items() if record.get(name) != value]
                if wrong:
                    result.update(verdict="stale", stale_from=original,
                                  stale_why="synthetic input changed: " + ", ".join(wrong))
                elif record.get("verdict") == "stale":
                    result["verdict"] = original
                    result.pop("stale_from", None)
                    result.pop("stale_why", None)
            table[rid] = result
        for rid in set(records) - set(self.ids):
            table[rid] = dict(records[rid], verdict="stale")
        counts = {key: 0 for key in ("killed", "crashed", "survived", "equivalent", "invalid",
                                     "stale", "blocked", "retired", "unrun")}
        for record in table.values():
            counts["unrun" if record is None else record.get("verdict", "invalid")] += 1
        code = 2 if counts["blocked"] else int(any(counts[k] for k in
                                                   ("survived", "invalid", "stale", "unrun")))
        return {"exit_code": code, "counts": counts, "table": table}


def original_v1_load_records(value, root, store):
    """Frozen v1 load_records body from f9c911c; exercises its real selector gate.

    Helpers are the shared original integrity helpers.  The compatibility
    assertion rejects /2 at the unchanged v1 field gate, before new selection.
    """
    root, store = Path(root).resolve(), value._store(root, store)
    _, records = value._seed(root, store)
    judge = value._judge(root)
    for rid, record in records.items():
        value._record(judge, rid, record)
    references = store / "refs"
    origins = {}
    if not references.exists():
        return records
    value._require(references.is_dir() and not references.is_symlink(), "invalid reference directory")
    for path in sorted(references.iterdir()):
        value._require(path.suffix == ".json" and value._id(path.stem), "invalid ref filename")
        ref = value._json(value._read(path))
        value._require(isinstance(ref, dict) and set(ref) == {"schema", "id", "object_sha256",
                       "origin_summary_sha256", "origin_ledger_sha256"}, "invalid ref fields")
        value._require(ref["schema"] == "geometry-mutation-record-ref/1" and ref["id"] == path.stem
                       and all(value._hex(ref[key]) for key in ("object_sha256", "origin_summary_sha256",
                                                              "origin_ledger_sha256")), "ref ID or hash differs")
        raw = value._read(store / "objects" / (ref["object_sha256"] + ".json"))
        value._require(value._sha(raw) == ref["object_sha256"], "CAS object hash differs")
        payload = value._json(raw)
        value._require(isinstance(payload, dict) and set(payload) == {"schema", "id", "record"}
                       and payload["schema"] == "geometry-mutation-record-object/1"
                       and payload["id"] == ref["id"], "CAS object/ref ID differs")
        rid, record = ref["id"], payload["record"]
        value._record(judge, rid, record)
        origin_sha = ref["origin_summary_sha256"]
        if origin_sha not in origins:
            origin_raw = value._read(store / "origins" / (origin_sha + ".json"))
            value._require(value._sha(origin_raw) == origin_sha, "original summary hash differs")
            summary = value._json(origin_raw)
            membership = value._summary(summary)
            origins[origin_sha] = summary, membership, value._original_ledger(store, summary, membership)
        summary, membership, original = origins[origin_sha]
        value._require(summary["ledger_sha256"] == ref["origin_ledger_sha256"], "ref original ledger hash differs")
        value._require(record == original.get(rid), "selected record differs from its original ledger member: " + rid)
        value._origin_record(record, rid, summary, membership)
        records[rid] = record
    return records


class EvidenceCandidateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="y5-synthetic-candidates-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        (self.root / "tests").mkdir(parents=True)
        self.store = self.root / ".github/evidence/mutations"
        self.store.mkdir(parents=True)
        for name in ("A.input", "B.input", "shared.input", "oracle.input"):
            (self.root / name).write_text("before\n", encoding="utf-8")
        self.seed = {rid: self.record(rid, "a" * 40) for rid in ClosedFixtureJudge.ids}
        self.seed_raw = encoded(self.seed)
        (self.root / "tests/mutants_results.json").write_bytes(self.seed_raw)
        self.git("init", "-q")
        self.git("config", "user.name", "Y5 synthetic fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("add", "tests/mutants_results.json")
        self.git("commit", "-qm", "synthetic immutable seed; not product execution")
        self.head = self.git("rev-parse", "HEAD").stdout.strip()
        self.pin = {"schema": "geometry-mutation-record-seed/1", "base": self.head,
                    "path": "tests/mutants_results.json",
                    "blob": self.git("rev-parse", "HEAD:tests/mutants_results.json").stdout.strip(),
                    "bytes": len(self.seed_raw), "sha256": digest(self.seed_raw)}
        (self.store / "seed.json").write_bytes(encoded(self.pin))
        self.artifact_ledgers = {}
        self.artifact_count = 0

    def git(self, *arguments, check=True, root=None):
        result = subprocess.run(["git", *arguments], cwd=root or self.root,
                                text=True, capture_output=True, check=False)
        if check:
            self.assertEqual(result.returncode, 0, "fixture git command failed: " + repr(arguments)
                             + "\n" + result.stdout + result.stderr)
        return result

    def record(self, rid, head, root=None):
        root = Path(root or self.root)
        record = {"desc": "SYNTHETIC ONLY; NO PRODUCT EXECUTION: " + rid,
                  "verdict": "killed", "date": "synthetic fixture", "source_file": rid + ".input",
                  "source_sha256": digest((root / (rid + ".input")).read_bytes()),
                  "closure_sha256": digest(encoded(closed_inputs(root, rid))),
                  "oracle_sha256": digest((root / "oracle.input").read_bytes()),
                  "mutant_sha256": digest(("SYNTHETIC MUTANT " + rid).encode()),
                  "execution": {"schema": "fixture-only/no-product-execution", "head": head,
                                "tool_sha256": ClosedFixtureJudge.tool_sha256, "platform": "posix"}}
        record["record_sha256"] = seal(record)
        return record

    def artifact(self, records=None, head="b" * 40, run_id="1", root=None):
        root = Path(root or self.root)
        records = records if records is not None else {
            rid: self.record(rid, head, root) for rid in ClosedFixtureJudge.ids}
        self.artifact_count += 1
        folder = Path(self.temp.name) / ("artifact-" + str(self.artifact_count))
        folder.mkdir()
        raw = encoded(records)
        self.artifact_ledgers[digest(raw)] = raw
        (folder / "mutants_results.json").write_bytes(raw)
        counts = ClosedFixtureJudge(root).evaluate(records)["counts"]
        manifests = []
        for name, ids in ClosedFixtureJudge(root).expected_shards().items():
            manifests.append({"schema": "geometry-mutation-ci-shard/1", "head": head,
                              "shard": name, "ids": ids, "run_id": run_id, "run_attempt": "1",
                              "platform": "posix", "tool_sha256": ClosedFixtureJudge.tool_sha256,
                              "supervisor_sha256": "d" * 64, "ledger_sha256": "1" * 64,
                              "cache_sha256": "2" * 64, "execution_log_sha256": "3" * 64,
                              "negative_cache_probe": {"id": ids[0], "strict_exit": 1,
                                  "expected": "cached binary differs from executed receipt"},
                              "compiler": "SYNTHETIC FIXTURE; no product compilation"})
        summary = {"schema": "geometry-mutation-ci-summary/1", "head": head,
                   "table_size": len(records), "active": len(records), "counts": counts,
                   "ledger_sha256": digest(raw), "shards": manifests,
                   "binary_bytes_verified": True, "full_table_strict_exit": 0}
        (folder / "summary.json").write_bytes(encoded(summary))
        return folder, records, summary

    overlay = fixture.EvidenceRecordsTests.overlay
    snapshot = fixture.EvidenceRecordsTests.snapshot

    @contextlib.contextmanager
    def implementation(self):
        spec = importlib.util.spec_from_file_location("y5_evidence_records_tested", TOOL)
        value = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(value)
        with mock.patch.object(value, "FROZEN_SEED", self.pin), \
                mock.patch.object(value, "_judge", side_effect=ClosedFixtureJudge):
            yield value

    def migrate_or_legacy(self, value, root=None, store=None):
        root, store = Path(root or self.root), Path(store or self.store)
        if callable(getattr(value, "migrate", None)):
            return value.migrate(root, store)
        # Baseline observes the actual unchanged v1 reader; no fabricated /2 success.
        value.load_records(root, store)
        return {"legacy_single_selector": True}

    def input_key(self, value, record):
        if callable(getattr(value, "input_key", None)):
            return value.input_key(record)
        # Only addresses a proposed candidate which the real v1 reader ignores.
        return digest(encoded({name: record.get(name) for name in (
            "source_file", "source_sha256", "closure_sha256", "oracle_sha256", "mutant_sha256")}))

    def append_candidate(self, value, record, summary, rid="A", key=None, ref_change=None):
        """Synthetic union input; preserve the selector while adding exact v1 ref bytes."""
        selector = self.store / "refs" / (rid + ".json")
        before = selector.read_bytes() if selector.exists() else None
        self.overlay(record, summary, rid)
        raw = selector.read_bytes()
        if before is None:
            selector.unlink()
        else:
            selector.write_bytes(before)
        if ref_change is not None:
            ref = json.loads(raw)
            ref_change(ref)
            raw = encoded(ref)
        key = key or self.input_key(value, record)
        path = self.store / "candidates" / rid / key / (digest(raw) + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return path

    def prepare_selected(self, value, both=False, changed=True):
        if changed:
            (self.root / "A.input").write_text("selected A\n", encoding="utf-8")
            if both:
                (self.root / "B.input").write_text("selected B\n", encoding="utf-8")
        _, records, summary = self.artifact()
        self.overlay(records["A"], summary)
        if both:
            self.overlay(records["B"], summary, "B")
        legacy_refs = {p.name: p.read_bytes() for p in (self.store / "refs").glob("*.json")}
        expected = value.load_records(self.root, self.store)
        self.migrate_or_legacy(value)
        return records, summary, legacy_refs, expected

    def assert_refused(self, operation, marker):
        before = self.snapshot()
        with self.assertRaises(ValueError, msg=marker):
            operation()
        self.assertEqual(self.snapshot(), before, marker + "_ZERO_WRITE")

    def assert_readable_view(self, value, expected, marker):
        try:
            loaded = value.load_records(self.root, self.store)
        except (OSError, ValueError, RuntimeError) as exc:
            self.fail(marker + ": rollback left the store unreadable: " + str(exc))
        self.assertEqual(loaded, expected, marker)

    def test_migration_preserves_exact_selected_ref_and_original_record(self):
        with self.implementation() as value:
            records, _, old_refs, expected = self.prepare_selected(value)
            paths = list((self.store / "candidates/A").glob("*/*.json"))
            self.assertEqual(len(paths), 1, "Y5_MIGRATES_SELECTED_REF_TO_APPEND_ONLY")
            raw = old_refs["A.json"]
            self.assertEqual(paths[0].read_bytes(), raw, "Y5_MIGRATION_PRESERVES_ORIGINAL_REF_BYTES")
            self.assertEqual(paths[0].name, digest(raw) + ".json", "Y5_CANDIDATE_PATH_BINDS_COMPLETE_REF")
            self.assertEqual(paths[0].parent.name, value.input_key(records["A"]), "Y5_CANDIDATE_INPUT_KEY")
            self.assertEqual(json.loads((self.store / "refs/A.json").read_bytes()),
                             {"schema": "geometry-mutation-record-selector/2", "id": "A"})
            self.assertEqual(value.load_records(self.root, self.store), expected,
                             "Y5_MIGRATION_PRESERVES_LEGACY_SELECTION")
            self.assertEqual(expected["A"]["execution"]["head"], "b" * 40)
            self.assertEqual(expected["B"], self.seed["B"], "Y5_SEED_FALLBACK_NOT_A_COMPETING_CANDIDATE")
            self.assertEqual((self.root / "tests/mutants_results.json").read_bytes(), self.seed_raw)
            before = self.snapshot()
            value.migrate(self.root, self.store)
            self.assertEqual(self.snapshot(), before, "Y5_MIGRATION_IDEMPOTENT")

    def test_new_reader_accepts_legacy_then_preserves_all_original_bytes(self):
        with self.implementation() as value:
            (self.root / "A.input").write_text("changed\n", encoding="utf-8")
            _, records, summary = self.artifact()
            self.overlay(records["A"], summary)
            before = self.snapshot()
            selected = value.load_records(self.root, self.store)
            self.migrate_or_legacy(value)
            after = self.snapshot()
            for name, raw in before.items():
                if not name.startswith("refs/"):
                    self.assertEqual(after[name], raw, "Y5_IMMUTABLE_ORIGINAL_BYTES_PRESERVED: " + name)
            self.assertEqual(value.load_records(self.root, self.store), selected,
                             "Y5_LEGACY_READER_COMPATIBILITY")

    def test_migration_preserves_stale_original_without_recertifying(self):
        with self.implementation() as value:
            _, records, summary = self.artifact()
            self.overlay(records["A"], summary)
            ref_raw = (self.store / "refs/A.json").read_bytes()
            (self.root / "shared.input").write_text("changed after original execution\n", encoding="utf-8")
            self.migrate_or_legacy(value)
            loaded = value.load_records(self.root, self.store)
            self.assertEqual(loaded["A"], records["A"], "Y5_MIGRATION_MUST_NOT_RESEAL_STALE_RECORD")
            result = ClosedFixtureJudge(self.root).evaluate(loaded)
            self.assertEqual(result["counts"]["stale"], 2, "Y5_MIGRATION_DOES_NOT_RECERTIFY_OLD_INPUTS")
            paths = list((self.store / "candidates/A").glob("*/*.json"))
            self.assertEqual([path.read_bytes() for path in paths], [ref_raw],
                             "Y5_STALE_MIGRATION_PRESERVES_EXACT_REF")

    def test_original_v1_reader_explicitly_rejects_new_descriptor(self):
        with self.implementation() as value:
            self.prepare_selected(value)
            with self.assertRaisesRegex(ValueError, "ref", msg="Y5_OLD_READER_REJECTS_NEW_STORE"):
                original_v1_load_records(value, self.root, self.store)

    def independent_git_merge(self, value):
        self.prepare_selected(value, both=True, changed=False)
        base_selectors = {p.name: p.read_bytes() for p in (self.store / "refs").glob("*.json")}
        self.git("add", "-A")
        self.git("commit", "-qm", "common synthetic candidate base")
        common = self.git("rev-parse", "HEAD").stdout.strip()
        wanted = {}
        for branch, rid in (("left-pr", "A"), ("right-pr", "B")):
            self.git("checkout", "-qb", branch, common)
            (self.root / (rid + ".input")).write_text("independent " + rid + "\n", encoding="utf-8")
            self.git("add", rid + ".input")
            self.git("commit", "-qm", branch + " synthetic source")
            execution_head = self.git("rev-parse", "HEAD").stdout.strip()
            folder, records, _ = self.artifact(head=execution_head, run_id="1" if rid == "A" else "2")
            value.adopt(self.root, folder, self.store)
            wanted[rid] = records[rid]
            self.git("add", "-A")
            self.git("commit", "-qm", branch + " synthetic evidence")
        result = self.git("merge", "--no-edit", "left-pr", check=False)
        self.assertEqual(result.returncode, 0, "Y5_INDEPENDENT_PRS_REAL_GIT_MERGE: "
                         + result.stdout + result.stderr)
        try:
            loaded = value.load_records(self.root, self.store)
        except ValueError as exc:
            self.fail("Y5_MERGED_VIEW_MUST_REMAIN_READABLE: " + str(exc))
        self.assertEqual(value.strict_records(self.root, loaded)["exit_code"], 0,
                         "Y5_INDEPENDENT_PRS_MERGE_FRESH")
        self.assertEqual(loaded, wanted, "Y5_MERGED_VIEW_SELECTS_EACH_REAL_ORIGIN")
        self.assertEqual((self.root / "tests/mutants_results.json").read_bytes(), self.seed_raw)
        return loaded, base_selectors

    def in_flight_legacy_pr(self, value):
        """Real Git: v1 merge-base, migrated main, and a PR that adopted under v1 (#505 L505-1)."""
        (self.root / "A.input").write_text("legacy A\n", encoding="utf-8")
        _, records, summary = self.artifact()
        self.overlay(records["A"], summary)
        self.overlay(records["B"], summary, "B")
        self.git("add", "-A")
        self.git("commit", "-qm", "synthetic legacy v1 merge-base")
        base = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("checkout", "-qb", "migrated-main", base)
        value.migrate(self.root, self.store)
        self.git("add", "-A")
        self.git("commit", "-qm", "synthetic shared tool-generated migration")
        self.git("checkout", "-qb", "legacy-pr", base)
        (self.root / "A.input").write_text("in-flight PR A\n", encoding="utf-8")
        self.git("add", "A.input")
        self.git("commit", "-qm", "in-flight PR synthetic source")
        execution_head = self.git("rev-parse", "HEAD").stdout.strip()
        folder, incoming, _ = self.artifact(head=execution_head, run_id="7")
        value.adopt(self.root, folder, self.store)
        self.assertEqual(json.loads((self.store / "refs/A.json").read_bytes())["schema"],
                         "geometry-mutation-record-ref/1", "fixture: PR adopted under the v1 format")
        self.git("add", "-A")
        self.git("commit", "-qm", "in-flight PR synthetic v1 adoption")
        return incoming

    def test_in_flight_v1_pr_must_migrate_before_merging_migrated_main(self):
        with self.implementation() as value:
            incoming = self.in_flight_legacy_pr(value)
            pr_head = self.git("rev-parse", "HEAD").stdout.strip()
            # Wrong order: merge first. The edited v1 ref conflicts; keeping the PR's ref
            # next to main's candidates must be refused by both reader and migrate.
            self.git("checkout", "-qb", "merge-first", pr_head)
            naive = self.git("merge", "--no-edit", "migrated-main", check=False)
            self.assertNotEqual(naive.returncode, 0, "Y5_IN_FLIGHT_MERGE_FIRST_CONFLICTS_ON_EDITED_REF")
            self.git("checkout", "--ours", "--", ".github/evidence/mutations/refs/A.json")
            self.git("add", "-A")
            self.git("commit", "-qm", "wrong order: keep in-flight v1 ref")
            order_help = (r"Y5_IN_FLIGHT_MIGRATION_ORDER:.*migrate --root \."
                          r".*then merge main.*ours/theirs")
            for operation, marker in (
                    (lambda: value.load_records(self.root, self.store),
                     "Y5_IN_FLIGHT_V1_REF_BESIDE_CANDIDATES_REJECT"),
                    (lambda: value.migrate(self.root, self.store),
                     "Y5_IN_FLIGHT_MERGE_FIRST_CANNOT_MIGRATE")):
                with self.subTest(marker=marker):
                    before = self.snapshot()
                    with self.assertRaisesRegex(ValueError, order_help, msg=marker):
                        operation()
                    self.assertEqual(self.snapshot(), before, marker + "_ZERO_WRITE")
            # Documented order: migrate the PR branch with the shared tool, commit, then merge.
            self.git("checkout", "-qf", "legacy-pr")
            self.git("clean", "-qfdx")
            value.migrate(self.root, self.store)
            self.git("add", "-A")
            self.git("commit", "-qm", "in-flight PR tool-generated migration")
            result = self.git("merge", "--no-edit", "migrated-main", check=False)
            self.assertEqual(result.returncode, 0, "Y5_IN_FLIGHT_MIGRATE_THEN_MERGE_HAS_NO_CONFLICT: "
                             + result.stdout + result.stderr)
            loaded = value.load_records(self.root, self.store)
            self.assertEqual(loaded["A"], incoming["A"], "Y5_IN_FLIGHT_PR_RECORD_IS_SELECTED")
            self.assertEqual(len(list((self.store / "candidates/A").glob("*/*.json"))), 2,
                             "Y5_IN_FLIGHT_MERGE_RETAINS_MAIN_AND_PR_CANDIDATES")
            self.assertEqual(value.strict_records(self.root, loaded)["exit_code"], 0,
                             "Y5_IN_FLIGHT_MIGRATE_THEN_MERGE_FRESH")

    def test_dangling_candidate_without_ref_keeps_corruption_diagnostic(self):
        with self.implementation() as value:
            _, records, summary = self.artifact()
            candidate = self.append_candidate(value, records["A"], summary)
            self.assertTrue(candidate.is_file(), "fixture: immutable candidate exists")
            self.assertFalse((self.store / "refs/A.json").exists(),
                             "fixture: no legacy or v2 descriptor exists")
            for operation, marker in (
                    (lambda: value.load_records(self.root, self.store),
                     "Y5_DANGLING_CANDIDATE_CORRUPTION_DIAGNOSTIC_READER"),
                    (lambda: value.migrate(self.root, self.store),
                     "Y5_DANGLING_CANDIDATE_CORRUPTION_DIAGNOSTIC_MIGRATE")):
                with self.subTest(marker=marker):
                    before = self.snapshot()
                    with self.assertRaisesRegex(
                            ValueError, r"^candidate ID has no v2 descriptor: A$", msg=marker):
                        operation()
                    self.assertEqual(self.snapshot(), before, marker + "_ZERO_WRITE")

    def test_two_independent_prs_real_git_merge_stays_fresh_without_rewriting_selectors(self):
        with self.implementation() as value:
            loaded, base_selectors = self.independent_git_merge(value)
            actual = {p.name: p.read_bytes() for p in (self.store / "refs").glob("*.json")}
            self.assertEqual(actual, base_selectors, "Y5_ADOPT_NEVER_REWRITES_FIXED_SELECTORS")
            for rid in ("A", "B"):
                self.assertEqual(len(list((self.store / "candidates" / rid).glob("*/*.json"))), 2,
                                 "Y5_ADOPTION_RETAINS_OLD_AND_NEW_CANDIDATES: " + rid)
                self.assertNotEqual(loaded[rid]["execution"]["head"], self.git("rev-parse", "HEAD").stdout.strip(),
                                    "Y5_EXECUTION_HEAD_IS_NOT_ADOPTION_OR_MERGE_HEAD")

    def test_shared_input_change_invalidates_both_after_merge_and_publishes_no_view(self):
        with self.implementation() as value:
            loaded, _ = self.independent_git_merge(value)
            (self.root / "shared.input").write_text("shared changed\n", encoding="utf-8")
            result = ClosedFixtureJudge(self.root).evaluate(loaded)
            self.assertEqual({rid: row["verdict"] for rid, row in result["table"].items()},
                             {"A": "stale", "B": "stale"}, "Y5_SHARED_SOURCE_INVALIDATES_BOTH")
            destination = Path(self.temp.name) / "must-not-publish.json"
            self.assert_refused(lambda: value.materialize(self.root, self.store, destination),
                                "Y5_SHARED_SOURCE_REFUSES_MATERIALIZATION")
            self.assertFalse(destination.exists(), "Y5_FAILED_VIEW_IS_NOT_PUBLISHED")

    def test_same_id_distinct_inputs_add_disjoint_immutable_paths(self):
        with self.implementation() as value:
            self.prepare_selected(value, changed=False)
            common = self.snapshot()
            branch_stores = []
            for label in ("left", "right"):
                branch_root = Path(self.temp.name) / label
                shutil.copytree(self.root, branch_root)
                branch_store = branch_root / ".github/evidence/mutations"
                (branch_root / "A.input").write_text(label + " source\n", encoding="utf-8")
                folder, _, _ = self.artifact(root=branch_root, head=("c" if label == "left" else "d") * 40,
                                             run_id="3" if label == "left" else "4")
                value.adopt(branch_root, folder, branch_store)
                branch_stores.append({p.relative_to(branch_store).as_posix(): p.read_bytes()
                                      for p in branch_store.rglob("*") if p.is_file()})
            left, right = branch_stores
            conflicts = sorted(name for name in left.keys() & right.keys()
                               if left[name] != right[name] and left[name] != common.get(name)
                               and right[name] != common.get(name))
            self.assertEqual(conflicts, [], "Y5_SAME_ID_INDEPENDENT_EVIDENCE_PATHS_DO_NOT_CONFLICT")

    def test_distinct_fresh_records_are_ambiguous_even_when_both_killed(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            other = {rid: self.record(rid, "c" * 40) for rid in ClosedFixtureJudge.ids}
            other["A"]["date"] = "different genuine-shaped SYNTHETIC run"
            other["A"]["record_sha256"] = seal(other["A"])
            _, other, summary = self.artifact(other, head="c" * 40, run_id="2")
            self.append_candidate(value, other["A"], summary)
            self.assertEqual(ClosedFixtureJudge(self.root).evaluate(records)["exit_code"], 0)
            self.assertEqual(ClosedFixtureJudge(self.root).evaluate(other)["exit_code"], 0)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_MULTIPLE_DISTINCT_FRESH_RECORDS_AMBIGUOUS")

    def test_identical_records_from_two_origins_coalesce_without_rewriting_execution(self):
        with self.implementation() as value:
            records, _, _, expected = self.prepare_selected(value)
            _, same, summary = self.artifact(copy.deepcopy(records), head="b" * 40, run_id="2")
            self.append_candidate(value, same["A"], summary)
            selected = value.load_records(self.root, self.store)
            self.assertEqual(selected, expected, "Y5_IDENTICAL_FRESH_RECORDS_COALESCE")
            self.assertEqual(selected["A"]["execution"]["head"], "b" * 40,
                             "Y5_EXECUTION_HEAD_IMMUTABLE")
            self.assertEqual(selected["A"]["record_sha256"], records["A"]["record_sha256"])

    def test_applicable_bad_candidate_cannot_hide_behind_fresh_green(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            for verdict in ("survived", "invalid", "blocked"):
                with self.subTest(verdict=verdict):
                    bad = copy.deepcopy(records)
                    bad["A"]["verdict"] = verdict
                    bad["A"]["record_sha256"] = seal(bad["A"])
                    _, bad, summary = self.artifact(bad, run_id="2")
                    # Self-consistent bytes with a lying green summary must not let
                    # candidate selection hide the actual current bad record.
                    summary["counts"] = ClosedFixtureJudge(self.root).evaluate(records)["counts"]
                    path = self.append_candidate(value, bad["A"], summary)
                    try:
                        self.assert_refused(lambda: value.load_records(self.root, self.store),
                                            "Y5_APPLICABLE_BAD_CANDIDATE_DOMINATES_GREEN_" + verdict.upper())
                    finally:
                        path.unlink()

    def test_incoming_bad_is_strictly_checked_before_retaining_old_green(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            green_counts = ClosedFixtureJudge(self.root).evaluate(records)["counts"]
            for defect in ("survived", "invalid", "blocked", "stale", "unrun"):
                with self.subTest(defect=defect):
                    bad = copy.deepcopy(records)
                    if defect == "unrun":
                        del bad["A"]
                    elif defect == "stale":
                        bad["A"]["source_sha256"] = "0" * 64
                        bad["A"]["record_sha256"] = seal(bad["A"])
                    else:
                        bad["A"]["verdict"] = defect
                        bad["A"]["record_sha256"] = seal(bad["A"])
                    folder, _, summary = self.artifact(bad)
                    summary.update(counts=green_counts, table_size=2, active=2)
                    (folder / "summary.json").write_bytes(encoded(summary))
                    self.assert_refused(lambda: value.adopt(self.root, folder, self.store),
                                        "Y5_INCOMING_BAD_CANNOT_HIDE_BEHIND_OLD_GREEN_" + defect.upper())

    def test_current_bad_record_cannot_be_silently_replaced_by_green(self):
        with self.implementation() as value:
            _, good, _ = self.artifact()
            bad = copy.deepcopy(good)
            bad["A"]["verdict"] = "blocked"
            bad["A"]["record_sha256"] = seal(bad["A"])
            _, _, summary = self.artifact(bad)
            summary["counts"] = ClosedFixtureJudge(self.root).evaluate(good)["counts"]
            self.overlay(bad["A"], summary)
            folder, _, _ = self.artifact(good)
            self.assert_refused(lambda: value.adopt(self.root, folder, self.store),
                                "Y5_CURRENT_BAD_CANNOT_BE_REPLACED")

    def test_complete_summary_cannot_mix_runs_or_attempts(self):
        with self.implementation() as value:
            self.prepare_selected(value)
            for field in ("run_id", "run_attempt"):
                with self.subTest(field=field):
                    folder, _, summary = self.artifact()
                    summary["shards"][1][field] = "9"
                    (folder / "summary.json").write_bytes(encoded(summary))
                    self.assert_refused(lambda: value.adopt(self.root, folder, self.store),
                                        "Y5_MIXED_COMPLETE_ORIGIN_" + field.upper() + "_REJECT")

    def test_complete_summary_requires_actual_binary_and_strict_verification_flags(self):
        with self.implementation() as value:
            self.prepare_selected(value)
            for field, wrong in (("binary_bytes_verified", False), ("full_table_strict_exit", 1)):
                with self.subTest(field=field):
                    folder, _, summary = self.artifact()
                    summary[field] = wrong
                    (folder / "summary.json").write_bytes(encoded(summary))
                    self.assert_refused(lambda: value.adopt(self.root, folder, self.store),
                                        "Y5_FALSE_COMPLETE_VERIFICATION_" + field.upper() + "_REJECT")

    def test_truncated_explicit_candidate_is_not_ignored(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            _, _, summary = self.artifact(records, run_id="2")
            path = self.append_candidate(value, records["A"], summary)
            raw = path.read_bytes()
            path.write_bytes(raw[:len(raw) // 2])
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_TRUNCATED_CANDIDATE_CANNOT_HIDE_BEHIND_GREEN")

    def test_valid_json_candidate_bytes_must_match_its_content_address(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            _, _, summary = self.artifact(records, run_id="2")
            path = self.append_candidate(value, records["A"], summary)
            path.write_bytes(path.read_bytes() + b" ")
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_CANDIDATE_BYTES_HASH_CHECK_PRECEDES_JSON")

    def test_duplicate_json_key_is_rejected_even_with_correct_candidate_hash(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            _, _, summary = self.artifact(records, run_id="2")
            path = self.append_candidate(value, records["A"], summary)
            raw = path.read_bytes().replace(b"{", b'{"id":"A",', 1)
            replacement = path.with_name(digest(raw) + ".json")
            replacement.write_bytes(raw)
            path.unlink()
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_DUPLICATE_JSON_KEY_WITH_VALID_ADDRESS_REJECT")

    def test_linked_candidate_cannot_be_hidden_behind_valid_green(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            _, _, summary = self.artifact(records, run_id="2")
            path = self.append_candidate(value, records["A"], summary)
            target = Path(self.temp.name) / "linked-original-ref.json"
            target.write_bytes(path.read_bytes())
            path.unlink()
            path.symlink_to(target)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_LINKED_CANDIDATE_REJECT")

    def test_missing_origin_for_an_explicit_candidate_never_falls_back(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            _, _, summary = self.artifact(records, run_id="2")
            path = self.append_candidate(value, records["A"], summary)
            ref = json.loads(path.read_bytes())
            (self.store / "origins" / (ref["origin_summary_sha256"] + ".json")).unlink()
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_MISSING_CANDIDATE_ORIGIN_NO_FALLBACK")

    def test_candidate_under_forged_input_key_is_rejected_before_filtering(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            _, _, summary = self.artifact(records, run_id="2")
            wrong = "0" * 64
            self.assertNotEqual(self.input_key(value, records["A"]), wrong)
            self.append_candidate(value, records["A"], summary, key=wrong)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_WRONG_CLOSURE_PATH_REJECTED_BEFORE_FILTER")

    def test_ref_for_other_id_cannot_be_transplanted_into_candidate_directory(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            _, _, summary = self.artifact(records, run_id="2")
            self.append_candidate(value, records["A"], summary,
                                  ref_change=lambda ref: ref.update(id="B"))
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_CANDIDATE_ID_TRANSPLANT_REJECT")

    def test_same_head_record_cannot_borrow_different_run_original(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            other = copy.deepcopy(records)
            other["A"]["date"] = "another same-head synthetic execution"
            other["A"]["record_sha256"] = seal(other["A"])
            _, _, summary = self.artifact(other, run_id="2")
            self.append_candidate(value, records["A"], summary)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_SAME_HEAD_OTHER_RUN_TRANSPLANT_REJECT")

    def test_resealed_head_change_cannot_rewrite_original_execution(self):
        with self.implementation() as value:
            records, summary, _, _ = self.prepare_selected(value)
            changed = copy.deepcopy(records["A"])
            changed["execution"]["head"] = "e" * 40
            changed["record_sha256"] = seal(changed)
            self.append_candidate(value, changed, summary)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_EXECUTION_HEAD_REWRITE_REJECT")

    def test_execution_head_must_match_its_own_complete_origin(self):
        with self.implementation() as value:
            self.prepare_selected(value)
            (self.root / "A.input").write_text("new source needs a new execution\n", encoding="utf-8")
            records = {rid: self.record(rid, "b" * 40) for rid in ClosedFixtureJudge.ids}
            records["A"]["execution"]["head"] = "e" * 40
            records["A"]["record_sha256"] = seal(records["A"])
            _, _, summary = self.artifact(records, head="b" * 40, run_id="2")
            self.append_candidate(value, records["A"], summary)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_EXECUTION_HEAD_MUST_MATCH_OWN_ORIGIN")

    def test_original_ledger_valid_gzip_bytes_still_require_the_original_hash(self):
        with self.implementation() as value:
            _, summary, _, _ = self.prepare_selected(value)
            path = self.store / "ledgers" / (summary["ledger_sha256"] + ".json.gz")
            original = gzip.decompress(path.read_bytes())
            path.write_bytes(gzip.compress(original + b" \n", mtime=0))
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_VALID_GZIP_CHANGED_ORIGINAL_BYTES_REJECT")

    def test_complete_original_ledger_cannot_be_truncated_to_one_member(self):
        with self.implementation() as value:
            records, _, _, _ = self.prepare_selected(value)
            _, _, summary = self.artifact(records, run_id="2")
            partial = encoded({"A": records["A"]})
            summary["ledger_sha256"] = digest(partial)
            self.artifact_ledgers[digest(partial)] = partial
            self.append_candidate(value, records["A"], summary)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_ORIGINAL_LEDGER_COMPLETE_MEMBERSHIP_REJECT")

    def test_selected_object_and_original_ledger_tampering_still_reject(self):
        with self.implementation() as value:
            records, summary, old_refs, _ = self.prepare_selected(value)
            ref = json.loads(old_refs["A.json"])
            object_path = self.store / "objects" / (ref["object_sha256"] + ".json")
            raw = object_path.read_bytes()
            object_path.write_bytes(raw + b" ")
            self.assert_refused(lambda: value.load_records(self.root, self.store), "Y5_CAS_BYTES_TAMPER_REJECT")
            object_path.write_bytes(raw)
            ledger_path = self.store / "ledgers" / (summary["ledger_sha256"] + ".json.gz")
            compressed = ledger_path.read_bytes()
            ledger_path.write_bytes(compressed[:len(compressed) // 2])
            self.assert_refused(lambda: value.load_records(self.root, self.store), "Y5_LEDGER_TRUNCATION_REJECT")
            ledger_path.write_bytes(compressed)
            self.assertEqual(value.load_records(self.root, self.store)["A"], records["A"])

    def test_source_hash_mismatch_cannot_be_hidden_by_a_valid_candidate(self):
        with self.implementation() as value:
            records, summary, _, _ = self.prepare_selected(value)
            bad = copy.deepcopy(records["A"])
            bad["source_sha256"] = "f" * 64
            bad["record_sha256"] = seal(bad)
            self.append_candidate(value, bad, summary)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_FORGED_SOURCE_HASH_REJECT")

    def test_unreferenced_green_object_never_participates_in_selection(self):
        with self.implementation() as value:
            records, _, _, expected = self.prepare_selected(value)
            other = copy.deepcopy(records["A"])
            other["date"] = "unselected loose object"
            other["record_sha256"] = seal(other)
            raw = encoded({"schema": "geometry-mutation-record-object/1", "id": "A", "record": other})
            (self.store / "objects" / (digest(raw) + ".json")).write_bytes(raw)
            self.assertEqual(value.load_records(self.root, self.store), expected,
                             "Y5_UNREFERENCED_OBJECT_DOES_NOT_SELECT")

    def test_missing_candidate_cannot_fall_back_to_seed(self):
        with self.implementation() as value:
            _, _, _, expected = self.prepare_selected(value)
            paths = list((self.store / "candidates/A").glob("*/*.json"))
            if paths:
                for path in paths:
                    path.unlink()
            else:
                # The legacy reader really retains its valid mutable selector.
                self.assertEqual(value.load_records(self.root, self.store), expected)
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_MISSING_CANDIDATE_DOES_NOT_FALL_BACK")

    def test_adoption_publication_failure_rolls_back_without_half_selected_store(self):
        with self.implementation() as value:
            self.prepare_selected(value, both=True, changed=False)
            (self.root / "A.input").write_text("next A\n", encoding="utf-8")
            (self.root / "B.input").write_text("next B\n", encoding="utf-8")
            folder, _, _ = self.artifact(head="d" * 40, run_id="3")
            before = self.snapshot()
            selected_before = value.load_records(self.root, self.store)
            original = value._atomic
            injected = []

            def fail_second_publication(path, raw):
                path = Path(path).resolve()
                try:
                    relative = path.relative_to(self.store.resolve()).as_posix()
                except ValueError:
                    relative = ""
                is_b = relative == "refs/B.json" or relative.startswith("candidates/B/")
                if is_b and not injected:
                    injected.append(relative)
                    raise OSError("Y5 injected second-ID publication failure")
                return original(path, raw)

            with mock.patch.object(value, "_atomic", side_effect=fail_second_publication):
                with self.assertRaises((OSError, ValueError, RuntimeError),
                                       msg="Y5_PUBLICATION_FAILURE_MUST_PROPAGATE"):
                    value.adopt(self.root, folder, self.store)
            self.assertTrue(injected, "Y5_PUBLICATION_NEGATIVE_CONTROL_REACHED_SECOND_ID")
            self.assertEqual(self.snapshot(), before, "Y5_PUBLICATION_FAILURE_NO_HALF_SELECTED_STORE")
            self.assert_readable_view(value, selected_before, "Y5_PUBLICATION_ROLLBACK_RESTORES_READABLE_VIEW")

    def test_migration_publication_failure_rolls_back_original_selectors(self):
        with self.implementation() as value:
            _, records, summary = self.artifact()
            self.overlay(records["A"], summary)
            self.overlay(records["B"], summary, "B")
            before = self.snapshot()
            selected_before = value.load_records(self.root, self.store)
            original = value._atomic
            injected = []

            def fail_second_descriptor(path, raw):
                if Path(path).resolve() == (self.store / "refs/B.json").resolve() and not injected:
                    injected.append("B")
                    raise OSError("Y5 injected descriptor publication failure")
                return original(path, raw)

            caught = None
            with mock.patch.object(value, "_atomic", side_effect=fail_second_descriptor):
                try:
                    self.migrate_or_legacy(value)
                except (OSError, ValueError, RuntimeError) as exc:
                    caught = exc
            self.assertTrue(injected, "Y5_MIGRATION_REACHES_DESCRIPTOR_PUBLICATION")
            self.assertIsNotNone(caught, "Y5_MIGRATION_PUBLICATION_FAILURE_PROPAGATES")
            self.assertEqual(self.snapshot(), before, "Y5_MIGRATION_ROLLBACK_PRESERVES_ORIGINAL_STORE")
            self.assert_readable_view(value, selected_before, "Y5_MIGRATION_ROLLBACK_RESTORES_READABLE_VIEW")

    def test_materialized_mixed_history_never_claims_binary_bytes_reverified(self):
        with self.implementation() as value:
            self.prepare_selected(value)
            destination = Path(self.temp.name) / "materialized-view.json"
            report = value.materialize(self.root, self.store, destination)
            self.assertFalse(report["binary_bytes_reverified"], "Y5_NO_BINARY_REVERIFICATION_CLAIM")
            self.assertEqual(report["strict_exit"], 0)

    def test_store_locks_do_not_pollute_a_clean_source_checkout(self):
        with self.implementation() as value:
            _, records, summary = self.artifact()
            self.overlay(records["A"], summary)
            self.git("add", "-A")
            self.git("commit", "-qm", "clean synthetic source and original store")
            self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all").stdout, "")
            expected = value.load_records(self.root, self.store)
            if callable(getattr(value, "plan", None)):
                self.assertEqual(value.plan(self.root, self.store)["strict_exit"], 0)
            self.assertEqual(expected["A"], records["A"])
            self.assertEqual(self.git("ls-files", "--others", "-z").stdout, "",
                             "Y5_READER_LOCK_MUST_NOT_CREATE_UNTRACKED_SOURCE_INPUT")
            self.assertEqual(self.git("diff", "--name-only", "HEAD").stdout, "",
                             "Y5_READER_LOCK_MUST_NOT_CHANGE_TRACKED_SOURCE")

    def test_dangling_transaction_journal_cannot_be_ignored(self):
        with self.implementation() as value:
            path = self.store / "transaction.json"
            path.symlink_to(Path(self.temp.name) / "missing-transaction-target.json")
            self.assertTrue(path.is_symlink())
            self.assertFalse(path.exists())
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_DANGLING_TRANSACTION_JOURNAL_REJECT")

    def test_dangling_refs_directory_cannot_fall_back_to_seed(self):
        with self.implementation() as value:
            path = self.store / "refs"
            path.symlink_to(Path(self.temp.name) / "missing-refs-directory")
            self.assertTrue(path.is_symlink())
            self.assertFalse(path.exists())
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_DANGLING_REFS_DIRECTORY_REJECT")

    def test_dangling_candidates_directory_cannot_fall_back_to_seed(self):
        with self.implementation() as value:
            path = self.store / "candidates"
            path.symlink_to(Path(self.temp.name) / "missing-candidates-directory")
            self.assertTrue(path.is_symlink())
            self.assertFalse(path.exists())
            self.assert_refused(lambda: value.load_records(self.root, self.store),
                                "Y5_DANGLING_CANDIDATES_DIRECTORY_REJECT")


def main():
    global TOOL
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--implementation", type=Path)
    args, remaining = parser.parse_known_args()
    if args.implementation is not None:
        TOOL = args.implementation.resolve()
    program = unittest.main(argv=[sys.argv[0], *remaining], exit=False, verbosity=2)
    result = program.result
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({
            "schema": "y5-synthetic-candidate-controls/1", "synthetic_only": True,
            "product_execution_evidence": False, "tests_run": result.testsRun,
            "failures": [{"test": test.id(), "traceback": trace} for test, trace in result.failures],
            "errors": [{"test": test.id(), "traceback": trace} for test, trace in result.errors],
            "skipped": [{"test": test.id(), "reason": reason} for test, reason in result.skipped],
            "successful": result.wasSuccessful(),
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
