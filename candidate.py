"""在本作業的私人 checkout 重播有雜湊的 T/P 原件，記錄實際受測樹。"""
from hashlib import sha256
from pathlib import Path
import json, lzma, os, subprocess, sys

name, out = sys.argv[1], Path(os.environ["OUT"])
root=Path(os.environ["TESTED_ROOT"])
base=os.environ["TESTED_SHA"]
inputs=Path(__file__).resolve().parent/"inputs"

def git(*args, data=None):
    return subprocess.run(["git","-C",str(root),*args],input=data,stdout=subprocess.PIPE,check=True).stdout

def verify(files, side):
    for f in files:
        expected=f[side]; path=f["path"]
        raw=git("ls-files","--stage","--",path).decode().strip()
        if expected is None:
            assert not raw,(side,path,raw)
            continue
        mode,blob,stage=raw.split("\t",1)[0].split()
        data=git("cat-file","blob",blob)
        assert (mode,len(data),sha256(data).hexdigest())==(expected["mode"],expected["bytes"],expected["sha256"]),(side,path)

known={
    (7325164452,"P"):"c4452f8682c58fb60a3c68ee2e4cfd75ae09df23",
    (7333364722,"T"):"378bd5c4264c9647aa058fa4ae600e8f379cf01f",
    (7333364722,"P"):"907976b785447ecc63e9da022e28cd2960e309a6",
    (7333427730,"T"):"ff43890880f0052fed14c0d223dd21500a09b789",
    (7333427730,"P"):"1628ed585d52370ca65c133986744394ea50a6ec",
    (7333542196,"T"):"5ce21f551185f136fc70cb25da107a6d3210c10a",
    (7333542196,"P"):"36bd4faa4c97c4636fd09cfa6a7e45ebbaad1288",
    (7333828506,"T"):"a5190d25fb7eba134e1130b39acc4bc7b9ff7cdd",
    (7333828506,"P"):"7bd961084e1324e313f32ec9344da680787f86ed",
}
assert git("rev-parse","HEAD").decode().strip()==base=="16f64b652bf9100c8db1d563dbba5b1c7f42a459"
steps=[]
for a in json.loads((inputs/f"{name}.json").read_bytes()):
    raw=lzma.decompress((inputs/a["path"]).read_bytes(),memlimit=64<<20)
    assert len(raw)==a["bytes"] and sha256(raw).hexdigest()==a["sha256"]
    verify(a["files"],"before")
    git("apply","--cached","--binary","--check","-",data=raw)
    git("apply","--cached","--binary","-",data=raw)
    verify(a["files"],"after")
    tree=git("write-tree").decode().strip()
    expected=known.get((a["index"],a["role"]))
    if expected: assert expected==tree,(a["index"],a["role"],expected,tree)
    steps.append(dict(index=a["index"],role=a["role"],bytes=len(raw),sha256=a["sha256"],tree=tree,verified_files=len(a["files"])))
    print("APPLIED",steps[-1],flush=True)
changed=git("diff","--cached","--name-only","-z").decode().split("\0")
assert not {"公理層.md","決策佇列.md"}.intersection(changed)
assert all(not p.startswith(".github/workflows/") for p in changed)
os.environ.update(GIT_AUTHOR_NAME="Reviewer",GIT_AUTHOR_EMAIL="witness@localhost",GIT_COMMITTER_NAME="Reviewer",GIT_COMMITTER_EMAIL="witness@localhost",GIT_AUTHOR_DATE="2026-12-02T00:00:00Z",GIT_COMMITTER_DATE="2026-12-02T00:00:00Z")
commit=git("commit-tree",tree,"-p",base,"-m",f"Rehearse the pinned {name.upper()} candidate").decode().strip()
# git apply --cached 只建過索引。先將索引放回與實際工作檔相同的基底，再正常簽出候選。
git("reset","--mixed",base)
git("checkout","--detach",commit)
dirty=git("status","--porcelain","--untracked-files=no")
assert not dirty,dirty.decode()
(out/"candidate.json").write_text(json.dumps(dict(base=base,package=name,commit=commit,tree=tree,steps=steps),indent=2)+"\n")
print(commit)
