
'use strict';
const {assert, copy, environment, test} = require(process.cwd() + '/tests/helpers/b183_finish_form_harness.cjs');
for (const event of ['confirmed selection','different navigation before confirm','different selection','different focus','later navigation']) {
  test('S5_CONFIRMED_SELECTION_OWNER: '+event, async()=>{
    const e=environment();await e.open();const draft=e.edit();await e.action('propose-threshold');
    const card={id:91,name:'本次 X',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]};
    e.sources.parameters.push(copy(card));
    const options=e.c.ParameterUI.options,oc=e.c.oc;
    if(event==='different navigation before confirm')++oc.navigationSequence;
    const previous=oc.navigationSequence;
    options.onConfirmed(card);
    ++oc.navigationSequence;
    oc.sel={kind:'parameter',id:event==='different selection'?92:91};
    if(event==='different focus')oc.focus={t:'face',id:99};
    options.onConfirmedSelection(91,previous);
    if(event==='later navigation')++oc.navigationSequence;
    await options.onReturn();
    if(event==='confirmed selection'){
      assert.equal(e.W.isOpen,true);assert.deepEqual(copy(e.current.draft),{...draft,threshold:'91:1'});assert.equal(e.current.candidate,null);
    }else assert.equal(e.W.isOpen,false,'S5_CONFIRMED_SELECTION_OWNER '+event);
  });
}
