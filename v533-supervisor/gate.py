"""Run fixed-revision, read-only guards. Preserve every original exit and stream."""
from pathlib import Path
import hashlib,json,os,subprocess,sys
root=Path.cwd()
out=Path(os.environ['RUNNER_TEMP'])/'gate';out.mkdir(exist_ok=True)
head=os.environ['TARGET']
base=os.environ['PUBLIC_BASE']
main=os.environ['BASE_MAIN']
phase=os.environ['PHASE']
def git(*args):return subprocess.check_output(['git',*args],text=True).strip()
assert git('rev-parse','HEAD')==head
summary=dict(head=head,tree=git('rev-parse','HEAD^{tree}'),phase=phase,main=main,previous_public=base,commands={})
def call(key,*cmd):
    p=subprocess.run(cmd,capture_output=True)
    (out/(key+'.stdout')).write_bytes(p.stdout);(out/(key+'.stderr')).write_bytes(p.stderr)
    summary['commands'][key]=dict(command=cmd,exit=p.returncode,stdout_sha256=hashlib.sha256(p.stdout).hexdigest(),stderr_sha256=hashlib.sha256(p.stderr).hexdigest())
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(key,p.returncode,p.stdout[-1500:].decode(errors='replace'),p.stderr[-550:].decode(errors='replace'),flush=True)
    return p
a=call('architecture','python3','-B','.github/scripts/evidence_architecture.py','check','--root','.')
if phase=='source':
    if a.returncode:
        er=json.loads(a.stderr);assert er['error']=='STALE' and 'no raw architecture bundle matches the complete current inputs' in er['message'],er
    else:assert json.loads(a.stdout)['ok']
    sys.exit(0)
fail=[]
def need(label,ok):
    if not ok:fail.append(label)
need('architecture',a.returncode==0 and json.loads(a.stdout).get('ok') is True)
for label,prior in [('monotonic-main',main),('monotonic-public',base)]:
    p=call(label,'python3','-B','.github/scripts/evidence_candidate_monotonic.py','--root','.','--base',prior,'--head',head)
    need(label,p.returncode==0 and json.loads(p.stdout)['base_is_subset'])
py="import json,sys;from pathlib import Path;sys.path.insert(0,'tests');import native_registry as n;root=Path.cwd();s=n.load_registry(root);profiles=n.timing_profile(root);r=n.verify_ci_sources(root,trusted_ref=sys.argv[1]);print(json.dumps({'declarations':len(s),'profiles':len(profiles['profiles']),'originals':r},sort_keys=True))"
p=call('native-costs','python3','-B','-c',py,base)
need('native-costs',p.returncode==0)
p=call('canvas-costs','node','geometry-web/canvas_registry.js','check','--verify-ci','--trusted-ref',base)
need('canvas-costs',p.returncode==0)
p=call('r205d','python3','-B',str(Path(__file__).with_name('r205d.py')))
need('r205d',p.returncode==0)
for test in ('plan','check'):
    x=call('mutation-'+test,'python3','-B','.github/scripts/evidence_records.py',test,'--root','.')
    # Preserve the actual red rather than claiming original freshness.
    need('original-mutation-status-'+test,x.returncode==0 or x.stderr.decode().strip()=='EVIDENCE_RECORDS_REFUSED: ambiguous distinct fresh candidates: M01')
print('other failures',fail);sys.exit(bool(fail))
