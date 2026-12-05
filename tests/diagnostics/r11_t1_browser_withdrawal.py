#!/usr/bin/env python3
"""Rerunnable R11 T1 browser withdrawals for P1163 (P485-3 item 3).

Replaces the worker's temporary /tmp/t51/browser-check.py. Uses the literal
withdrawals already recorded in r11_t1_withdrawal.json. For each named case:
baseline, withdrawn and restored phases each run on a fresh service started
from an isolated `git checkout-index` snapshot of HEAD, then the unchanged
command `GEOMETRY_CANVAS_MODULE_ONLY=1 GEOMETRY_CANVAS_MODULE=P1163 node
geometry-web/cdp_test.js`. A kill needs exit 1, completed=false, exactly one
failed assertion and a FATAL naming the expected assertion. Setup errors,
timeouts and unrelated failures are never counted. Baseline/restored need
exit 0, completed=true, 0 failed and the given pass count. Diagnostic only:
not the formal browser mutation ledger. Run Chromium as a non-root user.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
_PROCESS_SPEC = importlib.util.spec_from_file_location("r11_owned_processes", ROOT / "geometry-web/browser_mutation_check.py")
_PROCESSES = importlib.util.module_from_spec(_PROCESS_SPEC)
_PROCESS_SPEC.loader.exec_module(_PROCESSES)
DEFINITIONS = Path(__file__).with_name("r11_t1_withdrawal.json")
EXPECTED = {
    "M_T476_FACE_KEY_ENTRY": "T476_FACE_KEYBOARD_SELECTION_1400",
    "M_T476_FACE_INVENTED_ANCHOR": "T476_FACE_UNOWNED_CONTEXTMENU_0_0_1400",
    "M_T476_SPACE_FRESH_POSITION": "T476_SPACE_PASTE_EXPLICIT_POSITION_1400",
    "M_T476_SPACE_COPY_WRITES": "T476_SPACE_COPY_READONLY_1400",
    "M_T476_FACE_UNOWNED_CONTEXTMENU": "T476_FACE_UNOWNED_CONTEXTMENU_0_111_1400",
    "M_T476_SPACE_UNOWNED_CONTEXTMENU": "T476_SPACE_UNOWNED_CONTEXTMENU_0_111_1400",
    "M_T476_FACE_REAL_POINTER_RETAINED": "T476_FACE_OWNED_POINTER_UNCHANGED_1400",
    "M_T476_SPACE_REAL_POINTER_RETAINED": "T476_SPACE_OWNED_POINTER_UNCHANGED_1400",
}
PHASE_TIMEOUT = 900


def sha(data):
    return hashlib.sha256(data).hexdigest()


def start_service(root, port, binary_dir, log):
    env = {**os.environ, "GEOMETRY_FEEDBACK_DIR": str(Path(tempfile.gettempdir()) / "r11-t1-browser-feedback")}
    # Return the handle before probing: the caller's finally already owns it
    # if readiness fails, the probe raises, or the run is interrupted.
    return subprocess.Popen(["python3", "-u", "geometry-web/start_local.py", "--port", str(port), "--binary-dir", str(binary_dir)],
                            cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)


def wait_service(root, port, proc):
    for _ in range(180):
        if proc.poll() is not None:
            raise RuntimeError(f"R11_BROWSER_WITHDRAWAL_SERVICE_EXITED: {proc.returncode}: not a kill")
        probe = subprocess.run(["python3", "geometry-web/runtime_version.py", "--probe", str(port)], cwd=root,
                               capture_output=True, text=True)
        if probe.returncode == 0 and '"fresh": true' in probe.stdout:
            return probe.stdout.strip()
        time.sleep(1)
    raise RuntimeError("R11_BROWSER_WITHDRAWAL_SERVICE_NOT_FRESH: not a kill")


def stop_service(proc):
    # Reuse the existing PID/start-time/PGID owner check and bounded TERM/KILL
    # escalation. A dead leader does not imply its children have exited.
    return _PROCESSES.stop(proc)


def run_phase(root, label, out, port, cdp_port, binary_dir):
    _PROCESSES.require_process_namespace()
    proc = None
    with open(out / f"{label}.service.log", "wb") as log:
        try:
            proc = start_service(root, port, binary_dir, log)
            _PROCESSES.remember_owner(proc)
            runtime = wait_service(root, port, proc)
            env = {**os.environ, "GEOMETRY_CANVAS_MODULE_ONLY": "1", "GEOMETRY_CANVAS_MODULE": "P1163",
                   "GEOMETRY_TEST_URL": f"http://127.0.0.1:{port}/", "GEOMETRY_CDP_PORT": str(cdp_port),
                   "GEOMETRY_FEEDBACK_DIR": str(Path(tempfile.gettempdir()) / "r11-t1-browser-feedback")}
            command = ["node", "geometry-web/cdp_test.js"]
            started = time.monotonic()
            try:
                result = subprocess.run(command, cwd=root, env=env, capture_output=True, timeout=PHASE_TIMEOUT)
                code = result.returncode
                stdout, stderr = result.stdout, result.stderr
            except subprocess.TimeoutExpired as error:
                code, stdout, stderr = "timeout", error.stdout or b"", error.stderr or b""
        finally:
            cleanup = stop_service(proc)
    (out / f"{label}.stdout").write_bytes(stdout)
    (out / f"{label}.stderr").write_bytes(stderr)
    text = stdout.decode("utf-8", errors="replace")
    lines = [line for line in text.splitlines() if line.startswith("CDP_RESULT ")]
    summary = json.loads(lines[-1][len("CDP_RESULT "):]) if lines else {}
    fatal = re.findall(r"^FATAL: (.*)$", text, re.M)
    return {"label": label, "command": command, "exit": code, "seconds": round(time.monotonic() - started, 3),
            "runtime": runtime, "completed": summary.get("completed"), "passed": summary.get("passedAssertions"),
            "failed": summary.get("failedAssertions"), "fatal": fatal[:1], "cleanup": cleanup,
            "stdoutSha256": sha(stdout), "stderrSha256": sha(stderr)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18851)
    parser.add_argument("--cdp-port", type=int, default=9451)
    parser.add_argument("--passes", type=int, required=True, help="exact P1163 count from this source tree's accepted browser measurement")
    parser.add_argument("names", nargs="*", default=list(EXPECTED))
    args = parser.parse_args()
    if os.geteuid() == 0:
        raise SystemExit("Run Chromium as a non-root user")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    definitions = {row["name"]: row for row in json.loads(DEFINITIONS.read_text(encoding="utf-8"))}
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True)
    report = {"schema": "r11-t1-browser-withdrawal/1", "acceptance": False, "head": head,
              "worktreeClean": not dirty.strip(), "rows": []}
    with tempfile.TemporaryDirectory(prefix="r11-t1-browser-") as tmp:
        snapshot, binary_dir = Path(tmp) / "snapshot", Path(tmp) / "native"
        subprocess.run(["git", "checkout-index", "--all", f"--prefix={snapshot}/"], cwd=ROOT, check=True)
        for name in args.names:
            row = definitions[name]
            target = snapshot / row["path"]
            original = target.read_bytes()
            before, after = row["before"].encode(), row["after"].encode()
            entry = {"name": name, "assertion": EXPECTED[name], "path": row["path"],
                     "anchorCount": original.count(before), "beforeSha256": sha(original)}
            if entry["anchorCount"] != 1:
                entry["status"] = "invalid-anchor"
                report["rows"].append(entry)
                continue
            baseline = run_phase(snapshot, name + ".baseline", out, args.port, args.cdp_port, binary_dir)
            try:
                target.write_bytes(original.replace(before, after, 1))
                entry["mutantSha256"] = sha(target.read_bytes())
                mutant = run_phase(snapshot, name + ".withdrawn", out, args.port, args.cdp_port, binary_dir)
            finally:
                target.write_bytes(original)
            restored = run_phase(snapshot, name + ".restored", out, args.port, args.cdp_port, binary_dir)
            green = lambda p: p["exit"] == 0 and p["completed"] is True and p["failed"] == 0 and p["passed"] == args.passes
            killed = (mutant["exit"] == 1 and mutant["completed"] is False and mutant["failed"] == 1 and
                      any(f.startswith(f"P1163 assertion failed: {EXPECTED[name]}") for f in mutant["fatal"]))
            entry.update({"phases": [baseline, mutant, restored], "exitSequence": [baseline["exit"], mutant["exit"], restored["exit"]],
                          "restoredBytesEqual": target.read_bytes() == original,
                          "status": "killed" if green(baseline) and killed and green(restored) else "unverified"})
            report["rows"].append(entry)
            print(json.dumps({k: entry[k] for k in ("name", "assertion", "exitSequence", "status")}, ensure_ascii=False), flush=True)
    report["ok"] = report["worktreeClean"] and len(report["rows"]) == len(args.names) and all(r.get("status") == "killed" for r in report["rows"])
    (out / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("R11_T1_BROWSER_WITHDRAWAL " + json.dumps({"ok": report["ok"], "head": head}), flush=True)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
