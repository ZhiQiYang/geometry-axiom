"""Generate an exact, read-only workflow matrix for the saved ceiling witness."""
import argparse
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent
branch = "codex/line4-space11-seam-proof-20261203"
repo = "ZhiQiYang/geometry-axiom"

def git(*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()

parser = argparse.ArgumentParser()
parser.add_argument("--main", action="store_true")
parser.add_argument("cases", nargs="*")
args = parser.parse_args()
if args.main:
    assert not args.cases
    sha = subprocess.check_output(["gh","api","repos/"+repo+"/git/ref/heads/main","--jq",".object.sha"],text=True).strip()
    commit = subprocess.check_output(["gh","pr","view","560","-R",repo,"--json","mergeCommit","--jq",".mergeCommit.oid // empty"],text=True).strip()
    assert commit, "PR #560 has no merge receipt"
    cases = [f"{width},space11-seam,after,{sha}" for width in (1400,390)]
else:
    cases = args.cases
assert cases and len(set(cases))==len(cases)
rows=[]
for case in cases:
    width,group,mode,sha = case.split(",")
    assert width in ("1400","390") and group in ("space11-seam","space11-s4","form-main") and mode in ("before","after")
    assert re.fullmatch("[0-9a-f]{40}",sha),sha
    rows.append(f"          - {{width: {width}, target: {{group: {group}, mode: {mode}, sha: {sha}}}}}")
assert git("branch","--show-current")==branch
wf = root/".github/workflows/witness.yml"
source=wf.read_text(encoding="utf-8")
start=source.index("      matrix:")
end=source.index("    steps:",start)
source = source[:start]+"      matrix:\n        include:\n"+"\n".join(rows)+"\n"+source[end:]
wf.write_bytes(source.encode())
git("add","--",".github/workflows/witness.yml","dispatch-space11.py","space11-s4.sh","space11-s4-adapter.py","space11-seam-browser.cjs")
git("diff","--cached","--check")
git("commit","-m","Walk the saved ceiling with verified user actions")
git("push","origin","HEAD:refs/heads/"+branch)
print(git("rev-parse","HEAD"),"\n"+"\n".join(cases))
