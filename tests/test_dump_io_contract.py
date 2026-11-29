"""dump / dump-deidentified must not report success when the scene text could not be written.

Companion of tests/test_y7_io_failures.py (Y7 seed 7002 case 11).  That file pins the
`dump` reply; this one pins the second caller of the same native routine
(`dump-deidentified`, used by the App's save handshake) and the shape of the refusal:
`ok:false` with an error string and no `text` field, so no caller can read an empty
string as "the scene is empty".

Only the bridge child gets RLIMIT_FSIZE=0 and an ignored SIGXFSZ; the registry-built
binary is unchanged.  Missing Linux resource support is an infrastructure error, never a skip.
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


def run(binary, command, file_size_limit):
    if not sys.platform.startswith("linux") or resource is None or not hasattr(signal, "SIGXFSZ"):
        raise RuntimeError("DUMP_IO_INFRA_LINUX_RESOURCE_REQUIRED")

    def child_limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_size_limit, file_size_limit))
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)

    commands = ["reset", SURFACE, command, "objects"]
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


class DumpIOContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("GEOMETRY_TEST_BRIDGE"):
            raise RuntimeError("DUMP_IO_INFRA_BRIDGE_REQUIRED: use the registry-built GEOMETRY_TEST_BRIDGE")
        cls.binary = find_bridge()

    def test_deidentified_dump_normal_control_is_nonempty(self):
        rows = run(self.binary, "dump-deidentified", None)
        self.assertIs(rows[1]["ok"], True)
        self.assertIs(rows[2]["ok"], True)
        self.assertIn("boundary 1 outline 0,0 100,0 100,100 0,100\n", rows[2]["text"])

    def test_deidentified_dump_rejects_child_file_size_failure(self):
        rows = run(self.binary, "dump-deidentified", 0)
        self.assertIs(rows[1]["ok"], True, "fixture geometry must be accepted")
        reply = rows[2]
        self.assertIs(reply.get("ok"), False,
                      "DUMP_IO_DEIDENTIFIED_FAILURE_REJECTED: write failure must not be reported as "
                      "a successful save: " + json.dumps(reply, ensure_ascii=False))
        self.assertNotIn("text", reply, "DUMP_IO_REFUSAL_HAS_NO_TEXT")
        self.assertIsInstance(reply.get("error"), str)
        self.assertTrue(reply["error"])
        self.assertEqual([1], [face["id"] for face in rows[3]["faces"]],
                         "failed dump must leave the World untouched")

    def test_plain_dump_refusal_has_error_and_no_text(self):
        reply = run(self.binary, "dump", 0)[2]
        self.assertIs(reply.get("ok"), False,
                      "DUMP_IO_PLAIN_FAILURE_REJECTED: " + json.dumps(reply, ensure_ascii=False))
        self.assertNotIn("text", reply, "DUMP_IO_REFUSAL_HAS_NO_TEXT")
        self.assertIsInstance(reply.get("error"), str)


if __name__ == "__main__":
    unittest.main()
