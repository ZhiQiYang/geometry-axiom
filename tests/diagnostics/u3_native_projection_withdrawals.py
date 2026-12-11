"""U3 focused native product withdrawals; run in a disposable checkout.

Reuses the registry's compiler/freshness checks without changing flags or
timeouts. Each named withdrawal must be 0/1/0 and fail only its stated assertion
family. This author-side proof is not a formal Mutation evidence receipt.
"""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "geometry-web/web_bridge.c"
TEST = "tests/test_u3_face_projection.py"
MUTATIONS = [
    ("U3_NATIVE_IGNORE_SOURCE_FRAME", (
        "U3_NATIVE_R41_SOURCE_AND_HOST_EXACT",
        "U3_NATIVE_SOURCE_IS_BOUNDARY_LOCAL_NOT_FIRST_PLACEMENT"),
     "t->axis_length, t->axis_a, t->length, t->size_a);\n        printf(\"%s{\\\"id\\\":%u,\\\"role\\\":\\\"%s\\\",\\\"length\\\":%lld,\\\"A\\\":%lld,\\\"B\\\":%lld,\"",
     "t->axis_length, t->axis_a, t->length, t->size_a);\n        source.min_v = rect.min_v; source.max_v = rect.max_v;\n        printf(\"%s{\\\"id\\\":%u,\\\"role\\\":\\\"%s\\\",\\\"length\\\":%lld,\\\"A\\\":%lld,\\\"B\\\":%lld,\""),
    ("U3_NATIVE_WRONG_MEMBER_LENGTH", (
        "U3_NATIVE_R41_SOURCE_AND_HOST_EXACT",
        "U3_NATIVE_EVERY_MEMBER_DIMENSION_AND_FOOTPRINT",
        "U3_NATIVE_R03_EXACT_CONFIRMED_RECTANGLES"),
     "(long long)t->length, (long long)t->size_a, (long long)t->size_b,\n               (long long)rect.min_u",
     "(long long)t->length + 1, (long long)t->size_a, (long long)t->size_b,\n               (long long)rect.min_u"),
    ("U3_NATIVE_TRUNCATE_MEMBERS", (
        "U3_NATIVE_EXACT_HOST_MEMBERSHIP", "U3_NATIVE_UNDO_DROPS_UNPLACED_MEMBER",
        "U3_NATIVE_R03_ALL_CONFIRMED_MEMBERS"),
     "if (!t->placed || a->placement_id != p->id || !u3_member_footprint(p, t, a, &rect)) continue;",
     "if (comma || !t->placed || a->placement_id != p->id || !u3_member_footprint(p, t, a, &rect)) continue;"),
    ("U3_NATIVE_SKIP_HOLE_MEASUREMENT", ("U3_NATIVE_ALL_COMPONENT_AND_HOLE_EDGES", "U3_NATIVE_COMPLETE_HAS_EVERY_EDGE"),
     "for (size_t h = 0; h <= component->hole_count; ++h) {\n            const PolygonLoop2 *loop = h ? &component->holes[h - 1] : &component->outline;\n            for (size_t e = 0; e < loop->count; ++e) {\n                SurfaceSegment2 segment; char key[512];\n                if (!u3_edge_segment(loop, e, &segment)) continue;",
     "for (size_t h = 0; h < 1; ++h) {\n            const PolygonLoop2 *loop = h ? &component->holes[h - 1] : &component->outline;\n            for (size_t e = 0; e < loop->count; ++e) {\n                SurfaceSegment2 segment; char key[512];\n                if (!u3_edge_segment(loop, e, &segment)) continue;"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(directory, out):
    sys.path.insert(0, str(ROOT / "tests"))
    import binaries
    binaries.OUT_DIR = directory
    calls = []
    actual_run = subprocess.run

    def observe(*args, **kwargs):
        started = time.monotonic()
        result = actual_run(*args, **kwargs)
        index = len(calls)
        def raw(value):
            return value.encode("utf-8") if isinstance(value, str) else value or b""
        (out / ("build-%d.stdout" % index)).write_bytes(raw(result.stdout))
        (out / ("build-%d.stderr" % index)).write_bytes(raw(result.stderr))
        calls.append({"argv": result.args, "exit": result.returncode,
                      "timeout": kwargs.get("timeout"), "seconds": time.monotonic() - started})
        return result

    binaries.subprocess.run = observe
    try:
        with (out / "build.log").open("w", encoding="utf-8") as log, contextlib.redirect_stdout(log):
            with binaries.ProcessLock("build"):
                result = binaries.build_one(binaries.BY_NAME["bridge"])
            binary = binaries.BY_NAME["bridge"]
            status = binaries.inspect_one(binary)
        report = {"status": result.status, "detail": result.detail, "fresh": status.state,
                  "command": binary.command_string(), "calls": calls}
        save(out / "build.json", report)
        if not result.ok or status.state != "fresh":
            raise RuntimeError("U3_WITHDRAWAL_BUILD_FAILED: " + json.dumps(report, ensure_ascii=False))
        return str(binary.path)
    finally:
        binaries.subprocess.run = actual_run


def phase(binary, directory):
    argv = [sys.executable, "-B", "tests/_unittest_runner.py", TEST,
            "--log", str(directory / "test.log"), "--json-out", str(directory / "test.json")]
    result = subprocess.run(argv, cwd=ROOT, env=dict(os.environ, GEOMETRY_TEST_BRIDGE=binary),
                            capture_output=True, timeout=90)
    (directory / "stdout.log").write_bytes(result.stdout)
    (directory / "stderr.log").write_bytes(result.stderr)
    report = json.loads((directory / "test.json").read_text())
    save(directory / "command.json", {"argv": argv, "exit": result.returncode,
                                      "binary": binary, "binarySha256": sha(Path(binary).read_bytes())})
    return result.returncode, report


def green(row):
    code, data = row
    return (code == 0 and data["total"] == data["run"] == data["passed"] == 8
            and data["failed"] == data["skipped"] == data["blocked_by_error"] == data["extra_errors"] == 0
            and data["import_error"] is None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--binary-dir", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists() or out == ROOT or ROOT in out.parents:
        parser.error("--out must be a new directory outside the checkout")
    out.mkdir(parents=True)
    if os.name != "nt":
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        resource.setrlimit(resource.RLIMIT_STACK, (max(soft, 16 * 1024 * 1024), hard))
    original = SOURCE.read_bytes()
    rows = []
    for name, expected, old, replacement in MUTATIONS:
        if original.count(old.encode()) != 1:
            raise AssertionError("U3_UNIQUE_MUTATION_ANCHOR: " + name)
    try:
        for name, expected, old, replacement in MUTATIONS:
            observations = []
            for label, content in (("baseline", original), ("withdrawn", original.replace(old.encode(), replacement.encode())),
                                   ("restored", original)):
                SOURCE.write_bytes(content)
                directory = out / name / label
                directory.mkdir(parents=True)
                binary_dir = args.binary_dir if label != "withdrawn" else args.binary_dir / name
                binary = build(binary_dir, directory)
                observations.append(phase(binary, directory))
            bad = observations[1][1]
            named = bool(bad["failures"]) and all(
                failure["kind"] == "failure" and any(marker in failure["message"] for marker in expected)
                for failure in bad["failures"])
            row = {"name": name, "exits": [entry[0] for entry in observations], "assertions": expected,
                   "namedOnly": named, "failed": bad["failed"], "restoredBytesExact": SOURCE.read_bytes() == original}
            row["ok"] = (green(observations[0]) and green(observations[2]) and observations[1][0] == 1
                         and named and not bad["import_error"] and bad["blocked_by_error"] == bad["extra_errors"] == bad["skipped"] == 0
                         and row["restoredBytesExact"])
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            save(out / "summary.json", {"formalEvidence": False, "sourceSha256": sha(original), "withdrawals": rows})
    finally:
        SOURCE.write_bytes(original)
    return 0 if all(row["ok"] for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
