#!/usr/bin/env python3
"""P485-4 negative lifecycle checks; no browser or global process search.

The service and the unrelated nearby-port listener are real Popen children.
Only the readiness probe and CDP result are stubbed. A legacy pkill invocation
is recorded and refused, never executed. The test owns every fixture process
and uses the existing Linux PID/start-time/PGID cleanup to remove its fixtures.
This is diagnostic evidence, not the formal native/browser census.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProcessOwnership(unittest.TestCase):
    def setUp(self):
        self.manager = load_module("p485_owned_groups", ROOT / "geometry-web/browser_mutation_check.py")
        self.manager.require_process_namespace()
        self.subject = load_module("p485_withdrawal", ROOT / "tests/diagnostics/r11_t1_browser_withdrawal.py")
        self.temporary = tempfile.TemporaryDirectory(prefix="p485-process-regression-")
        self.directory = Path(self.temporary.name)
        self.processes = []
        self.launch = subprocess.Popen
        self.forbidden = []
        self.probes = 0
        self.cdp_runs = 0
        self.owned = None
        self.child = None
        self.addCleanup(self.temporary.cleanup)
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for process in reversed(self.processes):
            self.manager.stop(process)

    def wait_file(self, path):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if path.is_file():
                return json.loads(path.read_text(encoding="utf-8"))
            time.sleep(0.01)
        self.fail("P485_FIXTURE_DID_NOT_START " + str(path))

    def own(self, argv, **kwargs):
        process = self.launch(argv, start_new_session=True, **kwargs)
        self.processes.append(process)
        self.manager.remember_owner(process)
        return process

    def service(self, argv, **kwargs):
        self.assertEqual(["python3", "-u", "geometry-web/start_local.py"], argv[:3])
        self.assertTrue(kwargs.pop("start_new_session"))
        marker = self.directory / "service.json"
        # The child deliberately ignores TERM; cleanup must escalate within the
        # existing owned-group budget even after its leader exits.
        child = ("import os,signal,time;"
                 "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
                 "print(os.getpid(),flush=True);time.sleep(300)")
        source = ("import json,os,pathlib,subprocess,sys,time;"
                  "p=subprocess.Popen([sys.executable,'-c',sys.argv[2]],stdout=subprocess.PIPE,text=True);"
                  "child=int(p.stdout.readline());"
                  "pathlib.Path(sys.argv[1]).write_text(json.dumps({'parent':os.getpid(),'child':child}));"
                  "time.sleep(300)")
        self.owned = self.own([sys.executable, "-u", "-c", source, str(marker), child], **kwargs)
        identity = self.wait_file(marker)
        self.child = self.manager.proc_identity(identity["child"])
        self.assertEqual(self.owned.pid, self.child["group"])
        return self.owned

    def external_listener(self):
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.1", 0))
            port = reserve.getsockname()[1]
        marker = self.directory / "external.json"
        source = ("import json,pathlib,socket,sys;"
                  "s=socket.socket();s.bind(('127.0.0.1',int(sys.argv[2])));s.listen();"
                  "pathlib.Path(sys.argv[3]).write_text(json.dumps({'ready':True}));"
                  "\nwhile True:\n c,_=s.accept();c.sendall(b'P485_EXTERNAL_ALIVE');c.close()")
        # Its argv deliberately intersects the legacy prefix, e.g. 1885/18851.
        process = self.own([sys.executable, "-u", "-c", source, "geometry-web/serve.py", str(port), str(marker)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.assertTrue(self.wait_file(marker)["ready"])
        return process, port

    def run_stub(self, argv, **kwargs):
        if argv[0] == "pkill":
            self.forbidden.append(argv)
            return subprocess.CompletedProcess(argv, 0, b"", b"")
        if argv[:2] == ["python3", "geometry-web/runtime_version.py"]:
            self.probes += 1
            return subprocess.CompletedProcess(argv, 0, json.dumps({"fresh": self.fresh}), "")
        if argv == ["node", "geometry-web/cdp_test.js"]:
            self.cdp_runs += 1
            payload = {"completed": True, "passedAssertions": 77, "failedAssertions": 0}
            return subprocess.CompletedProcess(argv, 0, ("CDP_RESULT " + json.dumps(payload) + "\n").encode(), b"")
        self.fail("P485_UNEXPECTED_SUBPROCESS " + repr(argv))

    def run_phase(self, fresh, port):
        self.fresh = fresh
        # Fault injection traverses the original 180 failed readiness probes;
        # only the artificial one-second polling sleep is made instantaneous.
        # Product PHASE_TIMEOUT and the owned TERM/KILL budgets are unchanged.
        clock = SimpleNamespace(monotonic=time.monotonic, sleep=lambda _seconds: None)
        with patch.object(self.subject.subprocess, "Popen", self.service), \
                patch.object(self.subject.subprocess, "run", self.run_stub), \
                patch.object(self.subject, "time", clock):
            return self.subject.run_phase(ROOT, "negative", self.directory, port, 9451, self.directory / "native")

    def assert_owned_empty(self, name):
        self.assertIsNotNone(self.owned)
        live = self.manager.live_group_members(self.owned.pid)
        print("P485_PROCESS_STATE " + json.dumps({"assertion": name, "ownedPGID": self.owned.pid,
              "child": self.child, "liveOwnedMembers": live, "returncode": self.owned.poll(),
              "probeCount": self.probes, "cdpRuns": self.cdp_runs, "refusedGlobalSignals": self.forbidden}), flush=True)
        self.assertEqual([], live, name)
        self.assertIsNotNone(self.owned.poll(), name + "_REAPED")

    def test_nearby_external_listener_is_untouched(self):
        external, port = self.external_listener()
        target_port = port // 10
        self.assertIn("geometry-web/serve.py " + str(target_port), "geometry-web/serve.py " + str(port))
        result = self.run_phase(True, target_port)
        with socket.create_connection(("127.0.0.1", port), timeout=2) as client:
            response = client.recv(64)
        self.assertEqual(b"P485_EXTERNAL_ALIVE", response, "P485_NEARBY_EXTERNAL_LISTENER_ALIVE")
        self.assertIsNone(external.poll(), "P485_NEARBY_EXTERNAL_PROCESS_ALIVE")
        self.assertEqual([], self.forbidden, "P485_OWNED_PROCESS_GROUP_ONLY")
        self.assertEqual(0, result["exit"])
        self.assert_owned_empty("P485_NORMAL_PHASE_REAPS_OWNED_CHILDREN")

    def test_never_fresh_probe_cleans_owned_children(self):
        with self.assertRaisesRegex(RuntimeError, "R11_BROWSER_WITHDRAWAL_SERVICE_NOT_FRESH: not a kill"):
            self.run_phase(False, 18851)
        self.assertEqual(180, self.probes, "P485_ORIGINAL_READINESS_BUDGET")
        self.assertEqual(0, self.cdp_runs, "P485_NO_CDP_WITH_STALE_SERVICE")
        self.assert_owned_empty("P485_START_FAILURE_REAPS_OWNED_CHILDREN")
        self.assertEqual([], self.forbidden, "P485_OWNED_PROCESS_GROUP_ONLY")


if __name__ == "__main__":
    unittest.main(verbosity=2)
