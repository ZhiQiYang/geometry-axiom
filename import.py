"""Run in hosted Linux on the exact, clean P5341 measurement source."""
import hashlib,json,os,shutil,subprocess
from pathlib import Path
base=os.environ["BASE"]; measured=os.environ["SOURCE"]; run=int(os.environ["MEASURE_ID"])
root=Path.cwd();out=Path(os.environ["RUNNER_TEMP"])/"adopted";out.mkdir()
def get(cmd,*args):return subprocess.check_output([cmd,*args])
def gh(path):return get("gh","api","repos/ZhiQiYang/geometry-axiom/"+path)
def meta(path):return json.loads(gh(path))
def sha(raw):return hashlib.sha256(raw).hexdigest()
def cli(args,expected=0,marker=None):
    p=subprocess.run(["node","geometry-web/canvas_registry.js",*args],capture_output=True)
    print(args[0],p.returncode,p.stderr.decode()[-300:],flush=True)
    assert p.returncode==expected and (not marker or marker.encode() in p.stderr),(p.stdout[-300:],p.stderr[-1000:])
    return p.stdout
assert get("git","rev-parse","HEAD").decode().strip()==measured
assert get("git","diff","--quiet","HEAD")==b""
state=meta(f"actions/runs/{run}")
assert state["conclusion"]=="success" and state["head_sha"]==measured and state["path"]==".github/workflows/canvas-section-measure.yml"
item,=[a for a in meta(f"actions/runs/{run}/artifacts")["artifacts"] if a["name"]=="canvas-section-P5341"]
raw=gh(f"actions/artifacts/{item['id']}/zip"); orig=out.parent/"source.zip";orig.write_bytes(raw)
assert len(raw)==item["size_in_bytes"] and "sha256:"+sha(raw)==item["digest"]
decl=Path("geometry-web/cdp_sections.d/P5341.json")
old=get("git","show",base+":"+decl.as_posix());pending=decl.read_bytes()
check=["check","--verify-ci","--trusted-ref",base]
assert json.loads(old)["id"]==json.loads(pending)["id"]=="P5341"
for label,b,marker in [("old",old,"R386_CANVAS_COST_SOURCE"),("pending",pending,"R386_CANVAS_COST_RECEIPT_REQUIRED: P5341")]:
    print("P5341",label,"declaration",sha(b),flush=True)
    decl.write_bytes(b);cli(check,1,marker)
cli(["import-cost","--id","P5341","--artifact",str(orig),"--artifact-id",str(item["id"])])
adopted=decl.read_bytes();row=json.loads(adopted);receipt=Path(row["cost"]["receipt"])
data=json.loads(receipt.read_bytes());assert sha(receipt.read_bytes())==row["cost"]["sha256"]
assert row["assertions"]==data["measured"]["assertions"]>json.loads(old)["assertions"]
assert data["measured"]["executionSha"]==data["measured"]["headSha"]==measured and int(data["measured"]["runId"])==run
assert data["artifact"]["id"]==item["id"] and data["artifact"]["sha256"]==sha(raw)
archive=Path(data["artifact"]["path"]);assert archive.read_bytes()==raw
for prop in ("id","unit","order","execution","balance"):assert json.loads(old)[prop]==row[prop]
previous=Path(json.loads(old)["cost"]["receipt"])
oldZip=Path(json.loads(previous.read_bytes())["artifact"]["path"])
for f in (previous,oldZip):assert f.read_bytes()==get("git","show",base+":"+f.as_posix())
cli(check);decl.write_bytes(old);cli(check,1,"R386_CANVAS_COST_SOURCE");decl.write_bytes(adopted)
registered=json.loads(cli(check))
for p in (decl,receipt,archive):
    target=out/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
(out/"verification.json").write_text(json.dumps(dict(source=measured,base=base,originalRun=run,artifact=item["id"],sha256=sha(raw),current=data["measured"],previous=json.loads(old)["cost"],declaration=row,paths=[p.as_posix() for p in (decl,receipt,archive)],registry=registered),indent=2))
