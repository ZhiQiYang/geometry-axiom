#!/usr/bin/env python3
"""Repo invariants that used to live only as prose in AGENTS.md.

Each test replaces a paragraph an agent had to remember.  A failure names the
rule, why it exists and what to do, so the prose does not need to be loaded
into every session.  Standard library only; reads files in binary mode.
"""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL_READER = "geometry-guide/公理層-閱讀器.html"
# Evidence trees keep historical snapshots byte-for-byte; they are records, not products.
RECORD_DIRS = ("evidence/", "tests/evidence/", "tests/release-evidence/", ".github/evidence/",
               "geometry-web/docs/", "geometry-core/domain-decoupling/evidence/",
               "geometry-core/card-reference/evidence/")
SKIP_WALK = {".git", "node_modules", "__pycache__"}
READER_NAME = re.compile(r"(閱讀器|axiom[-_ ]?reader)", re.I)


def repo_files():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_WALK]
        for name in files:
            yield (Path(base) / name).relative_to(ROOT).as_posix()


def line_endings(relative):
    data = (ROOT / relative).read_bytes()
    crlf = data.count(b"\r\n")
    return {"crlf": crlf, "lf": data.count(b"\n") - crlf,
            "cr": data.count(b"\r") - crlf, "nul": data.count(b"\x00")}


class AxiomReaderIsSingle(unittest.TestCase):
    def test_exactly_one_reader_artifact(self):
        found = sorted(p for p in repo_files()
                       if p.lower().endswith((".html", ".htm")) and READER_NAME.search(Path(p).name)
                       and not p.startswith(RECORD_DIRS))
        self.assertEqual(
            found, [CANONICAL_READER],
            "AGENT_TEXT_SINGLE_READER: the axiom reader has exactly one artifact, "
            f"{CANONICAL_READER}. It is already a self-contained offline file that adapts to "
            "phone width, so an offline/mobile/lite copy is never needed. Remove the extra "
            "file(s) and rebuild the canonical one with geometry-guide/sync_axiom_reader.py.")

    def test_no_build_output_next_to_the_reader(self):
        stray = sorted(p for p in repo_files() if p.startswith("geometry-guide/") and "/dist/" in "/" + p)
        self.assertEqual(stray, [], "AGENT_TEXT_NO_READER_BUILD_OUTPUT: no dist/ build output may sit in "
                                    "geometry-guide/; the reader is produced only by sync_axiom_reader.py.")

    def test_retired_reader_tooling_stays_removed(self):
        retired = ["geometry-guide/axiom-reader-design", "geometry-guide/make_axiom_reader.py",
                   "geometry-guide/閱讀器-設計規格.md"]
        back = [p for p in retired if (ROOT / p).exists()]
        self.assertEqual(back, [], "AGENT_TEXT_RETIRED_PATH_RESTORED: these were retired on purpose "
                                   "(use `git show` for archaeology, axiom_matrix.py for trace diagnostics); "
                                   "do not restore them to the work tree.")


class LineEndingsStayUniform(unittest.TestCase):
    def test_core_source_is_crlf_only_and_has_no_nul(self):
        seen = line_endings("current_geometry.c")
        self.assertTrue(seen["crlf"] > 0 and seen["lf"] == 0 and seen["cr"] == 0 and seen["nul"] == 0,
                        f"AGENT_TEXT_CORE_CRLF: current_geometry.c must stay uniform CRLF without NUL, got {seen}. "
                        "Edit it with tools that preserve line endings and scan it in binary mode.")

    def test_core_source_is_protected_from_eol_conversion(self):
        attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertRegex(attributes, r"(?m)^current_geometry\.c\s+-text\b",
                         "AGENT_TEXT_CORE_ATTR: .gitattributes must keep `current_geometry.c -text`.")

    def test_ledgers_do_not_mix_line_endings(self):
        for relative in ("需求帳.md", "決策佇列.md", "公理層.md", "geometry-guide/公理層-白話.md", "BACKLOG.md"):
            with self.subTest(file=relative):
                seen = line_endings(relative)
                self.assertTrue(seen["cr"] == 0 and (seen["crlf"] == 0 or seen["lf"] == 0),
                                f"AGENT_TEXT_MIXED_EOL: {relative} mixes line endings {seen}. Keep the "
                                "file's existing convention when appending (需求帳.md is CRLF).")


class RequirementLedgerKeepsItsShape(unittest.TestCase):
    def setUp(self):
        self.lines = (ROOT / "需求帳.md").read_text(encoding="utf-8").splitlines()

    def test_level_scale_is_defined_once(self):
        scale = [line.split("|")[1].strip() for line in self.lines if re.match(r"\| L[0-5] \|", line)]
        self.assertEqual(scale, ["L0", "L1", "L2", "L3", "L4", "L5"],
                         "AGENT_TEXT_LEDGER_SCALE: 需求帳.md must define levels L0–L5 exactly once.")

    def test_every_open_requirement_states_a_level(self):
        start = next(i for i, line in enumerate(self.lines) if line.startswith("## 尚未到 L4 的需求"))
        end = next(i for i in range(start + 1, len(self.lines)) if self.lines[i].startswith("## "))
        rows = [line for line in self.lines[start:end] if re.match(r"\| R\d+\w* \|", line)]
        self.assertGreaterEqual(len(rows), 10, "AGENT_TEXT_LEDGER_ROWS: requirement rows went missing")
        for row in rows:
            with self.subTest(requirement=row.split("|")[1].strip()):
                self.assertRegex(row, r"L[0-5]", "AGENT_TEXT_LEDGER_LEVEL: every requirement row reports "
                                                 "progress as a level L0–L5 (完成 means L4 or above).")

    def test_table_rows_keep_their_column_count(self):
        header = None
        for number, line in enumerate(self.lines, 1):
            if not line.startswith("|"):
                header = None
                continue
            cells = len(re.findall(r"(?<!\\)\|", line))
            if header is None:
                header = cells
            else:
                self.assertEqual(cells, header, f"AGENT_TEXT_LEDGER_TABLE: 需求帳.md line {number} has a "
                                                "different number of table cells than its header row.")


if __name__ == "__main__":
    unittest.main()
