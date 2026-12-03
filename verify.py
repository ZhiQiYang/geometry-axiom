"""Recheck two reviewed canvas exclusions independently with the unchanged scanner."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

stage="2642119cae13c3ee5d7cbb33cac9d5b9054c41f9"
ids=("P5191","P5341")
oldsha=("9200fcd6fc1555527e6e33f3e05a5a3978ce28b2334828670821419efcdd2868","dcbc555269c209e06c7d5d4db43b6232a32ee08a5a011fe7464317176d2fa0cf")
root=Path.cwd()
out=root.parent/"output"
out.mkdir()
wrapper=Path("geometry-core/domain-decoupling/product-architecture.json")
helper=Path("tests/diagnostics/source_face_inspector.cjs")
sys.path.insert(0,str(root/"tests"))
import architecture_contract as c

def git(*args):
    return subprocess.check_output(["git",*args])
def read_at(ref,p):
    return git("show",ref+":"+str(p).replace("\\","/"))
def digest(data):
    return hashlib.sha256(data.replace(b"\r\n",b"\n")).hexdigest()
def save(name,val):
    (out/name).write_text(json.dumps(val,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
def original(case, expected):
    proc=subprocess.run([sys.executable,"-B","tests/architecture_contract.py","--root",".","--manifest",wrapper.as_posix()],capture_output=True)
    (out/(case+".json")).write_bytes(proc.stdout)
    (out/(case+".stderr")).write_bytes(proc.stderr)
    result=json.loads(proc.stdout)
    assert proc.returncode==(1 if expected else 0) and result["ok"]== (not expected)
    diagnostics=[{"code":"EXCLUSION_DIGEST","path":p,"line":1,"message":"immutable lf digest is absent or mismatched","direction":"","chain":[]} for p in sorted(expected)]
    assert result["diagnostics"]==diagnostics,(case,result["diagnostics"])
    print(case,"exit",proc.returncode,"sources",len(result["sources"]),"edges",len(result["edges"]),"diagnostics",diagnostics,flush=True)
    return result

fixed,parent=os.environ["FIXED"],os.environ["PARENT"]
assert git("rev-parse","HEAD").decode().strip()==fixed and git("rev-parse","HEAD^").decode().strip()==parent
assert git("hash-object","tests/architecture_contract.py").decode().strip()=="b9c227c647959e0f1789d7ade0a924a9bae3b370"
manifest=c.load_manifest(wrapper)
assert helper.is_file()
paths=[Path("geometry-web/canvas_sections")/(k+".js") for k in ids]
frags=[wrapper.parent/("product-architecture.d/exclusions/"+p.as_posix()+".json") for p in paths]
assert git("diff","--name-only",parent,fixed).decode().splitlines()==[p.as_posix() for p in frags]
owned=[e["path"] for e in manifest["sources"]]
names=[p.name.encode() for p in paths+[helper]]+[b"source_face_inspector",b"canvas_sections/P5191",b"canvas_sections/P5341"]
incoming=[p for p in owned if any(n in Path(p).read_bytes() for n in names)]
assert not incoming,incoming
assert helper.as_posix() not in owned and all(p.as_posix() not in owned for p in paths)
driver=Path("geometry-web/cdp_test.js").read_text(encoding="utf-8")
assert "require('./canvas_registry.js')" in driver
old_bytes={};new_bytes={};entries=[]
for k,p,f,old in zip(ids,paths,frags,oldsha):
    row,=[e for e in manifest["exclusions"] if e["path"]==p.as_posix()]
    assert row["hashMode"]=="lf" and row["sha256"]==digest(p.read_bytes()) and row["sha256"]!=old
    prior=read_at(parent,f);current=f.read_bytes()
    assert prior==read_at(stage,f) and digest(read_at(stage,p))==old and read_at(parent,p)==p.read_bytes()
    assert prior.count(old.encode())==1 and prior.replace(old.encode(),row["sha256"].encode())==current
    rel=f.relative_to(wrapper.parent).as_posix()
    normalized=c.fragment_manifest_files(manifest)[rel]
    assert json.loads(normalized)==json.loads(current)
    orig=copy.deepcopy(manifest)
    target,=[e for e in orig["exclusions"] if e["path"]==p.as_posix()]
    target["sha256"]=old
    normalized_prior=c.fragment_manifest_files(orig)[rel]
    assert json.loads(normalized_prior)==json.loads(prior)
    assert normalized_prior.replace(old.encode(),row["sha256"].encode())==normalized
    assert (normalized==current)==(normalized_prior==prior)
    stub=json.loads(Path("geometry-web/cdp_sections.d",k+".json").read_bytes())
    links=[rec for rec in stub.values() if isinstance(rec,dict) and rec.get("module")==p.as_posix()]
    assert len(links)==1 and links[0]["kind"]=="module"
    assert "source_face_inspector" in p.read_text(encoding="utf-8")
    old_bytes[f]=prior;new_bytes[f]=current
    entries.append({"section":k,"path":p.as_posix(),"fragment":f.as_posix(),"old":old,"new":row["sha256"],"reason":row["reason"],"canonicalFormattingMatchesHistorical":normalized_prior==prior,"canvasEntry":links[0],"sourceBlob":git("hash-object",p.as_posix()).decode().strip()})
save("audit.json",{"reviewedProduct":parent,"fixed":fixed,"baseline":stage,"sources":len(owned),"entries":entries,"helperPath":helper.as_posix(),"helperSHA256":digest(helper.read_bytes()),"productReferences":incoming,"dispatcher":"geometry-web/cdp_test.js -> geometry-web/canvas_registry.js -> geometry-web/cdp_sections.d/{P5191,P5341}.json"})
(out/"editor-diff.patch").write_bytes(git("diff",stage,parent,"--",*(str(p) for p in paths+[helper])))
(out/"pins.patch").write_bytes(git("diff",parent,fixed,"--",*(str(f) for f in frags)))
green=original("green",[])
try:
    for f in frags:f.write_bytes(old_bytes[f])
    # The scanner exits at the first invalid manifest exclusion.
    # The independent withdrawals below name the second target as well.
    original("unchanged-original-pins",[paths[0].as_posix()])
    for f in frags:f.write_bytes(new_bytes[f])
    for k,p,f in zip(ids,paths,frags):
        f.write_bytes(old_bytes[f])
        assert git("diff","--name-only").decode().splitlines()==[f.as_posix()]
        original("withdraw-"+k,[p.as_posix()])
        f.write_bytes(new_bytes[f])
finally:
    for f in frags:f.write_bytes(new_bytes[f])
assert git("status","--porcelain")==b""
assert original("restored",[])==green
