"""GEO-381 A1: complete byte identity, ordered graphs and real terminal work.

The reference build changes ONLY the exact comparator back to main's memcmp.
Private copies count C-level comparisons and serialize live graphs; production
has no counters, tracing, flags or alternative validation path. Wall-clock
acceptance belongs to diagnostics/r381_equiv, not this deterministic budget.
Each complete product graph is retained as gzip before its plain trace is
removed, so paired builds do not retain two large plain traces simultaneously.
The differential compares every decompressed byte and the original byte counts.
"""
from pathlib import Path
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests import geo300_scene_generator
from tests.test_geo261_native_kernel import NativeBuild
from tests.test_geo261_wood_world_validation import copy_product_closure

ENTRY = "static bool geo_source_ref_equal(GeoSourceRef a,GeoSourceRef b)\n{"
LEGACY_BODY = """
    return a.provider==b.provider&&a.key_size==b.key_size&&
        (!a.key_size||!memcmp(a.key,b.key,a.key_size));
"""
WORK_MARKER = "R381_KEY_EXACT_SHORT_COMPARE_WORK"


def once(source, before, after):
    if source.count(before) != 1:
        raise AssertionError("Expected exactly one actual source anchor: " + before)
    return source.replace(before, after)


def legacy_comparator(source):
    """An independently fixed pre-A1 oracle, retaining all other current code."""
    if source.count(ENTRY) != 1:
        raise AssertionError("One exact source comparator is required")
    start = source.index(ENTRY) + len(ENTRY)
    depth, end = 1, start
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[:start] + LEGACY_BODY + source[end - 1:]


WORK_COUNTERS = r'''
#include <stdio.h>
static unsigned long long geo381_compares[4],geo381_memcmps[4];
static size_t geo381_key_bucket(size_t n)
{return n==4?0:n==5?1:n==17?2:3;}
static int geo381_counted_memcmp(const void *a,const void *b,size_t n)
{++geo381_memcmps[geo381_key_bucket(n)];return memcmp(a,b,n);}
static int geo381_report_work(void)
{
    const char *path=getenv("GEO381_WORK_COUNTS");
    if(!path)return 0;
    FILE *out=fopen(path,"wb");if(!out)return 2;
    fprintf(out,"{\"compares\":[%llu,%llu,%llu,%llu],\"generic_memcmp\":[%llu,%llu,%llu,%llu]}\n",
        geo381_compares[0],geo381_compares[1],geo381_compares[2],geo381_compares[3],
        geo381_memcmps[0],geo381_memcmps[1],geo381_memcmps[2],geo381_memcmps[3]);
    return fclose(out)?2:0;
}
'''


def counted_source(source):
    # Only source.c's actual comparison site is counted; the wrapper itself is
    # inserted afterwards. A withdrawn comparator can leave an unused helper:
    # wrap that fallback too, so every executed comparison is still counted.
    # This records C operations, not claimed libc calls.
    expected = 1 + int("static bool geo_source_key_equal(" in source and
                       ENTRY + LEGACY_BODY + "}" in source)
    if source.count("memcmp(") != expected:
        raise AssertionError("Unexpected exact-comparator memcmp sites")
    source = source.replace("memcmp(", "geo381_counted_memcmp(")
    source = once(source, '#include <string.h>', '#include <string.h>\n' + WORK_COUNTERS)
    source = once(source, ENTRY, ENTRY + "\n    if(a.provider==b.provider&&a.key_size==b.key_size&&a.key_size)"
                  "++geo381_compares[geo381_key_bucket(a.key_size)];")
    source = once(source, "static void geo_eval_clear(GeoEvalContext *ctx)\n{",
                  '#include "geo381_source_trace.h"\n'
                  "static void geo_eval_clear(GeoEvalContext *ctx)\n{")
    return source


class ExactShortKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = NativeBuild(kernel_only=True)
        cls.source = (ROOT / "geometry-core/kernel/source.c").read_text(encoding="utf-8")
        cls.old_source = legacy_comparator(cls.source)
        cls.clients, cls.bridges = {}, {}
        cls.log = Path(os.environ["GEO381_EQUIV_LOG"]) if os.environ.get("GEO381_EQUIV_LOG") else None
        if cls.log:
            cls.log.mkdir(parents=True, exist_ok=False)

    @classmethod
    def client(cls, label):
        if label not in cls.clients:
            work = cls.build.work / ("key-client-source-" + label)
            work.mkdir()
            (work / "source.c").write_text(cls.source if label == "current" else cls.old_source, encoding="utf-8")
            entry = work / "client.c"
            shutil.copy2(ROOT / "tests/geo381_key_exact_harness.c", entry)
            cls.clients[label] = cls.build.link("key-client-" + label,
                                                [cls.build.compile(entry, "key-client-" + label)])
        return cls.clients[label]

    def record(self, name, variant, result, payload=b"", trace=None, counts=None):
        if not self.log:
            return
        out = self.log / name
        out.mkdir()
        (out / "stdout.bin").write_bytes(result.stdout)
        (out / "stderr.bin").write_bytes(result.stderr)
        (out / "sent.bin").write_bytes(payload)
        semantic_source = self.source if variant == "current" else self.old_source
        receipt = {"exit": result.returncode, "variant": variant,
                   "target_source_sha256": hashlib.sha256(self.source.encode()).hexdigest(),
                   "comparator_source_sha256": hashlib.sha256(semantic_source.encode()).hexdigest(),
                   "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
                   "stderr_sha256": hashlib.sha256(result.stderr).hexdigest()}
        if trace:
            receipt["instrumented_source_sha256"] = hashlib.sha256(counted_source(semantic_source).encode()).hexdigest()
            receipt["graph_bytes"] = trace.stat().st_size
            receipt["graph_sha256"] = file_hash(trace)
            with trace.open("rb") as src, (out / "graph.bin.gz").open("wb") as raw:
                with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=1) as dst:
                    shutil.copyfileobj(src, dst)
        if counts:
            receipt["work"] = counts
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")

    def differential(self, case):
        results = []
        for label in ("legacy", "current"):
            result = subprocess.run([str(self.client(label)), case], capture_output=True, timeout=30)
            self.record(case + "-" + label, label, result)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertEqual(b"", result.stderr)
            results.append(result.stdout)
        self.assertGreater(len(results[0]), 100, "Compare actual observations, not only PASS")
        self.assertEqual(results[0], results[1], "R381_EXACT_ORDERED_BYTES:" + case)
        print("R381_BYTE_DIFFERENTIAL", case, "bytes=" + str(len(results[0])),
              "sha256=" + hashlib.sha256(results[0]).hexdigest(), flush=True)

    def test_every_key_byte_and_unaligned_length_provider_identity(self):
        self.differential("keys")

    def test_ordered_graph_values_callbacks_failure_prefix_reset_and_seal(self):
        self.differential("graph")

    @classmethod
    def bridge(cls, label):
        if label not in cls.bridges:
            work = cls.build.work / ("key-product-source-" + label)
            entry = copy_product_closure(ROOT / "geometry-web/web_bridge.c", work)
            kernel = work / "geometry-core/kernel"
            (kernel / "source.c").write_text(counted_source(cls.source if label == "current" else cls.old_source), encoding="utf-8")
            shutil.copy2(ROOT / "tests/geo381_source_trace.h", kernel / "geo381_source_trace.h")
            # Borrowed candidate graphs outlive their provider-owned values.
            # Observe before the provider owner releases them, not later in K
            # clear(), where dereferencing old borrowed values is invalid.
            owner = work / "geometry-core/references.inc"
            text = owner.read_text(encoding="utf-8")
            anchor = "static void reference_sources_dispose(ReferenceEval *ctx)\n{"
            owner.write_text(once(text, anchor, anchor +
                                  "\n    if(ctx->sources)geo381_trace_context(ctx->sources);"), encoding="utf-8")
            code = entry.read_bytes()
            # Match NativeBuild's normal product CLI /U_WIN32, including for
            # this private copy whose path is not ROOT/geometry-web/web_bridge.c.
            entry.write_bytes(b"#undef _WIN32\n#define GEOMETRY_BRIDGE_ENTRYPOINT geo381_bridge_entry\n" + code +
                              b"\nint main(void){int result=geo381_bridge_entry();return result?result:geo381_report_work();}\n")
            obj = cls.build.compile(entry, "key-product-" + label)
            cls.bridges[label] = cls.build.link("key-product-" + label, [obj])
        return cls.bridges[label]

    def product(self, label, count, payload, phase):
        path = self.build.work / (phase + "-" + label + "-" + str(count))
        trace, counts = path.with_suffix(".graph"), path.with_suffix(".work.json")
        env = dict(os.environ, GEO381_GRAPH_TRACE=str(trace), GEO381_WORK_COUNTS=str(counts))
        result = subprocess.run([str(self.bridge(label))], input=payload, capture_output=True,
                                timeout=600, env=env, cwd=ROOT)
        self.assertEqual((0, b""), (result.returncode, result.stderr), result.stderr)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(7, len(replies))
        for reply in replies:
            self.assertTrue(reply["ok"], reply)
        self.assertEqual(count, sum(line.startswith("timber ") for line in replies[4]["text"].splitlines()))
        self.assertEqual(count, len(replies[5]["timbers"]), "Every declared member must actually be placed")
        self.assertEqual(count, len(replies[6]["timbers"]), "References must cover the whole placed scene")
        work = json.loads(counts.read_text())
        self.assertTrue(trace.is_file() and trace.stat().st_size > 100)
        trace_bytes = trace.stat().st_size
        self.record(path.name, label, result, payload, trace, work)
        if self.log:
            compressed = self.log / path.name / "graph.bin.gz"
        else:
            compressed = trace.with_name(trace.name + ".gz")
            with trace.open("rb") as src, compressed.open("wb") as raw:
                with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=1) as dst:
                    shutil.copyfileobj(src, dst)
        trace.unlink()
        return result.stdout, result.stderr, (compressed, trace_bytes), work

    def test_real_512_history_terminal_byte_equivalence_and_work_budget(self):
        observations = []
        for count in (111, 512):
            # Preserve the official single-scene generator and its declaration/
            # placement order. Load the exact history prefix, then replay its
            # final two statements. Full sequential history is measured by the
            # separate 600-second diagnostic and unchanged capacity suite.
            scene, _ = geo300_scene_generator.build(count, "single")
            statements = [line for line in scene.splitlines() if line.strip() and not line.lstrip().startswith("#")]
            prefix = self.build.work / ("history-prefix-" + str(count) + ".scene")
            prefix.write_text("\n".join(statements[:-2]) + "\n", encoding="utf-8")
            commands = ["reset", "loadfile " + str(prefix), "line " + statements[-2], "line " + statements[-1],
                        "dump", "objects", "references"]
            payload = ("\n".join(commands) + "\n").encode()
            old = self.product("legacy", count, payload, "withdrawn")
            new = self.product("current", count, payload, "fixed")
            self.assertEqual(old[:2], new[:2], "R381_PRODUCT_REPLY_BYTES")
            compare_files(self, old[2], new[2], "R381_PRODUCT_ORDERED_GRAPH_BYTES")
            self.assertEqual(old[3]["compares"], new[3]["compares"], "Same exact comparisons, not fewer dependencies")
            self.assertEqual(old[3]["generic_memcmp"][3], new[3]["generic_memcmp"][3], "Long-key fallback is unchanged")
            self.assertGreater(sum(old[3]["generic_memcmp"][:3]), 0, "The withdrawal must exercise real short keys")
            self.assertGreater(old[3]["compares"][0], 0)
            self.assertGreater(old[3]["compares"][1], 0)
            self.assertGreater(old[3]["compares"][2], 0)
            print(WORK_MARKER, "n=" + str(count), "before=" + json.dumps(old[3]),
                  "after=" + json.dumps(new[3]), "graph_bytes=" + str(new[2][1]), flush=True)
            observations.append((count, new[3]))
        # Zero generic short-key comparisons is fixed before P, not selected
        # after timing. All bytes still pass through the full identity oracle.
        for count, work in observations:
            self.assertEqual([0, 0, 0], work["generic_memcmp"][:3], WORK_MARKER + " n=" + str(count))


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def compare_files(case, left, right, marker):
    left, left_bytes = left
    right, right_bytes = right
    case.assertEqual(left_bytes, right_bytes, marker + " size")
    with gzip.open(left, "rb") as a, gzip.open(right, "rb") as b:
        offset = 0
        while chunk := a.read(1024 * 1024):
            other = b.read(len(chunk))
            if chunk != other:
                different = next((i for i, (x, y) in enumerate(zip(chunk, other)) if x != y),
                                 min(len(chunk), len(other)))
                case.fail(marker + " first_different_byte=" + str(offset + different))
            offset += len(chunk)
        case.assertEqual(offset, left_bytes, marker + " uncompressed size")
        case.assertEqual(b"", b.read(1), marker + " EOF")


if __name__ == "__main__":
    unittest.main(verbosity=2)
