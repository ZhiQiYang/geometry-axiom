"""Run the repository CLI unmodified before, during, and after a one-pin withdrawal."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

root = Path.cwd()
out = root.parent / "output"
out.mkdir()
sys.path.insert(0, str(root / "tests"))
import architecture_contract as contract

fixed = "420250c9a3d924f2b3c787942b1b28ea97f4568a"
parent = "17213e6a65d978ffbd9158d5b558ed8c61d76215"
old = "735122184318cd1ca6f0c4af87d7bea068741ef638240b65f93962f3e9a3cd47"
new = "738a6fbd1f09e0294a5e2654c777902254ad385fe0df33ba3d392d2c435c17b8"
target = "geometry-web/uiux_review_test.js"
wrapper = Path("geometry-core/domain-decoupling/product-architecture.json")
relative = "product-architecture.d/exclusions/" + target + ".json"
fragment = wrapper.parent / relative
manifest = contract.load_manifest(wrapper)

def git(*args):
    return subprocess.check_output(["git", *args])

def record(file, value):
    (out / file).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def scan(label, expected):
    proc = subprocess.run([sys.executable,"-B","tests/architecture_contract.py","--root",".","--manifest",wrapper.as_posix()], capture_output=True)
    (out / (label + ".json")).write_bytes(proc.stdout)
    (out / (label + ".stderr.txt")).write_bytes(proc.stderr)
    print(label, "exit", proc.returncode, flush=True)
    assert proc.returncode == expected
    result = json.loads(proc.stdout)
    print(label, "sources", len(result["sources"]), "edges", len(result["edges"]), "diagnostics", result["diagnostics"], flush=True)
    return result

assert git("rev-parse","HEAD").decode().strip() == fixed
assert git("rev-parse","HEAD^").decode().strip() == parent
assert git("diff","--name-only",parent,fixed).decode().splitlines() == [fragment.as_posix()]
assert hashlib.sha256(Path(target).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == new
fixed_bytes = fragment.read_bytes()
old_bytes = git("show",parent+":"+fragment.as_posix())
assert old_bytes.count(old.encode()) == 1 and old_bytes.replace(old.encode(), new.encode()) == fixed_bytes
assert contract.fragment_manifest_files(manifest)[relative] == fixed_bytes
old_manifest = copy.deepcopy(manifest)
entry, = [row for row in old_manifest["exclusions"] if row["path"] == target]
assert entry["sha256"] == new and entry["hashMode"] == "lf"
entry["sha256"] = old
assert contract.fragment_manifest_files(old_manifest)[relative] == old_bytes
needle = b"uiux_review_test"
owned = [row["path"] for row in manifest["sources"]]
incoming = [path for path in owned if needle in Path(path).read_bytes()]
assert not incoming, incoming
driver = "geometry-web/cdp_test.js"
callers = [line for line in Path(driver).read_text(encoding="utf-8").splitlines() if "uiux_review_test" in line]
assert len(callers) == 1 and "require('./uiux_review_test.js')" in callers[0]
assert "module.exports = async function uiuxReview" in Path(target).read_text(encoding="utf-8")
record("audit.json", {"fixed":fixed,"parent":parent,"fragment":fragment.as_posix(),"from":old,"to":new,"reviewedEntry":entry,"ownedSourceCount":len(owned),"productReferences":incoming,"cdpCaller":callers,"cdpTestDriver":driver})
(out / "one-pin.diff").write_bytes(git("diff",parent,fixed,"--",fragment.as_posix()))
green = scan("fixed-green", 0)
assert green["ok"] and green["diagnostics"] == []
try:
    fragment.write_bytes(old_bytes)
    assert git("diff","--name-only").decode().splitlines() == [fragment.as_posix()]
    red = scan("withdrawn-old-pin", 1)
    assert red["ok"] is False and red["diagnostics"] == [{
        "path":target, "line":1, "code":"EXCLUSION_DIGEST",
        "message":"immutable lf digest is absent or mismatched","direction":"","chain":[],
    }]
finally:
    fragment.write_bytes(fixed_bytes)
assert git("status","--porcelain") == b""
restored = scan("restored-green", 0)
assert restored == green
