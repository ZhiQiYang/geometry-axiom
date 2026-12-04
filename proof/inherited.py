"""Independent read-only source comparison for previously registered suites touched by H3."""
import ast, base64, hashlib, inspect, json, os, subprocess, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
script=Path(__file__).resolve().parent
here=Path(os.environ.get('H3_COST_OUTPUT',script))
here.mkdir(parents=True,exist_ok=True)
registry=Path(os.environ.get('H3_NATIVE_TESTS',script.parent/'source-70fa1ded/tests'))
sys.path.insert(0,str(registry))
import native_registry as n
api='repos/ZhiQiYang/geometry-axiom/'
refs={'line4':'2642119cae13c3ee5d7cbb33cac9d5b9054c41f9','H3':'c275b90ded3a41b8f558457fb9ef5d66ca8eb135','parent':'0679074353d3518c3a1d1de6ffb6f33380fa4c8c','P':'588cfae39d0bcae0c10af85ba88e85fb5b8f220f','manifest':'70ca10ee401c708577ee6a22968033d343ae3494'}
def request(p):return json.loads(subprocess.check_output(['gh','api',api+p]))
def raw(p,ref):
    q=here/'inherited-data'/ref/p;q.parent.mkdir(parents=True,exist_ok=True)
    if not q.exists():q.write_bytes(subprocess.check_output(['gh','api',api+'contents/'+p+'?ref='+ref,'-H','Accept: application/vnd.github.raw+json']))
    return q.read_bytes()
def directory(tag,path):
    q=here/('decl-'+tag+'-'+path.replace('/','-')+'.json')
    if not q.exists():
        gql='query($expr:String!){repository(owner:"ZhiQiYang",name:"geometry-axiom"){object(expression:$expr){... on Tree{entries{name oid object{... on Blob{text}}}}}}}'
        value=json.loads(subprocess.check_output(['gh','api','graphql','--input','-'],input=json.dumps(dict(query=gql,variables={'expr':refs[tag]+':'+path})).encode()))['data']['repository']['object']['entries']
        calculated={}
        for v in value:
            b=v['object']['text'].encode()
            assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==v['oid']
            r=json.loads(b);calculated[r['name']]=r
        q.write_text(json.dumps(calculated,ensure_ascii=False),encoding='utf8')
    return json.loads(q.read_bytes())
fixed=raw('tests/native_registry.py',refs['manifest']).decode()
for func in ('measurement_binding','_new_receipt','_receipt_original','canonical_bytes'):
    target=next(a for a in ast.parse(fixed).body if isinstance(a,ast.FunctionDef) and a.name==func)
    assert ast.dump(target)==ast.dump(ast.parse(inspect.getsource(getattr(n,func))).body[0])
diff=request('compare/'+refs['line4']+'...'+refs['parent'])
assert len(diff['files'])<300
touched={f['filename'] for f in diff['files']}
decls={t:directory(t,'tests/suites.d') for t in ('line4','parent')}
existing={k:sorted(touched.intersection(v['files'])) for k,v in decls['parent'].items() if k in decls['line4'] and touched.intersection(v['files'])}
result={'line4_to_parent':existing,'states':{}}
for tag,ref in refs.items():
    d=directory(tag,'tests/suites.d')
    costs=directory(tag,'tests/native-costs.d')
    view={}
    for k in existing:
        if k not in d:continue
        record=d[k]
        with ThreadPoolExecutor(max_workers=3) as pool: list(pool.map(lambda filename:raw(filename,ref),record['files']))
        root=here/'inherited-data'/ref
        item=dict(binding=n.measurement_binding(root,record),expected=record['expected'],cost=costs.get(k))
        cost=item['cost']
        if cost and cost['kind']=='ci-report':
            b=raw('tests/registry-evidence/native/'+cost['source_sha256']+'.json',ref)
            assert hashlib.sha256(b).hexdigest()==cost['source_sha256']
            src=json.loads(b)
            try: status=n._new_receipt(src,cost,record['expected'],root=root,record=record)
            except ValueError as e:status=str(e)
            item['source']=dict(run=src['run']['id'],artifact=src['artifact']['id'],binding=src['report']['suite_binding'],status=status)
        view[k]=item
    result['states'][tag]=view
    print(tag,[(k,i.get('source',{}).get('status'),i['cost']['kind'] if i['cost'] else None) for k,i in view.items()],flush=True)
(here/'inherited.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
