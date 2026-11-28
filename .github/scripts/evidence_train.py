"""Assemble pinned PR prefixes in an independent Git repository.

This is a local preparation tool, not merge approval.  Source conflicts are
refused; immutable evidence is unioned byte-for-byte after trusted migration.
Each prefix invokes the trusted original-judge adapter in a new process.  A
stale prefix remains stale even when the last prefix has applicable receipts.

Only the final directory rename publishes an output.  Stale/unrun evidence is
an honest successful plan, while source conflicts, malformed evidence and
ambiguous/bad applicable candidates publish nothing.  No remote is contacted
by this tool and no source repository ref, index or object is written.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
RECORDS_TOOL = HERE / "evidence_records.py"
ARCHITECTURE_TOOL = HERE / "evidence_architecture.py"
EVIDENCE = ".github/evidence/"
MUTATIONS = EVIDENCE + "mutations/"
PLAN_SCHEMA = "geometry-mutation-record-plan/2"
TRAIN_SCHEMA = "geometry-evidence-train/1"
GOOD = {"killed", "crashed", "equivalent", "retired"}
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
SHA64 = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")
MAX_EVIDENCE_BYTES = 256 * 1024 * 1024


class TrainError(ValueError):
    pass


def require(condition, code, message):
    if not condition:
        raise TrainError(code + ": " + message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def decoded(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "JSON", "duplicate key " + repr(key))
            result[key] = value
        return result

    def invalid(value):
        raise TrainError("JSON: non-finite number " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def safe_relative(value):
    require(isinstance(value, str) and bool(value), "PATH", "empty/non-text path")
    parts = value.split("/")
    require(not value.startswith("/") and "\\" not in value and ":" not in value
            and all(ord(c) >= 32 and ord(c) != 127 for c in value)
            and all(part not in ("", ".", "..") and part.casefold() != ".git" for part in parts),
            "PATH", "unsafe repository path " + repr(value))
    return value


def no_symlinks(path):
    path = Path(os.path.abspath(path))
    for item in (*reversed(path.parents), path):
        require(not item.is_symlink(), "SYMLINK", "linked path " + str(item))
    return path


def environment():
    # Caller Git state, global hooks/drivers/filters and alternate ODBs must not
    # change either the merge or the allegedly independent output repository.
    result = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    result.update({
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_AUTHOR_NAME": "Geometry evidence train",
        "GIT_AUTHOR_EMAIL": "evidence-train@example.invalid",
        "GIT_COMMITTER_NAME": "Geometry evidence train",
        "GIT_COMMITTER_EMAIL": "evidence-train@example.invalid",
        "GIT_AUTHOR_DATE": "2000-01-01T00:00:00+00:00",
        "GIT_COMMITTER_DATE": "2000-01-01T00:00:00+00:00",
        "PYTHONDONTWRITEBYTECODE": "1",
    })
    return result


def git(root, *args, input=None, check=True, index=None):
    env = environment()
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=" + os.devnull,
         "-c", "core.attributesFile=" + os.devnull,
         "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false",
         "-c", "protocol.file.allow=always", "-c", "protocol.ext.allow=never", *args],
        cwd=root, input=input, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=env, timeout=600)
    if check:
        require(result.returncode == 0, "GIT",
                result.stderr.decode("utf-8", errors="replace").strip()
                or result.stdout.decode("utf-8", errors="replace").strip())
    return result


def git_text(root, *args, **kwargs):
    return git(root, *args, **kwargs).stdout.decode("utf-8").strip()


def tree_entries(root, revision, prefix=None):
    args = ["ls-tree", "-r", "-z", revision]
    if prefix is not None:
        args += ["--", prefix]
    result, folded = {}, {}
    for item in git(root, *args).stdout.split(b"\0"):
        if not item:
            continue
        metadata, raw_path = item.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split(" ")
        path = safe_relative(raw_path.decode("utf-8"))
        require(mode in ("100644", "100755") and kind == "blob",
                "TREE_MODE", path + ": only regular files are supported")
        require(path.casefold() not in folded or folded[path.casefold()] == path,
                "PATH_CASE_COLLISION", path)
        folded[path.casefold()] = path
        result[path] = (mode, oid)
    return result


def blob(root, oid):
    return git(root, "cat-file", "blob", oid).stdout


def preflight_tree(root, revision):
    entries = tree_entries(root, revision)
    for path, (_, oid) in entries.items():
        if path.rsplit("/", 1)[-1] != ".gitattributes":
            continue
        for line in blob(root, oid).decode("utf-8").splitlines():
            if line.lstrip().startswith("#"):
                continue
            attributes = line.split()[1:]
            require(not any(token.startswith(("merge=", "filter=", "working-tree-encoding="))
                            for token in attributes), "ATTRIBUTES",
                    path + ": custom merge/filter/encoding attributes need separate review")
    return entries


def write_regular(path, raw):
    path = no_symlinks(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not path.exists() or path.is_file(), "PATH", "not a regular file " + str(path))
    with path.open("wb") as stream:
        stream.write(raw)


def verify_cas(path, raw):
    """Check named immutable bytes, including objects not selected by the judge."""
    require(len(raw) <= MAX_EVIDENCE_BYTES, "EVIDENCE_SIZE", path)
    match = re.fullmatch(re.escape(MUTATIONS) + r"(objects|origins)/([0-9a-f]{64})\.json", path)
    if match:
        require(digest(raw) == match[2], "CAS_HASH", path)
    match = re.fullmatch(re.escape(MUTATIONS) + r"candidates/([^/]+)/([0-9a-f]{64})/([0-9a-f]{64})\.json", path)
    if match:
        require(ID.fullmatch(match[1]) is not None and digest(raw) == match[3],
                "CAS_HASH", path)
    match = re.fullmatch(re.escape(MUTATIONS) + r"ledgers/([0-9a-f]{64})\.json\.gz", path)
    if match:
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                original = stream.read(MAX_EVIDENCE_BYTES + 1)
        except (OSError, EOFError) as error:
            raise TrainError("CAS_GZIP: " + path) from error
        require(len(original) <= MAX_EVIDENCE_BYTES and digest(original) == match[1],
                "CAS_HASH", path)


def run_adapter(tool, mode, root, store=None):
    tool = no_symlinks(tool)
    require(tool.is_file(), "TRUSTED_TOOL", "missing adapter " + str(tool))
    command = [sys.executable, "-B", str(tool), mode, "--root", str(root)]
    if store is not None:
        command += ["--store", str(store)]
    process = subprocess.run(command, cwd=root, env=environment(),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    return process


def trusted_tool_hashes():
    result = {}
    for label, path in (("train", Path(__file__)), ("mutation_records", RECORDS_TOOL),
                        ("architecture", ARCHITECTURE_TOOL)):
        path = no_symlinks(path)
        require(path.is_file(), "TRUSTED_TOOL", "missing adapter " + str(path))
        result[label] = digest(path.read_bytes())
    return result


def adapter_json(process, description):
    require(process.returncode == 0, "ADAPTER", description + ": "
            + process.stderr.decode("utf-8", errors="replace").strip())
    try:
        result = decoded(process.stdout)
    except (ValueError, UnicodeError) as error:
        raise TrainError("ADAPTER_JSON: " + description + ": " + str(error)) from error
    require(isinstance(result, dict), "ADAPTER_JSON", description + ": expected object")
    return result


def assert_clean(root, expected_head):
    require(git_text(root, "rev-parse", "HEAD") == expected_head
            and git(root, "diff", "--quiet", "HEAD", "--", check=False).returncode == 0
            and not git(root, "ls-files", "--others", "-z").stdout,
            "ADAPTER_MUTATION", "read-only adapter changed HEAD, source files or untracked inputs")


def migrated_snapshot(root, entries, directory):
    # Migration reads the clean, fixed-main checkout and the original snapshot
    # store.  It validates seals/origins without treating stale inputs as fresh.
    directory.mkdir()
    snapshot = {}
    for path, (_, oid) in entries.items():
        if not path.startswith(EVIDENCE):
            continue
        raw = blob(root, oid)
        verify_cas(path, raw)
        snapshot[path] = raw
        write_regular(directory / path, raw)
    store = directory / MUTATIONS
    adapter_json(run_adapter(RECORDS_TOOL, "migrate", root, store), "mutation migration")
    for path in list(snapshot):
        if path.startswith(MUTATIONS):
            del snapshot[path]
    require(store.is_dir(), "STORE", "migration did not retain the mutation store")
    for path in sorted(store.rglob("*")):
        no_symlinks(path)
        if path.is_dir():
            continue
        require(path.is_file(), "STORE", "non-regular migrated evidence")
        relative = safe_relative(path.relative_to(directory).as_posix())
        raw = path.read_bytes()
        verify_cas(relative, raw)
        snapshot[relative] = raw
    return snapshot


def union_snapshot(current, incoming, owners, owner):
    for path, raw in incoming.items():
        require(path not in current or current[path] == raw,
                "IMMUTABLE_COLLISION", path + ": different bytes from " + owner)
        current[path] = raw
        owners.setdefault(path, [])
        if owner not in owners[path]:
            owners[path].append(owner)


def overlay_tree(root, tree, evidence, stage):
    index = stage / "overlay.index"
    index.unlink(missing_ok=True)
    git(root, "read-tree", tree, index=index)
    old = tree_entries(root, tree, ".github/evidence")
    if old:
        git(root, "update-index", "--force-remove", "-z", "--stdin",
            input=b"".join(path.encode() + b"\0" for path in old), index=index)
    directory = stage / "union"
    names = sorted(evidence)
    paths = []
    for name in names:
        path = directory / name
        write_regular(path, evidence[name])
        paths.append(path)
    if paths:
        raw_paths = "".join(str(path) + "\n" for path in paths).encode()
        oids = git(root, "hash-object", "-w", "--stdin-paths", input=raw_paths).stdout.decode().splitlines()
        require(len(oids) == len(names) and all(SHA40.fullmatch(oid) for oid in oids),
                "GIT", "incomplete evidence object import")
        info = b"".join(("100644 " + oid + "\t" + name).encode() + b"\0"
                        for name, oid in zip(names, oids))
        git(root, "update-index", "-z", "--index-info", input=info, index=index)
    return git_text(root, "write-tree", index=index)


def merge_source(root, previous, head):
    process = git(root, "merge-tree", "--write-tree", "--name-only", "-z",
                  "--no-messages", previous, head, check=False)
    require(process.returncode in (0, 1), "GIT_MERGE",
            process.stderr.decode("utf-8", errors="replace"))
    fields = process.stdout.split(b"\0")
    tree = fields[0].decode("ascii").strip()
    require(SHA40.fullmatch(tree), "GIT_MERGE", "missing merged tree")
    conflicts = [safe_relative(value.decode("utf-8")) for value in fields[1:] if value]
    require(process.returncode == 0 or bool(conflicts), "GIT_MERGE", "unclassified merge conflict")
    source = [path for path in conflicts if not path.startswith(EVIDENCE)]
    require(not source, "SOURCE_CONFLICT", ", ".join(source))
    return tree, conflicts


def check_plan(root, head, tree):
    result = adapter_json(run_adapter(RECORDS_TOOL, "plan", root), "prefix mutation plan")
    require(result.get("schema") == PLAN_SCHEMA and result.get("integrity_ok") is True,
            "PLAN_SCHEMA", "unverified mutation plan")
    require(result.get("head") == head and result.get("tree") == tree,
            "STATUS_BINDING", "mutation plan belongs to another prefix")
    ids, records = result.get("current_ids"), result.get("records")
    require(isinstance(ids, list) and all(isinstance(rid, str) and ID.fullmatch(rid) for rid in ids)
            and len(set(ids)) == len(ids) and isinstance(records, dict) and set(records) == set(ids),
            "PLAN_COVERAGE", "current mutation IDs/table differ")
    rerun, blocked = [], []
    for rid in ids:
        record = records[rid]
        require(isinstance(record, dict), "PLAN_RECORD", rid)
        verdict = record.get("verdict")
        if verdict in ("stale", "unrun"):
            rerun.append(rid)
        elif verdict not in GOOD:
            blocked.append(rid)
    require(isinstance(result.get("rerun_ids"), list) and sorted(result["rerun_ids"]) == sorted(rerun)
            and isinstance(result.get("blocking_ids"), list)
            and sorted(result["blocking_ids"]) == sorted(blocked),
            "PLAN_COVERAGE", "rerun/blocking table differs")
    require(type(result.get("strict_exit")) is int and result["strict_exit"] in (0, 1, 2)
            and (result["strict_exit"] == 0) == (not rerun and not blocked)
            and result.get("binary_bytes_reverified") is False,
            "PLAN_EXIT", "plan does not match its strict result or verification scope")
    require(not blocked, "MUTATION_BLOCKED", ", ".join(blocked))
    return result


def check_architecture(root):
    process = run_adapter(ARCHITECTURE_TOOL, "check", root)
    if process.returncode == 0:
        result = adapter_json(process, "prefix architecture check")
        require(result.get("ok") is True, "ARCHITECTURE", "successful check did not report ok")
        return result
    try:
        result = decoded(process.stderr)
    except (ValueError, UnicodeError) as error:
        raise TrainError("ARCHITECTURE: " + process.stderr.decode("utf-8", errors="replace")) from error
    require(isinstance(result, dict) and result.get("ok") is False and result.get("error") == "STALE",
            "ARCHITECTURE", str(result))
    return {**result, "rerun_required": True}


def review_text(report):
    lines = ["# 組車候選追溯", "", "固定 main：" + report["main"], "",
             "本檔是組車與 freshness 紀錄。每個前綴仍需獨立終審，沒有可合併結論。", "",
             "| 前綴 | 本站 PR／固定 head | 候選 head | 候選 tree | 須重跑突變 | 架構 |",
             "|---|---|---|---|---|---|"]
    for row in report["prefixes"]:
        rerun = ", ".join(row["mutations"]["rerun_ids"]) or "無"
        architecture = "fresh" if row["architecture"].get("ok") else "須重跑"
        lines.append("| " + " | ".join((str(row["index"]),
                     "#" + str(row["pr"]) + " " + row["pr_head"], row["head"], row["tree"],
                     rerun, architecture)) + " |")
    lines += ["", "每站收據只來自固定 main 與該站以前的成員；末站結果不替前綴背書。",
              "原始 execution head、origin、ledger 與候選引用保留於各站 JSON，未重新封印。",
              "", "## 未驗", "",
              "本工具沒有重跑突變、重新核驗完整歷史 binary bytes、native／browser／canvas、"
              "成本或 slot proof，也沒有核對 GitHub checks、阻擋留言或終審狀態。",
              "須重跑清單只表示來源過期／未跑；通過 freshness 仍不等於可合併。", ""]
    return "\n".join(lines)


def _publish(stage, destination):
    # The exclusive sibling lock is held by assemble.  A destination is never
    # replaced.  Before this rename any failure leaves no published candidate.
    require(not destination.exists() and not destination.is_symlink(),
            "DESTINATION", "output already exists")
    for root, dirs, files in os.walk(stage):
        for name in files:
            path = no_symlinks(Path(root) / name)
            with path.open("rb") as stream:
                os.fsync(stream.fileno())
    os.rename(stage, destination)  # publication commit point
    try:
        descriptor = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except OSError as error:
        # A post-rename error must never be reported as "published nothing".
        return {"published": True, "parent_directory_synced": False,
                "publication_warning": str(error)}
    return {"published": True, "parent_directory_synced": True}


def assemble(repo, main, prs, output=None):
    repo = no_symlinks(repo)
    require(repo.is_dir(), "REPOSITORY", "missing source repository")
    require(isinstance(main, str) and SHA40.fullmatch(main), "INPUT", "main needs a full commit SHA")
    require(isinstance(prs, (list, tuple)) and bool(prs), "INPUT", "at least one PR is required")
    require(all(isinstance(row, (list, tuple)) and len(row) == 2
                and type(row[0]) is int and row[0] > 0
                and isinstance(row[1], str) and SHA40.fullmatch(row[1]) for row in prs),
            "INPUT", "PR entries require positive numbers and full commit SHAs")
    require(len({row[0] for row in prs}) == len(prs)
            and len({row[1] for row in prs}) == len(prs), "INPUT", "duplicate PR or head")
    validators = trusted_tool_hashes()
    destination, lock, stage, published_result = None, None, None, None
    lock_owned = False
    try:
        if output is not None:
            destination = no_symlinks(output)
            require(destination.parent.is_dir() and not destination.exists()
                    and not destination.is_symlink(), "DESTINATION", "output must be a new directory")
            require(not destination.is_relative_to(repo), "DESTINATION", "output must be outside source repository")
            lock = destination.parent / ("." + destination.name + ".lock")
            try:
                descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError as error:
                raise TrainError("DESTINATION_LOCK: another publisher owns this output") from error
            os.close(descriptor)
            lock_owned = True
            stage = Path(tempfile.mkdtemp(prefix="." + destination.name + ".stage-",
                                          dir=destination.parent))
        else:
            stage = Path(tempfile.mkdtemp(prefix="geometry-evidence-train-"))
        work = stage / "repo"
        work.mkdir()
        git(work, "init", "-q")
        # Local fetch transfers objects, without shared objects, alternates or
        # copying the source config/hooks/dirty index/working-tree content.
        revisions = list(dict.fromkeys([main, *(row[1] for row in prs)]))
        git(work, "fetch", "-q", "--no-tags", "--no-write-fetch-head", str(repo), *revisions)
        entries = {}
        for revision in revisions:
            require(git_text(work, "cat-file", "-t", revision) == "commit",
                    "INPUT", "not a commit: " + revision)
            entries[revision] = preflight_tree(work, revision)
        git(work, "checkout", "-q", "--detach", main)
        snapshots = {}
        original_bytes = {}
        for index, revision in enumerate(revisions):
            folder = stage / ("incoming-" + str(index))
            snapshot = migrated_snapshot(work, entries[revision], folder)
            # The stores share most immutable bytes.  Keep one checked copy in
            # memory and only one on-disk migration staging area at a time.
            for path, raw in snapshot.items():
                key = digest(raw)
                require(key not in original_bytes or original_bytes[key] == raw,
                        "HASH_COLLISION", path)
                original_bytes.setdefault(key, raw)
                snapshot[path] = original_bytes[key]
            snapshots[revision] = snapshot
            shutil.rmtree(folder)
            assert_clean(work, main)
        current, owners = {}, {}
        union_snapshot(current, snapshots[main], owners, main)
        previous, prefixes = main, []
        for index, (pr, head) in enumerate(prs, 1):
            union_snapshot(current, snapshots[head], owners, head)
            merged, evidence_conflicts = merge_source(work, previous, head)
            tree = overlay_tree(work, merged, current, stage)
            # Individually valid tips may create an unsafe combined tree,
            # e.g. distinct PRs add names which collide on a case-folding FS.
            preflight_tree(work, tree)
            parents = list(dict.fromkeys((previous, head)))
            arguments = ["commit-tree", tree]
            for parent in parents:
                arguments += ["-p", parent]
            message = encoded({"kind": "unreviewed evidence train prefix", "main": main,
                               "members": [{"pr": n, "head": h} for n, h in prs[:index]]})
            commit = git_text(work, *arguments, input=message)
            git(work, "checkout", "-q", "--detach", commit)
            mutations = check_plan(work, commit, tree)
            architecture = check_architecture(work)
            assert_clean(work, commit)
            require(trusted_tool_hashes() == validators, "TRUSTED_TOOL_CHANGED",
                    "validator bytes changed during assembly")
            prefix = {"index": index, "pr": pr, "pr_head": head, "main": main,
                      "members": [{"pr": n, "head": h} for n, h in prs[:index]],
                      "head": commit, "tree": tree, "parents": parents,
                      "evidence_conflict_paths_replaced_by_union": evidence_conflicts,
                      "mutations": mutations, "architecture": architecture,
                      "validator_sha256": validators,
                      "review_required": True, "merge_ready": False,
                      "evidence": [{"path": path, "bytes": len(raw), "sha256": digest(raw),
                                    "heads": owners[path][:]} for path, raw in sorted(current.items())]}
            prefixes.append(prefix)
            write_regular(stage / "prefixes" / ("%03d.json" % index), encoded(prefix))
            previous = commit
        report = {"schema": TRAIN_SCHEMA, "main": main,
                  "members": [{"pr": n, "head": h} for n, h in prs],
                  "git_version": git_text(work, "--version"), "prefixes": prefixes,
                  "validator_sha256": validators,
                  "final_head": previous, "final_tree": prefixes[-1]["tree"],
                  "merge_ready": False, "review_required": True,
                  "binary_bytes_reverified": False}
        write_regular(stage / "train.json", encoded(report))
        write_regular(stage / "review.md", review_text(report).encode("utf-8"))
        for path in stage.glob("incoming-*"):
            shutil.rmtree(path)
        shutil.rmtree(stage / "union", ignore_errors=True)
        (stage / "overlay.index").unlink(missing_ok=True)
        if destination is None:
            return {**report, "published": False}
        publication = _publish(stage, destination)
        stage = None
        published_result = {**report, **publication, "output": str(destination)}
        return published_result
    finally:
        if stage is not None:
            shutil.rmtree(stage, ignore_errors=True)
        if lock_owned:
            try:
                lock.unlink(missing_ok=True)
            except OSError as error:
                if published_result is None:
                    raise
                # The directory was already renamed into place.  Report the
                # remaining owned lock without changing publication truth.
                published_result["cleanup_warning"] = "publication lock cleanup failed: " + str(error)


def parse_pr(value):
    match = re.fullmatch(r"([1-9][0-9]*)=([0-9a-f]{40})", value)
    if match is None:
        raise argparse.ArgumentTypeError("expected PR_NUMBER=FULL_40_CHARACTER_SHA")
    return int(match[1]), match[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--main", required=True)
    parser.add_argument("--pr", type=parse_pr, action="append", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = assemble(args.repo, args.main, args.pr, args.output)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(json.dumps({"ok": False, "published": False, "error": str(error)},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
