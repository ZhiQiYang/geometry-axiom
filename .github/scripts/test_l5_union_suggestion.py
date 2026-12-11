"""Synthetic regression tests for manual-only L5 union suggestions.

On the base without P, failures are named test-body assertions, not setup errors.
This file neither imports nor executes repository inputs as Python modules.
"""
from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).with_name("l5_union_suggestion.py")


def load_tool():
    if not TOOL.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_l5_union_suggestion_under_test", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class UnionSuggestion(unittest.TestCase):
    def require_tool(self, marker):
        self.tool = load_tool()
        self.assertIsNotNone(self.tool, marker)

    def source(self, value, tail="assert count == 321\n"):
        return ("fragment_additions = " + value + "\n" + tail).encode("utf-8")

    def propose(self, base, left, right):
        return self.tool.propose(base, left, right, ["fragment_additions"])

    def blocked(self, result, code, marker):
        self.assertEqual(result["status"], "blocked", marker)
        self.assertEqual(result["code"], code, marker)
        self.assertFalse(result["auto_apply"], marker)
        self.assertNotIn("proposed_text", result, marker)

    def test_union_expression_keeps_every_item_and_provenance(self):
        self.require_tool("L5_UNION_BOTH_SIDES")
        result = self.propose(self.source("A | B"), self.source("A | B | C"),
                              self.source("A | B | D"))
        self.assertEqual(result["status"], "proposal", "L5_UNION_BOTH_SIDES")
        rows = result["bindings"][0]["items"]
        self.assertEqual([row["item"] for row in rows], ["A", "B", "C", "D"],
                         "L5_UNION_BOTH_SIDES")
        self.assertEqual(rows[2], {"item": "C", "base": False, "left": True, "right": False},
                         "L5_UNION_PROVENANCE")
        self.assertEqual(rows[3], {"item": "D", "base": False, "left": False, "right": True},
                         "L5_UNION_PROVENANCE")
        self.assertIn("A | B | C | D", result["proposed_text"], "L5_UNION_BOTH_SIDES")
        self.assertFalse(result["auto_apply"], "L5_UNION_MANUAL_ONLY")
        self.assertTrue(result["manual_review_required"], "L5_UNION_MANUAL_ONLY")

    def test_frozenset_keeps_additions_from_both_sides_once(self):
        self.require_tool("L5_UNION_BOTH_SETS")
        result = self.propose(self.source("frozenset({'a'})"),
                              self.source("frozenset({'a', 'b', 'shared'})"),
                              self.source("frozenset({'a', 'c', 'shared'})"))
        self.assertEqual(result["status"], "proposal", "L5_UNION_BOTH_SETS")
        value = ast.parse(result["proposed_text"]).body[0].value.args[0]
        self.assertEqual([element.value for element in value.elts], ["a", "b", "shared", "c"],
                         "L5_UNION_BOTH_SETS")

    def test_mapping_preserves_both_sides_and_base_values(self):
        self.require_tool("L5_UNION_BOTH_MAPS")
        result = self.propose(self.source("{'old': 123}"),
                              self.source("{'old': 123, 'left': 456}"),
                              self.source("{'old': 123, 'right': 789}"))
        self.assertEqual(result["status"], "proposal", "L5_UNION_BOTH_MAPS")
        mapping = ast.literal_eval(ast.parse(result["proposed_text"]).body[0].value)
        self.assertEqual(mapping, {"old": 123, "left": 456, "right": 789},
                         "L5_UNION_BOTH_MAPS")

    def test_removal_from_either_side_blocks(self):
        self.require_tool("L5_UNION_NO_DROP")
        base = self.source("A | B")
        for left, right in ((self.source("A"), base), (base, self.source("B"))):
            with self.subTest(left=left, right=right):
                self.blocked(self.propose(base, left, right), "L5_UNION_REMOVAL",
                             "L5_UNION_NO_DROP")

    def test_mapping_removal_blocks(self):
        self.require_tool("L5_UNION_NO_MAP_DROP")
        self.blocked(self.propose(self.source("{'a': 1, 'b': 2}"),
                                  self.source("{'a': 1}"), self.source("{'a': 1, 'b': 2}")),
                     "L5_UNION_REMOVAL", "L5_UNION_NO_MAP_DROP")

    def test_changed_historical_value_blocks(self):
        self.require_tool("L5_UNION_PIN_UNCHANGED")
        for right in ("{'old': 123}", "{'old': 124}"):
            with self.subTest(right=right):
                self.blocked(self.propose(self.source("{'old': 123}"),
                                          self.source("{'old': 124}"), self.source(right)),
                             "L5_UNION_VALUE", "L5_UNION_PIN_UNCHANGED")

    def test_same_new_key_with_different_values_blocks(self):
        self.require_tool("L5_UNION_COLLISION")
        self.blocked(self.propose(self.source("{}"),
                                  self.source("{'same': 1}"), self.source("{'same': 2}")),
                     "L5_UNION_VALUE", "L5_UNION_COLLISION")

    def test_changed_assertion_blocks_even_with_valid_additions(self):
        self.require_tool("L5_UNION_ASSERTION_UNCHANGED")
        self.blocked(self.propose(self.source("A"), self.source("A | B", "assert count >= 1\n"),
                                  self.source("A | C")),
                     "L5_UNION_OUTSIDE_CHANGED", "L5_UNION_ASSERTION_UNCHANGED")

    def test_added_unselected_definition_requires_complete_review(self):
        self.require_tool("L5_UNION_WHOLE_BLOCK_REVIEW")
        self.blocked(self.propose(self.source("A"),
                                  self.source("A | B", "assert count == 321\nB = load()\n"),
                                  self.source("A | C")),
                     "L5_UNION_OUTSIDE_CHANGED", "L5_UNION_WHOLE_BLOCK_REVIEW")

    def test_reordering_base_names_blocks(self):
        self.require_tool("L5_UNION_BASE_ORDER")
        self.blocked(self.propose(self.source("A | B"), self.source("B | A | C"),
                                  self.source("A | B")),
                     "L5_UNION_REORDER", "L5_UNION_BASE_ORDER")

    def test_comments_are_not_dropped(self):
        self.require_tool("L5_UNION_NO_COMMENT_DROP")
        self.blocked(self.propose(self.source("{'a'}"),
                                  self.source("{'a', # retain explanation\n'b'}"),
                                  self.source("{'a', 'c'}")),
                     "L5_UNION_COMMENT", "L5_UNION_NO_COMMENT_DROP")

    def test_duplicate_mapping_keys_block(self):
        self.require_tool("L5_UNION_NO_DUPLICATE")
        self.blocked(self.propose(self.source("{}"), self.source("{'a': 1, 'a': 2}"),
                                  self.source("{}")),
                     "L5_UNION_DUPLICATE", "L5_UNION_NO_DUPLICATE")

    def test_boolean_cannot_replace_integer_count(self):
        self.require_tool("L5_UNION_EXACT_LITERAL_TYPE")
        self.blocked(self.propose(self.source("{'a': 1}"), self.source("{'a': True}"),
                                  self.source("{'a': 1}")),
                     "L5_UNION_LITERAL", "L5_UNION_EXACT_LITERAL_TYPE")

    def test_container_kind_change_blocks(self):
        self.require_tool("L5_UNION_KIND_FIXED")
        self.blocked(self.propose(self.source("{'a'}"), self.source("frozenset({'a'})"),
                                  self.source("{'a'}")),
                     "L5_UNION_KIND", "L5_UNION_KIND_FIXED")

    def test_calls_are_never_evaluated(self):
        self.require_tool("L5_UNION_NO_EXECUTION")
        self.blocked(self.propose(self.source("A"), self.source("load()"), self.source("A")),
                     "L5_UNION_LITERAL", "L5_UNION_NO_EXECUTION")

    def test_duplicate_assignment_is_ambiguous(self):
        self.require_tool("L5_UNION_ONE_BINDING")
        base = self.source("A")
        changed = base + b"fragment_additions = B\n"
        self.blocked(self.propose(base, changed, base), "L5_UNION_AMBIGUOUS",
                     "L5_UNION_ONE_BINDING")

    def test_two_bindings_and_unicode_offsets_preserve_other_bytes(self):
        self.require_tool("L5_UNION_UTF8_OFFSETS")
        base = "# 中文\nADDED_SUITES = frozenset({'甲'})\nfragment_additions = A\nassert n == 321\n"
        left = base.replace("'甲'", "'甲', '乙'").replace(" = A\n", " = A | B\n")
        right = base.replace("'甲'", "'甲', '丙'").replace(" = A\n", " = A | C\n")
        result = self.tool.propose(base.encode(), left.encode(), right.encode(),
                                   ["ADDED_SUITES", "fragment_additions"])
        self.assertEqual(result["status"], "proposal", "L5_UNION_UTF8_OFFSETS")
        self.assertTrue(result["proposed_text"].startswith("# 中文\n"), "L5_UNION_UTF8_OFFSETS")
        self.assertTrue(result["proposed_text"].endswith("assert n == 321\n"),
                        "L5_UNION_ASSERTION_UNCHANGED")
        self.assertEqual([row["item"] for row in result["bindings"][0]["items"]],
                         ["甲", "乙", "丙"], "L5_UNION_UTF8_OFFSETS")

    def test_crlf_is_not_silently_normalized(self):
        self.require_tool("L5_UNION_NO_IMPLICIT_NORMALIZATION")
        base = self.source("A")
        self.blocked(self.propose(base, base.replace(b"\n", b"\r\n"), base),
                     "L5_UNION_LF_SOURCE", "L5_UNION_NO_IMPLICIT_NORMALIZATION")

    def test_cli_does_not_change_any_input_and_emits_only_manual_proposal(self):
        self.require_tool("L5_UNION_CLI_PROPOSAL")
        with tempfile.TemporaryDirectory(prefix="l5-union-") as folder:
            paths = [Path(folder) / name for name in ("base.py", "left.py", "right.py")]
            originals = [self.source("A"), self.source("A | B"), self.source("A | C")]
            for path, raw in zip(paths, originals):
                path.write_bytes(raw)
            command = [sys.executable, "-B", str(TOOL)]
            for option, path in zip(("--base", "--left", "--right"), paths):
                command += [option, str(path)]
            command += ["--binding", "fragment_additions"]
            child = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   timeout=15)
            self.assertEqual(child.returncode, 0, "L5_UNION_CLI_PROPOSAL")
            result = json.loads(child.stdout)
            self.assertEqual(result["status"], "proposal", "L5_UNION_CLI_PROPOSAL")
            self.assertFalse(result["auto_apply"], "L5_UNION_MANUAL_ONLY")
            self.assertEqual([path.read_bytes() for path in paths], originals, "L5_UNION_NO_WRITE")
            self.assertEqual(sorted(path.name for path in Path(folder).iterdir()),
                             ["base.py", "left.py", "right.py"], "L5_UNION_NO_WRITE")

    def test_cli_blocked_exit_is_two_and_sources_unchanged(self):
        self.require_tool("L5_UNION_CLI_REFUSAL")
        with tempfile.TemporaryDirectory(prefix="l5-union-") as folder:
            paths = [Path(folder) / name for name in ("base.py", "left.py", "right.py")]
            originals = [self.source("A | B"), self.source("A"), self.source("A | B")]
            for path, raw in zip(paths, originals):
                path.write_bytes(raw)
            command = [sys.executable, "-B", str(TOOL)]
            for option, path in zip(("--base", "--left", "--right"), paths):
                command += [option, str(path)]
            command += ["--binding", "fragment_additions"]
            child = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   timeout=15)
            self.assertEqual(child.returncode, 2, "L5_UNION_CLI_REFUSAL")
            self.assertEqual(json.loads(child.stdout)["code"], "L5_UNION_REMOVAL",
                             "L5_UNION_CLI_REFUSAL")
            self.assertEqual([path.read_bytes() for path in paths], originals, "L5_UNION_NO_WRITE")


if __name__ == "__main__":
    unittest.main()
