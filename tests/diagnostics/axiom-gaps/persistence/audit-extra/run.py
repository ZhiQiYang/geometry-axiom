#!/usr/bin/env python3
"""Read-only source audit: actual one-line mutants against existing tests only."""
from pathlib import Path
import hashlib, json, os, re, subprocess, sys
HERE=Path(__file__).resolve().parent
PARENT=HERE.parent
ROOT=HERE.parents[4]
sys.path.insert(0,str(PARENT))
from probe_candidates import run

ENG=['tests/test_engineering_project_store.js','tests/test_assembly_main_integration.js','tests/test_evidence_stack_merge.js']
ASM=['tests/test_assembly_project_store.js','tests/test_assembly_workspace.js','tests/test_assembly_main_integration.js']
FT=['tests/test_framing_recipe_project_store.js','tests/test_framing_template_session.js','tests/test_framing_beam_session.js','tests/test_framing_template_browser_scope.js']

def case(id,clause,file,old,new,reason,tests,witness):
 return dict(id=id,clause=clause,file=file,old=old,new=new,reason=reason,tests=tests,expected_witness=witness)

CASES=[
 case('E01','D56','geometry-web/project-store.js',
  'if (new TextEncoder().encode(JSON.stringify(record)).length > 256 * 1024) fail("單份工程規格草稿超過 256 KB。");',
  'if (new TextEncoder().encode(JSON.stringify(record)).length > 256 * 1024) fail("單份工程規格草稿超過 256 KB。"); for (const key of Object.keys(record.data)) { const v=record.data[key]; if(typeof v === "string" && v.trim() && Number.isFinite(Number(v))) record.data[key]=String(Number(v)); }',
  '工程原始文字被數字正規化（例如 6.00 變成 6），違反原樣保存。',ENG,
  'unfinished drafts persist exact form values separately from published definitions'),
 case('E02','I36','geometry-web/project-store.js',
  'if (!m.engineeringDrafts?.records.length) delete m.engineeringDrafts;',
  'if (m.engineeringDrafts) m.engineeringDrafts = {...m.engineeringDrafts, records:m.engineeringDrafts.records.map(record=>({...record,data:{}}))};',
  '完整專案保存時工程草稿原始輸入被丟棄，只留下空 data。',ENG,
  'unfinished drafts persist exact form values separately from published definitions'),
 case('E03','I41','geometry-web/project-store.js',
  'this.frame.context.assemblyDrafts = copy(frame.assemblyDrafts || []);',
  'this.frame.context.assemblyDrafts = [];',
  '還原專案歷史時丟棄獨立編輯區的組構草稿。',ASM,
  'assembly drafts and native confirmation share undo and redo without losing incomplete edits'),
 case('E04','D⟨FT1⟩','geometry-web/framing-recipes.js',
  'defaults:clone(defaults),preference:clone(preference)',
  'defaults:clone(DEFAULTS),preference:clone(preference)',
  '建立配方時忽略使用者明示字面預設，改保存模板內建預設。',FT,
  None),
 case('E05','I⟨FT1⟩','geometry-web/framing-template-session.js',
  'p.supportComplete===true&&Array.isArray(p.support)',
  'true&&Array.isArray(p.support)',
  '真 Session 的完整性守門略過 supportComplete，可能把部分候選當作可確認。',FT,
  'FT_H20 missing definition chain, changed source or incomplete support cannot be confirmed'),
 case('E06','R⟨FT1⟩','geometry-web/framing-recipes.js',
  'if(known&&r.template.policyFingerprint!==known.policyFingerprint)',
  'if(false)',
  '已知模板版本的 policyFingerprint 不符仍准載入。',FT,
  'FT_H03 known policy mismatch rejects; unknown generator is preserved readonly'),
]

def main():
 selected=set(sys.argv[1:]);cache={};results=[]
 axiom=(ROOT/'公理層.md').read_bytes().replace(b'\r\n',b'\n')
 for original in CASES:
  if selected and original['id'] not in selected: continue
  c=dict(original);out=HERE/c['id'];out.mkdir(exist_ok=True)
  raw=(ROOT/c['file']).read_bytes();s=raw.decode()
  assert s.count(c['old'])==1,(c['id'],s.count(c['old']))
  c.update(source_sha256=hashlib.sha256(raw).hexdigest(),mutant_sha256=hashlib.sha256(s.replace(c['old'],c['new']).encode()).hexdigest(),line=s[:s.index(c['old'])].count('\n')+1,
   axiom_lf_line=next((i for i,l in enumerate(axiom.decode().splitlines(),1) if re.match(r'^(?:\*\*)?'+re.escape(c['clause'])+r'\s',l)),None),axiom_normalized_sha256=hashlib.sha256(axiom).hexdigest(),
   baseline_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
   existing_suite_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in c['tests']},
   scope_note='Only recorded existing Node suites are covered. Engineering suite has two explicit real-native environment skips; those are not counted as verified. Session tests use controlled transport; native generator completeness is not claimed.')
  spec=out/'mutation.json';spec.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n')
  cmd=['node','--test',*c['tests']];key=tuple(c['tests'])
  if key not in cache:cache[key]=(run('existing-baseline',cmd,out,os.environ.copy()),out)
  b,bd=cache[key];c['existing_baseline']={**b,'directory':str(bd.relative_to(HERE))}
  env=dict(os.environ,AXIOM_GAP_ROOT=str(ROOT),AXIOM_GAP_MUTANT=str(spec))
  c['existing_mutant']=run('existing-mutant',['node','--require',str(PARENT/'load_mutant.cjs'),*cmd[1:]],out,env)
  c['existing_restored']=run('existing-restored',cmd,out,os.environ.copy())
  log=(out/'existing-mutant.stdout').read_text()+(out/'existing-mutant.stderr').read_text()
  c['mutation_executed']=any((tag+' '+c['id']+' '+c['file']+' '+c['mutant_sha256']) in log for tag in ['MUTATION_LOADED','MUTATION_READ'])
  c['assertion_red']='AssertionError' in log and (c['expected_witness'] is None or c['expected_witness'] in log)
  c['product_source_unchanged']=(ROOT/c['file']).read_bytes()==raw
  green=b['returncode']==0 and c['existing_restored']['returncode']==0 and c['mutation_executed'] and c['product_source_unchanged']
  c['status']='survived_existing' if green and c['existing_mutant']['returncode']==0 else 'killed_existing' if green and c['existing_mutant']['returncode']==1 and c['assertion_red'] else 'inconclusive'
  for key in ['existing_baseline','existing_mutant','existing_restored']:
   d=HERE/c[key].get('directory',c['id']);combined=(d/c[key]['stdout']).read_text()+(d/c[key]['stderr']).read_text()
   c[key]['counts']={name:int(v) for name,v in re.findall(r'(tests|pass|fail|skipped) (\d+)',combined)}
  if c['id']=='E04':
   command=['node','-e',"const F=require('./geometry-web/framing-recipes.js');const r=F.create('probe','自訂板寬',{...F.DEFAULTS,panelWidth:1000});console.log(JSON.stringify({suppliedPanelWidth:1000,savedPanelWidth:r.defaults.panelWidth,recipe:r}));"]
   for label,actual,environment in [('semantic-baseline',command,os.environ.copy()),('semantic-mutant',['node','--require',str(PARENT/'load_mutant.cjs'),*command[1:]],env)]:
    c[label.replace('-','_')]={**run(label,actual,out,environment),'purpose':'Diagnostic value observation only; not a new regression test or acceptance gate.'}
  spec.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n');results.append(c)
  print(c['id'],c['clause'],c['status'],b['returncode'],c['existing_mutant']['returncode'],c['existing_restored']['returncode'],flush=True)
 records=[json.loads((HERE/c['id']/'mutation.json').read_text()) for c in CASES if (HERE/c['id']/'mutation.json').exists()]
 (HERE/'results.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':main()
