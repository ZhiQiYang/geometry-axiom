import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

here = Path(__file__).resolve().parent
out = Path(os.environ["RUNNER_TEMP"]) / "18-9-raw"
out.mkdir()
meta = json.loads((here/"inputs.json").read_bytes())
events = []

def sha(data):
    return hashlib.sha256(data).hexdigest()

def capture(label, argv, expected, suite=None, failures=()):
    r = subprocess.run(argv, capture_output=True)
    text = (r.stderr + r.stdout).decode(errors="replace")
    record = {"step":label, "argv":argv, "cwd":os.getcwd(), "exit":r.returncode, "revision":os.environ["GITHUB_SHA"]}
    for key, data in [("stdout",r.stdout),("stderr",r.stderr)]:
        raw = out/(label+"."+key)
        raw.write_bytes(data)
        record[key] = {"file":raw.name,"bytes":len(data),"sha256":sha(data)}
    events.append(record)
    (out/"events.json").write_text(json.dumps(events,ensure_ascii=False,indent=2))
    print(label, r.returncode, flush=True)
    if r.returncode != expected:
        raise RuntimeError(text[-6000:])
    if suite is None:
        return
    if suite == "node":
        assert re.search(r"(?:ℹ|#) tests 3\b",text),text[-4000:]
        assert re.search(r"(?:ℹ|#) fail "+str(len(failures))+r"\b",text), text[-4000:]
        for key in ["skipped","cancelled","todo"]:
            assert re.search(r"(?:ℹ|#) "+key+r" 0\b",text),text[-4000:]
        for failure in failures:
            assert failure in text and "ERR_ASSERTION" in text,text[-4000:]
    else:
        actual=re.findall(r"^FAIL: ([^\n]+)$",text,re.M)
        assert sorted(actual)==sorted(failures), (label,actual,failures)
        assert re.search(r"^Ran "+str(meta["counts"][suite])+r" tests? in ", text,re.M), text[-4000:]
        assert not re.search(r"^ERROR: |errors=[1-9]|skipped=[1-9]",text,re.M), text[-4000:]
        if failures:
            assert text.count("AssertionError:")>=len(failures), text[-4000:]

def test(label, suite, expected, failures=()):
    path=meta["targets"][suite]
    argv=["node","--test",path] if suite=="node" else [sys.executable, "-B" if suite=="diag" else "-I",path]
    capture(label,argv,expected,suite,failures)

def apply(item):
    path=here/(item+".patch")
    assert sha(path.read_bytes())==meta["sha"][item]
    for flags in (["--check"],[]):
        capture(item+("-check" if flags else "-apply"),["git","apply","--whitespace=nowarn",*flags,str(path)],0)

apply("01T")
test("01T-red","diag",1,meta["named"]["diag"])
apply("01P")
test("01P-green","diag",0)
apply("02T")
for suite in ["verifier","service","node"]:
    test("02T-red-"+suite,suite,1,meta["named"][suite])
apply("02P")
for suite in ["verifier","service","node"]:
    test("02P-green-"+suite,suite,0)
for case in meta["withdrawals"]:
    path=Path(case["path"])
    source=path.read_bytes()
    assert sha(source)==case["sha"] and source.count(case["before"].encode())==1, case["id"]
    full=case["id"]
    test(full+"-green",case["suite"],0)
    try:
        path.write_bytes(source.replace(case["before"].encode(),case["after"].encode(),1))
        test(full+"-withdrawn",case["suite"],1,case["failures"])
    finally:
        path.write_bytes(source)
    test(full+"-restored",case["suite"],0)
    assert sha(path.read_bytes())==case["sha"]
print("18-9 T/P and 27 complete-entry withdrawals verified",flush=True)
