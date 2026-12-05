"""Check every member and complete command streams from two independent runners."""
from pathlib import Path
import hashlib
import json

def sha(data):
    return hashlib.sha256(data).hexdigest()

root=Path.cwd()
proof=root/"reports"
out=root/"comparison"
out.mkdir()
a,b=[proof/x for x in ("full","sparse")]
def paths(base):
    return {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
assert paths(a)==paths(b)
checkout=[json.loads((p/"checkout.json").read_bytes()) for p in (a,b)]
assert checkout[0]["mode"]=="full" and checkout[1]["mode"]=="sparse"
indexes={}
diff=[]
for name in sorted(paths(a)-{"checkout.json","commands.json"}):
    raw=[(p/name).read_bytes() for p in (a,b)]
    if name in {"architecture.stdout","materialize.stdout","fixed-strict.stdout"}:
        normalized=[value.replace(row["product_root"].encode()+b"/",b"<PRODUCT>/") for value,row in zip(raw,checkout)]
    else:
        normalized=raw
    indexes[name]={"full_sha256":sha(raw[0]),"sparse_sha256":sha(raw[1]),"bytes":[len(value) for value in raw],
                   "equal_bytes":raw[0]==raw[1],"equal_normalized":normalized[0]==normalized[1]}
    if normalized[0]!=normalized[1]:
        diff.append(name)
commands=[json.loads((p/"commands.json").read_bytes()) for p in (a,b)]
assert commands[0].keys()==commands[1].keys()
for name in sorted(commands[0]):
    x,y=[c[name] for c in commands]
    assert (x["argv"],x["exit"])==(y["argv"],y["exit"]) and x["exit"]==0, name
    for row,p in zip((x,y),(a,b)):
        for ext in ["stdout","stderr"]:
            assert row[ext+"_sha256"]==sha((p/(name+"."+ext)).read_bytes())
assert "materialized-ledger.json" in indexes and "original-strict-table.json" in indexes
def read(name):
    return json.loads((a/name).read_bytes())
retained=read("retained-paths.json")
arch=read("architecture.stdout")
mat=read("materialize.stdout")
plan=read("plan.stdout")
selected=read("selected-records.json")
report={"checkouts":checkout,"checks":commands,"original_artifact_files_per_side":len(paths(a)),
        "compared_payload_files":len(indexes),"all_raw_payloads_equal":all(i["equal_bytes"] for i in indexes.values()),
        "differences_after_path_normalization":diff,"retained_files":len(retained),"retained_total_bytes":sum(r[2] for r in retained.values()),
        "tests_evidence_files":sum(p.startswith("tests/evidence/") for p in retained),
        "formal_evidence_files":sum(p.startswith(".github/evidence/") for p in retained),
        "excluded_tree_files":len(read("excluded-tree.json")),"mutation_ids":len(selected),
        "materialized":mat,"original_check":read("check.stdout"),"counts":plan["counts"],
        "frozen_seed_records":sum("seed_origin" in r for r in selected.values()),
        "selected_origin_summaries":len({r["selected"]["origin_summary_sha256"] for r in selected.values() if "seed_origin" not in r}),
        "selected_origin_ledgers":len({r["selected"]["origin_ledger_sha256"] for r in selected.values() if "seed_origin" not in r}),
        "architecture":arch,"candidate_subsets":{k:read("monotonic-"+k+".stdout") for k in ("main","pr-head")}}
(out/"comparison-index.json").write_text(json.dumps(indexes,indent=2,sort_keys=True)+"\n")
(out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps({k:v for k,v in report.items() if k not in ["checks","checkouts"]},indent=2))
assert not diff,diff

