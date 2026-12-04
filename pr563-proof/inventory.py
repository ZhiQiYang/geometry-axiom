"""Compare frozen cost identities. No suite, product, or browser execution."""
import base64, hashlib, io, json, os, subprocess, sys, tempfile, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

ROOT=Path.cwd()
HERE=Path(__file__).resolve().parent
OUT=Path(os.environ['RUNNER_TEMP'])/'inventory'
OUT.mkdir(exist_ok=True)
REF={'H3':'c275b90ded3a41b8f558457fb9ef5d66ca8eb135','line4':'2642119cae13c3ee5d7cbb33cac9d5b9054c41f9',
     'parent':'0679074353d3518c3a1d1de6ffb6f33380fa4c8c','P':'588cfae39d0bcae0c10af85ba88e85fb5b8f220f',
     'manifest':'70ca10ee401c708577ee6a22968033d343ae3494'}
DONOR='5577cc9ce17e3235ddfdbc456596d7a528869a84'
own='node:source_schedule_app'
names=['node:'+s for s in ('g2_w1_followup','h3_skeleton_ui','h3_skeleton_viewer','h3_space_lifecycle','h3_space_snapshot','h3_space_sources','h3_walk_flow','u3_face_lifecycle','u3_face_skeleton','u3_readonly_guards','u3_reference_navigation')]+['py:'+s for s in ('test_g2_existing_host_timber','test_h3_reflection','test_h3_space_skeleton','test_u3_face_projection')]
assert len(names)==15
sys.path.insert(0,str(ROOT/'tests'))
import native_registry as n
def run(*args,**opts): return subprocess.check_output(list(map(str,args)),**opts)
def git(*args): return run('git','-C',ROOT,*args)
def sha(b): return hashlib.sha256(b).hexdigest()
def load(p): return json.loads(p.read_bytes())
def save(k,x): (OUT/k).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def api(p): return run('gh','api','repos/ZhiQiYang/geometry-axiom/'+p)
def obj(p): return json.loads(api(p))
def artifact(a):
    b=api('actions/artifacts/'+str(a['id'])+'/zip')
    assert 'sha256:'+sha(b)==a['digest'] and len(b)==a['size_in_bytes']
    return zipfile.ZipFile(io.BytesIO(b))
def files_between(a,b):
    return git('diff','--name-only',a,b).decode().splitlines()
def listing(name):
    e='actions/artifacts?name='+quote(name,safe='')+'&per_page=100'
    first=obj(e)
    a=first['artifacts']
    for page in range(2,(first['total_count']+99)//100+1): a.extend(obj(e+'&page='+str(page))['artifacts'])
    return {r['id']:r for r in a if r['name']==name}
def worktree(tag):
    if tag=='manifest':return ROOT
    root=OUT.parent/('cost-view-'+tag)
    git('worktree','add','-q','--detach','--no-checkout',root,REF[tag])
    run('git','-C',root,'sparse-checkout','init','--cone')
    run('git','-C',root,'sparse-checkout','set','tests','geometry-web','geometry-core','.github/scripts')
    run('git','-C',root,'checkout','--quiet',REF[tag])
    return root
assert git('rev-parse','HEAD').decode().strip()==REF['manifest']
assert files_between(REF['parent'],REF['P'])==['geometry-web/app.js','tests/test_source_schedule_app.js']
assert files_between(REF['P'],REF['manifest'])==['geometry-core/domain-decoupling/product-architecture.json']
delta=files_between(REF['parent'],REF['manifest'])
save('refs.json',{'refs':REF,'h3_upstream_527':DONOR,'seam_files':delta,'h3_registered':names})
native={}
canvas={}
for tag in REF:
    root=worktree(tag)
    decl={r['name']:r for r in map(load,(root/n.SUITES).glob('*.json'))}
    hits={key:sorted(set(r['files'])&set(delta)) for key,r in decl.items() if set(r['files'])&set(delta)}
    view={}
    for name in names+[own]:
        if name not in decl:continue
        row=decl[name];costfile=root/n.COSTS/(n.key(name)+'.json')
        cost=load(costfile) if costfile.exists() else None
        entry=dict(binding=n.measurement_binding(root,row),expected=row['expected'],cost=cost)
        if cost and cost['kind']=='ci-report':
            b=(root/n.SOURCES/(cost['source_sha256']+'.json')).read_bytes()
            assert sha(b)==cost['source_sha256']
            real=json.loads(b)
            try: bounds=n._new_receipt(real,cost,row['expected'],root=root,record=row);gate={'ok':True,'upper':bounds}
            except ValueError as ex:gate={'ok':False,'reason':str(ex)}
            entry['record']=dict(run=real['run']['id'],artifact=real['artifact']['id'],origin=real['run']['head_sha'],gate=gate)
        view[name]=entry
    native[tag]=dict(declarations=len(decl),touch=hits,h3=view)
    c=json.loads(run('node',HERE/'canvas.cjs',root,'view'))
    canvas[tag]=c
    print(tag,len(decl),hits,len(c['legacy']),len(c['measured']),flush=True)
save('native.json',native);save('canvas.json',canvas)
assert native['parent']['touch']==native['P']['touch']==native['manifest']['touch']=={own:['tests/test_source_schedule_app.js']}
assert {k for k,v in native['parent']['h3'].items() if v['binding']!=native['P']['h3'][k]['binding']}=={own}
assert native['P']==native['manifest']
assert canvas['parent']==canvas['P']==canvas['manifest']
states=native['manifest']['h3']
raw_sources={}
results={}
all_native=listing('native-suite-measurement')
def native_archive(a):
    info=dict(id=a['id'],run=a['workflow_run']['id'],branch=a['workflow_run']['head_branch'],head=a['workflow_run']['head_sha'],expired=a['expired'],digest=a['digest'])
    if not a['expired']:
        try:
            with artifact(a) as z:
                report=json.loads(z.read('report.json'))
                info.update(selected=report.get('selected'),binding=report.get('suite_binding'),rows=report.get('rows'),exit=report.get('exit_code'))
        except (KeyError,ValueError,zipfile.BadZipFile) as e:info['unreadable']=str(e)
    return info
with ThreadPoolExecutor(max_workers=4) as pool:reviewed=list(pool.map(native_archive,all_native.values()))
save('native-artifact-catalog.json',[{k:v for k,v in a.items() if k not in ('rows','binding')} for a in reviewed])
for name,st in states.items():
    hits=[a for a in reviewed if a.get('selected')==[name]]
    results[name]=[]
    for h in hits:
        match=st['binding']==h['binding'];record={k:h[k] for k in ('id','run','head','digest','branch','rows','exit')}
        record.update(matches=match,files=h['binding']['files'] if h.get('binding') else None)
        results[name].append(record)
save('native-official-matches.json',results)
# Previously adopted #527 originals stay inspectable even after Actions retention expires.
baseurl='contents/tests/'
listing527=obj(baseurl+'native-costs.d?ref='+DONOR)
for row in listing527:
    if row['name'] not in [n.key(k)+'.json' for k in names]:continue
    rawdata=api('git/blobs/'+row['sha']); cost=json.loads(base64.b64decode(json.loads(rawdata)['content']))
    if cost['kind']!='ci-report':continue
    path=str(n.SOURCES/(cost['source_sha256']+'.json'))
    b=run('gh','api','repos/ZhiQiYang/geometry-axiom/contents/'+path+'?ref='+DONOR,'-H','Accept: application/vnd.github.raw+json')
    assert sha(b)==cost['source_sha256']; real=json.loads(b)
    original=n._receipt_original(real);m=original['suite_binding']==states[cost['name']]['binding']
    raw_sources[cost['name']]=dict(matches=m,digest=cost['source_sha256'],donor=DONOR,run=real['run']['id'],artifact=real['artifact']['id'],binding=original['suite_binding'])
save('527-originals.json',raw_sources)
candidates={}
for which,entry in canvas['manifest']['measured'].items():
    r=entry['receipt']; kind=entry['kind']; ident=entry['identity']['sha256']
    artifacts=listing('canvas-section-'+which)
    candidates[which]=[]
    if r and r['artifact']['id'] not in artifacts:
        pass
    for a in artifacts.values():
        item=dict(id=a['id'],run=a['workflow_run']['id'],branch=a['workflow_run']['head_branch'],head=a['workflow_run']['head_sha'],expired=a['expired'],digest=a['digest'])
        candidates[which].append(item)
        if a['expired']:continue
        with artifact(a) as z:
            if 'manifest.json' not in z.namelist():item['reason']='missing manifest';continue
            m=json.loads(z.read('manifest.json'))
            source=m.get('driver_sha256' if kind=='driver' else 'module_sha256')
            item.update(identity=source,matches=source==ident)
            if source!=ident:continue
            with tempfile.TemporaryDirectory() as td:
                for member in z.namelist():
                    p=Path(td)/member
                    assert p.resolve().is_relative_to(Path(td))
                    if member.endswith('/'):continue
                    p.parent.mkdir(parents=True,exist_ok=True)
                    p.write_bytes(z.read(member))
                verified=subprocess.run(['node',str(HERE/'canvas.cjs'),str(ROOT),'verify',td,which],capture_output=True)
                item['verification']=json.loads(verified.stdout) if verified.returncode==0 else {'error':verified.stderr.decode()[:1100]}
    if r:
        art=r['artifact'];p=ROOT/art['path'];raw=p.read_bytes();assert sha(raw)==art['sha256']
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            m=json.loads(z.read('manifest.json'))
            source=m['driver_sha256' if kind=='driver' else 'module_sha256']
            with tempfile.TemporaryDirectory() as td:
                for member in z.namelist():
                    p=Path(td)/member
                    assert p.resolve().is_relative_to(Path(td))
                    if member.endswith('/'):continue
                    p.parent.mkdir(parents=True,exist_ok=True)
                    p.write_bytes(z.read(member))
                verified=subprocess.run(['node',str(HERE/'canvas.cjs'),str(ROOT),'verify',td,which],capture_output=True)
                candidates[which].append(dict(in_git=True,id=art['id'],run=art['runId'],digest='sha256:'+sha(raw),identity=source,
                    matches=source==ident,verification=json.loads(verified.stdout) if verified.returncode==0 else {'error':verified.stderr.decode()[:1100]}))
    print(which,[(v['id'],v.get('matches'),v.get('verification',{}).get('assertions')) for v in candidates[which]],flush=True)
save('canvas-official-matches.json',candidates)
save('audit-complete.json',dict(native_count=len(all_native),native_decoded=sum('selected'in a for a in reviewed),expired=sum(bool(a['expired']) for a in reviewed),canvas_count=len(candidates)))
