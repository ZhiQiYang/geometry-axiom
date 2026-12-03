"""Execute the five pinned inputs once against the fixed upstream implementation."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

main = "16f64b652bf9100c8db1d563dbba5b1c7f42a459"
members = [
    (555, "e1581aeff4632c503eef9f4d8b56799b303aa790"),
    (545, "a6a756a4acd1080452772220d64401f239f8d7d5"),
    (556, "5bb1c17db3148fe7cb8e7602306db544fc663afc"),
    (552, "1c081d80ae1a448766acf5952c709af2f28ef639"),
    (559, "f3133d8494d9241532557c803cb3e14b44455c9e"),
]
temp = Path(os.environ["RUNNER_TEMP"])
out = temp / "train-report"
out.mkdir()
db = temp / "inputs.git"
tools = temp / "trusted" / ".github" / "scripts"
tools.mkdir(parents=True)
scratch = temp / "dry-run-temp"
scratch.mkdir()
env = dict(os.environ, TMPDIR=str(scratch), GIT_AUTHOR_NAME="Diagnostic",
           GIT_AUTHOR_EMAIL="diagnostic@example.invalid", GIT_COMMITTER_NAME="Diagnostic",
           GIT_COMMITTER_EMAIL="diagnostic@example.invalid", GIT_TERMINAL_PROMPT="0")
def git(*args, input=None, check=True):
    return subprocess.run(["git", "-c", "gc.auto=0", "-C", str(db), *args],
                          check=check, input=input, capture_output=True, env=env)
def save(name, data):
    (out/name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
save("inputs.json", {"main":main,"members":members,"runner_initial_free_bytes":shutil.disk_usage(temp).free})
subprocess.run(["git","init","--bare",str(db)],check=True)
subprocess.run(["git","-c","gc.auto=0","-C",str(db),"fetch","--no-tags","--no-write-fetch-head",
    "https://github.com/ZhiQiYang/geometry-axiom.git",main,*(s for _,s in members)],env=env,check=True)
for sha in [main,*(s for _,s in members)]:
    assert git("cat-file","-t",sha).stdout==b"commit\n"
assert git("rev-parse","--is-shallow-repository").stdout==b"false\n"
hashes={}
for name in ("evidence_train.py","evidence_records.py","evidence_architecture.py"):
    path=f".github/scripts/{name}"
    raw=git("show",main+":"+path).stdout
    sha=git("rev-parse",main+":"+path).stdout.decode().strip()
    assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==sha
    (tools/name).write_bytes(raw);hashes[path]={"git_blob":sha,"sha256":hashlib.sha256(raw).hexdigest()}
save("validators.json",hashes)
cmd=[sys.executable,"-B",str(tools/"evidence_train.py"),"--repo",str(db),"--main",main]
for pr,sha in members:cmd+=["--pr",f"{pr}={sha}"]
cmd+=["--dry-run"]
save("command.json",cmd)
print("Starting original dry-run:"," ".join(cmd),flush=True)
last=""
with (out/"stdout.txt").open("wb") as stdout,(out/"stderr.txt").open("wb") as stderr:
    process=subprocess.Popen(cmd,stdout=stdout,stderr=stderr,env=env)
    while process.poll() is None:
        # The original unconditionally cleans its transient directory on refusal.
        # Observe completed prefix JSONs; writes only to our external diagnostics.
        for p in scratch.glob("geometry-evidence-train-*/prefixes/*.json"):
            dest=out/("prefix-"+p.name)
            if dest.exists(): continue
            try:
                raw=p.read_bytes(); data=json.loads(raw)
            except (FileNotFoundError, json.JSONDecodeError):
                continue
            assert data["members"]==[{"pr":pr,"head":s} for pr,s in members[:data["index"]]]
            dest.write_bytes(raw)
            print("Original completed prefix",data["index"],data["pr"],flush=True)
        time.sleep(.5)
code=process.returncode
status={"exit_code":code,"dry_run_calls":1,"published":False,
        "observed_prefix_files":[p.name for p in sorted(out.glob("prefix-*.json"))]}
if code!=0:
    print((out/"stderr.txt").read_text(errors="replace")[:5000],flush=True)
    # Only actual source/path conflicts are reported in this separate diagnostic.
    # Stop at the first Git refusal. No conflicting content is resolved here.
    previous=main;git_rows=[]
    for pr,sha in members:
        p=git("merge-tree","--write-tree","--name-only","-z","--no-messages",previous,sha,check=False)
        tokens=p.stdout.rstrip(b"\0").split(b"\0") if p.stdout else []
        paths=[s.decode("utf8") for s in tokens[1:] if s]
        row={"pr":pr,"head":sha,"previous":previous,"git_exit":p.returncode,
             "stdout_tree":tokens[0].decode() if tokens else None,"source_conflicts":[s for s in paths if not s.startswith(".github/evidence/")],
             "evidence_conflicts":[s for s in paths if s.startswith(".github/evidence/")],"stderr":p.stderr.decode(errors="replace")}
        git_rows.append(row)
        if p.returncode:break
        tree=tokens[0].decode()
        previous=git("commit-tree",tree,"-p",previous,"-p",sha,input=f"Source-only inspection {pr}\n".encode()).stdout.decode().strip()
    save("git-source-only.json",git_rows)
    print("Last source-only merge:",json.dumps(git_rows[-1],ensure_ascii=False),flush=True)
else:
    original=json.loads((out/"stdout.txt").read_bytes())
    assert not original["published"] and not original["merge_ready"]
    status["prefixes"]=[{"index":v["index"],"pr":v["pr"],"tree":v["tree"],"strict_exit":v["mutations"]["strict_exit"]} for v in original["prefixes"]]
save("status.json",status)
print(json.dumps(status),flush=True)
sys.exit(code)
