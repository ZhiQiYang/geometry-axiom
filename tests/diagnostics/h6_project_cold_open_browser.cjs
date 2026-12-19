/* H6: real file-menu cold open, 1400/390 px. Not run in Chromium here.
 * Inputs: h6_project_fixture.cjs output, a dedicated fresh loopback service,
 * GEOMETRY_TEST_URL, GEOMETRY_H6_ISOLATED=1, GEOMETRY_H6_FIXTURES, GEOMETRY_H6_OUT.
 * Browser evaluation only observes state; all project changes use the chooser.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('playwright');
const ROOT=path.resolve(__dirname,'../..'),url=process.env.GEOMETRY_TEST_URL;
const input=process.env.GEOMETRY_H6_FIXTURES,out=process.env.GEOMETRY_H6_OUT;
if(!url||!input||!out||process.env.GEOMETRY_H6_ISOLATED!=='1'||fs.existsSync(out))throw Error('H6_DEDICATED_SERVICE_AND_NEW_OUTPUT_REQUIRED');
if(!['127.0.0.1','localhost','[::1]'].includes(new URL(url).hostname))throw Error('H6_LOOPBACK_SERVICE_REQUIRED');
const expected=JSON.parse(fs.readFileSync(path.join(input,'native-input.json'),'utf8'));
fs.mkdirSync(out,{recursive:true});const report={schema:'h6-project-cold-open-diagnostic/1',acceptance:false,chromiumRan:false,cases:[]};
class ProductFailure extends Error{}
const must=(value,marker)=>{if(!value)throw new ProductFailure(marker);};
let browser;
(async()=>{
  const runtime=await(await fetch(new URL('/runtime',url),{signal:AbortSignal.timeout(5000)})).json();
  if(runtime.fresh!==true||path.resolve(runtime.root)!==ROOT)throw Error('H6_ENVIRONMENT_FRESH_ROOT_REQUIRED');
  browser=await chromium.launch({headless:true,executablePath:process.env.GEOMETRY_CHROME||'/usr/bin/chromium'});report.chromiumRan=true;
  for(const width of [1400,390]){
    const row={width,checks:[],requests:[],api:[],dialogs:[],errors:[]};report.cases.push(row);
    const context=await browser.newContext({viewport:{width,height:900}}),page=await context.newPage();
    page.setDefaultTimeout(20000);
    page.on('request',request=>{const u=new URL(request.url());if(request.method()==='POST'&&u.origin===new URL(url).origin){
      const index=row.requests.push(u.pathname)-1;
      if(u.pathname==='/api'){try{row.api.push({index,cmd:JSON.parse(request.postData()||'{}').cmd});}catch(_){row.api.push({index,cmd:null});}}
    }});
    page.on('pageerror',error=>row.errors.push(error.message));
    let opening=false;
    page.on('dialog',async dialog=>{
      const accepted=opening&&dialog.type()==='confirm'&&dialog.message()==='目前專案有尚未保存的變更。要離開目前專案嗎？';
      row.dialogs.push({type:dialog.type(),message:dialog.message(),accepted});
      if(accepted)await dialog.accept();else await dialog.dismiss();
    });
    const ready=()=>page.waitForFunction(()=>typeof connection==='object'&&connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy,null,{timeout:20000});
    async function open(name){
      opening=true;
      try{
        const witness=name==='legacy'?Promise.resolve(null):page.waitForResponse(response=>
          new URL(response.url()).origin===new URL(url).origin&&new URL(response.url()).pathname==='/scenarios/verify-native',{timeout:20000});
        const [,response]=await Promise.all([(async()=>{
          await page.locator('#fileMenuBtn').click();
          const [chooser]=await Promise.all([page.waitForEvent('filechooser'),page.locator('#btnOpenProject').click()]);
          await chooser.setFiles(path.join(input,name+'.gcanvas'));await ready();
        })(),witness]);
        const receipt=response?await response.json():null;
        if(name==='forged'){
          must(response.ok()&&receipt.ok===false&&receipt.code==='CARRIER_STORE_REPLAY','H6_BROWSER_FORGERY_NATIVE_REFUSAL');
          must((await page.locator('#status').textContent()).startsWith('未能完成開啟專案：'),'H6_BROWSER_FORGERY_VISIBLE_REFUSAL');
          row.checks.push('H6_BROWSER_FORGERY_NATIVE_REFUSAL','H6_BROWSER_FORGERY_VISIBLE_REFUSAL');
        }else if(response)must(response.ok()&&receipt.ok===true,'H6_BROWSER_NATIVE_WITNESS_SUCCESS');
      }finally{opening=false;}
    }
    const state=()=>page.evaluate(async()=>{
      const world=await apiRequest('dump'),h=ReferenceWorkspace.history;
      const history=JSON.parse(JSON.stringify({frame:h.snapshot(),undo:h.undo,redo:h.redo,group:h.group,blockCoreRedo:h.blockCoreRedo},
        (_key,value)=>value instanceof Map?[...value]:value));
      return {models:ReferenceWorkspace.getSpaceModels(),world,history,project:ReferenceWorkspace.getProjectState(),owner:ReferenceWorkspace.getModelOperationState()};
    });
    try{
      await page.goto(url);await ready();await open('valid');
      const current=await state();
      must(JSON.stringify(current.models)===JSON.stringify([expected.record]),'H6_BROWSER_FORMAL_RECORD_EXACT');row.checks.push('H6_BROWSER_FORMAL_RECORD_EXACT');
      must(current.world.text===expected.scene,'H6_BROWSER_WORLD_SCENE_EXACT');row.checks.push('H6_BROWSER_WORLD_SCENE_EXACT');
      must(row.requests.includes('/scenarios/verify-native'),'H6_BROWSER_NATIVE_WITNESS_REPLAY');row.checks.push('H6_BROWSER_NATIVE_WITNESS_REPLAY');
      const start=row.requests.length;await open('forged');const after=await state();
      must(JSON.stringify(after)===JSON.stringify(current),'H6_BROWSER_FORGERY_ZERO_WRITE');row.checks.push('H6_BROWSER_FORGERY_ZERO_WRITE');
      must(!row.requests.slice(start).some(p=>p.startsWith('/upload')),'H6_BROWSER_FORGERY_NO_UPLOAD');row.checks.push('H6_BROWSER_FORGERY_NO_UPLOAD');
      must(row.api.filter(call=>call.index>=start).every(call=>typeof call.cmd==='string'&&/^(dump|dump-deidentified|objects|surfaces|boundary|references|obstacles|render|pick|bhit|identity-read)(\s|$)/.test(call.cmd)),'H6_BROWSER_FORGERY_NO_NATIVE_MUTATION');row.checks.push('H6_BROWSER_FORGERY_NO_NATIVE_MUTATION');
      await open('legacy');const legacy=await state();
      must(JSON.stringify(legacy.models)===JSON.stringify([expected.legacy]),'H6_BROWSER_LEGACY_NOT_MIGRATED');row.checks.push('H6_BROWSER_LEGACY_NOT_MIGRATED');
      must(legacy.world.text===expected.scene,'H6_BROWSER_LEGACY_WORLD_EXACT');row.checks.push('H6_BROWSER_LEGACY_WORLD_EXACT');
      must(row.errors.length===0,'H6_BROWSER_NO_PAGE_ERRORS');row.checks.push('H6_BROWSER_NO_PAGE_ERRORS');
      row.result='passed';await page.screenshot({path:path.join(out,'cold-open-'+width+'.png'),fullPage:true});
    }catch(error){row.result=error instanceof ProductFailure?'product-failure':'environment-or-unconfirmed';row.error=error.message;process.exitCode=error instanceof ProductFailure?1:2;}
    finally{await context.close();}
  }
})().catch(error=>{report.environmentError=error.message;process.exitCode=2;}).finally(async()=>{
  if(browser)await browser.close();fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,2)+'\n');
  console.log(JSON.stringify(report,null,2));
});
