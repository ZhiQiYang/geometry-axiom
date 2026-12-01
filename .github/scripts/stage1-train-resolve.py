from pathlib import Path
import re
import sys

pr = sys.argv[1]
if pr != '501':
    raise SystemExit(1)
backlog = Path("BACKLOG.md")
suite = Path("tests/test_unittest_runner.py")
conflict = re.compile(rb'^<<<<<<< HEAD\r?\n(.*?)^=======\r?\n(.*?)^>>>>>>> [0-9a-f]{40}\r?\n', re.M | re.S)
raw = backlog.read_bytes()
def document(match):
    left, right = match.groups()
    assert b'issue #461 R1' in left and b'W1' in left and b'Z7' in right and b'flat-ceiling/7' in right
    sep = b'\r\n' if b'\r\n' in left else b'\n'
    return left.rstrip(b'\r\n') + sep + sep + right
out, count = conflict.subn(document, raw)
assert count == 1 and b'<<<<<<<' not in out
backlog.write_bytes(out)
raw = suite.read_bytes()
def native(match):
    left, right = match.groups()
    assert b"verified = native_registry.timing_profile(run_all.ROOT)['added']" in left
    assert left.count(b'| A1V4_ADDED_SUITES)') == 1 and b'| X1_ADDED_SUITES)' in right
    return left.replace(b'| A1V4_ADDED_SUITES)', b'| A1V4_ADDED_SUITES | X1_ADDED_SUITES)')
out, count = conflict.subn(native, raw)
assert count == 1 and b'<<<<<<<' not in out
suite.write_bytes(out)
