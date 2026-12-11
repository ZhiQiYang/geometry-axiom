"""Hosted audit of the reviewed W8 and RC routes at the joint product commit."""
from pathlib import Path
import hashlib
import re
import subprocess
import sys

suite = Path("tests/test_geo314_commit_paths.py")
batch = Path("geometry-web/framing_template_batch_bridge.inc")
single = Path("geometry-web/framing_template_bridge.inc")
for path, blob in (
    (suite, "9b6760ca50d07ebfe68271b7c8b8cae4f8216ce4"),
    (batch, "56a55a0f8bdce4f1bafc3dff838026a8dee3d777"),
    (single, "1f7c01559f06f9d2ba8663e7c823abf26e931f75"),
):
    if subprocess.check_output(["git", "hash-object", str(path)], text=True).strip() != blob:
        raise RuntimeError(f"Unexpected source: {path}")

publish = "test_publication_routes_have_reviewed_submission_or_replacement_classification"
validate = "test_revalidation_and_staged_routes_are_an_exact_reviewed_inventory"
baseline = "test_submission_baselines_and_replay_restoration_are_exact"


def run(label, expected=(), markers=()):
    result = subprocess.run([sys.executable, "-B", str(suite), "-v"], capture_output=True, text=True)
    log = result.stdout + result.stderr
    Path("../results", label + ".txt").write_text(log, encoding="utf-8")
    failures = re.findall(r"^FAIL: (test_\w+)", log, re.M)
    print(label, result.returncode, failures, flush=True)
    summary = f"FAILED (failures={len(expected)})" if expected else "OK"
    if (not re.search(r"^Ran 12 tests in ", log, re.M) or log.strip().splitlines()[-1] != summary
            or result.returncode != int(bool(expected)) or sorted(failures) != sorted(expected)
            or any(marker not in log for marker in markers)):
        print(log[-3200:])
        raise RuntimeError(label)


def withdraw(label, path, old, new, expected, markers):
    original = path.read_bytes()
    if original.count(old) != 1:
        raise RuntimeError(f"{label}: source anchor not unique")
    try:
        path.write_bytes(original.replace(old, new))
        run(label, expected, markers)
    finally:
        path.write_bytes(original)
    run(label + "-restored")


run("before", (publish, validate, baseline))
subprocess.run(["git", "apply", "../audit/geo314v2.diff"], check=True)
run("fixed")
for name, old, new in (
    ("discard", b"g_subgrid_before=b->before;", b"g_subgrid_before=NULL;"),
    ("leak", b"g_subgrid_before=previous;", b""),
):
    withdraw(name, batch, old, new, (baseline,), ("I24 baseline setup/restore changed",))

withdraw("rc-validation", single,
         b"if(framing_template_put_host(w,c)&&world_revalidate(w))framing_template_rc_wall_keys(w,c);",
         b"if(framing_template_put_host(w,c))framing_template_rc_wall_keys(w,c);",
         (validate, baseline), ("I24 world validation route changed", "N6_G314_BASELINE_HAS_REJECTION_AND_BOTH_VALIDATIONS"))
withdraw("rc-fallthrough", single,
         b"framing_template_rc_diagnostic(c,NULL);ok=eng_fail(c->plan.reason);goto done;",
         b"framing_template_rc_diagnostic(c,NULL);ok=eng_fail(c->plan.reason);",
         (validate,), ("N6_G314_HOST_ONLY_DIAGNOSTIC_MUST_REJECT_AND_RESTORE",))
run("restored")
print("test file", hashlib.sha256(suite.read_bytes()).hexdigest())
