"""Read only GitHub objects and validate the ownership of the 258a mutation additions."""
import base64
import collections
import gzip
import hashlib
import io
import json
import re
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE=Path(__file__).resolve().parent
REPO="repos/ZhiQiYang/geometry-axiom"
PRS=[545,552,555,556,559]
PIN="258a35d2367ae48dd3b465160346996671e76545"
PARENT="313755fb5c323638ab7fa1993e1494860412d4ab"
INT="9bd2aba2871ec0a6e22973527aa5e05c394b744b"
MAIN="16f64b652bf9100c8db1d563dbba5b1c7f42a459"
PREFIX=".github/evidence/mutations/"
ARCHIVE_DIGEST="942e80bb24a80a48cf243bb5d12d2ba6e0007a0492b373a672ce3fa39c2e173f"
OLD_PUBLIC="0e7ec367fcf4aa12183646bc3770261f10ca81d5"
OLD_RECON="2642119cae13c3ee5d7cbb33cac9d5b9054c41f9"

def dumps(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()

def new(name,data):
    p=HERE/name
    if p.is_file():
        assert p.read_bytes()==data,p
    else:
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_bytes(data)

def api(args=None,payload=None):
    proc=subprocess.run(["gh","api",*args],input=json.dumps(payload).encode() if payload else None,capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode()[:240]+" "+proc.stdout.decode()[:320])
    return json.loads(proc.stdout)

def gql(parts):
    data=api(["graphql","--input","-"],dict(query='query {repository(owner:"ZhiQiYang",name:"geometry-axiom"){'+parts+'}}'))
    assert not data.get("errors"), data.get("errors")
    return data["data"]["repository"]

def graph_path(sha,path):
    return 'object(expression:"'+sha+':'+path+'"){oid}'

def oid(raw,kind="blob"):
    return hashlib.sha1(kind.encode()+b" "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def ghash(raw):
    return hashlib.sha256(raw).hexdigest()

def collect_refs():
    path=HERE/"graph.json"
    if path.is_file(): return json.loads(path.read_bytes())
    def member_data(n):
        pr=api([REPO+"/pulls/"+str(n),"--jq","{head:.head.sha,base:.base.sha,body:.body}"])
        pages=api(["--paginate","--slurp",REPO+f"/pulls/{n}/commits?per_page=100"])
        commits=[dict(s=c["sha"],p=[x["sha"] for x in c["parents"]]) for batch in pages for c in batch]
        assert len(commits)<250 and pr["head"] in [c["s"] for c in commits]
        return n,dict(head=pr["head"],base=pr["base"],commits=commits)
    with ThreadPoolExecutor(max_workers=4) as ex: prs=dict(ex.map(member_data,PRS))
    train=api([REPO+"/pulls/560","--jq","{head:.head.sha,base:.base.sha,body:.body}"])
    assert train["head"]==INT and train["base"]==MAIN
    advertised={int(n):h for n,h in re.findall(r"^\| #(545|552|555|556|559)[^|]*\| `([a-f0-9]{40})`",train["body"],re.M)}
    assert set(advertised)==set(PRS),advertised
    compare=api(["--paginate","--slurp",REPO+f"/compare/{MAIN}...{INT}?per_page=100"])
    cmp=dict(total=compare[0]["total_commits"],base=compare[0]["merge_base_commit"]["sha"],commits=[
        dict(s=c["sha"],p=[a["sha"] for a in c["parents"]],t=c["commit"]["message"].splitlines()[0])
        for batch in compare for c in batch["commits"]])
    assert cmp["base"]==MAIN and len(cmp["commits"])==cmp["total"]
    graph={c["s"]:c for c in cmp["commits"]}
    assert graph[PIN]["p"]==[PARENT]
    direct=[]
    def direct_record(head,merge,position):
        owner=[n for n,pr in prs.items() if head in {c["s"] for c in pr["commits"]}]
        if owner: direct.append(dict(head=head,merge=merge,position=position,prs=owner))
        return bool(owner)
    s=INT
    merges=[]
    while s!=MAIN:
        c=graph[s]; par=c["p"]
        if len(par)>1:
            merges.append(c)
            for i,other in enumerate(par):
                direct_record(other,s,i)
        s=par[0]
    assert set(advertised.values())<={d["head"] for d in direct},advertised
    realmain=api([REPO+"/git/ref/heads/main"])["object"]["sha"]
    assert realmain==MAIN
    assert prs[556]["head"].startswith("960b3d65")
    result=dict(main=MAIN,train=INT,prs=prs,advertised=advertised,firstParentMerges=merges,
                directMemberParents=direct,trainAncestors=sorted(graph))
    new("graph.json",dumps(result))
    return result

def scoped_roots(heads):
    f=HERE/"roots.json"
    if f.exists(): return json.loads(f.read_bytes())
    roots={}
    for start in range(0,len(heads),32):
        group=heads[start:start+32]
        parts=" ".join(f'h{i}:object(oid:"{h}"){{oid ... on Commit{{tree{{oid}}}}}} m{i}:'+graph_path(h,PREFIX.rstrip("/"))
                       for i,h in enumerate(group))
        values=gql(parts)
        for i,h in enumerate(group):
            assert values[f"h{i}"]["oid"]==h and values[f"m{i}"]
            roots[h]=dict(tree=values[f"h{i}"]["tree"]["oid"],mutationTree=values[f"m{i}"]["oid"])
    new("roots.json",dumps(roots)); return roots

def mutation_tree(tree):
    path=HERE/"trees"/(tree+".json.gz")
    if path.is_file(): entries=json.loads(gzip.decompress(path.read_bytes()))
    else:
        data=api([REPO+"/git/trees/"+tree+"?recursive=1"])
        assert data["sha"]==tree and data["truncated"] is False
        entries={x["path"]:[x["mode"],x["type"],x["sha"],x.get("size")] for x in data["tree"]}
        new("trees/"+tree+".json.gz",gzip.compress(dumps(entries),mtime=0))
    children=collections.defaultdict(list)
    for key,(mode,kind,sha,size) in entries.items():
        folder,_,name=key.rpartition("/")
        children[folder].append((name,mode,kind,sha))
    for folder,rows in children.items():
        ordered=sorted(rows,key=lambda r:r[0].encode()+(b"/" if r[2]=="tree" else b""))
        content=b"".join(mode.lstrip("0").encode()+b" "+name.encode()+b"\0"+bytes.fromhex(sha) for name,mode,kind,sha in ordered)
        assert oid(content,"tree")==((entries[folder][2]) if folder else tree),folder
    return tree,{PREFIX+k:[a[0],a[2],a[3]] for k,a in entries.items() if a[1]=="blob"}

def read_bytes(oids):
    persist=HERE/"blobs"
    missing=[o for o in oids if not (persist/(o+".gz")).exists()]
    for start in range(0,len(missing),22):
        group=missing[start:start+22]
        values=gql(" ".join(f'b{i}:object(oid:"{h}"){{oid ... on Blob{{byteSize isBinary isTruncated text}}}}' for i,h in enumerate(group)))
        for i,h in enumerate(group):
            o=values[f"b{i}"]
            assert o["oid"]==h
            if o["text"] is None or o["isBinary"] or o["isTruncated"]:
                raw=base64.b64decode(api([REPO+"/git/blobs/"+h])["content"])
            else: raw=o["text"].encode()
            assert len(raw)==o["byteSize"] and oid(raw)==h,h
            new("blobs/"+h+".gz",gzip.compress(raw,mtime=0))
    verified={}
    for h in oids:
        b=gzip.decompress((persist/(h+".gz")).read_bytes())
        assert oid(b)==h; verified[h]=[len(b),ghash(b)]
    return verified

def run():
    graph=collect_refs(); prs={int(n):v for n,v in graph["prs"].items()}
    member_heads={s for p in prs.values() for s in (c["s"] for c in p["commits"])}
    historical_prs={int(n):set(c["s"] for c in d["commits"])&set(graph["trainAncestors"]) for n,d in prs.items()}
    heads=sorted({*member_heads,MAIN,PIN,PARENT,INT,OLD_PUBLIC,OLD_RECON})
    roots=scoped_roots(heads); assert set(roots)==set(heads)
    with ThreadPoolExecutor(max_workers=4) as ex:
        trees=dict(ex.map(mutation_tree,sorted({v["mutationTree"] for v in roots.values()})))
    def files(h): return trees[roots[h]["mutationTree"]]
    pre,post=files(PARENT),files(PIN)
    added=sorted(post.keys()-pre.keys());deleted=pre.keys()-post.keys()
    changed=[k for k in pre.keys()&post.keys() if pre[k]!=post[k]]
    assert len(added)==300 and not deleted and not changed
    origins=collections.Counter(k[len(PREFIX):].split("/")[0] for k in added)
    assert origins==dict(candidates=149,objects=149,ledgers=1,origins=1)
    raw=read_bytes(sorted({post[k][1] for k in added}))
    meta=[]
    branch_heads={c:sorted(n for n,d in prs.items() if c in {r["s"] for r in d["commits"]}) for c in member_heads}
    owners={}
    for h in [MAIN,*sorted(member_heads)]:
        intersect=sorted(set(added)&files(h).keys())
        by_oid=sorted({v[1] for v in files(h).values()}&set(raw))
        owners[h]=dict(pr=branch_heads.get(h,[]),presentPaths=intersect,sameBlobAtAnyMutationPath=by_oid,
                       totalMutationFiles=len(files(h)),mutationTree=roots[h]["mutationTree"])
    for k in added:
        mode,blob,size=post[k]
        assert raw[blob][0]==size and mode=="100644"
        prior=[h for h in owners if k in files(h)]
        stages={h:files(h).get(k) for h in (PIN,OLD_RECON,OLD_PUBLIC,INT)}
        assert not prior and all(v==post[k] for v in stages.values()),(k,prior,stages)
        meta.append(dict(path=k,mode=mode,blob=blob,bytes=size,sha256=raw[blob][1],owner=PIN,
                         inParent=False,presentAtMainOrMembers=prior,presentAtTrainStages=sorted(stages)))
    for h,o in owners.items():
        assert not o["presentPaths"]
        assert not o["sameBlobAtAnyMutationPath"],h
    old=HERE.parents[1]/"b188-complete-product-result"/"15715552054.zip"
    assert ghash(old.read_bytes())==ARCHIVE_DIGEST
    with zipfile.ZipFile(old) as z:
        archived=[json.loads(l) for l in gzip.decompress(z.read("public-additions.jsonl.gz")).splitlines()]
        union={x[0] for x in (json.loads(l) for l in gzip.decompress(z.read("member-union.jsonl.gz")).splitlines())}
    assert sorted(archived)==sorted([m["path"],m["mode"],m["blob"],m["bytes"],m["sha256"]] for m in meta)
    assert not (set(added)&union)
    old_json=HERE.parents[1]/"b188-original-train"/"reconciliation"/"mutation-paths.json"
    oldlist=json.loads(old_json.read_bytes())
    assert {r["path"]:(r["new_mode"],r["actual"]) for r in oldlist if r["status"]=="A" and r["five"] is None}=={r["path"]:(r["mode"],r["blob"]) for r in meta}
    record=dict(scope="All 300 mutation-store additions relative to the only parent. Git tree membership, mode, and complete blob bytes.",
                main=MAIN,publicHead=INT,owner=PIN,ownerOnlyParent=PARENT,counts=dict(added=300,modified=0,deleted=0,byKind=origins),
                publicArchive=dict(run=47097680280,artifact=15715552054,zipSha256=ARCHIVE_DIGEST),
                distinctNewBlobs=len(raw),allMemberCommitCount=len(member_heads),distinctMutationTreeCount=len(trees),
                fixedCurrentHeads={n:d["head"] for n,d in prs.items()},integratedAdvertisedHeads=graph["advertised"],
                allFirstParentMemberJoins=graph["directMemberParents"],commitsByMember={n:sorted(c["s"] for c in d["commits"])for n,d in prs.items()},
                historicallyIntegratedMemberCommits={n:sorted(v) for n,v in historical_prs.items()},
                owners=owners,additions=meta)
    new("ownership.json",dumps(record))
    new("additions.json",dumps(meta))
    print(json.dumps({k:record[k] for k in ("counts","distinctNewBlobs","allMemberCommitCount","distinctMutationTreeCount","fixedCurrentHeads","integratedAdvertisedHeads")}))
    print("main and member overlaps",[(h,v["presentPaths"],len(v["sameBlobAtAnyMutationPath"])) for h,v in owners.items() if v["presentPaths"] or v["sameBlobAtAnyMutationPath"]])
    print("direct",len(graph["directMemberParents"]),"historical commits",{p:len(v)for p,v in historical_prs.items()},"output",ghash((HERE/"ownership.json").read_bytes()))
if __name__=="__main__": run()

