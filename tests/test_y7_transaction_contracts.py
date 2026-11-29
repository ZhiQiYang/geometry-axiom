"""Fixed, bounded contracts for the test-only Y7 native byte observer.

These tests establish what the observer measures. Product regressions and the
multi-seed transaction search are separate: these controls are not counted as
new product defects or as browser-lease verification.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests._bridge import find_bridge
from tests.property_geometry.driver import Bridge
from tests.y7_observer import (ObserverInfrastructureError, SUFFIX,
                               find_observer, verify_observer)


class Y7TransactionContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observer = find_observer()
        cls.official = find_bridge()

    @contextmanager
    def session(self, executable=None):
        with tempfile.TemporaryDirectory(prefix="geometry-y7-observer-contract-") as directory:
            bridge = Bridge(executable or self.observer, directory, seconds=15, command_seconds=3)
            try:
                with bridge:
                    yield bridge
            finally:
                destination = os.environ.get("GEOMETRY_Y7_OBSERVER_RECEIPTS")
                if destination:
                    path = Path(destination)
                    path.mkdir(parents=True, exist_ok=True)
                    suffix = "official" if executable == self.official else "observer"
                    target = path / (self._testMethodName + "-" + suffix + ".json")
                    target.write_text(json.dumps(bridge.receipts, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")

    def ok(self, bridge, command):
        reply = bridge.command(command)
        self.assertIs(reply.get("ok"), True, (command, reply))
        return reply

    def unchanged(self, bridge):
        result = self.ok(bridge, "y7-compare")
        for field in ("world_equal", "history_equal", "history_controls_equal", "undo_equal",
                      "redo_equal", "group_base_equal", "revision_equal", "identity_session_equal"):
            self.assertIs(result[field], True, (field, result))
        return result

    def test_observer_is_read_only_and_only_intercepts_exact_commands(self):
        with self.session() as b:
            self.ok(b, "reset")
            self.assertEqual("Y7_NO_CAPTURE", b.command("y7-compare")["code"])
            captured = self.ok(b, "y7-capture")
            self.assertEqual(captured["world_bytes"], captured["captured_bytes"])
            first = self.ok(b, "y7-history")
            self.assertFalse(first["pending"])
            self.assertEqual(first, self.ok(b, "y7-history"))
            self.assertFalse(b.command("y7-history unexpected")["ok"])
            self.assertFalse(b.command("y7-history ")["ok"])
            self.unchanged(b)

    def test_cancel_and_rejection_preserve_active_undo_and_redo_bytes(self):
        with self.session() as b:
            self.ok(b, "reset")
            self.ok(b, "line spec y7_guard 1")
            self.ok(b, "line spec y7_redo 2")
            self.ok(b, "line undo")
            captured = self.ok(b, "y7-capture")
            self.assertEqual((1, 1), (captured["undo_count"], captured["redo_count"]))
            preview = self.ok(b, "line preview spec y7_guard 3")["preview"]
            self.assertTrue(preview["valid"])
            pending = self.ok(b, "y7-history")["preview"]
            self.assertTrue(pending["ready"])
            self.assertEqual(preview["token"], pending["token"])
            self.assertEqual(3, pending["candidate"]["state"])
            self.assertTrue(pending["candidate"]["sealed"])
            self.unchanged(b)
            self.ok(b, "line cancel-preview")
            self.assertFalse(self.ok(b, "y7-history")["preview"]["ready"])
            self.unchanged(b)
            self.assertFalse(b.command("line guide 999 999 v 0")["ok"])
            self.unchanged(b)

    def test_confirmation_is_one_entry_and_roundtrip_restores_raw_world(self):
        with self.session() as b:
            self.ok(b, "reset")
            self.ok(b, "line spec y7_guard 1")
            before = self.ok(b, "y7-capture")
            preview = self.ok(b, "line preview spec y7_guard 3")["preview"]
            self.assertTrue(preview["valid"])
            self.unchanged(b)
            committed = self.ok(b, "line confirm " + str(preview["token"]))
            self.assertTrue(committed["history_changed"])
            after = self.ok(b, "y7-history")
            self.assertEqual(before["undo_count"] + 1, after["undo_count"])
            self.assertEqual(0, after["redo_count"])
            self.assertFalse(after["pending"])
            changed = self.ok(b, "y7-compare")
            self.assertFalse(changed["world_equal"])
            self.assertFalse(changed["history_equal"])
            self.ok(b, "line undo")
            undone = self.ok(b, "y7-compare")
            self.assertTrue(undone["world_equal"])
            self.assertFalse(undone["history_equal"])
            self.assertEqual(1, undone["redo_count"])
            self.ok(b, "line redo")
            self.ok(b, "y7-capture")
            self.ok(b, "line undo")
            self.ok(b, "line redo")
            restored = self.ok(b, "y7-compare")
            self.assertTrue(restored["world_equal"])
            self.assertTrue(restored["history_equal"])
            self.assertFalse(restored["revision_equal"])

    def test_ring_order_and_redo_bytes_survive_cancel_at_full_history(self):
        with self.session() as b:
            self.ok(b, "reset")
            capacity = self.ok(b, "y7-history")["capacity"]
            self.assertEqual(32, capacity, "existing history capacity is unchanged")
            for value in range(capacity + 3):
                self.ok(b, f"line spec y7_ring {value}")
            for _ in range(3):
                self.ok(b, "line undo")
            captured = self.ok(b, "y7-capture")
            self.assertEqual((29, 3, 3),
                             (captured["undo_count"], captured["redo_count"], captured["undo_head"]))
            self.assertEqual((capacity + 1) * captured["world_bytes"], captured["captured_bytes"])
            self.assertTrue(self.ok(b, "line preview spec y7_ring 91")["preview"]["valid"])
            self.ok(b, "line cancel-preview")
            self.unchanged(b)
            self.ok(b, "line redo")
            self.assertFalse(self.ok(b, "y7-compare")["history_equal"])
            self.ok(b, "line undo")
            same = self.ok(b, "y7-compare")
            self.assertTrue(same["world_equal"])
            self.assertTrue(same["history_equal"])

    def test_group_base_is_captured_only_when_active(self):
        with self.session() as b:
            self.ok(b, "reset")
            self.ok(b, "line spec y7_group 1")
            self.ok(b, "line history-begin")
            active = self.ok(b, "y7-capture")
            self.assertTrue(active["grouping"])
            self.assertEqual(3 * active["world_bytes"], active["captured_bytes"])
            self.unchanged(b)
            self.ok(b, "line spec y7_group 2")
            changed = self.ok(b, "y7-compare")
            self.assertFalse(changed["world_equal"])
            self.assertTrue(changed["group_base_equal"])
            self.assertFalse(changed["history_controls_equal"])
            self.ok(b, "line history-abort")
            restored = self.ok(b, "y7-compare")
            self.assertTrue(restored["world_equal"])
            self.assertFalse(restored["group_base_equal"])

    def test_uninstrumented_protocol_matches_official_bridge(self):
        commands = ("reset", "line spec y7_trace 4", "line preview spec y7_trace 5",
                    "line cancel-preview", "line spec y7_trace 6", "line undo", "line redo",
                    "dump", "references", "identity-read")
        with self.session(self.official) as official:
            expected = [self.ok(official, command) for command in commands]
        with self.session() as observer:
            actual = [self.ok(observer, command) for command in commands]
        self.assertEqual(expected, actual, "Y7_OBSERVER_PRESERVES_PRODUCT_PROTOCOL")

    def test_supplied_binary_requires_exact_source_and_executable_receipt(self):
        with tempfile.TemporaryDirectory(prefix="geometry-y7-stale-observer-") as directory:
            copied = Path(directory) / "observer"
            original = Path(self.observer)
            shutil.copyfile(original, copied)
            shutil.copyfile(original.with_name(original.name + SUFFIX),
                            copied.with_name(copied.name + SUFFIX))
            self.assertEqual(str(copied), verify_observer(copied))
            raw = copied.read_bytes()
            copied.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaisesRegex(ObserverInfrastructureError, "Y7_OBSERVER_STALE"):
                verify_observer(copied)


if __name__ == "__main__":
    unittest.main(verbosity=2)
