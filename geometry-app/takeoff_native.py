#!/usr/bin/env python3
"""R05 S1 H adapter: isolated, bounded, read-only native acquisition.

One private bridge owns one loaded scene. No edit, activation, import, or live
application route is exposed. Original saved models are fully verified before
their original results are returned; native geometry is never reconstructed here.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "geometry-web"))
import scenario_verify as verifier
import space_modeling

MAX_LINE = verifier.MAX_INPUT_BYTES
MAX_REPLY = verifier.MAX_OUTPUT_BYTES


class ReadError(ValueError):
    def __init__(self, code, message, *, severity="INCOMPLETE", detail=None):
        super().__init__(message)
        self.code, self.severity, self.detail = code, severity, detail


def fail(code, message, **kwargs):
    raise ReadError(code, message, **kwargs)


def exact(value, required, optional=()):
    if type(value) is not dict or set(required) - set(value) or set(value) - set(required) - set(optional):
        fail("TAKEOFF_NATIVE_PROTOCOL_INVALID", "Native read request has unknown or missing fields.", severity="INVALID")


class Bridge:
    def __init__(self, path, directory):
        self.path, self.directory = path, directory
        self.receipt = verifier._source_receipt(path)
        self.errors = tempfile.TemporaryFile()
        self.process = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=self.errors, cwd=directory)
        self.answers = queue.Queue(maxsize=4)
        self.closed = False

        def read():
            try:
                while True:
                    line = self.process.stdout.readline(MAX_REPLY + 1)
                    if not line:
                        self.answers.put(None)
                        return
                    if len(line) > MAX_REPLY or not line.endswith(b"\n"):
                        self.answers.put(ReadError("CAPACITY", "Native response exceeds its declared bound.", severity="UNSUPPORTED"))
                        self.process.kill()
                        return
                    self.answers.put(line)
            except (OSError, ValueError):
                self.answers.put(None)

        self.reader = threading.Thread(target=read, daemon=True)
        self.reader.start()

    def current(self):
        try:
            current = verifier._source_receipt(self.path)
        except Exception:
            current = None
        if current != self.receipt:
            fail("TAKEOFF_NATIVE_READ_CHANGED", "Native executable or its source receipt changed.")

    def call(self, command):
        self.current()
        if self.closed or self.process.poll() is not None or "\n" in command or "\r" in command:
            fail("TAKEOFF_NATIVE_READ_FAILED", "The private native reader is unavailable.")
        try:
            self.process.stdin.write((command + "\n").encode())
            self.process.stdin.flush()
            line = self.answers.get(timeout=verifier.BRIDGE_TIMEOUT)
        except (OSError, queue.Empty):
            self.close()
            fail("TAKEOFF_NATIVE_READ_FAILED", "The private native reader did not return a bounded reply.")
        if isinstance(line, BaseException):
            raise line
        if line is None:
            fail("TAKEOFF_NATIVE_READ_FAILED", "The private native reader exited before replying.")
        try:
            result = verifier._parse_json(line)
        except Exception as error:
            fail("TAKEOFF_NATIVE_READ_INVALID", "Native response is not complete bounded JSON.",
                 detail={"nativeCode": getattr(error, "code", None)})
        if type(result) is not dict or result.get("ok") is not True:
            fail("TAKEOFF_NATIVE_READ_FAILED", "Native read refused its input.", detail=result)
        self.current()
        return result

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.process.stdin.close()
            self.process.wait(timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            self.process.kill()
            self.process.wait(timeout=3)
        self.process.stdout.close()
        self.errors.close()


class Reader:
    def __init__(self, bridge_path, base_path, directory):
        self.bridge_path, self.base_path = bridge_path, base_path
        self.directory, self.bridge = directory, None
        self.model_path, self.model_receipt = None, None
        self.initial_graph, self.initial_identity = None, None

    def scene_file(self, scene, name):
        try:
            raw = verifier._scene(scene, ("scene",))
        except Exception as error:
            capacity = getattr(error, "status", None) == "UNSUPPORTED"
            fail("CAPACITY" if capacity else "TAKEOFF_NATIVE_PROTOCOL_INVALID", "Scene is outside the native read contract.",
                 severity="UNSUPPORTED" if capacity else "INVALID", detail={"nativeCode": getattr(error, "code", None)})
        path = Path(self.directory) / name
        path.write_bytes(raw)
        return path

    def open(self, scene):
        if self.bridge is not None:
            fail("TAKEOFF_NATIVE_PROTOCOL_INVALID", "A native session may load its input only once.", severity="INVALID")
        try:
            path, _ = verifier._program(self.bridge_path)
        except Exception as error:
            fail("NATIVE_CAPABILITY", "A fresh native bridge build receipt is required.", severity="UNSUPPORTED",
                 detail={"nativeCode": getattr(error, "code", None)})
        self.bridge = Bridge(path, self.directory)
        scene_path = self.scene_file(scene, "world.scene")
        self.bridge.call("loadfile " + str(scene_path))
        self.initial_identity = self.bridge.call("identity-read")
        self.initial_graph = self.bridge.call("source-inspect")
        self.check_identity(self.initial_graph, self.initial_identity)
        return {"sourceFingerprint": self.initial_graph.get("sourceFingerprint"),
                "revision": self.initial_graph.get("revision")}

    def check_identity(self, graph, identity):
        if graph.get("identityLedger", {}).get("active") is not identity.get("active"):
            fail("TAKEOFF_MIXED_NATIVE_READ", "Source and identity reads do not describe the same native state.")
        marks = {(entry["kind"], str(entry["id"]), entry.get("fieldId", 0)): entry["mark"] for entry in identity.get("marks", [])}
        for node in graph.get("nodes", []):
            if node.get("incarnation") is not None and marks.get((node.get("kind"), str(node.get("id")), node.get("fieldId", 0))) != node["incarnation"]:
                fail("TAKEOFF_MIXED_NATIVE_READ", "Source incarnation differs from the native identity ledger.")

    def current(self):
        if self.bridge is None:
            fail("TAKEOFF_NATIVE_PROTOCOL_INVALID", "Open a native scene before reading it.", severity="INVALID")
        graph = self.bridge.call("source-inspect")
        identity = self.bridge.call("identity-read")
        self.check_identity(graph, identity)
        if graph != self.initial_graph or identity != self.initial_identity:
            fail("TAKEOFF_NATIVE_READ_CHANGED", "The loaded native state changed during acquisition.")
        return graph

    def replay(self, record):
        if self.model_path is None:
            try:
                self.model_path, _ = verifier._program(self.base_path, base=True)
                self.model_receipt = verifier._source_receipt(self.model_path, base=True)
            except Exception as error:
                fail("NATIVE_CAPABILITY", "A fresh native model build receipt is required.", severity="UNSUPPORTED",
                     detail={"nativeCode": getattr(error, "code", None)})
        try:
            inputs, saved = record["input"], record["result"]
            historical_walls = (type(inputs.get("settings")) is dict and inputs["settings"].get("wall_thickness") is not None
                                and saved.get("walls") is None and bool(saved.get("summary", {}).get("wall_diagnostics")))
            if historical_walls:
                # The historical replay first verifies EVERY original package and
                # the historical optional-wall semantics. The second check uses
                # a private validation copy solely for full record/source metadata.
                space_modeling.replay_stored(inputs, saved, base_executable=self.model_path)
                metadata = deepcopy(record)
                metadata["result"] = space_modeling.preview(inputs, base_executable=self.model_path)
                verifier._model(metadata, self.model_path, 0)
            else:
                # This existing verifier validates originals and compares exact
                # semantics while retaining valid old axiom pins/generator/text.
                verifier._model(record, self.model_path, 0)
            if verifier._source_receipt(self.model_path, base=True) != self.model_receipt:
                fail("TAKEOFF_NATIVE_READ_CHANGED", "Native model source receipt changed during replay.")
        except ReadError:
            raise
        except Exception as error:
            fail("TAKEOFF_MODEL_REPLAY_MISMATCH", "Saved model failed complete native verification.",
                 detail={"nativeCode": getattr(error, "code", None), "message": str(error)})
        return deepcopy(saved)

    def dispatch(self, request):
        op = request.get("op")
        fields = {"open": ("scene",), "source": (), "references": (), "snapshot": ("scene",),
                  "replay": ("record",), "close": ()}
        if op not in fields:
            fail("TAKEOFF_NATIVE_PROTOCOL_INVALID", "Only read operations are available.", severity="INVALID")
        exact(request, ("id", "op", *fields[op]))
        if type(request["id"]) is not int or not 0 <= request["id"] <= 0xFFFFFFFF:
            fail("TAKEOFF_NATIVE_PROTOCOL_INVALID", "Request identity must be uint32.", severity="INVALID")
        if op == "open":
            return self.open(request["scene"])
        if op == "close":
            return {"closed": True}
        graph = self.current()
        if op == "source":
            return graph
        if op == "references":
            references = self.bridge.call("references")
            if references.get("sourceFingerprint") != graph.get("sourceFingerprint"):
                fail("TAKEOFF_MIXED_NATIVE_READ", "References and source graph do not share a native fingerprint.")
            self.current()
            return references
        if op == "snapshot":
            path = self.scene_file(request["scene"], "snapshot.scene")
            result = self.bridge.call("source-inspect-file " + str(path))
        else:
            result = self.replay(request["record"])
        self.current()
        return result

    def close(self):
        if self.bridge is not None:
            self.bridge.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bridge")
    parser.add_argument("--base")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="geometry-takeoff-") as directory:
        reader = Reader(args.bridge, args.base, directory)
        try:
            while True:
                raw = sys.stdin.buffer.readline(MAX_LINE + 1)
                if not raw:
                    break
                request = None
                try:
                    if len(raw) > MAX_LINE or not raw.endswith(b"\n"):
                        fail("CAPACITY", "Native request exceeds its declared bound.", severity="UNSUPPORTED")
                    try:
                        request = verifier._parse_json(raw)
                    except Exception as error:
                        capacity = getattr(error, "status", None) == "UNSUPPORTED"
                        fail("CAPACITY" if capacity else "TAKEOFF_NATIVE_PROTOCOL_INVALID", "Read request is not bounded plain JSON.",
                             severity="UNSUPPORTED" if capacity else "INVALID", detail={"nativeCode": getattr(error, "code", None)})
                    result = reader.dispatch(request)
                    answer = {"id": request["id"], "ok": True, "result": result}
                except Exception as error:
                    answer = {"id": request.get("id") if type(request) is dict else None, "ok": False,
                              "error": {"code": getattr(error, "code", "TAKEOFF_NATIVE_READ_FAILED"),
                                        "severity": getattr(error, "severity", "INCOMPLETE"), "message": str(error),
                                        "detail": getattr(error, "detail", None)}}
                wire = json.dumps(answer, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode() + b"\n"
                if len(wire) > MAX_REPLY:
                    fail("CAPACITY", "Native result exceeds its declared bound.", severity="UNSUPPORTED")
                sys.stdout.buffer.write(wire)
                sys.stdout.buffer.flush()
                if type(request) is dict and request.get("op") == "close" or len(raw) > MAX_LINE:
                    break
        finally:
            reader.close()


if __name__ == "__main__":
    main()
