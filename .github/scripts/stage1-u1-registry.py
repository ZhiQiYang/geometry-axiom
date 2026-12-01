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
    edit('W7_ADDED_SUITES = frozenset({', '''U1_ADDED_ORDERS = {
    'node:source_schedule_app': 'new/node__source_schedule_app',
    'node:source_timber_schedule': 'new/node__source_timber_schedule',
    'py:test_source_timber_schedule': 'new/py__test_source_timber_schedule',
}
U1_ADDED_SUITES = frozenset(U1_ADDED_ORDERS)

W7_ADDED_SUITES = frozenset({''')
    edit('        historical_additions = set(added) - fragment_additions', '''        self.assertFalse(
            (set(added) & U1_ADDED_SUITES) - fragment_additions,
            'U1_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING')
        u1_rows = [row for row in run_all.SUITES_REGISTRY if row['name'] in U1_ADDED_SUITES]
        self.assertEqual(len(U1_ADDED_SUITES), len(u1_rows), 'U1_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(U1_ADDED_ORDERS, {row['name']: row['order'] for row in u1_rows},
                         'U1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(U1_ADDED_SUITES, set(added) & U1_ADDED_SUITES,
                         'U1_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        historical_additions = set(added) - fragment_additions'''.replace('run_all.SUITES_REGISTRY','native_registry.load_registry(run_all.ROOT)'))
else:
    edit('        fragment_additions = PF6_ADDED_SUITES | R443_ADDED_SUITES | Z2_ADDED_SUITES | W7_ADDED_SUITES',
         '''        fragment_additions = (PF6_ADDED_SUITES | R443_ADDED_SUITES | Z2_ADDED_SUITES
                              | W7_ADDED_SUITES | U1_ADDED_SUITES)''')
path.write_bytes(data)
