'use strict';
// Pure negative controls. Use the two planned positions with no browser result,
// so every invocation must be rejected. Never write or import a receipt.
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const R=require('../../geometry-web/canvas_registry.js');
const S=require('../helpers/canvas_shards.js');
const root=path.resolve(__dirname,'../..');
const id='P5355',key='GEOMETRY_CANVAS_PLACEMENT_CANDIDATE';
assert.equal(process.env[key],undefined);
const scratch=fs.mkdtempSync(path.join(os.tmpdir(),'slot-census-control-'));
let checked=0;
try{
  for(const unit of [1,2]){
    const file=path.join(scratch,'candidate-'+unit+'.json');
    const candidate=R.placementCandidate(root,id,unit,file);
    process.env[key]=fs.realpathSync(file);
    const original=S.loadPlan(root);
    delete process.env[key];
    assert.equal(original.golden.sections.P420,187);
    assert.equal(original.golden.sections.P353,355);
    assert.equal(original.numericPlan.shards[unit-1].sections.includes(id),true);
    for(const mode of ['full','shard1','shard2']){
      const later=mode==='full'?'R386_CANVAS_SLOT_FULL_RESULT':'CANVAS_FAKE_SUMMARY';
      function stop(test,modify,expected){
        const plan=structuredClone(original);
        modify(plan.golden.sections);
        plan.golden.total=Object.values(plan.golden.sections).reduce((n,v)=>n+(Number.isSafeInteger(v)?v:0),0);
        delete plan.sha256;plan.sha256=R.sha(R.stable(plan));
        const url='http://127.0.0.1:18839/',digest=R.sha(R.encode(candidate));
        const receipt={...candidate,schema:'geometry-canvas-slot-capture/1',mode,slot:unit,
          execution_sha:candidate.sourceSha,plan_sha256:plan.sha256,candidate_sha256:digest,
          capture_verified:true,acceptance:false,process_exit:0,runtime_exit:0,runtime_fresh:true,
          command:['node','geometry-web/cdp_test.js'],
          runtime_command:['<python>','-B','geometry-web/runtime_version.py','--probe','18839'],
          environment:{GEOMETRY_TEST_URL:url,GEOMETRY_FEEDBACK_DIR:scratch,GEOMETRY_CDP_SHARD:mode==='full'?null:mode.slice(-1)+'/2'}};
        // Deliberately omit the result schema, success and shard journal. This
        // distinguishes a census failure from the subsequent real evidence gate.
        const result={scope:{acceptance:false,placementCandidateSha256:digest,url,feedbackDirectory:scratch}};
        let observed='UNEXPECTED_ACCEPTANCE';
        try{R.verifySlotRun({receipt,plan,candidate,result},root);}
        catch(error){if(!error.code)throw error;observed=error.code;}
        console.log('SLOT_CONTROL',test,unit,mode,observed);
        assert.equal(observed,expected,'R550_SLOT_CENSUS_'+test);
        checked++;
      }
      const reject='R386_CANVAS_SLOT_PROVEN_COUNT';
      stop('CURRENT',()=>{},later);
      for(const value of [124,186,188,0,'187'])stop('BAD_'+typeof value+'_'+value,x=>{x.P420=value;},reject);
      stop('MISSING',x=>{delete x.P420;},reject);
      stop('P353',x=>{x.P353--;},reject);
      stop('MOVED_COUNT',x=>{x.P420--;x.P353++;},reject);
      stop('OTHER_LEGACY',x=>{x.P88++;},reject);
      stop('MODULE',x=>{x[id]--;},reject);
    }
  }
  assert.equal(checked,66);
  console.log(JSON.stringify({checked,browserExecuted:false,formalAcceptance:false}));
}finally{
  delete process.env[key];
  for(const n of [1,2]){const file=path.join(scratch,'candidate-'+n+'.json');if(fs.existsSync(file))fs.unlinkSync(file);}
  fs.rmdirSync(scratch);
}
