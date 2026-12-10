'use strict';
// Authored identity/census judge, not a formal count or cost receipt.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const ID='P20550',MODULE='geometry-web/canvas_sections/'+ID+'.js';
const ORIGINAL_SHA256='892a4846887e2adbebc88fea351d2bec8c48bec35b1f9b952fc56d1450b7d4ed';
const hash=value=>crypto.createHash('sha256').update(value).digest('hex');
function sources(root){
  assert.ok(fs.existsSync(path.join(root,MODULE)),'R03Q_ID_MODULE');
  assert.ok(!fs.existsSync(path.join(root,'geometry-web/canvas_sections/P2055.js')),'R03Q_ID_OLD_MODULE');
  const file=path.join(root,'geometry-web/cdp_sections.d/'+ID+'.json');
  assert.ok(fs.existsSync(file),'R03Q_ID_FRAGMENT');
  const row=JSON.parse(fs.readFileSync(file,'utf8'));
  assert.equal(row.id,ID,'R03Q_ID_FRAGMENT');
  assert.deepEqual(row.execution,{kind:'module',module:MODULE,export:'default'},'R03Q_ID_FRAGMENT');
  if(row.provenance?.kind==='candidate'){
    assert.equal(row.assertions,0,'R03Q_ID_CANDIDATE_NOT_RECEIPT');
    assert.equal(row.cost,null,'R03Q_ID_CANDIDATE_NOT_RECEIPT');
  }
  const raw=fs.readFileSync(path.join(root,MODULE),'utf8');
  assert.ok(!/\r/.test(raw),'R03Q_ID_LF');
  assert.equal((raw.match(/P20550\b/g)||[]).length,5,'R03Q_ID_PREFIX');
  assert.ok(!/\bP2055\b/.test(raw),'R03Q_ID_PREFIX');
  assert.equal(hash(raw.replaceAll(ID,'P2055')),ORIGINAL_SHA256,'R03Q_ID_ORIGINAL_ASSERTIONS_UNCHANGED');
  const pinFile=path.join(root,'geometry-core/domain-decoupling/product-architecture.d/exclusions/'+MODULE+'.json');
  assert.ok(fs.existsSync(pinFile),'R03Q_ID_EXCLUSION');
  const pin=JSON.parse(fs.readFileSync(pinFile,'utf8'));
  assert.equal(pin.entry.path,MODULE,'R03Q_ID_EXCLUSION');
  assert.equal(pin.entry.hashMode,'lf','R03Q_ID_EXCLUSION');
  assert.equal(pin.entry.sha256,hash(raw),'R03Q_ID_EXCLUSION');
  return {id:ID,module:MODULE,bytes:Buffer.byteLength(raw),sha256:hash(raw),assertionsUnchanged:true};
}
function expected(){
  const rows=['UI_SEED_MODE_AVAILABLE','UI_SEED_ENTRY_UNIQUE','UI_SEED_V2_ORACLE','UI_SEED_PREVIEW_ZERO','UI_SEED_SESSION'];
  const labels=['SOURCES_BLANK','SAVE_INTENT_ONLY','POLICY_AND_INPUTS','G_EVERY_MEMBER','TABLE_EVERY_MEMBER','PREVIEW_ZERO','LAYOUT','CANCEL_ZERO','SAME_CANDIDATE','CONFIRM_ONE_HISTORY','ORDINARY_DEFINITIONS','UNDO_EXACT','REDO_EXACT','SEED_UNCHANGED','CLEANUP_UNDO_EXACT'];
  for(const width of [1400,390]){
    for(const id of ['rectangle','light_clear','large_frame']){
      rows.push(width+' '+id+' NEW_SURFACE_PRESERVES_EXISTING','ENTRY_OPENING_MODE_AVAILABLE','ENTRY_UNIQUE');
      rows.push(...labels.map(label=>width+' '+id+' '+label));
    }
    rows.push('ENTRY_OPENING_MODE_AVAILABLE','ENTRY_UNIQUE',width+' LOADED_CAPABILITY_REJECT');
  }
  rows.push('NO_BROWSER_EXCEPTION');assert.equal(rows.length,120,'R03Q_CENSUS_AUTHORED_TOTAL');return rows;
}
function log(text){
  assert.ok(!/^P2055 .*?[✓✗]/m.test(text),'R03Q_CENSUS_OLD_PREFIX');
  const lines=text.split(/\r?\n/),verdicts=lines.filter(line=>/^P20550 .*?[✓✗]/.test(line));
  assert.ok(verdicts.every(line=>line.includes('✓')&&!line.includes('✗')),'R03Q_CENSUS_RED');
  assert.deepEqual(verdicts.map(line=>line.slice(7,line.indexOf('✓')).trim()),expected(),'R03Q_CENSUS_NAMES_ORDER');
  const resultLines=lines.filter(line=>line.startsWith('CDP_RESULT '));
  assert.equal(resultLines.length,1,'R03Q_CENSUS_RESULT');
  const result=JSON.parse(resultLines[0].slice(11));
  assert.equal(result.completed,true,'R03Q_CENSUS_COMPLETED');
  assert.equal(result.failedAssertions,0,'R03Q_CENSUS_FAILED');
  assert.equal(result.passedAssertions,120,'R03Q_CENSUS_COUNT');
  assert.deepEqual(result.sectionOrder,[ID],'R03Q_CENSUS_OWNER');
  assert.deepEqual(result.sections,{[ID]:120},'R03Q_CENSUS_OWNER');
  return {id:ID,passedAssertions:120,failedAssertions:0,scope:result.scope,acceptance:false};
}
module.exports={sources,expected,log};
if(require.main===module){
  const root=process.argv[2]||path.resolve(__dirname,'../..');
  const result=process.argv[3]?log(fs.readFileSync(process.argv[3],'utf8')):sources(root);
  console.log('R03Q_IDENTITY '+JSON.stringify(result));
}
