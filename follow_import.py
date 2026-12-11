"""Stage native receipts with the repository importer. No write to a remote reference."""
from pathlib import Path
import hashlib,io,json,math,shutil,subprocess,sys,time,zipfile,urllib.error
import concurrent.futures as futures
root=Path.cwd()
sys.path.insert(0,str(root/'tests'))
import native_registry as nr
audit=Path(__file__).parent
stage=root.parent/'stage'
stage.mkdir()
todo=[x for x in map(json.loads,(audit/'w3.jsonl').read_text().splitlines()) if x['kind']=='suite']
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
assert len({x['target'] for x in todo})==len(todo)==len({x['run'] for x in todo}) and any(x['head']==head for x in todo)
def fetch(endpoint):
    for attempt in range(4):
        try:return nr._github_bytes(endpoint)
        except urllib.error.HTTPError as ex:
            if ex.code not in (429,500,502,503,504) or attempt==3: raise
        except (OSError,TimeoutError):
            if attempt==3:raise
        time.sleep(2**(attempt+1))
commit='/git/commits/'+head
raw=fetch(commit)
def measure(x):
    head=x['head']
    run=x['run']
    name=x['target']
    job,=json.loads(fetch('/actions/runs/%d/jobs'%run))['jobs']
    art,=[a for a in json.loads(fetch('/actions/runs/%d/artifacts'%run))['artifacts'] if a['name']=='native-suite-measurement']
    assert job['conclusion']=='success' and job['head_sha']==head and not art['expired'],name
    rawurl='/actions/artifacts/%d/zip'%art['id']
    archive=fetch(rawurl)
    assert art['digest']=='sha256:'+hashlib.sha256(archive).hexdigest()
    with zipfile.ZipFile(io.BytesIO(archive)) as z:report=json.loads(z.read('report.json'))
    assert report['commit_sha']==head and report['selected']==[name]
    row,=[r for r in report['rows'] if r['name']==name]
    sec=row['seconds']
    cost=root/nr.COSTS/(nr.key(name)+'.json')
    old=json.loads(cost.read_bytes()).get('planning_upper_ms') if cost.exists() else None
    if not cost.exists():
        oldroot='bcbf57d6f1335c0d28b987d94516e6a7b5f3544e'
        oldpath=cost.relative_to(root).as_posix()
        data=json.loads(fetch('/contents/'+oldpath+'?ref='+oldroot))
        assert data['path']==oldpath and data['type']=='file'
        oldrow=json.loads(__import__('base64').b64decode(data['content']))
        assert oldrow['name']==name
        old=oldrow['planning_upper_ms']
    rule=1000*max(math.ceil(3*sec)+1,60 if name.startswith('py:') else 5)
    upper=old if old and old>sec*1000 else rule
    assert sec*1000<upper<1200000
    if name=='node:derived_host_presentation':assert upper==old==30000
    if old and old!=upper:print('UPPER CHANGE',name,old,upper,flush=True)
    def original(url):
        if url==rawurl:return archive
        if url==commit and head==commit.split('/')[-1]:return raw
        return fetch(url)
    paths=nr.import_ci_cost(root,stage,name=name,run_id=run,job_id=job['id'],artifact_id=art['id'],member='report.json',planning_upper_ms=upper,fetch=original)
    print('STAGED',name,run,row['total'],upper,len(paths),flush=True)
    return [name,run,job['id'],art['id'],upper,sec,row['total']]
with futures.ThreadPoolExecutor(max_workers=4) as pool:
    rows=list(pool.map(measure,todo))
for p in (stage/'tests').rglob('*'):
    if p.is_file():
        dest=root/p.relative_to(stage)
        if dest.exists() and dest.is_relative_to(root/nr.SOURCES):assert dest.read_bytes()==p.read_bytes()
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,dest)
subprocess.run([sys.executable,'-I',str(audit/'inventory.py'),str(root),str(stage/'left.txt')],check=True)
assert set((stage/'left.txt').read_text().split())==set((audit/'after-w3.txt').read_text().split())
(stage/'plan.tsv').write_text(''.join('\t'.join(map(str,row))+'\n' for row in rows))
print('STAGE VERIFIED',len(rows),head)
