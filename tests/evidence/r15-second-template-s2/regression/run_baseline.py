import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/tmp/r15-baseline-regression')
OUT = Path('/tmp/r15-research/regression')
OUT.mkdir(parents=True, exist_ok=True)
FILTERS = [
    'py:test_geo261_wood_', 'node:woodworking_frontend',
    'py:test_rectangular_', 'py:test_geo261_domain_product',
    'py:test_geo261_default_native', 'py:test_geo261_panel_native',
    'py:test_domain_decoupling_compatibility',
    'py:test_geo261_contact_sources', 'py:test_geo261_assembly_sources',
    'py:test_geo261_finish_sources',
]
rows = [json.loads(p.read_text()) for p in (ROOT/'tests/suites.d').glob('*.json')]
chosen = sorted((r for r in rows if any(s in r['name'] for s in FILTERS)), key=lambda r:r['name'])
manifest = {
    'baseline': subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
    'filters': FILTERS,
    'suites': [{k:r[k] for k in ('name','expected','execution','files')} for r in chosen],
    'count':len(chosen),
    'expected_tests':sum(r['expected']['count'] for r in chosen),
}
(OUT/'selection.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
args = [a for f in FILTERS for a in ('--only',f)]
def run(label, command):
    before=time.monotonic()
    (OUT/(label+'.command.json')).write_text(json.dumps({'cwd':str(ROOT),'command':command},indent=2)+'\n')
    with (OUT/(label+'.stdout.log')).open('wb') as stdout, (OUT/(label+'.stderr.log')).open('wb') as stderr:
        p=subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr)
    result={'returncode':p.returncode,'seconds':time.monotonic()-before}
    for name in ('stdout','stderr'):
        data=(OUT/(label+'.'+name+'.log')).read_bytes()
        result[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    (OUT/(label+'.result.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(label,json.dumps(result),flush=True)
    return p.returncode
code=run('list',[sys.executable,'-B','tests/run_all.py','--list',*args])
if code:
    print('Registry/list failure retained; not changing registry',flush=True)
    sys.exit(code)
sys.exit(run('run',[sys.executable,'-B','tests/run_all.py','--build',*args,'--report',str(OUT/'run.report.json')]))
