"""Adopt authentic artifacts in a clean fixed checkout and retain only new immutable files."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

root=Path.cwd()
out=Path(os.environ["RUNNER_TEMP"])/"562-adoption";out.mkdir()
cfg=json.loads((Path(__file__).parent/"config.json").read_bytes())
def git(*args):return subprocess.check_output(["git",*args])
def sha(b):return hashlib.sha256(b).hexdigest()
def command(label,args):
    proc=subprocess.run([sys.executable,"-B",*args],capture_output=True)
    (out/(label+".stdout")).write_bytes(proc.stdout)
    (out/(label+".stderr")).write_bytes(proc.stderr)
    (out/(label+".exit")).write_text(str(proc.returncode)+"\n")
    print(label,proc.returncode,proc.stderr.decode(errors="replace")[-400:],flush=True)
    return proc
def checked(label,args):
    proc=command(label,args); assert proc.returncode==0,(label,proc.stderr[-300:]);return proc
def files(which):
    artifact=cfg[which]
    z=Path(os.environ["RUNNER_TEMP"])/(which+".zip")
    assert sha(z.read_bytes())==artifact["digest"]
    with zipfile.ZipFile(z) as orig:
        entries=[e.filename for e in orig.infolist() if not e.is_dir()]
        assert len(set(entries))==len(entries) and all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in entries)
        return {n:orig.read(n) for n in entries}
stage=git("rev-parse","HEAD").decode().strip()
assert stage==cfg["stage"] and not git("status","--porcelain")
arch_prefix=".github/evidence/architecture/"
mut_prefix=".github/evidence/mutations/"
new_arch=[]
if "arch" in cfg:
    az=files("arch")
    name,=[s for s in az if s.endswith("/bundle.json")]
    envelope=json.loads(az[name])
    assert envelope["origin"]["sourceHead"]==cfg["source"] and envelope["origin"]["runId"]==str(cfg["arch"]["run"])
    assert len(az)==10 and name.startswith(envelope["inputKey"]+"/")
    before=command("architecture-before",[".github/scripts/evidence_architecture.py","check","--root","."])
    if before.returncode==0:
        assert json.loads(before.stdout)["inputKey"]==envelope["inputKey"]
    else:
        assert b"STALE" in before.stderr and envelope["inputKey"].encode() in before.stderr,before.stderr
        assert not (root/arch_prefix/envelope["inputKey"]).exists()
        for path,b in az.items():
            dest=root/arch_prefix/path;assert not dest.exists()
            dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b);new_arch.append(arch_prefix+path)
    after=checked("architecture-after",[".github/scripts/evidence_architecture.py","check","--root","."])
    assert json.loads(after.stdout)["inputKey"]==envelope["inputKey"]
if "mutation" in cfg:
    mz=files("mutation")
    assert set(mz)=={"summary.json","mutants_results.json"}
    summary=json.loads(mz["summary.json"])
    assert summary["head"]==cfg["source"] and summary["ledger_sha256"]==sha(mz["mutants_results.json"])
    original=Path(os.environ["RUNNER_TEMP"])/"562-mutation-original";original.mkdir()
    for path,b in mz.items():(original/path).write_bytes(b)
    result=checked("mutation-adopt",[".github/scripts/evidence_records.py","adopt","--root",".","--artifact-dir",str(original)])
    adopted=json.loads(result.stdout)
    assert adopted["origin_head"]==cfg["source"] and adopted["strict_exit"]==0 and adopted["origin_binary_bytes_verified"] and not adopted["binary_bytes_reverified"]
    assert len(adopted["updated"])+len(adopted["retained"])==summary["table_size"]
    record=checked("mutation-store",[".github/scripts/evidence_records.py","check","--root","."])
    assert json.loads(record.stdout)["strict_exit"]==0
assert not git("diff","--name-only","HEAD"),"an existing file changed"
additions=sorted(n for n in git("ls-files","--others","--exclude-standard","-z").decode().split("\0") if n)
assert all(n.startswith((arch_prefix,mut_prefix)) for n in additions) and set(n for n in additions if n.startswith(arch_prefix))==set(new_arch)
if "mutation" in cfg:
    assert bool([n for n in additions if n.startswith(mut_prefix)])==bool(adopted["updated"])
    checked("materialize",[".github/scripts/evidence_records.py","materialize","--root","."])
    checked("original-mutation-check",["tests/mutate.py","--check"])
manifest={"config":cfg,"stage":stage,"additions":{}}
with zipfile.ZipFile(out/"additions.zip","w",compression=zipfile.ZIP_DEFLATED) as z:
    for name in additions:
        raw=Path(name).read_bytes()
        manifest["additions"][name]={"bytes":len(raw),"sha256":sha(raw),"blob":hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()}
        z.writestr(name,raw)
(out/"generated.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("unchanged historical files; new evidence files",len(additions))
