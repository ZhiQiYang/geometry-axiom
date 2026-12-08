#!/usr/bin/env python3
"""Run the unchanged three A1 tests with only their private comparator withdrawn.

From the repository root, the complete baseline / withdrawal / restore protocol
is 0 / 1 / 0 (use a new evidence directory for every invocation):

    GEO381_EQUIV_LOG=/tmp/r381-before-NEW python -B -m unittest -v tests.test_geo381_key_exact
    python -B tests/diagnostics/r381_equiv/withdrawal.py --out /tmp/r381-withdrawal-NEW
    GEO381_EQUIV_LOG=/tmp/r381-restored-NEW python -B -m unittest -v tests.test_geo381_key_exact

The middle command returns 1 ONLY for the expected, validated budget failure;
inspect summary.json's accepted_withdrawal as well. It returns 2 for any setup,
compile, timeout, crash, unexpected failure, skip or missing byte-comparison
evidence. It never modifies checkout source.c or any test method/assertion.
The first and last commands are the original, unmodified suite. Their exit 0
must be recorded separately; this script does not claim to have run them.

stdout.bin and stderr.bin retain the withdrawal suite's complete output.
samples/ retains the original suite's raw child replies, graph gzip files and
receipts. The original 300 s build, 30 s client and 600 s product limits apply.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import traceback
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

METHODS = (
    "test_every_key_byte_and_unaligned_length_provider_identity",
    "test_ordered_graph_values_callbacks_failure_prefix_reset_and_seal",
    "test_real_512_history_terminal_byte_equivalence_and_work_budget",
)
INPUTS = (
    "geometry-core/kernel/source.c",
    "tests/test_geo381_key_exact.py",
    "tests/geo381_key_exact_harness.c",
    "tests/geo381_source_trace.h",
    "tests/geo300_scene_generator.py",
    "tests/test_geo261_native_kernel.py",
    "tests/test_geo261_wood_world_validation.py",
    "tests/diagnostics/r381_equiv/withdrawal.py",
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class WithdrawalResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.success_ids = []
        self.failure_messages = {}

    def addSuccess(self, test):
        self.success_ids.append(test.id())
        super().addSuccess(test)

    def addFailure(self, test, error):
        self.failure_messages[test.id()] = str(error[1])
        super().addFailure(test, error)


def verify_witnesses(output, binding, target):
    """Original work lines are printed only after each complete byte comparison."""
    stdout = (output / "stdout.bin").read_text(encoding="utf-8")
    pattern = (r"^" + re.escape(target.WORK_MARKER) +
               r" n=(111|512) before=(\{[^\n]*\}) after=(\{[^\n]*\}) graph_bytes=([0-9]+)$")
    matches = list(re.finditer(pattern, stdout, re.MULTILINE))
    require([int(match[1]) for match in matches] == [111, 512],
            "Both original 111/512 complete-byte witnesses are required")
    witnesses = []
    for match in matches:
        count, before, after, graph_bytes = (int(match[1]), json.loads(match[2]),
                                            json.loads(match[3]), int(match[4]))
        require(graph_bytes > 100 and before == after,
                "The withdrawn builds must perform the same nonempty comparison work")
        require(all(value > 0 for value in after["generic_memcmp"][:3]),
                "All three withdrawn short-key paths must actually use generic memcmp")
        receipts = []
        for name, variant in (("withdrawn-legacy-" + str(count), "legacy"),
                              ("fixed-current-" + str(count), "current")):
            sample = output / "samples" / name
            receipt = json.loads((sample / "receipt.json").read_text(encoding="utf-8"))
            require(receipt["exit"] == 0 and receipt["variant"] == variant,
                    "A failed child is not a withdrawal witness: " + name)
            require(receipt["target_source_sha256"] == binding["withdrawn_source_sha256"] and
                    receipt["comparator_source_sha256"] == binding["withdrawn_source_sha256"] and
                    receipt["instrumented_source_sha256"] == binding["instrumented_source_sha256"],
                    "Child source binding differs from the private withdrawal: " + name)
            require(receipt["graph_bytes"] == graph_bytes and receipt["work"] == after and
                    (sample / "graph.bin.gz").is_file(), "Missing complete graph evidence: " + name)
            receipts.append(receipt)
        require(all(receipts[0][key] == receipts[1][key]
                    for key in ("stdout_sha256", "stderr_sha256", "graph_sha256", "graph_bytes")),
                "The retained exact-byte receipts must agree")
        witnesses.append({"count": count, "graph_bytes": graph_bytes,
                          "graph_sha256": receipts[0]["graph_sha256"], "work": after})
    return witnesses


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "r381-optimization-withdrawal/1", "accepted_withdrawal": False,
              "diagnostic_exit": 2, "root": str(ROOT), "baseline_and_restore_run_here": False}
    write_json(output / "summary.json", report)
    original_log = os.environ.get("GEO381_EQUIV_LOG")
    withdrawn_class = None
    with (output / "stdout.bin").open("w", encoding="utf-8", newline="", buffering=1) as stdout, \
            (output / "stderr.bin").open("w", encoding="utf-8", newline="", buffering=1) as stderr, \
            redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            from tests import test_geo381_key_exact as target

            inputs = {name: sha((ROOT / name).read_bytes()) for name in INPUTS}
            source_path = ROOT / "geometry-core/kernel/source.c"
            original_bytes = source_path.read_bytes()
            original = source_path.read_text(encoding="utf-8")
            withdrawn = target.legacy_comparator(original)
            require(withdrawn != original, "The input must still contain the optimization being withdrawn")
            require(target.legacy_comparator(withdrawn) == withdrawn, "Withdrawal must be idempotent")
            instrumented = target.counted_source(withdrawn)
            binding = {"inputs_sha256": inputs, "original_source_sha256": sha(original_bytes),
                       "original_semantic_source_sha256": sha(original.encode()),
                       "withdrawn_source_sha256": sha(withdrawn.encode()),
                       "instrumented_source_sha256": sha(instrumented.encode()),
                       "samples_target_source_is": "private withdrawn class.source",
                       "test_methods": list(METHODS)}
            write_json(output / "source-binding.json", binding)
            (output / "source-original.c").write_bytes(original_bytes)
            (output / "source-withdrawn.c").write_bytes(withdrawn.encode())
            (output / "source-instrumented.c").write_bytes(instrumented.encode())

            class WithdrawnExactShortKeys(target.ExactShortKeys):
                @classmethod
                def setUpClass(cls):
                    super().setUpClass()
                    require(cls.source == original and cls.old_source == withdrawn,
                            "Source changed between binding and original suite setup")
                    cls.source = withdrawn
                    cls.old_source = target.legacy_comparator(cls.source)

            withdrawn_class = WithdrawnExactShortKeys
            loader = unittest.TestLoader()
            require(loader.getTestCaseNames(withdrawn_class) == list(METHODS),
                    "The diagnostic must run exactly the original three tests")
            for name in METHODS:
                require(getattr(withdrawn_class, name) is getattr(target.ExactShortKeys, name),
                        "An original test method was replaced: " + name)
            ids = {name: withdrawn_class(name).id() for name in METHODS}
            os.environ["GEO381_EQUIV_LOG"] = str(output / "samples")
            result = unittest.TextTestRunner(stream=stderr, verbosity=2,
                                             resultclass=WithdrawalResult).run(
                                                 loader.loadTestsFromTestCase(withdrawn_class))
            stdout.flush()
            stderr.flush()
            report["tests"] = {"run": result.testsRun, "passed": result.success_ids,
                               "failures": result.failure_messages,
                               "errors": [test.id() for test, _ in result.errors],
                               "skipped": [(test.id(), reason) for test, reason in result.skipped],
                               "expected_failures": [test.id() for test, _ in result.expectedFailures],
                               "unexpected_successes": [test.id() for test in result.unexpectedSuccesses]}
            require(result.testsRun == 3 and len(result.failures) == 1 and not result.errors and
                    not result.skipped and not result.expectedFailures and not result.unexpectedSuccesses,
                    "Require exactly three tests, one failure and zero errors/skips")
            require(set(result.success_ids) == {ids[name] for name in METHODS[:2]} and
                    len(result.success_ids) == 2, "Both original semantic tests must pass")
            failure_id = ids[METHODS[2]]
            require(result.failures[0][0].id() == failure_id and
                    result.failure_messages[failure_id].endswith(target.WORK_MARKER + " n=111"),
                    "Only the original named short-comparison budget may fail")
            report["complete_byte_witnesses"] = verify_witnesses(output, binding, target)
            require({name: sha((ROOT / name).read_bytes()) for name in INPUTS} == inputs,
                    "Checkout inputs changed during the withdrawal run")
            report.update(accepted_withdrawal=True, diagnostic_exit=1, checkout_inputs_unchanged=True)
        except BaseException as error:
            report.update(error_type=type(error).__name__, error=str(error))
            traceback.print_exc()
        finally:
            if original_log is None:
                os.environ.pop("GEO381_EQUIV_LOG", None)
            else:
                os.environ["GEO381_EQUIV_LOG"] = original_log
            build = getattr(withdrawn_class, "build", None)
            if build is not None:
                write_json(output / "build-log.json", getattr(build, "logs", []))
    report["streams"] = {name: {"sha256": sha((output / name).read_bytes()),
                               "bytes": (output / name).stat().st_size}
                         for name in ("stdout.bin", "stderr.bin")}
    write_json(output / "summary.json", report)
    print(("EXPECTED WITHDRAWAL FAILURE" if report["accepted_withdrawal"] else "INVALID WITHDRAWAL") +
          "; exit=" + str(report["diagnostic_exit"]) + "; evidence=" + str(output), flush=True)
    return report["diagnostic_exit"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="New evidence directory; must not exist")
    args = parser.parse_args()
    try:
        output = args.out.expanduser().resolve()
        require(not any(char in str(path) for path in (ROOT, output) for char in "\n\r\0"),
                "Paths must not contain command delimiters")
        return run(output)
    except BaseException as error:
        print("INVALID WITHDRAWAL; infrastructure errors never count as a kill: " + str(error),
              file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
