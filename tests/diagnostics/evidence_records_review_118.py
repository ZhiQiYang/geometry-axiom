"""Issue #118 review of .github/scripts/evidence_records.py: diagnostic tests only.

Not registered in any suite and not run by CI. Every case builds a synthetic
repository in a fresh temporary directory with the existing FixtureJudge
helpers from .github/scripts/test_evidence_records.py (synthetic receipts, NOT
product execution evidence). Nothing here reads or writes the real
.github/evidence/ store.

Expected on the reviewed main (blob 84010a1e...):
  item 1  characterization, green: adopt has no origin-authentication input.
  item 2  red  R118_ER2_PARTIAL_ADOPTION_AFTER_SECOND_REF_IO_FAILURE
  item 3  red  R118_ER3_MATERIALIZE_OVERWROTE_SEED_PIN
  item 4a red  R118_ER4_MATERIALIZE_WROTE_VIEW_BEFORE_HEAD_FAILURE
  item 4b red  R118_ER4_ADOPT_WROTE_STORE_BEFORE_HEAD_FAILURE

Run: python3 -B tests/diagnostics/evidence_records_review_118.py -v
"""
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
BASE_TESTS = ROOT / ".github/scripts/test_evidence_records.py"


def _load_base():
    spec = importlib.util.spec_from_file_location("r118_evidence_records_fixture", BASE_TESTS)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


BASE = _load_base()
HELPERS = ("setUp", "record", "artifact", "overlay", "implementation", "snapshot")


class Fixture(unittest.TestCase):
    """Reuse the existing fixture helpers without re-running the existing tests."""


for _name in HELPERS:
    setattr(Fixture, _name, BASE.EvidenceRecordsTests.__dict__[_name])


def _cli(value, *arguments):
    stderr = io.StringIO()
    with mock.patch.object(sys, "argv", ["evidence_records.py", *arguments]), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
        code = value.main()
    return code, stderr.getvalue()


class Review118(Fixture):
    def make_both_stale(self):
        for rid in BASE.FixtureJudge.ids:
            (self.root / (rid + ".input")).write_text("after " + rid + "\n", encoding="utf-8")
        return self.artifact()

    # Item 1: not a defect proof; pins that the interface cannot express an origin check.
    def test_item1_characterization_adopt_accepts_arbitrary_run_and_supervisor_identity(self):
        (self.root / "A.input").write_text("after\n", encoding="utf-8")
        folder, _, summary = self.artifact(run_id="987654321")
        for manifest in summary["shards"]:
            manifest["supervisor_sha256"] = "f" * 64
        (folder / "summary.json").write_bytes(BASE.encoded(summary))
        with self.implementation() as value:
            report = value.adopt(self.root, folder, self.store)
        self.assertEqual(report["updated"], ["A"])
        self.assertTrue(report["origin_binary_bytes_verified"],
                        "adopt reports origin binary verification purely from the summary claim")

    def test_item2_second_ref_io_failure_preserves_store_snapshot(self):
        self.make_both_stale()
        folder = Path(self.temp.name) / "artifact"
        before = self.snapshot()
        with self.implementation() as value:
            original = value._atomic
            ref_writes = []

            def faulty(path, raw):
                if Path(path).parent.name == "refs":
                    ref_writes.append(Path(path).name)
                    if len(ref_writes) == 2:
                        raise OSError(28, "No space left on device (injected)")
                return original(path, raw)

            with mock.patch.object(value, "_atomic", side_effect=faulty):
                code, stderr = _cli(value, "adopt", "--root", str(self.root),
                                    "--store", str(self.store), "--artifact-dir", str(folder))
            after = self.snapshot()
            try:
                value.strict_records(self.root, value.load_records(self.root, self.store))
                strict_after = "green"
            except ValueError as exc:
                strict_after = str(exc)[:160]
        self.assertEqual(code, 1, "CLI must refuse the failed adoption")
        self.assertIn("EVIDENCE_RECORDS_REFUSED", stderr)
        added = sorted(set(after) - set(before))
        self.assertEqual(after, before,
                         "R118_ER2_PARTIAL_ADOPTION_AFTER_SECOND_REF_IO_FAILURE: refused (exit 1) "
                         "but store gained " + str(added) + "; strict after refusal: " + strict_after)

    def test_item3_materialize_rejects_destination_overlapping_seed_pin(self):
        before = self.snapshot()
        pin = self.store / "seed.json"
        with self.implementation() as value:
            try:
                report = value.materialize(self.root, self.store, pin)
                outcome = "accepted strict_exit=" + str(report["strict_exit"])
            except (OSError, ValueError) as exc:
                outcome = "refused: " + str(exc)
            try:
                value.load_records(self.root, self.store)
                reload = "store still loads"
            except ValueError as exc:
                reload = "store no longer loads: " + str(exc)
        self.assertEqual(self.snapshot(), before,
                         "R118_ER3_MATERIALIZE_OVERWROTE_SEED_PIN: materialize " + outcome + "; " + reload)

    def test_item4a_materialize_head_lookup_failure_leaves_view_unchanged(self):
        destination = Path(self.temp.name) / "view.json"
        destination.write_bytes(b"previous view\n")
        failure = subprocess.CalledProcessError(128, ["git", "rev-parse", "HEAD"])
        with self.implementation() as value, \
                mock.patch.object(value, "_head", side_effect=failure):
            code, stderr = _cli(value, "materialize", "--root", str(self.root),
                                "--store", str(self.store), "--destination", str(destination))
        self.assertEqual(code, 1)
        self.assertIn("EVIDENCE_RECORDS_REFUSED", stderr)
        self.assertEqual(destination.read_bytes(), b"previous view\n",
                         "R118_ER4_MATERIALIZE_WROTE_VIEW_BEFORE_HEAD_FAILURE: exit 1 but view replaced")

    def test_item4b_adopt_head_lookup_failure_leaves_store_unchanged(self):
        (self.root / "A.input").write_text("after\n", encoding="utf-8")
        folder, _, _ = self.artifact()
        before = self.snapshot()
        failure = subprocess.CalledProcessError(128, ["git", "rev-parse", "HEAD"])
        with self.implementation() as value, \
                mock.patch.object(value, "_head", side_effect=failure):
            code, stderr = _cli(value, "adopt", "--root", str(self.root),
                                "--store", str(self.store), "--artifact-dir", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("EVIDENCE_RECORDS_REFUSED", stderr)
        added = sorted(set(self.snapshot()) - set(before))
        self.assertEqual(self.snapshot(), before,
                         "R118_ER4_ADOPT_WROTE_STORE_BEFORE_HEAD_FAILURE: exit 1 but store gained " + str(added))


if __name__ == "__main__":
    unittest.main()
