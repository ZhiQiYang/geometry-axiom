"""Report the original Node oracle on the exact checkout used for this case."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path

repo=Path("product").resolve();out=Path("observations").resolve();out.mkdir()
expected=os.environ["CHECK_SHA"];label=os.environ["CASE"]
def git(*args):return subprocess.check_output(["git","-C",str(repo),*args])
assert git("rev-parse","HEAD").decode().strip()==expected
fixture="tests/test_panel_fill_builder_ui.js"
path=repo/fixture;original=path.read_bytes();oid=git("rev-parse","HEAD:"+fixture).decode().strip()
def bo(b):return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
assert bo(original)==oid
markers=("PF6_UI14_FORMAL_ACTION:","PF6_UI14_LEGACY_HIDDEN:")
summary=dict(commit=expected,case=label,fixture_blob=oid,fixture_sha256=hashlib.sha256(original).hexdigest(),runs={})
def run(name,files,red=None):
    cmd=["node","--test","--test-reporter=tap",*files]
    done=subprocess.run(cmd,cwd=repo,capture_output=True)
    (out/(name+".tap")).write_bytes(done.stdout)
    (out/(name+".stderr")).write_bytes(done.stderr)
    data=done.stdout.decode()
    failed=re.findall(r"^not ok \d+ - (.+)$",data,re.M)
    counts={k:int(n) for k,n in re.findall(r"^# (tests|pass|fail|cancelled|skipped|todo) (\d+)$",data,re.M)}
    assert red is None or len(files)==1
    record={"command":cmd,"exit":done.returncode,"counts":counts,"failed":failed,"source_fixture_blob":bo(path.read_bytes())}
    summary['runs'][name]=record
    (out/"report.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n")
    assert counts["tests"]>0 and counts["tests"]==counts["pass"]+counts["fail"] and counts["skipped"]==counts["cancelled"]==counts["todo"]==0,record
    if red is not None:
        assert done.returncode==1 and counts["fail"]==2 and [s.split(":")[0]+":" for s in failed]==list(markers),record
        broken=re.split(r"^not ok \d+ - ",data,flags=re.M)[1:]
        for row in broken:
            assert red in row and "ERR_ASSERTION" in row,row[:1800]
    else:
        assert done.returncode==0 and not failed,record
    return record
if label in ("parent","original"):
    run("original",[fixture],"PF6_UI14_PARENT_CONTRACT_USABLE: Unexpected command surfaces")
else:
    assert label=="fixed"
    a=run("fixed",[fixture])
    treatment=os.environ['FIX_LINE'].encode()+b'\n'
    assert original.count(treatment)==1
    try:
        path.write_bytes(original.replace(treatment,b''))
        assert bo(path.read_bytes())=="f7d47a4b2b74d96e9f0607f1f93373fce9bbf347"
        b=run("withdrawn",[fixture],"PF6_UI14_PARENT_CONTRACT_USABLE: Unexpected command surfaces")
        path.write_bytes(original.replace(treatment,b"    if(command==='surfaces')return {ok:false,error:'PF6_NATIVE_SURFACES_REFUSED'};\n"))
        run("surfaces-refused",[fixture],"PF6_UI14_PARENT_CONTRACT_USABLE: PF6_NATIVE_SURFACES_REFUSED")
        path.write_bytes(original.replace(b"if(command==='surfaces')",b"if(command==='surfaces-unknown')"))
        run("unrecognized-command",[fixture],"PF6_UI14_PARENT_CONTRACT_USABLE: Unexpected command surfaces")
    finally:
        path.write_bytes(original)
    c=run("restored",[fixture])
    assert a["counts"]==c["counts"] and b["counts"]["tests"]==a["counts"]["tests"]
    for file in json.loads(os.environ["REGRESSIONS"]):
        run(Path(file).stem,[file])
assert not git("status","--porcelain","--",fixture)
print(json.dumps(summary,ensure_ascii=False),flush=True)
