"""Owned native process cleanup: terminal barrier, bounded budget and isolation."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for directory in (ROOT, ROOT / "geometry-core", ROOT / "geometry-web"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from modeling import ModelError
import scenario_verify as verifier


@unittest.skipUnless(sys.platform.startswith("linux") and Path("/proc/self/stat").is_file(),
                     "owned group completion oracle requires the Linux process namespace")
class ScenarioCleanupContract(unittest.TestCase):
    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux /proc process-group oracle")
    def test_owned_group_waits_for_descendant_and_preserves_other_session(self):
        import json
        import signal
        import subprocess
        import tempfile
        from unittest import mock

        def identity(pid):
            try:
                raw = (Path("/proc") / str(pid) / "stat").read_text()
            except (FileNotFoundError, ProcessLookupError):
                return None
            fields = raw.rsplit(")", 1)[1].split()
            return {"pid": int(raw.split(" ", 1)[0]), "state": fields[0],
                    "group": int(fields[2]), "session": int(fields[3]), "start": int(fields[19])}

        here = identity(os.getpid())
        self.assertEqual(here["pid"], os.getpid(), "H6_SCENARIO_PROC_NAMESPACE")
        self.assertEqual((here["group"], here["session"]), (os.getpgrp(), os.getsid(0)),
                         "H6_SCENARIO_PROC_NAMESPACE")
        real_popen, real_killpg = subprocess.Popen, os.killpg
        owned, pending, observations = [], [], []
        delivered, descendant = [], []
        original_probe = getattr(verifier, "_live_owned_group", None)
        sentinel = real_popen([sys.executable, "-c", "import time; time.sleep(30)"],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, start_new_session=True)
        directory_context = None
        marker = None
        try:
            directory_context = tempfile.TemporaryDirectory(prefix="h6-owned-cleanup-")
            directory = directory_context.name
            marker = Path(directory) / "owned-child.json"
            worker = (
                "import json, os, pathlib, subprocess, sys\n"
                "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], "
                "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
                "record = {'leader': os.getpid(), 'child': child.pid}\n"
                "pathlib.Path(sys.argv[1]).write_text(json.dumps(record))\n"
                "print(json.dumps(record), flush=True)\n"
                "os._exit(0)\n"
            )

            def launch(*args, **kwargs):
                process = real_popen(*args, **kwargs)
                owned.append(process)
                return process

            def defer_owned_signal(group, sig):
                self.assertEqual(len(owned), 1, "H6_SCENARIO_ONE_OWNED_LEADER")
                self.assertEqual(group, owned[0].pid, "H6_SCENARIO_SIGNAL_OWNED_GROUP_ONLY")
                self.assertNotEqual(group, sentinel.pid, "H6_SCENARIO_SENTINEL_NOT_SIGNALLED")
                self.assertEqual(sig, signal.SIGKILL, "H6_SCENARIO_CLEANUP_SIGNAL")
                record = json.loads(marker.read_text())
                self.assertEqual(record["leader"], group, "H6_SCENARIO_FIXTURE_LEADER_IDENTITY")
                if not descendant:
                    row = identity(record["child"])
                    self.assertIsNotNone(row, "H6_SCENARIO_DESCENDANT_STARTED")
                    self.assertEqual((row["group"], row["session"]), (group, group),
                                     "H6_SCENARIO_DESCENDANT_OWNERSHIP")
                    descendant.append(row)
                pending.append((group, sig))

            def observe_then_deliver(process, owner):
                # The old product never calls this probe, and returns with a
                # running descendant. Actual group draining, not a timer,
                # controls when this fixture delivers the pending signal.
                self.assertIsNotNone(original_probe, "H6_SCENARIO_GROUP_PROBE_PRESENT")
                live = original_probe(process, owner)
                observations.append(live)
                if live and pending and not delivered:
                    group, sig = pending[-1]
                    real_killpg(group, sig)
                    delivered.append(group)
                return live

            with mock.patch.object(verifier.subprocess, "Popen", side_effect=launch), \
                 mock.patch.object(verifier.os, "killpg", side_effect=defer_owned_signal), \
                 mock.patch.object(verifier, "_live_owned_group", side_effect=observe_then_deliver, create=True):
                raw = verifier._run_bounded([sys.executable, "-c", worker, str(marker)], b"",
                                            cwd=directory, timeout=2)
            record = json.loads(raw)
            row = identity(record["child"])
            self.assertTrue(row is None or row["state"] in ("Z", "X", "x"),
                            "H6_SCENARIO_OWNED_GROUP_DRAINED: " + repr(row))
            self.assertEqual(delivered, [owned[0].pid], "H6_SCENARIO_DELIVERY_WAS_OBSERVED")
            self.assertGreaterEqual(len(observations), 2, "H6_SCENARIO_RECHECK_AFTER_SIGNAL")
            self.assertTrue(observations[0], "H6_SCENARIO_LIVE_DESCENDANT_POSITIVE_CONTROL")
            self.assertFalse(observations[-1], "H6_SCENARIO_TERMINAL_GROUP_ACK")
            self.assertIsNone(sentinel.poll(), "H6_SCENARIO_UNRELATED_SESSION_STILL_RUNNING")
            sentinel_row = identity(sentinel.pid)
            self.assertIsNotNone(sentinel_row, "H6_SCENARIO_SENTINEL_IDENTITY")
            self.assertEqual((sentinel_row["group"], sentinel_row["session"]),
                             (sentinel.pid, sentinel.pid), "H6_SCENARIO_SENTINEL_SESSION_UNCHANGED")
        finally:
            # Only the proven owner group and the directly owned sentinel.
            # Never enumerate and signal unrelated process-table entries.
            if owned:
                group = owned[0].pid
                if not descendant and marker is not None and marker.exists():
                    record = json.loads(marker.read_text())
                    candidate = identity(record["child"])
                    if record["leader"] == group and candidate is not None and \
                            (candidate["group"], candidate["session"]) == (group, group):
                        descendant.append(candidate)
                row = identity(descendant[0]["pid"]) if descendant else None
                if row is not None and row["start"] == descendant[0]["start"] and \
                        (row["group"], row["session"]) == (group, group) and row["state"] not in ("Z", "X", "x"):
                    try:
                        real_killpg(group, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if owned[0].poll() is None:
                    owned[0].kill()
                owned[0].wait(timeout=5)
            if sentinel.poll() is None:
                sentinel.kill()
            sentinel.wait(timeout=5)
            if directory_context is not None:
                directory_context.cleanup()


    def test_cleanup_deadline_is_shared_and_incomplete_cleanup_overrides_timeout(self):
        marker = "H6_SCENARIO_CLEANUP_SHARED_DEADLINE"
        clock = {"now": 100.0}
        cleanup_waits, probes, held = [], [], []
        original_popen = subprocess.Popen

        def launch(*args, **kwargs):
            process = original_popen(*args, **kwargs)
            real_wait = process.wait
            held.append((process, real_wait))
            first_wait = True

            def wait(timeout=None):
                nonlocal first_wait
                if first_wait:
                    first_wait = False
                    return real_wait(timeout=timeout)
                cleanup_waits.append(timeout)
                # Model four seconds already spent waiting for the held Popen.
                # The remaining group barrier must not receive a fresh five.
                clock["now"] += 4
                return real_wait(timeout=timeout)

            process.wait = wait
            return process

        def still_live(process, owner):
            probes.append((process.pid, owner["group"], owner["session"]))
            clock["now"] += 1
            return [dict(owner)]

        try:
            with tempfile.TemporaryDirectory(prefix="scenario-cleanup-budget-") as directory:
                with mock.patch.object(verifier, "time", types.SimpleNamespace(monotonic=lambda: clock["now"]), create=True), \
                     mock.patch.object(verifier, "_live_owned_group", side_effect=still_live, create=True), \
                     mock.patch.object(verifier.subprocess, "Popen", side_effect=launch):
                    with self.assertRaises(ModelError) as caught:
                        verifier._run_bounded([sys.executable, "-c", "import signal; signal.pause()"],
                                              b"", cwd=directory, timeout=0.5)
            self.assertEqual(caught.exception.code, "SCENARIO_NATIVE_EXIT", marker)
            self.assertIn("cleanup", caught.exception.message, marker)
            self.assertEqual(cleanup_waits, [5.0], marker)
            self.assertEqual(len(probes), 1, marker)
            self.assertLessEqual(clock["now"], 105.0, marker)
            self.assertTrue(all(process.poll() is not None for process, _ in held), marker)
        finally:
            for process, real_wait in held:
                if process.poll() is None:
                    process.kill()
                real_wait(timeout=2)

    def test_borrowed_group_never_scans_or_signals_a_process_group(self):
        marker = "H6_SCENARIO_BORROWED_GROUP_UNTOUCHED"
        original_popen = subprocess.Popen
        held, launch_options = [], []

        def launch(*args, **kwargs):
            launch_options.append(dict(kwargs))
            process = original_popen(*args, **kwargs)
            held.append(process)
            return process

        try:
            with tempfile.TemporaryDirectory(prefix="scenario-borrowed-group-") as directory:
                with mock.patch.object(verifier, "_linux_process_identity", side_effect=AssertionError(marker), create=True) as identities, \
                     mock.patch.object(verifier, "_live_owned_group", side_effect=AssertionError(marker), create=True) as members, \
                     mock.patch.object(verifier.os, "killpg", side_effect=AssertionError(marker)) as signals, \
                     mock.patch.object(verifier.subprocess, "Popen", side_effect=launch):
                    with self.assertRaises(ModelError) as caught:
                        verifier._run_bounded([sys.executable, "-c", "import signal; signal.pause()"],
                                              b"", cwd=directory, timeout=0.5, owns_process_group=False)
                    identities.assert_not_called()
                    members.assert_not_called()
                    signals.assert_not_called()
            self.assertEqual(caught.exception.code, "SCENARIO_NATIVE_TIMEOUT", marker)
            self.assertEqual(len(held), 1, marker)
            self.assertNotIn("start_new_session", launch_options[0], marker)
            self.assertIsNotNone(held[0].poll(), marker)
        finally:
            for process in held:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=2)


if __name__ == "__main__":
    unittest.main()
