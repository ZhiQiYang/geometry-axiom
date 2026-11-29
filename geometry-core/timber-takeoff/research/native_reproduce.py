#!/usr/bin/env python3
"""Rebuild U476 native evidence from pinned base sources; no stored successes.

The native setup and real producer flow derive from L467/reproduce.py. This
version is self-contained with native_consume.cjs and native_projection.py,
uses fresh host epochs, bounds each subprocess, and records new raw receipts.
The output is research evidence, never a formal owner-service attestation.
"""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import queue
import secrets
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def digest(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


SOURCE_PATHS = ("current_geometry.c", "geometry-core", "geometry-web", "geometry-app",
                "geometry-templates", "tests/binaries.py", "公理層.md", ".gitattributes")
SOURCE_SCHEMA = "U476-native-sources/1"


def normalized_pin(data):
    data = data.replace(b"\r\n", b"\n")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def source_snapshot(repo, base):
    """Close every existing source and every added source; research is not exempt."""
    if len(base) != 40 or any(c not in "0123456789abcdef" for c in base):
        raise RuntimeError("U476_EXPLICIT_FULL_BASE_REQUIRED")
    resolved = subprocess.check_output(["git", "rev-parse", "--verify", base + "^{commit}"],
                                      cwd=repo, text=True, timeout=15).strip()
    if resolved != base:
        raise RuntimeError("U476_EXPLICIT_FULL_BASE_REQUIRED")
    tree = subprocess.check_output(["git", "ls-tree", "-r", "-z", base, "--", *SOURCE_PATHS],
                                   cwd=repo, timeout=15)
    existing = {}
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, blob = metadata.decode("ascii").split()
        if kind != "blob" or mode not in ("100644", "100755"):
            raise RuntimeError("U476_SOURCE_FILE_TYPE: " + name.decode("utf-8"))
        existing[name.decode("utf-8")] = {"blob": blob, "mode": mode}
    if not existing:
        raise RuntimeError("U476_EXISTING_NATIVE_INPUTS_EMPTY")
    listed = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others",
                                      "--exclude-standard", "--", *SOURCE_PATHS], cwd=repo, timeout=15)
    names = set(existing) | {name.decode("utf-8") for name in listed.split(b"\0") if name}
    files, changes = {}, {}
    for name in sorted(names):
        path = repo / name
        if not path.is_file() or path.is_symlink():
            raise RuntimeError("U476_SOURCE_MISSING_OR_NONREGULAR: " + name)
        raw = path.read_bytes()
        mode = "100755" if path.stat().st_mode & 0o111 else "100644"
        old = existing.get(name)
        object_id = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
        # Retain Git's clean-byte identity as well as the legacy normalized pin.
        # In particular, binary and -text inputs must not lose CR bytes silently.
        clean_blob = old["blob"] if old and object_id == old["blob"] else subprocess.check_output(
            ["git", "hash-object", "--path", name, "--stdin"], input=raw, cwd=repo, timeout=15).decode("ascii").strip()
        after = {"mode": mode, "gitBlob": clean_blob, **normalized_pin(raw)}
        before = None
        if old:
            base_raw = raw if object_id == old["blob"] else subprocess.check_output(
                ["git", "cat-file", "blob", old["blob"]], cwd=repo, timeout=15)
            before = {"mode": old["mode"], "gitBlob": old["blob"], **normalized_pin(base_raw)}
        files[name] = {**after, "baseBlob": old["blob"] if old else None,
                       "baseMode": old["mode"] if old else None}
        if before != after:
            changes[name] = {"before": before, "after": after}
    return {"schema": SOURCE_SCHEMA, "base": base, "paths": list(SOURCE_PATHS),
            "files": files, "changes": changes}


def record_source_manifest(repo, base, path, allowed_changes):
    """Explicitly freeze the reviewed delta, including this generator's bytes."""
    state = source_snapshot(repo, base)
    if sorted(set(allowed_changes)) != sorted(state["changes"]):
        raise RuntimeError("U476_REBASE_DELTA_MUST_BE_EXPLICIT: " + json.dumps(
            {"actual": sorted(state["changes"]), "declared": sorted(set(allowed_changes))}))
    target = path.resolve()
    for name in SOURCE_PATHS:
        source = repo / name
        if target == source or source in target.parents:
            raise RuntimeError("U476_SOURCE_MANIFEST_CANNOT_PIN_ITSELF")
    if target.exists():
        raise RuntimeError("U476_SOURCE_MANIFEST_ALREADY_EXISTS: choose a new explicit output")
    save(target, state)
    return state


def verify_base_sources(repo, base, source_manifest):
    """Verify the frozen full closure and its exact base delta, not directory waivers."""
    pinned = json.loads(source_manifest.read_text(encoding="utf-8"))
    actual = source_snapshot(repo, base)
    if set(pinned) != set(actual) or any(pinned.get(k) != actual[k] for k in ("schema", "base", "paths")):
        raise RuntimeError("U476_SOURCE_MANIFEST_CONTEXT")
    if set(pinned["files"]) != set(actual["files"]):
        raise RuntimeError("U476_SOURCE_INVENTORY_CHANGED")
    for name, pin in pinned["files"].items():
        if pin != actual["files"][name]:
            raise RuntimeError("U476_SOURCE_INPUT_CHANGED: " + name)
    if pinned["changes"] != actual["changes"]:
        raise RuntimeError("U476_SOURCE_BASE_DELTA_CHANGED")
    return pinned



def refresh_generator_pins(repo):
    """Regenerate only the two existing exact-source architecture entries."""
    for name in ("native_reproduce.py", "native_fixture.py"):
        source = "geometry-core/timber-takeoff/research/" + name
        target = repo / ("geometry-core/domain-decoupling/product-architecture.d/exclusions/" + source + ".json")
        value = json.loads(target.read_text(encoding="utf-8"))
        if value.get("schema") != "geometry-architecture-entry/1" or value.get("collection") != "exclusions" or value["entry"].get("path") != source or value["entry"].get("hashMode") != "lf":
            raise RuntimeError("U476_EXACT_GENERATOR_PIN_REQUIRED: " + source)
        value["entry"]["sha256"] = normalized_pin((repo / source).read_bytes())["sha256"]
        save(target, value)
        print(json.dumps({"generatorPin": str(target.relative_to(repo)), "sha256": value["entry"]["sha256"]}))

def registry(repo, out):
    spec = importlib.util.spec_from_file_location("u476_binaries", repo / "tests/binaries.py")
    binaries = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = binaries
    spec.loader.exec_module(binaries)
    binaries.OUT_DIR = out / "binaries"
    binaries.OUT_DIR.mkdir(parents=True, exist_ok=True)
    return binaries


def build(repo, out, base, source_manifest):
    binaries = registry(repo, out)
    with binaries.ProcessLock("build"):
        results = binaries.build(["bridge", "model-base"])
    assert all(item.ok for item in results.values()), {k: vars(v) for k, v in results.items()}
    entries = []
    for name in ("bridge", "model-base"):
        binary = binaries.BY_NAME[name]
        entries.append({"name": name, "path": str(binary.path), "command": binary.command_string(),
                        "result": vars(results[name]), "fingerprint": json.loads(binary.sidecar.read_text()),
                        **digest(binary.path)})
    save(out / "build.json", {"base": base, "sourceManifest": digest(source_manifest), "binaries": entries})
    print(json.dumps({"stage": "build", "ok": True, "binaries": [e["name"] for e in entries]}))


class Native:
    """One real bridge. The line reader cannot hang beyond COMMAND_TIMEOUT."""
    COMMAND_TIMEOUT = 30

    def __init__(self, bridge, out):
        self.commands = (out / "native.commands.txt").open("w", encoding="utf-8", newline="\n")
        self.stdout = (out / "native.stdout.jsonl").open("w", encoding="utf-8", newline="\n")
        self.stderr = (out / "native.stderr.txt").open("w", encoding="utf-8", newline="\n")
        self.process = subprocess.Popen([str(bridge)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=self.stderr, text=True, encoding="utf-8", cwd=out)
        self.replies = queue.Queue()
        def read_lines():
            try:
                for line in self.process.stdout:
                    self.replies.put(line)
            finally:
                self.replies.put(None)
        self.reader = threading.Thread(target=read_lines, daemon=True)
        self.reader.start()

    def command(self, command, allow_preview=False):
        self.commands.write(command + "\n")
        self.commands.flush()
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()
        try:
            line = self.replies.get(timeout=self.COMMAND_TIMEOUT)
        except queue.Empty:
            self.process.kill()
            raise TimeoutError("Native command timed out: " + command)
        assert line, "Native bridge closed"
        self.stdout.write(line)
        self.stdout.flush()
        result = json.loads(line)
        assert result.get("ok") is True or (allow_preview and result.get("preview", {}).get("valid") is True), (command, result)
        return result

    def line(self, command):
        result = self.command("line " + command, allow_preview=True)
        if result.get("preview", {}).get("valid"):
            result = self.command("line confirm " + str(result["preview"]["token"]))
        assert result.get("ok") is True, result
        return result

    def close(self):
        if self.process.stdin and not self.process.stdin.closed:
            self.process.stdin.close()
        try:
            code = self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=5)
            raise
        finally:
            self.reader.join(timeout=2)
            self.process.stdout.close()
            self.commands.close()
            self.stdout.close()
            self.stderr.close()
        assert code == 0, code


def native_run(repo, out, base, source_manifest):
    sys.path.insert(0, str(repo))
    sys.path.insert(0, str(repo / "geometry-web"))
    binaries = registry(repo, out)
    bridge = binaries.BY_NAME["bridge"].path
    model_base = binaries.BY_NAME["model-base"].path
    import space_modeling as sm
    from modeling import verify_package

    def scenario(native, name, selected):
        folder = out / name
        folder.mkdir(parents=True, exist_ok=True)
        full, bare = native.command("dump"), native.command("dump-deidentified")
        (folder / "live.scene").write_text(full["text"], encoding="utf-8", newline="\n")
        (folder / "model-input.scene").write_text(bare["text"], encoding="utf-8", newline="\n")
        graph = native.command("source-inspect")
        references = native.command("references")
        save(folder / "live-graph.json", graph)
        save(folder / "live-references.json", references)
        save(folder / "identity-read.json", native.command("identity-read"))
        data = {"mode": "plan", "base_scene": bare["text"], "placement_id": 0,
                "settings": {"bottom": 0, "height": 3000, "edges": [0, 1, 2, 3],
                             "floor": "boundary", "ceiling": "boundary", "holes": "none", "wall_thickness": None},
                "obstacles": [], "timbers": [{"kind": "timber", "id": v} for v in selected]}
        save(folder / "producer-input.json", data)
        start = time.monotonic()
        with (folder / "producer.stdout.txt").open("w", encoding="utf-8", newline="\n") as stdout, \
             (folder / "producer.stderr.txt").open("w", encoding="utf-8", newline="\n") as stderr:
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                result = sm.preview(data, base_executable=str(model_base))
                verified = []
                for key in ("space", "volume", "clearance", "walls", "timbers"):
                    if result[key] is not None:
                        verify_package(result[key], base_executable=str(model_base))
                        verified.append(key)
                assert sm.replay_stored(data, result, base_executable=str(model_base)) == result
        save(folder / "producer-result.json", result)
        save(folder / "producer-proof.json", {"producer": "space_modeling.preview", "real_native": str(model_base),
             "independently_rebuilt_packages": verified, "historical_replay_equal": True,
             "elapsed_seconds": time.monotonic() - start})
        package_scene = folder / "package-base.scene"
        package_scene.write_text(result["timbers"]["definitions"]["base_scene"], encoding="utf-8", newline="\n")
        save(folder / "snapshot.json", native.command("source-inspect-file " + str(folder / "model-input.scene")))
        save(folder / "package-snapshot.json", native.command("source-inspect-file " + str(package_scene)))
        after, after_dump = native.command("source-inspect"), native.command("dump")
        save(folder / "live-graph-after-snapshots.json", after)
        assert after == graph and after_dump == full, "U476_NATIVE_READONLY"
        save(folder / "native-readonly-proof.json", {"graph_equal_including_revision": True, "dump_equal": True})
        print(json.dumps({"scenario": name, "producer": "space_modeling.preview", "replay": "equal",
                          "native_readonly": True, "selected": selected}), flush=True)

    native = Native(bridge, out)
    epoch = secrets.token_hex(16)
    try:
        native.command("reset")
        native.command("identity-epoch " + epoch)
        for line in ("boundary 1 outline 0,0 4000,0 4000,3000 0,3000 kind room_plan",
                     "placement 0 on boundary 1 origin 0 0 2500 u +x v +y", "timber 0 27 33 role boundary",
                     "place 0 on 0 at-face e0 +u +n", "identity-ledger activate"):
            native.line(line)
        scenario(native, "single", [0])
        native.line("timber 4 27 33 role boundary")
        native.line("place 4 on 0 at-face e2 +u +n")
        scenario(native, "independent-control", [0, 4])
    finally:
        native.close()
    save(out / "native-run.json", {"base": base, "sourceManifest": digest(source_manifest), "nativeIdentityEpoch": epoch,
         "freshRandomHostEpoch": True, "modelPinsComeFromOriginalLiveGraph": True,
         "candidateIncarnationsNotUsed": True, "literalDimensionsOnly": True})


def bounded(command, repo, out, name, timeout):
    start = time.monotonic()
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"}
    with (out / (name + ".stdout.txt")).open("w", encoding="utf-8", newline="\n") as stdout, \
         (out / (name + ".stderr.txt")).open("w", encoding="utf-8", newline="\n") as stderr:
        process = subprocess.Popen(command, cwd=repo, env=env, stdout=stdout, stderr=stderr,
                                   start_new_session=os.name != "nt")
        timed_out = False
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            if os.name != "nt":
                import signal
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
            process.wait(timeout=10)
            code = 124
    receipt = {"command": command, "cwd": str(repo), "timeoutSeconds": timeout, "exit": code,
               "timedOut": timed_out, "elapsedSeconds": time.monotonic() - start,
               "stdout": digest(out / (name + ".stdout.txt")), "stderr": digest(out / (name + ".stderr.txt"))}
    save(out / (name + ".receipt.json"), receipt)
    print(json.dumps({"stage": name, "exit": code, "timedOut": timed_out}), flush=True)
    assert code == 0, f"{name} exited {code}; see {out}/{name}.stderr.txt"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--base", required=True, help="explicit full source-base commit; never silently advanced")
    parser.add_argument("--source-manifest", type=Path, help="frozen complete source inventory and reviewed base delta")
    parser.add_argument("--record-source-manifest", type=Path, help="freeze a new source input; does not run native")
    parser.add_argument("--allow-change", action="append", default=[], help="one exact reviewed changed source path")
    parser.add_argument("--verify-sources", action="store_true", help="verify the frozen input without compiling")
    parser.add_argument("--refresh-generator-pins", action="store_true", help="regenerate the two existing exact generator source entries")
    parser.add_argument("--candidate", type=Path, help="optional U476 research candidate.cjs for history and K1 projection")
    parser.add_argument("--fixture", type=Path, help="write the eight generated U476 facts and provenance as a portable fixture")
    parser.add_argument("--stage", choices=("all", "build", "native"), default="all")
    args = parser.parse_args()
    repo = args.repo.resolve()
    if Path(__file__).resolve() != repo / "geometry-core/timber-takeoff/research/native_reproduce.py":
        raise RuntimeError("U476_GENERATOR_LOCATION_MISMATCH")
    if args.refresh_generator_pins:
        if args.record_source_manifest or args.source_manifest or args.verify_sources or args.allow_change:
            parser.error("pin generation is a separate source preparation step")
        refresh_generator_pins(repo)
        return
    if args.record_source_manifest:
        if args.source_manifest or args.verify_sources:
            parser.error("recording and verification are separate operations")
        state = record_source_manifest(repo, args.base, args.record_source_manifest, args.allow_change)
        print(json.dumps({"recorded": str(args.record_source_manifest), "base": args.base,
                          "sourceFiles": len(state["files"]), "changes": sorted(state["changes"]),
                          **digest(args.record_source_manifest)}, ensure_ascii=False))
        return
    if not args.source_manifest or args.allow_change:
        parser.error("reproduction requires --source-manifest; --allow-change is only for recording")
    source_manifest = args.source_manifest.resolve()
    state = verify_base_sources(repo, args.base, source_manifest)
    if args.verify_sources:
        print(json.dumps({"verified": True, "base": args.base, "sourceFiles": len(state["files"]),
                          "changes": sorted(state["changes"]), **digest(source_manifest)}))
        return
    if not args.out:
        parser.error("reproduction requires --out")
    out, base = args.out.resolve(), args.base
    out.mkdir(parents=True, exist_ok=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True, timeout=10).strip()
    save(out / "source-state.json", {"base": base, "observedHead": head,
         "sourceManifest": digest(source_manifest), "sourceFilesVerified": len(state["files"]),
         "reviewedChanges": state["changes"], "researchDirectoryExempt": False})
    if args.stage == "build":
        build(repo, out, base, source_manifest)
        return
    if args.stage == "native":
        native_run(repo, out, base, source_manifest)
        return
    script = str(Path(__file__).resolve())
    common = [sys.executable, script, "--repo", str(repo), "--out", str(out),
              "--base", base, "--source-manifest", str(source_manifest)]
    bounded([*common, "--stage", "build"], repo, out, "build", 240)
    bounded([*common, "--stage", "native"], repo, out, "native-run", 240)
    bounded(["node", str(HERE / "native_consume.cjs"), str(repo), str(out)], repo, out, "consume", 90)
    bounded([sys.executable, str(HERE / "native_projection.py"), "--native-artifacts", str(out),
             "--out", str(out / "facts")], repo, out, "projection", 90)
    bounded([sys.executable, str(HERE / "native_root_probe.py"), "--native-artifacts", str(out)],
            repo, out, "native-root-probe", 90)
    if args.candidate:
        bounded(["node", str(HERE / "native_cutting_projection.cjs"), str(repo), str(out), str(args.candidate.resolve())],
                repo, out, "cutting-projection", 90)
    if args.fixture:
        bounded([sys.executable, str(HERE / "native_fixture.py"), "--repo", str(repo), "--artifacts", str(out),
                 "--fixture", str(args.fixture.resolve()), "--base", base,
                 "--source-manifest", str(source_manifest)], repo, out, "fixture-pack", 90)
    verify_base_sources(repo, base, source_manifest)
    files = {str(p.relative_to(out)): digest(p) for p in sorted(out.rglob("*"))
             if p.is_file() and "binaries" not in p.relative_to(out).parts and p.name != "artifact-manifest.json"}
    save(out / "artifact-manifest.json", {"base": base, "observedHead": head, "researchOnly": True, "sourceManifest": digest(source_manifest), "files": files})
    print(json.dumps({"ok": True, "base": base, "observedHead": head, "output": str(out), "freshNative": True,
                      "ownerScope": "explicit offline research, not a product owner service",
                      "formalTakeoffCapability": False, "browserRun": False}), flush=True)


if __name__ == "__main__":
    main()
