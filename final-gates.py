from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys

root=Path.cwd();out=Path(os.environ['RUNNER_TEMP'])/'562-final';out.mkdir()
cfg=json.loads(Path(__file__).with_name('final-config.json').read_bytes())
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==cfg['head']
def run(name,cmd,expected=0):
    p=subprocess.run(cmd,capture_output=True)
    for ext,data in [('stdout',p.stdout),('stderr',p.stderr),('exit',str(p.returncode).encode())]:(out/(name+'.'+ext)).write_bytes(data)
    assert p.returncode==expected,(name,p.stdout[-350:],p.stderr[-480:]);print(name,p.returncode,flush=True);return p
py=[sys.executable,'-B']
for name,parent in [('pre-change',cfg['start']),('integration-base',cfg['base'])]:
    run('monotonic-'+name,py+['.github/scripts/evidence_candidate_monotonic.py','--root','.','--base',parent,'--head',cfg['head']])
arch=json.loads(run('architecture',py+['.github/scripts/evidence_architecture.py','check','--root','.']).stdout)
assert arch['inputKey']==cfg['key'] and any(x['sourceHead']==cfg['fixed'] and x['runId']=='47472821287' for x in arch['origins'])
mu=json.loads(run('mutation',py+['.github/scripts/evidence_records.py','check','--root','.']).stdout);assert mu['strict_exit']==0 and mu['records']==152 and mu['counts']['stale']==0
run('materialize',py+['.github/scripts/evidence_records.py','materialize','--root','.']);run('mutate-check',py+['tests/mutate.py','--check'])
for suite,count in [('pf5_space_face',21),('pf5_space_face_intake',1),('panel_fill_builder_ui',18)]:
    p=run(suite,['node','--test','--test-reporter=tap','tests/test_'+suite+'.js']);assert all(re.search(rf'^# {key} {value}\s*$'.encode(),p.stdout,re.M) for key,value in [('pass',count),('tests',count),('fail',0),('skipped',0)])
sys.path.insert(0,str(root/'tests'));import native_registry as native
costs={}
for key,count in [('node__pf5_space_face',21),('node__pf5_space_face_intake',1),('node__panel_fill_builder_ui',18),('py__test_pf5_mutation_evidence',4)]:
    decl=json.loads((root/'tests/suites.d'/(key+'.json')).read_bytes());cost=json.loads((root/'tests/native-costs.d'/(key+'.json')).read_bytes())
    raw=(root/'tests/registry-evidence/native'/(cost['source_sha256']+'.json')).read_bytes();assert hashlib.sha256(raw).hexdigest()==cost['source_sha256'] and decl['expected']['count']==count
    assert native._new_receipt(json.loads(raw),cost,decl['expected'],root=root,record=decl)==cost['planning_upper_ms']
    costs[key]=cost['source_sha256']
gate=run('pending-native',py+['tests/native_registry.py','--root','.','--verify-ci'],1)
assert b'R386_NATIVE_EXACT_EXPECTED: node:h4_pf4b_bridge' in gate.stderr
(out/'result.json').write_text(json.dumps({'head':cfg['head'],'arch':arch['inputKey'],'mutation':mu,'costs':costs,'nativePending':'R386_NATIVE_EXACT_EXPECTED: node:h4_pf4b_bridge'},indent=2)+'\n')
