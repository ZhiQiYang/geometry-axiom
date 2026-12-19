"""Y3: real shared-slot arbitration, exact cancellation and compatible soft previews.

Every owner and challenger is prepared through the product bridge. Caller names
describe holders of receipts, not an invented native session identity. R03 and
R17 carry token+ownerKey; R11/PF6 carry their existing token capability. The test
does not claim that soft previews have an exclusive host lease.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import selectors
import secrets
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import binaries

POLICY = "21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83"
OWNERS = ("r03", "r11", "r17", "pf6")
OWNER_NAMES = {"r03": "framing-template", "r11": "timber-edit",
               "r17": "boundary-pair", "pf6": "panel-fill-builder"}
BATCHES = ("engineering", "assembly", "assembly-generation", "section-profile", "panel-fill")
CHALLENGERS = BATCHES + ("reference", "r03", "r11", "r17", "pf6", "pf6-suggest")
SCENE = """surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000
surface 2 origin 6000 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000
timber 200 27 33 role boundary
place 200 on 2 at-face e0 +u +n
surface 3 origin 12000 0 2500 u +x v +y outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000
boundary 8 outline 0,0 300,0 300,300 0,300 kind room_plan
spec y3_reference 10
"""


def parameter(identifier, value="10"):
    return {"op": "put-parameter", "value": {"id": identifier, "name": "仲裁試驗",
            "fields": [{"id": 1, "name": "尺寸", "type": "dimension", "input": value}]}}


class RecordedBridge:
    """10 s per response, 3 s EOF shutdown; timeouts are infrastructure errors."""
    def __init__(self, binary, directory):
        self.binary, self.directory = binary, directory
        self.rows, self.pending = [], bytearray()
        self.timed_out = self.cleanup_failed = False
        self.stderr = tempfile.TemporaryFile()
        self.process = subprocess.Popen([str(binary)], cwd=ROOT, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=self.stderr)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)

    def command(self, command, request=None):
        # Raw bytes reach the bridge unchanged (L516-1 invalid UTF-8 case).
        data = command if isinstance(command, bytes) else command.encode()
        if isinstance(command, bytes):
            command = command.decode(errors="backslashreplace")
        self.process.stdin.write(data + b"\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + 10
        while b"\n" not in self.pending:
            left = deadline - time.monotonic()
            if left <= 0 or not self.selector.select(left):
                self.timed_out = True
                raise TimeoutError("Y3_BRIDGE_RESPONSE_TIMEOUT: " + command)
            chunk = os.read(self.process.stdout.fileno(), 65536)
            if not chunk:
                raise RuntimeError("Y3_BRIDGE_EOF: " + command)
            self.pending.extend(chunk)
        raw, _, rest = self.pending.partition(b"\n")
        self.pending = bytearray(rest)
        result = json.loads(raw)
        self.rows.append({"command": command, "request": deepcopy(request),
                          "raw": raw.decode(), "reply": result})
        return result

    def packet(self, name, value):
        path = self.directory / "request.json"
        path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return self.command(name + " " + str(path), value)

    def stop(self, case):
        try:
            self.process.stdin.close()
        except BrokenPipeError:
            pass  # Still reap the child and retain its raw exit evidence.
        try:
            code = self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.cleanup_failed = True
            self.process.kill()
            code = self.process.wait(timeout=3)
        self.selector.close()
        self.process.stdout.close()
        self.stderr.seek(0)
        stderr = self.stderr.read().decode(errors="replace")
        self.stderr.close()
        target = os.environ.get("GEOMETRY_Y3_RECEIPTS")
        if target:
            target = Path(target)
            target.mkdir(parents=True, exist_ok=True)
            (target / (case + ".json")).write_text(json.dumps({
                "schema": "y3-native-arbitration/1", "case": case,
                "binary": str(self.binary),
                "binarySha256": hashlib.sha256(Path(self.binary).read_bytes()).hexdigest(),
                "responseTimeoutSeconds": 10, "shutdownTimeoutSeconds": 3,
                "timedOut": self.timed_out, "cleanupFailed": self.cleanup_failed,
                "exitCode": code, "rows": self.rows, "stderr": stderr,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # The official counting runner retains all TestCase instances. Raw
        # transcripts already written above must not retain every parsed World
        # until the following native compiler or feature suite starts.
        self.rows.clear()
        self.pending.clear()
        if code or self.cleanup_failed:
            raise RuntimeError("Y3_BRIDGE_SHUTDOWN_FAILURE: " + str(code))


class CandidateArbitration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        value = os.environ.get("GEOMETRY_TEST_BRIDGE")
        if not value:
            raise RuntimeError("Y3 requires GEOMETRY_TEST_BRIDGE; missing native execution is not a skip")
        info = binaries.inspect_one(binaries.BY_NAME["bridge"], path=value)
        if info.state != "fresh":
            raise RuntimeError("Y3 requires original registry freshness: " + info.state + ": " + info.reason)
        cls.binary = info.path

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="y3-arbitration-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.bridge = RecordedBridge(self.binary, self.directory)
        self.addCleanup(self.bridge.stop, self._testMethodName)
        self.ok("reset")
        scene = self.directory / "seed.scene"
        scene.write_text(SCENE, encoding="utf-8")
        self.ok("loadfile " + str(scene))
        self.batch_apply("engineering", [
            {"op": "publish-material", "value": {"id": "y3-board", "version": 1,
             "kind": "panel", "name": "R03板材", "width": 915, "length": 1830, "thickness": "6"}},
            {"op": "publish-material", "value": {"id": "pf-board", "version": 1,
             "kind": "panel", "name": "PF6板材", "width": 100, "length": 100, "thickness": "9"}},
            parameter(90, "8")])
        self.batch_apply("panel-fill", [
            {"op": "put-finish-surface", "value": {"id": 1, "name": "仲裁完成面", "boundaryId": 8,
             "frame": {"origin": [18000, 0, 0], "U": "+X", "V": "+Y", "N": "+Z"},
             "structureSide": 1, "obstacles": []}},
            {"op": "put-panel-fill", "value": {"id": 1, "finishSurfaceId": 1,
             "panel": {"id": "pf-board", "version": 1}, "lengthAlong": "v", "origin": [0, 0],
             "gap": 3, "pattern": "straight", "threshold": {"parameterId": 90, "fieldId": 1}}}])
        self.ok("identity-epoch " + secrets.token_hex(16))
        self.ok("line identity-ledger activate")

    def command(self, command):
        return self.bridge.command(command)

    def ok(self, command):
        result = self.command(command)
        self.assertTrue(result.get("ok"), "Y3_FIXTURE: " + repr(result))
        return result

    def revision(self):
        return self.ok("engineering-read")["revision"]

    def batch_request(self, family, operations=None):
        if operations is None and family == "panel-fill":
            operations = [{"op": "put-finish-surface", "value": {"id": 1, "name": "仲裁完成面改名", "boundaryId": 8,
                "frame": {"origin": [18000, 0, 0], "U": "+X", "V": "+Y", "N": "+Z"},
                "structureSide": 1, "obstacles": []}}]
        return {"schema": family + "-transaction/1", "expectedRevision": self.revision(),
                "operations": operations or [parameter(91)]}

    def batch_apply(self, family, operations):
        result = self.bridge.packet(family + "-preview", self.batch_request(family, operations))
        self.accepted(result)
        self.ok(family + "-confirm " + str(result["preview"]["token"]))

    def prepare(self, family):
        if family in BATCHES:
            return family + "-preview", self.batch_request(family)
        if family == "reference":
            return "line preview spec y3_reference 11", None
        if family == "r03":
            read = self.bridge.packet("framing-template-read", {"schema": "framing-template-read/1", "boundaryId": 1})
            self.assertTrue(read.get("ok"), "Y3_R03_READ: " + repr(read))
            return "framing-template-preview", {
                "schema": "framing-template-generate/1", "expectedRevision": read["revision"],
                "contextKey": read["contextKey"], "definitionFingerprint": read["definitionFingerprint"],
                "boundaryId": 1, "on": 1, "template": {"id": "flat-ceiling", "version": 1, "policyFingerprint": POLICY},
                "parameters": {"panelWidth": 915, "panelLength": 1830, "gap": 2,
                 "timberWidth": 27, "timberDepth": 33, "maxSecondarySpacing": 367},
                "sources": {"panel": {"id": "y3-board", "version": 1}, "threshold": {"parameterId": 90, "fieldId": 1}},
                "layout": {"corner": "min-min", "lengthAlong": "v"}, "material": {"boundary": "rc", "timber": "literal"}}
        if family == "r11":
            return "timber-edit-preview", {"schema": "timber-edit-transaction/1", "expectedRevision": str(self.revision()),
                "boundaryId": 2, "operations": [{"op": "update-timber-fields", "id": 200,
                 "fields": {"A": {"mode": "direct", "value": 28}}}]}
        if family == "r17":
            read = self.bridge.packet("boundary-pair-read", {"schema": "boundary-pair-read/1", "boundaryId": 3})
            self.assertTrue(read.get("ok"), "Y3_R17_READ: " + repr(read))
            return "boundary-pair-preview", {"schema": "boundary-pair-transaction/1", "boundaryId": 3,
                "contextKey": read["contextKey"], "expectedRevision": read["revision"],
                "operation": {"op": "create", "on": 3, "members": [
                 {"A": 27, "B": 20, "edge": edge, "direction": "+u", "side": "+n"} for edge in ("e0", "e2")]}}
        suggestion = {"schema": "panel-fill-builder-suggest/1", "expectedRevision": str(self.revision()),
            "input": {"fillId": 1, "A": {"kind": "literal", "value": 27}, "B": {"kind": "literal", "value": 30},
                      "roles": {"u": "secondary", "v": "primary"}}, "pre": [], "post": []}
        if family == "pf6-suggest":
            return "pf6-suggest", suggestion
        self.assertEqual("pf6", family)
        result = self.bridge.packet("pf6-suggest", suggestion)
        self.assertTrue(result.get("ok") and result.get("valid"), "Y3_PF6_SUGGEST: " + repr(result))
        selected = [row["key"] for row in result["entries"] if row["valid"] and row.get("selectable", True)]
        self.assertTrue(selected, "Y3_PF6_HAS_REAL_SELECTION")
        return "pf6-select", {"schema": "panel-fill-builder-select/1", "expectedRevision": result["revision"],
            "setKey": result["setKey"], "generation": result["generation"], "selected": selected}

    def invoke(self, request):
        command, value = request
        return self.command(command) if value is None else self.bridge.packet(command, value)

    def accepted(self, result):
        self.assertTrue(result.get("ok") and result.get("preview", {}).get("valid"),
                        "Y3_REAL_CANDIDATE: " + repr({key: result.get(key) for key in ("ok", "code", "error")}) +
                        repr(result.get("preview", {}).get("violations")))
        self.assertIsInstance(result["preview"]["token"], int, "Y3_NONEMPTY_NATIVE_TOKEN")
        return result

    def release(self, family, result, *, cancel=True, wrong=False):
        token = result["preview"]["token"] + int(wrong)
        prefix = {"r03": "framing-template", "r11": "timber-edit", "r17": "boundary-pair", "pf6": "pf6"}.get(family, family)
        if family == "reference":
            return self.command("line cancel-preview" if cancel else "line confirm " + str(token))
        if family == "assembly-generation":
            prefix = "assembly"
        command = prefix + ("-cancel " if cancel else "-confirm ") + str(token)
        if family in ("r03", "r17"):
            command += " " + result["ownerKey"]
        return self.command(command)

    def formal(self):
        result = {}
        for name in ("dump", "identity-read", "newid", "engineering-read"):
            self.ok(name)
            result[name] = self.bridge.rows[-1]["raw"]
        return result

    def history_walk(self):
        result = []
        for direction in ("undo", "redo"):
            states = []
            for _ in range(33):
                reply = self.command("line " + direction)
                if not reply.get("ok"):
                    break
                states.append((self.ok("dump")["text"], self.ok("identity-read"), self.ok("newid")))
            else:
                self.fail("Y3_HISTORY_EXCEEDED_NATIVE_CAPACITY")
            result.append(states)
        return result

    def pending(self, reply, owner, name):
        self.assertFalse(reply.get("ok"), name + ": peer accepted " + repr(reply))
        self.assertEqual("PENDING", reply.get("code"), name + ": not an arbitration refusal")
        self.assertEqual(OWNER_NAMES[owner], reply.get("pendingOwner"), name + ": owner diagnosis")
        self.assertIn("取消", reply.get("error", ""), name + ": visible recovery message")
        self.assertNotIn("token", reply, name + ": does not transfer cancellation capability")

    def protected_case(self, owner, challenger):
        control = self.invoke(self.prepare(challenger))
        if challenger == "pf6-suggest":
            self.assertTrue(control.get("ok") and control.get("valid"), "Y3_CHALLENGER_VALID_WITHOUT_OWNER")
        else:
            self.accepted(control)
            self.assertTrue(self.release(challenger, control).get("ok"), "Y3_CHALLENGER_CAN_CANCEL")
        history = self.history_walk()
        # PF6 proposals are not leases; prepare both callers before either stages.
        incoming = self.prepare(challenger)
        own_request = incoming if owner == challenger == "pf6" else self.prepare(owner)
        before = self.formal()
        owned = self.accepted(self.invoke(own_request))
        rejected = self.invoke(incoming)
        cancelled = self.release(owner, owned)
        after = self.formal()
        after_history = self.history_walk()
        # Collect cleanup and zero-write observations before the named verdict.
        self.assertEqual(before, after, "Y3_REJECT_CANCEL_WORLD_ID_ZERO_WRITE")
        self.assertEqual(history, after_history, "Y3_REJECT_CANCEL_HISTORY_ZERO_WRITE")
        self.assertTrue(cancelled.get("ok") and cancelled.get("cancelled"),
                        "Y3_EXACT_OWNER_REACHABLE_" + owner.upper() + "_AFTER_" + challenger.upper())
        self.pending(rejected, owner, "Y3_PENDING_" + owner.upper() + "_" + challenger.upper())

    def test_Y3_three_family_interleaving_keeps_each_exact_owner(self):
        history = self.history_walk()
        for owner, peers in (("r03", ("engineering", "panel-fill")), ("pf6", ("r11", "r03")),
                             ("r11", ("pf6-suggest", "panel-fill")), ("r17", ("r11", "reference"))):
            with self.subTest(owner=owner):
                incoming = [self.prepare(peer) for peer in peers]
                request = self.prepare(owner)
                before = self.formal()
                owned = self.accepted(self.invoke(request))
                replies = [self.invoke(peer) for peer in incoming]
                cancelled = self.release(owner, owned)
                self.assertTrue(cancelled.get("cancelled"), "Y3_THREE_FAMILY_EXACT_CANCEL_" + owner)
                self.assertEqual(before, self.formal(), "Y3_THREE_FAMILY_ZERO_WRITE")
                for reply in replies:
                    self.pending(reply, owner, "Y3_THREE_FAMILY_PENDING")
        self.assertEqual(history, self.history_walk(), "Y3_THREE_FAMILY_HISTORY_ZERO_WRITE")

    def test_Y3_original_confirm_remains_reachable_after_rejected_peers(self):
        for owner in OWNERS:
            with self.subTest(owner=owner):
                peers = [self.prepare("engineering"), self.prepare("pf6-suggest")]
                owned = self.accepted(self.invoke(self.prepare(owner)))
                before = self.ok("dump")["text"]
                for peer in peers:
                    self.pending(self.invoke(peer), owner, "Y3_CONFIRM_PENDING")
                wrong = self.release(owner, owned, cancel=False, wrong=True)
                self.assertFalse(wrong.get("ok"), "Y3_WRONG_TOKEN_NOT_CONFIRMED")
                committed = self.release(owner, owned, cancel=False)
                self.assertTrue(committed.get("ok") and committed.get("history_changed"), "Y3_ORIGINAL_CONFIRM_REACHABLE_" + owner)
                after = self.ok("dump")["text"]
                self.assertNotEqual(before, after, "Y3_CONFIRM_HAS_REAL_DEFINITION_CHANGE")
                self.ok("line undo")
                self.assertEqual(before, self.ok("dump")["text"], "Y3_CONFIRM_ONE_UNDO")
                self.ok("line redo")
                self.assertEqual(after, self.ok("dump")["text"], "Y3_CONFIRM_ONE_REDO")
                # Restore before for the next feature; all prior candidates are consumed.
                self.ok("line undo")

    def test_Y3_soft_preview_replacement_compatibility(self):
        history = self.history_walk()
        for old_family in ("engineering", "panel-fill", "reference"):
            for new_family in ("engineering", "panel-fill", "reference", "r11"):
                with self.subTest(old=old_family, new=new_family):
                    old_request, new_request = self.prepare(old_family), self.prepare(new_family)
                    before = self.formal()
                    first = self.accepted(self.invoke(old_request))
                    second = self.accepted(self.invoke(new_request))
                    self.assertNotEqual(first["preview"]["token"], second["preview"]["token"], "Y3_SOFT_REPLACE_FRESH_TOKEN")
                    self.release(new_family, second)
                    self.assertEqual(before, self.formal(), "Y3_SOFT_REPLACE_ZERO_WRITE")
        self.assertEqual(history, self.history_walk(), "Y3_SOFT_REPLACE_HISTORY_ZERO_WRITE")

    def test_Y3_pre_parse_error_after_pending_keeps_original_error(self):
        """L516-1: a stale PENDING diagnosis must not replace the next line's own error."""
        history = self.history_walk()
        request, blocked_line = self.prepare("r03"), "line preview spec y3_reference 11"
        bad_lines = (
            # bridge stdin buffer (4096) rejects before feed_line; boundary of the same diagnosis
            ("overlong", "line spec " + "x" * 5000, "指令超過單行上限"),
            ("invalid-utf8", b"line spec y3_reference \xff\xfe", "無效的 UTF-8"),
            ("too-many-fields", "line spec " + " ".join(["x"] * 700), "欄位太多"),
        )
        before = self.formal()
        owned = self.accepted(self.invoke(request))
        for name, line, expected in bad_lines:
            with self.subTest(bad=name):
                self.pending(self.command(blocked_line), "r03", "Y3_L516_BLOCKED_LINE_PENDING_" + name)
                reply = self.command(line)
                self.assertFalse(reply.get("ok"), "Y3_L516_BAD_LINE_REJECTED_" + name + ": " + repr(reply))
                self.assertNotEqual("PENDING", reply.get("code"),
                                    "Y3_L516_STALE_PENDING_NOT_REUSED_" + name + ": " + repr(reply))
                self.assertNotIn("pendingOwner", reply, "Y3_L516_NO_STALE_OWNER_" + name)
                self.assertIn(expected, reply.get("error", ""), "Y3_L516_ORIGINAL_ERROR_" + name + ": " + repr(reply))
        cancelled = self.release("r03", owned)
        after = self.formal()
        self.assertEqual(before, after, "Y3_L516_WORLD_ID_ZERO_WRITE")
        self.assertEqual(history, self.history_walk(), "Y3_L516_HISTORY_ZERO_WRITE")
        self.assertTrue(cancelled.get("ok") and cancelled.get("cancelled"), "Y3_L516_EXACT_OWNER_REACHABLE")

    def test_T9_frontend_reload_recovers_each_abandoned_exclusive_candidate(self):
        history = self.history_walk()
        for owner in OWNERS:
            with self.subTest(owner=owner):
                before = self.formal()
                abandoned = self.accepted(self.invoke(self.prepare(owner)))
                self.pending(self.invoke(self.prepare("engineering")), owner, "T9_RELOAD_DEADLOCK_REPRODUCED")
                recovered = self.command("preview-recover-exclusive")
                self.assertTrue(recovered.get("ok") and recovered.get("recovered"),
                                "T9_RELOAD_ORPHAN_RECOVERED_" + owner + ": " + repr(recovered))
                self.assertEqual(OWNER_NAMES[owner], recovered.get("pendingOwner"),
                                 "T9_RELOAD_EXACT_NATIVE_OWNER_" + owner)
                self.assertFalse(recovered.get("history_changed"), "T9_RELOAD_RECOVERY_ZERO_HISTORY")
                self.assertNotIn("token", recovered, "T9_RELOAD_NEVER_TRANSFERS_CANCEL_CAPABILITY")
                self.assertFalse(self.release(owner, abandoned).get("cancelled", False),
                                 "T9_RELOAD_OLD_CANCEL_CAPABILITY_RETIRED_" + owner)
                again = self.command("preview-recover-exclusive")
                self.assertTrue(again.get("ok") and not again.get("recovered"),
                                "T9_RELOAD_RECOVERY_IDEMPOTENT_" + owner)
                self.assertIsNone(again.get("pendingOwner"), "T9_RELOAD_NO_PHANTOM_OWNER_" + owner)
                replacement = self.accepted(self.invoke(self.prepare(owner)))
                self.assertTrue(self.release(owner, replacement).get("cancelled"),
                                "T9_RELOAD_NEW_PREVIEW_AND_CANCEL_REACHABLE_" + owner)
                self.assertEqual(before, self.formal(), "T9_RELOAD_RECOVERY_WORLD_ID_ZERO_WRITE_" + owner)
        self.assertEqual(history, self.history_walk(), "T9_RELOAD_RECOVERY_HISTORY_ZERO_WRITE")

    def test_T9_reload_recovery_does_not_clear_a_soft_preview(self):
        history = self.history_walk()
        before = self.formal()
        soft = self.accepted(self.invoke(self.prepare("engineering")))
        recovered = self.command("preview-recover-exclusive")
        self.assertTrue(recovered.get("ok") and not recovered.get("recovered"),
                        "T9_SOFT_PREVIEW_NOT_A_RELOAD_ORPHAN")
        self.assertIsNone(recovered.get("pendingOwner"), "T9_SOFT_PREVIEW_HAS_NO_EXCLUSIVE_OWNER")
        self.assertNotIn("token", recovered, "T9_SOFT_PREVIEW_CAPABILITY_NOT_EXPOSED")
        self.assertTrue(self.release("engineering", soft).get("cancelled"),
                        "T9_SOFT_PREVIEW_EXACT_CANCEL_REMAINS_REACHABLE")
        self.assertEqual(before, self.formal(), "T9_SOFT_RECOVERY_WORLD_ID_ZERO_WRITE")
        self.assertEqual(history, self.history_walk(), "T9_SOFT_RECOVERY_HISTORY_ZERO_WRITE")

    def test_H4_invalid_pf6_reselection_preserves_original_cancel_capability(self):
        history = self.history_walk()
        for kind in ("unknown", "duplicate"):
            request = self.prepare("pf6")
            before = self.formal()
            original = self.accepted(self.invoke(request))
            bad = deepcopy(request[1])
            bad["selected"] = ["not-a-candidate"] if kind == "unknown" else [bad["selected"][0]] * 2
            self.pending(self.bridge.packet(request[0], bad), "pf6", "H4_PF6_BAD_RESELECT_RETAIN_" + kind)
            self.assertTrue(self.release("pf6", original).get("cancelled"), "H4_PF6_BAD_RESELECT_ORIGINAL_CANCEL_" + kind)
            self.assertEqual(before, self.formal(), "H4_PF6_BAD_RESELECT_ZERO_WRITE_" + kind)
        self.assertEqual(history, self.history_walk(), "H4_PF6_BAD_RESELECT_HISTORY_ZERO_WRITE")

    def test_H4_invalid_timber_candidate_keeps_owner_until_explicit_cancel(self):
        history = self.history_walk()
        request = self.prepare("r11")
        invalid = deepcopy(request[1])
        invalid["operations"][0]["fields"] = {"role": "custom"}
        before = self.formal()
        rejected = self.bridge.packet(request[0], invalid)
        self.assertTrue(rejected.get("ok"), "H4_R11_INVALID_CANDIDATE_EXISTS")
        self.assertFalse(rejected.get("preview", {}).get("valid"), "H4_R11_CUSTOM_PRIORITY_REQUIRED")
        self.assertIsInstance(rejected.get("preview", {}).get("token"), int)
        self.pending(self.invoke(request), "r11", "H4_R11_INVALID_OWNER_RETAINS_SLOT")
        self.assertTrue(self.release("r11", rejected).get("cancelled"), "H4_R11_INVALID_OWNER_EXACT_CANCEL")
        replacement = self.accepted(self.invoke(request))
        self.assertTrue(self.release("r11", replacement).get("cancelled"), "H4_R11_REVISED_PREVIEW_AFTER_CANCEL")
        self.assertEqual(before, self.formal(), "H4_R11_INVALID_AND_REVISED_ZERO_WRITE")
        self.assertEqual(history, self.history_walk(), "H4_R11_INVALID_AND_REVISED_HISTORY_ZERO_WRITE")

    def test_Y3_load_prepare_has_independent_slot(self):
        for owner in OWNERS:
            with self.subTest(owner=owner):
                request = self.prepare(owner)
                before = self.formal()
                owned = self.accepted(self.invoke(request))
                path = self.directory / "load.scene"
                path.write_text(SCENE, encoding="utf-8")
                loaded = self.ok("load-prepare " + str(path))
                self.assertNotEqual(owned["preview"]["token"], loaded["token"], "Y3_LOAD_DISJOINT_TOKEN")
                self.assertTrue(self.ok("load-cancel " + str(loaded["token"]))["cancelled"], "Y3_LOAD_CANCEL_REACHABLE")
                self.assertTrue(self.release(owner, owned).get("cancelled"), "Y3_LOAD_PRESERVES_EXACT_OWNER")
                self.assertEqual(before, self.formal(), "Y3_LOAD_PREPARE_CANCEL_ZERO_WRITE")

    def test_Y3_fake_r03_command_label_can_be_cancelled_as_ordinary_preview(self):
        history = self.history_walk()
        before = self.formal()
        forged = self.command("line preview framing-template-transaction")
        self.assertTrue(forged.get("ok") and "preview" in forged, "Y3_FAKE_LABEL_REAL_ORDINARY_ENTRY")
        self.assertFalse(forged["preview"]["valid"], "Y3_UNKNOWN_LABEL_IS_NOT_A_FRAMING_TRANSACTION")
        cancelled = self.command("line cancel-preview")
        self.assertEqual(before, self.formal(), "Y3_FAKE_LABEL_CANCEL_ZERO_WRITE")
        self.assertEqual(history, self.history_walk(), "Y3_FAKE_LABEL_CANCEL_HISTORY_ZERO_WRITE")
        self.assertTrue(cancelled.get("ok"), "Y3_FAKE_LABEL_ORDINARY_CANCEL_REACHABLE")

    def test_Y3_fake_r03_command_label_retains_soft_replacement(self):
        history = self.history_walk()
        request = self.prepare("engineering")
        before = self.formal()
        forged = self.command("line preview framing-template-transaction")
        self.assertTrue(forged.get("ok") and "preview" in forged, "Y3_FAKE_LABEL_REAL_ORDINARY_ENTRY")
        self.assertFalse(forged["preview"]["valid"], "Y3_UNKNOWN_LABEL_IS_NOT_A_FRAMING_TRANSACTION")
        replacement = self.invoke(request)
        self.assertTrue(replacement.get("ok"), "Y3_FAKE_LABEL_SOFT_REPLACEMENT_ALLOWED")
        self.accepted(replacement)
        self.assertTrue(self.release("engineering", replacement).get("cancelled"), "Y3_FAKE_LABEL_REPLACEMENT_CANCEL")
        self.assertEqual(before, self.formal(), "Y3_FAKE_LABEL_SOFT_ZERO_WRITE")
        self.assertEqual(history, self.history_walk(), "Y3_FAKE_LABEL_SOFT_HISTORY_ZERO_WRITE")


def _protected_test(owner, challenger):
    def test(self):
        self.protected_case(owner, challenger)
    test.__name__ = "test_Y3_" + owner + "_rejects_" + challenger.replace("-", "_")
    return test


for _owner in OWNERS:
    for _challenger in CHALLENGERS:
        setattr(CandidateArbitration, "test_Y3_" + _owner + "_rejects_" + _challenger.replace("-", "_"),
                _protected_test(_owner, _challenger))


class NativeStageArbitration(unittest.TestCase):
    """The common final barrier must protect owners without any early guard."""
    @classmethod
    def setUpClass(cls):
        cls.spec = binaries.Binary("y3-candidate-arbitration", "y3-candidate-arbitration",
            "tests/y3_candidate_arbitration.c", ["/nologo", "/utf-8", "/O2", "/W3", "/U_WIN32"],
            ["/STACK:16777216"], ["-std=c11", "-O2"], [])
        explicit = os.environ.get("GEOMETRY_Y3_NATIVE")
        if explicit:
            info = binaries.inspect_one(cls.spec, path=explicit)
            if info.state != "fresh":
                raise RuntimeError("Y3 native witness requires original registry freshness: " + info.state + ": " + info.reason)
            cls.binary = info.path
            return
        previous = binaries.OUT_DIR
        try:
            binaries.OUT_DIR = Path(tempfile.gettempdir()) / "geometry-y3-native"
            with binaries.ProcessLock("build"):
                result = binaries.build_one(cls.spec)
            if not result.ok:
                raise RuntimeError("Y3 native witness build failed: " + result.detail)
            cls.binary = cls.spec.path
        finally:
            binaries.OUT_DIR = previous

    def run_case(self, owner, incoming):
        command = [str(self.binary), owner, incoming] if owner != "soft" else [str(self.binary), "soft"]
        started = time.monotonic()
        result = subprocess.run(command, capture_output=True, text=True, timeout=20)
        target = os.environ.get("GEOMETRY_Y3_RECEIPTS")
        if target:
            target = Path(target)
            target.mkdir(parents=True, exist_ok=True)
            (target / (self._testMethodName + ".json")).write_text(json.dumps({
                "schema": "y3-native-stage-witness/1", "command": command, "timeoutSeconds": 20,
                "binarySha256": hashlib.sha256(self.binary.read_bytes()).hexdigest(),
                "exitCode": result.returncode, "seconds": round(time.monotonic() - started, 6),
                "stdout": result.stdout, "stderr": result.stderr,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.assertIn(result.returncode, (0, 1), "Y3 native crash/setup failure is not a semantic verdict: " + result.stderr)
        self.assertEqual(0, result.returncode, result.stderr)

    def test_Y3_native_soft_replacement_still_allowed(self):
        self.run_case("soft", "soft")

    def test_Y3_native_fake_r03_label_is_not_an_exclusive_owner(self):
        self.run_case("fake-label", "soft")


def _native_test(owner, incoming):
    def test(self):
        self.run_case(owner, incoming)
    return test


for _owner in OWNERS:
    for _incoming in ("same", "foreign"):
        setattr(NativeStageArbitration, "test_Y3_native_" + _owner + "_rejects_" + _incoming,
                _native_test(_owner, _incoming))

if __name__ == "__main__":
    unittest.main(verbosity=2)
