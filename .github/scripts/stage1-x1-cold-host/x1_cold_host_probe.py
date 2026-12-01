"""獨立診斷：原 X1 seed 的派生宿主有既存角材時，冷開原生預覽應精確拒絕。"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path.cwd()))
from tests.test_x1_existing_fill import ExistingFillHandoff, BridgeSession

out=Path(os.environ['X1_PROBE_OUT'])
out.mkdir(parents=True,exist_ok=True)
def record(name,obj):
    (out/(name+'.json')).write_text(json.dumps(obj,sort_keys=True,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def verify(value,marker):
    if not value:
        raise AssertionError(marker)
def host_timbers(ref):
    return [(t['id'],(t.get('geometry') or {}).get('surface')) for t in ref['timbers']]

case=ExistingFillHandoff()
case.setUpClass()
record('binary',{'path':str(case.binary),'sha256':hashlib.sha256(Path(case.binary).read_bytes()).hexdigest()})
case.setUp()
try:
    warm=case.bridge
    logs=[]
    def line(cmd):
        r=warm.command('line '+cmd)
        logs.append({'command':cmd,'response':r})
        record('fixture-commands',logs)
        return r
    case.assertTrue(line('timber 90 20 20 role boundary')['ok'])
    place=line('place 90 on 12 at-face e0 +u +n')
    warm_refs=case.ok('references')
    record('initial-place-refs',warm_refs)
    if not (place.get('ok') and host_timbers(warm_refs)==[(90,12)] and warm_refs['guides']==[]):
        verify(place.get('ok') is False and 'V_DERIVED_TIMBER' in place.get('error','')
               and 'B=20 host h=33 requires B=h and +n' in place['error'], 'X1_ORIGINAL_FIXTURE_I53')
        # I53 要求 B=h。本 seed 的實際配方截面為 27×33，保留同一 id/宿主和 +n 方向。
        case.seed()
        verify(line('timber 90 27 33 role boundary').get('ok'),'X1_LEGAL_SECTION_REQUIRED')
        legal_place=line('place 90 on 12 at-face e0 +u +n')
    else:
        legal_place=place
    if not legal_place.get('ok'):
        # 若 e0 缺少正式端點，向相同原生生成器讀取已驗的無 guide 邊界支持。
        case.seed()
        example=case.accepted()
        case.terminal(example,'confirm')
        example_scene=case.ok('dump')['text']
        (out/'generated-example.scene').write_bytes(example_scene.encode())
        boundary_ids={m[1] for m in re.finditer(r'^timber (\d+) [^\n]* role boundary$',example_scene,re.M)}
        legal=next((m for m in re.finditer(r'^place (\d+) on 12 (at-face [^\n]+)$',example_scene,re.M)
                    if m[1] in boundary_ids and 'guide' not in m[2] and 'spec:' not in m[2]),None)
        verify(legal is not None,'X1_NATIVE_BOUNDARY_REFERENCE_REQUIRED')
        case.seed()
        verify(line('timber 90 27 33 role boundary').get('ok'),'X1_FALLBACK_MEMBER_REQUIRED')
        verify(line('place 90 on 12 '+legal[2]).get('ok'),'X1_FALLBACK_PLACEMENT_REQUIRED')
    warm_refs=case.ok('references')
    record('warm-references',warm_refs)
    verify(host_timbers(warm_refs)==[(90,12)] and warm_refs['guides']==[],'X1_WARM_TIMBER_90_ONLY_HOST_12')
    source=case.ok('dump')['text']
    saved=out/'source.scene'
    saved.write_bytes(source.encode())
    with BridgeSession(case.binary,cwd=case.directory) as cold:
        record('processes',{'warm_pid':warm.process.pid,'cold_pid':cold.process.pid})
        verify(warm.process.pid!=cold.process.pid,'X1_DISTINCT_COLD_PROCESS')
        case.ok('reset',cold)
        case.ok('loadfile '+str(saved),cold)
        case.bridge=cold
        cold_refs=case.ok('references')
        record('cold-references',cold_refs)
        verify(host_timbers(cold_refs)==[(90,12)] and cold_refs['guides']==[],'X1_COLD_TIMBER_90_ONLY_HOST_12')
        before=case.state()
        verify(before[0]==source,'X1_COLD_WORLD_ROUNDTRIP')
        request=case.request()
        record('request',request)
        verify(request['existing']=={'fillId':9,'hostId':12,'gridId':14},'X1_ORIGINAL_EXISTING_REQUEST')
        actual=case.packet('framing-template-preview',request)
        record('preview',actual)
        after=case.state()
        for stage,(dump,revision,newid) in [('before',before),('after',after)]:
            (out/(stage+'.scene')).write_bytes(dump.encode())
            record(stage,{'scene_sha256':hashlib.sha256(dump.encode()).hexdigest(),'revision':revision,'newid':newid})
        verify(before==after,'X1_COLD_TIMBER_ZERO_WRITE')
        verify(actual.get('ok') is False and actual.get('code')=='EXISTING_CONTENT'
               and '已有角材' in actual.get('error','') and 'preview' not in actual,
               'X1_COLD_EXISTING_TIMBER_REJECTION')
        print('X1_COLD_EXISTING_TIMBER_REJECTION pass; X1_COLD_TIMBER_ZERO_WRITE pass; '
              f'host=12 timber=90 guides=0 code={actual["code"]} error={actual["error"]}')
finally:
    case.doCleanups()
