"""Exact-source replay of the 32 PR549 I63c withdrawals.

Each original Node test runs against baseline, one product variant, and exact
restoration. The existing N1 structured reporter and strict AssertionError judge
are reused. --tests-ref supplies historical test bytes without changing source.
Non-assertion reds are recorded and fail this diagnostic; they never count as
named kills. This does not replace CI/Canvas/native evidence.
"""
from pathlib import Path
import argparse, json, os, subprocess, tempfile
import r13_n1_mutations as judge

ROOT = Path(__file__).resolve().parents[2]
D='geometry-web/reconstruction-data.js'; S='geometry-web/project-store.js'
F='geometry-web/feature-attachments.js'; U='geometry-web/reconstruction-workspace.js'
DATA='tests/test_r13_reconstruction.js'; STORE='tests/test_r13_rc_store.js'
RC='tests/test_r13_rc_data.js'; UI='tests/test_r13_reconstruction_ui.js'
ROW='R13_I63C_ROW_RELATIONS '; SCOPE='R13_I63C_SCOPE '
ADOPT='R13_I63C_ADOPTED_ROWS '; CAP='R13_I63C_ONE_CAPABILITY '

def fault(name,target,before,after,test,pattern,marker):
    return dict(name=name,target=target,before=before,after=after,test=test,pattern=pattern,marker=marker)

FAULTS=[
    fault('R13_E1_DERIVED_UNIT_DEMANDED',D,
        'const targetField=record.fields[field];assertDatum(targetField,field);',
        "const targetField=record.fields[field];if(targetField.unit===null)fail('R13_DERIVED_UNIT','withdrawal');assertDatum(targetField,field);",
        DATA,'R13_E1_UNITS ','R13_E1_DERIVED_UNIT_OPTIONAL'),
    fault('I63C_EXTRA_RC_EXPORT',D,'Object.freeze({KIND,SCHEMA,CAPABILITY,KINDS,',
        "Object.freeze({KIND,SCHEMA,CAPABILITY,RC_CAPABILITY:'reconstruction-rc-data/1',KINDS,",
        STORE,CAP,'R13_I63C_NO_SECOND_CAPABILITY_EXPORT'),
    fault('I63C_EXTRA_RC_ATTACHMENT_CAPABILITY',F,
        'record.kind === Reconstruction.KIND ? [Reconstruction.CAPABILITY] :',
        "record.kind === Reconstruction.KIND ? [Reconstruction.CAPABILITY,'reconstruction-rc-data/1'] :",
        STORE,CAP,'R13_I63C_RC_SAME_CAPABILITY'),
    fault('I63C_EXTRA_RC_READER_CAPABILITY',S,
        'CASE_CAPABILITY, RECONSTRUCTION_CAPABILITY, ...carrierReaderCapabilities()];',
        "CASE_CAPABILITY, RECONSTRUCTION_CAPABILITY, 'reconstruction-rc-data/1', ...carrierReaderCapabilities()];",
        STORE,CAP,'R13_I63C_READER_NO_SECOND_CAPABILITY'),
    fault('I63C_RC_FORMAT_22_RESTORED',S,
        'const FORMAT_POLICIES=Object.freeze(Object.fromEntries([',
        "const FORMAT_POLICIES=Object.freeze(Object.fromEntries([['geometry-canvas/22',policy(true,true,true)],",
        STORE,CAP,'R13_I63C_NO_SECOND_FORMAT'),
    fault('I63C_SCOPE_SINGLE_ROW_RESTORED',D,'MAX_SCOPE=256;','MAX_SCOPE=1;',
        DATA,SCOPE,'R13_I63C_SCOPE_TWO_ACCEPTED'),
    fault('I63C_SCOPE_MAX_257',D,'MAX_SCOPE=256;','MAX_SCOPE=257;',
        DATA,SCOPE,'R13_I63C_SCOPE_257_REJECTED'),
    fault('I63C_SCOPE_DUPLICATE_ALLOWED',D,'||listed.has(scope.recordId)','',
        DATA,SCOPE,'R13_I63C_SCOPE_CLOSED_SHAPE'),
    fault('I63C_OMITTED_REASON_OPENED',D,'||!OMIT_REASONS.includes(scope.reason)','',
        DATA,SCOPE,'R13_I63C_SCOPE_CLOSED_SHAPE'),
    fault('I63C_OMITTED_MARK_NOT_RETAINED',D,
        'if(scope.recordId===action.id)scope.missing=true;',
        "if(scope.recordId===action.id&&scope.disposition==='adopted')scope.missing=true;",
        DATA,SCOPE,'R13_I63C_OMITTED_ROW_MISSING_MARK'),
    fault('I63C_DUPLICATE_MODEL_SUPPLIER_ALLOWED',D,
        "if(supplied.has(use.setting))fail('R13_REVIEW_USE','同一模型欄位不得由兩筆紀錄宣稱供值。');",
        '/* withdrawal: duplicate supplier accepted */',DATA,SCOPE,'R13_I63C_ONE_SUPPLIER_PER_FIELD'),
    fault('I63C_SPLIT_SUPPLY_REQUIRES_BOTH_FIELDS',D,'function adoptedRow(record,fields){',
        "function adoptedRow(record,fields){if(fields.length&&(!fields.includes('bottom')||!fields.includes('height')))fail('R13_PLAN_CONFIRMATION','withdrawal');",
        DATA,ADOPT,'R13_I63C_SPLIT_SUPPLY_ACCEPTED'),
    fault('I63C_SOURCE_ONLY_COUNTS_COMPLETE',D,
        "if(!supplied.has('bottom')||!supplied.has('height'))reviewed=false;",
        "if(!supplied.has('bottom')||!supplied.has('height')){/* withdrawal */}",
        DATA,ADOPT,'R13_I63C_SOURCE_ONLY_ACCEPTED'),
    fault('G1_LOW_TOP_IGNORED',D,'return values[0]+values[1]!==values[2];',
        'return values[0]+values[1]<values[2];',DATA,ROW,'R13_I63C_LOW_TOP_CONTRADICTION_LISTED'),
    fault('G1_READER_CHECKS_ONLY_TOP_BASIS',D,
        "if(!['bottom','top'].every(key=>record.fields[key].basis.kind==='world-z'))return false;",
        "if(record.fields.top.basis.kind!=='world-z')return false;",
        DATA,ROW,'R13_I63C_UNKNOWN_BOTTOM_BASIS_NOT_SUBTRACTED'),
    fault('G1_OMITTED_ROOM_KIND_IGNORED',U,
        "(scope.snapshot?.kind||value.records.find(item=>item.id===scope.recordId)?.kind)==='room-height'",
        "scope.snapshot?.kind==='room-height'",UI,ROW,'R13_I63C_STALE_NOUN_OMITTED_ROOM_ROW'),
    fault('G2_READER_UNKNOWN_EQUAL_BASES_SUBTRACTED',D,
        "if(!['bottom','top'].every(key=>record.fields[key].basis.kind==='world-z'))return false;",
        'if(record.fields.bottom.basis.kind!==record.fields.top.basis.kind)return false;',
        DATA,ROW,'R13_I63C_BOTH_UNKNOWN_BASES_NOT_SUBTRACTED'),
    fault('G2_PLUS_ONE_MM_IGNORED',D,'return values[0]+values[1]!==values[2];',
        'return values[0]+values[1]!==values[2]&&values[2]-values[0]-values[1]!==1n;',
        DATA,ROW,'R13_I63C_ONE_MM_CONTRADICTION_LISTED_2701'),
    fault('G2_MINUS_ONE_MM_IGNORED',D,'return values[0]+values[1]!==values[2];',
        'return values[0]+values[1]!==values[2]&&values[2]-values[0]-values[1]!==-1n;',
        DATA,ROW,'R13_I63C_ONE_MM_CONTRADICTION_LISTED_2699'),
]

# Scope a basis withdrawal to one caller so a different earlier branch cannot
# obscure whether the intended writer/reader/RC entry point is actually tested.
def wrong_basis(keys):
    return '{...record,fields:{...record.fields,'+','.join(
        key+':{...record.fields.'+key+",basis:{kind:'world-z'}}" for key in keys)+'}}'

def reader_fault(name,field,keys,marker,equal=False):
    condition='fields.length===1&&fields[0]==='+repr(field)
    if equal:condition+='&&record.fields.bottom.basis.kind===record.fields.top.basis.kind'
    return fault(name,D,'if(related)relationCheck(record);',
        'if(related)relationCheck('+condition+'?'+wrong_basis(keys)+':record);',DATA,ROW,marker)

FAULTS += [
    reader_fault('G2_HEIGHT_SUPPLY_IGNORES_BOTTOM_BASIS','height',['bottom'],
        'R13_I63C_HEIGHT_SUPPLY_UNKNOWN_BOTTOM_BASIS_NOT_SUBTRACTED'),
    reader_fault('G3_HEIGHT_SUPPLY_IGNORES_TOP_BASIS','height',['top'],
        'R13_I63C_HEIGHT_SUPPLY_UNKNOWN_TOP_BASIS_NOT_SUBTRACTED'),
    reader_fault('G3_HEIGHT_SUPPLY_EQUAL_UNKNOWN_BASES','height',['bottom','top'],
        'R13_I63C_HEIGHT_SUPPLY_BOTH_UNKNOWN_BASES_NOT_SUBTRACTED',equal=True),
]

def writer_fault(name,keys,marker,equal=False):
    before="if(record.kind!=='room-height')fail('R13_ROOM_ONLY','RC 待補資料沒有正式採用或房間建模入口。');\n    relationCheck(record);"
    argument=wrong_basis(keys)
    if equal:argument='record.fields.bottom.basis.kind===record.fields.top.basis.kind?'+argument+':record'
    return fault(name,D,before,before.replace('relationCheck(record)','relationCheck('+argument+')'),DATA,ROW,marker)

FAULTS += [
    writer_fault('G3_WRITER_IGNORES_TOP_BASIS',['top'],
        'R13_I63C_WRITER_UNKNOWN_TOP_MISMATCH_NOT_SUBTRACTED'),
    reader_fault('G4_BOTTOM_SUPPLY_IGNORES_TOP_BASIS','bottom',['top'],
        'R13_I63C_BOTTOM_SUPPLY_UNKNOWN_TOP_BASIS_NOT_SUBTRACTED'),
    writer_fault('G4_WRITER_EQUAL_UNKNOWN_BASES',['bottom','top'],
        'R13_I63C_WRITER_BOTH_UNKNOWN_MISMATCH_IS_BASIS_ERROR',equal=True),
    writer_fault('G5_WRITER_IGNORES_BOTTOM_BASIS',['bottom'],
        'R13_I63C_WRITER_UNKNOWN_BOTTOM_MISMATCH_IS_BASIS_ERROR'),
]
for kind in ['column','beam']:
    for prefix,suffix,keys,mark,equal in [
        ('G4','IGNORES_TOP_BASIS',['top'],'TOP',False),
        ('G4','EQUAL_UNKNOWN_BASES',['bottom','top'],'BOTTOM_TOP',True),
        ('G5','IGNORES_BOTTOM_BASIS',['bottom'],'BOTTOM',False),
    ]:
        before="if(!RC_FIELDS[record.kind])fail('R13_RC_ONLY','研究障礙只接明選 RC 柱或樑資料。');\n    relationCheck(record);"
        argument=wrong_basis(keys)
        if equal:argument='record.fields.bottom.basis.kind===record.fields.top.basis.kind?'+argument+':record'
        FAULTS.append(fault(prefix+'_'+kind.upper()+'_'+suffix,D,before,
            before.replace('relationCheck(record)','relationCheck('+argument+')'),
            RC,'R13_N1_D05 rc-'+kind+' ','R13_N1_UNKNOWN_'+mark+'_BASIS_CONFLICT_NOT_SUBTRACTED'))

FORMER_ERRORS={
    'I63C_SOURCE_ONLY_COUNTS_COMPLETE','G1_LOW_TOP_IGNORED',
    'G1_READER_CHECKS_ONLY_TOP_BASIS','G2_READER_UNKNOWN_EQUAL_BASES_SUBTRACTED',
    'G2_PLUS_ONE_MM_IGNORED','G2_MINUS_ONE_MM_IGNORED',
    'G2_HEIGHT_SUPPLY_IGNORES_BOTTOM_BASIS','G3_HEIGHT_SUPPLY_IGNORES_TOP_BASIS',
    'G3_HEIGHT_SUPPLY_EQUAL_UNKNOWN_BASES','G3_WRITER_IGNORES_TOP_BASIS',
    'G4_BOTTOM_SUPPLY_IGNORES_TOP_BASIS',
}
HOOK="""const fs=require('node:fs'),Module=require('node:module'),path=require('node:path');
const read=fs.readFileSync,paths=JSON.parse(process.env.R13_VARIANTS),replacements=new Map(Object.entries(paths).map(([p,f])=>[p,read(f)]));
fs.readFileSync=(f,o)=>{const b=typeof f==='string'&&replacements.get(path.resolve(f));return b?(typeof o==='string'||o?.encoding?b.toString(typeof o==='string'?o:o.encoding):Buffer.from(b)):read(f,o);};
const load=Module._extensions['.js'];Module._extensions['.js']=(m,f)=>replacements.has(f)?m._compile(replacements.get(f).toString('utf8'),f):load(m,f);
"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT);p.add_argument('--out',type=Path)
    p.add_argument('--only',choices=[x['name'] for x in FAULTS])
    p.add_argument('--former-errors',action='store_true')
    p.add_argument('--tests-ref',help='read selected test bytes from this Git commit')
    p.add_argument('--self-test',action='store_true');a=p.parse_args()
    assert len(FAULTS)==len({x['name'] for x in FAULTS})==32
    judge.self_test()
    if a.self_test:return 0
    if a.out is None:p.error('--out is required')
    root=a.root.resolve();judge.ROOT=root
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    assert not list(out.iterdir()),'output must be empty'
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    results=[]
    with tempfile.TemporaryDirectory(prefix='r13-i63c-withdrawal-') as temporary:
        td=Path(temporary);hook=td/'hook.cjs';hook.write_text(HOOK)
        for item in FAULTS:
            name=item['name']
            if a.only and name!=a.only or a.former_errors and name not in FORMER_ERRORS:continue
            dest=out/name;dest.mkdir();original=(root/item['target']).read_bytes()
            before=item['before'].encode();after=item['after'].encode()
            assert original.count(before)==1,(name,'anchor',original.count(before))
            mutated=original.replace(before,after,1);variant=td/'variant.js';tests=td/'test.js'
            test_bytes=subprocess.check_output(['git','show',a.tests_ref+':'+item['test']],cwd=root) if a.tests_ref else (root/item['test']).read_bytes()
            tests.write_bytes(test_bytes)
            command=['node','--require',str(hook),'--test','--test-reporter='+str(root/'tests/diagnostics/r13_n1_reporter.cjs'),
                '--test-name-pattern=^'+item['pattern'],item['test']]
            env=os.environ.copy();env['R13_VARIANTS']=json.dumps({str(root/item['target']):str(variant),str(root/item['test']):str(tests)})
            variant.write_bytes(original);b=judge.run(command,env,dest/'before')
            assert judge.green(b),(name,'baseline',b['events'])
            variant.write_bytes(mutated);f=judge.run(command,env,dest/'fault')
            variant.write_bytes(original);r=judge.run(command,env,dest/'restored')
            assert judge.green(r) and (root/item['target']).read_bytes()==original,(name,'restore')
            killed=judge.named_kill(b,f,r,item['marker'])
            failures=[e for e in f['events'] if e['type']=='failure']
            nonassertion=f['exit']==1 and judge.completed(f,False) and len(failures)==1 and failures[0]['error'].get('name')!='AssertionError'
            status='named-kill' if killed else 'non-assertion-red' if nonassertion else 'invalid'
            (dest/'variant.js').write_bytes(mutated);(dest/'test.js').write_bytes(test_bytes)
            results.append(dict(**item,status=status,exits=[b['exit'],f['exit'],r['exit']],
                source_sha256=judge.sha(original),variant_sha256=judge.sha(mutated),
                test_sha256=judge.sha(test_bytes),failures=failures))
            (out/'summary.json').write_text(json.dumps(dict(schema='r13-i63c-withdrawals/1',head=head,
                tests_ref=a.tests_ref,complete=False,mutations=results),ensure_ascii=False,indent=2)+'\n')
            print(name+': '+status,flush=True)
    (out/'summary.json').write_text(json.dumps(dict(schema='r13-i63c-withdrawals/1',head=head,
        tests_ref=a.tests_ref,complete=True,mutations=results),ensure_ascii=False,indent=2)+'\n')
    return int(any(x['status']!='named-kill' for x in results))

if __name__=='__main__':raise SystemExit(main())
