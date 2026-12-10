"""Document-only PF23/PF24 numeric check. No native build or fixture rewrite.

Run from a full checkout with python3 -B tests/diagnostics/pf23_acceptance_document.py.
The optional --withdraw-checks changes one number at a time in memory.
The source of expected widths and footprints is the existing P116 test, not
this document. AST extraction deliberately does not import or execute it.
"""
import ast
import io
import itertools
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
DOCUMENT = ROOT / "geometry-core/panel-fill/amendment-r2.1-R43.md"
ORACLE = ROOT / "tests/test_panel_fill_host.py"


def unique(items):
    result = list(items)
    if len(result) != 1:
        raise ValueError("P116 oracle structure changed; review numeric source")
    return result[0]


def method(tree, name):
    return unique(node for node in ast.walk(tree)
                  if isinstance(node, ast.FunctionDef) and node.name == name)


def assigned(tree, name):
    return unique(node.value for node in ast.walk(tree)
                  if isinstance(node, ast.Assign) and any(
                      isinstance(t, ast.Name) and t.id == name for t in node.targets))


def expected_for(tree, actual):
    return unique(node.args[0] for node in ast.walk(tree)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                  and node.func.attr == "assertEqual" and len(node.args) >= 2
                  and isinstance(node.args[1], ast.Name) and node.args[1].id == actual)


def oracle_values():
    tree = ast.parse(ORACLE.read_text(encoding="utf-8"), filename=str(ORACLE))
    p116 = method(tree, "test_P116_E1_E2_E3_real_host_feeds_separate_R43_oracle")
    old = expected_for(p116, "old")
    if not isinstance(old, ast.IfExp):
        raise ValueError("P116 original oracle must still distinguish E1 from E2/E3")
    cases = dict(zip(("E1-unit", "E2-unit", "E3-unit", "E1-legal", "E2-legal", "E3-legal"),
                     map(ast.literal_eval, (old.body, old.orelse, old.orelse,
                                           assigned(p116, "five"), assigned(p116, "three"),
                                           assigned(p116, "three"))), strict=True))
    rects = ast.literal_eval(expected_for(p116, "rectangles"))
    roles = sorted((int(m[1]), m[2]) for node in ast.walk(method(tree, "timbers"))
                   if isinstance(node, ast.Constant) and isinstance(node.value, str)
                   for m in [re.fullmatch(r"timber (\d+) \d+ \d+ role (\w+)", node.value)] if m)
    original = ast.literal_eval(assigned(p116, "old").args[1])
    footprints = {"unit-input": [["-", *r] for r in original],
                  "legal-D7": [[role, *r] for (_, role), r in zip(roles, rects, strict=True)]}
    return cases, footprints


SEGMENT_HEADER = ["case", "v0", "v1", "d_L", "d_R", "X=8", "X=5"]
FOOTPRINT_HEADER = ["input", "role", "u0", "v0", "u1", "v1"]


def cells(line):
    return [c.strip().strip("`") for c in line.strip()[1:-1].split("|")]


def pipe_row(line):
    return line.strip().startswith("|") and line.strip().endswith("|")


def number(cell):
    try:
        return int(cell)
    except ValueError:
        return cell  # malformed cell fails equality, not silently omitted


def read_case(document, header, case, *, role=False):
    # Stable table field names and case IDs are structure, not prose assertions.
    tables = []
    for is_table, lines in itertools.groupby(document.splitlines(), key=pipe_row):
        if not is_table:
            continue
        rows = [cells(line) for line in lines]
        if rows[0][0] == header[0]:
            tables.append(rows)
    if len(tables) != 1:
        return [], []
    table = tables[0]
    return table[0], [[*(row[1:2] if role else []),
                       *map(number, row[2:] if role else row[1:])]
                      for row in table[1:] if row[0] == case]


class AcceptanceNumbers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.footprints = oracle_values()
        cls.document = DOCUMENT.read_text(encoding="utf-8")

    def check_segment(self, case):
        expected = [row + [int(min(row[2:]) >= threshold) for threshold in (8, 5)]
                    for row in self.cases[case]]
        self.assertEqual((SEGMENT_HEADER, expected), read_case(self.document, SEGMENT_HEADER, case))

    def check_footprint(self, case):
        self.assertEqual((FOOTPRINT_HEADER, self.footprints[case]),
                         read_case(self.document, FOOTPRINT_HEADER, case, role=True))

    def test_PF23_E1_UNIT(self): self.check_segment("E1-unit")
    def test_PF24_E2_UNIT(self): self.check_segment("E2-unit")
    def test_PF24_E3_UNIT(self): self.check_segment("E3-unit")
    def test_PF23_E1_LEGAL(self): self.check_segment("E1-legal")
    def test_PF24_E2_LEGAL(self): self.check_segment("E2-legal")
    def test_PF24_E3_LEGAL(self): self.check_segment("E3-legal")
    def test_P103_UNIT_FOOTPRINT(self): self.check_footprint("unit-input")
    def test_P116_LEGAL_FOOTPRINTS(self): self.check_footprint("legal-D7")


WITHDRAWALS = {
    "E1-unit": "test_PF23_E1_UNIT", "E2-unit": "test_PF24_E2_UNIT",
    "E3-unit": "test_PF24_E3_UNIT", "E1-legal": "test_PF23_E1_LEGAL",
    "E2-legal": "test_PF24_E2_LEGAL", "E3-legal": "test_PF24_E3_LEGAL",
    "unit-input": "test_P103_UNIT_FOOTPRINT", "legal-D7": "test_P116_LEGAL_FOOTPRINTS",
}


def altered(document, case):
    # For segment rows perturb d_R; for footprint rows perturb u1.
    # One numeric cell only; no prose/ID/header change and no filesystem write.
    lines = document.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if pipe_row(line) and cells(line)[0] == case:
            row = cells(line)
            row[4] = str(int(row[4]) + 1)
            lines[i] = "| " + " | ".join(row) + " |\n"
            return "".join(lines)
    raise ValueError("missing withdrawal row: " + case)


def withdraw_checks():
    original = DOCUMENT.read_text(encoding="utf-8")
    original_setup = AcceptanceNumbers.__dict__["setUpClass"]

    def run(document):
        @classmethod
        def setup(cls):
            original_setup.__func__(cls)
            cls.document = document
        AcceptanceNumbers.setUpClass = setup
        try:
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(AcceptanceNumbers)
            stream = io.StringIO()
            result = unittest.TextTestRunner(stream=stream).run(suite)
            if result.testsRun != len(WITHDRAWALS) or result.errors or result.skipped:
                raise RuntimeError(stream.getvalue())
            return [test._testMethodName for test, _ in result.failures]
        finally:
            AcceptanceNumbers.setUpClass = original_setup

    for case, target in WITHDRAWALS.items():
        baseline = run(original)
        red = run(altered(original, case))
        restored = run(original)
        if (baseline, red, restored) != ([], [target], []):
            raise RuntimeError(f"{case}: expected only {target}; got {baseline}, {red}, {restored}")
        print(f"{target}: 0/1/0; only named assertion failed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--withdraw-checks"]:
        withdraw_checks()
    else:
        unittest.main(verbosity=2)
