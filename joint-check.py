"""Exercise the original gates against one immutable candidate and capture their raw streams."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

root = Path.cwd()
out = Path(os.environ['RUNNER_TEMP']) / '562-joint'
out.mkdir()
cfg = json.loads(Path(__file__).with_name('candidate.json').read_bytes())
head = subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()
assert head == cfg['head']
assert not subprocess.check_output(['git','status','--porcelain'])
failed = []
results = {}

def step(name, args, validate):
    proc = subprocess.run(args, capture_output=True)
    for ext,data in [('stdout',proc.stdout),('stderr',proc.stderr),('exit',str(proc.returncode).encode())]:
        (out/(name+'.'+ext)).write_bytes(data)
    try:
        valid = validate(proc)
        if not valid:
            raise ValueError('unexpected result')
        results[name] = {'rawExit':proc.returncode, 'matched':True}
    except Exception as error:
        failed.append(name)
        results[name] = {'rawExit':proc.returncode, 'matched':False, 'reason':str(error)}
    print(name, results[name], flush=True)

py = [sys.executable,'-B']
evidence = '.github/scripts/'
success = lambda p: p.returncode == 0
for label,base in [('base',cfg['base']),('just-receipts',cfg['start'])]:
    step('monotonic-'+label,py+[evidence+'evidence_candidate_monotonic.py','--root','.','--base',base,'--head',head],success)
def arch(p):
    data = json.loads(p.stdout)
    return p.returncode == 0 and data['inputKey'] == '0a951ab1acf54d8279f0829eb6b823a49a912cbe1367d0b27b41b44116bcefb2' and any(o['runId']=='47284275355' and o['sourceHead']=='0a01fc5ff019729a2e6ea70a3f33c86f34740e87' for o in data['origins'])
step('architecture',py+[evidence+'evidence_architecture.py','check','--root','.'],arch)
expected_counts = {'blocked':0, 'crashed':1, 'equivalent':5, 'invalid':0, 'killed':143, 'retired':3, 'stale':0, 'survived':0, 'unrun':0}
def mut(p):
    data = json.loads(p.stdout)
    return p.returncode == 0 and data['strict_exit'] == 0 and data['counts'] == expected_counts and data['records'] == 152
step('mutation-store',py+[evidence+'evidence_records.py','check','--root','.'],mut)
step('mutation-materialize',py+[evidence+'evidence_records.py','materialize','--root','.'],success)
step('mutation-default-strict',py+['tests/mutate.py','--check'],success)

for name,amount in [('test_pf5_space_face',18),('test_pf5_space_face_intake',1),('test_panel_fill_builder_ui',18)]:
    def tap(p, n=amount):
        return p.returncode == 0 and all(re.search(rb'^# '+key+rb' '+str(value).encode()+rb'\s*$',p.stdout,re.M) for key,value in [(b'tests',n),(b'pass',n),(b'fail',0),(b'skipped',0)])
    step(name,['node','--test','--test-reporter=tap','tests/'+name+'.js'],tap)

python_report=out/'python-pf5.json'
def py_count(proc):
    data=json.loads(python_report.read_bytes())
    return proc.returncode == 0 and data['total']==data['run']==data['passed']==4 and not data['failed'] and not data['skipped']
step('test_pf5_mutation_evidence',py+['tests/_unittest_runner.py','--json-out',str(python_report),'tests/test_pf5_mutation_evidence.py'],py_count)

sys.path.insert(0,str(root/'tests'))
import native_registry
bindings = {}
for key, count in [('node__pf5_space_face',18),('node__pf5_space_face_intake',1),('py__test_pf5_mutation_evidence',4),('node__panel_fill_builder_ui',18)]:
    decl=json.loads((root/'tests/suites.d'/(key+'.json')).read_bytes())
    cost=json.loads((root/'tests/native-costs.d'/(key+'.json')).read_bytes())
    raw=(root/'tests/registry-evidence/native'/(cost['source_sha256']+'.json')).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==cost['source_sha256'] and decl['expected']['count']==count
    upper=native_registry._new_receipt(json.loads(raw),cost,decl['expected'],root=root,record=decl)
    assert upper==cost['planning_upper_ms']
    bindings[key]={'count':count,'planningUpperMs':upper,'receiptSHA256':cost['source_sha256']}

step('inherited-registry',py+['tests/registry_migrate.py','check','--self-test','--report',str(out/'registry-contract.json')],lambda p: p.returncode!=0 and b'R386_NATIVE_EXACT_EXPECTED: node:h4_pf4b_bridge' in p.stdout+p.stderr)
(out/'result.json').write_text(json.dumps({'head':head, 'base':cfg['base'], 'stage':cfg['start'], 'bindings':bindings, 'steps':results},indent=2)+'\n')
assert not failed, failed
