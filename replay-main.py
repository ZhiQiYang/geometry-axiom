"""Dispatch the two original V533 space-12 UI checks to GitHub-hosted runners."""
import argparse, base64, datetime, hashlib, json, re, subprocess

REPO="repos/ZhiQiYang/geometry-axiom"
CARRIER="68df73ba73f43e31c14d2c968a3572a78ffa9799"
def api(path,data=None):
    args=["gh","api",REPO+"/"+path]
    if data is not None:args+=["--method","POST","--input","-"]
    return json.loads(subprocess.check_output(args,input=json.dumps(data).encode() if data is not None else None))
def sha(value):
    if not re.fullmatch("[0-9a-f]{40}",value):raise ValueError(value)
    return value
def dispatch():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--main",action="store_true",help="Resolve live main and verify that #560 has merged into it")
    group.add_argument("--candidate",metavar="FULL_SHA",help="Explicit isolated product commit")
    parser.add_argument("--describe",action="store_true",help="Read source and show the exact job without creating a branch")
    args=parser.parse_args()
    if args.main:
        target=sha(api("git/ref/heads/main")["object"]["sha"])
        pr=api("pulls/560")
        if not pr["merged"]:raise SystemExit("#560 尚未合併，未啟動真 main 複驗")
        merged=sha(pr["merge_commit_sha"])
        if api("compare/"+merged+"..."+target)["status"] not in ("identical","ahead"):raise SystemExit("此 main 尚未含 #560")
    else:
        target=sha(args.candidate)
    assert api("git/commits/"+target)["sha"]==target
    parent=api("git/commits/"+CARRIER)
    tree=api("git/trees/"+parent["tree"]["sha"]+"?recursive=1")
    assert not tree["truncated"]
    blobs={e["path"]:e["sha"] for e in tree["tree"] if e["type"]=="blob"}
    path=".github/workflows/witness.yml"
    raw=base64.b64decode(api("git/blobs/"+blobs[path])["content"])
    assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==blobs[path]
    yml=raw.decode()
    cluster="codex/line4-h3-narrow-controls-2642119c"
    assert yml.count(cluster)==1 and "contents: read" in yml and yml.count("persist-credentials: false")==2
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    name="codex/line4-h3-space12-"+target[:12]+"-"+stamp
    start=yml.index("        width:"); end=yml.index("    steps:",start)
    yml=yml[:start]+"        width: [1400,390]\n        target:\n          - {group: space12, mode: after, sha: "+target+"}\n"+yml[end:]
    yml=yml.replace(cluster,name)
    summary={"product":target,"carrier":CARRIER,"files":{k:blobs[k] for k in ["run.sh","run.cjs","space.cjs"]},"widths":["1400x900","390x844"],"checks":["V533_12_DERIVED_TIMBER_CANDIDATES","V533_12_SAVED_MODEL_UNCHANGED","V533_12_REAL_HOST_ROW_IN_VIEW"]}
    if args.describe:
        print(json.dumps(summary,ensure_ascii=False,indent=2));return
    edited=api("git/trees",{"base_tree":tree["sha"],"tree":[{"path":path,"content":yml,"type":"blob","mode":"100644"}]})
    c=api("git/commits",{"parents":[CARRIER],"tree":edited["sha"],"message":"Recheck the saved project and all fifteen source timbers at both viewport widths"})
    ref=api("git/refs",{"ref":"refs/heads/"+name,"sha":c["sha"]})
    assert ref["object"]["sha"]==c["sha"]
    print(json.dumps({**summary,"control":c["sha"],"branch":name,"results":"gh run list -R ZhiQiYang/geometry-axiom --branch "+name},ensure_ascii=False,indent=2))
if __name__=="__main__":dispatch()