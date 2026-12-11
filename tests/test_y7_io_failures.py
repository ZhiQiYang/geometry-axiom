"""Linux-only fixed regression for dump reporting success after tmpfile I/O fails.

The reduced fixture comes from transaction search seed 7002, case 11. It does
not need a random generator: one placed 100 x 100 boundary is enough. The real
registry-built binary is unchanged. Only its child process receives a lower
RLIMIT_FSIZE and ignored SIGXFSZ; neither the parent nor shared storage is filled.
Missing Linux/resource support is an explicit infrastructure error, never skip.
"""
import hashlib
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

SEED = 7002
SEARCH_CASE = 11
SURFACE = "line surface 1 origin 0 0 2500 u +x v +y outline 0,0 100,0 100,100 0,100"
COMMANDS = ["reset", SURFACE, "objects", "dump", "objects", "references"]
EXPECTED_SCENE = ("boundary 1 outline 0,0 100,0 100,100 0,100\n"
                  "placement 1 on boundary 1 origin 0 0 2500 u +x v +y\n")


def require_linux_resource():
    if not sys.platform.startswith("linux") or resource is None or not hasattr(signal, "SIGXFSZ"):
        raise RuntimeError("Y7_IO_INFRA_LINUX_RESOURCE_REQUIRED: this regression is Linux scoped")


def run_fixture(binary, file_size_limit=None):
    """Run real commands with a child-only fault, returning original replies."""
    require_linux_resource()
    parent_before = resource.getrlimit(resource.RLIMIT_FSIZE)

    def child_limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_size_limit, file_size_limit))
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)

    command = [str(binary)]
    try:
        completed = subprocess.run(command, cwd=ROOT,
                                   input="\n".join(COMMANDS) + "\n",
                                   text=True, encoding="utf-8", capture_output=True,
                                   timeout=10, check=False,
                                   preexec_fn=child_limit if file_size_limit is not None else None)
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("Y7_IO_INFRA_EXECUTION: " + str(error)) from error
    parent_after = resource.getrlimit(resource.RLIMIT_FSIZE)
    lines = completed.stdout.splitlines(keepends=True)
    if completed.returncode != 0 or len(lines) != len(COMMANDS):
        raise RuntimeError("Y7_IO_INFRA_PROTOCOL: " + json.dumps({
            "exit": completed.returncode, "lines": len(lines),
            "stdout": completed.stdout, "stderr": completed.stderr,
        }, ensure_ascii=False))
    try:
        rows = [{"command": command, "raw": raw, "reply": json.loads(raw)}
                for command, raw in zip(COMMANDS, lines)]
    except (ValueError, TypeError) as error:
        raise RuntimeError("Y7_IO_INFRA_NON_JSON: " + completed.stdout) from error
    return {
        "schema": "y7-real-bridge-dump-io/1", "seed": SEED, "search_case": SEARCH_CASE,
        "binary": str(binary), "binary_sha256": hashlib.sha256(Path(binary).read_bytes()).hexdigest(),
        "file_size_limit": file_size_limit, "limit_scope": "bridge child only",
        "parent_limit_before": parent_before, "parent_limit_after": parent_after,
        "exit_code": completed.returncode, "timeout_seconds": 10,
        "stdout": completed.stdout, "stderr": completed.stderr, "records": rows,
    }


class Y7DumpIOContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_linux_resource()
        if not os.environ.get("GEOMETRY_TEST_BRIDGE"):
            raise RuntimeError("Y7_IO_INFRA_BRIDGE_REQUIRED: use the registry-built GEOMETRY_TEST_BRIDGE")
        cls.binary = find_bridge()

    def replay(self, limit):
        result = run_fixture(self.binary, limit)
        destination = os.environ.get("GEOMETRY_Y7_IO_RECEIPTS")
        if destination:
            output = Path(destination) / self._testMethodName
            output.mkdir(parents=True, exist_ok=False)
            (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (output / "stdout.txt").write_text(result["stdout"], encoding="utf-8")
            (output / "stderr.txt").write_text(result["stderr"], encoding="utf-8")
        self.assertEqual(result["parent_limit_before"], result["parent_limit_after"])
        rows = result["records"]
        self.assertTrue(rows[0]["reply"]["ok"], "fixture reset")
        self.assertTrue(rows[1]["reply"]["ok"], "fixture geometry must be accepted")
        before, after = rows[2]["reply"], rows[4]["reply"]
        self.assertTrue(before["ok"])
        self.assertEqual(before, after, "read-only dump must preserve observable World")
        self.assertEqual([1], [face["id"] for face in before["faces"]])
        self.assertEqual([0, 0, 100, 100], before["faces"][0]["bbox"])
        self.assertIs(before["faces"][0]["placed"], True)
        return rows[3]["reply"]

    def test_normal_dump_keeps_nonempty_fixed_fixture(self):
        reply = self.replay(None)
        self.assertIs(reply["ok"], True)
        self.assertEqual(EXPECTED_SCENE, reply["text"])

    def test_seed7002_dump_rejects_child_file_size_failure(self):
        reply = self.replay(0)
        self.assertIs(reply["ok"], False,
                      "Y7_DUMP_IO_FAILURE_REJECTED: real World still contains the placed face; "
                      "child RLIMIT_FSIZE=0 must not produce a successful empty/truncated save: "
                      + json.dumps(reply, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
