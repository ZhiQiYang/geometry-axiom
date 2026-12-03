"""Run the original H3 profile commands and check the observed counts and skips."""
import json, os, re, subprocess, sys
from pathlib import Path
control=Path(__file__).resolve().parent
out=Path(os.environ["OUT"])
out.mkdir(parents=True,exist_ok=True)
group=sys.argv[1]
report=[]
for item in json.loads((control/"original-h3-checks.json").read_bytes()):
    profile=item["command"]["profile"]
    if profile!=group: continue
    target=item["command"]["target"]
    command=(["node","--test",target] if profile=="node-test" else
             ["python3","-B","-m","unittest","-v",target.removesuffix(".py").replace("/",".")])
    p=subprocess.run(command,capture_output=True)
    label=Path(target).stem
    (out/(label+".stdout")).write_bytes(p.stdout)
    (out/(label+".stderr")).write_bytes(p.stderr)
    logs=(p.stdout+p.stderr).decode("utf-8")
    if profile=="node-test":
        def detail(key):
            hit=re.search(r"^(?:#|ℹ) "+key+r" (\d+)\s*$",logs,re.M)
            return int(hit[1]) if hit else None
        counts=[detail(k) for k in ("tests","pass","fail","skipped","cancelled")]
    else:
        n=re.search(r"^Ran (\d+) tests? in ",logs,re.M); total=int(n[1]) if n else None
        green=re.search(r"^OK\s*$",logs,re.M) is not None
        counts=[total,total if green else None,0 if green else None,0 if green else None,0 if green else None]
    n=item["expected"]["total"]
    valid=p.returncode==0 and counts==[n,n,0,0,0]
    row=dict(target=target,command=command,expected=n,exit=p.returncode,observed=counts,passed=valid)
    print(json.dumps(row),flush=True)
    if not valid:
        print(logs[-3600:],flush=True)
    report.append(row)
(out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
assert report and all(x["passed"] for x in report)