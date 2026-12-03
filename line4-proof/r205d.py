"""Record the train repair, both independent withdrawals, and the actual registered suite."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

base = "194fd522504af370867c18ae58c94bae7f1857a8"
head = "97c332c25a516ebd176728bfc4916b76984001a1"
root = Path.cwd().resolve()
out = Path(os.environ["RUNNER_TEMP"]) / "r205d"
out.mkdir()
before = out.parent / "r205d-unfixed"
test = Path("tests/test_derived_host_presentation.js")
adversary = Path("tests/diagnostics/derived_host_registry_adversary.py")
history = "R205D_HISTORY_USES_VERIFIED_AGGREGATION_WITH_UNCHANGED_OLD_COUNTS"
receipt = "R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION"
missing = "R205D_TARGET_NATIVE_RECEIPT: R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]"
name = "node:derived_host_presentation"
pointer = "8ae05d9e9ba524552b0ddb6cd28f36a4c081d94c39f496288c2ce2f8632f6fff"
cases = []

def invoke(label, argv, *, cwd=root, status=0, contains=(), results=()):
    proc = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=420)
    log = (proc.stdout + proc.stderr).decode(errors="replace")
    (out / (label + ".stdout")).write_bytes(proc.stdout)
    (out / (label + ".stderr")).write_bytes(proc.stderr)
    passed = proc.returncode == status and all(s in log for s in contains)
    for verdict, title in results:
        passed = passed and bool(re.search(r"^" + verdict + r" \d+ - " + re.escape(title) + r"\s*$", log, re.M))
    cases.append({"case":label, "exit":proc.returncode, "expected_exit":status, "verified":passed,
                  "argv":list(map(str,argv)), "expected_markers":list(contains), "expected_TAP":list(results)})
    (out / "cases.json").write_text(json.dumps({"head":head, "base":base, "cases":cases}, indent=2))
    print(label, "verified=" + str(passed), "exit=" + str(proc.returncode), flush=True)
    if not passed:
        print(log[-7000:], flush=True)

def node(*labels):
    return ["node","--test","--test-reporter=tap","--test-name-pattern","|".join(labels), str(test)]

def git(*args):
    return subprocess.check_output(["git", *args])

assert git("rev-parse","HEAD").decode().strip() == head
assert git("rev-parse","HEAD^").decode().strip() == base
subprocess.run(["git","worktree","add","--detach",str(before),base], check=True)
invoke("unfixed-both",node(history,receipt),cwd=before,status=1,
       contains=("R205D_HISTORY_EXACT_LEGACY_COUNTS","R205D_FAKE_COST_ORIGINAL_RECEIPT_JUDGE"),
       results=[("not ok",history),("not ok",receipt)])
invoke("fixed-both",node(history,receipt),results=[("ok",history),("ok",receipt)])
for filename, title, marker in ((test,history,"R205D_HISTORY_EXACT_LEGACY_COUNTS"),
                                 (adversary,receipt,"R205D_FAKE_COST_ORIGINAL_RECEIPT_JUDGE")):
    raw = filename.read_bytes()
    old = (before / filename).read_bytes()
    assert raw != old
    try:
        filename.write_bytes(old)
        invoke("withdraw-" + title,node(title),status=1,contains=[marker],results=[("not ok",title)])
    finally:
        filename.write_bytes(raw)
    invoke("restore-" + title,node(title),results=[("ok",title)])
invoke("real-receipt-rejection",[sys.executable,"-B",str(adversary)],status=1,contains=[missing])
raw = (out / "real-receipt-rejection.stderr").read_text()
assert [ln for ln in raw.splitlines() if ln.startswith("R205D_TARGET_NATIVE_RECEIPT:")] == [missing]
sys.path.insert(0, str(root / "tests"))
import native_registry
profile = native_registry.timing_profile(root)
record, = [r for r in native_registry.load_registry(root) if r["name"] == name]
source = root / "tests/registry-evidence/native" / (pointer + ".json")
assert hashlib.sha256(source.read_bytes()).hexdigest() == pointer
original = native_registry._receipt_original(json.loads(source.read_bytes()))
assert original["suite_binding"] == native_registry.measurement_binding(root,record)
assert record["expected"]["count"] == original["rows"][0]["passed"] == 31
(out / "receipt-verification.json").write_text(json.dumps({"head":head,"digest":pointer,
    "registered_cost":profile["added"][name],"binding":original["suite_binding"],"original":original["rows"][0]},indent=2))
invoke("registered-suite",[sys.executable,"-B","tests/run_all.py","--build","--only",name,"--report",str(out/"registered.json")])
actual = json.loads((out / "registered.json").read_bytes())
row, = actual["rows"]
assert row["name"] == name and row["total"] == row["passed"] == 31 and not row["failed"] and row["ran"]
assert all(c["verified"] for c in cases) and not git("diff","--name-only","HEAD")
print("Verified the complete registered suite (31/31), original receipt bytes, and both named withdrawals.")
