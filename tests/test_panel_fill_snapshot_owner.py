"""W3: typed PF-4B ownership through the actual shared native preview slot.

Use Y3's real scene/bridge preparation, never its verdict or a model of the
implementation. Ordinary engineering previews remain replaceable. A request
containing an actual export operation keeps its exact engineering token until
confirmation or explicit cancellation, including invalid export candidates.
"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests import test_y3_candidate_arbitration as y3


def export(identifier=71):
    return {"op": "export-fill-grid-snapshot", "value": {
        "fillId": 1, "id": identifier, "mainAlong": "none"}}


class PanelFillSnapshotOwner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        y3.CandidateArbitration.setUpClass.__func__(cls)

    setUp = y3.CandidateArbitration.setUp
    command = y3.CandidateArbitration.command
    ok = y3.CandidateArbitration.ok
    revision = y3.CandidateArbitration.revision
    batch_request = y3.CandidateArbitration.batch_request
    batch_apply = y3.CandidateArbitration.batch_apply
    prepare = y3.CandidateArbitration.prepare
    invoke = y3.CandidateArbitration.invoke
    accepted = y3.CandidateArbitration.accepted
    release = y3.CandidateArbitration.release
    formal = y3.CandidateArbitration.formal
    history_walk = y3.CandidateArbitration.history_walk

    def request(self, operations=None):
        return "engineering-preview", self.batch_request("engineering", operations or [export()])

    def assert_pending(self, response, marker):
        self.assertFalse(response.get("ok"), marker + ": peer replaced the snapshot candidate")
        self.assertEqual("PENDING", response.get("code"), marker + ": not owner arbitration")
        self.assertEqual("panel-fill-snapshot", response.get("pendingOwner"), marker + ": owner kind")
        self.assertIn("獨立快照", response.get("error", ""), marker + ": actionable owner message")
        self.assertIn("取消", response.get("error", ""), marker + ": reachable cancellation")
        self.assertNotIn("token", response, marker + ": does not disclose another caller's capability")

    def assert_cancelled(self, response):
        self.assertTrue(response.get("ok") and response.get("cancelled"),
                        "W3_EXACT_CANCEL_REACHABLE: " + repr(response))

    def test_W3_capability_profile_is_explicit_and_partial(self):
        state = self.ok("engineering-read")["state"]
        self.assertEqual({"schema": "panel-fill-snapshot-native/1", "supported": True, "complete": False},
                         state.get("panel_fill_snapshot"), "W3_NATIVE_SNAPSHOT_PROFILE")
        self.assertNotIn("panel-fill-snapshot-native/1", state["capabilities"],
                         "W3_SNAPSHOT_NOT_A_NEW_SCENE_REQUIREMENT")

    def protected_case(self, challenger):
        incoming = self.request([export(72)]) if challenger == "snapshot" else self.prepare(challenger)
        # A positive control proves this peer can actually prepare on this scene.
        control = self.invoke(incoming)
        if challenger == "pf6-suggest":
            self.assertTrue(control.get("ok") and control.get("valid"), "W3_PEER_POSITIVE_CONTROL")
        else:
            self.accepted(control)
            released = self.release("engineering" if challenger == "snapshot" else challenger, control)
            self.assertTrue(released.get("ok"), "W3_PEER_POSITIVE_CANCEL")
            if challenger != "reference":
                self.assert_cancelled(released)
        history = self.history_walk()
        incoming = self.request([export(72)]) if challenger == "snapshot" else self.prepare(challenger)
        own_request = self.request()
        before = self.formal()
        owned = self.accepted(self.invoke(own_request))
        rejected = self.invoke(incoming)
        cancelled = self.release("engineering", owned)
        after = self.formal()
        self.assert_pending(rejected, "W3_OWNER_RETAINS_SLOT_" + challenger.upper())
        self.assert_cancelled(cancelled)
        self.assertEqual(before, after, "W3_PEER_CANCEL_WORLD_ID_REVISION_ZERO_WRITE")
        self.assertEqual(history, self.history_walk(), "W3_PEER_CANCEL_HISTORY_ZERO_WRITE")

    def peer_owner_case(self, family):
        incoming = self.request()
        before = self.formal()
        owned = self.accepted(self.invoke(self.prepare(family)))
        rejected = self.invoke(incoming)
        cancelled = self.release(family, owned)
        self.assertFalse(rejected.get("ok"), "W3_RESPECTS_PEER_OWNER_" + family.upper())
        self.assertEqual("PENDING", rejected.get("code"), "W3_RESPECTS_PEER_PENDING")
        self.assertEqual(y3.OWNER_NAMES[family], rejected.get("pendingOwner"), "W3_RESPECTS_EXACT_PEER")
        self.assert_cancelled(cancelled)
        self.assertEqual(before, self.formal(), "W3_PEER_OWNER_CANCEL_ZERO_WRITE")

    def test_W3_tokenless_cancel_cannot_consume_snapshot(self):
        history = self.history_walk()
        before = self.formal()
        owned = self.accepted(self.invoke(self.request()))
        result = self.command("line cancel-preview")
        cancelled = self.release("engineering", owned)
        self.assertFalse(result.get("ok"), "W3_TOKENLESS_CANCEL_REFUSED")
        self.assertIn("token", result.get("error", "").lower(), "W3_TOKENLESS_CANCEL_EXPLAINS_EXACT_ROUTE")
        self.assert_cancelled(cancelled)
        self.assertEqual(before, self.formal(), "W3_TOKENLESS_CANCEL_ZERO_WRITE")
        self.assertEqual(history, self.history_walk(), "W3_TOKENLESS_CANCEL_HISTORY_ZERO_WRITE")

    def test_W3_wrong_token_and_foreign_terminal_preserve_confirm(self):
        owned = self.accepted(self.invoke(self.request()))
        token = owned["preview"]["token"]
        before = self.ok("dump")["text"]
        revision = self.revision()
        self.assertFalse(self.command("engineering-cancel " + str(token + 1)).get("cancelled"), "W3_WRONG_CANCEL_TOKEN")
        self.assertFalse(self.command("engineering-confirm " + str(token + 1)).get("ok"), "W3_WRONG_CONFIRM_TOKEN")
        for route in ("panel-fill", "assembly", "section-profile", "timber-edit", "pf6"):
            with self.subTest(route=route):
                self.assertFalse(self.command(route + "-cancel " + str(token)).get("cancelled"), "W3_FOREIGN_CANCEL")
                self.assertFalse(self.command(route + "-confirm " + str(token)).get("ok"), "W3_FOREIGN_CONFIRM")
        self.assertFalse(self.command("line confirm " + str(token)).get("ok"), "W3_ORDINARY_CONFIRM_REFUSED")
        committed = self.release("engineering", owned, cancel=False)
        self.assertTrue(committed.get("ok") and committed.get("history_changed"), "W3_ORIGINAL_CONFIRM_REACHABLE")
        self.assertEqual(revision + 1, committed.get("revision"), "W3_CONFIRM_ONE_REVISION")
        after = self.ok("dump")["text"]
        self.assertNotEqual(before, after, "W3_CONFIRM_CREATED_ORDINARY_SOURCE")
        self.ok("line undo")
        self.assertEqual(before, self.ok("dump")["text"], "W3_CONFIRM_ONE_UNDO")
        self.ok("line redo")
        self.assertEqual(after, self.ok("dump")["text"], "W3_CONFIRM_ONE_REDO")

    def test_W3_export_inside_ordered_batch_keeps_owner(self):
        request = self.request([y3.parameter(91, "5"), export(), y3.parameter(91, "7")])
        incoming = self.prepare("engineering")
        before = self.formal()
        owned = self.accepted(self.invoke(request))
        rejected = self.invoke(incoming)
        cancelled = self.release("engineering", owned)
        self.assert_pending(rejected, "W3_ORDERED_EXPORT_IS_TYPED_OWNER")
        self.assert_cancelled(cancelled)
        self.assertEqual(before, self.formal(), "W3_ORDERED_EXPORT_CANCEL_ZERO_WRITE")

    def test_W3_invalid_export_keeps_exact_cancel(self):
        operation = export()
        operation["value"]["fillId"] = 999
        incoming = self.prepare("engineering")
        before = self.formal()
        owned = self.invoke(self.request([operation]))
        self.assertTrue(owned.get("ok") and "preview" in owned, "W3_INVALID_EXPORT_IS_REAL_CANDIDATE")
        self.assertFalse(owned["preview"]["valid"], "W3_INVALID_EXPORT_NO_CONFIRM_PERMISSION")
        rejected = self.invoke(incoming)
        cancelled = self.release("engineering", owned)
        self.assert_pending(rejected, "W3_INVALID_EXPORT_CANCEL_STILL_OWNS_SLOT")
        self.assert_cancelled(cancelled)
        self.assertEqual(before, self.formal(), "W3_INVALID_EXPORT_ZERO_WRITE")

    def test_W3_ordinary_preview_after_cancel_is_soft(self):
        owned = self.accepted(self.invoke(self.request()))
        self.assert_cancelled(self.release("engineering", owned))
        before = self.formal()
        # A substring in an ordinary field is not an operation or owner identity.
        value = y3.parameter(91)
        value["value"]["name"] = "export-fill-grid-snapshot"
        first = self.accepted(self.invoke(self.request([value])))
        second = self.invoke(self.prepare("engineering"))
        self.assertTrue(second.get("ok"), "W3_ORDINARY_BATCH_STILL_SOFT")
        self.accepted(second)
        self.assertNotEqual(first["preview"]["token"], second["preview"]["token"], "W3_SOFT_REPLACE_FRESH_TOKEN")
        self.assert_cancelled(self.release("engineering", second))
        self.assertEqual(before, self.formal(), "W3_SOFT_REPLACE_ZERO_WRITE")

    def test_W3_forged_command_label_is_not_an_owner(self):
        before = self.formal()
        for label in ("panel-fill-snapshot", "export-fill-grid-snapshot"):
            with self.subTest(label=label):
                forged = self.command("line preview " + label)
                self.assertTrue(forged.get("ok") and "preview" in forged, "W3_FAKE_LABEL_REAL_ENTRY")
                self.assertFalse(forged["preview"]["valid"], "W3_FAKE_LABEL_NOT_AN_EXPORT")
                self.ok("line cancel-preview")
                self.command("line preview " + label)
                second = self.invoke(self.prepare("engineering"))
                self.assertTrue(second.get("ok"), "W3_FAKE_LABEL_REPLACEMENT_ALLOWED")
                self.accepted(second)
                self.assert_cancelled(self.release("engineering", second))
        self.assertEqual(before, self.formal(), "W3_FAKE_LABEL_ZERO_WRITE")


def _protected(challenger):
    def test(self):
        self.protected_case(challenger)
    return test


def _respects(family):
    def test(self):
        self.peer_owner_case(family)
    return test


for _challenger in y3.CHALLENGERS + ("snapshot",):
    setattr(PanelFillSnapshotOwner, "test_W3_snapshot_rejects_" + _challenger.replace("-", "_"), _protected(_challenger))
for _family in y3.OWNERS:
    setattr(PanelFillSnapshotOwner, "test_W3_snapshot_respects_" + _family, _respects(_family))


if __name__ == "__main__":
    unittest.main(verbosity=2)
