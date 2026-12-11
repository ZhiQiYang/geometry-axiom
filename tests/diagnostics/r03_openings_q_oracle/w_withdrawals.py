"""Isolated source withdrawals of the real Q W header, with exact restored bytes.

Compiler failure, timeout, wrong status, and unrelated Python failure are blocked,
never mutation kills. Each selected probe is checked against byte-pinned Z2 with
explicit none/false policies and its independent checker, except the explicitly
unsupported equipment capability.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
HEADER='flat_ceiling_openings.h'
SOURCE=REPO/'geometry-templates/woodworking/native'
ADAPTER=HERE/'adapter.py'
spec=importlib.util.spec_from_file_location('q_adapter',ADAPTER)
oracle=importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)
CASES={
 'Q_W_LOADED_CAPABILITY':('equipment_frame','if(opening_kind==WOOD_OPEN_LOADED) /* R03Q_LOADED_CAPABILITY */','if(false && opening_kind==WOOD_OPEN_LOADED) /* R03Q_LOADED_CAPABILITY */'),
 'Q_W_NO_HOLE_IDENTITY':('rectangle','if(opening_kind==WOOD_OPEN_NONE)return true; /* R03Q_NO_HOLE_V2 */','if(opening_kind==WOOD_OPEN_NONE){++p->members[0].rect[0];return true;} /* R03Q_NO_HOLE_V2 */'),
 'Q_W_LIGHT_NO_WOOD':('light_hits_secondary','if(wood_opening_overlap(hole,p->members[k].rect)) /* R03Q_LIGHT_NO_WOOD */','if(false && wood_opening_overlap(hole,p->members[k].rect)) /* R03Q_LIGHT_NO_WOOD */'),
 'Q_W_FRAME_MIN_PIECE':('large_height26','if(hole[b+2]-hole[b]<w) /* R03Q_FRAME_MIN_PIECE */','if(false && hole[b+2]-hole[b]<w) /* R03Q_FRAME_MIN_PIECE */'),
 'Q_W_FRAME_MAIN_COLLISION':('large_trimmer_intrudes_main_1mm','for(size_t k=0;k<p->count;++k)if(p->members[k].kind<3){','for(size_t k=0;k<p->count;++k)if(false && p->members[k].kind<3){'),
 'Q_W_DROP_TRIMMER':('large_height27','for(int f=0;f<4;++f){int axis=f<2?a:b,cross=1-axis;','for(int f=0;f<3;++f){int axis=f<2?a:b,cross=1-axis;'),
 'Q_W_RESIDUAL_ROLE':('large_frame','int kind=m->kind==3?WOOD_OPEN_RESIDUAL_MARK:WOOD_OPEN_RESIDUAL_SEAM;','int kind=m->kind;'),
 'Q_W_MAX_GAP':('large_gap341','return wood_opening_spacing(v,hole,p); /* R03Q_TRUE_UNSUPPORTED_GAPS */','return true; /* R03Q_TRUE_UNSUPPORTED_GAPS */'),
}


def digest(data):return hashlib.sha256(data).hexdigest()


def native_rows(actual,case):
    kinds=['boundary','main','rc_parallel','secondary:mark','secondary:seam','opening:header','opening:trimmer','opening:residual','opening:residual']
    roles=['boundary','primary','primary','secondary','secondary','secondary','custom','custom','custom']
    priorities=[1,2,2,3,3,3,4,5,5]
    p=case['params']
    return sorted((kinds[k],roles[k],priorities[k],'xy'[axis],x0,y0,x1,y1,(x1-x0 if axis==0 else y1-y0),case['ceiling_z']+p['t'],case['ceiling_z']+p['t']+p['h']) for k,axis,x0,y0,x1,y1,center in actual['members'])


def child(source,case_name,assertion):
    case=oracle.fixtures()[case_name]
    p=case['params'];a='xy'.index(case['layout']['A']);b=1-a
    starts=[0,0];starts[a]=int(case['layout']['a_start']=='max');starts[b]=int(case['layout']['b_start']=='max')
    panels=[0,0];panels[a]=p['P'];panels[b]=p['L']
    bounds=[min(q[0] for q in case['outer']),min(q[1] for q in case['outer']),max(q[0] for q in case['outer']),max(q[1] for q in case['outer'])]
    h=case['obstacles'][0] if case['obstacles'] else None
    kind={'light_recessed':1,'large_opening':2,'loaded_equipment':3}[h['subtype']] if h else 0
    request=' '.join(map(str,[*bounds,*panels,p['gap'],p['w'],p['h'],p['M'],b,*starts,kind,*(h['rect'] if h else [0]*4),p['X'],1]))+'\n'
    exe=source/'driver'
    command=['cc','-std=c11','-O2','-I'+str(source),str(HERE/'w_driver.c'),'-o',str(exe)]
    run=subprocess.run(command,capture_output=True,timeout=30)
    (source/'compile.stdout').write_bytes(run.stdout);(source/'compile.stderr').write_bytes(run.stderr)
    if run.returncode:
        print('BLOCKED_COMPILE',run.returncode,run.stderr.decode(),file=sys.stderr);return 2
    run=subprocess.run([str(exe)],input=request,capture_output=True,text=True,timeout=3)
    if run.returncode:
        print('BLOCKED_EXECUTE',run.returncode,run.stderr,file=sys.stderr);return 2
    actual=json.loads(run.stdout);expected=oracle.expected(case,repo=REPO)
    if kind==3:
        valid=not actual['ok'] and actual['code']=='UNSUPPORTED_CAPABILITY'
    else:
        valid=actual['ok']==(expected['status']=='geometry_ok')
        if actual['ok']:
            valid=valid and native_rows(actual,case)==oracle.canonical_members(expected)
            if kind==0:valid=valid and actual['no_hole_memcmp']
    print(json.dumps(dict(case=case_name,native=actual,oracle_status=expected['status'],checker=expected['independent_failures']),ensure_ascii=False,separators=(',',':')))
    # A real exception, never a printed AssertionError label, is the kill.
    assert valid, assertion
    print('PASS '+assertion);return 0


def run_all(out):
    out.mkdir(parents=True,exist_ok=True)
    original=(SOURCE/HEADER).read_bytes()
    source_digest=digest(original)
    def source_files():
        paths=[HERE/name for name in ('adapter.py','fixtures.py','obstacle_oracle.py','obstacle_check.py','w_driver.c','w_withdrawals.py')]
        paths += [SOURCE/name for name in ('flat_ceiling.h','flat_ceiling_jig.h','flat_ceiling_openings.h')]
        paths += [REPO/oracle.REFERENCE]
        paths += [REPO/name for name in oracle.verify_sources(REPO) if name.startswith('tests/r03_composition/')]
        return {str(path):digest(path.read_bytes()) for path in paths}
    source_start=source_files()
    records=[]
    for name,(probe,old,new) in CASES.items():
        needle=old.encode();replacement=new.encode()
        assert original.count(needle)==1, 'BLOCKED_ANCHOR: '+name
        mutated=original.replace(needle,replacement)
        one=out/name;one.mkdir(exist_ok=True)
        phases=[]
        for phase,data,wanted in [('before',original,0),('withdrawn',mutated,1),('restored',original,0)]:
            directory=one/phase;directory.mkdir(exist_ok=True)
            for path in ('flat_ceiling.h','flat_ceiling_jig.h'):
                shutil.copyfile(SOURCE/path,directory/path)
            (directory/HEADER).write_bytes(data)
            command=[sys.executable,'-B',str(Path(__file__).resolve()),'--repo',str(REPO),'--child',str(directory),'--probe',probe,'--assertion',name]
            start=time.time()
            run=subprocess.run(command,capture_output=True,timeout=40)
            (directory/'stdout').write_bytes(run.stdout);(directory/'stderr').write_bytes(run.stderr)
            row=dict(phase=phase,command=command,exit_code=run.returncode,seconds=round(time.time()-start,3),source_sha256=digest(data),stdout_sha256=digest(run.stdout),stderr_sha256=digest(run.stderr))
            phases.append(row)
            assert run.returncode==wanted, ('BLOCKED_EXIT',name,phase,run.returncode,run.stderr.decode())
            if wanted==1:
                lines=run.stderr.decode('utf-8').splitlines()
                assert lines and lines[0]=='Traceback (most recent call last):' and lines[-1]=='AssertionError: '+name, ('BLOCKED_UNRELATED_RED',name,run.stderr.decode())
            else:
                assert not run.stderr, ('BLOCKED_BASELINE_STDERR',name,phase)
                assert ('PASS '+name+'\n').encode() in run.stdout, ('BLOCKED_BASELINE_MISSING_PASS',name,phase)
            assert (directory/HEADER).read_bytes()==data, ('BLOCKED_SOURCE_MODIFIED',name,phase)
        assert phases[0]['source_sha256']==phases[2]['source_sha256']==source_digest
        record=dict(name=name,probe=probe,exits=[r['exit_code'] for r in phases],phases=phases)
        (one/'receipt.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
        records.append(record)
        print(json.dumps(dict(name=name,exits=record['exits'])),flush=True)
    assert (SOURCE/HEADER).read_bytes()==original, 'BLOCKED_PRODUCT_SOURCE_CHANGED_DURING_RUN'
    assert source_files()==source_start, 'BLOCKED_TEST_OR_REFERENCE_SOURCE_CHANGED_DURING_RUN'
    summary=dict(schema='r03q-w-source-withdrawals/1',source_sha256=source_digest,source_files=source_start,cases=len(records),all_010=True,records=records)
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    return 0


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=REPO)
    parser.add_argument('--child',type=Path)
    parser.add_argument('--probe')
    parser.add_argument('--assertion')
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    REPO=args.repo.resolve()
    SOURCE=REPO/'geometry-templates/woodworking/native'
    if not args.child and args.out is None:parser.error('--out is required for a withdrawal run')
    raise SystemExit(child(args.child,args.probe,args.assertion) if args.child else run_all(args.out.resolve()))
