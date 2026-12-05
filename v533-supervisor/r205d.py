"""Exercise the registered suite and independently withdraw each constituent official receipt."""
from pathlib import Path
import hashlib, json, os, subprocess, sys
root=Path.cwd()
sys.path.insert(0,str(root/'tests'))
import native_registry as n
out=Path(os.environ['RUNNER_TEMP'])/'gate'
name='node:derived_host_presentation'
main=os.environ['BASE_MAIN']
target=os.environ['TARGET']
def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()
assert git('rev-parse','HEAD')==target
old=set(git('ls-tree','-r','--name-only',main,'--','tests/suites.d').splitlines())
records=n.load_registry(root)
paths={f"tests/suites.d/{n.key(v['name'])}.json":v['name'] for v in records}
extra=sorted(paths[p] for p in paths.keys()-old)
assert not old-paths.keys() and (len(old),len(paths),len(extra))==(358,374,16),(len(old),len(paths),extra)
row=root/'tests/native-costs.d/node__derived_host_presentation.json'
digest=json.loads(row.read_bytes())['source_sha256']
source=root/'tests/registry-evidence/native'/(digest+'.json')
assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
record,=[r for r in records if r['name']==name]
original=n._receipt_original(json.loads(source.read_bytes()))
assert original['suite_binding']==n.measurement_binding(root,record)
assert record['expected']['count']==original['rows'][0]['passed']==31
def green():
    p=n.timing_profile(root)
    return p['added'][name]
baseline=green()
cases=[]
for file,expected in [(row,"R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]"),(source,'R386_NATIVE_COST_RECEIPT_REQUIRED: '+digest)]:
    b=file.read_bytes()
    temp=out/('suspended-'+file.name)
    assert not temp.exists()
    file.rename(temp)
    try:
        try: green()
        except ValueError as err: reason=str(err)
        else: raise AssertionError('original timing_profile accepted the withdrawal')
        assert reason==expected,(str(file),reason,expected)
    finally: temp.rename(file)
    assert file.read_bytes()==b and green()==baseline
    cases.append(dict(path=str(file.relative_to(root)),sha256=hashlib.sha256(b).hexdigest(),refusal=reason,restored=True))
res=subprocess.run([sys.executable,'-B','tests/run_all.py','--build','--only',name,'--report',str(out/'r205d-run-all.json')],capture_output=True)
(out/'r205d-run-all.stdout').write_bytes(res.stdout)
(out/'r205d-run-all.stderr').write_bytes(res.stderr)
assert res.returncode==0,(res.returncode,res.stdout[-2000:],res.stderr[-1000:])
actual,=json.loads((out/'r205d-run-all.json').read_bytes())['rows']
assert actual['name']==name and actual['ran'] and not actual['failed'] and actual['total']==actual['passed']==31
assert not git('diff','--name-only','HEAD')
print(json.dumps(dict(head=target,base=main,base_count=len(old),current_count=len(paths),added=extra,receipt=digest,cases=cases,official=actual),ensure_ascii=False))
