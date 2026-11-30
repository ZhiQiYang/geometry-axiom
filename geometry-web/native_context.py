"""One native process, receipt namespace and load transaction per editor context."""
import os
import queue
import subprocess
import sys
import threading
import uuid


class NativeContext:
    def __init__(self, command):
        self.bridge = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.bridge_lock = threading.RLock()
        self.bridge_responses = queue.Queue()
        self.bridge_failure = None
        self.upload_temps = []
        self.prepared_upload = None
        self.upload_outcomes = {}
        self.upload_lock = threading.Lock()
        self.session = uuid.uuid4().hex
        self.api_receipts = {}
        self.api_sealed = set()
        self.editor_creations = {}
        self.editor_sequence = 0
        self.receipt_lock = threading.Lock()
        self.closed = False
        self.close_complete = False
        self.close_failure = None
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        while True:
            try:
                response = self.bridge.stdout.readline()
            except OSError:
                response = b""
            self.bridge_responses.put(response)
            if not response:
                return

    def close(self):
        # Retire once. Failures are recorded, never retried by a later request;
        # local files and pipe handles are still reclaimed best-effort.
        with self.upload_lock, self.bridge_lock:
            if self.closed:
                return self.close_complete and self.close_failure is None
            self.closed = True
            self.bridge_failure = "方案編輯已結束，請重新開啟方案。"
            paths = list(dict.fromkeys(self.upload_temps +
                         ([self.prepared_upload[1]] if self.prepared_upload else [])))
            self.upload_temps.clear()
            self.prepared_upload = None

        failures = []
        case_host = getattr(self, "case_host", None)
        if case_host is not None:
            try:
                case_host.close()
            except Exception as exc:
                failures.append(f"case host close: {type(exc).__name__}: {exc}")

        try:
            self.bridge.terminate()
        except Exception as exc:
            failures.append(f"bridge terminate: {type(exc).__name__}: {exc}")
        else:
            try:
                self.bridge.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    self.bridge.kill()
                    self.bridge.wait(timeout=2)
                except Exception as exc:
                    failures.append(f"bridge kill/wait: {type(exc).__name__}: {exc}")
            except Exception as exc:
                failures.append(f"bridge wait: {type(exc).__name__}: {exc}")

        # Local files first: nothing a pipe does below may strand them.
        for path in paths:
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
            except OSError as exc:
                failures.append(f"temporary file cleanup: {type(exc).__name__}: {exc}")

        # stdin goes first so a process that outlived terminate sees EOF. While
        # that process is still running the reader thread is blocked inside
        # stdout and holds its buffer lock; closing it here would block this
        # request forever, so the read side is left to the reader.
        try:
            running = self.bridge.poll() is None
        except Exception as exc:
            running = True
            failures.append(f"bridge poll: {type(exc).__name__}: {exc}")
        for name in ("stdin", "stdout", "stderr"):
            stream = getattr(self.bridge, name, None)
            if stream is None:
                continue
            if running and name != "stdin":
                failures.append(f"bridge {name} left open: process still running")
                continue
            try:
                stream.close()
            except Exception as exc:
                failures.append(f"bridge {name} close: {type(exc).__name__}: {exc}")

        self.close_failure = "; ".join(failures) if failures else None
        self.close_complete = True
        if self.close_failure:
            print("NativeContext close warning: " + self.close_failure,
                  file=sys.stderr, flush=True)
        return self.close_failure is None
