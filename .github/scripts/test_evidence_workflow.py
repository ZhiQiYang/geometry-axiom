"""Contract tests for the evidence entry points, without launching CI jobs."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


def job(text, name):
    match = re.search(r"(?m)^  " + re.escape(name) + r":\n", text)
    if match is None:
        return ""
    following = re.search(r"(?m)^  [a-z][a-z0-9-]*:\n", text[match.end():])
    return text[match.start():match.end() + following.start()] if following else text[match.start():]


EVIDENCE_STEP = "Verify evidence self-tests and checkout freshness"
SELF_TESTS = ("test_evidence_records.py", "test_evidence_candidates.py", "test_evidence_train.py",
              "test_evidence_candidate_monotonic.py", "test_evidence_architecture.py",
              "test_evidence_workflow.py")
FRESHNESS = ("evidence_records.py", "evidence_architecture.py")
STUB = """import os, pathlib, sys
name = pathlib.Path(__file__).name
(pathlib.Path(os.environ["STUB_RAN"]) / name).write_text(" ".join(sys.argv[1:]))
print("STUB-OUTPUT " + name)
sys.exit(7 if name in os.environ["STUB_FAIL"].split(",") else 0)
"""


def step_script(text, name=EVIDENCE_STEP):
    """The literal `run: |` body of one step, as GitHub's bash receives it."""
    lines = text.splitlines()
    start = lines.index("      - name: " + name)
    run = next(index for index in range(start + 1, len(lines)) if lines[index].strip() == "run: |")
    body = []
    for line in lines[run + 1:]:
        if line.strip() and not line.startswith(" " * 10):
            break
        body.append(line[10:])
    return "\n".join(body) + "\n"


def run_step(script, failing=()):
    """Run the step body against stub checks; return (exit code, output, stubs that ran)."""
    with tempfile.TemporaryDirectory(prefix="evidence-step-") as temporary:
        root = Path(temporary)
        scripts = root / ".github/scripts"
        scripts.mkdir(parents=True)
        for name in SELF_TESTS + FRESHNESS:
            (scripts / name).write_text(STUB, encoding="utf-8")
        (root / "ran").mkdir()
        (root / "runner-temp").mkdir()
        bin_dir = root / "bin"
        bin_dir.mkdir()
        (bin_dir / "python3").symlink_to(sys.executable)
        environment = dict(os.environ, RUNNER_TEMP=str(root / "runner-temp"), STUB_RAN=str(root / "ran"),
                           STUB_FAIL=",".join(failing), PATH=str(bin_dir) + os.pathsep + os.environ["PATH"])
        # GitHub's default `shell: bash` is `bash --noprofile --norc -eo pipefail {0}`.
        process = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
                                 cwd=root, env=environment, capture_output=True, text=True, timeout=120)
        ran = sorted(path.name for path in (root / "ran").iterdir())
    return process.returncode, process.stdout + process.stderr, ran


def step_problems(script):
    """Every check must run, every output must be shown, and any failing exit must fail the step."""
    code, output, ran = run_step(script)
    if code != 0:
        return [f"EVIDENCE_STEP_FAILS_WHEN_ALL_PASS: exit={code}"]
    missing = sorted(set(SELF_TESTS + FRESHNESS) - set(ran))
    if missing:
        return ["EVIDENCE_STEP_CHECK_NOT_RUN: " + ", ".join(missing)]
    hidden = [name for name in SELF_TESTS + FRESHNESS if "STUB-OUTPUT " + name not in output]
    if hidden:
        return ["EVIDENCE_STEP_OUTPUT_HIDDEN: " + ", ".join(hidden)]
    for name in SELF_TESTS + FRESHNESS:
        code, output, _ = run_step(script, failing=(name,))
        if code == 0:
            return ["EVIDENCE_STEP_EXIT_SWALLOWED: " + name]
        if "STUB-OUTPUT " + name not in output:
            return ["EVIDENCE_STEP_FAILURE_OUTPUT_HIDDEN: " + name]
    return []


class EvidenceWorkflowTests(unittest.TestCase):
    def read(self, name):
        return (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")

    def test_architecture_refresh_does_not_dispatch_mutants(self):
        path = ROOT / ".github/workflows/architecture-evidence.yml"
        self.assertTrue(path.is_file(), "architecture-only refresh needs an independent official CI entry point")
        text = path.read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", text)
        self.assertIn("timeout-minutes: 15", job(text, "architecture"))
        self.assertIn("python3 -B .github/scripts/architecture_evidence.py --out", text)
        self.assertIn("python3 -B .github/scripts/evidence_architecture.py import", text)
        self.assertNotIn("mutation_evidence.py", text)
        self.assertNotIn("tests/mutate.py", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("contents: read", text)

    def test_full_mutation_workflow_keeps_original_execution_and_packages_architecture(self):
        text = self.read("mutation-evidence.yml")
        architecture = job(text, "architecture")
        self.assertIn(".github/scripts/evidence_architecture.py import", architecture,
                      "full ME must publish the same immutable architecture format as the independent route")
        self.assertLess(architecture.index("architecture_evidence.py --out"),
                        architecture.index("evidence_architecture.py import"))
        self.assertIn(".github/scripts/mutation_evidence.py run", job(text, "execute"))
        self.assertIn("timeout-minutes: 45", job(text, "execute"))
        self.assertIn(".github/scripts/mutation_evidence.py verify", job(text, "verify"))
        self.assertIn("timeout-minutes: 10", job(text, "verify"))

    def test_native_materializes_before_original_pinned_ledger_check(self):
        text = self.read("integration-tests.yml")
        native = job(text, "native")
        command = "python3 -B .github/scripts/evidence_records.py materialize"
        self.assertIn(command, native,
                      "run_all pins tests/mutants_results.json; it must read the checked repo store view")
        self.assertLess(native.index(command), native.index("python3 tests/run_all.py --build"))
        self.assertIn("timeout-minutes: 35", native)
        # NSN: the matrix follows the single CI_SHARD_COUNT in tests/native_shards.py.
        count = re.search(r"(?m)^CI_SHARD_COUNT = ([1-9][0-9]*)$",
                          (ROOT / "tests/native_shards.py").read_text(encoding="utf-8"))
        self.assertIsNotNone(count, "NSN_CI_SHARD_COUNT_SINGLE_SOURCE")
        self.assertIn("shard: [" + ", ".join(str(i) for i in range(1, int(count[1]) + 1)) + "]", native)
        self.assertNotIn("MUTATE_RESULTS", native)
        self.assertIn("timeout-minutes: 5", job(text, "native-complete"))

    def test_repo_store_is_a_required_unconditional_check(self):
        text = self.read("integration-tests.yml")
        evidence = job(text, "evidence-store")
        self.assertTrue(evidence, "stored current-source evidence must have its own CI gate")
        self.assertNotRegex(evidence, r"(?m)^    if:")
        self.assertNotIn("continue-on-error", evidence)
        for test in ("test_evidence_records.py", "test_evidence_candidates.py", "test_evidence_train.py",
                     "test_evidence_candidate_monotonic.py", "test_evidence_architecture.py",
                     "test_evidence_workflow.py"):
            self.assertIn("python3 -B .github/scripts/" + test, evidence,
                          "Y5_REQUIRED_CANDIDATE_AND_TRAIN_GATES: " + test)
        self.assertIn("python3 -B .github/scripts/evidence_candidate_monotonic.py", evidence,
                      "Y5_CANDIDATE_SUBSET_REQUIRED_GATE")
        self.assertIn("github.event.pull_request.base.sha || github.event.before", evidence,
                      "Y5_CANDIDATE_SUBSET_BASE_BOUND")
        self.assertIn("HEAD_SHA: ${{ github.sha }}", evidence,
                      "Y5_CANDIDATE_SUBSET_HEAD_BOUND")
        self.assertIn("python3 -B .github/scripts/evidence_records.py check", evidence)
        self.assertIn("python3 -B .github/scripts/evidence_architecture.py check", evidence)
        self.assertIn("timeout-minutes: 5", evidence)

    def test_evidence_step_runs_every_check_and_fails_on_any_exit(self):
        # Executes the real step body with stub checks: all eight run, every
        # log is printed, and each single failing check fails the whole step.
        self.assertEqual(step_problems(step_script(self.read("integration-tests.yml"))), [])

    def test_evidence_step_guard_detects_a_dropped_check(self):
        script = step_script(self.read("integration-tests.yml"))
        for name in SELF_TESTS + FRESHNESS:
            with self.subTest(dropped=name):
                lines = [line for line in script.split("\n")
                         if not re.search(r"\.github/scripts/" + re.escape(name) + r"\b", line)]
                mutant = "\n".join(lines)
                self.assertNotEqual(mutant, script, "mutation did not apply: " + name)
                problems = step_problems(mutant)
                self.assertTrue(problems and problems[0].startswith("EVIDENCE_STEP_CHECK_NOT_RUN: ")
                                and name in problems[0], problems)

    def test_evidence_step_guard_detects_a_swallowed_exit_code(self):
        script = step_script(self.read("integration-tests.yml"))
        mutations = {
            "wait result ignored": ('wait "${pids[$index]}" || rc=$?', 'wait "${pids[$index]}" || true'),
            "failure not recorded": ('failed+=("$name=$rc")', ':'),
            "final status ignored": ("(( ${#failed[@]} == 0 ))", "true"),
            "freshness chain without errexit": ("freshness() (\n  set -e\n", "freshness() (\n  set +e\n"),
        }
        for label, (old, new) in mutations.items():
            with self.subTest(mutation=label):
                self.assertEqual(script.count(old), 1, "mutation anchor moved: " + label)
                problems = step_problems(script.replace(old, new))
                self.assertTrue(problems and problems[0].startswith("EVIDENCE_STEP_EXIT_SWALLOWED: "), problems)

    def test_evidence_bytes_survive_an_autocrlf_checkout(self):
        paths = (
            ".github/evidence/mutations/objects/fixture.json",
            ".github/evidence/architecture/key/receipt/architecture-unit.stderr",
            "tests/mutants_results.json",
            "geometry-core/domain-decoupling/PRODUCT-ARCHITECTURE.md",
            "geometry-core/domain-decoupling/product-architecture-receipt.json",
            "geometry-core/domain-decoupling/product-architecture-scan.json",
        )
        raw = b"original evidence bytes\nsecond line\n"
        with tempfile.TemporaryDirectory(prefix="r214-checkout-bytes-") as temporary:
            root = Path(temporary)
            (root / ".gitattributes").write_bytes((ROOT / ".gitattributes").read_bytes())
            for relative in (*paths, "unprotected-control.txt"):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            commands = (("init", "-q"), ("add", "-A"),
                        ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                         "commit", "-qm", "original raw fixture"))
            for command in commands:
                subprocess.run(["git", "-c", "core.autocrlf=false", *command], cwd=root,
                               check=True, capture_output=True)
            for relative in (*paths, "unprotected-control.txt"):
                (root / relative).unlink()
            subprocess.run(["git", "-c", "core.autocrlf=true", "checkout", "--force", "HEAD", "--", "."],
                           cwd=root, check=True, capture_output=True)
            self.assertEqual((root / "unprotected-control.txt").read_bytes(), raw.replace(b"\n", b"\r\n"))
            for relative in paths:
                with self.subTest(path=relative):
                    self.assertEqual((root / relative).read_bytes(), raw,
                                     "checkout must preserve the bytes committed by the evidence producer")


if __name__ == "__main__":
    unittest.main(verbosity=2)
