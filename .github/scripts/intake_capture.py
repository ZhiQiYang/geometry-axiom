"""Bounded pipe capture shared by the fixed driver and its supervisor."""
import os
import selectors
import subprocess
import time

MAX_OUTPUT = 32 * 1024 * 1024


def collect_output(process: subprocess.Popen, timeout: int) -> tuple[bytes, bytes]:
    """捕捉完整原始輸出，超量／逾時立刻拒絕；不先無界讀入記憶體。"""
    deadline = time.monotonic() + timeout
    streams = {"stdout": bytearray(), "stderr": bytearray()}
    with selectors.DefaultSelector() as selector:
        for name in streams:
            pipe = getattr(process, name)
            os.set_blocking(pipe.fileno(), False)
            selector.register(pipe, selectors.EVENT_READ, name)
        total = 0
        while selector.get_map() or process.poll() is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(process.args, timeout, output=bytes(streams["stdout"]),
                                                stderr=bytes(streams["stderr"]))
            for key, _ in selector.select(min(remaining, 0.1)):
                chunk = os.read(key.fileobj.fileno(), 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                total += len(chunk)
                if total > MAX_OUTPUT:
                    raise ValueError("ISOLATION_OUTPUT_TOO_LARGE")
                streams[key.data].extend(chunk)
    return bytes(streams["stdout"]), bytes(streams["stderr"])
