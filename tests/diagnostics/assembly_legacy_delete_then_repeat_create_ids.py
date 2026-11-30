"""Issue #118 review of assembly.c, item 1 (unregistered diagnostic, red on purpose until decided).

One generation candidate deletes a committed legacy single-bay instance and
creates a bay-repeat instance.  I69 says ids of owned timbers deleted in a
candidate are not handed to timbers the same candidate creates; the native
legacy delete never records its ids as retired, so the repeat create reuses
them (timber ids 1, 2, 3 on this fixture).

The obvious fix (reserve legacy-deleted ids for the whole candidate) also
changes legacy delete + legacy create in one candidate, which
tests/test_identity_ledger_review.py::test_L19_generated_owned_timbers_have_no_marks
pins as reusing the same ids (L19_OWNED_BATCH_REUSES_IDS).  Which scope I69
has is therefore a decision, so this stays outside every registered suite.

    python3 -B tests/diagnostics/assembly_legacy_delete_then_repeat_create_ids.py
"""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import test_assembly_bay_repeat as bay  # noqa: E402


class LegacyDeleteThenRepeatCreate(bay.BayRepeat):
    def test_legacy_delete_then_repeat_create_never_reuses_deleted_owned_ids(self):
        for gid, axis, coordinate in ((1, "v", 500), (2, "v", 2500), (3, "u", 1500)):
            self.guide(gid, axis, coordinate)
        legacy = self.source()
        for field in ("layout", "primaries", "secondaryLines", "omit"):
            del legacy[field]
        legacy["members"] = [{"memberId": i, "role": "primary" if i < 3 else "secondary", "guideId": i,
                              "dir": "+v" if i < 3 else "+u", "depthSide": "+n",
                              "ends": bay.primary(1, {})["ends"] if i < 3 else
                              {"start": {"kind": "member", "memberId": 1}, "finish": {"kind": "member", "memberId": 2}}}
                             for i in (1, 2, 3)]
        self.apply([self.create(legacy)])
        old_ids = {row["timberId"] for row in self.instance(1)["value"]["mapping"]}
        self.assertEqual(3, len(old_ids))

        before = self.stable()
        preview = self.request([self.delete(1), self.create(self.source(2))])
        self.assertTrue(preview["valid"], preview)
        self.assertEqual(before, self.stable())
        created = next(r for r in preview["after"]["instances"] if r["value"]["source"]["id"] == 2)
        reused = sorted(old_ids & set(bay.mapping(created).values()))
        self.assertEqual([], reused, {"legacyDeletedIdsReusedInPreview": reused, "oldIds": sorted(old_ids)})
        self.assertTrue(self.command("assembly-confirm " + str(preview["token"]))["ok"])
        self.assertEqual([], [r for r in self.read()["state"]["instances"] if r["value"]["source"]["id"] == 1])
        confirmed = sorted(old_ids & set(bay.mapping(self.instance(2)).values()))
        self.assertEqual([], confirmed, {"legacyDeletedIdsReusedAfterConfirm": confirmed})
        after = self.dump()
        self.assertTrue(self.command("line undo")["ok"])
        self.assertEqual(before["dump"], self.dump())
        self.assertTrue(self.command("line redo")["ok"])
        self.assertEqual(after, self.dump())


NAME = "test_legacy_delete_then_repeat_create_never_reuses_deleted_owned_ids"


def load_tests(loader, tests, pattern):
    # Only the diagnostic itself; the inherited BayRepeat suite runs elsewhere.
    return unittest.TestSuite([LegacyDeleteThenRepeatCreate(NAME)])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
