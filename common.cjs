'use strict';
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const field=k=>'[data-ft-field="'+k+'"]';
const action=k=>'[data-ft-action="'+k+'"]';
const click=(p,s)=>p.locator(s).click({timeout:15000});
async function dismissLesson(p) {
  const c=p.locator('#lessonDismiss,[data-lesson-dismiss],.lesson-dismiss');
  for(const e of await c.all())if(await e.isVisible()) await e.click();
}
async function openScene(p,file) {
  await click(p,'#fileMenuBtn');
  const [chooser]=await Promise.all([p.waitForEvent('filechooser',{timeout:15000}),click(p,'#btnOpen')]);
  await chooser.setFiles(file);
  const name=path.basename(file);
  await p.waitForFunction(n=>document.querySelector('#status')?.textContent.includes(n),name,{timeout:15000});
  await p.locator('.object-row[data-kind="boundary"][data-id="103"]').first().waitFor({state:'attached'});
  await dismissLesson(p);
}
async function choose(p,s,value) {
  const select=p.locator(s);
  const pos=await select.evaluate((e,v)=>[...e.options].findIndex(o=>o.value===v),value);
  assert.ok(pos>=0,'H1_UI_OPTION_PRESENT '+s+' '+value);
  await select.click();
  await p.keyboard.press('Home');
  for(let i=0;i<pos;i++)await p.keyboard.press('ArrowDown');
  await p.keyboard.press('Enter');
  await p.waitForFunction(([sel,val])=>document.querySelector(sel)?.value===val,[s,value],{timeout:15000});
}
async function enterFace(p,id) {
  await dismissLesson(p);
  if(await p.evaluate(()=>innerWidth<=900&&document.querySelector('#toggleLeft')?.getAttribute('aria-expanded')==='false'))await click(p,'#toggleLeft');
  await p.locator('.object-row[data-kind="boundary"][data-id="'+id+'"]').dblclick({timeout:15000});
  await p.waitForFunction(i=>oc.focus?.t==='face'&&oc.focus.id===i,id,{timeout:15000});
  await dismissLesson(p);
  if(await p.evaluate(()=>innerWidth<=900&&document.querySelector('#workspaceToggleRight')?.getAttribute('aria-expanded')==='false'))await click(p,'#workspaceToggleRight');
  await click(p,'[data-fi-tab="prop"]');
  await click(p,'[data-face-settings="'+id+'"]');
  await click(p,'[data-panel-fill-open="'+id+'"]');
  await choose(p,'[data-face-product-mode]:not(:disabled)','framing-fixed');
  await p.locator('[data-ft-status="ready"]').waitFor();
}
async function selectSources(p,id){
  const name=p.locator(field('name'));
  if(await name.inputValue()!=='H1 直排鋪排驗收') {
    await name.fill('H1 直排鋪排驗收');
    await click(p,action('save'));
  }
  const n=id-101;
  const value='existing:'+(801+n)+':'+(901+n)+':'+(1001+n)+':'+id;
  await choose(p,field('on'),value);
  for(const [key,v] of [['panel','["r03-board",1]'],['threshold','90:1']]){
    assert.equal(await p.locator(field(key)).inputValue(),v,'H1_EXISTING_LINK '+key);
    assert.ok(await p.locator(field(key)).isDisabled(),'H1_EXISTING_LINK_IS_FIXED '+key);
  }
  const rc=p.locator(field('materials')); if(!await rc.isChecked())await rc.click();
  assert.ok(await rc.isChecked(),'H1_RC_EXPLICIT');
}
async function leaveFace(p) {
  await click(p,action('close'));
  await click(p,'#workspaceBackButton');
  await p.waitForFunction(()=>!oc.focus,null,{timeout:15000});
}
async function saveProject(p,file) {
  await click(p,'#fileMenuBtn');
  const [download]=await Promise.all([p.waitForEvent('download',{timeout:15000}),click(p,'#btnSaveProject')]);
  assert.match(download.suggestedFilename(),/\.gcanvas$/);
  await download.saveAs(file);
  const zip=require(path.join(process.env.V1_ROOT,'geometry-web/vendor/fflate/umd/index.js'));
  const data=zip.unzipSync(fs.readFileSync(file));
  return {scene:Buffer.from(data['world.scene']).toString('utf8'),manifest:JSON.parse(Buffer.from(data['manifest.json']))};
}
module.exports={openScene,choose,enterFace,selectSources,leaveFace,saveProject,click,action,field,dismissLesson};
