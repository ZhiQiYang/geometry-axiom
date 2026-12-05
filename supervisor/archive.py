"""Preserve the original Actions ZIP bytes and then read every published Git blob back."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import base64
import hashlib
import io
import json
import os
import subprocess
import zipfile

repo="repos/ZhiQiYang/geometry-axiom/"
run=int(os.environ["PROOF_RUN"])
carrier=os.environ["CARRIER"]
ref=os.environ["ARCHIVE_REF"]
assert ref.startswith("codex/560-freshness-equivalence-originals-")
def gh(api,data=None,raw=False):
    cmd=["gh","api",repo+api]
    if raw:
        cmd+=["-H","Accept: application/vnd.github.raw+json"]
    if data is not None:
        cmd+=["--method","POST","--input","-"]
    out=subprocess.check_output(cmd,input=json.dumps(data).encode() if data is not None else None)
    return out if raw else json.loads(out)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def serialized(obj):
    return (json.dumps(obj,indent=2,sort_keys=True)+"\n").encode()

info=gh(f"actions/runs/{run}")
assert info["head_sha"]==carrier and info["conclusion"]=="success" and info["run_attempt"]==1
jobs=gh(f"actions/runs/{run}/jobs?per_page=100")["jobs"]
assert {j["name"] for j in jobs}=={"measure (full)","measure (sparse)","compare"}
assert all(j["conclusion"]=="success" for j in jobs)
art=gh(f"actions/runs/{run}/artifacts")["artifacts"]
assert {a["name"] for a in art}=={"full","sparse","comparison"}
files={"source-run.json":serialized(info),"source-jobs.json":serialized(jobs),"source-artifacts.json":serialized(art)}
manifest={}
for a in art:
    name=a["name"]
    raw=gh(f"actions/artifacts/{a['id']}/zip",raw=True)
    assert len(raw)==a["size_in_bytes"] and a["digest"]=="sha256:"+sha(raw)
    files[name+".zip"]=raw
    z=zipfile.ZipFile(io.BytesIO(raw))
    assert not z.testzip()
    manifest[name]={"id":a["id"],"bytes":len(raw),"sha256":sha(raw),"members":len(z.namelist())}
    if name=="comparison":
        for f in ["report.json","comparison-index.json"]:
            files[f]=z.read(f)
    else:
        if name=="full":
            retained=json.loads(z.read("retained-paths.json"))
        for f in ["checkout.json","commands.json","architecture.stdout","materialize.stdout","check.stdout","fixed-strict.stdout","monotonic-main.stdout","monotonic-pr-head.stdout"]:
            files[f"{name}/{f}"]=z.read(f)
r=json.loads(files["report.json"])
assert not r["differences_after_path_normalization"] and r["mutation_ids"]==152
assert sorted(c["mode"] for c in r["checkouts"])==["full","sparse"]
r0=r["checkouts"][0]
roots=[Path("literal-full"),Path("literal-sparse")]
for root in roots:
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=root).decode().strip()==r0["head"]
assert (roots[0]/"evidence").is_dir() and not (roots[1]/"evidence").exists()
total=0
for name,(mode,oid,size,expected) in retained.items():
    paths=[root/name for root in roots]
    digest=hashlib.sha256()
    if mode=="120000":
        x,y=[os.fsencode(os.readlink(p)) for p in paths]
        assert x==y
        digest.update(x)
        count=len(x)
    else:
        assert all(p.is_file() and not p.is_symlink() for p in paths)
        count=0
        with paths[0].open("rb") as a, paths[1].open("rb") as b:
            while True:
                x,y=a.read(131072),b.read(131072)
                assert x==y,name
                if not x:
                    break
                digest.update(x)
                count+=len(x)
    assert count==size and digest.hexdigest()==expected, name
    total+=count
assert len(retained)==r["retained_files"] and total==r["retained_total_bytes"]
literal={"head":r0["head"],"tree":r0["tree"],"compared_files":len(retained),"compared_bytes":total,
         "different_files":0,"chunk_bytes":131072,"each_file_digest_matches_independent_measurement":True,
         "actions_run":os.environ["GITHUB_RUN_ID"]}
files["literal-comparison.json"]=serialized(literal)
summary={"run":run,"carrier":carrier,"source_tree":r0["tree"],"source_head":r0["head"],"parents":r0["parents"],"artifacts":manifest}
files["archive-index.json"]=serialized(summary)
url="https://github.com/ZhiQiYang/geometry-axiom"
subsets=r["candidate_subsets"]
mat=r["materialized"]
lines=["# PR 560 repository evidence checkout comparison","",
       f"Both hosted jobs checked out commit `{r0['head']}` at `product`, tree `{r0['tree']}`. Its parents are `{r0['parents'][0]}` and `{r0['parents'][1]}`. [Actions run {run}]({url}/actions/runs/{run}).","",
       "The full job used the original checkout settings at depth 2. The sparse job used the original PR 546 depth-2 blobless non-cone checkout, with patterns `/*` and `!/evidence/`. Each job enumerated the complete Git tree before materialization. It also checked the presence or absence of each root evidence file and hashed every retained file as read from its working tree.","",
       f"Compared {r['retained_files']:,} retained files ({r['retained_total_bytes']:,} bytes), including {r['tests_evidence_files']:,} files in tests/evidence and {r['formal_evidence_files']:,} files in .github/evidence. The root evidence directory contains {r['excluded_tree_files']:,} tracked files.","",
       f"A third hosted runner read the same {len(retained):,} retained paths from two fresh checkouts side-by-side and compared every byte directly. Its per-file SHA-256 also matched each independent job's manifest. [Literal comparison](literal-comparison.json).","",
       f"All {r['mutation_ids']} selected records, including {r['frozen_seed_records']} frozen seed records, are covered. The original materialized ledger is {mat['bytes']:,} bytes, SHA-256 `{mat['sha256']}`. Compare the original plan, complete original strict table, fixed-path CLI streams, executable check scripts at the pinned revision, and every selected record's CAS and provenance in the two archives. The original evaluator's binary byte re-verification flag was `{mat['binary_bytes_reverified']}`.","",
       f"The architecture input key is `{r['architecture']['inputKey']}`. There are {r['architecture']['ownedCount']} owned sources and {r['architecture']['exclusionCount']} exclusions. The original existing bundles, context, inventory, and selection are retained. The existing input and original receipt checks did not regenerate executions.","",
       f"The original immutable candidate guard compared {subsets['main']['base_candidates']} main candidates and {subsets['pr-head']['base_candidates']} PR-head candidates to {subsets['main']['head_candidates']} candidates in the synthetic merge. The two parent trees and the integrated candidate manifest are included in each archive.","",
       f"The comparison job inspected {r['compared_payload_files']} independent payload members. Raw byte equality for every payload: `{r['all_raw_payloads_equal']}`. The only eligible normalization replaces the checkout root in three CLI streams. See [comparison-index.json](comparison-index.json) for every original stream digest and [report.json](report.json) for all command exits. Checkout settings and raw command receipts are preserved separately.","",
       "| Original ZIP | GitHub artifact | Bytes | SHA-256 |","|---|---:|---:|---|"]
for n,a in sorted(manifest.items()):
    lines.append(f"| [{n}.zip]({n}.zip) | {a['id']} | {a['bytes']} | `{a['sha256']}` |")
files["README.md"]=("\n".join(lines)+"\n").encode()
entries=[]
for path,data in files.items():
    oid=hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
    assert gh("git/blobs",{"encoding":"base64","content":base64.b64encode(data).decode()})["sha"]==oid
    entries.append(dict(path=path,type="blob",mode="100644",sha=oid))
tree=gh("git/trees",{"tree":entries})["sha"]
matches=gh("git/matching-refs/heads/"+ref)
existing=[m for m in matches if m["ref"]=="refs/heads/"+ref]
if existing:
    commit=existing[0]["object"]["sha"]
    prior=gh("git/commits/"+commit)
    assert prior["tree"]["sha"]==tree and [p["sha"] for p in prior["parents"]]==[carrier]
else:
    commit=gh("git/commits",{"tree":tree,"parents":[carrier],"message":"Preserve original full and sparse checkout evidence at the PR 560 merge"})["sha"]
    assert gh("git/refs",{"ref":"refs/heads/"+ref,"sha":commit})["object"]["sha"]==commit
assert gh("git/ref/heads/"+ref)["object"]["sha"]==commit
actual=gh("git/trees/"+tree+"?recursive=1")
assert not actual["truncated"] and {m["path"]:m["sha"] for m in actual["tree"] if m["type"]=="blob"}=={m["path"]:m["sha"] for m in entries}
for e in entries:
    actual_raw=gh("git/blobs/"+e["sha"],raw=True)
    assert actual_raw==files[e["path"]], e["path"]
print(json.dumps({"permanent_sha":commit,"permanent_tree":tree,"readback_files":len(entries),"readback_bytes":sum(map(len,files.values())),**summary},indent=2))

