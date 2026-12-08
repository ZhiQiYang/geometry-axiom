#!/usr/bin/env python3
"""Four A1 key-comparison controls, with independent 0/1/0 transcripts.

Usage: python -B tests/diagnostics/r381_equiv/negative_controls.py --out NEW_DIR
Only private NativeBuild copies are changed. An existing output directory is
refused. NativeBuild retains its 300-second compile/link timeout; each client
retains 30 seconds. Compilation errors, crashes and timeouts are failures of
this diagnostic, never evidence that a semantic mutation was detected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests.test_geo261_native_kernel import NativeBuild

FOUR_FIVE = "        return x==y&&(size==4||((const unsigned char*)a)[4]==((const unsigned char*)b)[4]);"
SEVENTEEN = "        return x0==y0&&x1==y1&&((const unsigned char*)a)[16]==((const unsigned char*)b)[16];"
CONTROLS = (
    ("four-middle-byte", FOUR_FIVE,
     "        return (size==4?((const unsigned char*)a)[0]==((const unsigned char*)b)[0]&&"
     "((const unsigned char*)a)[2]==((const unsigned char*)b)[2]&&"
     "((const unsigned char*)a)[3]==((const unsigned char*)b)[3]:x==y)&&"
     "(size==4||((const unsigned char*)a)[4]==((const unsigned char*)b)[4]);", 4, 1),
    ("five-tail-byte", FOUR_FIVE, "        return x==y;", 5, 4),
    ("seventeen-second-word", SEVENTEEN,
     "        return x0==y0&&((const unsigned char*)a)[16]==((const unsigned char*)b)[16];", 17, 8),
    ("seventeen-tail-byte", SEVENTEEN, "        return x0==y0&&x1==y1;", 17, 16),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def raw(value):
    if value is None:
        return b""
    return value.encode("utf-8") if isinstance(value, str) else value


def save_build_logs(build, destination, first=0, error=None):
    """Keep NativeBuild's exact text capture and any timed-out command output."""
    logs = list(getattr(build, "logs", [])[first:])
    if isinstance(error, subprocess.TimeoutExpired):
        logs.append({"command": error.cmd, "exit": None, "timed_out": True,
                     "timeout_seconds": error.timeout,
                     "stdout": raw(error.stdout).decode("utf-8", "replace"),
                     "stderr": raw(error.stderr).decode("utf-8", "replace")})
    write_json(destination / "build-log.json", logs)
    for index, log in enumerate(logs):
        (destination / ("build-%02d.stdout.txt" % index)).write_bytes(raw(log["stdout"]))
        (destination / ("build-%02d.stderr.txt" % index)).write_bytes(raw(log["stderr"]))
    if isinstance(error, subprocess.TimeoutExpired):
        (destination / "build-timeout.stdout.bin").write_bytes(raw(error.stdout))
        (destination / "build-timeout.stderr.bin").write_bytes(raw(error.stderr))


def run_phase(build, output, control, phase, source, client_bytes, expected_length, expected_position):
    evidence = output / control / phase
    evidence.mkdir(parents=True, exist_ok=False)
    work = build.work / ("r381-negative-source-" + control + "-" + phase)
    work.mkdir(exist_ok=False)
    source_bytes = source.encode("utf-8")
    (work / "source.c").write_bytes(source_bytes)
    client = work / "client.c"
    client.write_bytes(client_bytes)
    (evidence / "source.c").write_bytes(source_bytes)
    (evidence / "client.c").write_bytes(client_bytes)
    receipt = {"control": control, "phase": phase,
               "source_sha256": sha(source_bytes), "client_sha256": sha(client_bytes),
               "compile_timeout_seconds": 300, "process_timeout_seconds": 30,
               "expected_exit": 1 if phase == "mutant" else 0, "passed": False}
    write_json(evidence / "receipt.json", receipt)
    first, build_error = len(build.logs), None
    try:
        name = "r381-negative-" + control + "-" + phase
        executable = build.link(name, [build.compile(client, name)])
    except BaseException as error:
        build_error = error
        receipt["failure"] = "compile-or-link-error"
        receipt["error"] = str(error)
        write_json(evidence / "receipt.json", receipt)
        raise
    finally:
        save_build_logs(build, evidence, first, build_error)
    receipt["binary_sha256"] = sha(executable.read_bytes())
    shutil.copy2(executable, evidence / ("client" + build.suffix))
    command = [str(executable), "keys"]
    receipt["command"] = command
    try:
        result = subprocess.run(command, capture_output=True, timeout=30, cwd=build.work)
    except subprocess.TimeoutExpired as error:
        (evidence / "stdout.bin").write_bytes(raw(error.stdout))
        (evidence / "stderr.bin").write_bytes(raw(error.stderr))
        receipt.update(exit=None, timed_out=True, failure="process-timeout")
        write_json(evidence / "receipt.json", receipt)
        raise AssertionError("Client timeout is not a semantic kill: " + control + "/" + phase) from error
    (evidence / "stdout.bin").write_bytes(result.stdout)
    (evidence / "stderr.bin").write_bytes(result.stderr)
    receipt.update(exit=result.returncode, stdout_bytes=len(result.stdout), stderr_bytes=len(result.stderr),
                   stdout_sha256=sha(result.stdout), stderr_sha256=sha(result.stderr))
    if phase == "mutant":
        marker = (rb"ASSERT:R381_KEY_EXACT_BYTES length=" + str(expected_length).encode() +
                  rb" offset=0 position=" + str(expected_position).encode() + rb" case=one-byte\n")
        passed = result.returncode == 1 and re.fullmatch(marker, result.stderr) is not None
        receipt["expected_marker"] = marker.decode().rstrip()
    else:
        passed = (result.returncode == 0 and result.stderr == b"" and
                  len(result.stdout) > 100 and result.stdout.endswith(b"PASS keys\n"))
    receipt["passed"] = passed
    if not passed:
        receipt["failure"] = "unexpected-exit-or-assertion"
    write_json(evidence / "receipt.json", receipt)
    if not passed:
        raise AssertionError("No valid semantic verdict for " + control + "/" + phase +
                             ": exit=" + str(result.returncode))
    return receipt, result.stdout, result.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New evidence directory; must not exist")
    args = parser.parse_args()
    output = args.out.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    summary = {"schema": "r381-key-exact-negative-controls/1", "passed": False, "controls": []}
    try:
        source_bytes = (ROOT / "geometry-core/kernel/source.c").read_bytes()
        source = source_bytes.decode("utf-8")
        client_bytes = (ROOT / "tests/geo381_key_exact_harness.c").read_bytes()
        summary.update(root=str(ROOT), source_sha256=sha(source_bytes), client_sha256=sha(client_bytes))
        # Keep the partially constructed object if compiler discovery or setup
        # fails, so its available build logs survive NativeBuild's cleanup.
        setup = output / "setup"
        setup.mkdir()
        build = NativeBuild.__new__(NativeBuild)
        setup_error = None
        try:
            NativeBuild.__init__(build, kernel_only=True)
        except BaseException as error:
            setup_error = error
            raise
        finally:
            save_build_logs(build, setup, error=setup_error)
        write_json(setup / "kernel-inputs.json", [
            {"path": path.relative_to(build.kernel).as_posix(), "sha256": sha(path.read_bytes())}
            for path in sorted(build.kernel.rglob("*")) if path.is_file()
        ])
        for name, before, after, length, position in CONTROLS:
            if source.count(before) != 1 or before == after:
                raise AssertionError("Mutation must target one actual short-path statement: " + name)
            mutated = source.replace(before, after)
            if mutated.count(after) != 1 or mutated.replace(after, before) != source:
                raise AssertionError("Mutation must restore the complete original source exactly: " + name)
            restored = mutated.replace(after, before)
            entry = {"name": name, "before": before, "after": after, "phases": []}
            summary["controls"].append(entry)
            baseline_bytes = None
            for phase, contents in (("baseline", source), ("mutant", mutated), ("restored", restored)):
                receipt, stdout, stderr = run_phase(build, output, name, phase, contents,
                                                    client_bytes, length, position)
                entry["phases"].append(receipt)
                if phase == "baseline":
                    baseline_bytes = (stdout, stderr)
                elif phase == "restored" and (stdout, stderr) != baseline_bytes:
                    raise AssertionError("Restored client transcript differs from baseline: " + name)
                write_json(output / "summary.json", summary)
            entry["passed"] = True
            print(name + " baseline=0 mutant=1 restored=0 marker=R381_KEY_EXACT_BYTES", flush=True)
        summary["passed"] = True
        write_json(output / "summary.json", summary)
        print("PASS all four controls; evidence=" + str(output), flush=True)
        return 0
    except BaseException as error:
        summary["error_type"] = type(error).__name__
        summary["error"] = str(error)
        write_json(output / "summary.json", summary)
        (output / "failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
        print("FAILED diagnostic; no unverified kill accepted: " + str(error), file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
