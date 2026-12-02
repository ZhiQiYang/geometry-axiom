import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

SOURCE = os.environ["ME_SOURCE"]
RUN = os.environ["ME_RUN"]
BRANCH = os.environ["ME_BRANCH"]
TEMP = Path(os.environ["RUNNER_TEMP"])
WORK = TEMP / "stage-one-adoption"
REPORT = TEMP / "official-adoption"
ARTIFACTS = ("pr357-architecture-refresh", "architecture-repo-evidence", "mutation-complete-evidence")
JOBS = {"plan", "Verify merged architecture with original commands", "Verify complete mutation evidence",
        *("mutation (" + section + ")" for section in ("core-1","core-2","core-3","core-4","bridge-1","bridge-2","bridge-3"))}
SEEDS = ("tests/mutants_results.json", "geometry-core/domain-decoupling/product-architecture-receipt.json",
         "geometry-core/domain-decoupling/product-architecture-scan.json", "geometry-core/domain-decoupling/PRODUCT-ARCHITECTURE.md")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def command(*args):
    return subprocess.check_output(list(map(str, args)))

def git(*args):
    return command("git", *args).decode().strip()

def save(name, obj):
    (REPORT / name).write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")

def extract(raw, folder):
    folder.mkdir()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None
        seen = set()
        for row in z.infolist():
            path = PurePosixPath(row.filename)
            assert not path.is_absolute() and ".." not in path.parts and "\\" not in row.filename
            assert row.filename.rstrip("/") == str(path) and stat.S_IFMT(row.external_attr >> 16) != stat.S_IFLNK
            if row.is_dir():
                continue
            assert path not in seen
            seen.add(path)
            target = folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                out.write(z.read(row))

def original(label, *args):
    result = subprocess.run(list(map(str,args)),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    (REPORT / (label+".stdout")).write_bytes(result.stdout)
    (REPORT / (label+".stderr")).write_bytes(result.stderr)
    if result.returncode:
        print(label, result.stdout.decode(errors="replace")[-1600:], result.stderr.decode(errors="replace")[-1600:], flush=True)
    result.check_returncode()
    return result.stdout

def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}

def adopt():
    assert git("rev-parse","HEAD") == SOURCE and not git("status","--porcelain")
    before_seeds = {p: git("rev-parse","HEAD:"+p) for p in SEEDS}
    sources = json.loads((REPORT/"github-inputs.json").read_bytes())
    mut = WORK / "mutation-complete-evidence"
    assert set(snapshot(mut)) == {"summary.json","mutants_results.json"}
    summary = json.loads((mut/"summary.json").read_bytes())
    assert summary["head"] == sources["mutation"]["head_sha"] and summary["ledger_sha256"] == sha((mut/"mutants_results.json").read_bytes())
    assert summary["binary_bytes_verified"] is True and type(summary["full_table_strict_exit"]) is int and summary["full_table_strict_exit"] == 0
    supervisor = sha(Path(".github/scripts/mutation_evidence.py").read_bytes().replace(b"\r\n",b"\n"))
    assert len(summary["shards"]) == 7
    for shard in summary["shards"]:
        assert shard["head"] == sources["mutation"]["head_sha"] and str(shard["run_id"]) == RUN and shard["supervisor_sha256"] == supervisor
        assert str(shard["run_attempt"]) == str(sources["mutation"]["run_attempt"])
    def records(label, mode, *extra):
        return json.loads(original(label,"python3","-B",".github/scripts/evidence_records.py",mode,"--root",".",*extra))
    def arch(label, mode, *extra):
        return json.loads(original(label,"python3","-B",".github/scripts/evidence_architecture.py",mode,"--root",".",*extra))
    plan = records("before-plan","plan")
    assert plan["head"] == SOURCE and plan["integrity_ok"] and not plan["blocking_ids"]
    generated = WORK / "original-reimport"
    raw = WORK / "architecture-original-evidence"
    arch_package = WORK / "architecture-repo-evidence"
    primary = arch("isolated-architecture-import","import","--artifact",raw,"--store",generated)
    assert primary["origin"]["sourceHead"] == SOURCE and str(primary["origin"]["runId"]) == str(sources["architecture"]["id"])
    assert str(primary["origin"]["runAttempt"]) == str(sources["architecture"]["run_attempt"])
    assert snapshot(generated) == snapshot(arch_package)
    key = primary["inputKey"]
    existing = Path(".github/evidence/architecture") / key
    if existing.exists():
        # Check the original judge over the union before retaining the old origin.
        for relative, data in snapshot(existing).items():
            member = generated / key / relative
            if member.exists():
                assert member.read_bytes() == data, str(member)
            else:
                member.parent.mkdir(parents=True, exist_ok=True)
                member.write_bytes(data)
        union = arch("architecture-all-origins","check","--store",generated)
        assert union["ok"] and union["inputKey"] == key
        chosen = arch("retained-architecture","check")
        assert chosen["ok"] and chosen["inputKey"] == key
        reused = True
    else:
        chosen = arch("repo-architecture-import","import","--artifact",raw)
        assert chosen["ok"] and chosen["inputKey"] == key
        assert snapshot(existing) == snapshot(arch_package/key)
        reused = False
    checked_arch = arch("architecture-final","check")
    assert checked_arch["ok"] and checked_arch["inputKey"] == key
    adopted = records("mutation-adopt","adopt","--artifact-dir",mut)
    assert adopted["origin_head"]==sources["mutation"]["head_sha"] and adopted["strict_exit"]==0
    assert set(adopted["updated"]) == set(plan["rerun_ids"])
    assert set(adopted["retained"]) == set(plan["current_ids"]) - set(plan["rerun_ids"])
    fresh = records("mutation-final","check")
    assert fresh["strict_exit"] == 0 and fresh["records"] == summary["table_size"]
    records("materialize","materialize")
    original("original-mutate-check","python3","-B","tests/mutate.py","--check")
    git("restore","--source=HEAD","--worktree","--",SEEDS[0])
    git("add","--",".github/evidence")
    assert not git("diff","--name-only") and not git("ls-files","--others","--exclude-standard")
    changed = git("diff","--cached","--name-status","--no-renames").splitlines()
    for line in changed:
        status,path = line.split("\t")
        assert status == "A" or (status == "M" and path.startswith(".github/evidence/mutations/refs/"))
        assert path.startswith((".github/evidence/architecture/",".github/evidence/mutations/"))
    assert bool(changed)
    tree=git("write-tree")
    candidate=git("-c","user.name=Codex","-c","user.email=codex@users.noreply.github.com",
                  "commit-tree",tree,"-p",SOURCE,"-m","Adopt official H1 capacity mutation and architecture evidence")
    after_seeds={p: git("rev-parse", candidate+":"+p) for p in SEEDS}
    assert before_seeds == after_seeds
    assert git("show","-s","--format=%P",candidate)==SOURCE
    ref="refs/heads/h543-official-adoption-result"
    git("update-ref",ref,candidate)
    bundle=REPORT/"result.bundle"
    git("bundle","create",bundle,ref,"^"+SOURCE)
    git("bundle","verify",bundle)
    assert git("bundle","list-heads",bundle)==candidate+" "+ref
    pack = REPORT / "result.pack"
    with pack.open("wb") as stream:
        subprocess.run(["git","pack-objects","--revs","--stdout","--no-reuse-delta"],
                       input=(candidate+"\n^"+SOURCE+"\n").encode(), stdout=stream, check=True)
    isolated = WORK / "pack-readback.git"
    original("empty-pack-init","git","init","--bare",isolated)
    with pack.open("rb") as stream:
        indexed = subprocess.run(["git","-C",isolated,"index-pack","--stdin"],stdin=stream,
                                 stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
    (REPORT/"empty-pack-index.stdout").write_bytes(indexed.stdout)
    (REPORT/"empty-pack-index.stderr").write_bytes(indexed.stderr)
    assert command("git","-C",isolated,"cat-file","-t",candidate).strip()==b"commit"
    assert command("git","-C",isolated,"cat-file","-t",tree).strip()==b"tree"
    save("result.json",{"head":SOURCE, "mutationSource":sources["mutation"]["head_sha"], "architectureSource":sources["architecture"]["head_sha"], "packSha256":sha(pack.read_bytes()), "packBytes":pack.stat().st_size,
                        "packIndex":indexed.stdout.decode().strip(),"run":RUN,"inputKey":key,"architectureReused":reused,"architecture":checked_arch,"architectureImport":primary,
                        "updated":adopted["updated"],"retained":adopted["retained"],"counts":fresh,"preCounts":plan["counts"],
                        "bundleSha256":sha(bundle.read_bytes()),"candidate":candidate,"tree":tree,"seeds":after_seeds,"diff":changed})
    print("來源",SOURCE,"候選",candidate,"tree",tree,"舊架構沿用",reused,"更新",len(adopted["updated"]),"保留",len(adopted["retained"]),"來源檔",len(changed),flush=True)


if __name__ == "__main__":
    import shutil
    expected = json.loads(Path(sys.argv[1]).read_bytes())
    assert expected["architecture"]["head_sha"] == SOURCE
    assert re.fullmatch("[0-9a-f]{40}", expected["mutation"]["head_sha"])
    assert expected["architecture"]["head_branch"] == BRANCH
    assert str(expected["mutation"]["id"]) == RUN
    REPORT.mkdir()
    save("github-inputs.json", expected)
    for artifact in expected["artifacts"]:
        members = snapshot(WORK / artifact["name"])
        observed = {k:sha(v) for k,v in members.items()}
        assert observed == artifact["members"], artifact["name"]
    adopt()
