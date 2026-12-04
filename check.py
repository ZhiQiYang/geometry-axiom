"""Check a clean, disposable merge checkout using the original repository tools."""
import json
import subprocess
from pathlib import Path

cfg = json.loads(Path("../control/config.json").read_bytes())
out = Path("../out")
out.mkdir()
statuses = {}


def difference(a, b, option):
    return subprocess.check_output(["git", "diff", "--no-renames", "--abbrev=40", option, "-z", a, b])


def step(name, *args):
    result = subprocess.run(args, capture_output=True)
    (out / (name + ".stdout")).write_bytes(result.stdout)
    (out / (name + ".stderr")).write_bytes(result.stderr)
    statuses[name] = result.returncode
    print(name, result.returncode, flush=True)
    if result.returncode:
        print(result.stdout.decode(errors="replace")[-1200:], result.stderr.decode(errors="replace")[-1200:], flush=True)
    return result.returncode


base, cost, evidence, head = [cfg[k] for k in ("base", "cost", "evidence", "head")]
assert subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == head
assert difference(base, cost, "--raw") == difference(evidence, head, "--raw")
assert difference(base, evidence, "--raw") == difference(cost, head, "--raw")
cost_paths = difference(base, cost, "--name-only").decode().split("\0")[:-1]
ev_paths = difference(base, evidence, "--name-only").decode().split("\0")[:-1]
assert "tests/test_b188_face_delete_key.js" in cost_paths
assert ev_paths and all(p.startswith((".github/evidence/architecture/", ".github/evidence/mutations/")) for p in ev_paths)
assert set(ev_paths).isdisjoint(cost_paths)
(out/"inputs.json").write_text(json.dumps(dict(refs=cfg, cost=cost_paths, evidence=ev_paths), indent=2) + "\n")
python = ["python3", "-B"]
for name, parent in (("cost",cost),("evidence",evidence)):
    step("retain-"+name, *python, ".github/scripts/evidence_candidate_monotonic.py", "--root", ".", "--base",parent,"--head",head)
step("architecture", *python, ".github/scripts/evidence_architecture.py", "check", "--root", ".")
if step("materialize", *python, ".github/scripts/evidence_records.py","materialize","--root",".") == 0:
    step("strict", *python, "tests/mutate.py","--check")
for name in ("test_b188_face_delete_key", "test_source_schedule_app"):
    step(name, "node", "--test", "--test-reporter=tap", "tests/"+name+".js")
(out/"status.json").write_text(json.dumps(statuses, indent=2) + "\n")
assert "strict" in statuses and all(x == 0 for x in statuses.values()), statuses
