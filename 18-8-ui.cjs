'use strict';
const {chromium}=require('playwright');
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {APP_URL,TESTED_ROOT,OUT,MODE,CHROME}=process.env, width=Number(process.env.WIDTH);
assert([390,1400].includes(width)); assert(['before','after'].includes(MODE));
const fixed=MODE==='after', rows=[];
async function click(p,id){
  const el=p.locator(id).first();
  if(!await el.isVisible() && await el.count()){
    const side=await el.evaluate(n=>n.closest('.sidebar-left')?'#toggleLeft':n.closest('.sidebar-right')?'#toggleRight':null);
    if(side && await p.locator(side).isVisible())await p.locator(side).click();
  }
  await el.click({timeout:10000});
}
async function sample(p){
  await click(p,'#fileMenuBtn'); await click(p,'#exampleMenuBtn'); await click(p,'#btnEx');
  await p.locator('.ocard[data-kind="boundary"][data-id="1"]').first().waitFor({state:'visible'});
}
function screenshot(p,id){return p.screenshot({path:path.join(OUT,id+'-'+width+'-'+MODE+'.png')});}
async function getGuides(p,n){
  const until=Date.now()+10000;let guides=[];
  while(Date.now()<until){
    guides=await p.evaluate(async()=>{const r=await apiRequest('references');if(!r.ok)throw Error(r.error);return r.guides.filter(g=>g.source==='datum' && g.surface===1 && g.datum===0).map(g=>g.id);});
    if(guides.length===n)return guides;
    await p.waitForTimeout(80);
  }
  assert.equal(guides.length,n,'D12 指定面上引用此 datum 的原生參考線筆數');
}
async function D12(p){
  await sample(p); await click(p,'#fileMenuBtn'); await click(p,'#btnDatums');
  await p.locator('#datum-spec-name').fill('RefHeight'); await p.locator('#datum-spec-value').fill('1000'); await click(p,'#datum-spec-form button');
  await p.locator('#datum-id').fill('0'); await p.locator('#datum-axis').selectOption('X');
  await p.locator('#datum-expression').fill('spec:RefHeight'); await click(p,'#datum-form button');
  await p.locator('#datum-select').selectOption('0');await p.locator('#datum-surface').selectOption('1');
  await click(p,'#datum-attach-form button');
  const first=await getGuides(p,1);
  await click(p,'#datum-attach-form button');
  if(fixed) await p.waitForFunction(()=>/已引用基準 0/.test(document.querySelector('#datum-feedback')?.textContent));
  const next=await getGuides(p,fixed?1:2);
  const feedback=await p.locator('#datum-feedback').innerText();
  await screenshot(p,'D12'); assert.equal(/已引用基準 0/.test(feedback),fixed,'D12 重複引用回饋');
  if(fixed)assert.deepEqual(next,first);
  return {feedback,first,next};
}
async function D14(p){
  const open=async()=>{
    if(await p.locator('#btnNewGridSystem').isVisible())await click(p,'#btnNewGridSystem');
    else {await click(p,'[aria-controls="createObjectPop"]'); await click(p,'#btnQuickGrid');}
  };
  await open();await p.locator('#infiniteGridWorkspace[open]').waitFor(); await click(p,'#igClose');
  await p.locator('#infiniteGridWorkspace[open]').waitFor({state:'hidden'}); await open();
  await p.locator(fixed?'#infiniteGridWorkspace[open]':'#gridDraftChooser[open]').waitFor();
  await screenshot(p,'D14');
  return {draftChooser:await p.locator('#gridDraftChooser[open]').count()};
}
async function D04(p){
  const trace=[];
  p.on('response',async r=>{const req=r.request();if(req.method()==='POST'&&r.url().startsWith(APP_URL)){try{const data=req.postDataJSON();trace.push({request:data?.cmd||data?.command||req.url(),status:r.status(),reply:(await r.text()).slice(0,330)});}catch{}}});
  p.on('pageerror',e=>trace.push({error:e.message}));
  await p.exposeFunction('recordFaceView',state=>trace.push(state));
  await p.evaluate(()=>{let last='';setInterval(()=>{const value={focus:oc.focus?.t,edit:oc.edit?.bid,context:ReferenceWorkspace.context().id,visible:!document.getElementById('objectWorkspace').hidden,status:document.getElementById('status').innerText};if(JSON.stringify(value)!==last){last=JSON.stringify(value);window.recordFaceView(value);}},80);});
  try {
  const oldContext=await p.evaluate(()=>ReferenceWorkspace.context().id);
  await click(p,'#fileMenuBtn');const chooser=p.waitForEvent('filechooser');await click(p,'#btnOpen');
  const scene=['surface 1 origin 0 0 0 u +x v +y outline 0,0 4000,0 4000,3000 0,3000','timber 10 27 33 role boundary','place 10 on 1 at-face e0 +u +n',''].join('\n');
  await (await chooser).setFiles({name:'single-timber.scene',mimeType:'text/plain',buffer:Buffer.from(scene)});
  await p.waitForFunction(previous=>ReferenceWorkspace.context().id!==previous && curScene?.name==='single-timber.scene' && document.getElementById('status').textContent.includes('已載入 single-timber.scene') && document.getElementById('file').value==='' && !oc.busy && !ReferenceWorkspace.busy,oldContext);
  const before=await p.evaluate(async()=>(await apiRequest('dump')).text);
  assert.match(before,/^timber 10 27 33 role boundary$/m);
  const enter=p.locator('.ocard[data-kind="boundary"][data-id="1"] .card-enter').first();
  const ready=()=>oc.focus?.t==='face' && oc.edit?.bid===1 && !oc.busy && !ReferenceWorkspace.busy && fe.timbers.some(t=>t.id===10) && !document.getElementById('objectWorkspace').hidden;
  let attempts=0;
  while(attempts<2){
    attempts++;
    await enter.waitFor({state:'visible'});await enter.press('Enter');
    try{await p.waitForFunction(ready,null,{timeout:4500});await p.waitForTimeout(500);if(await p.evaluate(ready))break;}catch(e){if(attempts===2)throw e;}
  }
  await p.waitForFunction(ready);
  const lesson=p.getByRole('button',{name:'知道了',exact:true}).filter({visible:true}).first();
  if(await lesson.count())await lesson.click();
  for(const [toggle,cls] of [['#workspaceToggleLeft','drawer-left-open'],['#workspaceToggleRight','drawer-right-open']]){
    if(width===390&&await p.locator('body.'+cls).count())await click(p,toggle);
  }
  await click(p,'[data-face-tool="select"]');
  const timber=p.locator('.face-timber[data-face-hit="t:10"]');
  const id=await timber.getAttribute('data-face-hit');await timber.click();
  await p.waitForFunction(()=>fe.sel?.kind==='timber' && fe.sel.id===10 && fe.timberSelection.size===1);
  await p.keyboard.press('Delete');
  const modal=p.locator('dialog.reference-impact[open]');
  if(fixed)await modal.waitFor();
  else {await p.waitForTimeout(1000); assert.equal(await modal.count(),0);}
  await screenshot(p,'D04');
  if(fixed){await click(p,'#impact-confirm');await p.locator('[data-face-hit="'+id+'"]').waitFor({state:'detached'});}
  const after=await p.evaluate(async()=>(await apiRequest('dump')).text);
  assert.equal(/^timber 10 27 33 role boundary$/m.test(after),!fixed);
  return {selected:id,shown:fixed,attempts,before,after};
  } finally {fs.writeFileSync(path.join(OUT,'D04-'+width+'-'+MODE+'-trace.json'),JSON.stringify(trace,null,2));}
}
async function D07(p){
  await click(p,'#fileMenuBtn');
  const selected=p.waitForEvent('filechooser'); await click(p,'#btnOpenProject');
  await (await selected).setFiles(path.join(TESTED_ROOT,'tests/fixtures/q38-legacy-space-model.gcanvas'));
  await p.waitForFunction(()=>document.querySelector('#spaceModelCount')?.textContent.trim()==='1');
  await p.waitForFunction(()=>ReferenceWorkspace.getProjectInfo().recovery.state==='ready' && !ReferenceWorkspace.busy);
  // Observe real first-paint feedback throughout a cold reload; no state writes or network stubs.
  await p.addInitScript(()=>{
    window.b188Visible=[];let last='';
    new MutationObserver(()=>{
      const el=document.querySelector('#connectionTitle'),badge=document.querySelector('#spaceModelCount');
      const cur=[el?.textContent.trim(),badge?.textContent.trim()].join('|');
      if(cur!==last){window.b188Visible.push(cur);last=cur;}
    }).observe(document,{subtree:true,childList:true,characterData:true,attributes:true});
  });
  await p.reload({waitUntil:'domcontentloaded'});
  if(fixed){await p.waitForFunction(()=>window.b188Visible.some(s=>/正在載入 3D 模型|載入中/.test(s)));}
  await p.waitForFunction(()=>document.querySelector('#spaceModelCount')?.textContent.trim()==='1');
  const states=await p.evaluate(()=>window.b188Visible); await click(p,'#btnSpaceModels');
  const models=p.locator('[data-sm-open-model]');await models.first().waitFor({state:'visible'});assert.equal(await models.count(),1);
  await screenshot(p,'D07');assert.equal(states.some(s=>/正在載入 3D 模型|載入中/.test(s)),fixed);
  return {states};
}
(async()=>{
  const browser=await chromium.launch({executablePath:CHROME,args:['--no-sandbox']});
  try{
    const names=(process.env.ISSUES_ONLY||'D12,D14,D04,D07').split(',');
    const all={D12,D14,D04,D07};
    for(const name of names){
      const scenario=all[name];assert(scenario,'未知的情境 '+name);
      const context=await browser.newContext({viewport:{width,height:width===390?844:1000}});
      const page=await context.newPage(); page.setDefaultTimeout(10000);
      page.on('dialog',dialog=>dialog.accept());
      try{await page.goto(APP_URL);await page.waitForFunction(()=>typeof connection!=='undefined' && connection.phase==='ready');const result=await scenario(page);rows.push({scenario:scenario.name,result,ok:true});}
      catch(error){rows.push({scenario:scenario.name,error:error.stack,ok:false});if(!page.isClosed())await screenshot(page,scenario.name+'-error');}
      finally{await context.close();}
    }
  }finally{await browser.close();fs.writeFileSync(path.join(OUT,'18-8-'+width+'-'+MODE+'.json'),JSON.stringify({width,mode:MODE,rows},null,2));}
  assert(rows.every(r=>r.ok),'18-8 全部具名情境應符合此版本判準');
})().catch(e=>{console.error(e);process.exitCode=1});
