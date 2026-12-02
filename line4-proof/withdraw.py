"""Per-case, two-width Chromium withdrawal against the verified product SHA."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
manifest,case_id,out=Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])
out.mkdir(parents=True,exist_ok=True)
cases=json.loads(manifest.read_bytes())
case=cases[case_id]
path=Path(case["path"])
original=path.read_bytes()
before,after=(case[key].encode() for key in ("before","after"))
assert hashlib.sha256(original).hexdigest()==case["sha256"] and original.count(before)==1
changed=original.replace(before,after)
script=Path("tests/diagnostics/b183/scripts")
subprocess.run(["git","diff","--quiet","HEAD"],check=True)
def walk(stage,expected):
    root=out/stage
    run=subprocess.run(["bash",str(script/"run_flow.sh"),str(Path.cwd()),"18883",str(root),"1400","390"])
    args=["python3","-B",str(script/"verify_checks.py"),str(root)]
    for key in expected:args+=["--expect-false",key]
    judge=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (out/(stage+"-judge.txt")).write_bytes(judge.stdout)
    print(stage,run.returncode,judge.returncode,judge.stdout.decode(),flush=True)
    return run.returncode==int(bool(expected)) and judge.returncode==0
(out/"case.json").write_text(json.dumps({"case":case_id,"head":os.environ["PRODUCT"],"target":str(path),
    "source_sha256":hashlib.sha256(original).hexdigest(),"withdrawn_sha256":hashlib.sha256(changed).hexdigest(),
    "expected":case["expect"]},ensure_ascii=False))
try:
    path.write_bytes(changed)
    assert subprocess.check_output(["git","diff","--name-only","HEAD"]).decode().strip()==str(path)
    red=walk("withdrawn",case["expect"])
finally:
    path.write_bytes(original)
    assert path.read_bytes()==original
subprocess.run(["git","diff","--quiet","HEAD"],check=True)
green=walk("restored",[])
sys.exit(0 if red and green else 1)

