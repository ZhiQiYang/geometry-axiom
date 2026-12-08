#!/usr/bin/env python3
"""Fixed GCC 13.3 builds and original #381 driver; no alternative acceptance gate."""

import argparse
import ast
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import time

BASE = "16f64b652bf9100c8db1d563dbba5b1c7f42a459"
COMPILER = "gcc-13"
COMPILER_VERSION = "13.3.0"
FLAGS = ["-std=c11", "-O2"]
SOURCE = "geometry-core/kernel/source.c"
ENTRY = "geometry-web/web_bridge.c"
DRIVER = "tests/diagnostics/r381_equiv/drive.py"
CONTRACT = {"PROCESS_LIMIT_S": 600, "COMMAND_LIMIT_S": 60,
            "MIN_USER_REDUCTION_PERCENT": 5.4,
            "ORDERS": (("before", "after"), ("after", "before"), ("before", "after"))}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def utc():
    return datetime.now(timezone.utc).isoformat()


class Evidence:
    def __init__(self, root, out):
        self.root, self.out = root, out
        self.env = {key: value for key, value in os.environ.items() if key != "R381_REPOSITORY_TOKEN"}
        self.manifest = {"schema": "r381-equiv-ci/1", "success": False, "started_utc": utc(),
                         "expected_base": BASE, "expected_head": os.environ.get("R381_EXPECTED_HEAD"),
                         "compiler_required": COMPILER_VERSION, "flags": FLAGS, "driver_contract": CONTRACT,
                         "commands": [], "revisions": {}}
        self.save()

    def save(self):
        write_json(self.out / "manifest.json", self.manifest)

    def command(self, name, argv, *, cwd=None, env=None, check=True):
        directory = self.out / "commands" / name
        directory.mkdir(parents=True)
        row = {"name": name, "argv": [str(value) for value in argv], "cwd": str(cwd or self.root),
               "started_utc": utc(), "stdout": str((directory / "stdout.bin").relative_to(self.out)),
               "stderr": str((directory / "stderr.bin").relative_to(self.out)), "returncode": None}
        self.manifest["commands"].append(row)
        self.save()
        started = time.monotonic()
        process = None
        print("START " + name, flush=True)
        try:
            with (directory / "stdout.bin").open("wb") as stdout, (directory / "stderr.bin").open("wb") as stderr:
                process = subprocess.Popen(row["argv"], cwd=cwd or self.root, env=env or self.env,
                                           stdout=stdout, stderr=stderr, start_new_session=True)
                try:
                    row["returncode"] = process.wait()
                except BaseException:
                    if process.poll() is None:
                        try:
                            os.killpg(process.pid, signal.SIGTERM)
                        except ProcessLookupError:
                            pass
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid, signal.SIGKILL)
                            process.wait()
                    row["returncode"] = process.returncode
                    raise
        except BaseException as error:
            row["error"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            row["wall_s"] = time.monotonic() - started
            row["finished_utc"] = utc()
            self.save()
        print(f"DONE {name} exit={row['returncode']}", flush=True)
        if check:
            require(row["returncode"] == 0, f"{name} exited {row['returncode']}; see preserved stdout/stderr")
        return row, directory / "stdout.bin"

    def text(self, name, argv, *, cwd=None):
        return self.command(name, argv, cwd=cwd)[1].read_text(encoding="utf-8").strip()

    def machine(self, phase):
        directory = self.out / "machine" / phase
        directory.mkdir(parents=True)
        paths = ("/etc/os-release", "/proc/cpuinfo", "/proc/meminfo", "/proc/loadavg", "/proc/self/cgroup",
                 "/sys/fs/cgroup/memory.events", "/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current",
                 "/sys/fs/cgroup/cpu.stat", "/sys/fs/cgroup/cpu.max", "/sys/fs/cgroup/cpuset.cpus.effective")
        state = {"utc": utc(), "platform": platform.platform(), "python": sys.version,
                 "allowed_cpus": sorted(os.sched_getaffinity(0)), "files": {},
                 "runner": {key: os.environ.get(key) for key in ("RUNNER_NAME", "RUNNER_OS", "RUNNER_ARCH",
                             "ImageOS", "ImageVersion", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA")}}
        for name in paths:
            try:
                saved = directory / (name.lstrip("/").replace("/", "_") + ".txt")
                saved.write_bytes(Path(name).read_bytes())
                state["files"][name] = {"path": str(saved.relative_to(self.out)), "sha256": sha(saved)}
            except OSError as error:
                state["files"][name] = {"unavailable": str(error)}
        write_json(directory / "snapshot.json", state)

    def revision(self, side, root):
        commit = self.text(side + "-commit", ["git", "rev-parse", "HEAD"], cwd=root)
        tree = self.text(side + "-tree", ["git", "rev-parse", "HEAD^{tree}"], cwd=root)
        status = self.text(side + "-status", ["git", "status", "--porcelain=v1", "--untracked-files=all"], cwd=root)
        self.manifest["revisions"][side] = {"root": str(root), "commit": commit, "tree": tree, "status": status}
        self.save()
        require(not status, side + " checkout is not clean")
        self.command(side + "-commit-details", ["git", "show", "--no-patch", "--format=fuller", "HEAD"], cwd=root)
        return commit

    def closure(self, side, root):
        # Separate preprocessing only: the actual compile command stays exact.
        _, dependency_file = self.command(side + "-dependencies", [COMPILER, *FLAGS, "-MM", ENTRY], cwd=root)
        _, separator, body = dependency_file.read_text(encoding="utf-8").partition(":")
        require(separator, "missing Make dependency target")
        result = {}
        for item in shlex.split(body.replace("\\\n", "")):
            path = (root / item).resolve(strict=True)
            relative = path.relative_to(root).as_posix()
            result[relative] = {"sha256": sha(path), "bytes": path.stat().st_size}
        require(SOURCE in result and ENTRY in result, "actual product include closure is incomplete")
        self.manifest["revisions"][side]["include_closure"] = result
        self.save()
        return result


def summarize(out):
    report = json.loads((out / "measurement/report.json").read_text(encoding="utf-8"))
    summary = {"source": "measurement/report.json", "source_sha256": sha(out / "measurement/report.json"),
               "driver_success": report["success"], "adoption_gate": report.get("adoption_gate"),
               "sample_selection": "all completed samples in the original report; partial/failing raw files are retained; no replacement runs",
               "scenarios": {}}
    for name, scenario in report["scenarios"].items():
        rows = {}
        for side in ("before", "after"):
            rows[side] = {}
            for metric in ("user_s", "sys_s", "wall_s"):
                values = [pair[side][metric] for pair in scenario["pairs"] if side in pair]
                rows[side][metric] = {"samples": values, "n": len(values),
                                      "mean": statistics.mean(values) if values else None,
                                      "sample_stdev": statistics.stdev(values) if len(values) > 1 else None}
        values = [pair["user_reduction_percent"] for pair in scenario["pairs"] if "user_reduction_percent" in pair]
        rows["paired_user_reduction_percent"] = {"samples": values, "n": len(values),
                                                "sample_stdev": statistics.stdev(values) if len(values) > 1 else None}
        summary["scenarios"][name] = rows
    write_json(out / "summary.json", summary)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root, out = args.root.resolve(strict=True), args.out.resolve()
    require(not out.is_relative_to(root), "evidence and binaries must be outside the checkout")
    out.mkdir(parents=True, exist_ok=True)
    require(not (out / "manifest.json").exists(), "never overwrite a previous run")
    evidence = Evidence(root, out)
    exit_code = 1
    try:
        evidence.machine("initial")
        head = evidence.revision("after", root)
        require(head == os.environ.get("R381_EXPECTED_HEAD"), "checkout HEAD differs from the triggering full SHA")
        compiler = shutil.which(COMPILER)
        require(compiler, "gcc-13 is unavailable; no compiler substitution")
        compiler = Path(compiler).resolve(strict=True)
        evidence.command("compiler-version", [COMPILER, "--version"])
        evidence.command("compiler-configuration", [COMPILER, "-v"])
        version = evidence.text("compiler-full-version", [COMPILER, "-dumpfullversion", "-dumpversion"])
        target = evidence.text("compiler-target", [COMPILER, "-dumpmachine"])
        evidence.manifest["compiler"] = {"path": str(compiler), "sha256": sha(compiler), "full_version": version, "target": target}
        evidence.save()
        require(version == COMPILER_VERSION, f"requires GCC {COMPILER_VERSION}, observed {version}")
        evidence.command("machine-lscpu", ["lscpu"])
        evidence.command("compiler-packages", ["dpkg-query", "-W", "gcc-13", "gcc-13-base", "cpp-13", "libc6", "binutils"])
        driver = root / DRIVER
        constants = {node.targets[0].id: ast.literal_eval(node.value) for node in ast.parse(driver.read_text()).body
                     if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in CONTRACT}
        require(constants == CONTRACT, "original driver limits, order or adoption threshold changed")
        (out / "sources").mkdir()
        for relative in (DRIVER, "tests/diagnostics/r381_equiv/ci_measure.py", ".github/workflows/r381-equivalence-measure.yml"):
            shutil.copyfile(root / relative, out / "sources" / Path(relative).name)
        evidence.manifest["driver_sha256"] = sha(driver)
        fetch_env = dict(evidence.env)
        token = os.environ.get("R381_REPOSITORY_TOKEN")
        if token:
            authorization = base64.b64encode(("x-access-token:" + token).encode()).decode()
            fetch_env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
                             GIT_CONFIG_VALUE_0="AUTHORIZATION: basic " + authorization)
        # Authentication is passed only to fetch, never put in argv or evidence.
        evidence.command("fetch-fixed-base", ["git", "fetch", "--no-tags", "--depth=1", "origin", BASE], env=fetch_env)
        before = out.parent / (out.name + "-before-worktree")
        require(not before.exists(), "baseline worktree already exists")
        evidence.command("create-baseline-worktree", ["git", "worktree", "add", "--detach", str(before), BASE])
        require(evidence.revision("before", before) == BASE, "baseline commit differs from the fixed full SHA")
        closures = {side: evidence.closure(side, checkout) for side, checkout in (("before", before), ("after", root))}
        require(closures["before"].keys() == closures["after"].keys(), "product include closure paths changed")
        changed = [path for path in closures["before"] if closures["before"][path] != closures["after"][path]]
        evidence.manifest["product_closure_changed"] = changed
        evidence.save()
        require(changed == [SOURCE], "product include closure must differ only in source.c")
        evidence.command("changed-paths", ["git", "diff", "--name-status", BASE, head])
        evidence.command("product-diff", ["git", "diff", "--no-ext-diff", "--binary", BASE, head, "--", SOURCE])
        binaries = {}
        (out / "bin").mkdir()
        for side, checkout in (("before", before), ("after", root)):
            shutil.copyfile(checkout / SOURCE, out / "sources" / (side + "-source.c"))
            binary = out / "bin" / (side + "-bridge")
            evidence.command("build-" + side, [COMPILER, *FLAGS, ENTRY, "-lm", "-o", str(binary)], cwd=checkout)
            require(all(sha(checkout / path) == value["sha256"] for path, value in closures[side].items()),
                    side + " product input changed while building")
            binaries[side] = {"path": str(binary), "sha256": sha(binary), "bytes": binary.stat().st_size}
            evidence.manifest["binaries"] = binaries
            evidence.save()
        evidence.machine("before-measurement")
        row, _ = evidence.command("original-driver", [sys.executable, "-B", str(driver),
                                  "--before", binaries["before"]["path"], "--after", binaries["after"]["path"],
                                  "--root", str(root), "--out", str(out / "measurement")], check=False)
        evidence.manifest["driver_returncode"] = row["returncode"]
        exit_code = row["returncode"] if row["returncode"] >= 0 else 128 - row["returncode"]
        report = summarize(out)
        require(sha(compiler) == evidence.manifest["compiler"]["sha256"], "compiler changed during experiment")
        require(sha(driver) == evidence.manifest["driver_sha256"], "driver changed during experiment")
        require(all(report["binaries"][side]["sha256"] == value["sha256"] for side, value in binaries.items()),
                "driver did not use the recorded binaries")
        require(exit_code != 0 or report["success"] is True, "zero driver exit lacks a successful original report")
        evidence.manifest["success"] = exit_code == 0
    except BaseException as error:
        evidence.manifest["error"] = f"{type(error).__name__}: {error}"
        exit_code = exit_code or 1
        print(evidence.manifest["error"], file=sys.stderr, flush=True)
    finally:
        evidence.manifest["finished_utc"] = utc()
        evidence.manifest["exit_code"] = exit_code
        evidence.machine("final")
        evidence.save()
    return exit_code


if __name__ == "__main__":
    def interrupted(number, frame):
        raise InterruptedError(f"signal {number}")

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    raise SystemExit(main())
