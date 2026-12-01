from pathlib import Path
import sys
path = Path('tests/test_unittest_runner.py')
data = path.read_bytes()
eol = b'\r\n' if b'\r\n' in data else b'\n'
def edit(old, new):
    global data
    old = old.encode().replace(b'\n', eol)
    assert data.count(old) == 1
    data = data.replace(old, new.encode().replace(b'\n', eol))
if sys.argv[1] == 'test':
    edit('W7_ADDED_SUITES = frozenset({', '''V1_ADDED_ORDERS = {
    'py:test_v1_guide_capacity': 'new/py__test_v1_guide_capacity',
    'py:test_v1_guide_import': 'new/py__test_v1_guide_import',
    'py:test_x7_performance': 'new/py__test_x7_performance',
}
V1_ADDED_SUITES = frozenset(V1_ADDED_ORDERS)

W7_ADDED_SUITES = frozenset({''')
    edit('        historical_additions = set(added) - fragment_additions', '''        self.assertFalse(
            (set(added) & V1_ADDED_SUITES) - fragment_additions,
            'V1_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING')
        v1_rows = [row for row in run_all.SUITES_REGISTRY if row['name'] in V1_ADDED_SUITES]
        self.assertEqual(len(V1_ADDED_SUITES), len(v1_rows), 'V1_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(V1_ADDED_ORDERS, {row['name']: row['order'] for row in v1_rows},
                         'V1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(V1_ADDED_SUITES, set(added) & V1_ADDED_SUITES,
                         'V1_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        historical_additions = set(added) - fragment_additions'''.replace('run_all.SUITES_REGISTRY','native_registry.load_registry(run_all.ROOT)'))
else:
    edit('        fragment_additions = PF6_ADDED_SUITES | R443_ADDED_SUITES | Z2_ADDED_SUITES | W7_ADDED_SUITES',
         '''        fragment_additions = (PF6_ADDED_SUITES | R443_ADDED_SUITES | Z2_ADDED_SUITES
                              | W7_ADDED_SUITES | V1_ADDED_SUITES)''')
path.write_bytes(data)
