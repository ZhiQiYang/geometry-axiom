"""Issue #118 review of assembly.c, item 2 (unregistered diagnostic, red on purpose until decided).

A full World (512 placed timbers) holds a bay-repeat instance.  One generation
candidate first edits that instance to omit three cells and then creates a
legacy single-bay instance (three timbers).  The final count is 512 - 3 + 3 =
512, and the same two steps committed separately are accepted.  The native
legacy create checks `member_count + 3` while the omitted repeat timbers are
still present (they are removed later, in the bay reconcile), so the single
candidate is rejected with CAPACITY.

This file is deliberately outside every registered suite: whether a candidate
may count capacity only at its final state across both layouts is a decision
the clauses do not settle (see the review report).  Run it with

    python3 -B tests/diagnostics/assembly_full_world_shrink_then_legacy_create.py

against a fresh bridge (tests/_bridge.find_bridge rules apply).
"""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import test_assembly_bay_repeat as bay  # noqa: E402

mapping, primary = bay.mapping, bay.primary


class FullWorldShrinkThenLegacyCreate(bay.BayRepeat):
    def test_full_world_repeat_shrink_then_legacy_create_one_candidate(self):
        self.line("surface 2 origin 5000 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000")
        for tid, edge in ((190, 0), (191, 2)):
            self.line(f"timber {tid} 20 20 role boundary")
            self.line(f"place {tid} on 2 at-face e{edge} +u +n")
        for gid, axis, coordinate in ((1, "v", 500), (2, "v", 2500), (3, "u", 1500)):
            self.line(f"spec brguide{gid} {coordinate}")
            self.line(f"guide {gid} 2 {axis} spec:brguide{gid}")
        legacy = self.source(identifier=2, surface=2)
        for field in ("layout", "primaries", "secondaryLines", "omit"):
            del legacy[field]
        legacy["members"] = [{"memberId": i, "role": "primary" if i < 3 else "secondary", "guideId": i,
                              "dir": "+v" if i < 3 else "+u", "depthSide": "+n",
                              "ends": primary(1, {}, (190, 191))["ends"] if i < 3 else
                              {"start": {"kind": "member", "memberId": 1}, "finish": {"kind": "member", "memberId": 2}}}
                             for i in (1, 2, 3)]

        # 501 ordinary placed timbers on 14 extra surfaces, plus the four
        # supports, leave exactly 7 slots: the default repeat source fills them.
        empty = self.dump()
        heads, declarations, placements = [], [], []
        need, next_id = 501, 1000
        for room in range(14):
            count = min(34, need - 2)
            surface = room + 3
            heads += [f"surface {surface} origin {10000 + 50000 * room} 0 2500 u +x v +y "
                      "outline 0,0 40000,0 40000,3000 0,3000",
                      f"grid {surface} on {surface} u " + " ".join(str(500 + 1000 * i) for i in range(count))]
            bottom, top = next_id, next_id + 1
            declarations += [f"timber {bottom} 20 20 role boundary", f"timber {top} 20 20 role boundary"]
            placements += [f"place {bottom} on {surface} at-face e0 +u +n", f"place {top} on {surface} at-face e2 +u +n"]
            for index in range(count):
                declarations.append(f"timber {bottom + 2 + index} 27 33 role primary")
                placements.append(f"place {bottom + 2 + index} on {surface} at-line grid {surface} u {index} "
                                  f"between t{bottom} t{top} +v +n")
            next_id += count + 2
            need -= count + 2
        self.assertEqual(0, need)
        path = self.directory / "full-world-505.scene"
        path.write_text("\n".join(heads + declarations + placements) + "\n" + empty, encoding="utf-8")
        loaded = self.command("loadfile " + str(path))
        self.assertTrue(loaded.get("ok"), loaded)
        self.assertEqual(505, len(self.command("objects")["timbers"]))
        self.apply([self.create(self.source(1))])
        self.assertEqual(7, len(mapping(self.instance(1))))
        self.assertEqual(512, len(self.command("objects")["timbers"]))

        shrink = deepcopy(self.instance(1)["value"]["source"])
        shrink["omit"] = [{"line": 101, "left": 10, "right": 20}, {"line": 101, "left": 20, "right": 30},
                          {"line": 202, "left": 10, "right": 20}]
        original = self.dump()
        # Control: the same two steps, committed one at a time, are accepted.
        self.apply([self.edit(shrink)])
        self.assertEqual(509, len(self.command("objects")["timbers"]))
        self.apply([self.create(legacy)])
        self.assertEqual(512, len(self.command("objects")["timbers"]))
        self.assertTrue(self.command("line undo")["ok"])
        self.assertTrue(self.command("line undo")["ok"])
        self.assertEqual(original, self.dump())

        before = self.stable()
        preview = self.request([self.edit(shrink), self.create(legacy)])
        self.assertTrue(preview["valid"], {"fullWorldShrinkThenLegacyCreateRejected": preview.get("violations")})
        self.assertEqual(before, self.stable())
        after = {r["value"]["source"]["id"]: r for r in preview["after"]["instances"]}
        self.assertEqual(4, len(mapping(after[1])))
        self.assertEqual(3, len(after[2]["value"]["mapping"]))
        self.assertTrue(self.command("assembly-confirm " + str(preview["token"]))["ok"])
        self.assertEqual(512, len(self.command("objects")["timbers"]))
        self.assertTrue(self.command("line undo")["ok"])
        self.assertEqual(original, self.dump())


NAME = "test_full_world_repeat_shrink_then_legacy_create_one_candidate"


def load_tests(loader, tests, pattern):
    # Only the diagnostic itself; the inherited BayRepeat suite runs elsewhere.
    return unittest.TestSuite([FullWorldShrinkThenLegacyCreate(NAME)])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
