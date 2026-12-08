#!/usr/bin/env python3
"""Repo invariants that used to live only as prose in AGENTS.md.

Each test replaces a paragraph an agent had to remember.  It lives in tests/agent_text/, not
tests/*.py: the bridge mutation oracle hashes every tests/*.py, so a top-level file here would
expire every stored bridge mutation record although it judges no mutant.  CI runs it in the
`agent-text` job of integration-tests.yml.  A failure names the
rule, why it exists and what to do, so the prose does not need to be loaded
into every session.  Standard library only; reads files in binary mode.
"""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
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


class RootInstructionsStayLean(unittest.TestCase):
    """The 2026-12-04 ablation (evidence/agent-text-ablation-20261204) kept a ~3 KB root text.
    Mechanical rules belong in tests like this file; on-demand how-tos live in linked documents."""

    LIMIT = 4096

    def test_root_instruction_fits_the_measured_budget(self):
        size = len((ROOT / "AGENTS.md").read_bytes())
        self.assertLessEqual(size, self.LIMIT,
                             f"AGENT_TEXT_ROOT_TOO_LONG: AGENTS.md is {size} bytes (limit {self.LIMIT}). It is loaded "
                             "into every agent session. Turn a mechanical rule into a test here instead, or move a "
                             "how-to into an on-demand document and link it.")

    def test_claude_md_only_imports_agents_md(self):
        self.assertEqual((ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md",
                         "AGENT_TEXT_TWO_ROOTS: CLAUDE.md only imports AGENTS.md so Claude and Codex read one text.")

    def test_linked_documents_exist(self):
        text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        linked = sorted(set(re.findall(r"`([^`\s]+\.(?:md|py|html))`", text)))
        self.assertTrue(linked, "AGENT_TEXT_NO_LINKS: expected AGENTS.md to point at its on-demand documents")
        missing = [p for p in linked if not (ROOT / p).exists()]
        self.assertEqual(missing, [], "AGENT_TEXT_DEAD_LINK: AGENTS.md points at files that do not exist.")


class RequirementLedgerKeepsItsShape(unittest.TestCase):
    def setUp(self):
        self.lines = (ROOT / "需求帳.md").read_text(encoding="utf-8").splitlines()

    def test_level_scale_is_defined_once(self):
        scale = [line.split("|")[1].strip() for line in self.lines if re.match(r"\| L[0-5] \|", line)]
        self.assertEqual(scale, ["L0", "L1", "L2", "L3", "L4", "L5"],
                         "AGENT_TEXT_LEDGER_SCALE: 需求帳.md must define levels L0–L5 exactly once.")

    def test_every_open_requirement_states_a_level(self):
        start = next(i for i, line in enumerate(self.lines) if line.startswith("## 各需求的已驗子範圍與剩餘工作"))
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


class NewRequirementIsNotImplementedInTheSameChange(unittest.TestCase):
    """tests/agent_text/check_requirement_scope.py on throwaway git repos (the observed ablation failure)."""

    def setUp(self):
        import importlib.util, subprocess, tempfile
        spec = importlib.util.spec_from_file_location("scope", Path(__file__).with_name("check_requirement_scope.py"))
        self.scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.scope)
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.run = lambda *a: subprocess.run(["git", *a], cwd=self.repo, check=True, capture_output=True)
        self.run("init", "-q")
        self.run("config", "user.email", "t@example.invalid")
        self.run("config", "user.name", "t")
        self.write("需求帳.md", "| 編號 | 功能 | 層級 |\r\n|---|---|---|\r\n| R01 | 既有 | L3 |\r\n")
        self.write("geometry-web/app.js", "// app\n")
        self.run("add", "-A")
        self.run("commit", "-qm", "base")
        self.base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, capture_output=True, text=True).stdout.strip()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, relative, text):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def add_row(self, level):
        old = (self.repo / "需求帳.md").read_text(encoding="utf-8")
        self.write("需求帳.md", old.replace("\n", "\r\n").replace("\r\r\n", "\r\n") + f"| R23 | 新願望 | {level} |\r\n")

    def verdict(self):
        return self.scope.main(["--base", self.base, "--root", str(self.repo)])

    def test_new_l0_row_with_product_change_is_rejected(self):
        self.add_row("L0")
        self.write("geometry-web/app.js", "// app\nshowLength();\n")
        self.assertEqual(self.verdict(), 1, "REQUIREMENT_SCOPE_NEW_L0_WITH_PRODUCT must fire")

    def test_recording_alone_is_fine(self):
        self.add_row("L0")
        self.assertEqual(self.verdict(), 0)

    def test_product_change_for_an_existing_requirement_is_fine(self):
        self.write("geometry-web/app.js", "// app\nfix();\n")
        self.assertEqual(self.verdict(), 0)

    def test_new_row_with_an_approved_spec_is_fine(self):
        self.add_row("L1")
        self.write("geometry-web/app.js", "// app\nshowLength();\n")
        self.assertEqual(self.verdict(), 0)

    def test_docs_under_geometry_web_are_not_product(self):
        self.add_row("L0")
        self.write("geometry-web/docs/NOTE.md", "note\n")
        self.assertEqual(self.verdict(), 0)


if __name__ == "__main__":
    unittest.main()
