'use strict';
/* Deterministic regression of the audit's scheduling, not a product mock.
 * Run the actual newParameter()/lesson() source against a minimal frame contract.
 * A Promise gate mounts the lesson after the parameter action begins; no sleep,
 * retry, injected product state or relaxed browser assertion is involved.
 * The full audit still exercises the real App/native services at both widths.
 */
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'dom_id_auxiliary_audit.cjs'),'utf8');
function declaration(name,next){
  const start=source.indexOf('async function '+name+'(');
  const end=source.indexOf('async function '+next+'(',start);
  assert.ok(start>=0&&end>start,'audit helper boundaries must exist');
  return source.slice(start,end);
}
function fixture({mounted=false,collapsed=false}={}){
  let visible=mounted,closed=collapsed,release;
  const arrival=new Promise(resolve=>{release=resolve;});
  if(mounted)release();
  const state={dismissed:0,previewed:false,confirmed:false,waitedBeforeMount:false};
  const locator=selector=>({
    first(){return this;},
    async isVisible(){return selector==='#paramGridLessonClose'&&visible&&!closed;},
    async waitFor(options){
      assert.equal(options.state,'visible');
      assert.ok(selector==='#paramGridLesson'||selector==='#paramGridLesson.is-collapsed');
      if(!visible)state.waitedBeforeMount=true;
      await arrival;
      if(selector.endsWith('.is-collapsed'))assert.equal(closed,true,'lesson must be closed');
    },
    async click(){
      assert.equal(selector,'#paramGridLessonClose');
      assert.equal(visible,true,'cannot dismiss a lesson that has not arrived');
      assert.equal(closed,false,'do not click an already dismissed lesson');
      closed=true;state.dismissed++;
    }
  });
  const frame={
    locator,
    getByRole(){return locator('unrelated-button');},
    async evaluate(){return true;}
  };
  async function click(selector,target){
    assert.equal(target,frame);
    if(selector==='#paramPreview'){
      assert.equal(visible,true,'parameter fields await the delayed render');
      assert.equal(closed,true,'LATE_PARAMETER_LESSON_INTERCEPTS_PARAM_PREVIEW');
      state.previewed=true;
    }
    if(selector==='#paramConfirm')state.confirmed=true;
  }
  // Filling the field requires the same late render as the lesson. The old
  // helper misses it, then reaches Preview with the lesson still expanded.
  async function fill(selector,value,target){assert.equal(target,frame);await arrival;}
  async function wait(fn,arg,target){assert.equal(target,frame);}
  const api=vm.runInNewContext(
    declaration('lesson','reveal')+'\n'+declaration('newParameter','openScenarios')+'\n({lesson,newParameter})',
    {page:frame,click,fill,wait}
  );
  return {frame,state,api,mount(){visible=true;release();}};
}
test('AUX_PARAMETER_LESSON_LATE_MOUNT_IS_DISMISSED',{timeout:5000},async()=>{
  const f=fixture();
  const action=f.api.newParameter(f.frame);
  // Drain this turn's microtasks, then release one explicit render gate.
  // The helper must still be waiting; no elapsed-time guess is used.
  await new Promise(setImmediate);
  f.mount();
  await action;
  assert.equal(f.state.waitedBeforeMount,true,'must wait for the future lesson');
  assert.equal(f.state.dismissed,1);
  assert.equal(f.state.previewed,true);
  assert.equal(f.state.confirmed,true);
});
test('AUX_PARAMETER_LESSON_ALREADY_VISIBLE_IS_DISMISSED',{timeout:5000},async()=>{
  const f=fixture({mounted:true});
  await f.api.newParameter(f.frame);
  assert.equal(f.state.dismissed,1);
  assert.equal(f.state.confirmed,true);
});
test('AUX_PARAMETER_LESSON_ALREADY_DISMISSED_STAYS_DISMISSED',{timeout:5000},async()=>{
  const f=fixture({mounted:true,collapsed:true});
  await f.api.newParameter(f.frame);
  assert.equal(f.state.dismissed,0);
  assert.equal(f.state.confirmed,true);
});
test('AUX_OTHER_WORKSPACES_DO_NOT_WAIT_FOR_ABSENT_PARAMETER_LESSON',{timeout:5000},async()=>{
  const f=fixture();
  await f.api.lesson(f.frame);
  assert.equal(f.state.waitedBeforeMount,false);
  assert.equal(f.state.dismissed,0);
});
