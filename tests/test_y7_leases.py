"""Bounded, fixed-seed leases using production JS and the real native bridge.

The existing VM fixture supplies DOM/PDF/picker surfaces only. Native success
responses are never mocked. This covers the actual Session/ReferenceWorkspace/
EngineeringAdapter seam, not the complete HTTP app or Chromium/L4. Raw native
World/history byte properties belong to the separate Y7 observer contracts.
"""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests._bridge import find_bridge

SEED = 0x49507
PROBE = ROOT / "tests/diagnostics/y7_lease_probe.cjs"
CROSS = "r03-then-production-engineering-preview"
CONTROLS = {
    "plain-cancel", "edit-undo-redo-then-cancel", "preview-rejected",
    "edit-blocked-while-lease", "undo-blocked-while-lease", "confirm-one-history",
}


class Y7LeaseContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The suite declares bridge/node prerequisites; do not compile inside it.
        if not os.environ.get("GEOMETRY_TEST_BRIDGE"):
            raise RuntimeError("GEOMETRY_TEST_BRIDGE must identify the registry-built bridge")
        cls.binary = find_bridge()
        cls.node = shutil.which("node")
        if not cls.node:
            raise RuntimeError("Node is required for the real production JS probe")

    def run_probe(self, group):
        with tempfile.TemporaryDirectory(prefix="geometry-y7-lease-") as directory:
            output = Path(directory)
            command = [self.node, str(PROBE), "--bridge", self.binary,
                       "--out", str(output), "--group", group,
                       "--seed", str(SEED), "--assert-no-orphan"]
            child = subprocess.Popen(command, cwd=ROOT, text=True,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     start_new_session=(os.name == "posix"))
            timed_out = False
            try:
                stdout, stderr = child.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                timed_out = True
                if os.name == "posix":
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                else:
                    subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"],
                                   capture_output=True, timeout=5, check=False)
                stdout, stderr = child.communicate(timeout=5)
            (output / "stdout.txt").write_text(stdout, encoding="utf-8")
            (output / "stderr.txt").write_text(stderr, encoding="utf-8")
            (output / "execution.json").write_text(json.dumps({
                "command": command, "seed": SEED, "group": group,
                "timeout_seconds": 30, "timed_out": timed_out,
                "exit_code": child.returncode,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            destination = os.environ.get("GEOMETRY_Y7_LEASE_RECEIPTS")
            if destination:
                target = Path(destination) / self._testMethodName
                target.parent.mkdir(parents=True, exist_ok=True)
                # Existing raw evidence is never overwritten by a rerun.
                shutil.copytree(output, target)
            self.assertFalse(timed_out, "Y7_HARNESS_TIMEOUT; not a product-property result")
            self.assertIn(child.returncode, (0, 1), "Y7_HARNESS_ERROR\n" + stderr + stdout)
            self.assertTrue((output / "summary.json").is_file(),
                            "Y7_SUMMARY_MISSING\n" + stderr + stdout)
            summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(SEED, summary["seed"])
            self.assertEqual(group, summary["group"])
            self.assertFalse(summary["observer"], "This suite uses the official bridge")
            return summary, child.returncode

    def test_fixed_seed_peer_preview_keeps_exact_r03_cancel_reachable(self):
        summary, exit_code = self.run_probe("cross")
        self.assertEqual([CROSS], [row["name"] for row in summary["results"]])
        row = summary["results"][0]
        self.assertTrue(row["held"]["pending"])
        self.assertTrue(row["held"]["sessionHasLease"])
        self.assertTrue(row["held"]["sessionHasCandidate"])
        self.assertTrue(row["serializedWorldUnchanged"])
        self.assertTrue(row["localHistoryUnchanged"])
        # A correct implementation may reject the peer or retain both owners.
        # Either way the actual old Session must be able to cancel its lease.
        self.assertIs(row["cancelReachable"], True,
                      "Y7_R03_LEASE_HAS_REACHABLE_CANCEL: " + json.dumps({
                          "seed": SEED, "peer_token": row["laterToken"],
                          "peer_error": row["laterError"],
                          "first_cancel": row["firstCancel"],
                          "retry_cancel": row["retryCancel"],
                          "remaining_lease": row["afterRetry"]["lease"],
                      }, ensure_ascii=False, sort_keys=True))
        self.assert_js_unchanged(row)
        self.assertEqual([], summary["failures"])
        self.assertEqual(0, exit_code)

    def assert_js_unchanged(self, row):
        # Y522-2: a cancel, rejection or cross preview must not leave residue in
        # the production ProjectStore state or the feature attachments.
        self.assertIs(row["projectUnchanged"], True,
                      "Y7_JS_PROJECT_UNCHANGED: " + json.dumps(row.get("after", row.get("afterRetry", {})).get("lease", {}).get("project"), ensure_ascii=False, sort_keys=True))
        self.assertIs(row["attachmentsUnchanged"], True, "Y7_JS_FEATURE_ATTACHMENTS_UNCHANGED")

    def test_fixed_seed_cancel_edit_undo_reject_and_confirm_controls(self):
        summary, exit_code = self.run_probe("controls")
        rows = {row["name"]: row for row in summary["results"]}
        self.assertEqual(CONTROLS, set(rows))
        self.assertEqual([], summary["failures"])
        for name, row in rows.items():
            with self.subTest(scenario=name):
                self.assertIs(row["cancelReachable"], True)
                if name == "confirm-one-history":
                    self.assertTrue(row["reply"]["ok"])
                    self.assertTrue(row["reply"]["history_changed"])
                    self.assertEqual(1, row["localHistoryDelta"])
                else:
                    self.assertTrue(row["serializedWorldUnchanged"])
                    # This is the production JS undo entry count, not raw bytes.
                    self.assertTrue(row["localHistoryUnchanged"])
                    self.assert_js_unchanged(row)
                if name in ("edit-blocked-while-lease", "undo-blocked-while-lease"):
                    self.assertIsNotNone(row["rejected"]["error"])
                    self.assertFalse(row["reachedNative"])
                if name == "preview-rejected":
                    self.assertEqual("POLICY_RULE_CONFLICT", row["rejected"]["error"]["code"])
        self.assertEqual(0, exit_code)


if __name__ == "__main__":
    unittest.main()
