#!/usr/bin/env python3
"""Run the original wiring assertions without loading unrelated product suites.

The selected assertion methods are compiled unchanged from the repository's
original test class. This is a focused wiring check, not a native suite run.
L2_WIRING_ROOT selects a fixed historical copy for before/after evidence only.
"""
import ast
import os
from pathlib import Path
import re
import unittest

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('L2_WIRING_ROOT', HERE.parent.parent)).resolve()
ORIGINAL_TEST = ROOT / 'tests/test_unittest_runner.py'


def original_classes():
    tree = ast.parse(ORIGINAL_TEST.read_text(), filename=str(ORIGINAL_TEST))
    selected = {
        'BrowserPathScopeWiring': {'_job', '_steps', '_assert_lines',
                                  'test_browser_jobs_skip_only_on_explicit_path_scope_false'},
        'NativeShardCoverage': {'_native_workflow', '_assert_six_native_workflow'},
    }
    classes = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name in selected:
            node.body = [item for item in node.body
                         if isinstance(item, ast.FunctionDef) and item.name in selected[node.name]
                         or isinstance(item, ast.Assign) and any(
                             isinstance(target, ast.Name) and target.id == 'MARKER' for target in item.targets)]
            classes.append(node)
    if len(classes) != 2:
        raise AssertionError('L2H_ORIGINAL_WIRING_ASSERTIONS_REQUIRED')
    namespace = {'__file__': str(ORIGINAL_TEST), 'unittest': unittest, 'Path': Path, 're': re}
    exec(compile(ast.Module(body=classes, type_ignores=[]), str(ORIGINAL_TEST), 'exec'), namespace)
    return namespace


class LegacyWiring(unittest.TestCase):
    def test_original_browser_wiring(self):
        original = original_classes()['BrowserPathScopeWiring']()
        original.test_browser_jobs_skip_only_on_explicit_path_scope_false()

    def test_original_native_wiring(self):
        original = original_classes()['NativeShardCoverage']()
        original._assert_six_native_workflow()


if __name__ == '__main__':
    unittest.main(verbosity=2)
