"""Verify the official evidence store against the actual two-parent cost/pin checkout."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

root=Path.cwd()
out=root.parent/"output"
out.mkdir(exist_ok=True)
src=Path(__file__).with_name("join.json")
join=json.loads(src.read_bytes())
def git(*args):
    return subprocess.check_output(["git",*args]).decode().strip()
assert git("rev-parse","HEAD")==join["join"]
parents=git("rev-list","--parents","-n","1","HEAD").split()[1:]
assert parents==[join["cost"],join["pin"]]
assert git("rev-parse","HEAD^{tree}")==join["tree"]
for key,head in [("pinDelta",parents[0]),("costDelta",parents[1])]:
    assert set(git("diff","--name-only",head,"HEAD").splitlines())==set(join[key])
for path in [*join["pinDelta"],*join["costDelta"]]:
    declared=(join["pinDelta"]|join["costDelta"])[path][1]
    assert git("rev-parse","HEAD:"+path)==declared
checker=Path(".github/scripts/evidence_architecture.py")
assert git("hash-object",checker.as_posix())=="b1afdae192b23658a560c9f2f681bfcb7c486297"
spec=importlib.util.spec_from_file_location("evidence_architecture",checker)
ev=importlib.util.module_from_spec(spec)
sys.path.insert(0,str(checker.parent.resolve()))
spec.loader.exec_module(ev)
store=Path(os.environ["RUNNER_TEMP"])/"prior-store"
store.mkdir()
with zipfile.ZipFile(os.environ["ARCHIVE"]) as bundle:
    for entry in bundle.infolist():
        if entry.is_dir():continue
        p=Path(entry.filename)
        assert len(p.parts)==3 and not p.is_absolute() and ".." not in p.parts,p
        dest=store/p
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(bundle.read(entry))
stored,=store.glob("*/*/bundle.json")
original=json.loads(stored.read_bytes())
context=ev.current_context(root)
before=original["context"]
key=ev.digest(ev.canonical(context))
info={"join":join,"archiveSha256":hashlib.sha256(Path(os.environ["ARCHIVE"]).read_bytes()).hexdigest(),
      "origin":original["origin"],"storedKey":original["inputKey"],"actualKey":key,"completeContextEqual":before==context,
      "differingFields":[k for k in sorted(set(before)|set(context)) if before.get(k)!=context.get(k)],
      "contextInputs":[r for r in context["inputs"] if r["path"] in {*join["pinDelta"],*join["costDelta"]}]}
assert len(list(stored.parent.glob("*")))==10
(out/"comparison.json").write_bytes((json.dumps(info,indent=2)+"\n").encode())
(out/"join.json").write_bytes(src.read_bytes())
proc=subprocess.run([sys.executable,"-B",checker.as_posix(),"check","--root",".","--store",str(store)],capture_output=True)
(out/"check.stdout").write_bytes(proc.stdout)
(out/"check.stderr").write_bytes(proc.stderr)
(out/"check.exit").write_text(str(proc.returncode)+"\n")
print(json.dumps(info,ensure_ascii=False))
print(proc.stdout.decode(),proc.stderr.decode())
assert git("status","--porcelain")==""
assert proc.returncode==0 and before==context and key==original["inputKey"]
default=root/ev.DEFAULT_STORE
added=[]
for file in stored.parent.iterdir():
    if not file.is_file():continue
    dest=default/file.relative_to(store)
    if dest.exists():
        assert dest.read_bytes()==file.read_bytes()
        continue
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(file,dest)
    added.append(dest.relative_to(root).as_posix())
real=subprocess.run([sys.executable,"-B",checker.as_posix(),"check","--root","."],capture_output=True)
(out/"default-store.stdout").write_bytes(real.stdout)
(out/"default-store.stderr").write_bytes(real.stderr)
(out/"default-store.exit").write_text(str(real.returncode)+"\n")
(out/"staged-for-default-check.json").write_text(json.dumps(sorted(added),indent=2)+"\n")
print("default store",real.returncode,real.stdout.decode(),real.stderr.decode())
assert real.returncode==0
