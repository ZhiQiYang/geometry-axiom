"""Execute the R18 original oracles, signed failure names and the registered withdrawal."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import subprocess
import sys

runner=Path(__file__).resolve().parent
source=Path.cwd()
out=Path(os.environ['OUT'])
out.mkdir(parents=True,exist_ok=True)
phase=os.environ['PHASE']
sha=os.environ['TESTED_SHA']
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==sha
manifest=json.loads((runner/'manifest.json').read_bytes())
assert manifest['artifacts'][phase=='p']['role']==('product' if phase=='p' else 'test')
def execute(argv,name):
    proc=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
    (out/(name+'.log')).write_bytes(proc.stdout)
    return proc.returncode,proc.stdout.decode('utf8','replace')
code,_=execute(['python3','-B','tests/binaries.py','build','bridge'],'fresh-bridge-build')
assert code==0
code,raw=execute(['python3','-B','tests/binaries.py','status','bridge'],'fresh-bridge-status')
assert code==0
observations=[]
def run(check,stage):
    spec=check['command']; exp=check['expected']
    failures={f['test']:f['marker'] for f in exp.get('failures',[])}
    total=exp['total']
    if spec['profile']=='node-test':
        target=spec['target']
        assert target=='tests/test_b188_stagger_refusal.js'
        code,log=execute(['node','--test','--test-reporter=tap',target],stage+'-node')
        assert re.search(rf'^# tests {total}\s*$',log,re.M)
        assert re.search(r'^# skipped 0\s*$',log,re.M) and re.search(r'^# cancelled 0\s*$',log,re.M)
        red=re.findall(r'^not ok \d+ - ([^\r\n]+)\r?\n(.*?)(?=^# Subtest:|^1\.\.\d+|\Z)',log,re.M|re.S)
        assert all('ERR_ASSERTION' in detail for _,detail in red)
    else:
        assert spec=={'profile':'python-unittest','target':'tests/test_b188_stagger_native.py'}
        code,log=execute(['python3','-B','-m','unittest','discover','-s','tests','-p','test_b188_stagger_native.py','-v'],stage+'-native')
        assert re.search(rf'^Ran {total} tests? in ',log,re.M) and not re.search(r'^ERROR:|skipped[= ]',log,re.M|re.I)
        red=re.findall(r'^FAIL: [^\n]+ \(([^)]+)\)\r?\n(.*?)(?=^=+\s*$|^Ran |\Z)',log,re.M|re.S)
        assert all('AssertionError:' in detail for _,detail in red)
    assert code==int(bool(failures)) and {name for name,_ in red}==set(failures),(stage,spec,code,[name for name,_ in red])
    for name,detail in red:
        assert failures[name] in detail,(stage,name)
    observations.append(dict(stage=stage,suite=spec['target'],exit=code,total=total,failures=failures))
def group(stage,checks):
    for check in checks:run(check,stage)
r=manifest['withdrawals'][0]
for file in manifest['artifacts'][0]['files']:
    data=Path(file['path']).read_bytes();assert file['after']['sha256']==sha256(data).hexdigest()
files=manifest['artifacts'][1]['files']
assert len(files)==1 and files[0]['path']==r['path']
presenter=Path(r['path'])
original=presenter.read_bytes()
assert sha256(original).hexdigest()==files[0]['after' if phase=='p' else 'before']['sha256']
group(phase,manifest['steps'][phase=='p']['checks'])
if phase=='p':
    assert sha256(original).hexdigest()==r['source_sha256']
    old=r['before'].encode(); new=r['after'].encode()
    assert original.count(old)==1
    group('withdraw-before',manifest['steps'][1]['checks'])
    try:
        withdrawn=original.replace(old,new)
        assert sha256(withdrawn).hexdigest()==files[0]['before']['sha256']
        presenter.write_bytes(withdrawn)
        group('withdraw',r['checks'])
    finally:
        presenter.write_bytes(original)
    group('restore',manifest['steps'][1]['checks'])
assert subprocess.check_output(['git','diff','--name-only','HEAD'])==b''
(out/'result.json').write_text(json.dumps(dict(tested=sha,phase=phase,rows=observations),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps(observations,ensure_ascii=False))
