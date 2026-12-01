from pathlib import Path
p = Path('tests/test_unittest_runner.py')
old = p.read_bytes()
nl = b'\r\n' if b'\r\n' in old else b'\n'
def encoded(s):
    return s.encode().replace(b'\n', nl)
constants = encoded("""W1_ADDED_SUITES = frozenset({
    'node:w1_skeleton_presentation', 'py:test_w1_derived_host_projection',
})
W1_ADDED_ORDERS = {
    'node:w1_skeleton_presentation': 'new/node__w1_skeleton_presentation',
    'py:test_w1_derived_host_projection': 'new/py__test_w1_derived_host_projection',
}


""")
anchor = b'A1V4_ADDED_ORDERS = {'
assert old.count(anchor)==1
new = old.replace(anchor, constants+anchor)
needle, inserted=b'| W7_ADDED_SUITES | A1V4_ADDED_SUITES)',b'| W7_ADDED_SUITES | A1V4_ADDED_SUITES | W1_ADDED_SUITES)'
assert new.count(needle)==1
new = new.replace(needle,inserted)
anchor = encoded("        a1_rows = [row for row in rows if row['name'] in A1V4_ADDED_SUITES]\n")
guards = encoded("""        w1_rows = [row for row in rows if row['name'] in W1_ADDED_SUITES]
        self.assertEqual(len(W1_ADDED_SUITES), len(w1_rows),
                         'W1_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(W1_ADDED_ORDERS, {row['name']: row['order'] for row in w1_rows},
                         'W1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(W1_ADDED_SUITES, set(added) & W1_ADDED_SUITES,
                         'W1_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
""")
assert new.count(anchor)==1
assert old.count(b'set(added) - fragment_additions')==new.count(b'set(added) - fragment_additions')==1
p.write_bytes(new.replace(anchor,guards+anchor))
