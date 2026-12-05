'use strict';
const fs = require('node:fs');
const path = require('node:path');
const L = require(process.env.WITNESS_LIB);
const width=Number(process.env.WIDTH), out=process.env.OUT;
const report={width,height:width===390?844:900,mode:process.env.MODE,sha:process.env.TESTED_SHA,checks:[],shots:[],errors:[],http:[]};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const record=(name,pass,observed)=>{report.checks.push({name,pass:!!pass,observed});console.log(pass?'PASS':'FAIL',name);};
const save=(name,obj)=>fs.writeFileSync(path.join(out,name),JSON.stringify(obj,null,2)+'\n');
async function run(){
 let S,page,stage='啟動';
 try{
  S=await L.start({viewport:{width,height:report.height},touch:width===390});page=S.p;report.browser=S.version;page.setDefaultTimeout(16000);
  const snap=async name=>report.shots.push(await L.shot(S,name));
  page.on('response',async res=>{
    if(res.request().method()!=='POST')return;
    try{const raw=await res.json(); if(raw?.preview?.violations?.length || new URL(res.url()).pathname==='/upload')report.http.push({path:new URL(res.url()).pathname,status:res.status(),result:raw});}catch{}
  });
  await L.lesson(S);
  await L.newProject(S);await L.lesson(S);
  const button=s=>page.locator(s);
  async function click(sel){await button(sel).click();await sleep(200);}
  async function snapshot(){const cp=await L.checkpoint(S);return {cp:L.strip(cp),scene:cp.scene,grids:(await L.q(S,'objects')).gridSystems};}
  const fields=()=>page.evaluate(()=>({u:document.getElementById('igUStagger')?.value,v:document.getElementById('igVStagger')?.value}));
  stage='開啟原生場景檔';
  await click('#fileMenuBtn');await button('#btnOpen').waitFor({state:'visible'});await snap('01-open-scene-command');
  const [chooser]=await Promise.all([page.waitForEvent('filechooser'),button('#btnOpen').click()]);
  S.p._accept=true;await chooser.setFiles(process.env.FIXTURE);
  await page.waitForFunction(()=>apiRequest('objects').then(r=>r.gridSystems?.some(g=>g.uDefinition?.stagger===400&&g.vDefinition?.stagger===300)),null,{timeout:20000});
  await page.waitForFunction(name=>curScene?.name===name,path.basename(process.env.FIXTURE));
  await page.waitForFunction(()=>apiRequest('dump').then(r=>r.ok&&r.text.includes('grid-system 0 ')));
  S.p._accept=false;await L.lesson(S);
  const loaded=await snapshot(),old=loaded.grids[0],id=old.id;
  const fixture=fs.readFileSync(process.env.FIXTURE,'utf8').replace(/\r\n/g,'\n');
  record('R18_LEGACY_FILE_NATIVE_ID_AND_SOURCE',loaded.grids.length===1&&loaded.scene.split('\n').filter(row=>row.startsWith('grid-system ')).join('\n')+'\n'===fixture&&loaded.scene.split('\n').every(line=>!line||line===fixture.trimEnd()||/^canvas-pos grid-system 0 -?\d+ -?\d+$/.test(line))&&old.name==='G'&&old.uDefinition.stagger===400&&old.vDefinition.stagger===300,{loaded,fileSha256:L.sha(fixture)});
  stage='進入舊網格工作區';
  const card='.ocard[data-kind="grid-system"][data-id="'+id+'"]';
  await button(card).waitFor({state:'visible'});
  // The selected card exposes the public inspector entry on small screens.
  await click(card);await L.lesson(S);
  if(await button('#gridObjectOpen').isVisible())await click('#gridObjectOpen');else await click(card+' .card-enter');
  await button('#infiniteGridWorkspace[open]').waitFor();await L.lesson(S);
  const valueAtOpen=await fields();record('R18_LEGACY_EDITOR_OPENS_EXISTING_GRID',valueAtOpen.u==='400'&&valueAtOpen.v==='300',{id,fields:valueAtOpen});
  stage='改 u 相位差';
  await button('[data-ig-pick-axis="u"]').click();await button('#igUStagger').click();await page.keyboard.press('Control+a');await page.keyboard.type('500');await page.keyboard.press('Tab');
  const input=await fields(),before=await snapshot();record('R18_LEGACY_INPUT_CHANGES_ONLY_U',input.u==='500'&&input.v==='300',{input,scene:before.scene});await snap('02-edit-existing-u');
  stage='預覽舊兩軸改值';
  await click('#igSaveSource');await button('.reference-impact[open]').waitFor();
  const refusal=await page.evaluate(()=>{const d=document.querySelector('.reference-impact[open]'),line=d.querySelector('.impact-violation'),details=d.querySelector('.impact-diagnostic');return {text:d.innerText,primary:line?.textContent||'',code:line?.dataset.refusalCode||'',raw:details?.querySelector('code')?.textContent||'',closed:details?!details.open:null,cancel:document.querySelector('#impact-cancel')?.textContent,disabled:document.querySelector('#impact-confirm')?.disabled};});
  const raw='I24: 網格系統 '+id+' 提交前後都是兩軸錯開，但 u 軸相位差由 400 改成 500。要改請先在同一筆編輯裡移除一軸，再改剩下那軸（D10b）';
  const human='位置：網格系統 '+id+'／u 軸相位差\n原因：這份舊資料原有兩軸相位差；這次將 u 軸由 400 改成 500，同時保留了另一軸的相位差。\n修改：返回網格設定，在同一筆編輯裡先移除另一軸的相位差，再改要保留的那一軸，最後重新預覽。';
  record('R18_LEGACY_REAL_I24_REJECTS_WITHOUT_WRITE',refusal.disabled&&refusal.cancel==='返回修改'&&JSON.stringify(report.http).includes(raw)&&L.same(before.cp,(await snapshot()).cp),{id,raw,refusal});
  record('R18_LEGACY_EDIT_HUMAN_CODE_AND_REPAIR',refusal.primary===human&&refusal.code==='STAGGER_LEGACY_EDIT'&&refusal.raw.includes(raw)&&refusal.closed===true,refusal);
  await snap('03-legacy-refusal');
  if(await button('.reference-impact[open] .impact-diagnostic summary').isVisible()){await click('.reference-impact[open] .impact-diagnostic summary');await snap('04-native-diagnostic');}
  stage='返回原輸入並移除 v';
  await click('#impact-cancel');await button('.reference-impact[open]').waitFor({state:'detached'});
  const returned=await fields(),cancelled=await snapshot();
  record('R18_LEGACY_RETURN_PRESERVES_INPUT_SCENE_HISTORY',returned.u==='500'&&returned.v==='300'&&L.same(before.cp,cancelled.cp),{returned,cancelled});
  await click('[data-ig-pick-axis="v"]');await click('[data-ig-remove-stagger="v"]');const corrected=await fields(),edited=await snapshot();
  await click('#igSaveSource');await button('.reference-impact[open]').waitFor();const allow=await button('#impact-confirm').isEnabled();await snap('05-repair-preview');
  record('R18_LEGACY_CORRECTED_PREVIEW_SAME_TRANSACTION',corrected.u==='500'&&corrected.v===''&&allow&&edited.scene===before.scene&&edited.cp.revision===before.cp.revision&&L.same(edited.cp,(await snapshot()).cp),{corrected,allow,before:before.cp,edited:edited.cp});
  stage='提交單軸修正';
  await click('#impact-confirm');await page.waitForFunction(id=>apiRequest('objects').then(r=>{const g=r.gridSystems?.find(x=>x.id===id);return g?.uDefinition?.stagger===500&&!Object.hasOwn(g.vDefinition,'stagger');}),id,{timeout:15000});
  const committed=await snapshot();record('R18_LEGACY_COMMIT_SAME_ID_ONE_HISTORY',committed.grids.length===1&&committed.grids[0].id===id&&committed.cp.undo===edited.cp.undo+1&&Number(committed.cp.revision)===Number(edited.cp.revision)+1&&committed.scene!==before.scene,{id,before:before.cp,edited:edited.cp,committed});
  await snap('06-fixed-existing-grid');
 }catch(e){report.errors.push({stage,message:String(e.stack||e)});if(S){report.shots.push(await L.shot(S,'error').catch(()=>null));report.debug=await S.p.evaluate(()=>({url:location.href,open:[...document.querySelectorAll('dialog[open]')].map(d=>[d.id,d.innerText.slice(0,350)]),status:document.querySelector('#status')?.textContent,body:document.body.innerText.slice(-650)})).catch(()=>null);}}
 finally{if(S){report.pageErrors=S.errs;await S.b.close();}save('result.json',report);}
 const bad=report.checks.filter(c=>!c.pass).map(c=>c.name);console.log(JSON.stringify({counts:report.checks.length,bad,errors:report.errors}));
 if(bad.length||report.errors.length||report.checks.length!==8)process.exitCode=1;
}
run().catch(e=>{console.error(e);process.exitCode=1;});
