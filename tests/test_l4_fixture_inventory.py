"""Synthetic proofs for the read-only L4 fixture/history inventory."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCANNER = Path(__file__).parent / 'diagnostics' / 'l4_fixture_inventory.py'


class FixtureInventory(unittest.TestCase):
    def tool(self):
        self.assertTrue(SCANNER.is_file(), 'L4_INVENTORY_IMPLEMENTATION_PRESENT')
        spec = importlib.util.spec_from_file_location('l4_inventory_under_test', SCANNER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_native_canvas_and_mutation_dependencies_are_found(self):
        tool = self.tool()
        fixtures = {
            'test_native.py': ('def test_history():\n'
                              '    historical = set(added) - R1_ADDED_SUITES - R2_ADDED_SUITES\n',
                              'mutable_native_subtraction'),
            'test_canvas.js': ("test('historical',()=>{\n"
                               "  for(const id of ['P1','P2']){expected.total-=expected.sections[id];delete expected.sections[id];}\n"
                               "  assert.deepEqual(expected, actual, 'HISTORY_EXACT_COUNTS');\n});\n",
                               'mutable_canvas_subtraction'),
            'test_mutation.py': ('def test_history():\n'
                                '    self.assertEqual(expected, {m["id"] for m in mutate.MUTANTS}, "COMPLETE_UNION")\n',
                                'mutable_mutation_universe'),
        }
        for path, (source, kind) in fixtures.items():
            with self.subTest(path=path):
                found = tool.scan_source(path, source)
                self.assertEqual([kind], [row['kind'] for row in found],
                                 'L4_INVENTORY_ALL_THREE_DEPENDENCY_KINDS')
                self.assertGreater(found[0]['line'], 0, 'L4_INVENTORY_SOURCE_LOCATION')

    def test_fixed_historical_cohort_is_reported_without_calling_it_mutable(self):
        tool = self.tool()
        source = 'R1_ADDED_SUITES = frozenset({"py:a", "node:b"})\n'
        found = tool.scan_source('tests/test_frozen.py', source)
        self.assertEqual('fixed_named_native_cohort', found[0]['kind'],
                         'L4_INVENTORY_FIXED_ORACLE_IS_NOT_REMOVAL_AUTHORITY')
        self.assertEqual([], tool.scan_source('tests/test_geometry.py',
                         'def test_count():\n    self.assertEqual(7, len(timbers))\n'),
                         'L4_INVENTORY_GEOMETRY_COUNTS_ARE_NOT_REGISTRY_COUNTS')

    def test_single_id_projection_is_not_missed_without_a_loop(self):
        tool = self.tool()
        source = ('function withoutLater(golden){const result=structuredClone(golden);'
                  'delete result.sections.P20551;return result;}\n')
        found = tool.scan_source('tests/test_projection.js', source)
        self.assertEqual(['explicit_canvas_projection_review'], [row['kind'] for row in found],
                         'L4_INVENTORY_SINGLE_ID_PROJECTION_FOUND')

    def test_python_scope_locations_are_not_changed_by_module_blanking(self):
        tool = self.tool()
        source = ('# header\nclass C:\n    def test_one(self):\n'
                  '        self.assertEqual(1, 1)\n\n'
                  'R1_ADDED_SUITES = frozenset({"py:a"})\n')
        found = tool.scan_source('tests/test_scope.py', source)
        self.assertEqual([('<module>', 6)], [(r['scope'], r['line']) for r in found],
                         'L4_INVENTORY_EXACT_MODULE_LINE')

    def test_shallow_history_is_unknown_instead_of_zero(self):
        tool = self.tool()
        class Shallow(tool.Repository):
            def git(self, *args, **kwargs):
                if args == ('rev-parse', '--is-shallow-repository'):
                    return 'true\n'
                raise AssertionError('A shallow history must not be counted')
        answer = Shallow('.').history('a' * 40, 'tests/a.py', '2026-11-02T00:00:00Z', '2026-12-02T00:00:00Z')
        self.assertEqual('incomplete-shallow', answer['status'])
        self.assertIsNone(answer['file_changes'], 'L4_INVENTORY_SHALLOW_IS_NOT_ZERO')
        self.assertIsNone(answer['commits'], 'L4_INVENTORY_SHALLOW_IS_NOT_ZERO')

    def test_partial_inventory_never_reports_success(self):
        tool = self.tool()
        partial = {'read_failures': [], 'file_histories': {'tests/a.py': {'status': 'incomplete-shallow'}},
                   'pull_requests': []}
        self.assertFalse(tool.is_complete(partial), 'L4_INVENTORY_SHALLOW_IS_NOT_SUCCESS')
        partial['file_histories'] = {}
        partial['pull_requests'] = [{'status': 'unavailable-head-or-history'}]
        self.assertFalse(tool.is_complete(partial), 'L4_INVENTORY_UNKNOWN_PR_IS_NOT_SUCCESS')
        partial['pull_requests'] = [{'status': 'read'}]
        self.assertTrue(tool.is_complete(partial), 'L4_INVENTORY_COMPLETE_IS_SUCCESS')
        report = {'ref': 'a' * 40, 'candidates': [],
                  'pull_requests': [{'number': 1, 'head': 'b' * 40,
                                     'status': 'partial-missing-blob', 'candidates': []}]}
        rendered = tool.markdown(report)
        self.assertIn('source blob 未取得', rendered, 'L4_INVENTORY_BLOB_GAP_REASON_VISIBLE')
        self.assertNotIn('head/history 不可用', rendered, 'L4_INVENTORY_BLOB_GAP_NOT_WRONG_REASON')

    def test_missing_historical_blob_is_unknown_instead_of_unchanged(self):
        tool = self.tool()
        class MissingBlob(tool.Repository):
            def git(self, *args, **kwargs):
                if args[0] == 'show' and ':' in args[1]:
                    return None
                if args[0] == 'ls-tree':
                    return '100644 blob ' + 'b' * 40 + '\tsample.py\0'
                raise AssertionError(args)
        repo = MissingBlob('.')
        changes = repo.scope_changes('sample.py', 'one', ['a' * 40])
        self.assertIsNone(changes, 'L4_INVENTORY_MISSING_BLOB_IS_NOT_ZERO')
        self.assertEqual({'blob-unavailable'}, {row['reason'] for row in repo.missing.values()},
                         'L4_INVENTORY_MISSING_BLOB_REPORTED')
        # A cached unavailable read must remain unavailable for another scope.
        self.assertIsNone(repo.scope_changes('sample.py', 'two', ['a' * 40]),
                          'L4_INVENTORY_CACHED_MISSING_BLOB_IS_NOT_ZERO')

    def test_history_counts_only_the_function_that_changed(self):
        tool = self.tool()
        with tempfile.TemporaryDirectory(prefix='l4-inventory-synthetic-') as directory:
            root = Path(directory)
            env = dict(os.environ, GIT_AUTHOR_DATE='2026-11-10T12:00:00+00:00',
                       GIT_COMMITTER_DATE='2026-11-10T12:00:00+00:00')
            def git(*args):
                completed = subprocess.run(['git', '-c', 'user.name=L4 inventory fixture',
                                            '-c', 'user.email=l4@example.invalid', *args],
                                           cwd=root, env=env, capture_output=True, text=True)
                self.assertEqual(0, completed.returncode, completed.stderr)
                return completed.stdout.strip()
            git('init', '-q')
            source = 'def one():\n    return 1\n\ndef two():\n    return 2\n'
            (root / 'sample.py').write_text(source)
            git('add', 'sample.py'); git('commit', '-qm', 'synthetic initial')
            original = git('rev-parse', 'HEAD')
            (root / 'sample.py').write_text(source.replace('return 2', 'return 3'))
            git('add', 'sample.py'); git('commit', '-qm', 'synthetic only two')
            changed = git('rev-parse', 'HEAD')
            repo = tool.Repository(root)
            history = repo.history('HEAD', 'sample.py', '2026-11-01T00:00:00Z', '2026-12-01T00:00:00Z')
            self.assertEqual(2, history['file_changes'], 'L4_INVENTORY_FILE_COUNT')
            self.assertEqual([original], repo.scope_changes('sample.py', 'one', history['commits']),
                             'L4_INVENTORY_UNTOUCHED_SCOPE_NOT_OVERCOUNTED')
            self.assertEqual([changed, original], repo.scope_changes('sample.py', 'two', history['commits']),
                             'L4_INVENTORY_CHANGED_SCOPE_COUNTED')

    def test_only_explicit_ordered_timezone_windows_are_accepted(self):
        tool = self.tool()
        tool.validate_window('2026-11-02T00:00:00+08:00', '2026-12-02T00:00:00+08:00')
        for since, until in [('2026-11-02', '2026-12-02'),
                             ('2026-12-02T00:00:00Z', '2026-11-02T00:00:00Z'),
                             ('yesterday', 'today')]:
            with self.subTest(since=since):
                with self.assertRaisesRegex(ValueError, 'L4_INVENTORY_EXPLICIT_DATE_WINDOW'):
                    tool.validate_window(since, until)


if __name__ == '__main__':
    unittest.main()
