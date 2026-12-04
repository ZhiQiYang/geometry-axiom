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
    sys.path.insert(0,str(repo))
    from tests.test_panel_fill_builder import PanelFillBuilder
    PanelFillBuilder.setUpClass()
    native=PanelFillBuilder()
    binary=Path(native.binary)
    try:
        native.setUp()
        native.fixture()
        before=native.read()
        dump=native.command("dump")
        empty=native.command("surfaces")
        assert empty=={"ok":True,"surfaces":[]} and native.command("dump")==dump
        assert before["state"]["finishSurfaces"][0]["boundaryId"]==8 and len(before["state"]["panelFills"])==1
        assert before["state"]["derivedPlacements"]==[] and native.command("newid")["placement"]==0
        placement="line placement 8 on boundary 8 origin 0 0 0 u +x v +y"
        assert native.command(placement)["ok"]
        placed=native.command("surfaces")
        assert placed["ok"] and len(placed["surfaces"])==1
        one=placed["surfaces"][0]
        assert one["id"]==one["boundary"]==8 and one["normal"]==[0,0,1] and len(one["outerEdges"])==4
        (out/"native-surface-contract.json").write_text(json.dumps({"binary":str(binary),"binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),
            "fixture":"tests.test_panel_fill_builder.PanelFillBuilder.fixture()","before":before,"dump":dump,"before_surfaces":empty,
            "positive_command":placement,"placed_surfaces":placed},ensure_ascii=False,indent=2)+"\n")
    finally:
        native.doCleanups()
    native_env=dict(os.environ,GEOMETRY_TEST_BRIDGE=str(binary))
    proc=subprocess.run([sys.executable,"-B","tests/test_b183_surface_frame.py","-v"],cwd=repo,env=native_env,capture_output=True)
    (out/"b183-native.stdout").write_bytes(proc.stdout);(out/"b183-native.stderr").write_bytes(proc.stderr)
    assert proc.returncode==0 and b"Ran 2 tests" in proc.stderr and b"\nOK\n" in proc.stderr and b"skipped" not in proc.stderr
assert not git("status","--porcelain","--",fixture)
print(json.dumps(summary,ensure_ascii=False),flush=True)
