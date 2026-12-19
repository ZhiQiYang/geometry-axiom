'use strict';
/* P479-1 diagnostic (not acceptance, not a canvas section): real Chromium at
 * 390x844 and 1400x900 on the served App page with its real CSS. A second,
 * isolated instance of the served engineering-workspace.js source renders a
 * fixed snapshot (fixed material primary.A only; mainAlong only; longAxis
 * only; gap never overridden), so the native World is never touched; the
 * native dump and the App's undo/redo stacks are compared before/after anyway.
 * Real mouse clicks open the overview and press the face reveal button.
 * GEOMETRY_D09_REVEAL_SOURCE=<file> replaces only the probe instance's source.
 * Usage: GEOMETRY_TEST_URL=http://127.0.0.1:PORT/ node tests/diagnostics/d09_reveal_target_chromium.cjs OUT.json
 * Requires the environment's preinstalled Playwright; run Chromium as non-root.
 */
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require('playwright');
const URL=process.env.GEOMETRY_TEST_URL,OUT=process.argv[2];
if(!URL||!OUT)throw Error('GEOMETRY_TEST_URL and an output path are required');
const boundary='return {configure,open,close,refresh:()=>load(false),get isOpen()';
const CASES=[
  {name:'D09_DISCOVERY_REVEAL_FIXED_MATERIAL_TARGET',overrides:{'primary.A':{kind:'material',id:'stock',version:2,field:'A'}},
    longAxis:null,mainAlong:null,expected:'application.targets.1.overrides.primaryA.mode',faceDetailsOpen:true},
  {name:'D09_DISCOVERY_REVEAL_DIRECTION_TARGET mainAlong',overrides:{},longAxis:null,mainAlong:'v',
    expected:'application.targets.1.mainAlong',faceDetailsOpen:false},
  {name:'D09_DISCOVERY_REVEAL_DIRECTION_TARGET longAxis',overrides:{},longAxis:'u',mainAlong:null,
    expected:'application.targets.1.longAxis',faceDetailsOpen:false},
];
async function api(cmd){const r=await fetch(new globalThis.URL('/api',URL),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cmd})}).then(r=>r.json());assert.equal(r.ok,true,cmd);return r;}
(async()=>{
  const browser=await chromium.launch(),rows=[];let failed=0;
  try{
    for(const [width,height] of [[390,844],[1400,900]])for(const c of CASES){
      const context=await browser.newContext({viewport:{width,height},isMobile:width===390,hasTouch:width===390});
      const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(String(e)));
      await page.goto(URL);await page.waitForFunction("typeof connection==='object'&&connection.phase==='ready'",null,{timeout:20000});
      const worldBefore=(await api('dump')).text;
      const historyBefore=await page.evaluate('({undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length})');
      // GEOMETRY_D09_REVEAL_SOURCE swaps only the probe instance's source (withdrawals).
      const source=process.env.GEOMETRY_D09_REVEAL_SOURCE?fs.readFileSync(process.env.GEOMETRY_D09_REVEAL_SOURCE,'utf8'):await (await fetch(new globalThis.URL('/engineering-workspace.js',URL))).text();
      assert.equal(source.split(boundary).length,2,'served export boundary is unique');
      await page.evaluate(({source,boundary,c})=>{
        const code=source.replace('window.EngineeringWorkspace =','window.__D09RevealProbe =').replace(boundary,
          'return {__probe:{state,selectTarget,ensure,render,dialog:()=>dialog},configure,open,close,refresh:()=>load(false),get isOpen()');
        (0,eval)(code);
        const seam=window.__D09RevealProbe.__probe,s=seam.state;seam.ensure();
        s.snapshot={placements:[{id:1,name:'測試面',loops:[[[0,0],[1000,0],[1000,800],[0,800]]]}],grids:[{id:7,placement_id:1}],
          timbers:[{id:9,placement_id:1}],sources:[],specs:[{name:'FaceGap',value:6}],
          materials:[{id:'stock',version:2,name:'截面規格',type:'timber',A:27,B:33}],methods:[{id:'method',version:1,name:'工程做法',gap:4}],
          applications:[{id:'face-app',placement_id:1,method:{id:'method',version:1},longAxis:c.longAxis,mainAlong:c.mainAlong,overrides:c.overrides}]};
        s.section='apply';seam.selectTarget(1,7);s.activePlacement=1;seam.dialog().showModal();seam.render();
        window.__d09DraftBefore=JSON.stringify(s);
      },{source,boundary,c});
      const dialog='dialog#ewWorkspace[open]';
      await page.locator(dialog+' #ewOverrideOverview > summary').click();
      await page.locator(dialog+' [data-ew-reveal-overrides="face"]').click();
      await page.waitForTimeout(400);
      const observed=await page.evaluate(()=>{
        const a=document.activeElement,r=a?.getBoundingClientRect(),closed=[];
        for(let d=a?.parentElement?.closest('details');d;d=d.parentElement?.closest('details'))if(!d.open)closed.push(d.querySelector(':scope>summary')?.textContent);
        let clip={top:0,bottom:innerHeight,left:0,right:innerWidth};
        for(let n=a?.parentElement;n;n=n.parentElement){const st=getComputedStyle(n);if(/(auto|scroll|hidden|clip)/.test(st.overflowY+st.overflowX)){const b=n.getBoundingClientRect();
          clip={top:Math.max(clip.top,b.top),bottom:Math.min(clip.bottom,b.bottom),left:Math.max(clip.left,b.left),right:Math.min(clip.right,b.right)};}}
        const cx=r.left+r.width/2,cy=r.top+r.height/2,hit=document.elementFromPoint(cx,cy);
        const s=window.__D09RevealProbe.__probe.state;
        return {field:a?.dataset?.ewField??a?.tagName,value:a?.value,rect:{top:r.top,bottom:r.bottom,left:r.left,right:r.right},clip,
          inside:r.top>=clip.top&&r.bottom<=clip.bottom&&r.left>=clip.left&&r.right<=clip.right&&r.height>0,
          hit:!!hit&&(hit===a||a.contains(hit)),closed,faceDetailsOpen:document.querySelector('dialog#ewWorkspace [data-ew-face-overrides]')?.open,
          draftUnchanged:JSON.stringify(s)===window.__d09DraftBefore,
          storedOverrides:s.snapshot.applications[0].overrides};
      });
      const worldAfter=(await api('dump')).text;
      const historyAfter=await page.evaluate('({undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length})');
      const row={width,height,case:c.name,expected:c.expected,observed,world:worldAfter===worldBefore,history:JSON.stringify(historyAfter)===JSON.stringify(historyBefore),errors};
      const ok=observed.field===c.expected&&observed.inside&&observed.hit&&observed.closed.length===0&&observed.faceDetailsOpen===c.faceDetailsOpen&&
        observed.draftUnchanged&&JSON.stringify(observed.storedOverrides)===JSON.stringify(c.overrides)&&row.world&&row.history&&!errors.length;
      row.ok=ok;rows.push(row);if(!ok)failed++;
      console.log((ok?'PASS ':'FAIL ')+c.name+' '+width+' '+JSON.stringify({field:observed.field,inside:observed.inside,hit:observed.hit,closed:observed.closed,faceDetailsOpen:observed.faceDetailsOpen,world:row.world,history:row.history}));
      await context.close();
    }
  }finally{await browser.close();}
  fs.writeFileSync(OUT,JSON.stringify({schema:'d09-reveal-target-chromium/1',url:URL,rows,failed},null,2)+'\n');
  console.log('D09_REVEAL_TARGET_CHROMIUM '+JSON.stringify({passed:rows.length-failed,failed}));
  process.exit(failed?1:0);
})().catch(e=>{console.error(e);process.exit(2);});
