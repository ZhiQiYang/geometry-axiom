"""Build/verify the Y7 test observer against the compiler's real include set.

The observer is not a registry bridge and cannot impersonate one. Its sidecar
binds its own entry point, compiler, flags, every non-system include and actual
executable bytes. A supplied stale binary is an infrastructure error, not a
skip or a passing property. Only the temporary observer cache is written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ENTRY = "tests/y7_transaction_bridge.c"
FLAGS = ("-std=c11", "-O1")
SCHEMA = "y7-observer-build/1"
ENVIRONMENT = "GEOMETRY_Y7_OBSERVER"
SUFFIX = ".y7-observer.json"


class ObserverInfrastructureError(RuntimeError):
    pass


def _run(argv, *, cwd=ROOT, timeout=90):
    try:
        result = subprocess.run(argv, cwd=cwd, text=True, encoding="utf-8",
                                capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ObserverInfrastructureError(f"Y7_OBSERVER_TOOL: {argv}: {error}") from error
    if result.returncode:
        raise ObserverInfrastructureError(
            f"Y7_OBSERVER_TOOL_EXIT {result.returncode}: {argv}\n{result.stdout}\n{result.stderr}")
    return result


def source_identity():
    compiler = shutil.which(os.environ.get("CC", "cc"))
    if compiler is None:
        raise ObserverInfrastructureError("Y7_OBSERVER_COMPILER: C11 compiler unavailable")
    compiler = str(Path(compiler).resolve())
    version = _run([compiler, "--version"], timeout=10).stdout
    dependencies = _run([compiler, *FLAGS, "-MM", ENTRY], timeout=30)
    # -MM omits platform headers and follows actual #if branches. No guessed
    # include search, ignored missing headers, or inactive includes are used.
    target, separator, remainder = dependencies.stdout.partition(":")
    if not separator or not target.strip():
        raise ObserverInfrastructureError("Y7_OBSERVER_DEPENDENCIES: missing make target")
    names = shlex.split(remainder.replace("\\\n", " "))
    sources = []
    for name in sorted(set(names)):
        path = (ROOT / name).resolve()
        try:
            relative = path.relative_to(ROOT).as_posix()
        except ValueError as error:
            raise ObserverInfrastructureError(f"Y7_OBSERVER_EXTERNAL_SOURCE: {name}") from error
        raw = path.read_bytes()
        sources.append({"path": relative, "bytes": len(raw),
                        "sha256": hashlib.sha256(raw).hexdigest()})
    sources.sort(key=lambda row: row["path"])
    if ENTRY not in {row["path"] for row in sources}:
        raise ObserverInfrastructureError("Y7_OBSERVER_DEPENDENCIES: entry point missing")
    payload = {"schema": SCHEMA, "compiler": compiler, "compiler_version": version,
               "flags": list(FLAGS), "entry": ENTRY, "sources": sources}
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()
    return payload, fingerprint


def verify_observer(path, identity=None):
    path = Path(path).resolve()
    payload, fingerprint = identity or source_identity()
    sidecar = path.with_name(path.name + SUFFIX)
    try:
        receipt = json.loads(sidecar.read_text(encoding="utf-8"))
        binary = path.read_bytes()
    except (OSError, ValueError) as error:
        raise ObserverInfrastructureError(f"Y7_OBSERVER_RECEIPT: {path}: {error}") from error
    if (receipt.get("schema") != SCHEMA or receipt.get("fingerprint") != fingerprint
            or receipt.get("inputs") != payload or receipt.get("build", {}).get("exit") != 0
            or receipt.get("binary_bytes") != len(binary)
            or receipt.get("binary_sha256") != hashlib.sha256(binary).hexdigest()):
        raise ObserverInfrastructureError(f"Y7_OBSERVER_STALE: {path}")
    return str(path)


def build_observer(output=None):
    identity = source_identity()
    payload, fingerprint = identity
    if output is None:
        output = Path(tempfile.gettempdir()) / "geometry-y7-observers" / fingerprint / "observer"
        if os.name == "nt":
            output = output.with_suffix(".exe")
    path = Path(output).resolve()
    if path.exists():
        try:
            return verify_observer(path, identity)
        except ObserverInfrastructureError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    argv = [payload["compiler"], *FLAGS, ENTRY, "-lm", "-o", str(path)]
    result = _run(argv)
    after = source_identity()
    if after != identity:
        raise ObserverInfrastructureError("Y7_OBSERVER_SOURCE_CHANGED_DURING_BUILD")
    binary = path.read_bytes()
    receipt = {"schema": SCHEMA, "fingerprint": fingerprint, "inputs": payload,
               "binary_bytes": len(binary), "binary_sha256": hashlib.sha256(binary).hexdigest(),
               "build": {"argv": argv, "cwd": str(ROOT), "exit": result.returncode,
                         "stdout": result.stdout, "stderr": result.stderr}}
    path.with_name(path.name + SUFFIX).write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return verify_observer(path, identity)


def find_observer():
    explicit = os.environ.get(ENVIRONMENT)
    return verify_observer(explicit) if explicit else build_observer()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and not args.build:
        parser.error("--output requires --build")
    print(build_observer(args.output) if args.build else find_observer())
