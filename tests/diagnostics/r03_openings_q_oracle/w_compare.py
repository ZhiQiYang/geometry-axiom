import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description='Compile the Q W header and compare every member against byte-pinned Z2 with explicit none/false policies and its independent checker.')
parser.add_argument('--repo',type=Path,default=ROOT.parents[2])
parser.add_argument('--out',type=Path,required=True)
parser.add_argument('--scan',action='store_true')
args=parser.parse_args()
REPO=args.repo.resolve()
ADAPTER=ROOT/'adapter.py'
spec=importlib.util.spec_from_file_location('qadapter',ADAPTER)
oracle=importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)
OUT=args.out.resolve()
OUT.mkdir(parents=True,exist_ok=True)
header=REPO/'geometry-templates/woodworking/native/flat_ceiling_openings.h'
source_hash=hashlib.sha256(header.read_bytes()).hexdigest()
def source_files():
    paths=[ROOT/name for name in ('adapter.py','fixtures.py','obstacle_oracle.py','obstacle_check.py','w_driver.c','w_compare.py')]
    paths += [header.parent/name for name in ('flat_ceiling.h','flat_ceiling_jig.h','flat_ceiling_openings.h')]
    paths += [REPO/oracle.REFERENCE]
    paths += [REPO/name for name in oracle.verify_sources(REPO) if name.startswith('tests/r03_composition/')]
    return {str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
source_start=source_files()
command=['cc','-std=c11','-O2','-Wall','-Wextra','-I'+str(header.parent),str(ROOT/'w_driver.c'),'-o',str(OUT/'driver')]
run=subprocess.run(command,capture_output=True)
(OUT/'compile.stdout').write_bytes(run.stdout)
(OUT/'compile.stderr').write_bytes(run.stderr)
assert run.returncode==0,run.stderr.decode()
samples=list(oracle.fixtures().items())
for name in ('rectangle','light_clear','large_frame'):
    for axis in ('x','y'):
        for sa in ('min','max'):
            for sb in ('min','max'):
                case=deepcopy(oracle.fixtures()[name])
                case['layout']=dict(A=axis,a_start=sa,b_start=sb)
                if axis=='y' and case['obstacles']:
                    r=case['obstacles'][0]['rect']
                    case['obstacles'][0]['rect']=[r[1],r[0],r[3],r[2]]
                samples.append((f'{name}/{axis}/{sa}/{sb}',case))
if args.scan:
    for x in range(927,933):
        for width in range(9,12):
            case=deepcopy(oracle.fixtures()['light_clear'])
            case['obstacles'][0]['rect']=[x,500,x+width,580]
            samples.append((f'light-1mm/{x}/{width}',case))
    for x in range(848,853):
        for width in range(24,29):
            case=deepcopy(oracle.fixtures()['large_frame'])
            case['obstacles'][0]['rect']=[x,500,x+width,900]
            samples.append((f'large-1mm/{x}/{width}',case))
    for y in range(345,381):
        for height in range(100,106):
            case=deepcopy(oracle.fixtures()['large_frame'])
            case['obstacles'][0]['rect']=[200,y,500,y+height]
            samples.append((f'header-mark-1mm/{y}/{height}',case))
    for height in range(25,30):
        case=deepcopy(oracle.fixtures()['large_frame'])
        case['obstacles'][0]['rect']=[200,500,500,500+height]
        samples.append((f'frame-min-1mm/{height}',case))
kinds=['boundary','main','rc_parallel','secondary:mark','secondary:seam','opening:header','opening:trimmer','opening:residual','opening:residual']
roles=['boundary','primary','primary','secondary','secondary','secondary','custom','custom','custom']
priorities=[1,2,2,3,3,3,4,5,5]
records=[];diffs=[]
started=time.time()
for name,case in samples:
    p=case['params'];a='xy'.index(case['layout']['A']);b=1-a
    start=[0,0];start[a]=int(case['layout']['a_start']=='max');start[b]=int(case['layout']['b_start']=='max')
    panels=[0,0];panels[a]=p['P'];panels[b]=p['L']
    bounds=[min(q[0] for q in case['outer']),min(q[1] for q in case['outer']),max(q[0] for q in case['outer']),max(q[1] for q in case['outer'])]
    h=case['obstacles'][0] if case['obstacles'] else None
    kind={'light_recessed':1,'large_opening':2,'loaded_equipment':3}[h['subtype']] if h else 0
    data=' '.join(map(str,[*bounds,*panels,p['gap'],p['w'],p['h'],p['M'],b,*start,kind,*(h['rect'] if h else [0]*4),p['X'],1]))+'\n'
    run=subprocess.run([str(OUT/'driver')],input=data,capture_output=True,text=True,timeout=3)
    assert run.returncode==0,(name,run.returncode,run.stderr)
    actual=json.loads(run.stdout)
    expected=oracle.expected(case,repo=REPO)
    current=dict(name=name,input=case,native_input=data,native=actual,oracle_status=expected['status'],oracle_diagnostics=expected['diagnostics'],checker=expected['independent_failures'])
    differences=[]
    if kind==3:
        if actual['ok'] or actual['code']!='UNSUPPORTED_CAPABILITY':differences.append('LOADED_CAPABILITY')
    elif actual['ok'] != (expected['status']=='geometry_ok'):
        differences.append('ACCEPTANCE')
    if actual['ok']:
        got=sorted((kinds[k],roles[k],priorities[k],'xy'[axis],x0,y0,x1,y1,(x1-x0 if axis==0 else y1-y0),case['ceiling_z']+p['t'],case['ceiling_z']+p['t']+p['h']) for k,axis,x0,y0,x1,y1,center in actual['members'])
        want=oracle.canonical_members(expected)
        if got!=want:
            differences.append('MEMBER_VALUES');current.update(actual_canonical=got,expected_canonical=want)
        if kind==0 and not actual['no_hole_memcmp']:differences.append('NO_HOLE_MEMCMP')
    current['differences']=differences
    records.append(current)
    if differences:diffs.append(current)
(OUT/'records.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in records))
(OUT/'differences.json').write_text(json.dumps(diffs,ensure_ascii=False,indent=2)+'\n')
end_hash=hashlib.sha256(header.read_bytes()).hexdigest()
stable=source_hash==end_hash and source_files()==source_start
summary=dict(cases=len(records),accepted=sum(r['native']['ok'] for r in records),refused=sum(not r['native']['ok'] for r in records),differences=len(diffs),source_sha256=source_hash,source_files=source_start,source_stable=stable,compile_command=command,compile_exit=0,seconds=round(time.time()-started,3))
(OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
for row in diffs[:10]:print(json.dumps(dict(name=row['name'],differences=row['differences'],native_code=row['native']['code'],oracle_status=row['oracle_status'],diagnostic_codes=[r['code'] for r in row['oracle_diagnostics']],checker_codes=sorted({r['code'] for r in row['checker']}))))
raise SystemExit(0 if not diffs and stable else 1)
