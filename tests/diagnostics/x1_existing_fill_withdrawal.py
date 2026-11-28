#!/usr/bin/env python3
"""Run named X1 withdrawals on disposable source copies, never this checkout.

Usage::

    python3 -B tests/diagnostics/x1_existing_fill_withdrawal.py --out /tmp/x1-proof
    python3 -B tests/diagnostics/x1_existing_fill_withdrawal.py --out /tmp/x1-host \\
        --only X1_HOST_ECHO_CHAIN

The output directory must be new and outside the repository, on a filesystem
where binaries can execute. Native builds use the unchanged official
tests/binaries.py registry, flags, fingerprint, smoke check and sidecar. Each
mutant gets an independent OUT_DIR; the unchanged baseline binary stays at its
original path and is freshness-checked again after restoring the source.

Every selected case actually runs baseline / withdrawn / restored. Only the
named test's AssertionError counts as a withdrawal kill. Build failures, setup
failures, errors, skips, timeouts and missing mutation anchors fail this driver.
Commands, exit codes, raw stdout/stderr and structured real test events remain
in --out. This is a diagnostic runner, not a mutation-registry receipt writer.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import traceback
import unittest


ROOT = Path(__file__).resolve().parents[2]
DRIVER = "tests/diagnostics/x1_existing_fill_withdrawal.py"
NATIVE_SOURCE = "geometry-web/framing_template_bridge.inc"
SESSION_SOURCE = "geometry-web/framing-template-session.js"
NATIVE_TEST = "tests/test_x1_existing_fill.py"
HOST_TEST = "tests/test_x1_existing_fill_session.js"
NATIVE_PREFIX = "tests.test_x1_existing_fill.ExistingFillHandoff."
HOST_NAME = ("X1_HOST_ECHO_CHAIN a missing or substituted native chain is "
             "cancelled and never confirmable")
CHAIN_GUARD = (
    "    if(!f||!s||!d||!host||!g||s->boundary_id!=c->boundary||d->fill_id!=c->fill||host->derived_fill_id!=c->fill||\n"
    "       !g->from_fill||g->from_system||g->from_binding||g->is_subgrid||g->placement_id!=c->host||g->fill_id!=c->fill)"
)
CASES = {
    "X1_REUSE_CHAIN": {
        "kind": "native", "source": NATIVE_SOURCE,
        "test": NATIVE_PREFIX + "test_confirm_preserves_chain_oracle_and_one_history_step",
        "changes": [("if(!c->reuse){ /* X1_REUSE_CHAIN: retain authored R02 definitions and IDs. */",
                     "if(true){ /* X1_REUSE_CHAIN: retain authored R02 definitions and IDs. */")],
    },
    "X1_SOURCE_TYPE_GUARD": {
        "kind": "native", "source": NATIVE_SOURCE,
        "test": NATIVE_PREFIX + "test_equal_values_do_not_erase_source_types",
        # Equal-valued parameter height must stay distinct from a literal.
        # Parameter gap is a negative functional case, not a separate kill claim.
        "changes": [("d->h.kind!=ENG_LITERAL||", "")],
    },
    "X1_TYPED_CHAIN_GUARD": {
        "kind": "native", "source": NATIVE_SOURCE,
        "test": NATIVE_PREFIX + "test_existing_objects_from_different_chains_do_not_retarget",
        "changes": [(CHAIN_GUARD, "    if(!f||!s||!d||!host||!g)")],
    },
    "X1_HOST_ECHO_CHAIN": {
        "kind": "node", "source": SESSION_SOURCE, "test": HOST_NAME,
        "changes": [("same(p.existing,this.selectedSource?.existing)&&", "")],
    },
}

# One source predicate at a time. The normal World RC guard stays in place
# for the obstacle withdrawal; losing the narrow refusal code is the failure.
NARROW_TEST = NATIVE_PREFIX + "test_narrow_existing_chain_rejects_incompatible_layout_or_content"
NARROW_CHANGES = {
    "X1_PANEL_VERSION": ("f->panel.version!=c->panel.version||", ""),
    "X1_FINISH_OBSTACLES": ("selected.finish->obstacle_count){", "false){"),
    "X1_FRAME_AXES": (
        "a->origin.z==b->origin.z&&\n"
        "        a->axis_u.x==b->axis_u.x&&a->axis_u.y==b->axis_u.y&&a->axis_u.z==b->axis_u.z&&\n"
        "        a->axis_v.x==b->axis_v.x&&a->axis_v.y==b->axis_v.y&&a->axis_v.z==b->axis_v.z&&\n"
        "        a->normal.x==b->normal.x&&a->normal.y==b->normal.y&&a->normal.z==b->normal.z;",
        "a->origin.z==b->origin.z;",
    ),
    "X1_STAGGER": ("f->stagger_axis!=-1||", ""),
    "X1_GRID_MAIN_ALONG": ("g->main_along!=c->parameters.length_axis+1||", ""),
    "X1_SECOND_FINISH": ("if(other->boundary_id==c->boundary&&other->id!=s->id)", "if(false)"),
    "X1_SECOND_FILL": ("if(other->finish_id==s->id&&other->id!=f->id)", "if(false)"),
    "X1_HOST_GUIDE": (
        "if(geo_guides_values(&g_world.geo.guide_lines)[i].placement_id==c->host)", "if(false)"),
}
CASES.update({name: {"kind": "native", "source": NATIVE_SOURCE, "test": NARROW_TEST,
                     "changes": [change], "subtest": name}
              for name, change in NARROW_CHANGES.items()})

# The reporter emits actual node:test events, including error causes. Matching
# assertion text in a source line or an arbitrary stderr message is not proof.
NODE_REPORTER = r'''"use strict";
function clean(value, seen = new WeakSet()) {
  if (value === null || typeof value !== "object") return value;
  if (seen.has(value)) return "[circular]";
  seen.add(value);
  if (Array.isArray(value)) return value.map(item => clean(item, seen));
  const result = {};
  for (const key of new Set([...Object.keys(value), "name", "code", "message", "failureType", "stack", "cause"])) {
    if (value[key] !== undefined) result[key] = clean(value[key], seen);
  }
  return result;
}
module.exports = async function* (source) {
  for await (const event of source) yield JSON.stringify({type:event.type, data:clean(event.data)}) + "\n";
};
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def official_binaries(root, out=None):
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "tests"))
    binaries = importlib.import_module("binaries")
    if binaries.ROOT.resolve() != root.resolve():
        raise RuntimeError("binaries.py was imported from a different source checkout")
    if out is not None:
        binaries.OUT_DIR = out
    return binaries


def local_js_dependencies(root, initial):
    found, pending = set(), list(initial)
    pattern = re.compile(r'''\brequire(?:\.resolve)?\(\s*(["'])(\.[^"']+)\1\s*\)''')
    while pending:
        name = pending.pop()
        if name in found:
            continue
        path = root / name
        raw = path.read_text(encoding="utf-8")
        found.add(name)
        for match in pattern.finditer(raw):
            relative = path.parent / match.group(2)
            candidates = (relative, Path(str(relative) + ".js"),
                          Path(str(relative) + ".cjs"), Path(str(relative) + ".json"),
                          relative / "index.js")
            target = next((candidate.resolve() for candidate in candidates if candidate.is_file()), None)
            if target is None or root not in target.parents:
                raise RuntimeError("unresolved or external JS dependency: " + str(relative))
            dependency = target.relative_to(root).as_posix()
            if dependency not in found:
                pending.append(dependency)
    return found


def snapshot(root, destination, selected):
    binaries = official_binaries(root)
    fingerprint, closure, command = binaries.compute_fingerprint(binaries.BY_NAME["bridge"])
    names = {DRIVER, "tests/binaries.py", "tests/_bridge.py", NATIVE_TEST}
    if (root / "tests/__init__.py").exists():
        names.add("tests/__init__.py")
    names.update(closure)
    names.update(path.relative_to(root).as_posix()
                 for path in (root / "geometry-core/framing-template/oracle").rglob("*.py"))
    if any(CASES[name]["kind"] == "node" for name in selected):
        names.update(local_js_dependencies(root, [HOST_TEST]))
    raw_files = {name: (root / name).read_bytes() for name in sorted(names)}
    for name, raw in raw_files.items():
        if name in closure and sha(raw.replace(b"\r\n", b"\n")) != closure[name]:
            raise RuntimeError("source changed while taking snapshot: " + name)
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    if binaries.compute_fingerprint(binaries.BY_NAME["bridge"])[0] != fingerprint:
        raise RuntimeError("native source fingerprint changed while taking snapshot")
    if any((root / name).read_bytes() != raw for name, raw in raw_files.items()):
        raise RuntimeError("source changed while taking snapshot; retry after it settles")
    return raw_files, {
        "officialBridgeFingerprint": fingerprint,
        "officialCompileCommand": command,
        "files": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in raw_files.items()},
    }


def replace_exact(raw, changes):
    for old, new in changes:
        anchor = old.encode("utf-8")
        if not anchor or raw.count(anchor) != 1:
            raise RuntimeError("mutation anchor must occur exactly once: " + repr(old))
        raw = raw.replace(anchor, new.encode("utf-8"), 1)
    return raw


def run_command(command, cwd, folder, timeout):
    folder.mkdir(parents=True, exist_ok=True)
    record = {"command": command, "cwd": str(cwd), "timeoutSeconds": timeout,
              "exit": None, "timedOut": False}
    write_json(folder / "command.json", record)
    started = time.monotonic()
    process = None
    try:
        process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                                   start_new_session=os.name != "nt")
        stdout, stderr = process.communicate(timeout=timeout)
        record["exit"] = process.returncode
    except subprocess.TimeoutExpired:
        record["timedOut"] = True
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False)
            except (OSError, subprocess.TimeoutExpired):
                process.kill()
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        stdout, stderr = process.communicate(timeout=10)
        record["exit"] = process.returncode
    except OSError as error:
        stdout, stderr = b"", str(error).encode("utf-8")
        record["startError"] = str(error)
    record["seconds"] = round(time.monotonic() - started, 3)
    for name, raw in (("stdout", stdout), ("stderr", stderr)):
        path = folder / (name + ".log")
        path.write_bytes(raw)
        record[name] = {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}
    write_json(folder / "command.json", record)
    return record


class RealResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.events = []

    def record(self, test, error, kind, subtest=None):
        frames = traceback.extract_tb(error[2])
        self.events.append({"test": test.id(), "kind": kind,
                            "subtest": subtest,
                            "exceptionType": error[0].__name__,
                            "exceptionModule": error[0].__module__,
                            "exactAssertionError": error[0] is AssertionError,
                            "message": str(error[1]),
                            "frames": [{"file": frame.filename, "function": frame.name}
                                       for frame in frames]})

    def addFailure(self, test, error):
        self.record(test, error, "failure")
        super().addFailure(test, error)

    def addError(self, test, error):
        self.record(test, error, "error")
        super().addError(test, error)

    def addSubTest(self, test, subtest, error):
        if error is not None:
            kind = "failure" if issubclass(error[0], test.failureException) else "error"
            self.record(test, error, kind, str(subtest))
        super().addSubTest(test, subtest, error)


def child_build(bin_dir):
    binaries = official_binaries(ROOT, bin_dir)
    bin_dir.mkdir(parents=True, exist_ok=True)
    with binaries.ProcessLock("build"):
        result = binaries.build_one(binaries.BY_NAME["bridge"], log=print)
    print(json.dumps({"buildStatus": result.status, "detail": result.detail}, ensure_ascii=False))
    info = binaries.inspect_one(binaries.BY_NAME["bridge"])
    print(json.dumps({"freshness": info.state, "reason": info.reason,
                      "binary": str(info.path)}, ensure_ascii=False))
    return 0 if result.ok and info.state == "fresh" else 2


def child_test(bin_dir, name, result_path):
    binaries = official_binaries(ROOT, bin_dir)
    info = binaries.inspect_one(binaries.BY_NAME["bridge"])
    if info.state != "fresh":
        raise RuntimeError("test refused non-fresh bridge: " + info.state + ": " + info.reason)
    os.environ["GEOMETRY_TEST_BRIDGE"] = str(info.path)
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromName(name)
    if loader.errors or suite.countTestCases() != 1:
        raise RuntimeError("exactly one named test must load: " + repr(loader.errors))
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=RealResult).run(suite)
    observed = {"selected": name, "testsRun": result.testsRun,
                "failures": len(result.failures), "errors": len(result.errors),
                "skips": len(result.skipped), "expectedFailures": len(result.expectedFailures),
                "unexpectedSuccesses": len(result.unexpectedSuccesses), "events": result.events}
    write_json(result_path, observed)
    print(json.dumps(observed, ensure_ascii=False))
    return 0 if result.wasSuccessful() else 1


def command_completed(row):
    return not row.get("timedOut") and not row.get("startError") and row.get("exit") is not None


def native_outcome(row, name, withdrawn, subtest=None):
    if not command_completed(row):
        return False
    value = row.get("result", {})
    if (value.get("selected") != name or value.get("testsRun") != 1
            or any(value.get(key) != 0 for key in
                   ("errors", "skips", "expectedFailures", "unexpectedSuccesses"))):
        return False
    events = value.get("events", [])
    if not withdrawn:
        return row["exit"] == 0 and value.get("failures") == 0 and events == []
    if subtest is not None:
        if len(events) != 1 or not (events[0].get("subtest") or "").endswith(f" (case={subtest!r})"):
            return False
        message = events[0].get("message", "")
        if not (message.endswith(": " + subtest + "_REJECT") or ": " + subtest + "_CODE:" in message):
            return False
    method = name.rsplit(".", 1)[1]
    return (row["exit"] == 1 and value.get("failures", 0) > 0
            and value["failures"] == len(events)
            and all(event.get("test") == name and event.get("kind") == "failure"
                    and event.get("exactAssertionError") is True
                    and event.get("exceptionModule") == "builtins"
                    and "X1_FIXTURE_" not in event.get("message", "")
                    and any(frame.get("function") == method
                            and Path(frame.get("file", "")).name == Path(NATIVE_TEST).name
                            for frame in event.get("frames", []))
                    for event in events))


def node_assertion(error):
    if not isinstance(error, dict):
        return False
    if error.get("name") == "AssertionError" and error.get("code") == "ERR_ASSERTION":
        return ("X1_NATIVE_CHAIN_ACK_REQUIRED" in error.get("message", "")
                and "/" + HOST_TEST + ":" in error.get("stack", "").replace("\\", "/"))
    return (error.get("code") == "ERR_TEST_FAILURE"
            and error.get("failureType") == "testCodeFailure"
            and node_assertion(error.get("cause")))


def node_outcome(row, name, withdrawn):
    if not command_completed(row) or row.get("eventParseError"):
        return False
    events = row.get("events", [])
    terminal = [event.get("data", {}) | {"eventType": event.get("type")}
                for event in events if event.get("type") in ("test:pass", "test:fail")]
    # node --test-name-pattern marks other named tests skipped. The selected
    # one must really execute; no file-level/runtime failure is accepted.
    active = [event for event in terminal if not event.get("skip")]
    if len(active) != 1 or active[0].get("name") != name or active[0].get("todo"):
        return False
    event = active[0]
    if withdrawn:
        return (row["exit"] == 1 and event["eventType"] == "test:fail"
                and node_assertion(event.get("details", {}).get("error")))
    return row["exit"] == 0 and event["eventType"] == "test:pass"


def probe(shadow, output, case_id, phase, case, args):
    folder = output / case_id / phase
    folder.mkdir(parents=True, exist_ok=True)
    if case["kind"] == "native":
        bin_dir = output / "bin" / (case_id if phase == "withdrawn" else "baseline")
        driver = str(shadow / DRIVER)
        build = run_command([sys.executable, "-B", driver, "--_child", "build",
                             "--_bin", str(bin_dir)], shadow, folder / "build", args.build_timeout)
        if not command_completed(build) or build["exit"] != 0:
            return {"build": build, "accepted": False, "reason": "official-build-or-freshness-failed"}
        result_path = folder / "unittest.json"
        test = run_command([sys.executable, "-B", driver, "--_child", "test", "--_bin", str(bin_dir),
                            "--_test", case["test"], "--_result", str(result_path)],
                           shadow, folder / "test", args.test_timeout)
        try:
            test["result"] = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            test["resultParseError"] = str(error)
        accepted = native_outcome(test, case["test"], phase == "withdrawn", case.get("subtest"))
        return {"build": build, "test": test, "accepted": accepted}
    command = [args.node, "--test", "--test-reporter=" + str(output / "node-reporter.cjs"),
               "--test-name-pattern=^" + re.escape(case["test"]) + "$", str(shadow / HOST_TEST)]
    test = run_command(command, shadow, folder / "test", args.test_timeout)
    try:
        text = Path(test["stdout"]["path"]).read_text(encoding="utf-8")
        test["events"] = [json.loads(line) for line in text.splitlines() if line.strip()]
        if not all(isinstance(event, dict) and "type" in event for event in test["events"]):
            raise ValueError("reporter output contains non-event data")
    except (OSError, ValueError) as error:
        test["eventParseError"] = str(error)
    return {"test": test, "accepted": node_outcome(test, case["test"], phase == "withdrawn")}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--only", nargs="+", choices=tuple(CASES), help="run only these named withdrawals")
    parser.add_argument("--node", default="node")
    parser.add_argument("--build-timeout", type=int, default=600)
    parser.add_argument("--test-timeout", type=int, default=90)
    parser.add_argument("--_child", choices=("build", "test"), help=argparse.SUPPRESS)
    parser.add_argument("--_bin", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--_test", help=argparse.SUPPRESS)
    parser.add_argument("--_result", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args._child:
        if args._bin is None or (args._child == "test" and not (args._test and args._result)):
            parser.error("incomplete internal child arguments")
        return child_build(args._bin) if args._child == "build" else child_test(args._bin, args._test, args._result)
    if args.out is None:
        parser.error("--out is required")
    if not (1 <= args.build_timeout <= 900 and 1 <= args.test_timeout <= 300):
        parser.error("bounded timeout ranges: build 1..900 seconds; test 1..300 seconds")
    output = args.out.resolve()
    if output == ROOT or ROOT in output.parents:
        parser.error("--out must be outside the source repository")
    if output.exists():
        parser.error("--out must be a new directory; previous evidence is never overwritten")
    output.mkdir(parents=True)
    selected = list(dict.fromkeys(args.only or CASES))
    observed = {"schema": "x1-existing-fill-withdrawal-observations/1", "status": "failed",
                "sourceRoot": str(ROOT), "selected": selected, "cases": []}
    shadow = output / "work"
    try:
        original, manifest = snapshot(ROOT, shadow, selected)
        write_json(output / "source-snapshot.json", manifest)
        observed["sourceSnapshot"] = str(output / "source-snapshot.json")
        (output / "node-reporter.cjs").write_text(NODE_REPORTER, encoding="utf-8")
        # Validate every requested exact anchor before any expensive build.
        variants = {name: replace_exact(original[CASES[name]["source"]], CASES[name]["changes"])
                    for name in selected}
        for name in selected:
            case = CASES[name]
            target = shadow / case["source"]
            before = original[case["source"]]
            record = {"id": name, "test": case["test"], "source": case["source"],
                      "baselineSha256": sha(before), "withdrawnSha256": sha(variants[name]),
                      "changes": [{"before": old, "after": new} for old, new in case["changes"]],
                      "status": "failed"}
            observed["cases"].append(record)
            print(name + ": baseline", flush=True)
            record["baseline"] = probe(shadow, output, name, "baseline", case, args)
            if not record["baseline"]["accepted"]:
                raise RuntimeError(name + ": baseline did not pass its exact named test")
            try:
                target.write_bytes(variants[name])
                print(name + ": withdrawn", flush=True)
                record["withdrawn"] = probe(shadow, output, name, "withdrawn", case, args)
            finally:
                target.write_bytes(before)
                if target.read_bytes() != before:
                    raise RuntimeError(name + ": source restoration failed")
            print(name + ": restored", flush=True)
            record["restored"] = probe(shadow, output, name, "restored", case, args)
            record["sourceRestoredSha256"] = sha(target.read_bytes())
            if not record["withdrawn"]["accepted"]:
                raise RuntimeError(name + ": withdrawal was not killed by only the named test's AssertionError")
            if not record["restored"]["accepted"]:
                raise RuntimeError(name + ": restored named test did not pass")
            record["status"] = "observed-0/1/0"
            write_json(output / "summary.json", observed)
            print(name + ": observed 0/1/0", flush=True)
        observed["status"] = "passed"
    except Exception as error:
        observed["failure"] = {"type": type(error).__name__, "message": str(error)}
        traceback.print_exc()
    finally:
        write_json(output / "summary.json", observed)
    return 0 if observed["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
