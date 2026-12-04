import hashlib,json,os,subprocess,sys
from pathlib import Path
repo=Path("product").resolve();out=Path("observations").resolve();out.mkdir()
expected=os.environ["CHECK_SHA"]
assert subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"]).decode().strip()==expected
sys.path.insert(0,str(repo))
from tests.test_panel_fill_builder import PanelFillBuilder
PanelFillBuilder.setUpClass()
native=PanelFillBuilder()
binary=Path(native.binary)
def write(record):
    (out/"native-surface-contract.json").write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n")
record={"commit":expected,"binary":str(binary),"binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),
    "fixture":"tests.test_panel_fill_builder.PanelFillBuilder.fixture()"}
try:
    native.setUp();native.fixture()
    before=native.read();dump=native.command("dump")
    record.update(before=before,dump=dump,newid=native.command("newid"),before_surfaces=native.command("surfaces"),dump_after=native.command("dump"))
    write(record)
    assert record["before_surfaces"]=={"ok":True,"surfaces":[]} and record["dump_after"]==dump
    assert before["state"]["finishSurfaces"][0]["boundaryId"]==8 and len(before["state"]["panelFills"])==1 and before["state"]["derivedPlacements"]==[]
    assert record["newid"]["ok"] and isinstance(record["newid"]["placement"],int)
    command="line placement 8 on boundary 8 origin 0 0 0 u +x v +y"
    record["positive_command"]=command;record["positive_receipt"]=native.command(command);record["placed_surfaces"]=native.command("surfaces");write(record)
    assert record["positive_receipt"]["ok"] and record["placed_surfaces"]["ok"]
    one,=record["placed_surfaces"]["surfaces"]
    assert one["id"]==one["boundary"]==8 and one["normal"]==[0,0,1] and len(one["outerEdges"])==4
finally:
    native.doCleanups()
proc=subprocess.run([sys.executable,"-B","tests/test_b183_surface_frame.py","-v"],cwd=repo,env=dict(os.environ,GEOMETRY_TEST_BRIDGE=str(binary)),capture_output=True)
(out/"b183-native.stdout").write_bytes(proc.stdout);(out/"b183-native.stderr").write_bytes(proc.stderr)
assert proc.returncode==0 and b"Ran 2 tests" in proc.stderr and b"\nOK\n" in proc.stderr and b"skipped" not in proc.stderr
print(record["newid"]["placement"],record["before_surfaces"],record["placed_surfaces"],flush=True)
