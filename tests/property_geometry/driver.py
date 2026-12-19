"""A bounded JSON-line client for the actual native bridge, with replay receipts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time


class InfrastructureError(RuntimeError):
    """A crash, deadline, transport or setup error is not a killed predicate."""


class CheckFailure(AssertionError):
    def __init__(self, code, detail):
        self.code, self.detail = code, detail
        super().__init__(f"{code}: {detail}")


def require(condition, code, detail):
    if not condition:
        raise CheckFailure(code, detail)


class Bridge:
    def __init__(self, executable, directory, *, seconds=20, command_seconds=3):
        self.directory = Path(directory)
        self.deadline = time.monotonic() + seconds
        self.command_seconds = command_seconds
        self.receipts = []
        self.stderr = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            [str(executable)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self.stderr, cwd=directory, text=True, encoding="utf-8")
        self.lines = queue.Queue()
        self.reader = threading.Thread(target=self._pump, daemon=True)
        self.reader.start()
        self._closed = False

    def _pump(self):
        try:
            for line in self.process.stdout:
                self.lines.put(line)
        except (OSError, UnicodeError) as error:
            self.lines.put(error)
        finally:
            self.lines.put(None)

    def command(self, command):
        remaining = min(self.command_seconds, self.deadline - time.monotonic())
        if remaining <= 0:
            raise InfrastructureError("Z5_CASE_DEADLINE")
        if "\n" in command or "\r" in command:
            raise ValueError("a bridge command must be one line")
        receipt = {"command": command}
        self.receipts.append(receipt)
        try:
            self.process.stdin.write(command + "\n")
            self.process.stdin.flush()
            line = self.lines.get(timeout=remaining)
        except (OSError, queue.Empty) as error:
            raise InfrastructureError(f"Z5_BRIDGE_TIMEOUT_OR_PIPE {command}: {error}") from error
        if line is None or isinstance(line, BaseException):
            self.stderr.seek(0)
            raise InfrastructureError(
                f"Z5_BRIDGE_CLOSED exit={self.process.poll()} command={command}: "
                + self.stderr.read().decode("utf-8", errors="replace"))
        try:
            result = json.loads(line)
        except ValueError as error:
            raise InfrastructureError(f"Z5_BRIDGE_NON_JSON {command}: {line[:400]}") from error
        if not isinstance(result, dict):
            raise InfrastructureError(f"Z5_BRIDGE_NON_OBJECT {command}")
        receipt["reply"] = result
        return result

    def packet(self, name, value):
        path = self.directory / "packet.json"
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        reply = self.command(f"{name} {path}")
        self.receipts[-1]["request"] = value
        return reply

    def snapshot(self):
        result = {key: self.command(command) for key, command in (
            ("dump", "dump"), ("bare", "dump-deidentified"),
            ("references", "references"), ("objects", "objects"),
            ("identity", "identity-read"), ("panel", "panel-fill-read"))}
        for key, value in result.items():
            require(value.get("ok") is True, "Z5_OBSERVATION", {"part": key, "reply": value})
        # This hash is independently calculated from bytes, not trusted from a reply.
        result["bytes_sha256"] = hashlib.sha256(result["dump"]["text"].encode("utf-8")).hexdigest()
        return result

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            try:
                self.process.stdin.close()
            except OSError:
                pass
            try:
                code = self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
                raise InfrastructureError("Z5_BRIDGE_HUNG_AT_EOF")
            if code != 0:
                raise InfrastructureError(f"Z5_BRIDGE_EXIT {code}")
        finally:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait(timeout=2)
            self.reader.join(timeout=1)
            self.process.stdout.close()
            self.stderr.close()

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        try:
            self.close()
        except InfrastructureError as closing_error:
            # A semantic assertion followed by a crash is not a clean killed
            # mutation. Preserve the assertion as cause, and classify the run
            # by the observed abnormal child termination.
            raise closing_error from error
        return False


def signature(error):
    """Shrink only the same semantic failure, never an unrelated setup/crash."""
    if isinstance(error, CheckFailure):
        return error.code
    if hasattr(error, "clause"):
        return "Z5_" + error.clause
    if hasattr(error, "code") and isinstance(error, AssertionError):
        return str(error.code)
    return None
