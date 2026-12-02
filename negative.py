"""在候選的私人工作樹單撤一行，記錄正反版本及 Git 樹。"""
import hashlib, json, lzma, os, subprocess, sys
from pathlib import Path
name=sys.argv[1]
root=Path(os.environ["TESTED_ROOT"])
out=Path(os.environ["OUT"])
src=Path(__file__).resolve().parent/"inputs"
if name=="h3":
    package="h3-7333574868-P.patch.xz"
    old=b"return references.timbers.filter(t=>t.geometry?.surface===placementId)"
    new=b"return SourceInspector.timbersForPlacement(references,placementId,{worldBounds:true})"
else:
    package="h4-7333828506-P.patch.xz"
    old=new=b'$("smGeneratedFaces").innerHTML='
lines=lzma.decompress((src/package).read_bytes()).splitlines()
def only(prefix,needle):
    found=[ln[1:] for ln in lines if ln.startswith(prefix) and needle in ln]
    assert len(found)==1,(name,prefix,needle,found)
    return found[0]
before,after=only(b"-",old),only(b"+",new)
p=root/"geometry-web/space-workspace.js"
data=p.read_bytes()
assert data.count(after)==1
p.write_bytes(data.replace(after,before))
def git(*args):
    return subprocess.check_output(["git","-C",str(root),*args]).decode().strip()
positive=git("rev-parse","HEAD")
git("add","--","geometry-web/space-workspace.js")
tree=git("write-tree")
env={"GIT_AUTHOR_NAME":"Reviewer","GIT_AUTHOR_EMAIL":"witness@localhost","GIT_COMMITTER_NAME":"Reviewer","GIT_COMMITTER_EMAIL":"witness@localhost","GIT_AUTHOR_DATE":"2026-12-02T00:00:00Z","GIT_COMMITTER_DATE":"2026-12-02T00:00:00Z"}
os.environ.update(env)
commit=git("commit-tree",tree,"-p",positive,"-m",f"Withdraw the {name.upper()} UI control")
git("checkout","--detach",commit)
(out/"withdrawal.json").write_text(json.dumps({"candidate":positive,"withdrawn":commit,"tree":tree,"file":"geometry-web/space-workspace.js","original_line":before.decode(),"product_line":after.decode()},ensure_ascii=False,indent=2)+"\n")
