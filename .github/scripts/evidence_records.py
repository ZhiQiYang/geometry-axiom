"""Keep mutation receipts in the repository without rewriting the frozen ledger.

The Git ledger is an immutable migration seed. Legacy per-ID references coexist
with v2 immutable candidates indexed by recorded input identity. The original
mutation judge decides freshness; this module never narrows its dependency
closure, edits a receipt, computes a replacement record seal, or claims to
reverify absent binary bytes. Storage migration alone is not Y5's read tracing.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zlib


ROOT = Path(__file__).resolve().parents[2]
STORE = Path(".github/evidence/mutations")
SEED_PATH = "tests/mutants_results.json"
FROZEN_SEED = {
    "schema": "geometry-mutation-record-seed/1",
    "base": "fd96b8bf7094bd57e74e3226aeba1f24a73b74fc",
    "path": SEED_PATH,
    "blob": "205b18792d436d5fb81613e199f8d9191dfdeece",
    "bytes": 13985837,
    "sha256": "0066e4c0f027edfddb0edd4a9d851596a33ff92e4b5abacffd09086bf8b01ad0",
}
GOOD = {"killed", "crashed", "equivalent", "retired"}
COUNTERS = GOOD | {"survived", "invalid", "stale", "blocked", "unrun"}
SELECTOR_SCHEMA = "geometry-mutation-record-selector/2"
FORMAT = {"schema": "geometry-mutation-record-store/2"}
FORMAT_REF = "format.json"
JOURNAL = "transaction.json"


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def _gzip(raw):
    """Reversible original bytes, independent of file name and wall-clock time."""
    output = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0) as stream:
        stream.write(raw)
    return output.getvalue()


def _json(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate JSON key: " + key)
            value[key] = item
        return value

    def invalid(value):
        raise ValueError("non-finite JSON number: " + value)

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def _hex(value, size=64):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{%d}" % size, value) is not None


def _id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value) is not None


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _read(path):
    path = Path(path)
    _no_links(path)
    _require(path.is_file() and not path.is_symlink(), "missing or linked evidence file: " + str(path))
    return path.read_bytes()


def _store(root, store):
    path = Path(store).absolute() if store is not None else Path(root).resolve() / STORE
    _no_links(path)
    return path.resolve()


def _no_links(path):
    for part in (Path(path), *Path(path).parents):
        _require(not part.is_symlink(), "linked evidence path: " + str(part))


@contextlib.contextmanager
def _locked(store):
    """Cooperating readers/writers share a persistent advisory lock inode.

    The lock is outside the Git evidence store and is not an evidence receipt.
    A killed writer releases its OS lock; its journal still makes readers fail
    closed until explicit recovery. Never unlink a lock with possible waiters.
    """
    store.parent.mkdir(parents=True, exist_ok=True)
    try:
        gitdir = Path(_git(store.parent, "rev-parse", "--absolute-git-dir").decode().strip())
    except subprocess.CalledProcessError:
        gitdir = None
    if gitdir is None:
        lock = store.parent / ("." + store.name + ".lock")
    else:
        lock = gitdir / "evidence-locks" / (_sha(str(store).encode()) + ".lock")
        _no_links(lock)
        lock.parent.mkdir(parents=True, exist_ok=True)
    _no_links(lock)
    with lock.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            if stream.tell() == 0:
                stream.write(b"\0"); stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _git(root, *arguments):
    return subprocess.check_output(["git", *arguments], cwd=root, stderr=subprocess.PIPE)


def _head(root):
    value = _git(root, "rev-parse", "HEAD").decode().strip()
    _require(_hex(value, 40), "invalid checkout head")
    return value


def _atomic(path, raw):
    path = Path(path)
    _no_links(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _require(not path.is_symlink(), "refuse linked evidence destination")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _immutable(path, raw):
    path = Path(path)
    if path.exists() or path.is_symlink():
        _require(_read(path) == raw, "immutable evidence object differs: " + str(path))
    else:
        _atomic(path, raw)


def _transaction_path(store, name):
    _require(isinstance(name, str) and "\\" not in name and
             re.fullmatch(r"(?:refs|candidates|inputs|objects|origins|ledgers)/[A-Za-z0-9_./-]+", name)
             and all(p not in ("", ".", "..") for p in name.split("/")),
             "invalid evidence transaction path")
    path = store / name
    _no_links(path)
    return path


def _rollback(store, journal):
    _require(isinstance(journal, dict) and set(journal) == {"schema", "entries"}
             and journal["schema"] == "geometry-mutation-store-transaction/1"
             and isinstance(journal["entries"], list), "invalid evidence transaction journal")
    entries, names = [], set()
    # Validate the ENTIRE recovery instruction before the first rollback write.
    for item in journal["entries"]:
        _require(isinstance(item, dict) and set(item) == {"path", "before", "after_sha256"}
                 and isinstance(item["path"], str) and item["path"] not in names and _hex(item["after_sha256"]),
                 "invalid evidence transaction entry")
        names.add(item["path"])
        path = _transaction_path(store, item["path"])
        before = item["before"]
        _require(before is None or isinstance(before, str), "invalid transaction backup")
        try:
            before = None if before is None else base64.b64decode(before, validate=True)
        except ValueError as exc:
            raise ValueError("invalid transaction backup encoding") from exc
        if path.exists():
            now = _read(path)
            _require(_sha(now) == item["after_sha256"] or now == before,
                     "recovery refuses independently changed evidence: " + item["path"])
        entries.append((path, before))
    for path, before in reversed(entries):
        if before is None:
            path.unlink(missing_ok=True)
            parent = path.parent
            while parent != store:
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent
        elif not path.exists() or _read(path) != before:
            _atomic(path, before)
    (store / JOURNAL).unlink()


def _publish(store, pending):
    """Validate first, journal, publish, and rollback on a caught write failure.

    pending entries are (relative path, exact bytes, immutable). The journal is
    also the crash boundary: every reader refuses it. A failed rollback leaves
    the journal for `recover`; it never silently exposes a half-selected view.
    """
    _require(not (store / JOURNAL).exists() and not (store / JOURNAL).is_symlink(),
             "unfinished or linked evidence transaction; run recover")
    entries, writes, seen = [], [], {}
    for name, raw, immutable in pending:
        path = _transaction_path(store, name)
        if name in seen:
            _require(seen[name] == raw, "conflicting pending evidence bytes: " + name)
            continue
        seen[name] = raw
        before = _read(path) if path.exists() else None
        _require(not immutable or before is None or before == raw,
                 "immutable evidence object differs: " + str(path))
        if before == raw:
            continue
        entries.append({"path": name, "before": None if before is None else
                        base64.b64encode(before).decode("ascii"), "after_sha256": _sha(raw)})
        writes.append((path, raw))
    if not writes:
        return
    journal = {"schema": "geometry-mutation-store-transaction/1", "entries": entries}
    _atomic(store / JOURNAL, _canonical(journal))
    try:
        for path, raw in writes:
            _atomic(path, raw)
        (store / JOURNAL).unlink()
    except BaseException:
        # If rollback itself fails the original journal remains, and readers
        # fail closed. Do not erase the only recovery information in finally.
        _rollback(store, journal)
        raise


def recover(root=ROOT, store=None):
    store = _store(root, store)
    with _locked(store):
        journal = _json(_read(store / JOURNAL))
        _rollback(store, journal)
    return {"schema": "geometry-mutation-store-recovery/1", "rolled_back": True}


class OriginalJudge:
    """Use the original evaluator, including its existing binary-cache checks."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        tests = self.root / "tests"
        for name in ("binaries", "run_tests", "mutation_bridge", "mutation_fragments"):
            loaded = sys.modules.get(name)
            if loaded is not None:
                _require(Path(loaded.__file__).resolve().parent == tests,
                         "judge dependency imported from another checkout: " + name)
        old_path = sys.path[:]
        try:
            sys.path.insert(0, str(tests))
            spec = importlib.util.spec_from_file_location("_evidence_original_mutate_" + str(id(self)), tests / "mutate.py")
            self.mt = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = self.mt
            spec.loader.exec_module(self.mt)
        finally:
            sys.path[:] = old_path
        self.ids = tuple(m["id"] for m in self.mt.MUTANTS)
        _require(len(self.ids) == len(set(self.ids)), "duplicate mutation definition ID")
        self.tool_sha256 = self.mt.tool_hash()

    def record_hash(self, record):
        return self.mt.record_hash(record)

    def expected_shards(self):
        result = {}
        for kind, count in (("core", 4), ("bridge", 3)):
            ids = [m["id"] for m in self.mt.MUTANTS
                   if (m.get("binary") == "bridge") == (kind == "bridge")]
            for index in range(count):
                result[f"{kind}-{index + 1}"] = ids[index::count]
        return result

    @contextlib.contextmanager
    def reuse_hashes(self):
        """An explicit scope in which repeated whole-checkout hashes are computed once.

        Opened by _select around its candidate batches and by each evaluate();
        a nested scope joins the open one. Nothing is reused outside a scope:
        two separate evaluate() calls share no hash. When the outermost scope
        ends normally, every reused value is recomputed once by the original
        function; any difference (the checkout changed inside the scope) is
        refused, so a stale result can never be served from this cache.
        """
        if self.__dict__.get("_hash_scope") is not None:
            yield
            return
        scope = self._hash_scope = {}
        try:
            yield
        finally:
            self._hash_scope = None
        self._verify_hash_scope(scope)

    @staticmethod
    def _verify_hash_scope(scope):
        changed = [key for key, (value, compute) in scope.items() if compute() != value]
        _require(not changed, "EVIDENCE_JUDGE_HASH_CHANGED: the checkout changed while the judge was "
                 "reusing its hashes; refusing the result: " + "; ".join(" ".join(key[:1] + key[2:])
                                                                          for key in changed[:6]))

    def _memo(self, key, compute):
        # Only successful results are kept: a failing hash raises again, exactly as uncached.
        scope = self.__dict__.get("_hash_scope")
        if scope is None:
            return compute()
        if key not in scope:
            scope[key] = (compute(), compute)
        return scope[key][0]

    @contextlib.contextmanager
    def _memoized_hashes(self, records):
        """Route the unchanged judge's whole-checkout hashes through the open reuse scope.

        tool_hash / compile_hash / oracle_hash and the bridge oracle_hash(m, root)
        reread every tests/*.py, *.c, fixture scene and fragment on each call, once
        per candidate and per batch. Inside one reuse_hashes() scope each distinct
        call is computed once by the original function and its exact result is
        reused; the scope's end recomputes and compares every one of them.
        Nothing else in the judge is replaced, and the originals are restored.
        """
        mt, bridge = self.mt, None
        if any(isinstance(records.get(m["id"]), dict) and m.get("binary") == "bridge" for m in mt.MUTANTS):
            # The original evaluator runs this same import statement for exactly these records.
            # If it fails here, nothing is patched and the original raises it at its own point.
            try:
                import mutation_bridge as bridge
            except Exception:
                bridge = None
        saved = [(mt, name, getattr(mt, name)) for name in ("tool_hash", "compile_hash", "oracle_hash")]
        if bridge is not None:
            saved.append((bridge, "oracle_hash", bridge.oracle_hash))
        originals = {(id(owner), name): function for owner, name, function in saved}
        try:
            for name in ("tool_hash", "compile_hash"):
                original = originals[(id(mt), name)]
                setattr(mt, name, lambda original=original, name=name: self._memo((name,), original))
            oracle = originals[(id(mt), "oracle_hash")]
            mt.oracle_hash = lambda *args, **kwargs: (
                self._memo(("oracle_hash",), oracle) if not args and not kwargs else oracle(*args, **kwargs))
            if bridge is not None:
                bridge_oracle = originals[(id(bridge), "oracle_hash")]

                def bridge_oracle_hash(m, root):
                    try:
                        key = ("bridge_oracle_hash", str(Path(root).resolve()),
                               json.dumps(m["tests"], ensure_ascii=False))
                    except (KeyError, TypeError, ValueError, OSError, RuntimeError):
                        return bridge_oracle(m, root)   # unkeyable input: the original decides, uncached
                    return self._memo(key, lambda: bridge_oracle(m, root))
                bridge.oracle_hash = bridge_oracle_hash
            yield
        finally:
            for owner, name, function in saved:
                setattr(owner, name, function)

    def evaluate(self, records):
        old_path = sys.path[:]
        try:
            sys.path.insert(0, str(self.root / "tests"))
            with self.reuse_hashes(), self._memoized_hashes(records):
                table = self.mt.evaluate_table(self.mt.MUTANTS, records, self.mt.Sources(self.root),
                                              "", self.mt.oracle_hash(), require_execution=True)
            counts = self.mt.tally(table)
            return {"exit_code": self.mt.exit_code(counts, strict=True), "counts": counts, "table": table}
        finally:
            sys.path[:] = old_path


def _judge(root):
    return OriginalJudge(root)


def _record(judge, rid, record):
    _require(_id(rid) and isinstance(record, dict), "invalid mutation record ID/object")
    _require("execution" not in record or isinstance(record["execution"], dict),
             "invalid mutation execution object: " + rid)
    _require(_hex(record.get("record_sha256")) and
             record["record_sha256"] == judge.record_hash(record), "original record seal differs: " + rid)


def _seed(root, store):
    pin = _json(_read(store / "seed.json"))
    _require(isinstance(pin, dict) and set(pin) == {"schema", "base", "path", "blob", "bytes", "sha256"},
             "invalid seed pin fields")
    _require(pin["schema"] == "geometry-mutation-record-seed/1" and _hex(pin["base"], 40)
             and pin["path"] == SEED_PATH and _hex(pin["blob"], 40) and _hex(pin["sha256"])
             and type(pin["bytes"]) is int and pin["bytes"] > 0, "invalid seed pin")
    _require(pin == FROZEN_SEED, "seed pin differs from fixed migration seed")
    # HEAD contains the frozen seed even in shallow CI; base is provenance only.
    raw = _git(root, "show", "HEAD:" + SEED_PATH)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    _require((blob, len(raw), _sha(raw)) == (pin["blob"], pin["bytes"], pin["sha256"]),
             "frozen Git seed bytes differ from pin")
    records = _json(raw)
    _require(isinstance(records, dict), "seed ledger must be an object")
    return pin, records


def init_store(root=ROOT, store=None):
    root, store = Path(root).resolve(), _store(root, store)
    if (store / "seed.json").exists():
        return _seed(root, store)[0]
    pin = dict(FROZEN_SEED)
    raw = _git(root, "show", "HEAD:" + SEED_PATH)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    _require((blob, len(raw), _sha(raw)) == (pin["blob"], pin["bytes"], pin["sha256"]),
             "frozen Git seed bytes differ from fixed migration seed")
    records = _json(raw)
    _require(isinstance(records, dict) and records, "seed ledger must be a nonempty object")
    judge = _judge(root)
    for rid, record in records.items():
        _record(judge, rid, record)
    _immutable(store / "seed.json", _canonical(pin))
    return pin


def _summary(summary):
    """Validate original supervisor provenance, not absent binary artifacts."""
    _require(isinstance(summary, dict) and summary.get("schema") == "geometry-mutation-ci-summary/1",
             "invalid verified summary schema")
    _require(_hex(summary.get("head"), 40) and _hex(summary.get("ledger_sha256")), "invalid summary identity")
    _require(summary.get("binary_bytes_verified") is True and
             type(summary.get("full_table_strict_exit")) is int and summary["full_table_strict_exit"] == 0,
             "summary did not verify complete original binary bytes and strict receipts")
    size, active, counts = summary.get("table_size"), summary.get("active"), summary.get("counts")
    _require(type(size) is int and size > 0 and type(active) is int and 0 <= active <= size,
             "invalid summary coverage size")
    _require(isinstance(counts, dict) and set(counts) == COUNTERS and
             all(type(value) is int and value >= 0 for value in counts.values()), "invalid summary counts")
    _require(sum(counts.values()) == size and active == size - counts["retired"] and
             not any(counts[k] for k in COUNTERS - GOOD), "summary coverage/counts are not complete and green")
    manifests = summary.get("shards")
    _require(isinstance(manifests, list) and manifests, "missing verified summary shards")
    ids, names, tools, supervisors, runs = {}, set(), set(), set(), set()
    for manifest in manifests:
        _require(isinstance(manifest, dict) and manifest.get("schema") == "geometry-mutation-ci-shard/1",
                 "invalid original shard schema")
        name = manifest.get("shard")
        _require(isinstance(name, str) and re.fullmatch(r"(?:core|bridge)-[1-9][0-9]*", name)
                 and name not in names, "invalid or duplicate shard name")
        names.add(name)
        assigned = manifest.get("ids")
        _require(isinstance(assigned, list) and assigned and all(_id(rid) for rid in assigned)
                 and len(assigned) == len(set(assigned)), "invalid shard IDs")
        _require(manifest.get("head") == summary["head"] and manifest.get("platform") in ("posix", "nt"),
                 "shard execution source/platform differs")
        for field in ("tool_sha256", "supervisor_sha256", "ledger_sha256", "cache_sha256", "execution_log_sha256"):
            _require(_hex(manifest.get(field)), "invalid original shard hash: " + field)
        tools.add(manifest["tool_sha256"])
        supervisors.add(manifest["supervisor_sha256"])
        for field in ("run_id", "run_attempt"):
            _require(isinstance(manifest.get(field), str) and re.fullmatch(r"[1-9][0-9]*", manifest[field]),
                     "missing official CI " + field)
        runs.add((manifest["run_id"], manifest["run_attempt"]))
        probe = manifest.get("negative_cache_probe")
        expected = "bridge executable artifact changed" if name.startswith("bridge-") else "cached binary differs from executed receipt"
        _require(isinstance(probe, dict) and probe.get("id") in assigned and
                 type(probe.get("strict_exit")) is int and probe["strict_exit"] == 1 and probe.get("expected") == expected,
                 "missing original negative binary guard proof")
        for rid in assigned:
            _require(rid not in ids, "duplicate shard coverage ID: " + rid)
            ids[rid] = manifest
    _require(len(ids) == size and len(tools) == len(supervisors) == len(runs) == 1,
             "incomplete or inconsistent shard coverage/origin run")
    return ids


def _origin_record(record, rid, summary, membership):
    _require(rid in membership, "record ID absent from original artifact coverage")
    if record.get("verdict") == "retired":
        return
    execution, manifest = record.get("execution"), membership[rid]
    _require(isinstance(execution, dict) and execution.get("head") == summary["head"]
             and execution.get("tool_sha256") == manifest["tool_sha256"]
             and execution.get("platform") == manifest["platform"], "record origin differs from original verified summary")


def _original_ledger(store, summary, membership):
    path = store / "ledgers" / (summary["ledger_sha256"] + ".json.gz")
    try:
        raw = gzip.decompress(_read(path))
    except (OSError, EOFError, zlib.error) as exc:
        raise ValueError("cannot read compressed original ledger: " + str(path)) from exc
    _require(_sha(raw) == summary["ledger_sha256"], "original ledger bytes hash differs")
    records = _json(raw)
    _require(isinstance(records, dict) and set(records) == set(membership),
             "original ledger IDs differ from complete summary membership")
    return records


def input_identity(record):
    """Input identity only; never an execution identity or a replacement seal.

    Legacy evidence keeps its conservative source/oracle obligations. Including
    an input key in a filename does NOT narrow the original evaluator's reads.
    Runtime dates, heads, outputs, run IDs and adoption locations are excluded.
    """
    fields = ("source_file", "source_sha256", "closure_sha256", "oracle_sha256", "mutant_sha256")
    result = {"schema": "geometry-mutation-input-identity/1",
              "definition_description": record.get("desc"),
              "record_inputs": {key: record[key] for key in fields if key in record}}
    if (record.get("stale_from") or record.get("verdict")) in ("equivalent", "retired"):
        result["definition_proof"] = record.get("why")
    execution = record.get("execution", {})
    if isinstance(execution, dict):
        names = ("schema", "platform", "tool_sha256", "compile_sha256", "compile_command",
                 "test_command", "methods", "restored_methods", "oracle_sha256")
        result["execution_inputs"] = {key: execution[key] for key in names if key in execution}
        builds = {}
        for name in ("baseline_identity", "mutant_identity", "restored_identity"):
            sidecar = execution.get(name, {}).get("sidecar", {})
            if isinstance(sidecar, dict):
                builds[name] = {k: sidecar[k] for k in ("fingerprint", "files", "command") if k in sidecar}
        if any(builds.values()):
            result["build_inputs"] = builds
    return result


def input_key(record):
    return _sha(_canonical(input_identity(record)))


def _selector(rid):
    return {"schema": SELECTOR_SCHEMA, "id": rid}


def _reference(store, judge, rid, raw, origins):
    """One original reference, with the complete pre-v2 provenance chain."""
    ref = _json(raw)
    _require(isinstance(ref, dict) and set(ref) == {"schema", "id", "object_sha256",
             "origin_summary_sha256", "origin_ledger_sha256"}, "invalid ref fields")
    _require(ref["schema"] == "geometry-mutation-record-ref/1" and ref["id"] == rid
             and all(_hex(ref[key]) for key in ("object_sha256", "origin_summary_sha256", "origin_ledger_sha256")),
             "ref ID or hash differs")
    payload_raw = _read(store / "objects" / (ref["object_sha256"] + ".json"))
    _require(_sha(payload_raw) == ref["object_sha256"], "CAS object hash differs")
    payload = _json(payload_raw)
    _require(isinstance(payload, dict) and set(payload) == {"schema", "id", "record"}
             and payload["schema"] == "geometry-mutation-record-object/1" and payload["id"] == rid,
             "CAS object/ref ID differs")
    record = payload["record"]
    _record(judge, rid, record)
    origin_sha = ref["origin_summary_sha256"]
    if origin_sha not in origins:
        origin_raw = _read(store / "origins" / (origin_sha + ".json"))
        _require(_sha(origin_raw) == origin_sha, "original summary hash differs")
        summary = _json(origin_raw)
        membership = _summary(summary)
        origins[origin_sha] = summary, membership, _original_ledger(store, summary, membership)
    summary, membership, original = origins[origin_sha]
    _require(summary["ledger_sha256"] == ref["origin_ledger_sha256"], "ref original ledger hash differs")
    _require(record == original.get(rid), "selected record differs from its original ledger member: " + rid)
    _origin_record(record, rid, summary, membership)
    manifest = membership[rid]
    trace = {"candidate_sha256": _sha(raw), "input_key": input_key(record),
             **{k: ref[k] for k in ("object_sha256", "origin_summary_sha256", "origin_ledger_sha256")},
             "execution_head": record.get("execution", {}).get("head"),
             "run_id": manifest["run_id"], "run_attempt": manifest["run_attempt"]}
    return {"record": record, "raw": raw, "trace": trace}


def _inventory(root, store, judge):
    _require(not (store / JOURNAL).exists() and not (store / JOURNAL).is_symlink(),
             "unfinished or linked evidence transaction; run recover")
    _, seed = _seed(root, store)
    for rid, record in seed.items():
        _record(judge, rid, record)
    choices, versions, origins = {}, {}, {}
    references = store / "refs"
    if references.exists() or references.is_symlink():
        _no_links(references)
        _require(references.is_dir(), "invalid reference directory")
        for path in sorted(references.iterdir()):
            _require(path.suffix == ".json" and _id(path.stem), "invalid ref filename")
            raw = _read(path)
            ref = _json(raw)
            if path.name == FORMAT_REF:
                _require(ref == FORMAT, "invalid evidence format marker")
                continue
            rid = path.stem
            if isinstance(ref, dict) and ref.get("schema") == SELECTOR_SCHEMA:
                _require(ref == _selector(rid), "invalid candidate selector descriptor")
                versions[rid] = 2
                choices[rid] = []
            else:
                versions[rid] = 1
                choices[rid] = [_reference(store, judge, rid, raw, origins)]
    directory = store / "candidates"
    if directory.exists() or directory.is_symlink():
        _no_links(directory)
        _require(directory.is_dir(), "invalid candidate directory")
        for ids in sorted(directory.iterdir()):
            _no_links(ids)
            _require(ids.is_dir() and _id(ids.name),
                     "invalid candidate ID directory: " + ids.name)
            _require(versions.get(ids.name) != 1,
                     "Y5_IN_FLIGHT_MIGRATION_ORDER: candidate ID " + ids.name +
                     " has a legacy ref beside migrated candidates; abort or reset that merge, run the "
                     "main-version evidence_records.py migrate --root . on the PR branch, commit the "
                     "generated evidence files, then merge main; do not resolve refs with ours/theirs")
            _require(versions.get(ids.name) == 2,
                     "candidate ID has no v2 descriptor: " + ids.name)
            for group in sorted(ids.iterdir()):
                _no_links(group)
                _require(group.is_dir() and _hex(group.name), "invalid candidate input key directory")
                paths = sorted(group.iterdir())
                _require(bool(paths), "empty candidate input key directory")
                for path in paths:
                    _require(path.suffix == ".json" and _hex(path.stem), "invalid candidate filename")
                    raw = _read(path)
                    _require(_sha(raw) == path.stem, "candidate bytes hash differs")
                    candidate = _reference(store, judge, ids.name, raw, origins)
                    _require(input_key(candidate["record"]) == group.name, "candidate input key differs from original record")
                    choices[ids.name].append(candidate)
    for rid, version in versions.items():
        _require(version != 2 or choices[rid], "v2 descriptor has no candidate: " + rid)
    # A legacy selector remains the authority for its ID. The frozen seed is
    # fallback only, not an additional candidate competing with a selected run.
    for rid in set(seed) - set(choices):
        record = seed[rid]
        choices[rid] = [{"record": record, "raw": None,
                         "trace": {"kind": "frozen-seed", "input_key": input_key(record),
                                   "execution_head": record.get("execution", {}).get("head")}}]
    return choices, versions


def _select(root, store, judge=None, evaluate=False):
    judge = judge or _judge(root)
    choices, versions = _inventory(root, store, judge)
    needs = {rid: items for rid, items in choices.items() if evaluate or versions.get(rid) == 2}
    # Evaluate candidates in complete-ID batches, rather than loading all source
    # files once per historical receipt. The evaluator, not the input directory,
    # decides applicability. Missing IDs remain visible in plan/strict below.
    depth = max((len(items) for items in needs.values()), default=0)
    # One explicit hash-reuse scope spans the batches; its end recomputes every reused hash.
    with getattr(judge, "reuse_hashes", contextlib.nullcontext)():
        for index in range(depth):
            batch = {rid: items[index]["record"] for rid, items in needs.items() if index < len(items)}
            table = judge.evaluate(batch)["table"]
            for rid in batch:
                needs[rid][index]["effective"] = table.get(rid)
    selected, trace = {}, {}
    for rid, items in choices.items():
        chosen = items[0]
        if versions.get(rid) == 2:
            bad = [x for x in items if x["effective"] is not None
                   and x["effective"].get("verdict") not in GOOD | {"stale"}]
            _require(not bad, "applicable bad candidate cannot be hidden: " + rid + ": " +
                     "; ".join(str(x["effective"].get("verdict")) for x in bad))
            fresh = [x for x in items if x["effective"] is not None and x["effective"].get("verdict") in GOOD]
            _require(not fresh or all(x["record"] == fresh[0]["record"] for x in fresh),
                     "ambiguous distinct fresh candidates: " + rid)
            if fresh:
                chosen = fresh[0]
        selected[rid] = chosen["record"]
        effective = chosen.get("effective", chosen["record"])
        verdict = "unrun" if effective is None else effective.get("verdict", "invalid")
        fresh = verdict in GOOD
        rows = []
        for candidate in items:
            row = candidate.get("effective", candidate["record"])
            rows.append({**candidate["trace"], "verdict": "unrun" if row is None else row.get("verdict", "invalid"),
                         "reason": None if row is None else row.get("stale_why") or row.get("why")})
        trace[rid] = {"id": rid, "verdict": verdict,
                      "stale_why": None if effective is None else effective.get("stale_why") or effective.get("why"),
                      "expected_input_key": input_key(chosen["record"]) if fresh else None,
                      "selected": chosen["trace"] if fresh else None, "candidates": rows}
    return selected, trace, versions, choices


def load_records(root=ROOT, store=None):
    root, store = Path(root).resolve(), _store(root, store)
    with _locked(store):
        return _select(root, store)[0]


def migrate(root=ROOT, store=None):
    """Repackage original selected references; never recertify stale evidence."""
    root, store = Path(root).resolve(), _store(root, store)
    with _locked(store):
        judge = _judge(root)
        choices, versions = _inventory(root, store, judge)
        pending, migrated = [], []
        for rid in sorted(versions):
            if versions[rid] != 1:
                continue
            candidate = choices[rid][0]
            raw, key = candidate["raw"], input_key(candidate["record"])
            pending.append((f"candidates/{rid}/{key}/{_sha(raw)}.json", raw, True))
            pending.append((f"refs/{rid}.json", _canonical(_selector(rid)), False))
            migrated.append(rid)
        pending.append(("refs/" + FORMAT_REF, _canonical(FORMAT), True))
        _publish(store, pending)
    return {"schema": "geometry-mutation-record-migration/2", "migrated": migrated,
            "original_bytes_preserved": True, "freshness_recertified": False,
            "binary_bytes_reverified": False}


def plan(root=ROOT, store=None):
    root, store = Path(root).resolve(), _store(root, store)
    with _locked(store):
        judge = _judge(root)
        records, trace, _, _ = _select(root, store, judge, evaluate=True)
        for rid in set(judge.ids) - set(records):
            trace[rid] = {"id": rid, "verdict": "unrun", "stale_why": "missing current ID",
                          "expected_input_key": None, "selected": None, "candidates": []}
        counts = {key: 0 for key in COUNTERS}
        for row in trace.values():
            counts[row["verdict"] if row["verdict"] in COUNTERS else "invalid"] += 1
        rerun = sorted(rid for rid in judge.ids if trace[rid]["verdict"] in ("stale", "unrun"))
        blocking = sorted(rid for rid, row in trace.items() if rid not in judge.ids or
                          row["verdict"] not in GOOD | {"stale", "unrun"})
        code = 2 if counts["blocked"] else int(bool(rerun or blocking))
        return {"schema": "geometry-mutation-record-plan/2", "head": _head(root),
                "tree": _git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
                "integrity_ok": True, "strict_exit": code, "current_ids": list(judge.ids),
                "records": trace, "counts": counts, "rerun_ids": rerun, "blocking_ids": blocking,
                "binary_bytes_reverified": False}


def strict_records(root, records):
    judge = _judge(Path(root).resolve())
    _require(isinstance(records, dict) and set(records) == set(judge.ids), "full current mutation ID coverage differs")
    for rid, record in records.items():
        _record(judge, rid, record)
    result = judge.evaluate(records)
    reasons = [rid + ": " + ("unrun" if record is None else
               str(record.get("stale_why") or record.get("why") or record.get("verdict")))
               for rid, record in result["table"].items()
               if record is None or record.get("verdict") not in GOOD]
    _require(result["exit_code"] == 0, "original strict mutation check failed: " +
             str(result["counts"]) + "; " + "; ".join(reasons[:6]))
    return result


def materialize(root=ROOT, store=None, destination=None):
    root = Path(root).resolve()
    records = load_records(root, store)
    result = strict_records(root, records)
    path = Path(destination) if destination is not None else root / SEED_PATH
    raw = _canonical(records)
    _atomic(path, raw)
    return {"schema": "geometry-mutation-record-view/1", "head": _head(root), "records": len(records),
            "path": str(path), "bytes": len(raw), "sha256": _sha(raw), "strict_exit": result["exit_code"],
            "counts": result["counts"], "binary_bytes_reverified": False}


def adopt(root, artifact_dir, store=None):
    root, store, artifact_dir = Path(root).resolve(), _store(root, store), Path(artifact_dir).resolve()
    summary_raw = _read(artifact_dir / "summary.json")
    ledger_raw = _read(artifact_dir / "mutants_results.json")
    summary, incoming = _json(summary_raw), _json(ledger_raw)
    membership = _summary(summary)
    _require(_sha(ledger_raw) == summary["ledger_sha256"], "complete artifact ledger hash differs")
    judge = _judge(root)
    _require({m["shard"]: m["ids"] for m in summary["shards"]} == judge.expected_shards(),
             "artifact does not cover the current shard assignment")
    for manifest in summary["shards"]:
        _require(manifest["tool_sha256"] == judge.tool_sha256, "original mutation execution tool changed")
    # Check the entire incoming artifact before considering any fresh old entry.
    checked = strict_records(root, incoming)
    _require(checked["counts"] == summary["counts"] and len(incoming) == summary["table_size"],
             "verified summary differs from actual complete ledger")
    for rid, record in incoming.items():
        _origin_record(record, rid, summary, membership)
    with _locked(store):
        return _adopt_verified(root, store, summary_raw, ledger_raw, summary, incoming, judge)


def _adopt_verified(root, store, summary_raw, ledger_raw, summary, incoming, judge):
    current, _, versions, choices = _select(root, store, judge)
    _require(set(current) <= set(judge.ids), "current store has unknown mutation IDs")
    effective = judge.evaluate(current)["table"]
    updated, retained, combined = [], [], dict(current)
    for rid in sorted(judge.ids):
        record = effective.get(rid)
        verdict = "unrun" if record is None else record.get("verdict")
        if verdict in GOOD:
            retained.append(rid)
        elif verdict in ("stale", "unrun"):
            combined[rid] = incoming[rid]
            updated.append(rid)
        else:
            raise ValueError("current " + str(verdict) + " record cannot be silently replaced: " + rid)
    strict_records(root, combined)
    origin_sha = _sha(summary_raw)
    # All validation completes before any persistent object or ref is written.
    pending = []
    version_two = (store / "refs" / FORMAT_REF).exists() or 2 in versions.values()
    for rid in updated:
        raw = _canonical({"schema": "geometry-mutation-record-object/1", "id": rid, "record": incoming[rid]})
        object_sha = _sha(raw)
        ref = {"schema": "geometry-mutation-record-ref/1", "id": rid, "object_sha256": object_sha,
               "origin_summary_sha256": origin_sha, "origin_ledger_sha256": summary["ledger_sha256"]}
        ref_raw = _canonical(ref)
        pending.append(("objects/" + object_sha + ".json", raw, True))
        if version_two:
            # A legacy ID can coexist during rollout. Before its first v2
            # update, retain the original selected reference byte for byte.
            if versions.get(rid) == 1:
                old = choices[rid][0]
                old_raw, old_key = old["raw"], input_key(old["record"])
                pending.append((f"candidates/{rid}/{old_key}/{_sha(old_raw)}.json", old_raw, True))
            key = input_key(incoming[rid])
            pending.append((f"candidates/{rid}/{key}/{_sha(ref_raw)}.json", ref_raw, True))
            pending.append((f"refs/{rid}.json", _canonical(_selector(rid)), False))
        else:
            pending.append((f"refs/{rid}.json", ref_raw, False))
    if updated:
        pending = [("origins/" + origin_sha + ".json", summary_raw, True),
                   ("ledgers/" + summary["ledger_sha256"] + ".json.gz", _gzip(ledger_raw), True), *pending]
    _publish(store, pending)
    return {"schema": "geometry-mutation-record-adoption/1", "head": _head(root),
            "origin_head": summary["head"], "origin_summary_sha256": origin_sha,
            "origin_ledger_sha256": summary["ledger_sha256"], "updated": updated, "retained": retained,
            "strict_exit": 0, "origin_ledger_stored": bool(updated),
            "origin_binary_bytes_verified": True, "binary_bytes_reverified": False}


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("init", "check", "materialize", "adopt", "migrate", "plan", "recover"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--store", type=Path)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--artifact-dir", "--artifact", "--artifacts", dest="artifact_dir", type=Path)
    return parser


def main():
    args = build_parser().parse_args()
    try:
        if args.mode == "init":
            result = init_store(args.root, args.store)
        elif args.mode == "migrate":
            result = migrate(args.root, args.store)
        elif args.mode == "plan":
            result = plan(args.root, args.store)
        elif args.mode == "recover":
            result = recover(args.root, args.store)
        elif args.mode == "materialize":
            result = materialize(args.root, args.store, args.destination)
        elif args.mode == "adopt":
            _require(args.artifact_dir is not None, "adopt requires --artifact-dir")
            result = adopt(args.root, args.artifact_dir, args.store)
        else:
            records = load_records(args.root, args.store)
            checked = strict_records(args.root, records)
            result = {"records": len(records), "strict_exit": checked["exit_code"],
                      "counts": checked["counts"], "binary_bytes_reverified": False}
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        if args.mode == "plan":
            print(json.dumps({"schema": "geometry-mutation-record-plan/2", "integrity_ok": False,
                              "error": str(exc), "binary_bytes_reverified": False}, sort_keys=True))
        print("EVIDENCE_RECORDS_REFUSED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
