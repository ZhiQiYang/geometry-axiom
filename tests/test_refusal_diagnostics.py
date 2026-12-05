"""Z4: ten real native refusals through their shipped presentation consumers.

The semantic oracle is a literal fixture, independent of the proposed formatter.
The bridge, native diagnostics, preview ownership and query results are real.
Node executes the existing reference dialog / GridRuleLines.rows with a finite
DOM; this is adapter evidence, not browser E2E, focus navigation or layout proof.

The public history check visits every observable undo and redo state in a fresh
control and a rejected session, compares canonical scene bytes and public state,
then restores the original cursor. It does NOT claim native struct-byte equality.
An additional test-only observer includes the unchanged bridge and independently
memcmp-checks live World bytes and every occupied undo/redo slot. Its successful
edit control must detect real changes. It does not replace the official binary.
No proposed module is imported unconditionally: unpatched main fails at a named
Z4_*_MESSAGE assertion after the refusal / state / history / recovery checks.
"""
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests import _bridge  # noqa: E402

FIXTURE = json.loads((ROOT / "tests/fixtures/z4_refusal_cases.json").read_text(encoding="utf-8"))
CASES = {case["code"]: case for case in FIXTURE["cases"]}
HISTORY_BOUND = 34  # Existing native history is bounded; the small fixtures use < 16 entries.


def evidence(case, kind, value):
    """Optional review artifact; enabling it never changes a test verdict."""
    directory = os.environ.get("GEOMETRY_Z4_EVIDENCE_DIR")
    if directory:
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        (target / (case["id"] + "-" + kind + ".json")).write_text(json.dumps({
            "schema": "z4-refusal-evidence/1", "case": case["id"], "command": case["command"],
            **value}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class BoundedBridge:
    """Small bounded transport; failures include stderr, never skip or mock."""
    def __init__(self, executable):
        self.errors = tempfile.TemporaryFile(mode="w+b")
        self.process = subprocess.Popen([executable], cwd=ROOT, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=self.errors, text=True, encoding="utf-8", bufsize=1)
        self.output = queue.Queue()
        self.last_wire = ""

        def read():
            try:
                for line in self.process.stdout:
                    self.output.put(line)
            finally:
                self.output.put(None)
        self.reader = threading.Thread(target=read, daemon=True)
        self.reader.start()

    def command(self, command):
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()
        try:
            wire = self.output.get(timeout=10)
        except queue.Empty as error:
            raise AssertionError("Z4_BRIDGE_TIMEOUT: " + command) from error
        if wire is None:
            self.errors.seek(0)
            raise AssertionError("Z4_BRIDGE_EOF: " + command + "\n" +
                                 self.errors.read().decode("utf-8", errors="replace"))
        self.last_wire = wire
        return json.loads(wire)

    def commit(self, command):
        result = self.command("line " + command)
        if "preview" in result:
            assert result["preview"]["valid"] is True, (command, result)
            result = self.command("line confirm " + str(result["preview"]["token"]))
        assert result.get("ok") is True, (command, result)
        return result

    def stop(self):
        try:
            if self.process.stdin:
                self.process.stdin.close()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        finally:
            self.process.stdout.close()
            self.reader.join(timeout=1)
            self.errors.close()


def source(u="repeat 0 600", v="repeat 0 400"):
    return f"grid-system 0 name-hex 7a34 main-along none u {u} v {v}"


def rule(divisions="3 2", selector="all-cells"):
    return f"grid-source-rule 0 create name-hex 7a34 selector {selector} divide {divisions}"


def prepare(session, code):
    assert session.command("reset")["ok"]
    assert session.command("identity-epoch " + "78" * 16)["ok"]
    if code == "SOURCE_KIND":
        session.commit(source("explicit 0 600", "explicit 0 400"))
    elif code == "QUERY_CAPACITY":
        session.commit(source("repeat 0 2", "repeat 0 2"))
        session.commit(rule("2 1"))
    else:
        # INDEX_RANGE isolates an invalid index from unrelated support failure:
        # its cell spans the full face and real boundary timbers support +v.
        session.commit(source(v="repeat 0 1600") if code == "INDEX_RANGE" else source())
        if code in ("RULE_OVERLAP", "RULE_REFERENCED", "RULE_MISSING", "INDEX_RANGE"):
            session.commit(rule())
        if code == "SELECTOR_MISS":
            session.commit(rule(selector="cell -2 1"))
    if code in ("RULE_REFERENCED", "MANUAL_CONFLICT", "INDEX_RANGE"):
        session.commit("boundary 1 outline 100,200 2100,200 2100,1800 100,1800")
        fingerprint = session.command("boundary 1")["geometryFingerprint"]
        session.commit("grid-binding 0 on-boundary 1 from-system 0 vertex outer 0 geometry-hash " +
                       fingerprint + " cell -2 1 anchor 0 1 0 1")
        session.commit("placement 1 on boundary 1 origin 0 0 0 u +x v +y")
        session.commit("grid 10 on 1 from-binding 0")
        if code == "RULE_REFERENCED":
            session.commit("guide 1 1 v gridrule:10:0:1:-2:1:u:0")
        elif code == "MANUAL_CONFLICT":
            session.commit("subgrid 11 parent 10 lattice-cell -2 1 divisions u 2 v 2")
        else:
            for timber, edge in ((81, "e0"), (82, "e2")):
                session.commit(f"timber {timber} 20 20 role boundary")
                session.commit(f"place {timber} on 1 at-face {edge} +u +n")
            session.commit("timber 9 20 20 role primary")
    # Both histories are populated: a failed attempt must preserve redo as well.
    session.commit("spec z4_history 901")
    session.commit("spec z4_history 902")
    session.commit("undo")


def snapshot(session):
    result = {}
    dump = session.command("dump")
    assert dump["ok"] is True, dump
    result["scene_bytes"] = dump["text"].encode("utf-8")
    for name in ("objects", "references", "newid"):
        value = session.command(name)
        assert value["ok"] is True, value
        # Exact wire bytes as well as scene bytes catch presentation-independent
        # object/reference ordering or identity changes hidden by JSON equality.
        result[name + "_wire_bytes"] = session.last_wire.encode("utf-8")
    read = session.command("engineering-read")
    assert read["ok"] is True, read
    result["revision"] = read["revision"]
    return result


def canonical_history(session):
    initial = snapshot(session)
    trace, count = [], {}
    for action in ("undo", "redo"):
        count[action] = 0
        for _ in range(HISTORY_BOUND):
            reply = session.command("line " + action)
            trace.append((action, reply.get("ok"), reply.get("history_changed"), snapshot(session)))
            if not reply.get("ok"):
                break
            count[action] += 1
        else:
            raise AssertionError("Z4_HISTORY_BOUND: " + action)
    assert count["undo"] > 0 and count["redo"] > count["undo"], count
    for _ in range(count["redo"] - count["undo"]):
        assert session.command("line undo")["ok"] is True
    restored = snapshot(session)
    assert {k: v for k, v in initial.items() if k != "revision"} == {
        k: v for k, v in restored.items() if k != "revision"}, "Z4_HISTORY_CURSOR_RESTORED"
    return trace, restored, count


class RefusalDiagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if FIXTURE["schema"] != "z4-refusal-diagnostics/1" or len(CASES) != 10:
            raise AssertionError("Z4_LITERAL_FIXTURE_SCHEMA")
        executable = (os.environ.get(_bridge.ENV_PRIMARY) or os.environ.get(_bridge.ENV_LEGACY) or
                      str(_bridge.binaries.BY_NAME["bridge"].path))
        cls.bridge = _bridge.binaries.require_fresh("bridge", executable)
        cls.node = shutil.which("node")
        if not cls.node:
            raise AssertionError("Z4_NODE_REQUIRED: the real presentation consumer cannot be skipped")

    def exercise(self, code):
        case, tag = CASES[code], CASES[code]["id"]
        control, native = BoundedBridge(self.bridge), BoundedBridge(self.bridge)
        self.addCleanup(control.stop)
        self.addCleanup(native.stop)
        prepare(control, code)
        prepare(native, code)
        before = snapshot(native)
        self.assertEqual(snapshot(control), before, tag + "_CONTROL_PRECONDITION")
        reply = native.command(case["command"])
        if "preview" in reply:
            self.assertIs(reply["preview"]["valid"], False, tag + "_NATIVE_REFUSAL")
            self.assertIs(reply.get("history_changed"), False, tag + "_NATIVE_NO_COMMIT")
            actual = "\n".join(issue.get("actual", "") for issue in reply["preview"]["violations"])
        else:
            self.assertIs(reply.get("ok"), False, tag + "_NATIVE_REFUSAL")
            actual = reply.get("error")
        self.assertEqual(case["raw"], actual, tag + "_NATIVE_RAW_UNCHANGED")
        self.assertEqual(before, snapshot(native), tag + "_STATE_BYTES_UNCHANGED")
        if "preview" in reply:
            self.assertTrue(native.command("line cancel-preview")["ok"], tag + "_CANCEL")
            self.assertEqual(before, snapshot(native), tag + "_CANCEL_STATE_BYTES_UNCHANGED")
        observed_control = canonical_history(control)
        observed_native = canonical_history(native)
        self.assertEqual(observed_control, observed_native, tag + "_CANONICAL_UNDO_REDO_UNCHANGED")

        # Real user repair, after returning to edit. The helper receives this
        # genuine second native reply and drives the existing dialog again.
        for command in case.get("recovery_before", []):
            native.commit(command)
        if "target" in case:
            recovery_before = snapshot(native)
            recovery = native.command(case["recovery"])
            self.assertTrue(recovery.get("ok"), (tag + "_RECOVERY_NATIVE", recovery))
            self.assertEqual(recovery_before, snapshot(native), tag + "_RECOVERY_QUERY_READONLY")
        else:
            recovery = native.command("line preview " + case["recovery"])
            self.assertTrue(recovery.get("ok") and recovery.get("preview", {}).get("valid"),
                            (tag + "_RECOVERY_NATIVE", recovery))
        payload = {"reply": reply, "recovery": recovery, "target": case.get("target"),
                   "recoveryTarget": case.get("recovery_target")}
        rendered = subprocess.run([self.node, str(ROOT / "tests/helpers/z4_refusal_render.js")],
            input=json.dumps(payload, ensure_ascii=False), text=True, encoding="utf-8",
            capture_output=True, timeout=15, check=False)
        self.assertEqual(0, rendered.returncode, tag + "_RENDERER_EXECUTION\n" + rendered.stderr)
        shown = json.loads(rendered.stdout)
        self.assertTrue(shown["replyUnchanged"], tag + "_NATIVE_REPLY_IMMUTABLE")
        if "preview" in reply:
            self.assertTrue(shown["confirmDisabled"], tag + "_CONFIRM_DISABLED")
            self.assertEqual("返回修改", shown["cancelText"], tag + "_RETURN_TO_EDIT")
            self.assertTrue(shown["cancelFocused"], tag + "_INITIAL_CANCEL_FOCUS_ADAPTER")
            self.assertEqual([{"action": "cancel", "token": reply["preview"]["token"]}],
                             shown["calls"], tag + "_CANCEL_OWNER")
            self.assertFalse(shown["cancelResult"]["ok"], tag + "_CANCEL_NOT_COMMIT")
            self.assertTrue(shown["dialogRemoved"], tag + "_DIALOG_CLEANUP")
            self.assertEqual([{"action": "confirm", "token": recovery["preview"]["token"]}],
                             shown["recoveryCalls"], tag + "_RECOVERY_OWNER")
            self.assertTrue(shown["recoveryResult"]["ok"] and shown["recoveryDialogRemoved"],
                            tag + "_RECOVERY_PRESENTATION")
            committed = native.command("line confirm " + str(recovery["preview"]["token"]))
            self.assertTrue(committed.get("ok"), tag + "_RECOVERY_COMMIT")
        else:
            self.assertTrue(shown["recoveryReadOnly"], tag + "_RECOVERY_PRESENTATION")
            self.assertGreater(shown["recoveryRows"], 0, tag + "_RECOVERY_ROWS")
        self.assertIn(actual, shown["allText"], tag + "_RAW_DETAIL_PRESERVED")
        self.assertIn(case["clause"], shown["allText"], tag + "_CLAUSE_PRESERVED")
        evidence(case, "presentation", {"native": reply, "recovery": recovery, "rendered": shown,
            "unchangedState": {key: hashlib.sha256(value).hexdigest() if isinstance(value, bytes) else value
                               for key, value in before.items()},
            "publicHistory": {"kind": "observable canonical bytes; not native struct bytes",
                              "equal": True, "counts": observed_native[2]},
            "nativeRecoverySucceeded": True})

        # Deliberately last: withdrawal must reach an actual semantic assertion,
        # after genuine refusals, unchanged state/history and recovery all ran.
        parts = re.search(r"位置：(.*?)原因：(.*?)修改：(.*)", shown["primary"], re.S)
        self.assertIsNotNone(parts, tag + "_MESSAGE: missing where / why / fix\n" + shown["primary"])
        for field, text in zip(("where", "why", "fix"), parts.groups()):
            for pattern in case[field]:
                self.assertRegex(text, pattern, tag + "_MESSAGE: " + field + "\n" + shown["primary"])

    def test_z4_01_division_not_exact(self):
        self.exercise("DIVISION_NOT_EXACT")

    def test_z4_02_division_range(self):
        self.exercise("DIVISION_RANGE")

    def test_z4_03_source_kind(self):
        self.exercise("SOURCE_KIND")

    def test_z4_04_rule_overlap(self):
        self.exercise("RULE_OVERLAP")

    def test_z4_05_rule_referenced(self):
        self.exercise("RULE_REFERENCED")

    def test_z4_06_rule_missing(self):
        self.exercise("RULE_MISSING")

    def test_z4_07_manual_conflict(self):
        self.exercise("MANUAL_CONFLICT")

    def test_z4_08_index_range(self):
        self.exercise("INDEX_RANGE")

    def test_z4_09_selector_miss(self):
        self.exercise("SELECTOR_MISS")

    def test_z4_10_query_capacity(self):
        self.exercise("QUERY_CAPACITY")


class RefusalMemory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests.helpers.z4_history_bridge import build
        cls.bridge = build()

    def test_ten_refusals_preserve_live_world_and_history_bytes(self):
        """Literal memcmp, separately from canonical public history evidence.

        Captures include all occupied ring slots and history cursor/group flags.
        These ten fixtures have populated undo and redo, with no active group;
        they make no claim about failed subcommits inside an unrelated group.
        """
        for code, case in CASES.items():
            with self.subTest(code=code):
                native = BoundedBridge(self.bridge)
                try:
                    prepare(native, code)
                    pin = native.command("__z4_capture")
                    self.assertTrue(pin.get("ok"), pin)
                    self.assertGreater(pin["worldBytes"], 0)
                    self.assertGreater(pin["historyBytes"], 0)
                    self.assertGreater(pin["undoCount"], 0)
                    self.assertGreater(pin["redoCount"], 0)
                    tag = case["id"]
                    comparisons = []
                    reply = native.command(case["command"])
                    if "preview" in reply:
                        self.assertIs(reply["preview"]["valid"], False, tag + "_MEMORY_REAL_REFUSAL")
                        actual = "\n".join(issue.get("actual", "") for issue in reply["preview"]["violations"])
                    else:
                        self.assertIs(reply.get("ok"), False, tag + "_MEMORY_REAL_REFUSAL")
                        actual = reply.get("error")
                    self.assertEqual(case["raw"], actual, tag + "_MEMORY_NATIVE_RAW")
                    for stage in ("rejected", "cancelled") if "preview" in reply else ("rejected",):
                        if stage == "cancelled":
                            self.assertTrue(native.command("line cancel-preview")["ok"], tag + "_MEMORY_CANCEL")
                        result = native.command("__z4_compare")
                        for field in ("ok", "worldEqual", "historyEqual", "metadataEqual", "revisionEqual", "equal"):
                            self.assertIs(result.get(field), True, tag + "_MEMORY_" + stage + "_" + field)
                        for field in ("worldBytes", "historyBytes", "undoCount", "redoCount", "worldSha256", "historySha256"):
                            self.assertEqual(pin[field], result[field], tag + "_MEMORY_RECEIPT_" + field)
                        comparisons.append({"stage": stage, **result})
                    # Positive mutation control: an observer that always says
                    # "unchanged" must fail, even if all refusal cases pass.
                    native.commit("spec z4_memory_positive 123")
                    changed = native.command("__z4_compare")
                    self.assertTrue(changed.get("ok"), changed)
                    for field in ("worldEqual", "historyEqual", "metadataEqual", "revisionEqual", "equal"):
                        self.assertIs(changed.get(field), False, tag + "_MEMORY_POSITIVE_CONTROL_" + field)
                    evidence(case, "memory", {"capture": pin, "native": reply, "comparisons": comparisons,
                        "successfulEditControl": changed, "comparison": "memcmp; hashes are supporting receipts only"})
                finally:
                    native.stop()


if __name__ == "__main__":
    unittest.main()
