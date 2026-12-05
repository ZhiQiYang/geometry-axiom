"""Run the unchanged candidate plan, architecture and monotonicity judges on the frozen Git trees."""
import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
d=Path(__file__).resolve().parent;s=json.loads((d/"staged.json").read_bytes())
root=Path.cwd(); out=Path(os.environ["RUNNER_TEMP"])/"adjudication";out.mkdir()
py=[sys.executable,"-B"]; pre=".github/evidence/mutations/"
def git(*cmd):return subprocess.check_output(["git",*cmd])
def outjson(n,v):(out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")
def clean(rev):
    assert git("rev-parse","HEAD").decode().strip()==rev and git("status","--porcelain","--untracked-files=all")==b""
def judge(name,args,expect):
    p=subprocess.run(args,capture_output=True);(out/(name+".stdout")).write_bytes(p.stdout);(out/(name+".stderr")).write_bytes(p.stderr)
    outjson(name+".json",{"command":list(map(str,args)),"expected":expect,"exit":p.returncode})
    print(name,p.returncode,p.stderr[-350:].decode(errors="replace"),flush=True)
    assert p.returncode==expect,(name,p.stdout[-1000:],p.stderr[-1000:])
    return p
def files(rev):
    result={}
    for e in git("ls-tree","-rz",rev,"--",pre).split(b"\0"):
        if not e:continue
        mode,kind,blob,path=e.decode().replace("\t"," ",1).split(" ",3)
        assert kind=="blob";result[path]=(mode,blob)
    return result
def cli(tool,mode):
    return [*py,f".github/scripts/{tool}.py",mode,"--root","."]
revision=s["candidate"];original=s["merged"]; main=s["main"];heads=s["members"]
for filename in ("guards.py","census.py","staged.json","additions.json","556-approved.json"):
    shutil.copyfile(d/filename,out/filename)
clean(revision)
needed=list(dict.fromkeys([main,*heads.values(),s["old556"],s["architecture"],s["public"],revision,original,s["intermediate"]]))
git("fetch","--no-tags","--depth=1","--filter=tree:0","origin",*needed)
auto=git("merge-tree","--write-tree","--merge-base="+s["old556"],s["architecture"],heads["556"]).decode().splitlines()
assert auto==[s["mergedTree"]],auto
declared={r["path"]:(r["mode"],r["blob"]) for r in json.loads((d/"additions.json").read_bytes())}
diff=git("diff","--no-renames","--name-status","-z",original,revision).split(b"\0");assert diff.pop()==b""
assert len(diff)==600 and {v.decode() for v in diff[1::2]}==set(declared) and set(diff[::2])=={b"D"}
source=files(s["intermediate"]);before=files(original);actual=files(revision)
assert all(source[p]==before[p]==mode_blob and p not in actual for p,mode_blob in declared.items())
union={}; counts={}
for name,pin in {"main":main,**heads}.items():
    pathset=files(pin); counts[name]=len(pathset)
    assert not set(pathset)&set(declared);assert all(actual.get(p)==b for p,b in pathset.items())
    for path,b in pathset.items():
        if path in union:assert union[path]==b
        union[path]=b
assert actual==union
outjson("scope.json",dict(autoMergeTree=auto[0],removed=len(declared),componentMutationPaths=counts,unionPaths=len(union),actualPaths=len(actual)))
for tool in ("evidence_records.py","evidence_candidate_monotonic.py","evidence_architecture.py"):
    assert git("rev-parse",main+":.github/scripts/"+tool)==git("rev-parse",revision+":.github/scripts/"+tool)
git("checkout","--quiet","--detach",original);clean(original)
p=judge("original-plan",cli("evidence_records","plan"),1)
assert json.loads(p.stdout)["error"]=="ambiguous distinct fresh candidates: M01"
judge("original-census",[*py,str(d/"census.py"),str(out/"original-census.json")],0)
git("checkout","--quiet","--detach",revision);clean(revision)
p=judge("accepted-plan",cli("evidence_records","plan"),0);plan=json.loads(p.stdout)
assert plan["integrity_ok"] and plan["strict_exit"]==1 and not plan["blocking_ids"] and len(plan["rerun_ids"])==78
member=json.loads((d/"556-approved.json").read_bytes())
assert set(plan["rerun_ids"])==set(member["ids"])
fresh={n:r for n,r in plan["records"].items() if r["selected"] and r["selected"].get("run_id")=="46934480808"}
assert len(fresh)==71 and all(r["verdict"] in ("killed","equivalent","crashed") for r in fresh.values())
p=judge("accepted-strict-before",cli("evidence_records","check"),1)
assert b"original strict mutation check failed" in p.stderr and b"'stale': 78" in p.stderr
ar=json.loads(judge("architecture",cli("evidence_architecture","check"),0).stdout)
for name,pin in {"main":main,**heads}.items():
    mono=judge("monotonic-"+name,[*py,".github/scripts/evidence_candidate_monotonic.py","--root",".","--base",pin,"--head",revision],0)
    assert json.loads(mono.stdout)["base_is_subset"] is True
clean(revision)
outjson("summary.json",dict(sha=revision,tree=s["tree"],merged=s["merged"],beforeAmbiguous=71,preservedFreshFrom552=len(fresh),
                          pendingIds=plan["rerun_ids"],strictExit=plan["strict_exit"],actualCounts=plan["counts"],architecture=ar,
                          componentMutationPaths=counts,unionPaths=len(union),monotonicFrom=["main",*heads],removed=len(declared)))
