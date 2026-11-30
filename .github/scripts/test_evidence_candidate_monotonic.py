"""T10 true-Git contract for append-only mutation-evidence candidates."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
TOOL = HERE / "evidence_candidate_monotonic.py"
KEY = "a" * 64
FIRST = "b" * 64
SECOND = "c" * 64
PREFIX = Path(".github/evidence/mutations/candidates/A") / KEY


class EvidenceCandidateMonotonicTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="t10-candidate-subset-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "T10 synthetic fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.first = self.root / PREFIX / (FIRST + ".json")
        self.first.parent.mkdir(parents=True)
        self.first.write_text('{"id":"A","run":"base"}\n', encoding="utf-8")
        (self.root / "unrelated.txt").write_text("base\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "synthetic base candidate")
        self.base = self.sha()

    def git(self, *arguments, check=True):
        result = subprocess.run(
            ["git", *arguments], cwd=self.root, text=True, capture_output=True, check=False
        )
        if check:
            self.assertEqual(
                result.returncode,
                0,
                "fixture git command failed: " + repr(arguments) + "\n" + result.stdout + result.stderr,
            )
        return result

    def sha(self):
        return self.git("rev-parse", "HEAD").stdout.strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.sha()

    def run_gate(self, base, head):
        # On T-only the gate is deliberately absent.  Model that absence as CI
        # accepting the change, so red is a named semantic assertion rather
        # than an import, setup, or missing-file error.
        if not TOOL.is_file():
            return subprocess.CompletedProcess(
                [str(TOOL)], 0, "", "candidate monotonic gate absent\n"
            )
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(TOOL),
                "--root",
                str(self.root),
                "--base",
                base,
                "--head",
                head,
            ],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_pr_deleting_main_candidate_is_rejected(self):
        self.first.unlink()
        head = self.commit("synthetic PR deletes immutable candidate")
        result = self.run_gate(self.base, head)
        self.assertNotEqual(
            result.returncode,
            0,
            "Y5_CANDIDATE_SUBSET_DELETE_REJECT: deletion was accepted\n"
            + result.stdout
            + result.stderr,
        )
        self.assertIn("Y5_CANDIDATE_SUBSET", result.stderr)

    def test_pr_rewriting_main_candidate_is_rejected(self):
        self.first.write_text('{"id":"A","run":"rewritten"}\n', encoding="utf-8")
        head = self.commit("synthetic PR rewrites immutable candidate")
        result = self.run_gate(self.base, head)
        self.assertNotEqual(
            result.returncode,
            0,
            "Y5_CANDIDATE_SUBSET_REWRITE_REJECT: rewrite was accepted\n"
            + result.stdout
            + result.stderr,
        )
        self.assertIn("Y5_CANDIDATE_SUBSET", result.stderr)

    def test_pr_only_adding_candidate_is_accepted(self):
        second = self.root / PREFIX / (SECOND + ".json")
        second.write_text('{"id":"A","run":"new"}\n', encoding="utf-8")
        head = self.commit("synthetic PR appends candidate")
        result = self.run_gate(self.base, head)
        self.assertEqual(
            result.returncode,
            0,
            "Y5_CANDIDATE_SUBSET_APPEND_ACCEPT: " + result.stdout + result.stderr,
        )
        if TOOL.is_file():
            report = json.loads(result.stdout)
            self.assertTrue(report["base_is_subset"])
            self.assertEqual(report["base_candidates"], 1)
            self.assertEqual(report["head_candidates"], 2)
            self.assertEqual(report["added_candidates"], 1)

    def test_unrelated_deletion_does_not_fake_candidate_loss(self):
        (self.root / "unrelated.txt").unlink()
        head = self.commit("synthetic PR changes unrelated path")
        result = self.run_gate(self.base, head)
        self.assertEqual(
            result.returncode,
            0,
            "Y5_CANDIDATE_SUBSET_SCOPE: " + result.stdout + result.stderr,
        )

    def test_unavailable_base_is_a_named_refusal(self):
        result = self.run_gate("d" * 40, self.base)
        self.assertNotEqual(
            result.returncode,
            0,
            "Y5_CANDIDATE_SUBSET_UNKNOWN_BASE_REJECT: unknown base was accepted",
        )
        self.assertIn("Y5_CANDIDATE_SUBSET_REFUSED", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
