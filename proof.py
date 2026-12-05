"""Recreate the three reviewed handler changes one at a time on the hosted checkout."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

stage, product_sha = sys.argv[1:]
product = Path("product")
out = Path("out")
out.mkdir()
app = product/"geometry-web/app.js"
suite = product/"tests/test_source_schedule_app.js"
original = app.read_bytes()
test = suite.read_bytes()
def oid(data): return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
def git(*args): return subprocess.check_output(["git","-C",str(product),*args]).decode().strip()
assert git("rev-parse","HEAD")==product_sha
assert git("rev-parse","HEAD:geometry-web/app.js")==oid(original)=="be472ee44686c22140b163464a0fe644183e7f35"
assert git("rev-parse","HEAD:tests/test_source_schedule_app.js")==oid(test)
derived='emptyGroup("角材", `面 ${e.bid} 的鋪排承載面上有 ${derivedCount} 支角材 · 前往角材`, "timber");'
empty='emptyGroup("角材", "此承載面沒有直屬角材 · 設定並放置", "timber");'
event='if (tab === "grid") GridEditor.open(); else fiShowTab(tab); if (innerWidth <= 680) openPanel("right", $("workspaceToggleRight"));'
mutants={"M5":(empty,empty.replace('"timber"','"guide"'),"H3_G2_EMPTY_PLACEMENT_OPENS_TIMBER_TAB"),
         "M6":(derived,derived.replace('"timber"','"grid"'),"H3_G2_DERIVED_ACTION_OPENS_TIMBER_TAB"),
         "M7":(event,event.replace("if (innerWidth <= 680)","if (false)"),"H3_G2_NARROW_TIMBER_ACTION_OPENS_RIGHT_PANEL")}
rows=[]
def execute(name,source,marker,reference=False):
    app.write_bytes(source)
    run=subprocess.run(["node","--test","--test-reporter=tap","tests/test_source_schedule_app.js"],cwd=product,capture_output=True)
    (out/(name+".tap")).write_bytes(run.stdout)
    (out/(name+".stderr")).write_bytes(run.stderr)
    tap=run.stdout.decode()
    counts={k:int(v) for k,v in re.findall(r"^# (tests|pass|fail|cancelled|skipped|todo) (\d+)$",tap,re.M)}
    assert counts=={"tests":16,"pass":15 if marker else 16,"fail":1 if marker else 0,"cancelled":0,"skipped":0,"todo":0},(name,counts,tap[-1200:])
    assert run.returncode==(1 if marker else 0)
    if marker:
        assert marker in tap and ("ReferenceError" in tap)==reference,(name,marker,tap)
        if not reference:
            assert "ERR_ASSERTION" in tap and re.search(r"^\s+error: (?:\|-?\n\s+|['\"]?)"+re.escape(marker),tap,re.M)
    rows.append({"name":name,"exit":run.returncode,"counts":counts,"marker":marker,"product_blob":oid(app.read_bytes()),"test_blob":oid(suite.read_bytes()),"stdout_sha256":hashlib.sha256(run.stdout).hexdigest()})
    print(name,run.returncode,counts["pass"],marker,flush=True)
try:
    execute("baseline",original,None)
    for label,(old,new,named) in mutants.items():
        assert original.count(old.encode())==1
        marker=named if stage=="after" else "GridEditor is not defined" if label=="M6" else None
        modified=original.replace(old.encode(),new.encode())
        execute(label,modified,marker,stage=="before" and label=="M6")
        execute(label+"-restored",original,None)
        assert app.read_bytes()==original and suite.read_bytes()==test
finally:
    app.write_bytes(original)
    assert app.read_bytes()==original and suite.read_bytes()==test
    (out/"report.json").write_text(json.dumps({"stage":stage,"target":product_sha,"product_blob":oid(original),"test_blob":oid(test),"cases":rows},indent=2)+"\n")
