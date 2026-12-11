/* 列車三 (b)：裁切對話框與方案表的派生宿主名稱（函式層回歸）。
 * 執行：node --test tests/diagnostics/train3_cutting_surface_label_vm.cjs
 * 條文（公理層.md，CRLF→LF 行號）：D4 :124 衍生承載面保存來源 D42 試排 id；
 * D42 :867 試排保存完成面 id；D41 :851 完成面保存 D3 邊界引用。原生 scheduleScopes
 * 宣告這條鏈。畫面把衍生宿主寫成「面 N 的鋪排（承載面 M）」，與料單列同一寫法。
 * 需求範圍、方案件與 CSV 仍是承載面 id（D49 :958、R50 :2706），本測試核對 CSV 位元組不變。
 * 真正執行 shipped cutting-workspace.js／cutting-plan.js；DOM 與 host 是明示 double，
 * 不是瀏覽器或原生證據。GEOMETRY_CUTTING_WORKSPACE_SOURCE 可指向舊版檔做先紅後綠。
 */
'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module');
const root=path.resolve(__dirname,'../..');
const shipped=path.join(root,'geometry-web/cutting-workspace.js');
const Plan=require(path.join(root,'geometry-web/cutting-plan.js'));

class Element {
 constructor(tag){this.tagName=tag;this.children=[];this.dataset={};this.value='';this._text='';this.ids={};}
 append(...items){this.children.push(...items);}
 replaceChildren(...items){this.children=items;this._text='';}
 set textContent(value){this._text=String(value);this.children=[];}
 get textContent(){return this._text+this.children.map(x=>typeof x==='string'?x:x.textContent).join('');}
 set innerHTML(value){this.children=[];for(const match of value.matchAll(/id="([^"]+)"/g)){const node=new Element('div');this.ids[match[1]]=node;this.children.push(node);}if(this.ids.cuttingUnit)this.ids.cuttingUnit.value='mm';if(this.ids.cuttingOrder)this.ids.cuttingOrder.value='id';}
 querySelector(selector){return this.ids[selector.slice(1)];}
 setAttribute(){} addEventListener(){} showModal(){} remove(){} close(){}
}
function load(){
 const file=process.env.GEOMETRY_CUTTING_WORKSPACE_SOURCE||shipped;
 const m=new Module(shipped,module);m.filename=shipped;m.paths=Module._nodeModulePaths(path.dirname(shipped));
 m._compile(fs.readFileSync(file,'utf8'),shipped);return m.exports;
}
const timber=(id,surface,length)=>({id,role:'primary',geometry:{surface,A:27,B:33,length,dir:'+v',side:'+n',origin:[0,0,0],axes:[[0,1,0],[1,0,0],[0,0,1]]}});
const scopesIndex=()=>({schema:'native-timber-scopes/1',ok:true,scopes:[
 {surface:1,boundaryId:1,hosts:[{surface:1},{surface:2,fillId:1,finishId:1}]},
 {surface:2,boundaryId:null,hosts:[{surface:2}]}]});
const refs=({scheduleScopes=scopesIndex()}={})=>({ok:true,sourceFingerprint:'b'.repeat(64),engineeringSources:[],
 timbers:[timber(1,2,1200),timber(2,2,900),timber(3,1,600)],...(scheduleScopes?{scheduleScopes}:{})});
const settings=()=>({kerf:3,allowance:0,minRemnant:300,stockTypes:[{key:1,name:'試用料',section:[27,33],material:null,length:3636,endTrim:5}],remnants:[],nextStockKey:2,nextRemnantKey:1});
const SCOPES=[{surface:1,ids:[3]},{surface:2,ids:[1,2]}];

async function dialog(options,check){
 const r=refs(options.refs),s=settings(),state={contextToken:'train3-b',revision:5},context={};
 const before=JSON.stringify({r,s,state}),prior=global.document;
 global.document={body:new Element('body'),createElement:tag=>new Element(tag),createTextNode:text=>String(text)};
 const Workspace=load();
 try{
  const labels=options.labels?Workspace.surfaceLabels?.(r):undefined;
  if(options.labels)assert.ok(labels instanceof Map,'TRAIN3_B_LABELS_EXPORTED');
  const session=Workspace.open({workspace:{getProjectState:()=>state,context:()=>context,readFeatureAttachment:()=>s,
   setFeatureAttachment:()=>assert.fail('TRAIN3_B_ZERO_WRITE: 唯讀操作不得保存設定')},references:async()=>r,scopes:SCOPES,labels});
  const node=document.body.children[0],control=id=>node.querySelector('#'+id);
  const scopes=()=>control('cuttingScopes').children.map(li=>li.children[0]);
  const rows=()=>{const out=[];const walk=n=>{if(typeof n!=='object')return;if(n.dataset?.cuttingTimber!==undefined)out.push(n.children.map(td=>td.textContent));for(const c of n.children||[])walk(c);};walk(control('cuttingPlan'));return out;};
  await check({control,scopes,rows,session,Workspace,r,s});
  assert.equal(JSON.stringify({r,s,state}),before,'TRAIN3_B_ZERO_WRITE: 不得改 references、設定或專案狀態');
 }finally{global.document=prior;}
}

test('TRAIN3_B_LABELS_FROM_NATIVE_CHAIN 只對原生宣告的衍生宿主命名',()=>{
 const W=load();
 assert.equal(typeof W.surfaceLabels,'function','TRAIN3_B_LABELS_EXPORTED');
 assert.deepEqual([...W.surfaceLabels(refs())],[[2,'面 1 的鋪排（承載面 2）']],'TRAIN3_B_LABELS_FROM_NATIVE_CHAIN');
 assert.equal(W.surfaceLabels(refs({scheduleScopes:null})).size,0,'TRAIN3_B_NO_INDEX_NO_LABEL');
 assert.equal(W.surfaceLabels(refs({scheduleScopes:{...scopesIndex(),ok:false}})).size,0,'TRAIN3_B_INVALID_INDEX_NO_LABEL');
 const twice=scopesIndex();twice.scopes.push({surface:3,boundaryId:7,hosts:[{surface:3},{surface:2,fillId:1,finishId:1}]});
 assert.equal(W.surfaceLabels(refs({scheduleScopes:twice})).size,0,'TRAIN3_B_AMBIGUOUS_CHAIN_NO_LABEL');
});

test('TRAIN3_B_SCOPE_LIST_NAMES_DERIVED_HOST 對話框範圍清單寫出來源面',()=>dialog({labels:true},async({scopes})=>{
 assert.deepEqual(scopes(),['承載面 1：構件 3','面 1 的鋪排（承載面 2）：構件 1、2'],'TRAIN3_B_SCOPE_LIST_NAMES_DERIVED_HOST');
}));

test('TRAIN3_B_PLAN_TABLE_NAMES_DERIVED_HOST 方案表承載面欄寫出來源面；CSV 不變',()=>dialog({labels:false},async({control,rows,scopes,session,r,s})=>{
 await control('cuttingCalculate').onclick();
 assert.match(control('cuttingStatus').textContent,/^COMPLETE/);
 const bySurface=Object.fromEntries(rows().map(row=>[row[0],row[1]]));
 assert.deepEqual(bySurface,{'1':'面 1 的鋪排（承載面 2）','2':'面 1 的鋪排（承載面 2）','3':'1'},'TRAIN3_B_PLAN_TABLE_NAMES_DERIVED_HOST');
 assert.deepEqual(scopes(),['承載面 1：構件 3','面 1 的鋪排（承載面 2）：構件 1、2'],'TRAIN3_B_SCOPE_LIST_AFTER_CALCULATE');
 const plain=await Plan.evaluate(refs({scheduleScopes:null}),s,{world:{kind:'live'},scopes:SCOPES});
 assert.equal(Plan.csv(session.plan),Plan.csv(plain),'TRAIN3_B_CSV_BYTES_UNCHANGED');
 assert.equal(Plan.csv(session.plan).includes('的鋪排'),false,'TRAIN3_B_CSV_KEEPS_SURFACE_ID');
 assert.deepEqual(session.plan.groups.flatMap(g=>g.stocks.flatMap(x=>x.pieces.map(p=>[p.timberId,p.surface]))).sort((a,b)=>a[0]-b[0]),
  [[1,2],[2,2],[3,1]],'TRAIN3_B_PLAN_KEEPS_SURFACE_ID');
}));
