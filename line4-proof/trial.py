"""Check the registered native budget's real baseline and original adversarial controls."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
head="194fd522504af370867c18ae58c94bae7f1857a8";base="9ccb02d94452f3e847078125e4a27e3c266dd27b"
def git(*args):
    return subprocess.check_output(["git",*args])
assert git("rev-parse","HEAD").decode().strip()==head
assert git("rev-parse","HEAD^").decode().strip()==base
out=Path(os.environ["RUNNER_TEMP"])/"r396";out.mkdir()
evidence={"head":head,"base":base,"cases":[]}
def check(label,cmd,exit_code,required):
    proc=subprocess.run(cmd,capture_output=True)
    (out/(label+".stdout")).write_bytes(proc.stdout)
    (out/(label+".stderr")).write_bytes(proc.stderr)
    result=(proc.stdout+proc.stderr).decode(errors="replace")
    print(label,proc.returncode,result[-1500:],flush=True)
    evidence["cases"].append({"label":label,"command":cmd,"exit":proc.returncode})
    (out/"summary.json").write_text(json.dumps(evidence,indent=2))
    assert proc.returncode==exit_code and all(marker in result for marker in required),result[-6000:]
py=[sys.executable,"-B"]
case=py+["tests/test_unittest_runner.py","NativeShardCoverage.test_workspace_historical_budget","-v"]
path=Path("tests/test_unittest_runner.py");saved=path.read_bytes()
path.write_bytes(git("show",base+":"+str(path)))
assert hashlib.sha256(path.read_bytes()).hexdigest()=="9fc2f54676c8f9227b211d15bc5c8234fd03bc75f580a657606d18c6fb276282"
try:
    check("before",case,1,["AssertionError:","R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS","Ran 1 test","FAILED (failures=1)"])
finally:path.write_bytes(saved)
assert hashlib.sha256(saved).hexdigest()=="da3da23a9a21f1f8474a35bacd541374e1b341cdcd5f4bd6cfefbebafa00d3aa"
check("after",case,0,["Ran 1 test","OK"])
diagnostic=py+["tests/diagnostics/r447_pf6_historical_budget.py"]
check("legacy-6",diagnostic+["-v"],0,["Ran 6 tests","OK"])
check("legacy-5-withdrawals",diagnostic+["--withdraw-checks"],0,["R447_UNKNOWN_NEW_WITH_MATCHING_COST","R447_R443_MISSING_COST"])
verdict=json.loads((out/"legacy-5-withdrawals.stdout").read_bytes())
assert len(verdict["withdrawals"])==5 and all(row["exits"]==[0,1,0] for row in verdict["withdrawals"])
check("full-suite",py+["tests/test_unittest_runner.py","-v"],0,["OK"])
assert not git("diff","--name-only","HEAD")
print("No product or fixture bytes were modified by the replay.")
