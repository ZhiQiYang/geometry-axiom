from pathlib import Path
import re
import sys

pr = sys.argv[1]
backlog = Path("BACKLOG.md")
suite = Path("tests/test_unittest_runner.py")
conflict = re.compile(rb'^<<<<<<< HEAD\r?\n(.*?)^=======\r?\n(.*?)^>>>>>>> [0-9a-f]{40}\r?\n', re.M | re.S)

if pr == '526':
    framing = Path('geometry-web/framing_template_bridge.inc')
    def resolve_framing(match):
        left, right = match.groups()
        if b'X1_REUSE_CHAIN' in left:
            assert b'full candidate exceeds existing World member/guide capacity' in left
            assert b'c->failure_code="CAPACITY"' in right
            assert left.splitlines()[-1].strip() == b'if(!c->reuse){ /* X1_REUSE_CHAIN: retain authored R02 definitions and IDs. */'
            return right + left.splitlines(keepends=True)[-1]
        assert left.splitlines()[0].strip() == b'}'
        assert b'D6a accepts references' in left and b'ok=framing_template_line(w,text);' in left
        assert right.strip() == b'if(!(ok=framing_template_marks(w,c)))goto done;'
        return left.splitlines(keepends=True)[0] + right
    out, count = conflict.subn(resolve_framing, framing.read_bytes())
    assert count == 2 and b'<<<<<<<' not in out
    assert out.count(b'if(!(ok=framing_template_marks(w,c)))goto done;') == 1
    assert b'X7_MARKS_COMPLETE_VALIDATION' in out and b'X1_REUSE_CHAIN' in out
    framing.write_bytes(out)
    def resolve_v1(match):
        left, right = match.groups()
        assert b"verified = native_registry.timing_profile(run_all.ROOT)['added']" in left
        assert left.count(b'| X1_ADDED_SUITES)') == 1 and b'| V1_ADDED_SUITES)' in right
        guards = right[right.index(b'        self.assertFalse('):]
        assert b'V1_NEW_SUITES_REGISTERED_ONCE' in guards
        assert b'V1_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS' in guards
        return left.replace(b'| X1_ADDED_SUITES)', b'| X1_ADDED_SUITES | V1_ADDED_SUITES)') + guards
    out, count = conflict.subn(resolve_v1, suite.read_bytes())
    assert count == 1 and b'<<<<<<<' not in out
    suite.write_bytes(out)
    raise SystemExit(0)
assert pr == '501'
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
