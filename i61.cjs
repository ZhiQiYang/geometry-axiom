'use strict';
const assert=require('node:assert/strict');
const C=require(process.cwd()+'/geometry-web/cutting-plan.js');
const W=require(process.cwd()+'/geometry-web/cutting-workspace.js');
async function use(L,allowance,kerf=3) {
 const refs={ok:true,sourceFingerprint:'a'.repeat(64),timbers:[{id:1,role:'primary',geometry:{surface:1,A:27,B:33,length:L,dir:'+v',side:'+n',origin:[0,0,0],axes:[[0,1,0],[1,0,0],[0,0,1]]}}],engineeringSources:[]};
 const settings={kerf,allowance,minRemnant:300,stockTypes:[{key:1,name:'試用料',section:[27,33],material:null,length:3636,endTrim:5}],remnants:[],nextStockKey:2,nextRemnantKey:1};
 const p=await C.evaluate(refs,settings,{world:{kind:'live'},scopes:[{surface:1,ids:null}]});
 const result={L,allowance,kerf,status:p.status,groups:p.groups.length,diagnostics:p.diagnostics,text:p.diagnostics.map(d=>W.diagnosticText(d))};
 console.log('I61 OBSERVATION',JSON.stringify(result));
 return result;
}
(async()=>{
 const missing=await use(3700,null),zero=await use(3700,0),positive=await use(3700,1),short=await use(3626,null),other=await use(3700,0,null);
 for(const r of [missing,zero,positive,other]){assert.equal(r.status,'INVALID');assert.equal(r.groups,0);assert(r.diagnostics.some(d=>d.code==='OVER_LENGTH'));}
 assert.equal(short.status,'INCOMPLETE');assert(!short.diagnostics.some(d=>d.code==='OVER_LENGTH'));
 for(const r of [missing,short,other])assert(r.diagnostics.some(d=>d.code==='MISSING_SETTING'));
 const text=r=>r.text[r.diagnostics.findIndex(d=>d.code==='OVER_LENGTH')];
 console.log('I61 EQUALITY missing allowance vs zero',text(missing)===text(zero));
 console.log('I61 LOWER BOUND EXPLICIT',text(missing).includes('至少'));
})().catch(e=>{console.error(e);process.exitCode=1;});
