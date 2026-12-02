"""Use the product's original importer and full timing registry in a read-only Actions job."""
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import zipfile

root=Path.cwd()
out=Path(os.environ['RUNNER_TEMP'])/'g2-adopted'
out.mkdir()
sha='6a0a90e10b176a97ffec7817437cc3f639304c1f'
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==sha
def api(ep):
    return subprocess.check_output(['gh','api','repos/ZhiQiYang/geometry-axiom'+ep])
def artifact(run,name):
    art,=[a for a in json.loads(api(f'/actions/runs/{run}/artifacts'))['artifacts']
          if a['name']==name and not a['expired']]
    raw=api(f"/actions/artifacts/{art['id']}/zip")
    assert len(raw)==art['size_in_bytes'] and 'sha256:'+hashlib.sha256(raw).hexdigest()==art['digest']
    return art['id'],raw
primary=int('46927205489')
previous=json.loads(api(f'/actions/runs/{primary}'))
assert previous['name']=='Verify the original G2 measurement receipts' and previous['conclusion']=='success'
_,original=artifact(primary,'g2-official-measurements')
with zipfile.ZipFile(io.BytesIO(original)) as z:
    members=[i for i in z.infolist() if not i.is_dir()]
    assert len(set(i.filename for i in members))==len(members)==18
    for info in members:
        p=PurePosixPath(info.filename)
        assert not p.is_absolute() and '..' not in p.parts
        assert info.filename.startswith(('tests/suites.d/','tests/native-costs.d/','tests/registry-evidence/native/',
                                         'geometry-web/canvas-registry/costs/','geometry-web/cdp_sections.d/'))
        dest=root/p
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes(z.read(info))

sys.path.insert(0,str(root/'tests'))
from native_registry import import_ci_cost, timing_profile
for name,run in [('node:source_timber_schedule',46928056517),('node:w1_skeleton_presentation',46928074246),
                 ('py:test_source_timber_schedule',46928093107)]:
    job,=json.loads(api(f'/actions/runs/{run}/jobs'))['jobs']
    assert job['name']=='Measure one native suite' and job['head_sha']==sha and job['conclusion']=='success'
    aid,raw=artifact(run,'native-suite-measurement')
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        report=json.loads(bundle.read('report.json'))
    row,=report['rows']
    assert row['name']==name and report['commit_sha']==sha
    previous_cost=json.loads((root/'tests/native-costs.d'/(name.replace(':','__')+'.json')).read_bytes())
    planning=previous_cost['planning_upper_ms']
    if planning <= row['seconds']*1000:
        planning=math.ceil(row['seconds']*1.5+1)*1000
    def fetch(ep):return raw if ep==f'/actions/artifacts/{aid}/zip' else api(ep)
    files=import_ci_cost(root,out,name=name,run_id=run,job_id=job['id'],artifact_id=aid,
                         member='report.json',planning_upper_ms=planning,fetch=fetch)
    assert len(files)==2
    for file in files:
        relative=file['path']
        assert relative.startswith(('tests/native-costs.d/','tests/registry-evidence/native/'))
        shutil.copyfile(out/relative,root/relative)
    print(name,'assertions',row['total'],'seconds',row['seconds'],'cost',planning,files,flush=True)
assert len([p for p in out.rglob('*') if p.is_file()])==6
profile=timing_profile(root)
print('完整 native 成本與實際來源核對通過，已註冊套件數',len(profile['weights']),flush=True)
