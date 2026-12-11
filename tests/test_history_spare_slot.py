"""H382: unchanged public history bytes, cheaper full record and rollback.

On the base, characterization passes and the two named copy-budget assertions
fail. No timing threshold, source hash, physical slot number or new API is used.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "geometry-app/native"
CLIENT = ROOT / "tests/history_spare_slot_harness.c"


class Build:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.windows = os.name == "nt"
        self.compiler = shutil.which(os.environ.get("CC", "cl" if self.windows else "cc"))
        if not self.compiler:
            raise RuntimeError("H382 requires a configured C compiler; this is not a test verdict")

    def command(self, command):
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError("H382 build failure is not a mutation kill: " + result.stdout + result.stderr)

    def compile(self, label, source=None, counted=True):
        path = self.directory / (label + ".c")
        path.write_bytes((MODULE / "history.c").read_bytes() if source is None else source)
        # Include libc before intercepting calls: with _FORTIFY_SOURCE, renaming
        # memcpy on the command line also renames libc's inline definition.
        # That inline can lower directly to __builtin___memcpy_chk and bypass
        # our counter. The wrapper leaves libc (including fortification) intact
        # and redirects only the product and calibration call sites. No LTO.
        wrapper = self.directory / (label + "-instrumented.c")
        prefix = '#include <string.h>\n'
        if counted:
            prefix += ('void *h382_counted_memcpy(void *, const void *, size_t);\n'
                       'void *h382_counted_memmove(void *, const void *, size_t);\n'
                       '#define memcpy h382_counted_memcpy\n'
                       '#define memmove h382_counted_memmove\n')
        wrapper.write_text(prefix + 'void h382_copy_probe(void *dst, const void *src, size_t size)\n'
                           '{ memcpy(dst, src, size); memmove((char *)dst + 1, dst, size - 1); }\n'
                           '#include "' + path.name + '"\n',
                           encoding="utf-8")
        obj = self.directory / (label + (".obj" if self.windows else ".o"))
        exe = self.directory / (label + (".exe" if self.windows else ""))
        if self.windows:
            self.command([self.compiler, "/nologo", "/std:c11", "/O2", "/c", "/I" + str(MODULE),
                          str(wrapper), "/Fo" + str(obj)])
            self.command([self.compiler, "/nologo", "/std:c11", "/O2", "/I" + str(MODULE), str(CLIENT),
                          str(obj), "/Fo" + str(self.directory / "client.obj"), "/Fe" + str(exe)])
        else:
            self.command([self.compiler, "-std=c11", "-O2", "-I", str(MODULE),
                          "-c", str(wrapper), "-o", str(obj)])
            self.command([self.compiler, "-std=c11", "-O2", "-I", str(MODULE), str(CLIENT), str(obj), "-o", str(exe)])
        if counted:
            calibration = run_case(exe, "meter-calibration")
            self.calibration = calibration
            if calibration.returncode:
                raise RuntimeError("H382 copy meter failed calibration; not a cost verdict: "
                                   + calibration.stdout + calibration.stderr)
        return exe


def run_case(exe, case):
    result = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=10)
    if result.returncode not in (0, 1) or (result.returncode == 1 and "ASSERT:H382_" not in result.stderr):
        raise RuntimeError("H382 crash/setup failure is not a verdict: " + repr(result))
    return result


class HistorySpareSlot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="geometry-h382-")
        cls.addClassCleanup(cls.temp.cleanup)
        build = Build(cls.temp.name)
        cls.exe = build.compile("history")
        print(build.calibration.stdout, end="")

    def assert_case(self, case):
        result = run_case(self.exe, case)
        print(result.stdout, end="")
        self.assertEqual(0, result.returncode, result.stderr)

    def test_characterization_matches_independent_shifting_lists(self):
        self.assert_case("semantic")

    def test_full_record_copies_exactly_one_snapshot(self):
        self.assert_case("record-cost")

    def test_full_failed_record_rollback_copies_no_snapshot(self):
        self.assert_case("rollback-cost")

    def test_copy_meter_detects_bypassed_instrumentation(self):
        # The exact product built without interception must not masquerade as
        # a zero-copy result. Calibration rejects it before any cost verdict.
        exe = Build(self.temp.name).compile("uncounted-control", counted=False)
        result = run_case(exe, "meter-calibration")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("ASSERT:H382_METER_COPY_CALLS", result.stderr)

    def test_copy_meter_detects_product_only_bypass(self):
        source = b"#undef memcpy\n#undef memmove\n" + (MODULE / "history.c").read_bytes()
        with self.assertRaisesRegex(RuntimeError, "ASSERT:H382_METER_PRODUCT_CALLS"):
            Build(self.temp.name).compile("product-uncounted-control", source)

    def test_named_withdrawals_survive_crlf_checkout(self):
        # P471-3: .gitattributes does not pin history.c to LF, so a Windows
        # (core.autocrlf=true) checkout has CRLF line ends. The withdrawal run
        # must still reach every named assertion with 0/1/0 instead of stopping
        # at "withdrawal target changed ... count=0".
        with tempfile.TemporaryDirectory(prefix="geometry-h382-crlf-") as directory:
            tree = Path(directory)
            for relative in ("tests/test_history_spare_slot.py", "tests/history_spare_slot_harness.c",
                             "geometry-app/native/history.h", "geometry-app/native/history.c"):
                target = tree / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                data = (ROOT / relative).read_bytes()
                if relative.endswith("history.c"):
                    data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                target.write_bytes(data)
            self.assertIn(b"\r\n", (tree / "geometry-app/native/history.c").read_bytes())
            result = subprocess.run([sys.executable, "-B", str(tree / "tests/test_history_spare_slot.py"),
                                     "--withdrawals"], capture_output=True, text=True, timeout=600)
            self.assertEqual(0, result.returncode, "ASSERT:H382_CRLF_WITHDRAWALS " + result.stderr[-2000:])
            rows = {row["marker"]: row for row in json.loads(result.stdout)["results"]}
            self.assertEqual(8, len(rows), "ASSERT:H382_CRLF_WITHDRAWALS")
            redo = rows["H382_RECORD_REDO"]
            self.assertEqual([0, 1, 0], [row["exit"] for row in redo["results"]], "ASSERT:H382_CRLF_WITHDRAWALS")
            self.assertIn("ASSERT:H382_HISTORY_COUNTS", redo["results"][1]["stderr"], "ASSERT:H382_CRLF_WITHDRAWALS")


def withdrawals():
    """Run only after P; every kill must be a normal, named assertion."""
    # Line ends are checkout policy, not source content (AGENTS.md, GEO-153):
    # normalize so CRLF checkouts hit the same unique withdrawal targets.
    source = (MODULE / "history.c").read_bytes().replace(b"\r\n", b"\n")
    controls = (
        ("H382_SPARE_ADDRESS", b"return history->evicted;", b"return history->undo;", "semantic", "H382_LOGICAL_BYTES"),
        ("H382_RECORD_HEAD", b"history->undo_head = (history->undo_head + 1) % (history->capacity + 1);",
         b"/* oldest incorrectly retained */", "semantic", "H382_LOGICAL_BYTES"),
        ("H382_ROLLBACK_HEAD", b"history->undo_head = (history->undo_head + history->capacity) % (history->capacity + 1);",
         b"/* missing rewind */", "semantic", "H382_LOGICAL_BYTES"),
        ("H382_RECORD_REDO", b"history->redo_count = 0;\n}", b"/* stale redo */\n}", "semantic", "H382_HISTORY_COUNTS"),
        ("H382_ROLLBACK_REDO", b"history->redo_count = history->record_redo_count;",
         b"history->redo_count = 0;", "semantic", "H382_HISTORY_COUNTS"),
        ("H382_ABORT_BYTES", b"memcpy(document, history->group_base, history->snapshot_size);",
         b"/* missing full abort */", "semantic", "H382_DOCUMENT_BYTES"),
        ("H382_RECORD_COPY_REGRESSION", b"history->undo_head = (history->undo_head + 1) % (history->capacity + 1);",
         b"for (size_t k = history->capacity; k > 0; --k)\n"
         b"            memmove(app_history_slot(history, history->undo, history->undo_head, k),\n"
         b"                app_history_slot(history, history->undo, history->undo_head, k - 1), history->snapshot_size);\n"
         b"        history->undo_head = (history->undo_head + 2) % (history->capacity + 1);",
         "record-cost", "H382_FULL_RECORD_COPIES_ONE"),
        ("H382_ROLLBACK_COPY_REGRESSION", b"    history->record_evicted = false;",
         b"    history->record_evicted = false;\n"
         b"    if (history->undo_count)\n"
         b"        memcpy(app_history_slot(history, history->undo, history->undo_head, history->undo_count),\n"
         b"            app_history_slot(history, history->undo, history->undo_head, 0), history->snapshot_size);",
         "rollback-cost", "H382_FULL_UNRECORD_COPIES_ZERO"),
    )
    results = []
    with tempfile.TemporaryDirectory(prefix="geometry-h382-withdrawals-") as directory:
        build = Build(directory)
        for marker, before, after, case, assertion in controls:
            # The head advance also appears in redo's unreachable defensive
            # bound. This control intentionally withdraws only record's site.
            occurrences = source.count(before)
            if occurrences != (2 if marker in ("H382_RECORD_HEAD", "H382_RECORD_COPY_REGRESSION") else 1):
                raise AssertionError("H382 withdrawal target changed: " + marker + " count=" + str(occurrences))
            triplet = []
            for phase, body in (("baseline", source), ("withdrawn", source.replace(before, after, 1)), ("restored", source)):
                exe = build.compile(marker + "-" + phase, body)
                if "COPY_REGRESSION" in marker:
                    semantic = run_case(exe, "semantic")
                    if semantic.returncode != 0:
                        raise AssertionError("Copy-cost withdrawal changed public behavior: " + semantic.stderr)
                result = run_case(exe, case)
                triplet.append({"phase": phase, "exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
                                "meter": {"exit": build.calibration.returncode, "stdout": build.calibration.stdout,
                                          "stderr": build.calibration.stderr}})
            if [row["exit"] for row in triplet] != [0, 1, 0] or "ASSERT:" + assertion not in triplet[1]["stderr"]:
                raise AssertionError(json.dumps({"marker": marker, "triplet": triplet}))
            results.append({"marker": marker, "assertion": assertion, "results": triplet})
    print(json.dumps({"schema": "h382-named-withdrawals/1", "results": results}, indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["--withdrawals"]:
        withdrawals()
    else:
        unittest.main(verbosity=2)
