#!/usr/bin/env python3
"""Bounded real-World Q scan: the W matrix, checked by immutable Z2.

Every accepted case commits and checks complete geometry, material, signed keys
and actual sources. Rejections check zero writes and no confirmable candidate.
W-only acceptance is not substituted for native World validation.
"""
import argparse
from copy import deepcopy
from fractions import Fraction
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
import test_framing_openings_composition as suite
import binaries


def samples(oracle, full):
    fixtures=oracle.fixtures()
    result=list(fixtures.items())
    for name in ('rectangle','light_clear','large_frame'):
        for axis in ('x','y'):
            for sa in ('min','max'):
                for sb in ('min','max'):
                    case=deepcopy(fixtures[name])
                    case['layout']=dict(A=axis,a_start=sa,b_start=sb)
                    if axis=='y' and case['obstacles']:
                        r=case['obstacles'][0]['rect']
                        case['obstacles'][0]['rect']=[r[1],r[0],r[3],r[2]]
                    result.append((f'{name}/{axis}/{sa}/{sb}',case))
    if full:
        for x in range(927,933):
            for width in range(9,12):
                case=deepcopy(fixtures['light_clear'])
                case['obstacles'][0]['rect']=[x,500,x+width,580]
                result.append((f'light-1mm/{x}/{width}',case))
        for x in range(848,853):
            for width in range(24,29):
                case=deepcopy(fixtures['large_frame'])
                case['obstacles'][0]['rect']=[x,500,x+width,900]
                result.append((f'large-1mm/{x}/{width}',case))
        for y in range(345,381):
            for height in range(100,106):
                case=deepcopy(fixtures['large_frame'])
                case['obstacles'][0]['rect']=[200,y,500,y+height]
                result.append((f'header-mark-1mm/{y}/{height}',case))
        for height in range(25,30):
            case=deepcopy(fixtures['large_frame'])
            case['obstacles'][0]['rect']=[200,500,500,500+height]
            result.append((f'frame-min-1mm/{height}',case))
    assert len({name for name,_ in result})==len(result)
    assert len(result)==(308 if full else 44), 'Q_NATIVE_SCAN_MATRIX_COUNT'
    return result


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exact(value):
    if isinstance(value,Fraction):
        return dict(num=value.numerator,den=value.denominator)
    raise TypeError(type(value).__name__)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bridge',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--scan',action='store_true')
    parser.add_argument('--only',help='Run one named matrix case for a diagnostic reproduction.')
    args=parser.parse_args()
    bridge=args.bridge.resolve()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    os.environ['GEOMETRY_TEST_BRIDGE']=str(bridge)
    # This runner writes all raw commands/replies itself; unittest's per-method
    # filename would overwrite earlier scan cases and is deliberately disabled.
    os.environ.pop('GEOMETRY_FRAMING_Q_RECEIPTS',None)
    cls=suite.FramingOpeningsComposition
    cls.setUpClass()
    oracle=cls.oracle
    oracle.verify_sources(ROOT)
    identity_path=bridge.with_name(bridge.name+'.fingerprint.json')
    identity=json.loads(identity_path.read_bytes())
    binary_sha=digest(bridge)
    assert binary_sha==identity['exe_sha256'], 'Q_SCAN_ACTUAL_BINARY_IDENTITY'
    fingerprint,normalized_sources,compile_identity=binaries.compute_fingerprint(binaries.BY_NAME['bridge'])
    assert fingerprint==identity['fingerprint'], 'Q_SCAN_OFFICIAL_BUILD_FINGERPRINT'
    assert normalized_sources==identity['files'], 'Q_SCAN_OFFICIAL_SOURCE_CLOSURE'
    source_paths={name:ROOT/name for name in identity['files']}
    for name,expected in identity['files'].items():
        # Official build identities normalize CRLF. Raw bytes remain a separate
        # immutable start/end manifest below; neither identity is substituted.
        normalized=hashlib.sha256(source_paths[name].read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        assert normalized==expected, 'Q_SCAN_BUILD_SOURCE_CHANGED: '+name
    source_paths.update({
        'tests/test_framing_openings.py':ROOT/'tests/test_framing_openings.py',
        'tests/test_framing_openings_composition.py':ROOT/'tests/test_framing_openings_composition.py',
        'tests/binaries.py':ROOT/'tests/binaries.py',
        'tests/diagnostics/r03_openings_native_scan.py':Path(__file__).resolve(),
        oracle.REFERENCE:ROOT/oracle.REFERENCE,
    })
    for name in ('adapter.py',*oracle.PINS):
        source_paths['tests/diagnostics/r03_openings_q_oracle/'+name]=oracle.HERE/name
    for name in oracle.COMPOSITION_PINS:
        source_paths['tests/r03_composition/'+name]=ROOT/'tests/r03_composition'/name
    initial={name:digest(path) for name,path in sorted(source_paths.items())}
    (out/'build-identity.json').write_bytes(identity_path.read_bytes())
    (out/'source-start.json').write_text(json.dumps(initial,indent=2)+'\n')
    matrix=samples(oracle,args.scan)
    if args.only:
        matrix=[row for row in matrix if row[0]==args.only]
        assert matrix, 'Q_SCAN_NAMED_CASE_MISSING'
    command={'cwd':str(ROOT),'argv':[sys.executable,*sys.argv],
             'native_argv':[str(bridge)],'binary_sha256':binary_sha,
             'build_identity_sha256':digest(identity_path),'started_unix':time.time(),
             'policies':dict(seam_retreat='none',r_butt=False,mark_mode='fixed_jig',opening_rule='g_research')}
    (out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
    records=[]
    started=time.monotonic()
    with (out/'records.jsonl').open('w') as rows, gzip.open(out/'native-receipts.jsonl.gz','wt',encoding='utf-8') as raw:
        for i,(name,case) in enumerate(matrix):
            test=cls('test_Y101_committed_anchors_all_members_material_and_sources')
            record={'name':name,'input':case}
            try:
                test.setUp()
                result=test.compare_case(case)
                native=result['native']
                record.update(status='pass',oracle_status=result['oracle_status'],
                    oracle_diagnostics=result['diagnostics'],independent_failures=result['checker'],
                    native_stage=result.get('native_stage','framing-template'),native_ok=bool(native.get('ok')),
                    native_code=native.get('code'),oracle_to_native_ids=result['oracle_to_native_ids'],
                    ordered_all_members_checked=bool(native.get('ok')),
                    committed_material_and_sources_checked=bool(native.get('ok')),
                    rejection_zero_writes_checked=not native.get('ok'))
                if native.get('ok'):
                    assert result['oracle_status']=='geometry_ok' and not result['diagnostics'] and not result['checker']
            except AssertionError as error:
                record.update(status='difference',failure=str(error),traceback=traceback.format_exc())
            except Exception as error:
                record.update(status='blocked',failure=str(error),traceback=traceback.format_exc())
            finally:
                receipts=getattr(getattr(test,'session',None),'receipts',[])
                raw.write(json.dumps({'name':name,'native_argv':[str(bridge)],'receipts':receipts},
                                     ensure_ascii=False,separators=(',',':'),default=exact)+'\n')
                test.doCleanups()
            rows.write(json.dumps(record,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=exact)+'\n')
            rows.flush()
            records.append(record)
            if (i+1)%25==0 or i+1==len(matrix):
                print(json.dumps({'completed':i+1,'cases':len(matrix),'differences':sum(r['status']=='difference' for r in records),
                                  'blocked':sum(r['status']=='blocked' for r in records)}),flush=True)
    final={name:digest(path) for name,path in sorted(source_paths.items())}
    (out/'source-end.json').write_text(json.dumps(final,indent=2)+'\n')
    stable=initial==final and binary_sha==digest(bridge) and digest(out/'build-identity.json')==digest(identity_path)
    summary=dict(schema='r03-q-native-z2-scan/1',cases=len(records),
        accepted=sum(r.get('native_ok',False) for r in records),
        refused=sum(r.get('native_ok') is False for r in records),
        differences=sum(r['status']=='difference' for r in records),blocked=sum(r['status']=='blocked' for r in records),
        source_stable=stable,binary_sha256=binary_sha,source_files=initial,
        source_hash_kind='raw-bytes-sha256',registry_source_hash_kind='CRLF-to-LF-sha256',
        registry_fingerprint=fingerprint,registry_source_files=normalized_sources,registry_compile_identity=compile_identity,
        command=command,seconds=round(time.monotonic()-started,3),
        artifacts={name:dict(bytes=(out/name).stat().st_size,sha256=digest(out/name)) for name in
                   ('records.jsonl','native-receipts.jsonl.gz','source-start.json','source-end.json','build-identity.json','command.json')})
    summary['exit']=0 if not summary['differences'] and not summary['blocked'] and stable else 1
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('source_files','command','artifacts')}))
    return summary['exit']


if __name__=='__main__':
    raise SystemExit(main())
