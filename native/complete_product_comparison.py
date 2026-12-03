"""Reconstruct the registered five-member train and compare its full product with PR 560."""
import collections
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

MAIN = "16f64b652bf9100c8db1d563dbba5b1c7f42a459"
PUBLIC = "0e7ec367fcf4aa12183646bc3770261f10ca81d5"
ADOPTION = "258a35d2367ae48dd3b465160346996671e76545"
MEMBERS = [
    (555,"e1581aeff4632c503eef9f4d8b56799b303aa790"),
    (545,"a6a756a4acd1080452772220d64401f239f8d7d5"),
    (556,"5bb1c17db3148fe7cb8e7602306db544fc663afc"),
    (552,"1c081d80ae1a448766acf5952c709af2f28ef639"),
    (559,"f3133d8494d9241532557c803cb3e14b44455c9e"),
]
TREES = ["55f6f0bfda4c722391bbc9ba29be8be7aa65498b","fd3a242839c66516d33daff216b9c18a627d2201","281cc197db237bd29551426234dbdbd9549a0286","c16c63119127f4a7864022637898b73bdf4e445d","e26f608b328a30149c026f6dcbe85a40fb651aa2"]
PREFIX = ".github/evidence/mutations/"
temp = Path(os.environ["RUNNER_TEMP"])
out = temp/"product-comparison"
out.mkdir()
env = dict(os.environ, GIT_AUTHOR_NAME="Read-only diagnostic", GIT_AUTHOR_EMAIL="diagnostic@example.invalid",
           GIT_COMMITTER_NAME="Read-only diagnostic", GIT_COMMITTER_EMAIL="diagnostic@example.invalid",
           GIT_AUTHOR_DATE="2026-12-03T00:00:00Z", GIT_COMMITTER_DATE="2026-12-03T00:00:00Z",
           GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1", LC_ALL="C.UTF-8")
db = temp/"source.git"
trust = temp/"fixed-tools"
trust.mkdir()
local = temp/"registered-train"
work = local/"repo"
def git(root,*args,stdin=None):
    return subprocess.run(["git","-c","gc.auto=0","-C",str(root),*args],input=stdin,stdout=subprocess.PIPE,check=True,env=env).stdout
def gt(root,*args):
    return git(root,*args).decode().strip()
def save(n,o):
    (out/n).write_text(json.dumps(o,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
def dump_gz(n,rows):
    with (out/n).open("wb") as file,gzip.GzipFile(filename="",mode="wb",fileobj=file,mtime=0) as stream:
        for row in rows:stream.write((json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n").encode())
def tree(root,sha,prefix=None):
    cmd=["ls-tree","-rz","--full-tree",sha]
    if prefix:cmd+=["--",prefix]
    files={}
    for line in git(root,*cmd).split(b"\0"):
        if not line:continue
        meta,p=line.split(b"\t",1); mode,kind,oid=meta.decode().split()
        assert kind=="blob" and mode in {"100644","100755","120000"}
        files[p.decode()]=(mode,oid)
    return files
def run(n,cmd,cwd=None):
    print("Running",n,flush=True)
    save(n+".command.json",cmd)
    with (out/(n+".stdout")).open("wb") as stdout,(out/(n+".stderr")).open("wb") as stderr:
        done=subprocess.run(cmd,cwd=cwd,env=env,stdout=stdout,stderr=stderr)
    save(n+".exit.json",{"exit":done.returncode})
    return done.returncode
def check_clean(repo,rev):
    assert gt(repo,"rev-parse","HEAD")==rev and not git(repo,"status","--porcelain=v1","--untracked-files=all"),rev
def split_mut(d,flag):
    return {p:r for p,r in d.items() if p.startswith(PREFIX)==flag}
def exact_bytes(repo,ids):
    identifiers=sorted(set(ids))
    path=temp/"blob-inputs.txt";path.write_text("\n".join(identifiers)+"\n",encoding="ascii")
    result={}
    with path.open("rb") as inp,subprocess.Popen(["git","-C",str(repo),"cat-file","--batch"],env=env,stdin=inp,stdout=subprocess.PIPE) as proc:
        for expected in identifiers:
            oid,kind,length=proc.stdout.readline().decode().strip().split()
            assert (oid,kind)==(expected,"blob")
            size=int(length);remain=size;sha=hashlib.sha256();gitsha=hashlib.sha1(f"blob {size}\0".encode())
            while remain:
                chunk=proc.stdout.read(min(1048576,remain));assert chunk
                sha.update(chunk);gitsha.update(chunk);remain-=len(chunk)
            assert proc.stdout.read(1)==b"\n" and gitsha.hexdigest()==oid
            result[oid]=(size,sha.hexdigest())
        assert proc.stdout.read(1)==b"" and proc.wait()==0
    return result

save("inputs.json",{"main":MAIN,"members":MEMBERS,"public":PUBLIC,"stage_adoption":ADOPTION,
     "reference_run":47083329925,"reference_prefix_trees":TREES,"initial_free_bytes":shutil.disk_usage(temp).free})
shutil.copyfile(__file__,out/"runner.py")
subprocess.run(["git","init","--bare",str(db)],check=True)
git(db,"fetch","--quiet","--no-tags","--no-write-fetch-head","https://github.com/ZhiQiYang/geometry-axiom.git",
    MAIN,PUBLIC,*(s for _,s in MEMBERS))
assert not gt(db,"remote") and gt(db,"rev-parse","--is-shallow-repository")=="false"
tools={}
for name in ("evidence_train.py","evidence_records.py","evidence_architecture.py","evidence_candidate_monotonic.py"):
    p=".github/scripts/"+name;raw=git(db,"show",MAIN+":"+p);oid=gt(db,"rev-parse",MAIN+":"+p)
    assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==oid
    assert gt(db,"rev-parse",PUBLIC+":"+p)==oid
    (trust/name).write_bytes(raw);tools[name]={"git_blob":oid,"sha256":hashlib.sha256(raw).hexdigest()}
save("trusted-tools.json",tools)
cmd=[sys.executable,"-B",str(trust/"evidence_train.py"),"--repo",str(db),"--main",MAIN]
for num,sha in MEMBERS:cmd+=["--pr",str(num)+"="+sha]
cmd+=["--output",str(local)]
assert run("original-five",cmd)==0
assembled=json.loads((local/"train.json").read_bytes())
assert assembled["main"]==MAIN and assembled["members"]==[{"pr":x,"head":s} for x,s in MEMBERS]
assert [p["tree"] for p in assembled["prefixes"]]==TREES
assert not assembled["merge_ready"] and assembled["review_required"]
five=assembled["final_head"];check_clean(work,five)
assert not gt(work,"remote")
git(work,"fetch","--quiet","--no-tags","--no-write-fetch-head",str(db),PUBLIC)
before=tree(work,five);official=tree(work,PUBLIC)
non5,nonpub=split_mut(before,False),split_mut(official,False)
diff=sorted(p for p in non5.keys()|nonpub.keys() if non5.get(p)!=nonpub.get(p))
assert diff
# This checkout starts at the original complete member union. Bring only the actual changed
# non-mutation paths from the public version into its product. No evidence candidate is edited.
for p in diff: assert not p.startswith(PREFIX) and not p.startswith(":") and "\n" not in p
git(work,"--literal-pathspecs","restore","--source="+PUBLIC,"--staged","--worktree","--pathspec-from-file=-",
    "--pathspec-file-nul",stdin=b"".join(p.encode()+b"\0" for p in diff))
assert set(gt(work,"-c","core.quotePath=false","diff","--cached","--name-only","--no-renames").splitlines())==set(diff)
tree_oid=gt(work,"write-tree")
diagnostic=git(work,"commit-tree",tree_oid,"-p",five,stdin=b"Record the verified public non-mutation files in the temporary diagnostic\n").decode().strip()
git(work,"checkout","--quiet","--detach",diagnostic)
check_clean(work,diagnostic)
projected=tree(work,diagnostic)
assert split_mut(projected,False)==nonpub and split_mut(projected,True)==split_mut(before,True)

union={}
members={}
for lab,rev in [("main",MAIN),*[(str(n),s) for n,s in MEMBERS]]:
    rows=tree(work,rev,PREFIX);members[lab]=rows
    for p,v in rows.items():
        if p in union:assert union[p]==v,(lab,p)
        union[p]=v
actual_mut=split_mut(official,True);projected_mut=split_mut(projected,True)
assert projected_mut==union
assert all(actual_mut.get(p)==v for p,v in union.items())
pubextra=sorted(actual_mut.keys()-union.keys())
stage=tree(work,ADOPTION,PREFIX);stage_before=tree(work,ADOPTION+"^1",PREFIX)
stage_delta={p:e for p,e in stage.items() if stage_before.get(p)!=e}
assert {p:actual_mut[p] for p in pubextra}==stage_delta
hashes=exact_bytes(work,(v[1] for v in official.values()))
dump_gz("nonmutation-equality.jsonl.gz",((p,*v,*hashes[v[1]]) for p,v in sorted(nonpub.items())))
dump_gz("member-union.jsonl.gz",((p,*v,*hashes[v[1]],[lab for lab,entries in members.items() if p in entries]) for p,v in sorted(union.items())))
dump_gz("public-additions.jsonl.gz",((p,*actual_mut[p],*hashes[actual_mut[p][1]]) for p in pubextra))
changes=[]
for p in diff:
    entry={"path":p,"five":non5.get(p),"public":nonpub.get(p)}
    if p in nonpub:
        entry["bytes"],entry["sha256"]=hashes[nonpub[p][1]]
    if p in non5:
        raw=git(work,"cat-file","blob",non5[p][1])
        entry["original_sha256"]=hashlib.sha256(raw).hexdigest()
    lines=gt(work,"log","--topo-order","--reverse","--no-merges","--format=%H%x09%s",PUBLIC,"--not",MAIN,*(s for _,s in MEMBERS),"--",p).splitlines()
    entry["train_commits"]=[line.split("\t",1) for line in lines]
    changes.append(entry)
save("product-and-evidence-changes.json",changes)
def bykind(rows):
    return dict(collections.Counter(p[len(PREFIX):].split("/")[0] for p in rows))
save("proof.json",{"pure_head":five,"pure_tree":TREES[-1],"diagnostic_head":diagnostic,"diagnostic_tree":tree_oid,
     "public":PUBLIC,"public_tree":gt(work,"rev-parse",PUBLIC+"^{tree}"),"nonmutation_equal_paths":len(nonpub),
     "sha256_verified_distinct_public_blobs":len(hashes),"changed_nonmutation_paths":len(diff),
     "member_paths":{lab:bykind(r) for lab,r in members.items()},"union":bykind(union),"public_extra":bykind(pubextra),
     "all_member_bytes_and_modes_preserved_in_both":True,"public_extra_equals_adoption_change":True})
judgments={}
for lab,sha in [("members-product",diagnostic),("public",PUBLIC)]:
    git(work,"checkout","--quiet","--detach",sha);check_clean(work,sha)
    row={}
    for name,tool,mode in [("plan","evidence_records.py","plan"),("strict","evidence_records.py","check"),("architecture","evidence_architecture.py","check")]:
        row[name]=run(lab+"-"+name,[sys.executable,"-B",str(trust/tool),mode,"--root",str(work)],work)
        check_clean(work,sha)
    for key,base in [("main",MAIN),*[(str(n),s) for n,s in MEMBERS]]:
        step="monotonic-"+key
        row[step]=run(lab+"-"+step,[sys.executable,"-B",str(trust/"evidence_candidate_monotonic.py"),"--root",str(work),"--base",base,"--head",sha],work)
        check_clean(work,sha)
    judgments[lab]=row
    save("judgments.json",judgments)
check_clean(work,PUBLIC)
assert not gt(work,"remote") and gt(work,"rev-parse","HEAD")==PUBLIC
print("Observation complete",json.dumps(judgments),flush=True)
