"""Validate the exact declaration and the original scanner's rejection paths."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from contextvars import ContextVar

ROOT=Path.cwd()
OUT=Path(sys.argv[1]).resolve()
OUT.mkdir(exist_ok=True,parents=True)
PARENT=sys.argv[2]
HEAD=sys.argv[3]
MANIFEST=Path("geometry-core/domain-decoupling/product-architecture.json")
SOURCE="geometry-core/modeling/base.py"
sys.path.insert(0,str(ROOT/"tests"))
from test_architecture_contract import ArchitectureContract
def git(*args):return subprocess.check_output(["git",*args])
def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def exact_scan(label,want):
    p=subprocess.run([sys.executable,"-B","tests/architecture_contract.py","--root",".","--manifest",str(MANIFEST)],capture_output=True)
    (OUT/(label+".stdout")).write_bytes(p.stdout);(OUT/(label+".stderr")).write_bytes(p.stderr)
    result=json.loads(p.stdout)
    assert (p.returncode,result["ok"],result["diagnostics"])==want,(label,p.returncode,result["diagnostics"])
    return dict(label=label,exit=p.returncode,diagnostics=result["diagnostics"],manifestSha256=hashlib.sha256(MANIFEST.read_bytes()).hexdigest())
assert git("rev-parse","HEAD").decode().strip()==HEAD
assert git("rev-parse","HEAD^").decode().strip()==PARENT
assert git("diff","--name-only",PARENT,HEAD).decode().splitlines()==[MANIFEST.as_posix()]
assert git("diff","--quiet","HEAD")==b""
before=git("show",PARENT+":"+MANIFEST.as_posix())
fixed=MANIFEST.read_bytes()
assert before==fixed.replace(b'        "contextvars",\n',b"")
assert "contextvars" in sys.stdlib_module_names and ContextVar("h3_contextvars_probe",default=17).get()==17
source=git("show","HEAD:"+SOURCE)
assert source.splitlines()[2]==b"from contextvars import ContextVar"
assert source==git("show",PARENT+":"+SOURCE)
green=(0,True,[])
red=(1,False,[dict(path=SOURCE,line=3,code="DEPENDENCY_UNRESOLVED",message="unresolved Python module 'contextvars'",direction="",chain=[])])
results=[exact_scan("H3_CONTEXTVARS_DECLARATION_ACCEPTED",green)]
try:
    MANIFEST.write_bytes(before)
    results.append(exact_scan("H3_CONTEXTVARS_DECLARATION_WITHDRAWAL",red))
finally:
    MANIFEST.write_bytes(fixed)
results.append(exact_scan("H3_CONTEXTVARS_DECLARATION_RESTORED",green))
assert git("diff","--quiet","HEAD")==b""

fixture=ArchitectureContract()
fixture.setUp()
try:
    fixture.manifest["policy"]["pythonStdlib"].append("contextvars")
    fixture.put("src/core.py","from contextvars import ContextVar\n")
    assert fixture.green().ok
    fixture.put("src/contextvars.py","class ContextVar: pass\n","W")
    shadow=fixture.rejects("LAYER_DIRECTION",path="src/core.py",line=1,chain=["src/core.py","src/contextvars.py"])
    assert shadow.direction=="K -> W"
    results.append(dict(label="H3_CONTEXTVARS_LOCAL_TEMPLATE_SHADOW_STILL_REJECTED",code=shadow.code,path=shadow.path,line=shadow.line,chain=shadow.chain,direction=shadow.direction))
finally:
    fixture.doCleanups()
fixture=ArchitectureContract()
fixture.setUp()
try:
    unknown="h3_unregistered_module"
    fixture.manifest["policy"]["pythonStdlib"].append("contextvars")
    fixture.put("src/core.py","import "+unknown+"\n")
    missing=fixture.rejects("DEPENDENCY_UNRESOLVED",path="src/core.py",line=1)
    assert missing.message=="unresolved Python module 'h3_unregistered_module'"
    results.append(dict(label="H3_UNKNOWN_PYTHON_MODULE_STILL_REJECTED",code=missing.code,path=missing.path,line=missing.line,message=missing.message))
    fixture.manifest["policy"]["pythonStdlib"].append(unknown)
    fake=fixture.rejects("EXTERNAL_POLICY",path=unknown)
    results.append(dict(label="H3_FAKE_STDLIB_DECLARATION_STILL_REJECTED",code=fake.code,path=fake.path,message=fake.message))
finally:
    fixture.doCleanups()
save("report.json",dict(parent=PARENT,head=HEAD,python=sys.version,sourceBlob=git("rev-parse",HEAD+":"+SOURCE).decode().strip(),results=results))
for row in results:print(row["label"],row.get("exit",row.get("code")))
