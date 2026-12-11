"""dump / dump-deidentified must not report success when the scene text could not be written.

Companion of tests/test_y7_io_failures.py (Y7 seed 7002 case 11).  That file pins the
`dump` reply; this one pins the second caller of the same native routine
(`dump-deidentified`, used by the App's save handshake) and one refusal contract for every
I/O failure of that routine: `ok:false`, a non-empty error and no `text`
field, so no caller can read an empty string as "the scene is empty".

Two deterministic faults, both applied to the bridge child only; the registry-built binary
is unchanged and the parent's limits are untouched:
* write failure: RLIMIT_FSIZE=0 with SIGXFSZ ignored (set before exec);
* tmpfile() creation failure: after start-up, prlimit lowers RLIMIT_NOFILE to the number
  of descriptors the child already holds, so the next open() fails with EMFILE.
Missing Linux resource support is an infrastructure error, never a skip.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import unittest

try:
    import resource
except ImportError:
    resource = None

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests._bridge import find_bridge

SURFACE = "line surface 1 origin 0 0 2500 u +x v +y outline 0,0 100,0 100,100 0,100"


def require_linux_resource():
    if (not sys.platform.startswith("linux") or resource is None or not hasattr(signal, "SIGXFSZ")
            or not hasattr(resource, "prlimit")):
        raise RuntimeError("DUMP_IO_INFRA_LINUX_RESOURCE_REQUIRED")


def run(binary, command, file_size_limit):
    require_linux_resource()

    def child_limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_size_limit, file_size_limit))
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)

    commands = ["reset", SURFACE, "objects", command, "objects"]
    completed = subprocess.run([str(binary)], cwd=ROOT, input="\n".join(commands) + "\n",
                               text=True, encoding="utf-8", capture_output=True, timeout=10,
                               check=False,
                               preexec_fn=child_limit if file_size_limit is not None else None)
    lines = completed.stdout.splitlines()
    if completed.returncode != 0 or len(lines) != len(commands):
        raise RuntimeError("DUMP_IO_INFRA_PROTOCOL: " + json.dumps(
            {"exit": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr},
            ensure_ascii=False))
    return [json.loads(line) for line in lines]


def run_without_tmpfile(binary, commands):
    """Start normally, then deny every further file descriptor to the child."""
    require_linux_resource()
    process = subprocess.Popen([str(binary)], cwd=ROOT, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, encoding="utf-8")
    replies = []
    try:
        def ask(line):
            process.stdin.write(line + "\n")
            process.stdin.flush()
            raw = process.stdout.readline()
            if not raw:
                raise RuntimeError("DUMP_IO_INFRA_PROTOCOL: bridge closed stdout after " + line)
            return json.loads(raw)

        replies.append(ask("reset"))
        replies.append(ask(SURFACE))
        held = len(os.listdir(f"/proc/{process.pid}/fd"))
        resource.prlimit(process.pid, resource.RLIMIT_NOFILE, (held, held))
        for line in commands:
            replies.append(ask(line))
    finally:
        process.stdin.close()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    if process.returncode != 0:
        raise RuntimeError("DUMP_IO_INFRA_EXIT: %s" % process.returncode)
    return replies


class DumpIOContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("GEOMETRY_TEST_BRIDGE"):
            raise RuntimeError("DUMP_IO_INFRA_BRIDGE_REQUIRED: use the registry-built GEOMETRY_TEST_BRIDGE")
        cls.binary = find_bridge()

    def assert_io_refusal(self, reply, name):
        self.assertIs(reply.get("ok"), False,
                      name + ": write failure must not be reported as a successful save: "
                      + json.dumps(reply, ensure_ascii=False))
        self.assertNotIn("text", reply, "DUMP_IO_REFUSAL_HAS_NO_TEXT: " + json.dumps(reply, ensure_ascii=False))
        # B570-02：拒絕本體依 R4（公理層.md:2139–2140）保留；形狀回到 main，不帶 code。
        self.assertNotIn("code", reply, "DUMP_IO_REFUSAL_MAIN_SHAPE_NO_CODE: " + json.dumps(reply, ensure_ascii=False))
        self.assertIsInstance(reply.get("error"), str, "DUMP_IO_REFUSAL_HAS_ERROR")
        self.assertIn(reply["error"], ("暫存檔失敗", "場景文字寫出失敗"), "DUMP_IO_REFUSAL_MAIN_TEXT")

    def assert_world_untouched(self, before, after):
        self.assertIs(before.get("ok"), True)
        self.assertEqual(before, after, "DUMP_IO_FAILURE_ZERO_WRITE: World changed across a failed dump")
        self.assertEqual([1], [face["id"] for face in before["faces"]])

    def test_deidentified_dump_normal_control_is_nonempty(self):
        rows = run(self.binary, "dump-deidentified", None)
        self.assertIs(rows[1]["ok"], True)
        self.assertIs(rows[3]["ok"], True)
        self.assertIn("boundary 1 outline 0,0 100,0 100,100 0,100\n", rows[3]["text"])

    def test_deidentified_dump_rejects_child_file_size_failure(self):
        rows = run(self.binary, "dump-deidentified", 0)
        self.assertIs(rows[1]["ok"], True, "fixture geometry must be accepted")
        self.assert_io_refusal(rows[3], "DUMP_IO_DEIDENTIFIED_FAILURE_REJECTED")
        self.assert_world_untouched(rows[2], rows[4])

    def test_plain_dump_refusal_has_error_and_no_text(self):
        rows = run(self.binary, "dump", 0)
        self.assert_io_refusal(rows[3], "DUMP_IO_PLAIN_FAILURE_REJECTED")
        self.assert_world_untouched(rows[2], rows[4])

    def test_tmpfile_creation_failure_uses_same_io_refusal(self):
        rows = run_without_tmpfile(self.binary, ["objects", "dump", "dump-deidentified", "objects"])
        self.assertIs(rows[1]["ok"], True, "fixture geometry must be accepted")
        self.assert_io_refusal(rows[3], "DUMP_IO_TMPFILE_PLAIN_REJECTED")
        self.assert_io_refusal(rows[4], "DUMP_IO_TMPFILE_DEIDENTIFIED_REJECTED")
        self.assert_world_untouched(rows[2], rows[5])


if __name__ == "__main__":
    unittest.main()
