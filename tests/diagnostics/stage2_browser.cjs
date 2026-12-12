'use strict';

// H7：場景寫入只由真正 DOM 控制及 CDP Input 進入；evaluate 只作唯讀觀測。
// 唯一瀏覽器屬性修改是停用原生 picker，使用產品既有下載／input 路徑。
// Node 自測與 Chromium 走查有各自的報告。
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const {ProductGap, EnvironmentBlocked, HarnessFailure} = require('./stage2_judge.cjs');
const sha = value => createHash('sha256').update(value).digest('hex');
const copy = value => JSON.parse(JSON.stringify(value));
// JSON 的物件鍵順序與頁面原型不在契約內；陣列順序、鍵集合、值與型別都要相等。
const equal = (a,b) => isDeepStrictEqual(a,b,true);
const idsEqual = (a,b) => equal([...a].sort((x,y)=>x-y),[...b].sort((x,y)=>x-y)) && new Set(a).size===a.length && new Set(b).size===b.length;
const F = key => `[data-pf-field="${key}"]`;
const A = key => `[data-pf-action="${key}"]`;
const ROOM_KEYS = ['bedroom1','bedroom2','bedroom3','living','dining'];

function makeSteps(spec) {
  if (!Array.isArray(spec?.rooms) || !equal(spec.rooms.map(r=>r.key),ROOM_KEYS)) throw new Error('H7_CASE_ROOMS');
  const steps=[];
  const add=(name,title,owners,assertions)=>{const id=name.toUpperCase();steps.push({id,title,owners,assertions:[`H7_${id}_UI`,...assertions.map(a=>`H7_${id}_${a}`)]});};
  add('IMPORT','匯入同一份 PDF',['H6','H5'],['PDF_HASH','TRACE_FACE']);
  add('CALIBRATION','在 PDF 兩端點校準',['H6','H5'],['20MM_PER_UNIT','SAME_SOURCE']);
  for(const r of spec.rooms)add('ROOM_'+r.key,'描繪並確認 '+r.key,['H6','H5'],['PREVIEW_ZERO_WRITE','OUTLINE','LINEAGE']);
  add('FEATURES','同案新增維修孔、柱與樑',['H2','H4','H6','H5'],['HOLE','RC','PREVIOUS_RETAINED']);
  for(const r of spec.rooms)add('PLACE_'+r.key,'明設房間承載位置 '+r.key,['H6','H5'],['FRAME','PREVIOUS_RETAINED']);
  add('SOURCES','明設同一固定板材與門檻',['H4','H5'],['PANEL_FIXED','THRESHOLD','ZERO_GEOMETRY']);
  for(const r of spec.rooms)add('FILL_'+r.key,'完成面、鋪排、宿主與來源主格 '+r.key,['H4','H1','H5'],['PREVIEW_ZERO_WRITE','FORMAL','GRID','RETAINED']);
  add('BATCH','整屋五房一次下角材',['H2','H1','H4','H5'],['SOURCE_CHAINS','PREVIEW_ZERO_WRITE','CANCEL_ZERO_WRITE','CONFIRMABLE','ONE_HISTORY','ALL_HOSTS','RETAINED']);
  add('UNDO_REDO','整屋一次復原、重做',['H2','H4'],['UNDO_EXACT','REDO_EXACT']);
  add('GENERAL','一般物件畫布骨架',['H3','H5'],['ALL_IDS','SELECT_EXACT']);
  for(const r of spec.rooms)add('FACE_'+r.key,'面內同一批骨架 '+r.key,['H3','H5'],['NATIVE_READMODEL','ALL_IDS','SELECT_EXACT']);
  for(const r of spec.rooms)add('SPACE_'+r.key,'原生資料建立並顯示 3D '+r.key,['H3','H4','H5'],['SAME_IDS','NATIVE_GEOMETRY','VISIBLE']);
  for(const r of spec.rooms)add('SCHEDULE_'+r.key,'來源面料單加入整屋裁切 '+r.key,['H3','H5'],['EXACT_ROWS','ZERO_WRITE','CUTTING_SCOPE']);
  add('PURCHASE','整屋裁切與採購匯出',['H5'],['PLAN_COMPLETE','EXACT_CONSERVATION']);
  add('SAVE','另存本次完整專案',['H6','H5'],['BYTES','UNCHANGED']);
  add('COLD_OPEN','新服務及瀏覽器重開同一檔',['H6','H3'],['NEW_PROCESS','SCENE_EXACT','METADATA_EXACT','NATIVE_EXACT']);
  return steps;
}

function readChain(state,bid) {
  if(!['finishSurfaces','panelFills','derivedPlacements','fillGrids'].every(k=>Array.isArray(state?.[k])))return null;
  const finishes=state.finishSurfaces.filter(r=>(r.boundaryId??r.definition?.boundaryId)===bid);
  if(finishes.length!==1)return null;
  const finishId=finishes[0].id??finishes[0].definition?.id;
  const fills=state.panelFills.filter(r=>r.definition?.finishSurfaceId===finishId);
  if(fills.length!==1)return null;
  const fillId=fills[0].definition.id,hosts=state.derivedPlacements.filter(r=>r.definition?.fillId===fillId);
  if(hosts.length!==1)return null;
  const hostId=hosts[0].definition.id,grids=state.fillGrids.filter(r=>r.definition?.hostId===hostId);
  if(grids.length!==1)return null;
  const result={finishId,fillId,hostId,gridId:grids[0].definition.id};
  return Object.values(result).every(v=>Number.isSafeInteger(v)&&v>=0)?result:null;
}
function definitions(state) {
  const result={};
  for(const key of ['finishSurfaces','panelFills','derivedPlacements','fillGrids']) {
    if(!Array.isArray(state?.[key]))return null;
    result[key]=state[key].map(row=>({id:row.definition?.id??row.id,value:copy(row.definition??row)}));
    if(result[key].some(r=>!Number.isSafeInteger(r.id))||new Set(result[key].map(r=>r.id)).size!==result[key].length)return null;
  }
  return result;
}
function keepsDefinitions(before,after) {
  const a=definitions(before),b=definitions(after);if(!a||!b)return false;
  return Object.keys(a).every(key=>a[key].every(r=>b[key].some(q=>q.id===r.id&&equal(q.value,r.value))));
}
function calibrationDistance(spec,negativeControl) {
  if(negativeControl!==null&&negativeControl!==undefined&&negativeControl!=='calibration')throw new Error('H7_NEGATIVE_CONTROL');
  return spec.calibration.distanceMm+(negativeControl==='calibration'?1:0);
}
function findPanel(materials,spec,name='H7 同案面材') {
  if(!Array.isArray(materials)||!spec)return null;
  const rows=materials.filter(m=>m.name===name&&m.kind==='panel'&&m.width===spec.width&&m.length===spec.length&&m.thickness===String(spec.thickness));
  return rows.length===1?rows[0]:null;
}
async function prepareThreshold(ui,bid) {
  await ui.product(bid);await ui.check(F('fill'),true);await ui.click(A('propose-threshold'));
}
function worldOutline(spec,room,page) {
  if(page?.rot!==0||![page.x,page.y].every(Number.isFinite))throw new Error('H7_SOURCE_FRAME');
  return room.polygonPlan.map(p=>p.map((v,i)=>{
    const n=v*spec.page.mmPerUnit+[page.x,page.y][i];
    if(Math.abs(n-Math.round(n))>1e-7)throw new Error('H7_SOURCE_FRAME_NONINTEGER');
    return Math.round(n);
  }));
}
function sameRing(a,b) {
  if(!Array.isArray(a)||a.length!==b.length)return false;
  return [a,[...a].reverse()].some(points=>points.some((_,offset)=>points.every((p,i)=>equal(p,b[(i+offset)%b.length]))));
}
function nativeCorners(g) {
  if(!g||![g.length,g.A,g.B].every(n=>Number.isSafeInteger(n)&&n>0)||!Array.isArray(g.origin)||g.origin.length!==3||!g.origin.every(Number.isSafeInteger)||!Array.isArray(g.axes)||g.axes.length!==3||!g.axes.every(a=>Array.isArray(a)&&a.length===3&&a.every(Number.isSafeInteger)))return null;
  return [0,1].flatMap(i=>[0,1].flatMap(j=>[0,1].map(k=>g.origin.map((v,a)=>v+i*g.length*g.axes[0][a]+j*g.A*g.axes[1][a]+k*g.B*g.axes[2][a]))));
}
function matches3D(objects,references) {
  const errors=[],allCorners=[];
  if(!Array.isArray(objects)||!Array.isArray(references)||!idsEqual(objects.map(o=>o.root?.id),references.map(t=>t.id)))return {ok:false,errors:['H7_3D_MEMBER_SET'],corners:[]};
  const sort=p=>p.map(v=>JSON.stringify(v)).sort();
  for(const t of references){
    const object=objects.find(o=>o.root?.kind==='timber'&&o.root.id===t.id),expected=nativeCorners(t.geometry),raw=object?.vertices_mm;
    if(!expected||!Array.isArray(raw)||raw.length!==8||raw.some(p=>!Array.isArray(p)||p.length!==3||p.some(v=>!(typeof v==='number'&&Number.isSafeInteger(v)||typeof v==='string'&&/^-?\d+$/.test(v)&&Number.isSafeInteger(Number(v)))))){errors.push('H7_3D_VERTEX_SHAPE:'+t.id);continue;}
    const actual=raw.map(p=>p.map(Number));if(!equal(sort(actual),sort(expected)))errors.push('H7_3D_NATIVE_CORNERS:'+t.id);
    allCorners.push(...expected);
  }
  return {ok:errors.length===0,errors,corners:allCorners};
}

// 原生輸出與已核對的產品缺口可判讀。尚未觀察到操作結果時保留測具與網路證據。
class UI {
  constructor(page,cdp){this.marker='H7_IMPORT_UI';this.bind(page,cdp);}
  bind(page,cdp){
    this.page=page;this.cdp=cdp;this.dialogs=[];this.pendingPrompt=null;this.pendingConfirm=[];this.requests=[];this.inflight=new Set();
    this.requestSteps=new WeakMap();this.networkFailures=[];
    page.on('dialog',async d=>{
      if(this.pendingPrompt&&d.type()==='prompt'&&d.message()===this.pendingPrompt.message){const value=this.pendingPrompt.value;this.pendingPrompt=null;await d.accept(value);}
      else if(d.type()==='confirm'&&this.pendingConfirm.includes(d.message())){this.pendingConfirm=[];await d.accept();}
      else {this.dialogs.push({type:d.type(),message:d.message()});await d.dismiss();}
    });
    page.on('request',r=>{
      this.requestSteps.set(r,this.stepEpoch);
      if(r.method()==='POST'){const body=typeof r.postDataBuffer==='function'?(r.postDataBuffer()||Buffer.alloc(0)):Buffer.from(r.postData?.()||'');this.requests.push({url:r.url(),bytes:body.length,sha256:sha(body),...(new URL(r.url()).pathname==='/api'?{command:r.postData()}:{} )});this.inflight.add(r);}
    });
    const failure=(r,detail)=>{if(this.requestSteps.has(r)&&this.requestSteps.get(r)===this.stepEpoch&&['fetch','xhr'].includes(r.resourceType()))this.networkFailures.push({url:r.url(),...detail});};
    page.on('response',r=>{if(!r.ok())failure(r.request(),{kind:'http',status:r.status()});});
    page.on('requestfinished',r=>this.inflight.delete(r));
    page.on('requestfailed',r=>{failure(r,{kind:'requestfailed',failure:r.failure()});this.inflight.delete(r);});
  }
  beginStep(marker){this.marker=marker;this.stepEpoch=(this.stepEpoch||0)+1;this.networkFailures=[];}
  transportGuard(){if(this.networkFailures.length)throw new EnvironmentBlocked('H7_ENV_STEP_TRANSPORT_FAILED',{step:this.marker,failures:copy(this.networkFailures)});}
  gap(detail){this.transportGuard();throw new ProductGap(this.marker,detail);}
  interactionFailure(detail){
    this.transportGuard();
    throw new HarnessFailure('H7_UI_INTERACTION_UNVERIFIED',{step:this.marker,...detail});
  }
  guard(){if(this.dialogs.length)throw new HarnessFailure('H7_UNEXPECTED_DIALOG',{dialogs:this.dialogs});}
  async pause(ms=180){await this.page.waitForTimeout(ms);const end=Date.now()+30000;while(this.inflight.size){if(Date.now()>end)throw new EnvironmentBlocked('H7_ENV_WAIT_TIMEOUT',{pending:[...this.inflight].map(r=>r.url())});await this.page.waitForTimeout(50);}this.guard();}
  async visible(sel){return this.page.evaluate(s=>[...document.querySelectorAll(s)].some(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden';}),sel);}
  async read(sel,prop='textContent'){return this.page.evaluate(([s,k])=>{const e=document.querySelector(s);return e?e[k]:null;},[sel,prop]);}
  async mouse(type,x,y,more={}){await this.cdp.send('Input.dispatchMouseEvent',{type,x,y,button:'none',...more});}
  async clickAt(x,y,count=1){
    await this.mouse('mouseMoved',x,y);
    for(let i=1;i<=count;i++){await this.mouse('mousePressed',x,y,{button:'left',buttons:1,clickCount:i});await this.mouse('mouseReleased',x,y,{button:'left',clickCount:i});}
    await this.pause();
  }
  async target(sel){
    let lastState;
    for(let attempt=0;attempt<60;attempt++){
      const state=await this.page.evaluate(s=>{
        const e=[...document.querySelectorAll(s)].find(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden';});
        if(!e)return null;
        const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,hit=document.elementFromPoint(x,y);
        let scroll=null;
        for(let p=e.parentElement;p;p=p.parentElement){
          const style=getComputedStyle(p),box=p.getBoundingClientRect();
          const clippedX=x<box.left||x>=box.right;
          const horizontal=clippedX&&p.scrollWidth>p.clientWidth+2&&/(auto|scroll)/.test(style.overflowX);
          const vertical=p.scrollHeight>p.clientHeight+2&&/(auto|scroll)/.test(style.overflowY);
          if(!horizontal&&!vertical)continue;
          const midY=(Math.max(box.top,0)+Math.min(box.bottom,innerHeight))/2;
          const distance=Math.round(y-midY);
          scroll={x:Math.max(4,Math.min(innerWidth-4,box.left+Math.min(40,box.width/2))),
            y:Math.max(4,Math.min(innerHeight-4,midY)),
            dx:horizontal?(x<box.left?-120:120):0,dy:horizontal?0:Math.sign(distance||-1)*Math.max(120,Math.abs(distance))};
          break;
        }
        return {x,y,disabled:!!e.disabled,hit:!!hit&&(e===hit||e.contains(hit)||hit.tagName==='LABEL'&&hit.contains(e)),
          scroll,
          bounds:[r.left,r.top,r.right,r.bottom],hitElement:hit?.id||hit?.tagName};
      },sel);
      lastState=state;
      if(!state){
        if(attempt<59){await this.pause(80);continue;}
        this.interactionFailure({reason:'控制不存在或不可見',selector:sel});
      }
      if(state.disabled)this.interactionFailure({reason:'控制明確不可用',selector:sel,state});
      if(state.hit)return state;
      // 換專案時教學按鈕可能先有尺寸、下一幀才可點；持續命中 BODY 仍報出遮擋。
      if(!state.scroll&&sel==='.guidance-dismiss'&&state.hitElement==='BODY'&&attempt<59){
        await this.pause(80);continue;
      }
      if(!state.scroll)this.interactionFailure({reason:'控制被遮擋',selector:sel,state});
      await this.mouse('mouseWheel',state.scroll.x,state.scroll.y,{deltaX:state.scroll.dx,deltaY:state.scroll.dy});await this.pause(80);
    }
    this.interactionFailure({reason:'真實滾輪操作後仍點不到控制',selector:sel,state:lastState});
  }
  async click(sel,count=1){const t=await this.target(sel);await this.clickAt(t.x,t.y,count);}
  async key(key,modifiers=0){
    const codes={Enter:['Enter',13],Escape:['Escape',27],Tab:['Tab',9],Backspace:['Backspace',8],ArrowDown:['ArrowDown',40],ArrowUp:['ArrowUp',38],a:['KeyA',65]};
    const [code,vk]=codes[key]||(/^[a-z]$/.test(key)?['Key'+key.toUpperCase(),key.toUpperCase().charCodeAt(0)]:[]);if(!code)throw new HarnessFailure('H7_UNKNOWN_KEY',{key});
    const base={key,code,windowsVirtualKeyCode:vk,nativeVirtualKeyCode:vk,modifiers};
    await this.cdp.send('Input.dispatchKeyEvent',{type:'rawKeyDown',...base});await this.cdp.send('Input.dispatchKeyEvent',{type:'keyUp',...base});await this.pause(60);
  }
  async fill(sel,value){await this.click(sel,3);await this.key('a',2);await this.key('Backspace');await this.cdp.send('Input.insertText',{text:String(value)});await this.key('Tab');}
  async pick(sel,value,action=false){
    for(let n=0;n<60;n++){
      const state=await this.page.evaluate(([s,v])=>{const e=document.querySelector(s);if(!e)return null;const want=[...e.options].findIndex(o=>o.value===v);return {cur:e.selectedIndex,want,disabled:want>=0&&e.options[want].disabled};},[sel,String(value)]);
      if(!state||state.want<0||state.disabled)this.interactionFailure({reason:'沒有可選選項',selector:sel,value,state});
      if(state.cur===state.want)return;
      await this.click(sel);await this.key('Escape');await this.key(state.cur<state.want?'ArrowDown':'ArrowUp');await this.pause(180);
      if(action&&Math.abs(state.cur-state.want)===1)return;
    }
    this.interactionFailure({reason:'選項沒有回應鍵盤操作',selector:sel,value});
  }
  async check(sel,on=true){if(await this.read(sel,'checked')!==on)await this.click(sel);if(await this.read(sel,'checked')!==on)this.interactionFailure({reason:'勾選未生效',selector:sel,on});}
  async wait(fn,arg,timeout=30000){await this.page.waitForFunction(fn,arg,{timeout});this.guard();}
  async phase(attribute,acceptable){
    this.transportGuard();
    await this.wait(([attr])=>{const e=document.querySelector('['+attr+']');return !!e&&!['loading','previewing','committing','confirming','cancelling','reading','refreshing'].includes(e.getAttribute(attr));},[attribute]);
    this.transportGuard();
    const value=await this.page.evaluate(a=>document.querySelector('['+a+']')?.getAttribute(a),attribute);
    if(value==='unknown')throw new EnvironmentBlocked('H7_ENV_TRANSPORT_OUTCOME_UNKNOWN',{attribute,value,text:await this.read('['+attribute+']')});
    if(!acceptable.includes(value))this.gap({reason:'產品已回覆拒絕或未達指定階段',attribute,value,text:await this.read('['+attribute+']')});
  }
  async lessons(){
    for(let n=0;n<8;n++){
      if(await this.visible('#paramGridLessonClose'))await this.click('#paramGridLessonClose');
      else if(await this.visible('.guidance-dismiss'))await this.click('.guidance-dismiss');
      else return;
    }
  }
  async right(){if(await this.page.evaluate(()=>innerWidth<=900&&!document.body.classList.contains('drawer-right-open'))){const s=await this.visible('#workspaceToggleRight')?'#workspaceToggleRight':'#toggleRight';if(await this.visible(s))await this.click(s);}}
  async closeRight(){if(await this.page.evaluate(()=>innerWidth<=900&&document.body.classList.contains('drawer-right-open'))){const s=await this.visible('[data-close-panel="right"]')?'[data-close-panel="right"]':await this.visible('#workspaceToggleRight')?'#workspaceToggleRight':'#toggleRight';await this.click(s);}}
  async tab(name){await this.right();await this.click(`[data-fi-tab="${name}"]`);}
  async fitReference(){
    await this.tab('underlay');
    // 共享房間在候選模式才顯示取景控制；切換選項只重畫面板，按「分析」才會產生候選。
    const manualRoom=await this.read('#roomNewMethod','value')==='manual' &&
      await this.read('#refOutlineDetails','open')===null;
    if(manualRoom)await this.pick('#roomNewMethod','candidates');
    // 未校準的圖頁把取景按鈕放在收合區內；每次重畫檢查器後重新讀取狀態。
    if(await this.read('#refOutlineDetails','open')===false)await this.click('#refOutlineDetails > summary');
    await this.click('#refFit');
    if(manualRoom)await this.pick('#roomNewMethod','manual');
  }
  async general(){
    const readPath=()=>({focus:oc.focus&&{t:oc.focus.t,id:oc.focus.id},stack:oc.stack.map(({t,id})=>({t,id}))});
    for(let n=0;n<64;n++){
      const before=await this.page.evaluate(readPath);
      if(!before.focus){await this.lessons();return;}
      let phase='room-transaction';
      try {
        await this.wait(()=>!RoomCollectionWorkspace.hasWork||(!RoomCollectionWorkspace.busy&&!RoomCollectionWorkspace.dialogOpen));
        if(!equal(before,await this.page.evaluate(readPath)))continue;
        phase='parent-workspace';
        await this.click('#workspaceBackButton');
        await this.wait(stack=>{
          const parent=stack.at(-1),focus=oc.focus;
          return (parent?focus?.t===parent.t&&focus.id===parent.id:!focus) &&
            oc.stack.length===Math.max(0,stack.length-1) &&
            oc.stack.every((node,i)=>node.t===stack[i].t&&node.id===stack[i].id);
        },before.stack);
      } catch(error) {
        if(error.name!=='TimeoutError')throw error;
        this.transportGuard();
        const after=await this.page.evaluate(readPath);
        throw new HarnessFailure('H7_NAVIGATION_NOT_CONVERGED',{step:this.marker,phase,before,after});
      }
    }
    throw new HarnessFailure('H7_NAVIGATION_NOT_CONVERGED',{marker:this.marker});
  }
  async openBatch(productVersion){
    const selector='[data-ft-batch-open]';
    if(await this.visible(selector)){await this.click(selector);return;}
    const detail={selector,requiredHook:selector,productVersion,responsible:['H2','H4']};
    // 此產品指紋已核對只有單面控制。新產品若另設入口，先重核 adapter。
    // Main 48c346de, dual-width evidence dccaaef21451bd966d41599ec86c06089a81709a.
    if((productVersion==='8cba4770e03fb2fceec40680fbccf612136a1aef082e290bc4ad70cf79b4343b' ||
        productVersion==='9d689cafdf5807acb9fd07cb59f6499368b6965e56a6698a756aa3347fa61a97') &&
       await this.read(selector,'tagName')===null){
      this.gap({...detail,reason:'已核對的單面產品尚未提供整屋多選入口'});
    }
    this.interactionFailure({...detail,reason:'尚未核對此產品的整屋操作入口或其可見性'});
  }
  async face(bid){
    if(await this.page.evaluate(id=>oc.focus?.t==='face'&&oc.focus.id===id,bid))return;
    await this.general();
    const row=`.object-row[data-kind="boundary"][data-id="${bid}"]`,card=`.ocard[data-kind="boundary"][data-id="${bid}"]`;
    if(!await this.visible(row)&&await this.visible('#toggleLeft')&&
       await this.page.evaluate(()=>document.body.classList.contains('canvas-has-inspector'))){
      await this.click('#toggleLeft');
    }
    if(await this.visible(row))await this.click(row,2);
    else {
      // 窄版物件清單收起時使用畫布；多房卡片可以落在畫面外。
      await this.key('f'); // 產品「顯示全部」快捷鍵。
      await this.click(card);await this.right();
      if(await this.visible('#inspEnter'))await this.click('#inspEnter');else await this.click(card,2);
    }
    await this.wait(id=>oc.focus?.t==='face'&&oc.focus.id===id,bid);await this.lessons();
  }
  async product(bid){await this.face(bid);await this.tab('prop');await this.click('[data-face-settings]');await this.click('[data-panel-fill-open]');await this.wait(()=>!!document.querySelector('[data-face-product-mode]:not(:disabled)'));await this.pick('[data-face-product-mode]','finish');}
  async fileMenu(item,file){
    await this.general();await this.page.evaluate(()=>{for(const k of ['showSaveFilePicker','showOpenFilePicker'])Object.defineProperty(window,k,{configurable:true,writable:true,value:undefined});});
    await this.click('#fileMenuBtn');
    if(file){const pending=this.page.waitForEvent('filechooser',{timeout:20000});await this.click(item);const chooser=await pending;await chooser.setFiles(file);}
    else await this.click(item);
    await this.pause(400);
  }
  async download(sel,file){const pending=this.page.waitForEvent('download',{timeout:30000});await this.click(sel);const dl=await pending;await dl.saveAs(file);const bytes=fs.readFileSync(file);return {file:path.basename(file),bytes:bytes.length,sha256:sha(bytes),suggested:dl.suggestedFilename()};}
  async query(command){
    if(!/^(dump|references|surfaces|objects|panel-fill-read|engineering-read|identity-read|boundary \d+)$/.test(command))throw new HarnessFailure('H7_READONLY_QUERY',{command});
    const result=await this.page.evaluate(c=>apiRequest(c),command);
    if(result?.transport===true||result?.stale===true)throw new EnvironmentBlocked('H7_ENV_READ_UNSETTLED',{command,result});
    if(result?.ok!==true)this.gap({reason:'唯讀原生回覆失敗',command,result});
    return result;
  }
  async checkpoint(){const dump=await this.query('dump');const history=await this.page.evaluate(()=>({undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length}));return {scene:dump.text,...history};}
  async metadata(){return this.page.evaluate(()=>{
    const context=ReferenceWorkspace.context(),faces=[],faceProjections=[];
    // 與專案 manifest 的持久欄位一致；冷開會重建的內部 key、blob URL 不列入。
    const pageFields=['id','sourceId','page','imgW','imgH','crop','mmPerPx','x','y','rot','opacity','locked','calibration','reviewRequired','records'];
    for(const [bid,key] of [...ReferenceWorkspace.history.frame.ids].sort((a,b)=>a[0]-b[0])){
      const group=context.groups.get(key);
      if(group?.pages.length)faces.push({bid,activePageId:group.activePageId,pages:group.pages.map(p=>Object.fromEntries(pageFields.map(k=>[k,p[k]])))});
      for(const record of ReferenceWorkspace.getFaceProjections(bid).sort((a,b)=>a.placement_id-b.placement_id))faceProjections.push({bid,...record});
    }
    return {projectId:ReferenceWorkspace.getProjectState().id,
      sources:[...context.sources].map(([id,s])=>({id,meta:s.meta})),faces,faceProjections,
      rooms:ReferenceWorkspace.readFeatureAttachment('source-rooms'),
      framing:ReferenceWorkspace.readFeatureAttachment('framing-template-recipes'),
      cutting:ReferenceWorkspace.readFeatureAttachment('cutting-settings'),models:ReferenceWorkspace.getSpaceModels()};
  });}
  async panel(){const r=await this.query('panel-fill-read');const s=r.uiContract?.state??r.state;if(!definitions(s))this.gap({reason:'完成面讀取不完整',result:r});return s;}
  async canvasPoint(pdfPoint){
    const get=()=>this.page.evaluate(p=>{const a=ReferenceWorkspace.active(oc.focus.id),mm=feUlImgToMm(a,p[0],p[1]),root=document.getElementById('faceEditorRoot'),matrix=root?.getScreenCTM();if(!matrix)return null;const q=new DOMPoint(...mm).matrixTransform(matrix);const hit=document.elementFromPoint(q.x,q.y);return {x:q.x,y:q.y,hit:!!hit&&!!hit.closest('#faceEditorSvg'),mm};},pdfPoint);
    let t=await get();
    if(t&&!t.hit&&await this.page.evaluate(()=>innerWidth<=680&&document.body.classList.contains('drawer-right-open'))){await this.click('#workspaceToggleRight');t=await get();}
    if(!t?.hit)this.interactionFailure({reason:'圖上輸入位置不可達',pdfPoint,observed:t});return t;
  }
  async drawPoint(pdfPoint){const p=await this.canvasPoint(pdfPoint);await this.clickAt(p.x,p.y);}
  async dragPdf(a,b){const p=await this.canvasPoint(a),q=await this.canvasPoint(b);await this.mouse('mouseMoved',p.x,p.y);await this.mouse('mousePressed',p.x,p.y,{button:'left',buttons:1,clickCount:1});for(let i=1;i<=8;i++)await this.mouse('mouseMoved',p.x+(q.x-p.x)*i/8,p.y+(q.y-p.y)*i/8,{button:'left',buttons:1});await this.mouse('mouseReleased',q.x,q.y,{button:'left',clickCount:1});await this.pause(300);}
}

module.exports={makeSteps,readChain,keepsDefinitions,calibrationDistance,worldOutline,matches3D,UI,findPanel,prepareThreshold,runBrowserFlow};
async function runBrowserFlow(options) {
  const {journal,spec,fixtureDir,outputDir,artifacts,negativeControl=null,coldRestart}=options;
  const C=require('./stage2_flow_contract.cjs');
  const ui=new UI(options.page,options.cdp),observations={rooms:{},controls:{},captureErrors:[]};
  const pdfPath=path.join(fixtureDir,'house-stage2.pdf'),pdfHash=sha(fs.readFileSync(pdfPath));
  let sourcePage,lineage,lastPanel,materialRef,threshold,preBatch,postBatch,nativeMembers,nativeFingerprint,saved;
  const cpSame=(a,b)=>a.scene===b.scene&&a.undo===b.undo&&a.redo===b.redo;
  const step=async(name,fn)=>{
    const id=name.toUpperCase();
    const result=await journal.step(id,async check=>{ui.beginStep(`H7_${id}_UI`);await fn((suffix,pass,detail={})=>check(pass,`H7_${id}_${suffix}`,detail));ui.guard();ui.transportGuard();check(true,ui.marker);});
    if(result.status!=='not-run')try{await artifacts.screenshot(id);}catch(e){observations.captureErrors.push({step:id,error:String(e)});}
    await artifacts.json('observations.json',observations);
  };
  const readLineage=async()=>{
    const m=await ui.metadata();return {projectId:m.projectId,sourceIds:m.sources.map(s=>s.id).sort(),rooms:(m.rooms?.rooms||[]).map(r=>({key:r.name,id:r.id,bid:r.boundaryRef.id,pin:r.boundaryRef.associationPin}))};
  };
  const unchangedRooms=async(before,except=null)=>{
    const after=await readLineage();const old={...before,rooms:before.rooms.filter(r=>r.bid!==except)};
    return C.continues(old,after);
  };
  const roomState=r=>observations.rooms[r.key];
  const planRect=(r,rect)=>[[rect[0],rect[1]],[rect[2],rect[3]]].map(p=>p.map((v,i)=>spec.page.margin[i]+(r.originMm[i]+v)/spec.page.mmPerUnit));
  const worldRect=(r,rect)=>rect.map((v,i)=>v+r.originMm[i%2]+spec.page.margin[i%2]*spec.page.mmPerUnit+[sourcePage.x,sourcePage.y][i%2]);
  const physical=scene=>scene.split(/\r?\n/).filter(s=>/^(boundary|placement|surface|timber|column|beam|space) /.test(s));
  const panelState=async()=>{const r=await ui.query('engineering-read');if(!r.state||!Array.isArray(r.state.materials)||!Array.isArray(r.state.parameters))ui.gap({reason:'工程來源讀取不完整',result:r});return r.state;};

  await step('IMPORT',async check=>{
    await ui.lessons();
    ui.pendingConfirm=[false,true].map(dirty=>'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+(dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？');
    await ui.fileMenu('#btnNewProject');
    await ui.wait(()=>!oc.busy&&!ReferenceWorkspace.getModelOperationState().blocked);
    ui.pendingConfirm=[];
    await ui.fileMenu('#btnImportReference',pdfPath);
    await ui.wait(()=>!!document.querySelector('#refApply:not(:disabled)'));
    await ui.fill('#refPageNumber',1);await ui.click('#refApply');
    await ui.wait(()=>oc.focus?.t==='face'&&!!ReferenceWorkspace.active(oc.focus.id));await ui.lessons();
    const m=await ui.metadata(),focus=await ui.page.evaluate(()=>({...oc.focus}));
    check('PDF_HASH',m.sources.length===1&&m.sources[0].id===pdfHash,{expected:pdfHash,sources:m.sources});
    check('TRACE_FACE',focus.t==='face'&&Number.isInteger(focus.id)&&!m.rooms?.rooms?.length,{focus,rooms:m.rooms});
    observations.traceBoundary=focus.id;observations.pdf={file:path.basename(pdfPath),sha256:pdfHash};lineage=await readLineage();
  });
  await step('CALIBRATION',async check=>{
    await ui.fitReference();await ui.click('#ulCalibStart');
    for(const p of spec.calibration.points)await ui.drawPoint(p);
    await ui.right();await ui.fill('#ulCalibDist',calibrationDistance(spec,negativeControl));await ui.pick('#ulCalibUnit','mm');await ui.click('#ulCalibApply');
    await ui.wait(()=>!!ReferenceWorkspace.active(oc.focus.id)?.calibration);
    sourcePage=await ui.page.evaluate(()=>{const p=ReferenceWorkspace.active(oc.focus.id);return {sourceId:p.sourceId,page:p.page,x:p.x,y:p.y,rot:p.rot,mmPerPx:p.mmPerPx,calibration:p.calibration};});
    observations.calibration=sourcePage;
    // 1e-3 是既有 UI 點取校準的浮點比率精度；其後原生幾何仍逐整數 mm 精確比較。
    check('20MM_PER_UNIT',Math.abs(sourcePage.mmPerPx-spec.page.mmPerUnit)<1e-3&&sourcePage.calibration.distanceMm===spec.calibration.distanceMm,{expected:spec.page.mmPerUnit,actual:sourcePage});
    check('SAME_SOURCE',sourcePage.sourceId===pdfHash&&sourcePage.page===1&&sourcePage.rot===0,{page:sourcePage});
  });
  for(const r of spec.rooms)await step('ROOM_'+r.key,async check=>{
    const bid=lineage.rooms.at(-1)?.bid??observations.traceBoundary;
    await ui.face(bid);await ui.fitReference();await ui.check('#faceSnapToggle',false);
    const before=await ui.checkpoint(),old=await readLineage();
    await ui.pick('#roomNewMethod','manual');await ui.click('#roomNew');
    for(const p of r.polygonPlan)await ui.drawPoint(p);
    ui.pendingPrompt={message:'新房間名稱',value:r.label};await ui.closeRight();await ui.click('#faceDraftFinish');
    await ui.wait(()=>!!document.querySelector('#roomConfirm:not(:disabled)'));
    check('PREVIEW_ZERO_WRITE',cpSame(before,await ui.checkpoint()),{before});
    await ui.click('#roomConfirm');await ui.wait(()=>!document.querySelector('#roomConfirm'));
    const after=await readLineage(),added=after.rooms.filter(x=>!old.rooms.some(y=>y.id===x.id));
    if(added.length!==1)ui.gap({reason:'未取得唯一新增房間身分',old,after});
    const row=added[0],boundary=await ui.query('boundary '+row.bid),expected=worldOutline(spec,r,sourcePage);
    check('OUTLINE',boundary.loops?.length===1&&sameRing(boundary.loops[0].verts,expected),{native:boundary,expected});
    const continuation=C.continues(old,after);check('LINEAGE',continuation.ok&&after.rooms.length===old.rooms.length+1,{continuation,after});
    observations.rooms[r.key]={...row,outline:expected,boundary};lineage=after;
  });
  await step('FEATURES',async check=>{
    const r=spec.rooms.find(r=>r.holes.length),state=roomState(r),before=lineage;
    await ui.face(state.bid);await ui.fitReference();await ui.check('#faceSnapToggle',false);
    await ui.click('[data-face-tool="hole"]');await ui.dragPdf(...planRect(r,r.holes[0].rectLocalMm));
    const boundary=await ui.query('boundary '+state.bid),box=worldRect(r,r.holes[0].rectLocalMm),expectedHole=[[box[0],box[1]],[box[2],box[1]],[box[2],box[3]],[box[0],box[3]]];
    check('HOLE',boundary.loops?.length===2&&sameRing(boundary.loops[0].verts,state.outline)&&sameRing(boundary.loops[1].verts,expectedHole),{boundary,expectedHole});
    state.boundary=boundary;state.hole=expectedHole;
    const created=[];
    for(const owner of spec.rooms)for(const [kind,items] of [['column',owner.columns],['beam',owner.beams]])for(const item of items){
      await ui.general();await ui.click(await ui.visible('#btnCreateObject')?'#btnCreateObject':'#mobileCreateObject');await ui.click(kind==='column'?'#btnNewColumn':'#btnNewBeam');
      const rect=worldRect(owner,item.rectLocalMm),objects0=await ui.query('objects');
      await ui.pick('#rcSpace','0');await ui.fill('#rcW',kind==='column'?rect[2]-rect[0]:rect[3]-rect[1]);await ui.fill('#rcD',kind==='column'?rect[3]-rect[1]:item.topZMm-item.bottomZMm);
      if(kind==='column'){for(const [k,v] of [['X',rect[0]],['Y',rect[1]],['Z0',item.bottomZMm],['Z1',item.topZMm]])await ui.fill('#rc'+k,v);}
      else {await ui.pick('#rcAxis','x');for(const [k,v] of [['A',rect[0]],['B',rect[2]],['C',(rect[1]+rect[3])/2],['Top',item.topZMm]])await ui.fill('#rc'+k,v);}
      await ui.click('#rcSubmit');await ui.wait(()=>document.querySelector('#rcDialog').hidden||!document.querySelector('#rcErr').hidden);
      if(await ui.visible('#rcErr'))ui.gap({reason:'RC 建立被明確拒絕',error:await ui.read('#rcErr')});
      const objects=await ui.query('objects'),key=kind==='column'?'columns':'beams';
      if(!Array.isArray(objects0[key])||!Array.isArray(objects[key]))ui.gap({reason:'RC 原生讀取不完整',objects});
      const rows=objects[key].filter(x=>!objects0[key].some(y=>y.id===x.id));
      if(rows.length!==1)ui.gap({reason:'沒有唯一新 RC 身分',kind,rows});
      const expected=[rect[0],rect[1],item.bottomZMm,rect[2],rect[3],item.topZMm];
      created.push({kind,record:rows[0],expected});roomState(owner).obstacles??=[];roomState(owner).obstacles.push((kind==='column'?'c':'b')+rows[0].id);
    }
    check('RC',created.length===2&&created.every(x=>equal(x.record.box,x.expected)),{created});
    const keep=await unchangedRooms(before,state.bid),after=await readLineage();
    check('PREVIOUS_RETAINED',keep.ok&&after.rooms.length===5&&after.rooms.some(x=>x.id===state.id&&x.bid===state.bid),{keep,after});
    lineage=after;observations.obstacles=created;
  });
  for(const r of spec.rooms)await step('PLACE_'+r.key,async check=>{
    const state=roomState(r),before=await ui.query('boundary '+state.bid);
    await ui.face(state.bid);await ui.tab('prop');await ui.click('[data-place-preset="天花"]');
    for(const [k,v] of [['X',0],['Y',0],['Z',spec.finishZMm]])await ui.fill('#placeO'+k,v);
    await ui.click('#placeSubmit');await ui.pause(400);
    const scene=(await ui.checkpoint()).scene,placements=scene.split(/\r?\n/).filter(l=>new RegExp('^placement \\d+ on boundary '+state.bid+' ').test(l));
    check('FRAME',placements.length===1&&placements[0].includes('origin 0 0 '+spec.finishZMm+' u +x v +y'),{placements});
    const keep=await unchangedRooms(lineage),after=await ui.query('boundary '+state.bid);check('PREVIOUS_RETAINED',equal(before.loops,after.loops)&&before.kind===after.kind&&keep.ok,{keep});
  });
  await step('SOURCES',async check=>{
    const first=roomState(spec.rooms[0]),before=await ui.checkpoint();await ui.product(first.bid);
    const summary=await ui.page.evaluate(()=>[...document.querySelectorAll('[data-pf-workspace] summary')].findIndex(e=>e.textContent.includes('來源與本片能力')));
    if(summary>=0){const selector='[data-pf-workspace] details:has([data-pf-action="sources"])';if(!await ui.read(selector,'open'))await ui.click(selector+' summary');}
    await ui.click(A('sources'));await ui.lessons();await ui.click('[data-ew-section="materials"]');await ui.click('[data-ew-new-material="panel"]');
    await ui.fill('#ewField-material-name','H7 同案面材');for(const key of ['width','length','thickness'])await ui.fill('#ewField-material-'+key,spec.materials.panel[key]);
    await ui.click('#ewPreview');await ui.wait(()=>!!document.querySelector('#ewReviewed:not(:disabled)'));await ui.check('#ewReviewed');await ui.click('#ewConfirm');
    await ui.wait(()=>!document.querySelector('#ewConfirm')||document.querySelector('#ewConfirm').disabled);
    const eng=await panelState(),panel=findPanel(eng.materials,spec.materials.panel);
    check('PANEL_FIXED',panel!==null,{materials:eng.materials,expected:spec.materials.panel});
    materialRef={id:panel.id,version:panel.version};await ui.click('#ewClose');
    await prepareThreshold(ui,first.bid);await ui.wait(()=>!!document.querySelector('#paramReturnToPanelFill'));await ui.lessons();await ui.click('#paramPreview');await ui.wait(()=>!!document.querySelector('#paramConfirm:not(:disabled)'));await ui.click('#paramConfirm');
    await ui.wait(()=>!document.querySelector('#paramConfirm')||document.querySelector('#paramConfirm').disabled);
    const parameters=(await panelState()).parameters,fields=parameters.flatMap(p=>p.fields.filter(f=>f.type==='dimension'&&f.value?.num===String(spec.materials.thresholdMm)&&f.value?.den==='1').map(f=>({parameterId:p.id,fieldId:f.id,value:f.value})));
    check('THRESHOLD',fields.length===1,{fields});threshold={parameterId:fields[0].parameterId,fieldId:fields[0].fieldId};
    await ui.click('#paramReturnToPanelFill');await ui.pause(400);if(await ui.visible(A('close')))await ui.click(A('close'));
    const after=await ui.checkpoint();check('ZERO_GEOMETRY',equal(physical(before.scene),physical(after.scene)),{before:physical(before.scene),after:physical(after.scene)});
    observations.sources={materialRef,threshold};lastPanel=await ui.panel();
  });
  for(const r of spec.rooms)await step('FILL_'+r.key,async check=>{
    const room=roomState(r),before=await ui.checkpoint(),prior=lastPanel;await ui.product(room.bid);
    await ui.fill(F('name'),'H7 '+r.label+' 完成面');for(const [i,v] of [[0,0],[1,0],[2,spec.finishZMm]])await ui.fill(F('origin.'+i),v);
    for(const [key,value] of [['U','+X'],['V','+Y'],['N','+Z'],['side',String(spec.structureSide)]])await ui.pick(F(key),value);
    for(const ref of room.obstacles||[])await ui.check(`[data-pf-obstacle="${ref}"]`);
    await ui.check(F('fill'));await ui.pick(F('panel'),JSON.stringify([materialRef.id,materialRef.version]));await ui.pick(F('lengthAlong'),r.layout.lengthAlong);
    const origin=[Math.min(...room.outline.map(p=>p[0])),Math.min(...room.outline.map(p=>p[1]))];
    for(let i=0;i<2;i++)await ui.fill(F('fillOrigin.'+i),origin[i]);
    await ui.pick(F('gap.kind'),'literal');await ui.fill(F('gap.value'),spec.materials.gap);await ui.pick(F('pattern'),r.layout.pattern);
    if(r.layout.pattern==='stagger'){await ui.pick(F('staggerAxis'),r.layout.stagger.axis);await ui.pick(F('stagger.kind'),'literal');await ui.fill(F('stagger.value'),r.layout.stagger.valueMm);}
    await ui.pick(F('threshold'),threshold.parameterId+':'+threshold.fieldId);await ui.check(F('host'));await ui.pick(F('h.kind'),'literal');await ui.fill(F('h.value'),spec.materials.timber.depth);
    await ui.click(A('preview'));await ui.phase('data-pf-status',['confirmable']);
    check('PREVIEW_ZERO_WRITE',cpSame(before,await ui.checkpoint()),{before});
    await ui.click(A('confirm'));await ui.phase('data-pf-status',['committed']);
    const middle=await ui.panel(),finish=middle.finishSurfaces.filter(f=>f.boundaryId===room.bid),fills=middle.panelFills.filter(f=>finish.some(v=>v.id===f.definition.finishSurfaceId)),hosts=middle.derivedPlacements.filter(h=>fills.some(f=>f.definition.id===h.definition.fillId));
    check('FORMAL',finish.length===1&&fills.length===1&&hosts.length===1&&fills[0].definition.pattern===r.layout.pattern&&equal(fills[0].definition.panel,materialRef)&&equal(fills[0].definition.threshold,threshold)&&equal(fills[0].definition.origin,origin)&&fills[0].definition.gap===spec.materials.gap&&(r.layout.pattern!=='stagger'||equal(fills[0].definition.stagger,{axis:r.layout.stagger.axis,value:r.layout.stagger.valueMm})),{finish,fills,hosts});
    // 主格只能承接剛才已確認的正式鏈；不另造一份鋪排。
    await ui.click(A('close'));await ui.product(room.bid);await ui.check(F('createGrid'));
    await ui.pick(F('gridMainAlong'),r.layout.pattern==='stagger'?'u':'v');
    const beforeGrid=await ui.checkpoint();await ui.click(A('preview'));await ui.phase('data-pf-status',['confirmable']);
    if(!cpSame(beforeGrid,await ui.checkpoint()))ui.gap({reason:'來源主格預覽已寫入'});
    await ui.click(A('confirm'));await ui.phase('data-pf-status',['committed']);
    const after=await ui.panel(),chain=readChain(after,room.bid);
    check('GRID',chain!==null&&chain.fillId===fills[0].definition.id&&chain.hostId===hosts[0].definition.id,{chain});
    const keep=await unchangedRooms(lineage);check('RETAINED',keepsDefinitions(prior,after)&&keepsDefinitions(middle,after)&&keep.ok,{keep});
    room.chain=chain;lastPanel=after;await ui.click(A('close'));await artifacts.json('panel-state.json',lastPanel);
  });
  await step('BATCH',async check=>{
    await ui.general();
    // 基底與 #510 均無此 UI。以下是給 H2/H4 套用端的最小可觀測 hook 契約，
    // 沒有 hook 就在本步具名紅；不呼叫批次原生命令、逐房提交或刪除先前成果來替代。
    await ui.openBatch(journal.report().metadata.source.version);
    for(const r of spec.rooms){const room=roomState(r);await ui.check(`[data-ft-batch-source="${room.chain.fillId}"]`);}
    for(const [key,value] of [['timberWidth',spec.materials.timber.width],['timberDepth',spec.materials.timber.depth],['maxSecondarySpacing',spec.materials.maxSecondarySpacing]])await ui.fill(`[data-ft-batch-field="${key}"]`,value);
    await ui.check('[data-ft-batch-materials]');
    const selected=await ui.page.evaluate(()=>[...document.querySelectorAll('[data-ft-batch-source]:checked')].map(e=>({fillId:Number(e.getAttribute('data-ft-batch-source')),bid:Number(e.getAttribute('data-source-boundary')),hostId:Number(e.getAttribute('data-host-id')),gridId:Number(e.getAttribute('data-grid-id'))})));
    check('SOURCE_CHAINS',selected.length===5&&spec.rooms.every(r=>selected.some(x=>x.bid===roomState(r).bid&&x.fillId===roomState(r).chain.fillId&&x.hostId===roomState(r).chain.hostId&&x.gridId===roomState(r).chain.gridId)),{selected});
    preBatch=await ui.checkpoint();await ui.click('[data-ft-batch-action="preview"]');await ui.phase('data-ft-batch-status',['confirmable']);
    check('PREVIEW_ZERO_WRITE',cpSame(preBatch,await ui.checkpoint()),{before:preBatch});
    await ui.click('[data-ft-batch-action="cancel"]');await ui.phase('data-ft-batch-status',['editing','cancelled']);
    check('CANCEL_ZERO_WRITE',cpSame(preBatch,await ui.checkpoint())&&keepsDefinitions(lastPanel,await ui.panel()),{});
    // 取消清除選擇時須由使用者控制重新明選同一批正式來源，不變更資料。
    for(const r of spec.rooms)await ui.check(`[data-ft-batch-source="${roomState(r).chain.fillId}"]`);
    await ui.click('[data-ft-batch-action="preview"]');await ui.phase('data-ft-batch-status',['confirmable']);
    const preview=await ui.page.evaluate(()=>({status:document.querySelector('[data-ft-batch-status]')?.getAttribute('data-ft-batch-status'),rows:[...document.querySelectorAll('[data-ft-batch-preview-face]')].map(e=>Number(e.getAttribute('data-ft-batch-preview-face'))),error:document.querySelector('[data-ft-batch-error]')?.textContent||''}));
    check('CONFIRMABLE',preview.status==='confirmable'&&idsEqual(preview.rows,spec.rooms.map(r=>roomState(r).bid))&&cpSame(preBatch,await ui.checkpoint()),{preview});
    await ui.click('[data-ft-batch-action="confirm"]');await ui.phase('data-ft-batch-status',['committed']);postBatch=await ui.checkpoint();
    check('ONE_HISTORY',postBatch.undo===preBatch.undo+1&&postBatch.scene!==preBatch.scene,{before:preBatch,after:postBatch});
    const references=await ui.query('references');nativeMembers=C.nativeRows(references);nativeFingerprint=references.sourceFingerprint;
    check('ALL_HOSTS',nativeMembers.length>0&&idsEqual([...new Set(nativeMembers.map(x=>x.surface))],spec.rooms.map(r=>roomState(r).chain.hostId))&&nativeMembers.every(x=>x.A===spec.materials.timber.width&&x.B===spec.materials.timber.depth),{nativeMembers});
    const keep=await unchangedRooms(lineage);check('RETAINED',keepsDefinitions(lastPanel,await ui.panel())&&keep.ok,{keep});
    observations.native={fingerprint:nativeFingerprint,members:nativeMembers,references};await artifacts.json('native-members.json',observations.native);await ui.click('[data-ft-batch-action="close"]');
  });
  await step('UNDO_REDO',async check=>{
    await ui.general();await ui.click('#btnUndo');const undone=await ui.checkpoint();check('UNDO_EXACT',undone.scene===preBatch.scene&&undone.undo===preBatch.undo&&keepsDefinitions(lastPanel,await ui.panel()),{undone});
    await ui.click('#btnRedo');const redone=await ui.checkpoint(),references=await ui.query('references'),members=C.nativeRows(references),comparison=C.sameMembers(nativeMembers,members);
    check('REDO_EXACT',redone.scene===postBatch.scene&&redone.undo===postBatch.undo&&comparison.ok,{redone,comparison});nativeFingerprint=references.sourceFingerprint;
  });
  await step('GENERAL',async check=>{
    await ui.general();await ui.key('f');
    const cards=await ui.page.evaluate(bids=>bids.map(bid=>({bid,ids:[...document.querySelectorAll(`.ocard[data-kind="boundary"][data-id="${bid}"] [data-skeleton-timber]`)].map(e=>Number(e.getAttribute('data-skeleton-timber')))})),spec.rooms.map(r=>roomState(r).bid));
    check('ALL_IDS',cards.every(card=>{const room=Object.values(observations.rooms).find(r=>r.bid===card.bid);return idsEqual(card.ids,nativeMembers.filter(t=>t.surface===room.chain.hostId).map(t=>t.id));}),{cards});
    const room=roomState(spec.rooms[0]),t=nativeMembers.find(t=>t.surface===room.chain.hostId);await ui.closeRight();
    await ui.click(`.ocard[data-kind="boundary"][data-id="${room.bid}"] [data-skeleton-timber="${t.id}"]`);await ui.right();
    const shown=await ui.page.evaluate(id=>{const root=document.querySelector(`[data-skeleton-inspector="${id}"]`);return root?{length:Number(root.querySelector('[data-skeleton-length]')?.getAttribute('data-skeleton-length')),section:root.querySelector('[data-skeleton-section]')?.getAttribute('data-skeleton-section'),source:root.querySelector('[data-skeleton-source]')?.getAttribute('data-skeleton-source')}:null;},t.id);
    const source=`timber:${t.id}>placement:${t.surface}>panel-fill:${room.chain.fillId}>finish-surface:${room.chain.finishId}>boundary:${room.bid}`;
    check('SELECT_EXACT',shown!==null&&shown.length===t.L&&shown.section===t.A+'x'+t.B&&shown.source===source,{shown,expected:{...t,source}});
  });
  for(const r of spec.rooms)await step('FACE_'+r.key,async check=>{
    const room=roomState(r),expected=nativeMembers.filter(t=>t.surface===room.chain.hostId);await ui.face(room.bid);await ui.click('[data-face-tool="select"]');await ui.click('#workspaceFitButton');
    const reply=await ui.query('surfaces'),hosts=reply.surfaces?.filter(s=>s.derived===true&&s.sourceBoundaryId===room.bid);
    check('NATIVE_READMODEL',Array.isArray(hosts)&&hosts.length===1&&hosts[0].id===room.chain.hostId&&hosts[0].readModel==='complete'&&Array.isArray(hosts[0].timbers),{hosts});
    const painted=await ui.page.evaluate(()=>[...document.querySelectorAll('#faceEditorSvg [data-face-skeleton-visual]')].map(e=>({id:Number(e.getAttribute('data-face-skeleton-visual')),rect:[Number(e.getAttribute('x')),Number(e.getAttribute('y')),Number(e.getAttribute('width')),Number(e.getAttribute('height'))]})));
    const native=hosts[0].timbers;
    check('ALL_IDS',idsEqual(painted.map(t=>t.id),expected.map(t=>t.id))&&painted.every(p=>{const n=native.find(n=>n.id===p.id),q=n?.sourceRect;return Array.isArray(q)&&equal(p.rect,[q[0],q[1],q[2]-q[0],q[3]-q[1]]);}),{painted,native});
    const t=expected[0];await ui.closeRight();await ui.click(`[data-face-skeleton-timber="${t.id}"][data-face-skeleton-host="${t.surface}"]`);await ui.right();
    const shown=await ui.page.evaluate(id=>{const root=document.querySelector(`[data-face-skeleton-inspector="${id}"]`);return root?{length:Number(root.querySelector('[data-face-skeleton-length]')?.getAttribute('data-face-skeleton-length')),section:root.querySelector('[data-face-skeleton-section]')?.getAttribute('data-face-skeleton-section'),source:root.querySelector('[data-face-skeleton-source]')?.getAttribute('data-face-skeleton-source')}:null;},t.id);
    const source=`timber:${t.id}>placement:${t.surface}>panel-fill:${room.chain.fillId}>finish-surface:${room.chain.finishId}>boundary:${room.bid}`;
    check('SELECT_EXACT',shown!==null&&shown.length===t.L&&shown.section===t.A+'x'+t.B&&shown.source===source,{shown,expected:{...t,source}});
  });
  for(const r of spec.rooms)await step('SPACE_'+r.key,async check=>{
    const room=roomState(r),expected=nativeMembers.filter(t=>t.surface===room.chain.hostId),old=await ui.metadata();
    await ui.face(room.bid);await ui.tab('prop');await ui.click('[data-fp-build]');await ui.pause(400);
    if(await ui.visible('#smConfirmProjection')){await ui.pick('#smProjectionView','top');await ui.click('#smConfirmProjection');}
    if(await ui.visible('#smTabSetup'))await ui.click('#smTabSetup');
    const snapshot=await ui.page.evaluate(()=>SpaceModelWorkspace.snapshot());
    check('SAME_IDS',idsEqual(snapshot.timberCandidates.map(t=>t.id),expected.map(t=>t.id)),{snapshot,expected});
    await ui.fill('#smModelName','H7 視圖 '+r.label);await ui.fill('#smBottom',spec.roomBottomZMm);await ui.fill('#smHeight',spec.roomTopZMm-spec.roomBottomZMm);
    if(!await ui.read('#smBoundaryAdvanced','open'))await ui.click('#smBoundaryAdvanced > summary');
    await ui.pick('#smFloor','calculation-cap');await ui.pick('#smCeiling','calculation-cap');await ui.check('#smWallsEnabled',false);await ui.check('#smIncludeTimbers');
    // 此處是獨立的唯讀視圖快照；明選孔的模型用途，不從保存模型反向建立 live 完成面。
    if(r.holes.length)await ui.pick('#smHoles','through');
    const edges=await ui.page.evaluate(()=>[...document.querySelectorAll('[data-sm-edge]')].map(e=>e.getAttribute('data-sm-edge')));for(const edge of edges)await ui.check(`[data-sm-edge="${edge}"]`);
    await ui.click('#smPreview');await ui.wait(()=>['preview','error'].includes(SpaceModelWorkspace.snapshot().phase));
    if(await ui.page.evaluate(()=>SpaceModelWorkspace.snapshot().phase)!=='preview')ui.gap({reason:'3D 預覽被拒絕',message:await ui.read('#smStatus')});
    await ui.check('#smConfirmFaces');await ui.click('#smCreate');await ui.wait(()=>['created','error'].includes(SpaceModelWorkspace.snapshot().phase));
    const now=await ui.metadata(),added=now.models.filter(m=>!old.models.some(o=>o.id===m.id));
    if(added.length!==1)ui.gap({reason:'沒有唯一新增模型快照',models:now.models});
    const model=added[0],refs=observations.native.references.timbers.filter(t=>expected.some(e=>e.id===t.id)),comparison=require('./stage2_mesh_contract.cjs').verifyTimberMeshes(model.result?.timbers?.derived?.objects,refs);
    check('NATIVE_GEOMETRY',comparison.ok&&idsEqual(model.input.timbers?.map(t=>t.id)||[],expected.map(t=>t.id)),{comparison,modelId:model.id});
    if(await ui.visible('#smTabPreview'))await ui.click('#smTabPreview');
    await ui.check('#smShowSpace',false);await ui.check('#smShowWalls',false);await ui.check('#smShowTimbers',true);
    const on=await ui.page.evaluate(()=>({viewer:SpaceModelWorkspace.snapshot().viewer,image:document.getElementById('smCanvas').toDataURL()}));
    await ui.check('#smShowTimbers',false);const off=await ui.page.evaluate(()=>({viewer:SpaceModelWorkspace.snapshot().viewer,image:document.getElementById('smCanvas').toDataURL()}));
    await ui.check('#smShowTimbers',true);
    const bounds={min:[0,1,2].map(a=>Math.min(...comparison.corners.map(p=>p[a]))),max:[0,1,2].map(a=>Math.max(...comparison.corners.map(p=>p[a])))};
    check('VISIBLE',on.viewer.objectCount===expected.length&&off.viewer.objectCount===0&&on.image!==off.image&&equal(on.viewer.bounds,bounds),{on:{viewer:on.viewer,canvasSha256:sha(on.image)},off:{viewer:off.viewer,canvasSha256:sha(off.image)},bounds});
    room.modelId=model.id;await artifacts.json('space-'+r.key+'.json',model);await ui.click('#smClose');
  });
  const scheduleUnion=[];
  for(const r of spec.rooms)await step('SCHEDULE_'+r.key,async check=>{
    const room=roomState(r),before=await ui.checkpoint();await ui.face(room.bid);await ui.tab('components');await ui.click('[data-component-tab="timber"]');await ui.pick('#timberScheduleScope','source');await ui.pick('#timberScheduleUnit','mm');
    const schedule=await ui.page.evaluate(()=>feTimberScheduleSnapshot()),expected=nativeMembers.filter(t=>t.surface===room.chain.hostId),comparison=C.sameMembers(expected,schedule.rows);
    check('EXACT_ROWS',comparison.ok&&schedule.boundaryId===room.bid,{comparison,schedule});scheduleUnion.push(...schedule.rows);
    check('ZERO_WRITE',cpSame(before,await ui.checkpoint()),{});
    await ui.pick('#timberScheduleOrder','cutting',true);await ui.wait(()=>!!document.querySelector('#cuttingDialog[open]'));
    const scopes=await ui.page.evaluate(()=>[...document.querySelectorAll('#cuttingScopes li')].map(e=>e.textContent));
    check('CUTTING_SCOPE',scopes.some(t=>t.startsWith('承載面 '+room.chain.hostId+'：')),{scopes});
    if(r.key!=='dining')await ui.click('#cuttingDialog button[aria-label="關閉裁切與採購"]');
  });
  await step('PURCHASE',async check=>{
    const union=C.sameMembers(nativeMembers,scheduleUnion);
    if(!union.ok)ui.gap({reason:'五份來源面料單不能精確組成整屋原生成員',union});
    const before=await ui.checkpoint();
    for(const [key,value] of [['kerf',3],['allowance',2],['minRemnant',500]])await ui.fill(`#cuttingGlobals [data-setting="${key}"]`,value);
    await ui.click('#cuttingAddStock');
    const stocks=await ui.page.evaluate(()=>[...document.querySelectorAll('#cuttingStocks [data-stock-key]')].map(e=>e.getAttribute('data-stock-key')));
    if(stocks.length!==1)ui.gap({reason:'本次新增原材必須唯一',stocks});
    const stock=`#cuttingStocks [data-stock-key="${stocks[0]}"]`;
    for(const [label,value] of [['名稱','H7 明設新料'],['截面 A mm',spec.materials.timber.width],['截面 B mm',spec.materials.timber.depth],['新料長度 mm',6000],['原廠端修整 mm',10]])await ui.fill(stock+` input[aria-label="${label}"]`,value);
    await ui.pick(stock+' select[aria-label="材料鍵"]','unset');await ui.click('#cuttingSave');
    const metadata=await ui.metadata(),settings=metadata.cutting;
    if(!settings||settings.kerf!==3||settings.allowance!==2||settings.minRemnant!==500||settings.stockTypes.length!==1||settings.stockTypes[0].length!==6000||settings.stockTypes[0].endTrim!==10||settings.stockTypes[0].material!==null||settings.remnants.length)ui.gap({reason:'裁切明設設定沒有完整保存',settings});
    const priorText=await ui.read('#cuttingStatus');await ui.click('#cuttingCalculate');
    await ui.wait(text=>document.getElementById('cuttingStatus')?.textContent!==text,priorText);
    const status=await ui.read('#cuttingStatus'),table=await ui.page.evaluate(()=>[...document.querySelectorAll('#cuttingPlan tr[data-cutting-timber]')].map(e=>({id:Number(e.getAttribute('data-cutting-timber')),values:[...e.querySelectorAll('td')].map(e=>e.textContent)})));
    check('PLAN_COMPLETE',status.startsWith('COMPLETE')&&await ui.read('#cuttingExport','disabled')===false&&idsEqual(table.map(r=>r.id),nativeMembers.map(t=>t.id))&&table.every(row=>{const t=nativeMembers.find(t=>t.id===row.id);return Number(row.values[1])===t.surface&&Number(row.values[2])===t.L;}),{status,table});
    const csvFile=path.join(outputDir,'whole-house.csv'),download=await ui.download('#cuttingExport',csvFile);artifacts.recordFile(csvFile);
    const refs=await ui.query('references'),currentMembers=C.nativeRows(refs),comparison=C.sameMembers(nativeMembers,currentMembers);
    const settingsFingerprint=await ui.page.evaluate(()=>CuttingSettings.fingerprint(ReferenceWorkspace.readFeatureAttachment(CuttingSettings.KIND)));
    const verdict=C.verifyPurchase(fs.readFileSync(csvFile,'utf8'),currentMembers,{worldFingerprint:refs.sourceFingerprint,settingsFingerprint,minRemnant:settings.minRemnant});
    const after=await ui.checkpoint();
    check('EXACT_CONSERVATION',verdict.ok&&comparison.ok&&before.scene===after.scene&&refs.sourceFingerprint===nativeFingerprint,{verdict,comparison,download,settingsFingerprint,worldFingerprint:refs.sourceFingerprint});
    observations.purchase={settings,settingsFingerprint,verdict,download,worldFingerprint:refs.sourceFingerprint,coverageNote:'CSV 不含 context/revision/material terminal；本步另核同一隔離專案的 dump、原生成員與目前設定。未宣稱全球最優。'};
    await ui.click('#cuttingDialog button[aria-label="關閉裁切與採購"]');
  });
  await step('SAVE',async check=>{
    const before=await ui.checkpoint(),metadata=await ui.metadata(),panel=await ui.panel(),references=await ui.query('references');
    await ui.general();await ui.click('#fileMenuBtn');
    const file=path.join(outputDir,'whole-house.gcanvas'),download=await ui.download('#btnSaveProject',file);artifacts.recordFile(file);
    check('BYTES',download.bytes>0&&download.suggested.endsWith('.gcanvas'),{download});
    check('UNCHANGED',cpSame(before,await ui.checkpoint())&&equal(metadata,await ui.metadata()),{});
    saved={file,download,checkpoint:before,metadata,panel,members:C.nativeRows(references)};observations.saved={download,sceneSha256:sha(before.scene)};await artifacts.json('saved-state.json',saved);
  });
  await step('COLD_OPEN',async check=>{
    if(typeof coldRestart!=='function')throw new HarnessFailure('H7_COLD_RESTART_REQUIRED');
    observations.requests=ui.requests;const reopened=await coldRestart();ui.bind(reopened.page,reopened.cdp);
    check('NEW_PROCESS',reopened.runtimeBefore.pid!==reopened.runtimeAfter.pid&&reopened.runtimeBefore.session!==reopened.runtimeAfter.session&&reopened.runtimeBefore.version===reopened.runtimeAfter.version&&reopened.runtimeAfter.fresh===true,{before:reopened.runtimeBefore,after:reopened.runtimeAfter});
    if(sha(fs.readFileSync(saved.file))!==saved.download.sha256)throw new HarnessFailure('H7_SAVED_FILE_CHANGED');
    await ui.lessons();await ui.fileMenu('#btnOpenProject',saved.file);
    await ui.wait(id=>ReferenceWorkspace.getProjectState().id===id&&!oc.busy&&!ReferenceWorkspace.getModelOperationState().blocked,saved.metadata.projectId);
    const after=await ui.checkpoint(),metadata=await ui.metadata(),panel=await ui.panel(),refs=await ui.query('references'),comparison=C.sameMembers(saved.members,C.nativeRows(refs));
    check('SCENE_EXACT',after.scene===saved.checkpoint.scene,{beforeSha256:sha(saved.checkpoint.scene),afterSha256:sha(after.scene)});
    check('METADATA_EXACT',equal(metadata,saved.metadata)&&equal(definitions(panel),definitions(saved.panel)),{metadata});
    check('NATIVE_EXACT',comparison.ok&&refs.sourceFingerprint===nativeFingerprint,{comparison,fingerprint:refs.sourceFingerprint});
    observations.cold={runtime:reopened.runtimeAfter,sceneSha256:sha(after.scene),requests:ui.requests};
  });
  await artifacts.json('observations.json',observations);
  return observations;
}
