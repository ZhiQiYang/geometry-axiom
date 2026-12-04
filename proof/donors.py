from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,io,json,os,subprocess,zipfile
here=Path(os.environ.get('H3_COST_OUTPUT',Path(__file__).resolve().parent))
native=json.loads((here/'inherited.json').read_bytes())['states']['manifest']
catalog=json.loads((here/'native-artifact-catalog.json').read_bytes())
target='node:derived_host_presentation'
rows=[a for a in catalog if a.get('selected')==[target]]
def inspect(a):
    id=a['id']
    p=here/('donor-'+str(id)+'.zip')
    if not p.exists():p.write_bytes(subprocess.check_output(['gh','api',f'repos/ZhiQiYang/geometry-axiom/actions/artifacts/{id}/zip']))
    b=p.read_bytes();assert 'sha256:'+hashlib.sha256(b).hexdigest()==a['digest']
    r=json.loads(zipfile.ZipFile(io.BytesIO(b)).read('report.json'))
    assert r['selected']==[target]
    return dict(id=id,run=a['run'],head=a['head'],digest=a['digest'],exit=r['exit_code'],binding=r['suite_binding'],matches=r['suite_binding']==native[target]['binding'],actual=r['rows'][0]['total'])
with ThreadPoolExecutor(max_workers=3) as pool: result=list(pool.map(inspect,rows))
(here/'inherited-candidates.json').write_text(json.dumps(result,indent=2)+'\n')
print([(r['id'],r['exit'],r['matches']) for r in result])
