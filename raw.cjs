'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const L=require(process.env.WITNESS_LIB);
async function verify(){
  const S=await L.start({viewport:{width:1382,height:804}});
  try {
    await L.lesson(S); await L.newProject(S); await L.lesson(S);
    const snapshot=()=>S.p.evaluate(()=>{
      const e=document.querySelector('#igSaveSource'), rect=e.getBoundingClientRect();
      const raw=ReferenceWorkspace.readFeatureAttachment('grid-draft')?.rawForm?.igName ?? null;
      return {width:innerWidth,height:innerHeight,top:rect.top,bottom:rect.bottom,
        hit:e.contains(document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2)),
        disabled:e.disabled,footer:!!e.closest('.ig-footer'),
        saveEnabled:!document.querySelector('#projectBar [data-project-action="save"]').disabled,
        formName:document.querySelector('#igName').value,rawName:raw,
        rawMatches:raw===document.querySelector('#igName').value,
        note:document.querySelector('#igDraftNote').textContent,
        draftCount:ReferenceWorkspace.readGridDrafts().drafts.length};
    });
    await L.click(S,'#btnNewGridSystem');
    await S.p.waitForFunction(()=>document.querySelector('#infiniteGridWorkspace').open && !document.querySelector('#igSaveSource').disabled);
    const blank=await snapshot();
    await L.shot(S,'blank-1382');
    const name='UI 審查保留中的草稿';
    await L.fill(S,'#igName',name);
    const typed=await snapshot();
    await L.shot(S,'typed-1382');
    for (const sample of [blank,typed]) {
      assert.ok(sample.top>=0 && sample.bottom<=804 && sample.hit && !sample.disabled && sample.footer && sample.saveEnabled);
      assert.match(sample.note,/原始輸入.*保存/);
    }
    const expectedBlank=['main','withdraw-d14'].includes(process.env.SAMPLE);
    assert.equal(blank.rawMatches,expectedBlank);
    assert.equal(blank.draftCount,expectedBlank?1:0);
    assert.equal(typed.rawMatches,true); assert.equal(typed.rawName,name); assert.equal(typed.draftCount,1);
    fs.writeFileSync(path.join(process.env.OUT,'grid-input.json'),JSON.stringify({sha:process.env.SHA,blank,typed},null,2));
  } catch(e){
    await L.shot(S,'probe-error').catch(()=>{});
    throw e;
  } finally {await S.b.close();}
}
verify().catch(e=>{console.error(e);process.exitCode=1;});
