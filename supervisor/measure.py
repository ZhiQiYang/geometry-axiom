"""Compare a clean checkout with its committed tree before running the original guards."""
from pathlib import Path
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys

root = Path.cwd()
out = Path(os.environ["RUNNER_TEMP"]) / "proof"
out.mkdir()
mode = os.environ["CHECKOUT"]
target = "6543ef7d6458cc362780e0c3a4b83285eed87929"
base = "16f64b652bf9100c8db1d563dbba5b1c7f42a459"
head = "1383e576def68bcab87d021375a9c2827de654ef"
git_tree = "a6c01683525e82b6c12dcafa12f0075829fb5981"
assert not os.environ.get("MUTATE_RESULTS")
sys.path.insert(0, str(root / ".github/scripts"))
import evidence_records as er
import evidence_architecture as ea
import evidence_candidate_monotonic as em

def git(*args):
    return subprocess.check_output(["git", *args])

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def dump(filename, data):
    (out / filename).write_bytes(er._canonical(data))

commands = {}
def run(name, *arguments):
    program = ["python3", "-B", *arguments]
    result = subprocess.run(program, capture_output=True)
    for suffix, raw in [("stdout", result.stdout), ("stderr", result.stderr)]:
        (out / f"{name}.{suffix}").write_bytes(raw)
    commands[name] = {"argv":program, "exit":result.returncode,
                      "stdout_sha256":sha(result.stdout), "stderr_sha256":sha(result.stderr)}
    dump("commands.json", commands)
    print(name, result.returncode, sha(result.stdout), result.stderr[-500:], flush=True)
    assert result.returncode == 0, (name, result.stderr[-1000:])
    return result.stdout

assert git("rev-parse","HEAD").decode().strip() == target
assert git("rev-parse","HEAD^{tree}").decode().strip() == git_tree
assert git("show","-s","--format=%P",target).decode().strip().split() == [base,head]
assert git("status","--porcelain","-uno") == b""
records, excluded = {}, {}
for row in git("ls-tree","-rz","--full-tree","HEAD").split(b"\0"):
    if not row:
        continue
    metadata, path_raw = row.split(b"\t",1)
    m, kind, oid = metadata.decode().split()
    path = path_raw.decode("utf8")
    local = root / path
    if path.startswith("evidence/"):
        assert os.path.lexists(local) == (mode == "full"), path
        excluded[path] = [m,kind,oid]
        continue
    assert kind == "blob" and os.path.lexists(local), path
    if m == "120000":
        data = os.fsencode(os.readlink(local))
    else:
        assert local.is_file() and not local.is_symlink(), path
        data = local.read_bytes()
    records[path] = [m,oid,len(data),sha(data)]
assert not (root/"evidence").exists() if mode == "sparse" else (root/"evidence").is_dir()
assert all(any(p.startswith(prefix) for p in records) for prefix in ("tests/evidence/",".github/evidence/"))
assert excluded and records
dump("retained-paths.json",records)
dump("excluded-tree.json",excluded)
config = subprocess.run(["git","config","--get","core.sparseCheckout"],capture_output=True)
sparse_file = Path(git("rev-parse","--git-path","info/sparse-checkout").decode().strip())
checkout = {"mode":mode,"product_root":str(root),"head":target,"tree":git_tree,"parents":[base,head],
            "retained_paths":len(records),"excluded_tree_paths":len(excluded),"excluded_present":mode=="full",
            "sparse_config":config.stdout.decode().strip(),"sparse_patterns":sparse_file.read_text() if sparse_file.exists() else None}
dump("checkout.json",checkout)
if mode=="sparse":
    assert checkout["sparse_config"] == "true"
    assert checkout["sparse_patterns"].strip().splitlines() == ["/*","!/evidence/"], checkout
else:
    assert checkout["sparse_config"] in ("","false")
for name,rev in [("main",base),("pr-head",head),("merge",target)]:
    tree = em._tree(root,rev)
    assert tree
    dump("candidate-tree-"+name+".json",tree)
    if rev != target:
        result = json.loads(run("monotonic-"+name,".github/scripts/evidence_candidate_monotonic.py","--root",".","--base",rev,"--head",target))
        assert result["base_candidates"] == len(tree) and result["base_is_subset"]
ctx, manifest, inventory, paths = ea._current_context(root)
dump("architecture-context.json",ctx)
dump("architecture-manifest.json",manifest)
dump("architecture-inventory.json",inventory)
dump("architecture-fragments.json",paths)
arch = json.loads(run("architecture",".github/scripts/evidence_architecture.py","check","--root","."))
assert arch["ok"] and arch["inputKey"] == ea.digest(ea.canonical(ctx))
for origin in arch["origins"]:
    bundle = Path(origin["bundle"])
    relative = bundle.relative_to(root)
    for path in sorted(bundle.iterdir()):
        dst=out/"architecture-origins"/relative.name/path.name
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,dst)

plan = json.loads(run("plan",".github/scripts/evidence_records.py","plan","--root","."))
assert plan["strict_exit"] == 0 and plan["integrity_ok"] and len(plan["records"]) == len(set(plan["current_ids"])) == 152
assert set(plan["records"]) == set(plan["current_ids"])
check = json.loads(run("check",".github/scripts/evidence_records.py","check","--root","."))
assert check["records"] == 152 and check["strict_exit"] == 0
view = json.loads(run("materialize",".github/scripts/evidence_records.py","materialize","--root","."))
assert view["path"] == str(root/"tests/mutants_results.json")
ledger_raw = Path(view["path"]).read_bytes()
assert view["bytes"] == len(ledger_raw) and view["sha256"] == sha(ledger_raw)
(out/"materialized-ledger.json").write_bytes(ledger_raw)
run("fixed-strict","tests/mutate.py","--check")
ledger = er._json(ledger_raw)
strict = er.strict_records(root,ledger)
assert strict["exit_code"] == 0 and set(strict["table"]) == set(ledger) == set(plan["records"])
dump("original-strict-table.json",strict)
fingerprints = {}
store = root / ".github/evidence/mutations"
seed_pin, seed = er._seed(root,store)
seed_raw = git("show","HEAD:"+er.SEED_PATH)
(out/"frozen-seed-ledger.json").write_bytes(seed_raw)
dump("frozen-seed-pin.json",seed_pin)
for ident,record in ledger.items():
    selected = plan["records"][ident]["selected"]
    assert selected, (ident,selected)
    sealed = record["record_sha256"]
    hashes = {"canonical_record_sha256":sha(er._canonical(record)), "record_sha256":sealed,
              "source_sha256":record.get("source_sha256"), "closure_sha256":record.get("closure_sha256"),
              "oracle_sha256":record.get("oracle_sha256"), "mutant_sha256":record.get("mutant_sha256"),"selected":selected}
    if selected.get("kind") == "frozen-seed":
        assert seed[ident] == record and sha(seed_raw) == seed_pin["sha256"]
        hashes["seed_origin"] = seed_pin
        fingerprints[ident] = hashes
        continue
    ref_name = selected["candidate_sha256"]+".json"
    candidate = store/"candidates"/ident/selected["input_key"]/ref_name
    if not candidate.exists():
        candidate=store/"refs"/(ident+".json")
    raw=candidate.read_bytes()
    assert sha(raw)==selected["candidate_sha256"]
    for group,key,ext in [("objects","object_sha256",".json"),("origins","origin_summary_sha256",".json"),("ledgers","origin_ledger_sha256",".json.gz")]:
        path=store/group/(selected[key]+ext)
        dst=out/"mutation-origins"/group/path.name
        if not dst.exists():
            data=path.read_bytes()
            assert sha(gzip.decompress(data) if group=="ledgers" else data)==selected[key]
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(data)
        if group=="objects":
            assert er._json(dst.read_bytes())["record"]==record
    dst=out/"mutation-origins"/"selected-refs"/(ident+".json")
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes(raw)
    fingerprints[ident]=hashes
dump("selected-records.json",fingerprints)
print("complete",mode, len(records), len(excluded),len(ledger),view["sha256"],arch["inputKey"],flush=True)

