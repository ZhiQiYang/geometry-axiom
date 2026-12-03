#!/usr/bin/env python3
"""L6 追溯掃描提速：等價性與工作量，不修改正典或產生驗收收據。"""
from __future__ import annotations
import argparse
import ast
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import random
import re
import tempfile
import statistics
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("l6_axiom_matrix", ROOT / "geometry-guide/axiom_matrix.py")
matrix = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(matrix)
# main 43d7e01f98515d894cbd3a539391efcb0cc51e7c 原始完整函式，獨立保留為 oracle。
BASELINE = "def code_sites(src_text, clause_ids):\n    \"\"\"條號在原始碼裡出現的位置。\n\n    區段橫幅註解位在檔案層(大括號深度 0),它講的是**後面**那個函式,\n    所以這種位置要往後找、不是往前找——往前找會把「擋面(StopFace)」\n    的橫幅歸給上一個毫不相干的函式。\n    \"\"\"\n    lines = src_text.split(\"\\n\")\n    depth = 0\n    in_block = False\n    line_depth = []\n    defs = []                                  # (行index, 函式名)\n\n    for i, raw in enumerate(lines):\n        line_depth.append(depth)\n        code, in_block = _strip_code(raw, in_block)\n\n        if depth == 0 and not code.lstrip().startswith(\"#\") \\\n                and not code.rstrip().endswith(\";\"):\n            m = re.match(r\"^[A-Za-z_][\\w\\s\\*]*?(\\w+)\\s*\\(\", code)\n            if m:\n                defs.append((i, m.group(1)))\n\n        depth += code.count(\"{\") - code.count(\"}\")\n\n    def owner_of(i):\n        if line_depth[i] > 0:                  # 在函式內:往前找\n            best = None\n            for di, name in defs:\n                if di <= i:\n                    best = name\n                else:\n                    break\n            return best or \"(檔案層)\"\n        for di, name in defs:                  # 在檔案層:往後找\n            if di >= i:\n                return name\n        return \"(檔案層)\"\n\n    hits = {c: [] for c in clause_ids}\n    if not hits:\n        return hits\n    pattern = re.compile(r\"\\b(?:\" + \"|\".join(re.escape(c) for c in hits) + r\")\\b\")\n\n    for i, ln in enumerate(lines):\n        seen = set()\n        for match in pattern.finditer(ln):\n            cid = match.group()\n            if cid not in seen:\n                hits[cid].append((owner_of(i), i + 1))\n                seen.add(cid)\n    return hits"
BASELINE_LEXER = "def _strip_code(line, in_block, keep_literals=False):\n    \"\"\"去掉註解與字串;讀 include 指令時保留字串,不把註解當指令。\"\"\"\n    out = []\n    j = 0\n    while j < len(line):\n        if in_block:\n            k = line.find(\"*/\", j)\n            if k < 0:\n                return \"\".join(out), True\n            in_block = False\n            out.append(\" \")\n            j = k + 2\n            continue\n        if line.startswith(\"/*\", j):\n            in_block = True\n            j += 2\n            continue\n        if line.startswith(\"//\", j):\n            break\n        if line[j] in \"\\\"'\":\n            start = j\n            q = line[j]\n            j += 1\n            while j < len(line):\n                if line[j] == \"\\\\\":\n                    j += 2\n                    continue\n                if line[j] == q:\n                    j += 1\n                    break\n                j += 1\n            if keep_literals:\n                out.append(line[start:j])\n            continue\n        out.append(line[j])\n        j += 1\n    return \"\".join(out), in_block"
lexer_scope = {}
exec(compile(BASELINE_LEXER, "<43d7e01-_strip_code>", "exec"), lexer_scope)
reference_lexer = lexer_scope["_strip_code"]


def reference_with(lexer):
    scope = {"re": re, "_strip_code": lexer}
    exec(compile(BASELINE, "<43d7e01-code_sites>", "exec"), scope)
    return scope["code_sites"]


reference = reference_with(reference_lexer)


def canonical_clause_ids():
    path = ROOT / "geometry-guide/公理層-閱讀器.html"
    markup = path.read_text(encoding="utf-8")
    match = re.search(r"""<script\b(?=[^>]*\bid=["']clause-data["'])[^>]*>(.*?)</script>""",
                      markup, re.S)
    if not match:
        raise AssertionError("canonical clause-data is missing")
    ids = [item["id"] for item in json.loads(match[1])]
    if not ids or len(ids) != len(set(ids)):
        raise AssertionError("canonical clause IDs must be nonempty and unique")
    return ids


class MeasuredLine(str):
    def __new__(cls, text):
        instance = super().__new__(cls, text)
        instance.character_walks = 0
        return instance

    def startswith(self, *args, **kwargs):
        self.character_walks += 1
        return super().startswith(*args, **kwargs)


class ReaderTraceSpeed(unittest.TestCase):
    def test_plain_line_does_not_walk_characters(self):
        for keep_literals in (False, True):
            line = MeasuredLine("    return (left + right) * 7; " * 64)
            self.assertEqual((str(line), False), matrix._strip_code(line, False, keep_literals))
            self.assertEqual(0, line.character_walks, "R536_READER_PLAIN_LINE_NO_CHARACTER_WALK")

    def test_lexer_matches_original_for_states_literals_and_seeded_lines(self):
        cases = ["", "plain text", "}", "{", "/* open", "*/ after", "// comment",
                 r'char *s="D1 \" literal";', "'x'", r"'\\'", '"unterminated',
                 "/* outer /* nested */ tail", "/ / *", "中間文字 \t \r",
                 '#include "piece.inc"', '#include "path//name.h" /* comment */']
        rng = random.Random(536)
        alphabet = "abcXYZ_019 {}[]();/\\*\"'\t\r中文"
        cases += ["".join(rng.choice(alphabet) for _ in range(rng.randrange(128)))
                  for _ in range(512)]
        for line in cases:
            for in_block in (False, True):
                for keep_literals in (False, True):
                    with self.subTest(line=line, in_block=in_block, keep_literals=keep_literals):
                        self.assertEqual(reference_lexer(line, in_block, keep_literals),
                                         matrix._strip_code(line, in_block, keep_literals))

    def test_real_include_closure_and_each_lexer_state_match_original(self):
        observed = matrix.source_texts()
        with mock.patch.object(matrix, "_strip_code", reference_lexer):
            expected = matrix.source_texts()
        self.assertEqual(expected, observed, "R536_READER_INCLUDE_CLOSURE_UNCHANGED")
        for path, text in observed:
            for keep_literals in (False, True):
                old_state = new_state = False
                for number, line in enumerate(text.split("\n"), 1):
                    old = reference_lexer(line, old_state, keep_literals)
                    new = matrix._strip_code(line, new_state, keep_literals)
                    self.assertEqual(old, new, (path, number, keep_literals))
                    old_state, new_state = old[1], new[1]

    def test_no_relevant_clause_does_not_lex_c_source(self):
        source = "\n".join("static int f%d(void) { return %d; }" % (i, i) for i in range(2048))
        for ids in ([], ["D1", "I25a", "R3"]):
            with self.subTest(ids=ids), mock.patch.object(matrix, "_strip_code", wraps=matrix._strip_code) as lexer:
                self.assertEqual({cid: [] for cid in ids}, matrix.code_sites(source, ids))
                self.assertEqual(0, lexer.call_count, "R536_READER_NO_IRRELEVANT_LEXING")

    def test_known_owners_lines_boundaries_and_literal_mentions_are_exact(self):
        source = ('// D1 file banner\nstatic int first(void) {\n'
                  '  const char *s = "I25a R3"; /* D1 D1 */\n  return 0;\n}\n'
                  '// R3 next banner\nstatic int second(void) { return 1; }\n// D1 terminal banner\n')
        ids = ["D1", "I25a", "R3", "D10"]
        expected = {"D1": [("first", 1), ("first", 3), ("(檔案層)", 8)],
                    "I25a": [("first", 3)], "R3": [("first", 3), ("second", 6)], "D10": []}
        self.assertEqual(expected, matrix.code_sites(source, ids))
        self.assertEqual(expected, reference(source, ids))

    def test_reference_equivalence_including_malformed_c_and_comments(self):
        cases = ["", "/* D1\n * I25a\n */\n", "// D10 is not D1X\n",
                 "#define D1(x) { (x); }\nstatic int f(void) { return 0; }\n",
                 "static int f(void);\n// D1\nstatic int g(void) {\n// R3\nreturn 0;\n}\n",
                 'static int f(void) {\nchar *x="D1{}"; // I25a\nreturn 0;\n}\n',
                 "/* multi {\r\nD1 }\r\n*/\r\nstatic int f(void) { return 0; }\r\n",
                 "// D1 D1 D1\nstatic int first(void) { return 1; }\n",
                 "static int f(void) { /* D1\n I25a */ return 0; }\n",
                 "/* never closed", '"never closed', "}}}} unmatched", "int f( broken {",
                 "/* never closed D1", '"never closed I25a', "}}}} unmatched R3"]
        for source in cases:
            for ids in ([], ["D1"], ["D1", "I25a", "R3"], ["D1", "D10", "D1"]):
                with self.subTest(source=source, ids=ids):
                    self.assertEqual(reference(source, ids), matrix.code_sites(source, ids))

    def test_seeded_generated_sources_match_original(self):
        rng = random.Random(536)
        pieces = ["// D1", "/* I25a */", '"R3"', "/* no clause */", "#define N 7",
                  "static int f(void) {", "return 0;", "}", "D10", "ID1x", "R31", "/*", "*/", "", "// { }"]
        for _ in range(256):
            source = "\n".join(rng.choice(pieces) for _ in range(rng.randrange(1, 60)))
            ids = ["D1", "D10", "I25a", "R3", "R31"]
            self.assertEqual(reference(source, ids), matrix.code_sites(source, ids))

    def test_same_size_same_mtime_content_change_is_seen(self):
        with tempfile.TemporaryDirectory(prefix="l6-reader-trace-") as directory:
            root = Path(directory)
            entry, child = root / "entry.c", root / "piece.inc"
            entry.write_text('#include "piece.inc"\n', encoding="utf-8")
            child.write_text("// D1\nstatic int f(void) { return 0; }\n", encoding="utf-8")
            old = child.stat()
            first = matrix.source_code_sites(["D1", "D2"], matrix.source_texts(entry))
            self.assertTrue(first["D1"])
            child.write_bytes(child.read_bytes().replace(b"D1", b"D2"))
            os.utime(child, ns=(old.st_atime_ns, old.st_mtime_ns))
            second = matrix.source_code_sites(["D1", "D2"], matrix.source_texts(entry))
            self.assertEqual([], second["D1"], "R536_READER_CONTENT_CHANGE_INVALIDATES")
            self.assertTrue(second["D2"])
            self.assertNotEqual(first, second)
            self.assertEqual(old.st_size, child.stat().st_size)
            self.assertEqual(old.st_mtime_ns, child.stat().st_mtime_ns)

    def test_include_add_remove_missing_and_boundary_guards_are_preserved(self):
        with tempfile.TemporaryDirectory(prefix="l6-reader-includes-") as directory:
            inside = Path(directory) / "inside"
            inside.mkdir()
            entry, child = inside / "entry.c", inside / "piece.inc"
            entry.write_text("static int f(void) { return 0; }\n", encoding="utf-8")
            self.assertEqual({"D1": []}, matrix.source_code_sites(["D1"], matrix.source_texts(entry)))
            child.write_text("// D1\n", encoding="utf-8")
            entry.write_text('#include "piece.inc"\n', encoding="utf-8")
            self.assertTrue(matrix.source_code_sites(["D1"], matrix.source_texts(entry))["D1"])
            child.unlink()
            with self.assertRaisesRegex(FileNotFoundError, "missing source include"):
                matrix.source_code_sites(["D1"], matrix.source_texts(entry))
            entry.write_text('#include "../outside.inc"\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "include outside source root"):
                matrix.source_code_sites(["D1"], matrix.source_texts(entry))
            entry.write_text("static int restored(void) { return 0; }\n", encoding="utf-8")
            self.assertEqual({"D1": []}, matrix.source_code_sites(["D1"], matrix.source_texts(entry)))

    def test_returned_results_do_not_poison_next_scan(self):
        source = "// D1\nstatic int f(void) { return 0; }\n"
        first = matrix.code_sites(source, ["D1"])
        first["D1"].clear()
        first["D1"].append(("tampered", 999))
        self.assertEqual(reference(source, ["D1"]), matrix.code_sites(source, ["D1"]))

    def test_real_source_closure_matches_original(self):
        # 缺任何原始碼是紅燈，不以少量合成樣本冒充完整來源核對。
        sources = matrix.source_texts()
        ids = canonical_clause_ids()
        observed = matrix.source_code_sites(ids, sources)
        expected = {cid: [] for cid in ids}
        for path, source in sources:
            for cid, sites in reference(source, ids).items():
                expected[cid].extend((path, name, line) for name, line in sites)
        self.assertEqual(expected, observed, "R536_READER_REAL_SOURCE_EQUIVALENCE")

def inventory():
    path = ROOT / "tests/test_axiom_reader.py"
    tree = ast.parse(path.read_bytes())
    rows = []
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef):
            continue
        for fn in cls.body:
            if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"):
                calls = [ast.unparse(node) for node in ast.walk(fn)
                         if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                         and isinstance(node.func.value, ast.Name) and node.func.value.id == "self"
                         and node.func.attr.startswith("assert")]
                rows.append({"id": cls.name + "." + fn.name, "assertions": calls})
    print(json.dumps({"file": path.relative_to(ROOT).as_posix(), "tests": rows}, ensure_ascii=False, indent=2))
    return 0


def benchmark():
    """只量真來源的原演算法及候選；輸出相等才報告時間。"""
    ids = canonical_clause_ids()
    started = time.perf_counter()
    sources = matrix.source_texts()
    source_read_seconds = time.perf_counter() - started
    candidate_sites, candidate_lexer = matrix.code_sites, matrix._strip_code

    def collect(function, inputs):
        result = {cid: [] for cid in ids}
        for path, source in inputs:
            for cid, sites in function(source, ids).items():
                result[cid].extend((path, name, line) for name, line in sites)
        return result

    expected = collect(reference, sources)
    code_times = {"original": [], "candidate": []}
    pipeline_times = {"original": [], "candidate": []}
    for _ in range(3):
        for label, function, lexer in (
                ("original", reference, reference_lexer),
                ("candidate", candidate_sites, candidate_lexer)):
            started = time.perf_counter()
            actual = collect(function, sources)
            code_times[label].append(time.perf_counter() - started)
            if actual != expected:
                raise AssertionError("benchmark trace differs: " + label)
            with mock.patch.object(matrix, "code_sites", function), \
                    mock.patch.object(matrix, "_strip_code", lexer):
                started = time.perf_counter()
                actual = matrix.source_code_sites(ids)
                pipeline_times[label].append(time.perf_counter() - started)
            if actual != expected:
                raise AssertionError("benchmark source pipeline differs: " + label)

    lexer_calls = {}
    for label, lexer in (("original", reference_lexer), ("candidate", candidate_lexer)):
        with mock.patch.object(matrix, "_strip_code", wraps=lexer) as measured:
            function = reference_with(lambda *a, **k: matrix._strip_code(*a, **k)) \
                if label == "original" else candidate_sites
            actual = collect(function, sources)
            lexer_calls[label] = measured.call_count
        if actual != expected:
            raise AssertionError("measured work trace differs: " + label)
    report = {
        "source_count": len(sources), "clause_count": len(ids),
        "source_read_seconds": source_read_seconds,
        "code_sites_seconds": code_times,
        "code_sites_medians": {key: statistics.median(values) for key, values in code_times.items()},
        "full_pipeline_seconds": pipeline_times,
        "full_pipeline_medians": {key: statistics.median(values) for key, values in pipeline_times.items()},
        "lexer_calls": lexer_calls, "all_outputs_equal": True,
        "trace_sha256": hashlib.sha256(
            json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest(),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--withdraw", choices=["irrelevant-lexing", "plain-line"])
    modes.add_argument("--inventory", action="store_true")
    modes.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    if args.inventory:
        return inventory()
    if args.benchmark:
        return benchmark()
    if args.withdraw == "irrelevant-lexing":
        matrix.code_sites = reference_with(lambda *a, **k: matrix._strip_code(*a, **k))
    elif args.withdraw == "plain-line":
        matrix._strip_code = reference_lexer
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ReaderTraceSpeed))
    return 0 if result.wasSuccessful() and result.testsRun == 11 and not result.skipped else 1

if __name__ == "__main__":
    raise SystemExit(main())
