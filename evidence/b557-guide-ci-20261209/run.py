#!/usr/bin/env python3
"""Run #557's unchanged two-card harness; reject unrelated failures as proof."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = "evidence/b557-guide-corrections-20261208/recheck.cjs"
LIB = "evidence/l4-cloud-20261122r03a/scripts/lib.js"
INPUTS = {card: f"evidence/l5-guide-check-20261128/inputs/{card}.gcanvas"
          for card in ("01", "05")}
CASES = [(card, width, original) for original in (True, False)
         for card in ("01", "05") for width in (1400, 390)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def validate(record, returncode, stderr, card, width, original, identity):
    """Expected red must fail at the old instruction, after real App setup."""
    mode = "original" if original else "corrected"
    require(record.get("schema") == "b557-guide-recheck/1", "result schema")
    require((record.get("card"), record.get("viewport"), record.get("guide")) ==
            (card, {"width": width, "height": 844 if width == 390 else 900}, mode),
            "case identity")
    require(record.get("head") == identity["execution_sha"], "execution SHA")
    require(record.get("input") == INPUTS[card] and
            record.get("inputSha256") == identity["inputs"][card], "original input")
    require(record.get("runtimeProbeExit") == 0, "official runtime probe")
    runtime = record.get("runtime", {})
    require(runtime.get("fresh") is True and runtime.get("root") == identity["root"]
            and runtime.get("version") == identity["runtime_version"], "same fresh runtime")
    require(record.get("stage") == "card" and bool(record.get("browser")), "real App stage")
    require("PAGEERR" not in stderr, "unexpected page error")
    require(record.get("exitCode") == returncode, "actual process exit")
    if original:
        require(returncode == 1 and record.get("status") == "failed" and
                record.get("completed") is False, "expected original guide failure")
        error = record.get("error", "")
        if card == "01":
            require(record.get("step") == "5 原導覽：返回面設定 → 三視圖" and
                    all(s in error for s in ("TimeoutError", "5500ms", "#btnObj")),
                    "B557-01 must fail at the missing return-to-canvas step")
        else:
            require("AssertionError" in error and "B557-02：" in error,
                    "B557-02 must fail at the nonexistent finish-surface table")
    else:
        require(returncode == 0 and record.get("status") == "passed" and
                record.get("completed") is True and not record.get("error"),
                "corrected guide must reach its final step")


class ClassifierTests(unittest.TestCase):
    def fixture(self, card="01", original=True):
        identity = {"execution_sha": "a" * 40, "inputs": {"01": "b" * 64, "05": "c" * 64},
                    "root": "/synthetic-test-only", "runtime_version": "d" * 64}
        record = {"schema": "b557-guide-recheck/1", "card": card,
                  "viewport": {"width": 390, "height": 844},
                  "guide": "original" if original else "corrected",
                  "head": identity["execution_sha"], "input": INPUTS[card],
                  "inputSha256": identity["inputs"][card], "runtimeProbeExit": 0,
                  "runtime": {"fresh": True, "root": identity["root"],
                              "version": identity["runtime_version"]},
                  "stage": "card", "browser": "synthetic-test-only",
                  "exitCode": 1 if original else 0,
                  "status": "failed" if original else "passed", "completed": not original}
        if original:
            record.update(step="5 原導覽：返回面設定 → 三視圖",
                          error="TimeoutError: locator.click: Timeout 5500ms; #btnObj"
                          if card == "01" else "AssertionError: B557-02：missing table")
        return record, identity

    def check(self, record, identity, *, card="01", original=True, stderr="", code=None):
        validate(record, record["exitCode"] if code is None else code, stderr,
                 card, 390, original, identity)

    def test_accepts_only_the_two_named_old_failures_and_corrected_success(self):
        for card in ("01", "05"):
            for original in (True, False):
                record, identity = self.fixture(card, original)
                self.check(record, identity, card=card, original=original)

    def test_rejects_environment_failure_and_wrong_old_failure(self):
        for change in ({"stage": "browser", "exitCode": 2, "status": "not_completed"},
                       {"error": "TimeoutError: unrelated selector"},
                       {"step": "前置"}, {"runtimeProbeExit": 1}):
            record, identity = self.fixture()
            record.update(change)
            with self.assertRaises(ValueError):
                self.check(record, identity)

    def test_rejects_wrong_second_card_assertion(self):
        record, identity = self.fixture("05")
        record["error"] = "AssertionError: unrelated assertion"
        with self.assertRaises(ValueError):
            self.check(record, identity, card="05")

    def test_rejects_drifted_identity_or_runtime(self):
        for field in ("head", "input", "inputSha256", "viewport", "guide", "browser"):
            record, identity = self.fixture()
            record[field] = None
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(record, identity)
        for field in ("fresh", "root", "version"):
            record, identity = self.fixture()
            record["runtime"][field] = None
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(record, identity)

    def test_rejects_hidden_page_error_and_wrong_process_exit(self):
        record, identity = self.fixture()
        with self.assertRaises(ValueError):
            self.check(record, identity, stderr="PAGEERR ReferenceError")
        with self.assertRaises(ValueError):
            self.check(record, identity, code=2)

    def test_rejects_corrected_failure_and_incomplete_run(self):
        for change in ({"status": "failed"}, {"completed": False},
                       {"error": "unexpected"}, {"exitCode": 1}):
            record, identity = self.fixture(original=False)
            record.update(change)
            with self.assertRaises(ValueError):
                self.check(record, identity, original=False)


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def stop_owned(process):
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def main():
    out = Path(os.environ["B557_OUT"]).resolve()
    require(out != ROOT and ROOT not in out.parents, "output must be outside repository")
    envdir = out / "environment"
    envdir.mkdir(parents=True, exist_ok=True)
    summary = {"schema": "b557-guide-ci/1", "passed": False, "cases": [],
               "run_id": os.environ["GITHUB_RUN_ID"],
               "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
               "pr_head_sha": os.environ["PR_HEAD_SHA"],
               "base_sha": os.environ["PR_BASE_SHA"],
               "execution_sha": os.environ["EXPECTED_EXECUTION_SHA"],
               "newL4": False, "l5": False}
    sources = [HARNESS, LIB, *INPUTS.values(), "docs/L5-acceptance.md", str(Path(__file__).relative_to(ROOT))]
    before = {name: digest(ROOT / name) for name in sources}
    save_json(out / "sources.json", before)
    server = None
    server_log = (envdir / "server.log").open("xb")
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        require(head == summary["execution_sha"], "checkout does not match workflow execution")
        summary["parents"] = subprocess.check_output(
            ["git", "show", "-s", "--format=%P", "HEAD"], cwd=ROOT, text=True).strip().split()
        require(summary["parents"] == [summary["base_sha"], summary["pr_head_sha"]],
                "test merge parents do not match this PR event")
        command = [sys.executable, "-B", "-u", "geometry-web/start_local.py", "--port", "18757"]
        summary["server_command"] = command
        server = subprocess.Popen(command, cwd=ROOT, stdout=server_log, stderr=subprocess.STDOUT,
                                  start_new_session=True)
        probe_command = [sys.executable, "-B", "geometry-web/runtime_version.py", "--probe", "18757"]
        for attempt in range(30):
            require(server.poll() is None, "owned runtime exited during startup")
            probe = subprocess.run(probe_command, cwd=ROOT, capture_output=True)
            (envdir / f"probe-{attempt:02d}.stdout").write_bytes(probe.stdout)
            (envdir / f"probe-{attempt:02d}.stderr").write_bytes(probe.stderr)
            if probe.returncode == 0:
                break
            time.sleep(1)
        require(probe.returncode == 0, "official runtime did not become ready")
        runtime = json.loads(probe.stdout)
        require(runtime.get("fresh") is True, "runtime is not fresh")
        identity = {"execution_sha": head, "root": str(ROOT),
                    "runtime_version": runtime["version"],
                    "inputs": {c: before[p]["sha256"] for c, p in INPUTS.items()}}
        summary["identity"] = identity
        env = dict(os.environ, OUT=str(out / "cases"), GEOMETRY_REPO_ROOT=str(ROOT))
        for card, width, original in CASES:
            name = f"{card}-{width}-{'original' if original else 'corrected'}"
            command = ["node", HARNESS, card, str(width)] + (["--original-guide"] if original else [])
            entry = {"name": name, "command": command, "verified": False}
            summary["cases"].append(entry)
            print("RUN", name, flush=True)
            try:
                with (envdir / f"{name}.stdout").open("xb") as stdout, \
                     (envdir / f"{name}.stderr").open("xb") as stderr:
                    child = subprocess.Popen(command, cwd=ROOT, env=env, stdout=stdout,
                                             stderr=stderr, start_new_session=True)
                    try:
                        entry["returncode"] = child.wait(timeout=180)
                    except subprocess.TimeoutExpired:
                        stop_owned(child)
                        entry["returncode"] = child.returncode
                        raise ValueError("walkthrough exceeded 180-second outer bound")
                directory = out / "cases" / name
                record = json.loads((directory / "result.json").read_bytes())
                error_text = (directory / "stderr.log").read_text(encoding="utf-8")
                validate(record, entry["returncode"], error_text, card, width, original, identity)
                shots = ["preview", "stop"] if original else (
                    ["preview", "pick", "inspector"] if card == "01" else ["preview", "redo"])
                for shot in shots:
                    raw = (directory / "screens" / f"{shot}.jpg").read_bytes()
                    require(raw.startswith(b"\xff\xd8\xff") and len(raw) > 1024, "missing actual screenshot")
                entry["result"] = record
                entry["verified"] = True
            except Exception as error:
                entry["error"] = str(error)
            print(json.dumps(entry, ensure_ascii=False), flush=True)
            save_json(out / "summary.json", summary)
        after = {name: digest(ROOT / name) for name in sources}
        require(before == after, "source or original input changed during walkthrough")
        require(len(summary["cases"]) == 8 and all(c["verified"] for c in summary["cases"]),
                "all four specific reds and all four corrected greens are required")
        summary["passed"] = True
    except Exception as error:
        summary["error"] = str(error)
        print("B557_GUIDE_CI_REFUSED:", str(error), file=sys.stderr)
    finally:
        if server is not None:
            stop_owned(server)
        server_log.close()
        save_json(out / "summary.json", summary)
        manifest = {p.relative_to(out).as_posix(): digest(p)
                    for p in sorted(out.rglob("*")) if p.is_file() and p.name != "manifest.json"}
        save_json(out / "manifest.json", manifest)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]], verbosity=2)
    else:
        require(not sys.argv[1:], "only --self-test is supported")
        raise SystemExit(main())
