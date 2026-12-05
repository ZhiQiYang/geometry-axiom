import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

out=Path(os.environ['OUT']);out.mkdir(parents=True,exist_ok=True)
cfg=json.loads(Path(__file__).with_name('candidate.json').read_bytes())
stage=os.environ['STAGE']
actual=subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()
assert actual==cfg[stage]
red=stage in ('before','withdrawn')
summary={'stage':stage,'head':actual,'commands':{}}

def run(label,cmd):
    p=subprocess.run(cmd,capture_output=True)
    (out/(label+'.stdout')).write_bytes(p.stdout)
    (out/(label+'.stderr')).write_bytes(p.stderr)
    (out/(label+'.exit')).write_text(str(p.returncode)+'\n')
    summary['commands'][label]={'exit':p.returncode,'cmd':cmd}
    return p,p.stdout+p.stderr

suite='tests/test_pf5_space_face.js'
base=['node','--test','--test-reporter=tap']
def validate(label,file,total,bad):
    p,log=run(label,base+[file]);assert p.returncode==int(bool(bad)),(label,p.returncode,log[-800:])
    names=re.findall(rb'^not ok \d+ - (.+?)\r?$',log,re.M)
    assert set(n.decode() for n in names)==set(bad),(label,names)
    for key,count in [('tests',total),('pass',total-len(bad)),('fail',len(bad)),('skipped',0)]:
        assert re.search(rf'^# {key} {count}\s*$'.encode(),log,re.M),(label,key,count,log[-1300:])
    for marker in bad.values():assert marker.encode() in log,(label,marker)
    print(label,'total',total,'expected failures',list(bad),flush=True)

bad={'SPACE11_SPACE_COPY_SURVIVES_MATERIAL_RETURN':'SPACE11_COPY_RETURN_KEEPS_SPACE_SOURCE',
     'SPACE11_COPY_RETURN_REAUTHENTICATES_NATIVE_FRAME_BEFORE_RESTORING_DRAFT':'SPACE11_CHANGED_NATIVE_COPY_CANNOT_RESUME'}
validate('pf5-original-and-new',suite,21,bad if red else {})
validate('pf5-intake','tests/test_pf5_space_face_intake.js',1,{})
validate('pf6-parent','tests/test_panel_fill_builder_ui.js',18,{})
if stage=='fixed':
    # On a disposable checkout withdraw only the pre-existing, separately reviewed fallback guard.
    form=Path('geometry-web/panel-fill-workspace.js'); saved=form.read_bytes()
    needle=b'if(!value&&!s.spaceFace){const frame=placementFrame(s);';assert saved.count(needle)==1
    try:
        form.write_bytes(saved.replace(needle,b'if(!value){const frame=placementFrame(s);'))
        validate('ordinary-fallback-guard-withdrawn',suite,21,{'SPACE11_VALIDATED_COPY_DOES_NOT_QUERY_THE_ORDINARY_PLACEMENT_FALLBACK':'SPACE11_AUTHENTICATED_COPY_BYPASSES_ORDINARY_FRAME_PREFILL'})
    finally:
        form.write_bytes(saved)
    assert hashlib.sha256(form.read_bytes()).digest()==hashlib.sha256(saved).digest()
    validate('ordinary-fallback-guard-restored',suite,21,{})
    p,log=run('h4-original-six',['python3','-B','tests/pf5_space_face_withdrawals.py','--out',str(out/'original-six')]);assert p.returncode==0,log[-1200:]
    p,log=run('me-original-store',['python3','-B','.github/scripts/evidence_records.py','check','--root','.']);assert p.returncode==0,log[-600:]
    data=json.loads(p.stdout);assert data['strict_exit']==0 and data['records']==152 and data['counts']['stale']==0
    p,log=run('ae-before',['python3','-B','.github/scripts/evidence_architecture.py','check','--root','.']);assert p.returncode==0 or b'R386' in log or b'STALE' in log,log[-700:]
    print('architecture freshness',p.returncode,log[-600:].decode(errors='replace'),flush=True)
(out/'unit.json').write_text(json.dumps(summary,indent=2)+'\n')
