#!/usr/bin/env python3
"""Five named 0/1/0 withdrawals for R03 beam-low S1."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
CASES=(
 ('R03_BEAM_LOW_WITHDRAW_CONTACT','geometry-templates/woodworking/native/flat_ceiling_beam.h','if(normal[0]>top)return','if(normal[0]>=top)return',['python','tests/test_r03_beam_low_native.py'],'R03_BEAM_LOW_NATIVE_ONE_MM_SCAN'),
 ('R03_BEAM_LOW_WITHDRAW_PLAN','geometry-templates/woodworking/native/flat_ceiling_beam.h','for(int i=0;i<4;++i)if(projected[i]!=bounds[i])','if(projected[0]!=bounds[0])',['python','tests/test_r03_beam_low_native.py'],'R03_BEAM_LOW_NATIVE_ONE_MM_SCAN'),
 ('R03_BEAM_LOW_WITHDRAW_REQUIRED_BEAM','geometry-web/framing-template-session.js','cfg.beamLow&&refs.length!==1','cfg.beamLow&&refs.length>1',['node','tests/test_framing_beam_low_session.js'],'R03_BEAM_LOW_EMPTY_BEAM_REJECTED'),
 ('R03_BEAM_LOW_WITHDRAW_RELATION','geometry-web/framing-template-session.js',"beam.relation==='soffit-contact'","true",['node','tests/test_framing_beam_low_session.js'],'R03_BEAM_LOW_RELATION_PIN'),
 ('R03_BEAM_LOW_WITHDRAW_TRANSPORT_PAIR','geometry-web/framing_template_transport.py',"or type(template['version']) is not int", "or template['id'] != 'flat-ceiling' or type(template['version']) is not int",['python','tests/test_r03_beam_low_transport.py'],'R03_BEAM_LOW_TRANSPORT_PAIR'),
)
def sha(data):return hashlib.sha256(data).hexdigest()
def run(root,command):
 env={**os.environ,'GEOMETRY_R03_BEAM_LOW_ROOT':str(root),'PYTHONPATH':str(root)}
 actual=[sys.executable if command[0]=='python' else 'node']+command[1:]
 if actual[0]=='node': actual.insert(1,'--test')
 p=subprocess.run(actual,cwd=root,env=env,capture_output=True,text=True,timeout=60)
 return {'exit':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
 a.out.mkdir(parents=True,exist_ok=False);report={'schema':'r03-beam-low-withdrawals/1','rows':[],'ok':False}
 with tempfile.TemporaryDirectory(prefix='r03-beam-low-withdrawals-') as td:
  copy=Path(td)/'repo';shutil.copytree(a.root,copy)
  for name,path,before,after,command,marker in CASES:
   target=copy/path;original=target.read_bytes();text=original.decode()
   if text.count(before)!=1: raise RuntimeError(f'{name}: anchor count {text.count(before)}')
   baseline=run(copy,command)
   target.write_text(text.replace(before,after,1),encoding='utf-8',newline='\n')
   mutant=run(copy,command)
   target.write_bytes(original);restored=run(copy,command)
   combined=mutant['stdout']+mutant['stderr']
   row={'name':name,'path':path,'beforeSha256':sha(original),'mutantSha256':sha(target.read_bytes() if False else text.replace(before,after,1).encode()),
        'exitSequence':[baseline['exit'],mutant['exit'],restored['exit']],'marker':marker,'markerSeen':marker in combined,'restoredBytesEqual':target.read_bytes()==original}
   row['ok']=row['exitSequence']==[0,1,0] and row['markerSeen'] and row['restoredBytesEqual']
   (a.out/(name+'.log')).write_text('BASELINE\n'+baseline['stdout']+baseline['stderr']+'\nMUTANT\n'+combined+'\nRESTORED\n'+restored['stdout']+restored['stderr'],encoding='utf-8')
   report['rows'].append(row)
 report['ok']=all(r['ok'] for r in report['rows'])
 (a.out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'ok':report['ok'],'rows':[{k:r[k] for k in ('name','exitSequence','markerSeen','restoredBytesEqual')} for r in report['rows']]},ensure_ascii=False))
 return 0 if report['ok'] else 1
if __name__=='__main__':raise SystemExit(main())
