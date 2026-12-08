import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path('/tmp/r15-second-template-s2-20261209')
OUT=Path('/tmp/r15-research/regression-final')
OUT.mkdir(parents=True,exist_ok=True)
base=json.loads(Path('/tmp/r15-research/regression/selection.json').read_text())
selected={row['name']:row for row in base['suites']}
rows=[json.loads(p.read_text()) for p in (ROOT/'tests/suites.d').glob('*.json')]
current={r['name']:r for r in rows if r['name'] in selected}
assert len(current)==30
for name,row in current.items():
    for field in ('expected','execution','files'):
        assert row[field]==selected[name][field],(name,field)
(OUT/'selection.json').write_text(json.dumps({'mode':'local non-acceptance --measure-suite runs',
    'names':sorted(current),'count':30,'expected_tests':344,
    'unchanged_existing_registry_fields':['expected','execution','files']},indent=2)+'\n')
sys.path.insert(0,str(ROOT/'tests'))
import binaries
def snapshot(label):
    result={'git_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'binaries':{}}
    for binary in binaries.REGISTRY:
        if binary.name in ('bridge','model-base'):
            fp,files,command=binaries.compute_fingerprint(binary)
            item={'fingerprint':fp,'files':files,'command':command}
            if binary.path.exists():
                item['binary_sha256']=hashlib.sha256(binary.path.read_bytes()).hexdigest()
            if binary.sidecar.exists():
                item['sidecar']=json.loads(binary.sidecar.read_text())
            result['binaries'][binary.name]=item
    (OUT/(label+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    return result

def run(label,command):
    start=time.monotonic()
    (OUT/(label+'.command.json')).write_text(json.dumps({'cwd':str(ROOT),'command':command},indent=2)+'\n')
    with (OUT/(label+'.stdout.log')).open('wb') as stdout,(OUT/(label+'.stderr.log')).open('wb') as stderr:
        p=subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr)
    result={'returncode':p.returncode,'seconds':time.monotonic()-start}
    for stream in ('stdout','stderr'):
        raw=(OUT/(label+'.'+stream+'.log')).read_bytes()
        result[stream]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    (OUT/(label+'.result.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(label,json.dumps(result),flush=True)
    return p.returncode

before=snapshot('source-before')
run('formal-registry-block',[sys.executable,'-B','tests/run_all.py','--list','--only','py:test_geo261_wood_'])
names=['py:test_geo261_default_native']+[n for n in sorted(current) if n!='py:test_geo261_default_native']
summaries=[]
children=OUT/'children';children.mkdir(exist_ok=True)
for index,name in enumerate(names,1):
    label=f'{index:02d}-'+name.replace(':','__')
    report=OUT/(label+'.report.json')
    code=run(label,[sys.executable,'-B','tests/run_all.py','--build','--measure-suite',name,'--report',str(report)])
    summaries.append({'name':name,'returncode':code,'report':report.name,
                      'data':json.loads(report.read_text()) if report.exists() else None})
    for suffix in ('.log','.json'):
        p=Path('/tmp/geometry-tests/run_all-logs')/(name.replace(':','_')+suffix)
        if p.exists():shutil.copy2(p,children/p.name)
    (OUT/'progress.json').write_text(json.dumps(summaries,indent=2)+'\n')
after=snapshot('source-after')
source_stable=all(before['binaries'][n]['fingerprint']==after['binaries'][n]['fingerprint']
                  for n in before['binaries'])
suite_rows=[r for s in summaries if s['data'] is not None for r in s['data']['rows']]
totals={k:sum(r[k] for r in suite_rows) for k in ('total','passed','failed','skipped')}
summary={'mode':'local non-acceptance --measure-suite; not formal CI',
         'suite_count':len(summaries),'totals':totals,'source_stable':source_stable,
         'returncodes':[s['returncode'] for s in summaries],
         'env_problems':[r['name'] for r in suite_rows if r['env_problem']],
         'crashed':[r['name'] for r in suite_rows if r['crashed']],
         'all_reports_non_acceptance':all(s['data'] and s['data']['acceptance'] is False for s in summaries)}
(OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary),flush=True)
sys.exit(0 if source_stable and len(suite_rows)==30 and totals=={'total':344,'passed':344,'failed':0,'skipped':0}
         and all(s['returncode']==0 for s in summaries) else 1)
