#!/usr/bin/env python3
"""Same-host byte differential and paired timing; accepts already-built bridges."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import select
import signal
import statistics
import subprocess
import sys
import time

sys.dont_write_bytecode = True
PROCESS_LIMIT_S = 600
COMMAND_LIMIT_S = 60
MIN_USER_REDUCTION_PERCENT = 5.4
ORDERS = (("before", "after"), ("after", "before"), ("before", "after"))
STREAMS = ("sent.txt", "stdout.bin", "stderr.bin")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


def statements(text):
    return [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


class Dialogue:
    """Only wait4 reaps this child. No thread-wide or cumulative rusage."""

    def __init__(self, binary, root, out, cpu):
        out.mkdir(parents=True)
        self.out = out
        self.sent = (out / "sent.txt").open("wb")
        self.stdout = (out / "stdout.bin").open("wb")
        self.stderr = (out / "stderr.bin").open("wb")
        self.rows, self.buffer = [], b""
        self.reply_bytes = 0
        self.status = self.usage = None

        def child_setup():
            os.sched_setaffinity(0, {cpu})
            _, hard = resource.getrlimit(resource.RLIMIT_STACK)
            resource.setrlimit(resource.RLIMIT_STACK, (16 * 1024 * 1024, hard))

        self.started = time.monotonic()
        self.process = subprocess.Popen(
            [str(binary)], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self.stderr, bufsize=0, start_new_session=True, preexec_fn=child_setup)
        os.set_blocking(self.process.stdin.fileno(), False)
        os.set_blocking(self.process.stdout.fileno(), False)

    def wait_ready(self, deadline, *, writing=False):
        remaining = min(deadline, self.started + PROCESS_LIMIT_S) - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("fixed 60 s command / 600 s child deadline exceeded")
        read = [] if writing else [self.process.stdout]
        write = [self.process.stdin] if writing else []
        ready = select.select(read, write, [], remaining)
        if not (ready[0] or ready[1]):
            raise TimeoutError("fixed 60 s command / 600 s child deadline exceeded")

    def read_chunk(self):
        chunk = os.read(self.process.stdout.fileno(), 65536)
        self.stdout.write(chunk)
        self.buffer += chunk
        return bool(chunk)

    def command(self, text, label=None, *, ok=True):
        require("\n" not in text and "\r" not in text and "\0" not in text, "one command per line")
        payload = (text + "\n").encode("utf-8")
        row = {"index": len(self.rows), "label": label or text,
               "command": text, "sent_offset": self.sent.tell(), "complete": False}
        self.rows.append(row)
        started = time.monotonic()
        deadline = started + COMMAND_LIMIT_S
        try:
            view = memoryview(payload)
            while view:
                self.wait_ready(deadline, writing=True)
                written = os.write(self.process.stdin.fileno(), view)
                require(written > 0, "bridge stdin accepted zero bytes")
                self.sent.write(view[:written])
                view = view[written:]
            self.sent.flush()
            while b"\n" not in self.buffer:
                self.wait_ready(deadline)
                require(self.read_chunk(), "bridge closed stdout before a complete JSON line")
            raw, self.buffer = self.buffer.split(b"\n", 1)
            row.update(wall_s=time.monotonic() - started, stdout_offset=self.reply_bytes,
                       stdout_bytes=len(raw) + 1, sent_bytes=len(payload), complete=True)
            self.reply_bytes += len(raw) + 1
            response = json.loads(raw)
            row["ok"] = response.get("ok")
            require(response.get("ok") is ok, f"unexpected ok value: {text}: {response}")
            return response
        except BaseException as error:
            row.setdefault("wall_s", time.monotonic() - started)
            row["sent_bytes"] = self.sent.tell() - row["sent_offset"]
            row["error"] = f"{type(error).__name__}: {error}"
            raise

    def reap(self, flags):
        pid, status, usage = os.wait4(self.process.pid, flags)
        if pid:
            self.status, self.usage = status, usage
            self.process.returncode = os.waitstatus_to_exitcode(status)
        return bool(pid)

    def finish(self, error):
        """Always preserve partial streams and usage, including failures/timeouts."""
        cleanup_kill_sent = False
        reaped_at_error = reaped_before_cleanup_kill = None
        wait_status_before_cleanup_kill = exit_code_before_cleanup_kill = None
        try:
            self.process.stdin.close()
            if error:
                raise RuntimeError(error)
            eof = False
            while self.usage is None or not eof:
                remaining = self.started + PROCESS_LIMIT_S - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("fixed 600 s child deadline exceeded during shutdown")
                if not eof:
                    ready, _, _ = select.select([self.process.stdout], [], [], min(0.02, remaining))
                    if ready:
                        eof = not self.read_chunk()
                elif self.usage is None:
                    time.sleep(min(0.01, remaining))
                if self.usage is None:
                    self.reap(os.WNOHANG)
            require(not self.buffer, "unsolicited or incomplete trailing stdout")
            require(self.process.returncode == 0, f"bridge exited {self.process.returncode}")
        except BaseException as failure:
            error = error or f"{type(failure).__name__}: {failure}"
            reaped_at_error = self.usage is not None
            if self.usage is None:
                self.reap(os.WNOHANG)
            reaped_before_cleanup_kill = self.usage is not None
            wait_status_before_cleanup_kill = self.status
            exit_code_before_cleanup_kill = self.process.returncode
            if self.usage is None:
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                    # A successful send can race with exit; it is not proof of cause.
                    cleanup_kill_sent = True
                except ProcessLookupError:
                    pass
                self.reap(0)
            # The child has exited; retain bytes already waiting in the pipe.
            while select.select([self.process.stdout], [], [], 0)[0]:
                if not self.read_chunk():
                    break
        finally:
            wall = time.monotonic() - self.started
            self.process.stdout.close()
            self.sent.close()
            self.stdout.close()
            self.stderr.close()
        meta = {"success": error is None, "error": error, "exit_code": self.process.returncode,
                "cleanup_kill_sent": cleanup_kill_sent,
                "reaped_at_error": reaped_at_error,
                "reaped_before_cleanup_kill": reaped_before_cleanup_kill,
                "wait_status_before_cleanup_kill": wait_status_before_cleanup_kill,
                "exit_code_before_cleanup_kill": exit_code_before_cleanup_kill,
                "wait_status": self.status, "user_s": self.usage.ru_utime,
                "sys_s": self.usage.ru_stime, "wall_s": wall,
                "peak_rss_kib": self.usage.ru_maxrss, "commands": self.rows,
                "ok": sum(row.get("ok") is True for row in self.rows),
                "refused": sum(row.get("ok") is False for row in self.rows),
                "streams": {name: {"sha256": sha(self.out / name),
                                   "bytes": (self.out / name).stat().st_size} for name in STREAMS}}
        write_json(self.out / "meta.json", meta)
        return meta


def run_child(binary, root, out, cpu, workload):
    dialogue = Dialogue(binary, root, out, cpu)
    error = None
    try:
        workload(dialogue)
    except BaseException as failure:
        error = f"{type(failure).__name__}: {failure}"
    result = dialogue.finish(error)
    require(result["success"], f"failed sample {out}: {result['error']}")
    return result


def verify_f1(references, expected):
    actual = {row["id"]: row for row in references["timbers"]}
    require(len(actual) == len(references["timbers"]) == len(expected) == 111, "F1 must have 111 unique members")
    require(set(actual) == {row["id"] for row in expected}, "F1 member IDs changed")
    for target in expected:
        row = actual[target["id"]]
        geometry = row["geometry"]
        require(row["role"] == target["role"], "F1 member role changed")
        require((geometry["A"], geometry["B"], geometry["length"], geometry["surface"], geometry["side"])
                == (27, 33, target["length"], 1, "+n"), "F1 dimensions or host changed")
        origin, axes = geometry["origin"], geometry["axes"]
        vertices = [[origin[d] + i * geometry["length"] * axes[0][d] + j * 27 * axes[1][d] + k * 33 * axes[2][d]
                     for d in range(3)] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        bounds = [min(p[d] for p in vertices) for d in range(3)] + [max(p[d] for p in vertices) for d in range(3)]
        require(bounds == target["bounds"], "F1 native geometry differs from generator oracle")


def build_fixtures(root, out, binary, cpu):
    fixture = out / "fixtures"
    fixture.mkdir()
    probe_path = root / "geometry-core/framing-template/core-probe/gen_scenes.py"
    probe = module(probe_path, "r381_f1_probe")
    golden = probe.load_golden()
    golden["rooms"] = {"F1客廳": golden["rooms"]["F1客廳"]}
    built = probe.build(golden)
    require(not built.disagreements, "F1 generator disagrees with existing golden")
    counts = [len(scene.members) for scene in built.scenes]
    require(counts == [95, 97, 96, 98, 108, 110, 109, 111], "F1 eight-layout fixture changed")
    scene = next(scene for scene in built.scenes if scene.layout == 7)
    probe.audit_scene(scene.text)
    source, before, final = (fixture / name for name in ("f1.source.scene", "f1.before.scene", "f1.scene"))
    # #496 f1_copy(lines, 1, 1, 0, 0): unchanged identities/frame, one space between source words.
    source.write_bytes(("\n".join(" ".join(line.split()) for line in statements(scene.text)) + "\n").encode("utf-8"))
    expected = [{"id": member.id, "role": member.role,
                 "bounds": [member.rect[0], member.rect[1], 2500, member.rect[2], member.rect[3], 2533],
                 "length": max(member.rect[2] - member.rect[0], member.rect[3] - member.rect[1])}
                for member in scene.members]
    write_json(fixture / "f1.expected.json", expected)

    def prepare(d):
        d.command("reset")
        before.write_bytes(d.command("dump")["text"].encode("utf-8"))
        d.command("loadfile " + str(source))
        final.write_bytes(d.command("dump")["text"].encode("utf-8"))
        verify_f1(d.command("references"), expected)

    prep = run_child(binary, root, out / "fixture-preparation", cpu, prepare)
    generator_path = root / "tests/geo300_scene_generator.py"
    generator = module(generator_path, "r381_single_generator")
    text, meta = generator.build(512, "single")
    require(len(statements(text)) == 1026, "official 512 statement count changed")
    (fixture / "single512.scene").write_bytes(text.encode("utf-8"))
    write_json(fixture / "single512.meta.json", meta)
    sources = [probe_path, Path(probe.DEFAULT_GOLDEN), generator_path]
    provenance = {str(path.relative_to(root)): sha(path) for path in sources}
    return {"f1_before": before, "f1_final": final, "f1_expected": expected,
            "single_text": text, "single_meta": meta}, {
                "sources": provenance, "f1_layout_counts": counts,
                "fixture_sha256": {path.name: sha(path) for path in sorted(fixture.iterdir())},
                "preparation": {"counted_as_sample": False, "raw": "fixture-preparation", **prep}}


def f1_workload(d, fixture):
    before_path, final_path = fixture["f1_before"], fixture["f1_final"]
    before, final = before_path.read_bytes(), final_path.read_bytes()
    d.command("reset")
    d.command("loadfile " + str(final_path), "native_load")
    require(d.command("dump", "bridge_dump")["text"].encode("utf-8") == final, "F1 load changed canonical bytes")
    objects = d.command("objects", "bridge_objects")
    declared = [int(line.split()[1]) for line in final.decode("utf-8").splitlines() if line.startswith("timber ")]
    require(len(declared) == 111 and set(declared) == {row["id"] for row in fixture["f1_expected"]}, "F1 declaration identities differ")
    require([row["id"] for row in objects["timbers"]] == declared, "F1 objects differ from canonical declaration order")
    verify_f1(d.command("references", "bridge_references"), fixture["f1_expected"])
    started = time.monotonic()
    saved = d.command("dump", "native_save_dump")["text"].encode("utf-8")
    with (d.out / "saved.scene").open("wb") as handle:
        handle.write(saved)
        handle.flush()
        os.fsync(handle.fileno())
    d.rows[-1]["native_save_as_s"] = time.monotonic() - started
    require(saved == final == (d.out / "saved.scene").read_bytes(), "F1 native save changed bytes")
    d.command("loadfile " + str(before_path), "load_before")
    before_dump = d.command("dump", "before_dump")
    require(before_dump["text"].encode("utf-8") == before, "F1 before fixture changed")
    pending = d.command("load-prepare " + str(final_path), "import_prepare")
    require(pending["final_scene"].encode("utf-8") == final, "F1 prepared candidate changed bytes")
    require(d.command("dump", "after_prepare") == before_dump, "F1 prepare wrote current world")
    require(type(pending.get("token")) is int, "F1 missing import token")
    d.command("load-confirm " + str(pending["token"]), "import_confirm")
    require(d.command("dump", "confirmed")["text"].encode("utf-8") == final, "F1 confirm changed bytes")
    d.command("line undo", "undo")
    require(d.command("dump", "undone")["text"].encode("utf-8") == before, "F1 undo is not one import")
    d.command("line redo", "redo")
    require(d.command("dump", "redone")["text"].encode("utf-8") == final, "F1 redo changed bytes")
    verify_f1(d.command("references", "final_references"), fixture["f1_expected"])


def single512_workload(d, fixture):
    # Keep de0ab192's 1,043-command dialogue, including both false-ok controls.
    def same_document(actual, expected, label):
        require(actual["text"].encode("utf-8") == expected["text"].encode("utf-8"), label + " document bytes changed")
        require(actual["definition_sha256"] == expected["definition_sha256"], label + " definition fingerprint changed")

    def one_commit(receipt, before, after, label):
        # History restores document state, but its public revision advances.
        revisions = (before["revision"], receipt["before_revision"], receipt["revision"], after["revision"])
        require(all(type(value) is int for value in revisions), label + " revision is not an integer")
        require(receipt["history_changed"] is True and receipt["before_revision"] == before["revision"]
                and receipt["revision"] == after["revision"] == before["revision"] + 1,
                label + " must advance exactly one revision")

    d.command("reset")
    for index, statement in enumerate(statements(fixture["single_text"])):
        d.command("line " + statement, f"statement_{index}")
    initial = d.command("dump", "initial_dump")
    objects = d.command("objects", "initial_objects")
    references = d.command("references", "initial_references")
    require(len(objects["timbers"]) == len(references["timbers"]) == 512, "512 initial count changed")
    require(references["sourceFingerprint"] == initial["definition_sha256"], "512 references fingerprint differs from dump")
    refused = d.command("line timber 513 27 33 role primary", "reject_513", ok=False)
    require(not refused.get("preview"), "capacity refusal unexpectedly became a preview")
    require(d.command("dump", "after_reject_513") == initial, "513 refusal changed world")
    preview = d.command("line " + fixture["single_meta"]["leaf"]["delete"], "delete_preview", ok=False).get("preview", {})
    require(preview.get("valid") is True and type(preview.get("token")) is int, "missing valid leaf-delete preview")
    confirmed = d.command("line confirm " + str(preview["token"]), "delete_confirm")
    deleted = d.command("dump", "deleted")
    require(deleted["text"].encode("utf-8") != initial["text"].encode("utf-8"), "confirmed leaf deletion had no effect")
    one_commit(confirmed, initial, deleted, "512 delete confirm")
    undo = d.command("line undo", "undo")
    undone = d.command("dump", "undone")
    same_document(undone, initial, "512 undo")
    one_commit(undo, deleted, undone, "512 undo")
    redo = d.command("line redo", "redo")
    redone = d.command("dump", "redone")
    same_document(redone, deleted, "512 redo")
    one_commit(redo, undone, redone, "512 redo")
    final_undo = d.command("line undo", "final_undo")
    final_dump = d.command("dump", "final_dump")
    same_document(final_dump, initial, "512 final undo")
    one_commit(final_undo, redone, final_dump, "512 final undo")
    # These two query schemas have no global revision; all content must restore.
    require(d.command("objects", "final_objects") == objects, "512 final objects changed")
    require(d.command("references", "final_references") == references, "512 final references changed")
    require(len(d.rows) == 1043, "official512 dialogue no longer has 1,043 commands")
    require(sum(row.get("ok") is False for row in d.rows) == 2, "official512 refusal controls changed")


def compare_streams(reference, candidate):
    rows = []
    for name in STREAMS:
        result = subprocess.run(["cmp", "--silent", str(reference / name), str(candidate / name)], timeout=COMMAND_LIMIT_S)
        rows.append({"reference": str(reference / name), "candidate": str(candidate / name),
                     "exit_code": result.returncode, "identical": result.returncode == 0})
    return rows


def compact(sample):
    values = {key: sample[key] for key in ("user_s", "sys_s", "wall_s", "peak_rss_kib", "ok", "refused")}
    values["command_count"] = len(sample["commands"])
    tail = [row["wall_s"] for row in sample["commands"] if row["label"].startswith("statement_")][-200:]
    if tail:
        values["last_200_statement_wall_s"] = tail
        values["last_200_statement_wall_sum_s"] = sum(tail)
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True, help="fixed checkout supplying data/generators")
    parser.add_argument("--out", type=Path, required=True, help="new output directory; never overwritten")
    parser.add_argument("--cpu", type=int, help="one allowed logical CPU; defaults to the first allowed CPU")
    args = parser.parse_args()
    require(sys.platform.startswith("linux") and hasattr(os, "wait4"), "Linux wait4 is required (ru_maxrss in KiB)")
    root, out = args.root.resolve(strict=True), args.out.resolve()
    binaries = {side: getattr(args, side).resolve(strict=True) for side in ("before", "after")}
    for path in (root, out, *binaries.values()):
        require(not any(char in str(path) for char in "\n\r\0"), "paths must fit one bridge command")
    allowed = sorted(os.sched_getaffinity(0))
    cpu = args.cpu if args.cpu is not None else allowed[0]
    require(cpu in allowed, "selected CPU is outside process affinity")
    _, hard_stack = resource.getrlimit(resource.RLIMIT_STACK)
    require(hard_stack == resource.RLIM_INFINITY or hard_stack >= 16 * 1024 * 1024, "16 MiB child stack unavailable")
    out.mkdir(parents=True, exist_ok=False)
    cpu_lines = Path("/proc/cpuinfo").read_text().splitlines()
    report = {"schema": "r381-equiv-measurement/1", "success": False, "argv": sys.argv,
              "platform": platform.platform(), "python": sys.version,
              "cpu_model": next((line.split(":", 1)[1].strip() for line in cpu_lines if line.startswith("model name")), "unknown"),
              "cpu": cpu, "allowed_cpus": allowed, "root": str(root),
              "root_head": subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip(),
              "root_status": subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True),
              "binaries": {side: {"path": str(path), "sha256": sha(path)} for side, path in binaries.items()},
              "driver_sha256": sha(Path(__file__).resolve()),
              "limits_s": {"process": PROCESS_LIMIT_S, "command": COMMAND_LIMIT_S},
              "order": ORDERS, "child_stack_bytes": 16 * 1024 * 1024,
              "x7_budget_acceptance": "not evaluated; this is not the full X7 budget runner",
              "scenarios": {}, "comparisons": []}
    try:
        fixture, report["fixtures"] = build_fixtures(root, out, binaries["before"], cpu)
        for name, workload in (("f1_111", f1_workload), ("single512", single512_workload)):
            scenario = {"pairs": [], "all_streams_identical": True}
            report["scenarios"][name] = scenario
            reference = None
            for number, order in enumerate(ORDERS, 1):
                pair = {"round": number, "order": order}
                scenario["pairs"].append(pair)
                for side in order:
                    require(sha(binaries[side]) == report["binaries"][side]["sha256"], "binary changed during experiment")
                    directory = out / name / f"round{number}-{side}"
                    print(f"START {name} round={number} side={side}", flush=True)
                    sample = run_child(binaries[side], root, directory, cpu, lambda d: workload(d, fixture))
                    pair[side] = {"raw": str(directory.relative_to(out)), **compact(sample)}
                    reference = reference or directory
                    if directory != reference:
                        comparisons = compare_streams(reference, directory)
                        report["comparisons"].extend(comparisons)
                        scenario["all_streams_identical"] &= all(row["identical"] for row in comparisons)
                    write_json(out / "report.json", report)
                    print(f"DONE {name} round={number} side={side} user={sample['user_s']:.6f} sys={sample['sys_s']:.6f} wall={sample['wall_s']:.6f}", flush=True)
                    require(scenario["all_streams_identical"], f"raw cmp failed for {name}; see report.json")
                require(pair["before"]["user_s"] > 0, "zero baseline CPU sample")
                pair["user_reduction_percent"] = 100 * (pair["before"]["user_s"] - pair["after"]["user_s"]) / pair["before"]["user_s"]
            values = [pair["user_reduction_percent"] for pair in scenario["pairs"]]
            scenario["paired_user_reduction_percent"] = values
            scenario["median_user_reduction_percent"] = statistics.median(values)
            scenario["all_pairs_improve"] = all(value > 0 for value in values)
        for relative, digest in report["fixtures"]["sources"].items():
            require(sha(root / relative) == digest, "fixture source changed during experiment")
        for name, digest in report["fixtures"]["fixture_sha256"].items():
            require(sha(out / "fixtures" / name) == digest, "shared fixture changed during experiment")
        for side, binary in binaries.items():
            require(sha(binary) == report["binaries"][side]["sha256"], "binary changed during experiment")
        primary = report["scenarios"]["single512"]
        report["adoption_gate"] = {"scenario": "single512", "metric": "median paired bridge user CPU reduction percent",
                                   "minimum_percent": MIN_USER_REDUCTION_PERCENT,
                                   "all_three_pairs_must_improve": True,
                                   "passed": primary["all_pairs_improve"] and primary["median_user_reduction_percent"] >= MIN_USER_REDUCTION_PERCENT}
        require(report["adoption_gate"]["passed"], "fixed A1 adoption gate not met: all pairs positive and median >= 5.4%")
        report["success"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
    write_json(out / "report.json", report)
    print(json.dumps({"success": report["success"], "report": str(out / "report.json"),
                      "error": report.get("error"), "adoption_gate": report.get("adoption_gate")}, ensure_ascii=False))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    def interrupted(number, frame):
        raise InterruptedError(f"signal {number}")

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    raise SystemExit(main())
