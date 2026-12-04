"""Run on the hosted runner in a sparse, disposable product checkout."""
import json
import re
import subprocess
import sys
from pathlib import Path

out = Path("../out")
out.mkdir(exist_ok=True)
targets = json.loads(Path(sys.argv[1]).read_text())
test = Path(targets["path"])
app = Path("geometry-web/app.js")
original = app.read_bytes()
records = {}


def run(label, expected, message=None):
    result = subprocess.run(["node", "--test", "--test-reporter=tap", str(test)],
                            capture_output=True)
    (out / (label + ".tap")).write_bytes(result.stdout)
    (out / (label + ".stderr")).write_bytes(result.stderr)
    text = result.stdout.decode()
    failed = re.findall(r"^not ok [0-9]+ - (.*)$", text, re.MULTILINE)
    assert re.search(r"^# tests 12$", text, re.MULTILINE), text[-600:]
    assert result.returncode == int(expected > 0) and len(failed) == expected, (label, result.returncode, failed)
    if message:
        assert message in text, (label, message)
    if expected == 1:
        assert failed[0].startswith("B188_D04_SCOPE: "), failed
    records[label] = {"exit": result.returncode, "failed": failed, "required": message}


def fixture_at(sha):
    test.write_bytes(subprocess.check_output(["git", "show", sha + ":" + str(test)]))


fixture_at(targets["source"])
run("original", 10, "feReadonly is not defined")
fixture_at(targets["T"])
run("named-red", 10, "B188_D04_SHIPPING_READONLY_GUARD")
fixture_at(targets["P"])
run("fixed", 0)
controls = [
    ("keyboard", b'if (face && (feReadonly() || fe.sel?.kind === "skeleton") &&',
     b'if (false && (feReadonly() || fe.sel?.kind === "skeleton") &&', "B188_D04_PROTECTED_KEY_CONSUMED"),
    ("direct", b'async function feDeleteTimber(id) {\n  if (feReadonly() || fe.sel?.kind === "skeleton") return;',
     b'async function feDeleteTimber(id) {', "B188_D04_PROTECTED_ZERO_EFFECTS"),
]
for name, before, after, message in controls:
    assert original.count(before) == 1
    app.write_bytes(original.replace(before, after, 1))
    try:
        run("withdraw-" + name, 1, message)
    finally:
        app.write_bytes(original)
    run("restore-" + name, 0)
fixture_at(targets["T"])
run("withdraw-fixture", 10, "B188_D04_SHIPPING_READONLY_GUARD")
fixture_at(targets["P"])
run("restore-fixture", 0)
assert subprocess.check_output(["git", "diff", "--", str(test), str(app)]) == b""
(out / "summary.json").write_text(json.dumps({"targets": targets, "results": records}, indent=2) + "\n")
