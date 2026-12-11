import re, subprocess, sys, pathlib, hashlib
from pathlib import Path
p=Path("geometry-web/framing_template_batch_bridge.inc")
t=Path("tests/test_geo314_commit_paths.py")
assert subprocess.check_output(["git","hash-object",str(t)]).strip()==b'9b6760ca50d07ebfe68271b7c8b8cae4f8216ce4'
def run(label,expected):
    r=subprocess.run([sys.executable,"-B",str(t),"-v"],capture_output=True,text=True)
    log=r.stdout+r.stderr
    Path('../results',label+'.txt').write_text(log)
    failures=re.findall('^FAIL: (test_\\w+)',log,re.M)
    print(label,r.returncode,failures,flush=True)
    if 'Ran 12 tests' not in log or 'ERROR:' in log or 'skipped=' in log or (r.returncode==0)!= (expected==0) or len(failures)!=expected:
        print(log[-2200:])
        raise RuntimeError(label)
    return failures
before=run("before",3)
assert all("publication_routes" in x or "revalidation_and_staged" in x or "submission_baselines" in x or "r03_from_fill" in x for x in before)
subprocess.run(["git","apply","--recount","../audit/geo314.diff"],check=True)
run("fixed",0)
blob=p.read_bytes()
for label,old,new in [('discard',b'g_subgrid_before=b->before;',b'g_subgrid_before=NULL;'),('leak',b'g_subgrid_before=previous;',b'')]:
    assert blob.count(old)==1
    try:
        p.write_bytes(blob.replace(old,new))
        killed=run(label,1)
        assert killed==['test_submission_baselines_and_replay_restoration_are_exact'] or killed==['test_r03_from_fill_restores_reviewed_staged_baseline']
    finally:
        p.write_bytes(blob)
run('restored',0)
print('test file',hashlib.sha256(t.read_bytes()).hexdigest())
