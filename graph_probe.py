"""Cloud-only, direct native comparison matching the source and selection of P5353."""
from pathlib import Path
import os, sys, subprocess, json

root=Path.cwd()
sys.path[:0]=[str(root / d) for d in ('tests', 'geometry-web', 'geometry-core', '.')]
from test_framing_template import FramingTemplateHarness
import space_modeling, model_update

bridge=os.environ['GEOMETRY_TEST_BRIDGE']
base=os.environ['GEOMETRY_MODEL_BASE']
FramingTemplateHarness.setUpClass()
case=FramingTemplateHarness()
case.setUp()
try:
    projection=dict(kind='space-boundary-plan',view='top',region='interior',wallSide='outside')
    old=dict(mode='plan',base_scene=case.ok('dump-deidentified')['text'],placement_id=1,obstacles=[],
             settings=dict(bottom=0,height=3000,edges=[0,1,2,3],floor='boundary',ceiling='boundary',holes='none',wall_thickness=100))
    confirmed=case.terminal(case.accepted())
    assert confirmed['ok'],confirmed
    scene=case.ok('dump-deidentified')['text']
    ids=sorted(t['id'] for t in case.ok('references')['timbers'])
    assert ids==list(range(1,34)),ids
    print('H3_PROBE',len(scene),len(ids),flush=True)

    import tempfile
    with tempfile.TemporaryDirectory() as scratch:
        inp=Path(scratch)/'input.scene'
        inp.write_text(scene)
        graph=json.loads(subprocess.check_output([bridge],input=('source-inspect-file '+str(inp)+'\n').encode(),cwd=scratch))
        keys={n['key'] for n in graph['nodes']}
        print('NODES',len(keys),sorted(keys),flush=True)
        missing=[e for e in graph['edges'] if e.get('from') not in keys or e.get('to') not in keys]
        print('EDGES',len(graph['edges']),len(missing),missing[:12],flush=True)
        print('EARLY DEFINITIONS',[s[:180] for s in scene.splitlines() if any(s.startswith(x) for x in ('timber ','guide ','grid ','place ','derived '))][:12],flush=True)
    result=space_modeling.preview(old,base_executable=base)
    record=dict(id='h3-diagnosis',name='面 1空間',created_at='2026-12-12T00:00:00Z',
                source=dict(kind='scene',placement_id=1,boundary_id=1,scene_hash=result['source_sha256'],projection=projection),
                input=old,result=result)
    selection=dict(placement_id=1,boundary_id=1,edges=[0,1,2,3],obstacles=[],timbers=[dict(kind='timber',id=i) for i in ids],
                   profile_runs=[],projection=projection)
    data=dict(record=record,current_scene=scene,selection=selection)
    try:
        candidate=model_update.prepare_update(data,base_executable=base,bridge_executable=bridge)
    except model_update.ModelError as e:
        print('H3_PROBE_REJECT',e.code,e.message,e.path,str(e.diagnostics)[:1500],flush=True)
        raise
    print('H3_PROBE_ACCEPT',candidate['record']['result']['summary']['timber_count'],flush=True)
    subprocess.run(['node','-e',"""const record=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
      require('./geometry-web/project-store.js').validateSpaceModel(record);
      console.log('H3_PROBE_PROJECT_VALID');"""],input=json.dumps(candidate['record']).encode(),check=True)
finally:
    case.doCleanups()
