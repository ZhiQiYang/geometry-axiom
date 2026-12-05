"""Validate the committed final evidence through the repository's normal materialization and strict gate."""
import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
control=Path(__file__).resolve().parent;out=Path(os.environ["RUNNER_TEMP"])/"final-gates";out.mkdir()
s=json.loads((control/"staged.json").read_bytes());f=json.loads((control/"final.json").read_bytes());root=Path.cwd()
py=[sys.executable,"-B"]
def git(*args):return subprocess.check_output(["git",*args])
def write(name,value):(out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")
def check(name,args,timeout=None):
    p=subprocess.run(args,capture_output=True,timeout=timeout)
    (out/(name+".stdout")).write_bytes(p.stdout);(out/(name+".stderr")).write_bytes(p.stderr);write(name+".json",{"exit":p.returncode,"argv":args})
    print(name,p.returncode,p.stderr[-300:].decode(errors="replace"),flush=True)
    assert p.returncode==0,(name,p.stdout[-1000:],p.stderr[-1000:]);return p.stdout
def clean():assert git("status","--porcelain","--untracked-files=all")==b""
assert git("rev-parse","HEAD").decode().strip()==f["head"] and git("rev-parse","HEAD^{tree}").decode().strip()==f["tree"]
clean()
pins={"main":s["main"],**s["members"],"adopted-from":f["parent"]}
git("fetch","--no-tags","--depth=1","--filter=tree:0","origin",*pins.values())
for file in ("staged.json","final.json","final_guard.py"):shutil.copyfile(control/file,out/file)
sc=".github/scripts/"
for tool in ("evidence_records.py","evidence_candidate_monotonic.py","evidence_architecture.py"):
    assert git("rev-parse",s["main"]+":"+sc+tool)==git("rev-parse","HEAD:"+sc+tool)
check("architecture",[*py,sc+"evidence_architecture.py","check","--root","."])
for label,pin in pins.items():
    v=check("monotonic-"+label,[*py,sc+"evidence_candidate_monotonic.py","--root",".","--base",pin,"--head",f["head"]]);assert json.loads(v)["base_is_subset"]
plan=json.loads(check("plan",[*py,sc+"evidence_records.py","plan","--root","."]))
assert plan["integrity_ok"] and plan["strict_exit"]==0 and plan["blocking_ids"]==plan["rerun_ids"]==[]
assert len(plan["records"])==152 and plan["counts"]==f["selectedCounts"]
origins={}
for rid,row in plan["records"].items():
    origin=str(row["selected"].get("run_id","frozen-seed"));origins.setdefault(origin,[]).append(rid)
assert set(origins[str(f["measurementRun"])])==set(f["adoption"]["updated"])
assert len(origins["46934480808"])==71 and len(origins["frozen-seed"])==3
strict=json.loads(check("strict",[*py,sc+"evidence_records.py","check","--root","."]))
assert strict["strict_exit"]==0 and strict["counts"]==f["selectedCounts"]
seed=Path("tests/mutants_results.json");original=seed.read_bytes()
try:
    view=json.loads(check("materialize",[*py,sc+"evidence_records.py","materialize","--root","."]))
    assert view["strict_exit"]==0 and view["records"]==152 and hashlib.sha256(seed.read_bytes()).hexdigest()==view["sha256"]
    assert not os.environ.get("MUTATE_RESULTS")
    check("mutation-fixed-path",[*py,"tests/mutate.py","--check"],timeout=120)
finally:seed.write_bytes(original)
clean();write("summary.json",dict(head=f["head"],tree=f["tree"],strict=strict,planCounts=plan["counts"],selectedSource=origins,materializedSha256=view["sha256"],fixedPathCheckTimeoutSeconds=120,monotonic=list(pins)))
