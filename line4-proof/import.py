"""Run the shipping canvas importer against each independently measured original ZIP."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root=Path.cwd()
out=Path(os.environ["RUNNER_TEMP"])/"adopted"
out.mkdir()
public_base="2642119cae13c3ee5d7cbb33cac9d5b9054c41f9"
measured="e7203d0622b8b8c1b5cb1c20902b322e97f33718"
assert subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()==measured
def api(path):
    return subprocess.check_output(["gh","api","repos/ZhiQiYang/geometry-axiom/"+path])
def get(path):
    return json.loads(api(path))
def sha(b):
    return hashlib.sha256(b).hexdigest()
records=[]
for section,run,census,pending in [("P5191",47092841451,37,"P5341"),("P5341",47092858002,33,None)]:
    step=get("actions/runs/"+str(run))
    assert step["head_sha"]==measured and step["conclusion"]=="success" and step["event"]=="workflow_dispatch"
    job,=[j for j in get(f"actions/runs/{run}/jobs")["jobs"] if j["name"]=="measure"]
    assert job["conclusion"]=="success"
    item,=get(f"actions/runs/{run}/artifacts")["artifacts"]
    assert item["name"]=="canvas-section-"+section and not item["expired"]
    data=api("actions/artifacts/"+str(item["id"])+"/zip")
    assert len(data)==item["size_in_bytes"] and "sha256:"+sha(data)==item["digest"]
    artifact=out.parent/(section+".zip")
    artifact.write_bytes(data)
    cmd=["node","geometry-web/canvas_registry.js","import-cost","--id",section,"--artifact",str(artifact),"--artifact-id",str(item["id"])]
    result=subprocess.run(cmd,capture_output=True,text=True)
    print(section,cmd,result.returncode,result.stdout,result.stderr,flush=True)
    if pending:assert result.returncode==1 and result.stderr.strip()=="R386_CANVAS_COST_RECEIPT_REQUIRED: "+pending
    else:assert result.returncode==0
    decl="geometry-web/cdp_sections.d/"+section+".json"
    row=json.loads(Path(decl).read_bytes())
    receipt=row["cost"]["receipt"]
    original=json.loads(Path(receipt).read_bytes())
    assert sha(Path(receipt).read_bytes())==row["cost"]["sha256"]
    assert original["measured"]["assertions"]==row["assertions"]==census and original["measured"]["headSha"]==measured
    assert original["measured"]["executionSha"]==measured and int(original["measured"]["runId"])==run
    assert original["artifact"]["id"]==item["id"] and original["artifact"]["sha256"]==sha(data)
    zipped=original["artifact"]["path"]
    assert Path(zipped).read_bytes()==data
    for p in (decl,receipt,zipped):
        dest=out/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    records.append({"section":section,"run":run,"job":job["id"],"artifact":item["id"],"sha256":sha(data),
                    "measured":original["measured"],"paths":[decl,receipt,zipped]})
assert subprocess.check_output(["git","rev-parse","HEAD~3"]).decode().strip()==public_base
check=subprocess.run(["node","geometry-web/canvas_registry.js","check","--verify-ci","--trusted-ref",public_base],capture_output=True,text=True)
print("whole-registry",check.returncode,check.stdout[-4000:],check.stderr[-4000:],flush=True)
assert check.returncode==0
(out/"verification.json").write_text(json.dumps({"head":measured,"trusted_base":public_base,"records":records,
    "registry":json.loads(check.stdout)},indent=2))
