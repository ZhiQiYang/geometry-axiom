#!/usr/bin/env python3
"""L4 fixture withdrawals; no product mutation or CI receipt is produced."""
import argparse, difflib, hashlib, json, re, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
F="tests/test_geo261_mutation_migration.py"
S="tests/test_l4_mutation_history.py"
C="MutationHistoryL4.test_new_core_and_pf6_mutants_need_no_history_list_edit"
M="L4_MUTATION_ADDITIONS_NO_HISTORY_EDITS"
MUTATIONS=[
("L4_MUTATION_PF6_SCOPE",F,'if m["id"] in pf6]','if m["id"].startswith("PF6_")]',C,M),
("L4_MUTATION_OWNER_SCOPE",F,'for m in historical if m["id"] not in identity','for m in mutate.MUTANTS if m["id"] not in identity',C,M),
("L4_MUTATION_UNION_SCOPE",F,'{m["id"]: mutate.mutant_file(m) for m in historical},','{m["id"]: mutate.mutant_file(m) for m in mutate.MUTANTS},',C,M),
("L4_MUTATION_BRIDGE_SCOPE",F,'for m in historical if m.get("binary") == "bridge"','for m in mutate.MUTANTS if m.get("binary") == "bridge"',C,M),
("L4_MUTATION_SEED_PIN","tests/historical_mutation_registry.py",
 'if len(raw) != SEED_BYTES or hashlib.sha256(raw).hexdigest() != SEED_SHA256:','if False:',
 "MutationHistoryL4.test_frozen_seed_bytes_and_missing_git_are_fail_closed","L4_MUTATION_SEED_TAMPER_REJECTED"),
]
def run(out,label,case):
    cmd=[sys.executable,"-B",S,case]
    p=subprocess.run(cmd,cwd=ROOT,capture_output=True)
    for suffix,data in (("stdout",p.stdout),("stderr",p.stderr)):
        (out/(label+"."+suffix+".log")).write_bytes(data)
    text=(p.stdout+p.stderr).decode("utf-8","replace")
    return dict(command=cmd,exit=p.returncode,
                tests=[int(n) for n in re.findall(r"^Ran (\d+) tests? in ",text,re.M)],
                skipped=bool(re.search(r"skipped=\d+",text)),
                failures=re.findall(r"^FAIL: (\w+) ",text,re.M),
                errors=re.findall(r"^ERROR: (.+)$",text,re.M),
                stdout=label+".stdout.log",stderr=label+".stderr.log",
                stdout_sha256=hashlib.sha256(p.stdout).hexdigest(),
                stderr_sha256=hashlib.sha256(p.stderr).hexdigest()),text
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--only",choices=[r[0] for r in MUTATIONS])
    a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    report=dict(schema="geometry-l4-mutation-fixture-withdrawals/1",formal_acceptance=False,rows=[])
    try:
        for identity,relative,anchor,replacement,case,marker in MUTATIONS:
            if a.only and a.only!=identity:continue
            path=ROOT/relative;original=path.read_bytes();source=original.decode("utf-8")
            assert source.count(anchor)==1,identity+": exact anchor"
            changed=source.replace(anchor,replacement,1)
            patch="".join(difflib.unified_diff(source.splitlines(True),changed.splitlines(True),fromfile="a/"+relative,tofile="b/"+relative))
            (out/(identity+".patch")).write_text(patch,encoding="utf-8")
            row=dict(id=identity,path=relative,case=case,marker=marker,runs=[])
            try:
                before,_=run(out,identity+"-before",case);row["runs"].append(before)
                assert before["exit"]==0 and before["tests"]==[1] and not before["errors"] and not before["skipped"],identity+": baseline not green"
                path.write_bytes(changed.encode("utf-8"))
                bad,text=run(out,identity+"-withdrawn",case);row["runs"].append(bad)
                assert bad["exit"]==1 and bad["tests"]==[1] and not bad["errors"] and not bad["skipped"],identity+": wrong exit or setup error"
                assert bad["failures"]==[case.split(".")[-1]],identity+": wrong failing test"
                assert marker in text and "AssertionError" in text,identity+": named assertion missing"
                assert not re.search(r"ImportError|ModuleNotFoundError|SyntaxError|FileNotFoundError",text),identity+": setup red"
            finally:path.write_bytes(original)
            restored,_=run(out,identity+"-restored",case);row["runs"].append(restored)
            assert restored["exit"]==0 and restored["tests"]==[1] and not restored["errors"] and not restored["skipped"],identity+": restore not green"
            assert path.read_bytes()==original,identity+": restore bytes differ"
            row["exits"]=[r["exit"] for r in row["runs"]];report["rows"].append(row)
        report["passed"]=True
    except Exception as e:
        report.update(passed=False,error=str(e));raise
    finally:(out/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
