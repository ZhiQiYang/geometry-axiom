#!/usr/bin/env python3
"""L3：在無憑證、無網路的隔離容器執行固定衍生檔探針。

這是補充報告，不是正式 gate，也不證明檔案的作者或產生方式。主機只讀 Git
物件；不 checkout、不 import、不執行候選樹程式。工具閉包與可信 base 有變時
回報 unverified，不以舊工具成功取代新格式的正式驗證。
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

SCHEMA = "geometry-merge-readiness-probe/1"
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
IMAGE = re.compile(r"(?:[a-zA-Z0-9][a-zA-Z0-9._/:-]*@)?sha256:[0-9a-f]{64}\Z")
READER = "geometry-guide/公理層-閱讀器.html"
MAX_OBJECT_BYTES = 32 * 1024 * 1024
MAX_SNAPSHOT_BYTES = 512 * 1024 * 1024
MAX_ENTRIES = 200000
MAX_GIT_METADATA_BYTES = 64 * 1024 * 1024
FIXED_REMOTE = "https://github.com/ZhiQiYang/geometry-axiom.git"
MAX_FETCH_OIDS = 4096
MAX_FETCH_SECONDS = 20
MAX_FETCH_DISK_BYTES = 128 * 1024 * 1024
MAX_FETCH_RAW_BYTES = 256 * 1024 * 1024
MAX_LOG_BYTES = 2 * 1024 * 1024
MAX_DOCKER_BYTES = 32 * 1024 * 1024
COMMAND_TIMEOUT = 120
PREFLIGHT_TIMEOUT = 38
CONTAINER_TIMEOUT = 180
TOTAL_CONTAINER_TIMEOUT = 260
ENV = {
    "PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0",
    "PYTHONDONTWRITEBYTECODE": "1",
}

# Entries are reviewed code paths, not patterns supplied by a PR. Candidate
# Python module search paths below are also guarded against sibling shadowing.
TOOLS = {
    "reader": ("geometry-guide/sync_axiom_reader.py", "geometry-guide/axiom_matrix.py",
               "tests/test_axiom_reader.py"),
    "native_registry": ("tests/registry_migrate.py", "tests/native_registry.py",
                        "tests/run_all.py", "tests/native_shards.py", "tests/native_shard_workspace.py",
                        "tests/binaries.py", "tests/architecture_contract.py",
                        "geometry-web/canvas_registry.js", "geometry-web/cdp_floor.js",
                        "geometry-web/canvas_shards.js", "tests/helpers/canvas_shards.js"),
    "mutation_evidence": (".github/scripts/evidence_records.py", "tests/mutate.py",
                          "tests/binaries.py", "tests/run_tests.py", "tests/mutation_bridge.py"),
    "architecture_evidence": (".github/scripts/evidence_architecture.py",
                              "tests/architecture_contract.py"),
}
RUNTIME_SUFFIXES = (".py", ".pyc", ".pyo", ".pth", ".js", ".cjs", ".mjs", ".jsx", ".ts", ".mts", ".cts", ".tsx",
                    ".so", ".pyd", ".dll", ".dylib", ".node", ".wasm", ".exe", ".com", ".zip", ".egg", ".whl",
                    ".sh", ".bash", ".ps1", ".bat", ".cmd")


class Unverified(ValueError):
    pass


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise Unverified("duplicate_json_key")
            result[key] = value
        return result

    def invalid(value):
        raise Unverified("non_finite_json_value")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def safe_relative(value):
    return (isinstance(value, str) and bool(value) and "\\" not in value
            and not any(ch in value for ch in "\x00\r\n")
            and not PurePosixPath(value).is_absolute()
            and all(p not in ("", ".", "..") and p.casefold() != ".git" for p in value.split("/")))


def group_for(path):
    if path == READER:
        return "reader"
    if path.startswith(("tests/suites.d/", "tests/native-costs.d/", "tests/registry-evidence/",
                        "geometry-web/cdp_sections.d/", "geometry-web/canvas-registry/",
                        "geometry-core/domain-decoupling/product-architecture.d/")) or path in (
                            "tests/run_all.expected.json", "tests/native_shard_timings.json",
                            "geometry-web/canvas_shards.json", "geometry-web/cdp_sections.golden.json"):
        return "native_registry"
    if path.startswith(".github/evidence/mutations/") or path == "tests/mutants_results.json":
        return "mutation_evidence"
    if path.startswith(".github/evidence/architecture/") or path in (
            "geometry-core/domain-decoupling/product-architecture-scan.json",
            "geometry-core/domain-decoupling/product-architecture-receipt.json",
            "geometry-core/domain-decoupling/PRODUCT-ARCHITECTURE.md"):
        return "architecture_evidence"
    return None


def guarded_tool(group, path):
    # A fixed first entry point alone is insufficient: import search paths,
    # dynamic helpers, .pth files and native extensions can change execution.
    # This intentionally broad boundary prefers an explicit unverified result
    # over trying to prove arbitrary Python/Node loading statically.
    return path in TOOLS[group] or path.lower().endswith(RUNTIME_SUFFIXES)


def reader_code_identity(raw):
    """Bind the exact script extraction surface used by the base reader.

    The original script_text() uses a regex, including matches in comments;
    an HTML parser alone would miss that executable surface. Only the three
    fixed JSON data bodies are omitted; their opening tags/order still bind.
    """
    source = raw.decode("utf-8")
    result = []
    data_tags = {'<script id="' + name + '" type="application/json">'
                 for name in ("reader-counts", "clause-data", "axiom-review-data")}
    for match in re.finditer(r"(<script\b[^>]*>)(.*?)</script>", source, re.S):
        opening, body = match.groups()
        result.append({"opening": opening, "code": None if opening in data_tags else digest(body.encode("utf-8"))})
    # Repeat the original per-ID search independently: a literal nested script
    # string inside a JSON block must not hide the first regex match it executes.
    for name in ("workspace-script", "reader-script", "review-script", "workspace-init"):
        pattern = r'<script\b[^>]*(?<![\w-])id="' + re.escape(name) + r'"[^>]*>(.*?)</script>'
        match = re.search(pattern, source, re.S)
        result.append({"executed_id": name, "first_code": None if match is None else digest(match.group(1).encode())})
    return digest(json_bytes(result))


def command_plan(group, base):
    py = ["python3", "-I", "-B"]
    if group == "reader":
        return [py + ["geometry-guide/sync_axiom_reader.py"],
                py + ["geometry-guide/sync_axiom_reader.py", "--check"],
                py + ["tests/test_axiom_reader.py"]]
    if group == "native_registry":
        return [py + ["tests/native_registry.py", "--root", ".", "--verify-ci", "--trusted-base", base],
                py + ["tests/registry_migrate.py", "check", "--root", ".", "--trusted-base", base]]
    if group == "mutation_evidence":
        return [py + [".github/scripts/evidence_records.py", "check", "--root", "."]]
    if group == "architecture_evidence":
        return [py + [".github/scripts/evidence_architecture.py", "check", "--root", "."]]
    raise Unverified("unknown_fixed_group")


def bounded_run(argv, *, cwd=None, env=None, timeout=COMMAND_TIMEOUT, limit=MAX_LOG_BYTES,
                input_bytes=None, watch_directory=None, fetch_limits=False):
    """Bound both pipe memory and lifetime; never interpolate a shell command."""
    streams = [bytearray(), bytearray()]
    overflow = threading.Event()
    def restrict_fetch():
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FETCH_DISK_BYTES, MAX_FETCH_DISK_BYTES))
    try:
        process = subprocess.Popen(argv, cwd=cwd, env=env or ENV,
                                   stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                                   preexec_fn=restrict_fetch if fetch_limits else None)
    except OSError as error:
        return {"rc": None, "stdout": b"", "stderr": str(error).encode(),
                "timeout": False, "truncated": False, "launch_error": True}

    def drain(pipe, destination):
        try:
            while True:
                part = pipe.read(65536)
                if not part:
                    return
                available = max(0, limit - len(destination))
                destination.extend(part[:available])
                if len(part) > available:
                    overflow.set()
        finally:
            pipe.close()

    threads = [threading.Thread(target=drain, args=(pipe, dest), daemon=True)
               for pipe, dest in zip((process.stdout, process.stderr), streams)]
    for thread in threads:
        thread.start()
    writer = None
    if input_bytes is not None:
        def feed():
            try:
                process.stdin.write(input_bytes)
                process.stdin.close()
            except (BrokenPipeError, OSError):
                pass
        writer = threading.Thread(target=feed, daemon=True)
        writer.start()
    deadline, timed_out = time.monotonic() + timeout, False
    while process.poll() is None:
        if watch_directory is not None:
            try:
                size = sum(path.stat().st_size for path in Path(watch_directory).rglob("*") if path.is_file())
            except FileNotFoundError:
                size = 0
            if size > MAX_FETCH_DISK_BYTES:
                overflow.set()
        if overflow.is_set() or time.monotonic() >= deadline:
            timed_out = not overflow.is_set()
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            break
        time.sleep(0.02)
    process.wait()
    if writer is not None:
        writer.join(timeout=2)
    # A child retaining inherited pipes must not hold the host open indefinitely.
    for thread in threads:
        thread.join(timeout=2)
    if any(thread.is_alive() for thread in threads):
        overflow.set()
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        for thread in threads:
            thread.join(timeout=2)
    return {"rc": process.returncode, "stdout": bytes(streams[0]), "stderr": bytes(streams[1]),
            "timeout": timed_out, "truncated": overflow.is_set(), "launch_error": False}


class GitData:
    def __init__(self, directory, deadline=None):
        self.directory = Path(directory).resolve()
        self._available = None
        self.deadline = deadline

    def remaining_timeout(self, maximum):
        if self.deadline is None:
            return maximum
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise Unverified("probe_phase_deadline_exhausted")
        return min(maximum, remaining)

    def available_objects(self):
        if self._available is None:
            # Enumerate existing local objects instead of asking a promisor
            # remote to lazily fetch every missing source or evidence blob.
            raw = self.read("cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype) %(objectsize)")
            self._available = {}
            for line in raw.splitlines():
                oid, kind, size = line.decode("ascii").split()
                self._available[oid] = {"kind": kind, "bytes": int(size)}
        return self._available

    def argv(self, *args):
        return ["git", "--git-dir", str(self.directory), "-c", "core.hooksPath=/dev/null",
                "-c", "core.fsmonitor=false", *args]

    def read(self, *args, input_bytes=None):
        if len(args) == 3 and args[:2] in (("cat-file", "blob"), ("cat-file", "commit")):
            if args[2] not in self.available_objects():
                raise Unverified("missing_local_object_no_lazy_fetch: " + args[2])
        try:
            result = subprocess.run(self.argv(*args), input=input_bytes, capture_output=True,
                                    env=ENV, timeout=self.remaining_timeout(60), check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Unverified("git_unavailable: " + str(error)) from error
        if result.returncode:
            raise Unverified("git_data_read_failed: " + result.stderr.decode("utf-8", "replace")[-2000:])
        limit = MAX_OBJECT_BYTES if len(args) > 1 and args[:2] == ("cat-file", "blob") else MAX_GIT_METADATA_BYTES
        if len(result.stdout) > limit:
            raise Unverified("git_output_limit")
        return result.stdout

    def commit(self, sha):
        if not HEX40.fullmatch(sha or ""):
            raise Unverified("complete_commit_sha_required")
        if self.available_objects().get(sha, {}).get("kind") != "commit":
            raise Unverified("missing_local_commit_no_lazy_fetch: " + sha)
        if self.read("rev-parse", "--verify", sha + "^{commit}").decode().strip() != sha:
            raise Unverified("commit_identity_mismatch")
        raw = self.read("cat-file", "commit", sha)
        headers = raw.split(b"\n\n", 1)[0].splitlines()
        tree = next((line[5:].decode("ascii") for line in headers if line.startswith(b"tree ")), "")
        parents = [line[7:].decode("ascii") for line in headers if line.startswith(b"parent ")]
        if not HEX40.fullmatch(tree):
            raise Unverified("invalid_commit_tree")
        return {"sha": sha, "tree": tree, "parents": parents}

    def tree(self, sha):
        raw = self.read("ls-tree", "-r", "-t", "-z", "--full-tree", sha)
        rows = {}
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            metadata, raw_path = entry.split(b"\t", 1)
            mode, kind, oid = metadata.decode("ascii").split()
            try:
                path = raw_path.decode("utf-8")
            except UnicodeError as error:
                raise Unverified("non_utf8_tree_path") from error
            if not safe_relative(path):
                raise Unverified("unsafe_tree_path")
            if kind not in ("tree", "blob") or mode not in ("040000", "100644", "100755"):
                raise Unverified("linked_or_special_tree_entry: " + path)
            rows[path] = {"mode": mode, "kind": kind, "oid": oid}
        if len(rows) > MAX_ENTRIES:
            raise Unverified("tree_entry_limit")
        return rows


def reader_static_paths(tree):
    wanted = set(TOOLS["reader"]) | {READER, "公理層.md", "geometry-guide/公理層-白話.md", "tests/mutate.py"}
    wanted.update(path for path, row in tree.items() if row["kind"] == "blob"
                  and (path.startswith("geometry-guide/witness/") or path.endswith((".c", ".h", ".inc"))
                       or "/" not in path and path.endswith(".scene")))
    return sorted(path for path in wanted if path in tree and tree[path]["kind"] == "blob")


def reader_paths(git, tree):
    """Conservative reader inputs; never import candidate tools on the host.

    Keep all real C/header/include files, root scenes, reader inputs and the
    matrix's mutant-definition text. The quoted-include walk additionally keeps
    reachable files with other suffixes. Comments may add harmless extra files.
    """
    wanted = set(reader_static_paths(tree))
    pending, visited = ["current_geometry.c"], set()
    total = 0
    while pending:
        path = pending.pop()
        if path in visited or path not in tree or tree[path]["kind"] != "blob":
            continue
        visited.add(path)
        wanted.add(path)
        raw = git.read("cat-file", "blob", tree[path]["oid"])
        total += len(raw)
        if len(raw) > MAX_OBJECT_BYTES or total > MAX_SNAPSHOT_BYTES:
            raise Unverified("reader_include_closure_limit")
        text = re.sub(r"\\\r?\n", "", raw.decode("utf-8", "replace"))
        for line in text.splitlines():
            for quoted in re.finditer(r'(?="([^"\n]+)")', line):
                if re.search(r"#.*include", line[:quoted.start()]) is None:
                    continue
                relative = posixpath.normpath(posixpath.join(posixpath.dirname(path), quoted.group(1)))
                if safe_relative(relative) and relative in tree:
                    pending.append(relative)
    return sorted(path for path in wanted if path in tree and tree[path]["kind"] == "blob")


def fetch_blob_batch(git, oids, log_dir):
    """One bounded anonymous read from the fixed public repository.

    A fresh bare repository prevents source config, URL rewrites, hooks and
    credential helpers from controlling transport. Only validated object files
    return to the caller's cache; no remote configuration enters the container.
    """
    oids = sorted(set(oids))
    report = {"remote": FIXED_REMOTE, "anonymous": True, "requested_blob_count": len(oids),
              "status": "unverified", "commands": []}
    try:
        if not oids or len(oids) > MAX_FETCH_OIDS or any(not HEX40.fullmatch(oid) for oid in oids):
            raise Unverified("bounded_blob_fetch_oid_scope")
        origins = git.read("config", "--local", "--get-all", "remote.origin.url").decode().splitlines()
        if origins != [FIXED_REMOTE]:
            raise Unverified("untrusted_blob_remote")
        with tempfile.TemporaryDirectory(prefix="geometry-l3-fetch-") as temporary:
            staged = Path(temporary) / "objects.git"
            init = bounded_run(["git", "init", "--quiet", "--bare", str(staged)], timeout=git.remaining_timeout(3))
            if init["rc"] != 0 or init["timeout"] or init["truncated"]:
                raise Unverified("bounded_blob_fetch_init_failed")
            argv = ["git", "--git-dir", str(staged), "-c", "core.hooksPath=/dev/null",
                    "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                    "-c", "pack.threads=1", "-c", "gc.auto=0", "-c", "maintenance.auto=false",
                    "fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
                    FIXED_REMOTE, "--stdin"]
            fetched = bounded_run(argv, env=ENV, timeout=git.remaining_timeout(MAX_FETCH_SECONDS),
                                  input_bytes=("\n".join(oids) + "\n").encode("ascii"),
                                  watch_directory=staged / "objects", fetch_limits=True)
            command = {"argv": argv, **{key: fetched[key] for key in ("rc", "timeout", "truncated")}}
            for stream in ("stdout", "stderr"):
                filename = "blob-fetch." + stream
                (Path(log_dir) / filename).write_bytes(fetched[stream])
                command[stream] = {**digest(fetched[stream]), "path": filename}
            report["commands"].append(command)
            if fetched["rc"] != 0 or fetched["timeout"] or fetched["truncated"]:
                raise Unverified("bounded_blob_fetch_failed_or_exhausted")
            incoming = GitData(staged, deadline=git.deadline)
            available = incoming.available_objects()
            if any(available.get(oid, {}).get("kind") != "blob" for oid in oids):
                raise Unverified("fetched_blob_identity_or_type_mismatch")
            if (len(available) > MAX_FETCH_OIDS * 2
                    or sum(row["bytes"] for row in available.values()) > MAX_FETCH_RAW_BYTES
                    or any(available[oid]["bytes"] > MAX_OBJECT_BYTES for oid in oids)):
                raise Unverified("fetched_blob_size_budget")
            for oid in oids:
                raw = incoming.read("cat-file", "blob", oid)
                if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != oid:
                    raise Unverified("fetched_blob_digest_mismatch")
            files = []
            for path in (staged / "objects").rglob("*"):
                if path.is_symlink():
                    raise Unverified("fetched_object_link")
                if not path.is_file():
                    continue
                relative = path.relative_to(staged / "objects").as_posix()
                if (re.fullmatch(r"[0-9a-f]{2}/[0-9a-f]{38}", relative)
                        or re.fullmatch(r"pack/pack-[0-9a-f]{40}\.(?:pack|idx|rev|bitmap)", relative)):
                    files.append((path, relative))
            if sum(path.stat().st_size for path, _ in files) > MAX_FETCH_DISK_BYTES:
                raise Unverified("fetched_object_disk_budget")
            for path, relative in files:
                git.remaining_timeout(1)
                target = git.directory / "objects" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    if digest(target.read_bytes()) != digest(path.read_bytes()):
                        raise Unverified("fetched_object_collision")
                    continue
                temporary_target = target.with_name(target.name + ".l3-" + os.urandom(6).hex())
                try:
                    shutil.copyfile(path, temporary_target)
                    temporary_target.chmod(0o444)
                    temporary_target.replace(target)
                finally:
                    temporary_target.unlink(missing_ok=True)
            git._available = None
            if any(git.available_objects().get(oid, {}).get("kind") != "blob" for oid in oids):
                raise Unverified("fetched_object_import_incomplete")
            report.update(status="available", reason="one_fixed_remote_batch_verified",
                          fetched_blob_count=len(oids), fetched_blob_bytes=sum(available[oid]["bytes"] for oid in oids))
    except (Unverified, OSError, ValueError) as error:
        report["reason"] = str(error)
    return report


def hydrate_groups(git, trees, groups, log_dir, *, offline):
    missing_by_group, selected = {}, set()
    available = git.available_objects()
    for item in groups:
        paths = set(reader_static_paths(trees["merge"])) if item["id"] == "reader" else None
        required = {row["oid"] for tree in trees.values() for path, row in tree.items()
                    if row["kind"] == "blob" and (paths is None or path in paths)}
        missing = required - available.keys()
        if not missing:
            continue
        if offline:
            item.update(status="unverified", reason="offline_missing_required_blobs")
        elif len(selected | missing) > MAX_FETCH_OIDS:
            item.update(status="unverified", reason="bounded_blob_fetch_scope_exceeded")
        else:
            missing_by_group[item["id"]] = missing
            selected.update(missing)
    if not selected:
        return {"status": "not_needed", "offline": offline, "requested_blob_count": 0}
    report = fetch_blob_batch(git, selected, log_dir)
    if report["status"] != "available":
        for item in groups:
            if item["id"] in missing_by_group:
                item.update(status="unverified", reason=report["reason"])
    return report


def make_snapshot(git, commits, trees, destination, selected_paths=None):
    """Keep original commits/all trees; optionally omit non-reader blobs.

    Omitted blobs stay absent (never rewritten or replaced with empty files).
    The original merge tree ID remains, but a thin snapshot is not a complete
    repository checkout. A formal command needing an omitted file must fail.
    """
    objects = {item["sha"] for item in commits.values()} | {item["tree"] for item in commits.values()}
    selected = None if selected_paths is None else set(selected_paths)
    objects.update(row["oid"] for tree in trees.values() for path, row in tree.items()
                   if row["kind"] == "tree" or selected is None or path in selected)
    listing = ("\n".join(sorted(objects)) + "\n").encode("ascii")
    available = git.available_objects()
    total, observed = 0, set()
    for oid in sorted(objects):
        if oid not in available or available[oid]["kind"] not in ("blob", "tree", "commit"):
            raise Unverified("missing_snapshot_object_no_lazy_fetch: " + oid)
        size = available[oid]["bytes"]
        if size > MAX_OBJECT_BYTES:
            raise Unverified("snapshot_object_limit")
        total += size
        observed.add(oid)
    if observed != objects or total > MAX_SNAPSHOT_BYTES:
        raise Unverified("snapshot_total_limit_or_incomplete")
    path = Path(destination) / "objects.pack"
    with path.open("wb") as output:
        try:
            result = subprocess.run(git.argv("pack-objects", "--stdout", "--threads=1", "--window=0"),
                                    input=listing, stdout=output, stderr=subprocess.PIPE,
                                    env=ENV, timeout=git.remaining_timeout(30), check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Unverified("snapshot_pack_unavailable: " + str(error)) from error
    if result.returncode or path.stat().st_size > MAX_SNAPSHOT_BYTES:
        raise Unverified("snapshot_pack_failed_or_oversize")
    path.chmod(0o444)
    count = sum(row["kind"] == "blob" for row in trees["merge"].values())
    metadata = {"objects": len(objects), "uncompressed_bytes": total, "pack_bytes": path.stat().st_size,
                "history": "base/head/merge commits and original trees only; other history unavailable",
                "complete_blob_snapshot": selected is None,
                "snapshot_scope": "complete_three_trees" if selected is None else "reader_inputs_all_c_h_inc_and_include_closure",
                "selected_blob_count": count if selected is None else len(selected), "total_blob_count": count}
    if selected is not None:
        metadata.update(included_paths=sorted(selected), omitted_merge_blob_count=count - len(selected),
                        exclusions="all blobs outside the enumerated reader input list; no fabricated replacements")
    return metadata


def docker_argv(image, source, name):
    if not IMAGE.fullmatch(image or ""):
        raise Unverified("immutable_docker_image_required")
    source = str(Path(source).resolve())
    if any(ch in source for ch in ",\r\n"):
        raise Unverified("unsafe_mount_path")
    return ["docker", "run", "--rm", "--pull=never", "--name", name,
            "--network=none", "--read-only", "--user=65532:65532", "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true", "--pids-limit=128", "--ipc=none",
            "--memory=1024m", "--memory-swap=1024m", "--cpus=1",
            "--ulimit=nofile=256:256", "--ulimit=core=0", "--log-driver=none",
            "--tmpfs=/work:rw,noexec,nosuid,nodev,size=768m,mode=1777",
            "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777",
            "--mount", "type=bind,src=" + source + ",dst=/input,readonly",
            "--workdir=/work", "--entrypoint=/usr/bin/env", image, "-i",
            *(key + "=" + value for key, value in ENV.items()),
            "python3", "-I", "-B", "/input/driver.py", "--worker", "/input/plan.json"]


def fixed_group(group, changed):
    return {"id": group, "status": "not_applicable", "reason": "no_derived_change",
            "changed_paths": sorted(path for path in changed if group_for(path) == group),
            "commands": [], "tool_changes": [], "outputs": []}


def status_for(group, commands, outputs):
    if not commands or any(row["rc"] != 0 or row["timeout"] or row["truncated"] for row in commands):
        return "unverified", "official_command_failed_or_unavailable; no_authorship_conclusion"
    if group == "reader":
        if any(not row["equal"] for row in outputs):
            return "different", "rebuild_bytes_differ_from_merge_tree"
        return "reproduced", "three_reader_commands_passed_and_bytes_equal"
    if any(not row["equal"] for row in outputs):
        return "unverified", "check_command_modified_derived_input"
    return "validated", "existing_records_checked; not_regeneration_or_authorship_proof"


def consume_worker(plan, raw, log_dir):
    try:
        result = strict_json(raw)
    except (UnicodeError, ValueError) as error:
        raise Unverified("invalid_worker_json") from error
    identity = ("schema", "base", "head", "merge", "merge_tree", "tool_base", "group")
    if not isinstance(result, dict) or any(result.get(key) != plan[key] for key in identity):
        raise Unverified("worker_identity_mismatch")
    expected = command_plan(plan["group"], plan["base"])
    rows = result.get("commands")
    if not isinstance(rows, list) or len(rows) != len(expected):
        raise Unverified("worker_command_coverage")
    clean = []
    for index, (row, argv) in enumerate(zip(rows, expected)):
        if (not isinstance(row, dict) or row.get("argv") != argv
                or type(row.get("rc")) not in (int, type(None))
                or type(row.get("timeout")) is not bool or type(row.get("truncated")) is not bool):
            raise Unverified("worker_command_mismatch")
        entry = {key: row[key] for key in ("argv", "rc", "timeout", "truncated")}
        for stream in ("stdout", "stderr"):
            try:
                data = base64.b64decode(row[stream + "_base64"], validate=True)
            except (KeyError, ValueError, TypeError) as error:
                raise Unverified("worker_log_encoding") from error
            if len(data) > MAX_LOG_BYTES or digest(data) != row.get(stream):
                raise Unverified("worker_log_identity")
            name = plan["group"] + "." + str(index + 1) + "." + stream
            (log_dir / name).write_bytes(data)
            entry[stream] = {**digest(data), "path": name, "complete": not row["truncated"]}
            entry[stream + "_sha256"] = digest(data)["sha256"]
        clean.append(entry)
    outputs = result.get("outputs")
    if (not isinstance(outputs, list)
            or any(not isinstance(row, dict) or set(row) != {"path", "before", "after", "equal"} for row in outputs)
            or [row["path"] for row in outputs] != plan["outputs"]):
        raise Unverified("worker_output_coverage")
    for row in outputs:
        for label in ("before", "after"):
            value = row.get(label)
            if value is not None and (not isinstance(value, dict) or set(value) != {"bytes", "sha256"}
                    or type(value["bytes"]) is not int or value["bytes"] < 0
                    or not re.fullmatch(r"[0-9a-f]{64}", str(value["sha256"]))):
                raise Unverified("worker_output_identity")
        if type(row.get("equal")) is not bool or row["equal"] != (row["before"] == row["after"]):
            raise Unverified("worker_byte_comparison_mismatch")
        if row["before"] != plan["before"][row["path"]]:
            raise Unverified("worker_input_not_merge_tree_bytes")
    return clean, outputs


def probe(repo, base, head, merge, image, log_dir, *, offline=False):
    started = time.monotonic()
    deadline = started + TOTAL_CONTAINER_TIMEOUT
    report = {"schema": SCHEMA, "base": base, "head": head, "merge": merge, "merge_tree": None,
              "tool_base": base, "formal_gate": False, "authorship_proven": False,
              "groups": [], "limitations": ["new_native_cost_origins_need_online_formal_verification",
                  "evidence_checks_do_not_rerun_executions_or_reverify_absent_binaries",
                  "tool_changes_are_unverified_instead_of_using_candidate_verifiers"]}
    log_dir = Path(log_dir).resolve()
    log_dir.mkdir(parents=True, exist_ok=True)
    try:
        git = GitData(repo, deadline=started + PREFLIGHT_TIMEOUT)
        if git.read("rev-parse", "--is-bare-repository").strip() != b"true":
            raise Unverified("bare_git_repository_required")
        commits = {label: git.commit(sha) for label, sha in (("base", base), ("head", head), ("merge", merge))}
        report["merge_tree"] = commits["merge"]["tree"]
        if commits["merge"]["parents"] != [base, head]:
            raise Unverified("test_merge_parents_do_not_match_base_and_head")
        trees = {label: git.tree(sha) for label, sha in (("base", base), ("head", head), ("merge", merge))}
        changed = sorted(path for path in trees["base"].keys() | trees["merge"].keys()
                         if trees["base"].get(path) != trees["merge"].get(path)
                         and (trees["base"].get(path) or trees["merge"].get(path))["kind"] != "tree")
        report["groups"] = [fixed_group(group, changed) for group in TOOLS]
        eligible, runnable = [], []
        for item in report["groups"]:
            if not item["changed_paths"]:
                continue
            group = item["id"]
            item["tool_changes"] = [{"path": path, "base": trees["base"].get(path),
                                     "merge": trees["merge"].get(path)}
                                    for path in changed if guarded_tool(group, path)
                                    or any(tree.get(path, {}).get("mode") == "100755" for tree in trees.values())]
            absent = [path for path in TOOLS[group] if path not in trees["base"] or path not in trees["merge"]]
            if item["tool_changes"] or absent:
                item.update(status="unverified", reason="trusted_tool_closure_changed_or_missing", missing_tools=absent)
            else:
                eligible.append(item)
        report["blob_fetch"] = hydrate_groups(git, trees, eligible, log_dir, offline=offline)
        for item in eligible:
            if item["status"] == "unverified":
                continue
            try:
                # Check executable template bytes only after bounded acquisition;
                # metadata-only partial clones otherwise cannot reach Docker.
                if item["id"] == "reader" and READER in trees["base"] and READER in trees["merge"]:
                    before_code = reader_code_identity(git.read("cat-file", "blob", trees["base"][READER]["oid"]))
                    after_code = reader_code_identity(git.read("cat-file", "blob", trees["merge"][READER]["oid"]))
                    if before_code != after_code:
                        item["tool_changes"].append({"path": READER, "base": before_code, "merge": after_code,
                                                     "reason": "embedded_executable_script_changed"})
            except (Unverified, OSError, ValueError) as error:
                item.update(status="unverified", reason=str(error))
                continue
            if item["tool_changes"]:
                item.update(status="unverified", reason="trusted_tool_closure_changed_or_missing")
            elif not IMAGE.fullmatch(image or ""):
                item.update(status="unverified", reason="immutable_docker_image_unavailable")
            else:
                runnable.append(item)
        if not runnable:
            return report
        git.deadline = deadline
        with tempfile.TemporaryDirectory(prefix="geometry-l3-probe-") as temporary:
            Path(temporary).chmod(0o755)
            for item in runnable:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    item.update(status="unverified", reason="total_probe_container_time_budget_exhausted")
                    continue
                source = Path(temporary) / item["id"]
                source.mkdir(mode=0o755)
                try:
                    included = reader_paths(git, trees["merge"]) if item["id"] == "reader" else None
                    item["snapshot"] = make_snapshot(git, commits, trees, source, included)
                except (Unverified, OSError, ValueError) as error:
                    item.update(status="unverified", reason="snapshot_unavailable: " + str(error))
                    continue
                shutil.copyfile(Path(__file__).resolve(), source / "driver.py")
                (source / "driver.py").chmod(0o444)
                plan = {key: report[key] for key in ("schema", "base", "head", "merge", "merge_tree", "tool_base")}
                plan.update(group=item["id"], outputs=[READER] if item["id"] == "reader" else item["changed_paths"])
                plan["included_paths"] = included
                plan["before"] = {path: digest(git.read("cat-file", "blob", trees["merge"][path]["oid"]))
                                  if path in trees["merge"] else None for path in plan["outputs"]}
                (source / "plan.json").unlink(missing_ok=True)
                (source / "plan.json").write_bytes(json_bytes(plan))
                (source / "plan.json").chmod(0o444)
                name = "geometry-l3-" + os.urandom(10).hex()
                argv = docker_argv(image, source, name)
                remaining = deadline - time.monotonic() - 5
                if remaining <= 0:
                    item.update(status="unverified", reason="total_probe_container_time_budget_exhausted")
                    continue
                result = bounded_run(argv, timeout=min(CONTAINER_TIMEOUT, remaining), limit=MAX_DOCKER_BYTES)
                # Killing the docker client does not necessarily stop its container.
                if result["timeout"] or result["truncated"]:
                    bounded_run(["docker", "rm", "-f", name], timeout=20)
                item["container"] = {"image": image, "rc": result["rc"], "timeout": result["timeout"],
                                     "truncated": result["truncated"], "stdout": digest(result["stdout"]),
                                     "stderr": digest(result["stderr"])}
                for stream in ("stdout", "stderr"):
                    filename = item["id"] + ".container." + stream
                    (log_dir / filename).write_bytes(result[stream])
                    item["container"][stream]["path"] = filename
                if result["rc"] != 0 or result["timeout"] or result["truncated"]:
                    item.update(status="unverified", reason="container_unavailable_or_failed")
                    continue
                try:
                    commands, outputs = consume_worker(plan, result["stdout"], log_dir)
                    item["commands"], item["outputs"] = commands, outputs
                    item["status"], item["reason"] = status_for(item["id"], commands, outputs)
                except Unverified as error:
                    item.update(status="unverified", reason=str(error))
    except (Unverified, OSError, ValueError) as error:
        report["error"] = str(error)
        if not report["groups"]:
            report["groups"] = [fixed_group(group, []) for group in TOOLS]
            for item in report["groups"]:
                item.update(status="unverified", reason=str(error))
        else:
            for item in report["groups"]:
                if item["changed_paths"] and item["status"] in ("not_applicable", "unverified"):
                    item.update(status="unverified", reason=str(error))
    return report


def restore_snapshot(plan, root, pack):
    root.mkdir(parents=True)
    init = bounded_run(["git", "init", "--quiet", str(root)], timeout=30)
    if init["rc"] != 0:
        raise Unverified("isolated_git_init_failed")
    git_dir = root / ".git"
    with pack.open("rb") as data:
        imported = subprocess.run(["git", "--git-dir", str(git_dir), "index-pack", "--stdin"],
                                  stdin=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  env=ENV, timeout=120, check=False)
    if imported.returncode:
        raise Unverified("isolated_pack_import_failed")
    (git_dir / "HEAD").write_text(plan["merge"] + "\n", encoding="ascii")
    (git_dir / "shallow").write_text(plan["base"] + "\n" + plan["head"] + "\n", encoding="ascii")
    git = GitData(git_dir)
    actual = git.commit(plan["merge"])
    if actual["tree"] != plan["merge_tree"] or actual["parents"] != [plan["base"], plan["head"]]:
        raise Unverified("isolated_merge_identity_mismatch")
    # cat-file writes original blobs: no attributes, CRLF filters, hooks, or
    # archive export-ignore/export-subst can alter the represented merge tree.
    for path, row in git.tree(plan["merge"]).items():
        if row["kind"] != "blob" or plan.get("included_paths") is not None and path not in plan["included_paths"]:
            continue
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(git.read("cat-file", "blob", row["oid"]))
        target.chmod(0o755 if row["mode"] == "100755" else 0o644)
    git.read("read-tree", plan["merge"])


def ordinary_bytes(root, relative):
    if not safe_relative(relative):
        raise Unverified("invalid_output_path")
    path = root
    for part in relative.split("/"):
        path = path / part
        if path.is_symlink():
            raise Unverified("output_linked")
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > MAX_OBJECT_BYTES:
        raise Unverified("output_not_regular_or_oversize")
    return path.read_bytes()


def worker(plan_path):
    """Private container entry point; all candidate execution stays here."""
    if (os.getuid() != 65532 or not Path("/.dockerenv").is_file()
            or Path(plan_path) != Path("/input/plan.json")
            or not os.statvfs("/").f_flag & os.ST_RDONLY
            or not os.statvfs("/input").f_flag & os.ST_RDONLY):
        raise Unverified("private_worker_requires_readonly_nonroot_docker")
    plan = strict_json(Path(plan_path).read_bytes())
    if (plan.get("schema") != SCHEMA or plan.get("group") not in TOOLS
            or any(not HEX40.fullmatch(plan.get(key, "")) for key in ("base", "head", "merge", "merge_tree", "tool_base"))
            or plan["tool_base"] != plan["base"] or not isinstance(plan.get("outputs"), list)
            or any(not safe_relative(path) or group_for(path) != plan["group"] for path in plan["outputs"])):
        raise Unverified("invalid_internal_plan")
    root = Path("/work/repo")
    restore_snapshot(plan, root, Path("/input/objects.pack"))
    before = {path: ordinary_bytes(root, path) for path in plan["outputs"]}
    if {path: None if raw is None else digest(raw) for path, raw in before.items()} != plan.get("before"):
        raise Unverified("isolated_inputs_differ_from_merge_tree")
    result = {key: plan[key] for key in ("schema", "base", "head", "merge", "merge_tree", "tool_base", "group")}
    result["commands"] = []
    for argv in command_plan(plan["group"], plan["base"]):
        command = bounded_run(argv, cwd=root)
        row = {key: command[key] for key in ("rc", "timeout", "truncated")}
        row["argv"] = argv
        for stream in ("stdout", "stderr"):
            row[stream] = digest(command[stream])
            row[stream + "_base64"] = base64.b64encode(command[stream]).decode("ascii")
        result["commands"].append(row)
    result["outputs"] = []
    for path in plan["outputs"]:
        after = ordinary_bytes(root, path)
        result["outputs"].append({"path": path, "before": None if before[path] is None else digest(before[path]),
                                  "after": None if after is None else digest(after), "equal": before[path] == after})
    sys.stdout.buffer.write(json_bytes(result))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--merge")
    parser.add_argument("--image", default="")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--log-dir", type=Path)
    parser.add_argument("--offline", action="store_true", help="Only existing local objects; never fetch missing blobs")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.worker:
        try:
            return worker(args.worker)
        except (Unverified, OSError, ValueError, subprocess.TimeoutExpired) as error:
            print("MERGE_READINESS_PROBE_UNVERIFIED: " + str(error), file=sys.stderr)
            return 1
    if any(getattr(args, key) is None for key in ("repo", "base", "head", "merge", "report", "log_dir")):
        parser.error("--repo/--base/--head/--merge/--report/--log-dir are required")
    report = probe(args.repo, args.base, args.head, args.merge, args.image, args.log_dir, offline=args.offline)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_bytes(json_bytes(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
