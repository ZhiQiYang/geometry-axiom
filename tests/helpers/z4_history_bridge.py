"""Build a bounded, source-pinned test observer around the unchanged bridge.

Uses the registry's original bridge compile flags. This is not a replacement
for the official binary: the tests run that binary as well and require fresh
source on both. No test-only command is compiled into the shipped bridge.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from tests import binaries

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tests/diagnostics/z4_history_bridge.c"


def build():
    spec = binaries.BY_NAME["bridge"]
    native_fingerprint = binaries.compute_fingerprint(spec)[0]
    identity = hashlib.sha256((native_fingerprint + SOURCE.read_bytes().hex() +
                               Path(__file__).read_bytes().hex()).encode()).hexdigest()
    directory = Path(tempfile.gettempdir()) / "geometry-z4-history" / identity
    directory.mkdir(parents=True, exist_ok=True)
    binary = directory / ("history-bridge.exe" if os.name == "nt" else "history-bridge")
    receipt = directory / "build.json"
    if binary.is_file() and receipt.is_file():
        old = json.loads(receipt.read_text(encoding="utf-8"))
        if old.get("source") == identity and old.get("sha256") == hashlib.sha256(binary.read_bytes()).hexdigest():
            return str(binary)
    if os.name == "nt":
        compiler = shutil.which("cl")
        if not compiler:
            raise AssertionError("Z4_HISTORY_COMPILER_REQUIRED: run in the existing MSVC environment")
        command = [compiler, *spec.win_flags, str(SOURCE), "/Fe:" + str(binary),
                   "/Fo:" + str(directory / "history-bridge.obj"), "/link", *spec.win_link]
    else:
        compiler = shutil.which(os.environ.get("CC", "cc"))
        if not compiler:
            raise AssertionError("Z4_HISTORY_COMPILER_REQUIRED")
        command = [compiler, *spec.posix_flags, str(SOURCE), "-lm", "-o", str(binary)]
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired as error:
        raise AssertionError("Z4_HISTORY_BUILD_TIMEOUT") from error
    if result.returncode:
        raise AssertionError("Z4_HISTORY_BUILD_FAILED\n" + result.stdout + result.stderr)
    # A source change during compilation invalidates this attempt.
    if binaries.compute_fingerprint(spec)[0] != native_fingerprint:
        raise AssertionError("Z4_HISTORY_SOURCE_CHANGED_DURING_BUILD")
    receipt.write_text(json.dumps({"source": identity, "native": native_fingerprint,
        "sha256": hashlib.sha256(binary.read_bytes()).hexdigest(), "command": command,
        "exit": result.returncode}, indent=2) + "\n", encoding="utf-8")
    return str(binary)
