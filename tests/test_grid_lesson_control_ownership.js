'use strict';
// Run the shipped workspace closure. The export seam exposes owner state and
// finite presentation/read destinations, never a copied lock or current guard.
// Browser regression separately proves actual native save -> reopen -> lesson.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const P=require('../geometry-web/project-store.js');
const source=fs.readFileSync(process.env.GEOMETRY_GRID_WORKSPACE_SOURCE||path.join(__dirname,'../geometry-web/grid-system-workspace.js'),'utf8');
const boundary='window.InfiniteGridWorkspace={';
assert.equal(source.split(boundary).length,2,'one shipped workspace export');
const executable=source.replace(boundary,boundary+`__controlTest:{operation,releaseHeldControls,syncOrphanDraft,approveInputReplacement,overwriteFields,validateDraftPins,flush,
  getState:()=>state,setState:value=>{state=value;},
  ports:value=>{capture=value.capture;syncDraftState=value.sync;applicationState=value.application;reveal=value.reveal;open=value.open;}},`);
function deferred(){let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};}
function node(tag,id='',classes=[]){
  const names=new Set(classes),attributes=new Map(),writes=[];let disabled=false;
  const n={tagName:tag.toUpperCase(),id,children:[],parentElement:null,attributes,writes,value:'',textContent:'',dataset:{},open:false,
    classList:{add:(...items)=>items.forEach(v=>names.add(v)),remove:(...items)=>items.forEach(v=>names.delete(v)),contains:v=>names.has(v),
      toggle:(v,on)=>{const next=on??!names.has(v);if(next)names.add(v);else names.delete(v);return next;}},
    setAttribute:(key,value)=>attributes.set(key,String(value)),addEventListener(){},focus(){},
    append(...children){for(const child of children){child.remove();child.parentElement=this;this.children.push(child);}},
    remove(){if(this.parentElement){this.parentElement.children.splice(this.parentElement.children.indexOf(this),1);this.parentElement=null;}},
    matches(selector){return selector[0]==='#'?this.id===selector.slice(1):selector[0]==='.'?names.has(selector.slice(1)):this.tagName===selector.toUpperCase();},
    closest(selector){for(let current=this;current;current=current.parentElement)if(current.matches(selector))return current;return null;},
    querySelectorAll(selector){
      const descendants=[];const visit=parent=>{for(const child of parent.children){descendants.push(child);visit(child);}};visit(this);
      return descendants.filter(child=>selector.split(',').some(part=>{
        const terms=part.trim().split(/\s+/);return child.matches(terms.at(-1))&&(terms.length===1||!!child.parentElement?.closest(terms.slice(0,-1).join(' ')));
      }));
    },
  };
  Object.defineProperty(n,'disabled',{get:()=>disabled,set:value=>{disabled=!!value;writes.push(disabled);}});
  return n;
}
function harness({syncOrphan=false,holdRender=false}={}){
  const body=node('body'),canvas=node('div','canvasViewport'),calls=[],reached=deferred(),renderReply=deferred();body.append(canvas);
  let context={id:'same-project'},contextToken='first-context',pending=false,approval=false,objects={ok:true},attachment={schema:'grid-editor-draft/1',rawForm:{igName:' Raw 001 ',igUStep:'=1/0'}},active;
  const lesson=node('div','paramGridLesson');
  const lessonButtons=['Stage','Frame1','Frame2','Close','Open'].map(name=>node('button','paramGridLesson'+name));lesson.append(...lessonButtons);
  const document={body,createElement:tag=>node(tag),getElementById:id=>body.querySelectorAll('#'+id)[0]||null};
  const oc={busy:false,gridBindings:[]};
  const sandbox={document,oc,console,TextEncoder,apiRequest:async command=>{assert.equal(command,'objects');return objects;},window:{addEventListener(){},confirm:message=>{calls.push(['confirm',message]);return approval;}},GeometryProject:P,connection:{phase:'ready'},
    ReferenceWorkspace:{escape:value=>value,context:()=>context,getProjectState:()=>({contextToken}),
      featureConfirmationPending:()=>pending,readFeatureAttachment:()=>attachment,
      setGridDraft:(...args)=>calls.push(['setGridDraft',...args]),
      readGridDrafts:()=>({drafts:attachment?[attachment]:[],orphans:[]})},
    renderObjects:async()=>{calls.push(['render']);reached.resolve();if(holdRender)await renderReply.promise;return true;},
  };
  vm.runInNewContext(executable,sandbox,{filename:'grid-system-workspace.production.js'});
  const ui=sandbox.window.InfiniteGridWorkspace,seam=ui.__controlTest,dialog=document.getElementById('infiniteGridWorkspace');dialog.open=true;
  function mount({foreignContext=false,locked=false,orphaned=false,mode='source'}={}){
    if(foreignContext){context={id:'same-project'};contextToken='replacement-context';}
    for(const child of [...dialog.children])child.remove();
    const settings=node('div','', ['ig-settings']),footer=node('div','', ['ig-footer']),slot=node('div','paramGridLessonSlot');
    const input=node('input','igName'),select=node('select','igUStepSource'),save=node('button','igSaveSource'),preDisabled=node('button','igOriginalDisabled'),discard=node('button','igDiscardDraft'),close=node('button','igClose');
    input.value=' Raw 001 ';select.value='0:1';preDisabled.disabled=true;
    if(locked){input.disabled=true;select.disabled=true;save.disabled=true;}
    settings.append(input,select,save,preDisabled,slot);footer.append(discard);dialog.append(close,settings,footer);
    for(const id of ['igStatus','igTitle','igDraftNote','igStateText','igStateLine'])dialog.append(node('div',id));
    slot.append(lesson);
    const state={context,contextToken,mode,busy:false,initializing:false,orphaned,baseRef:{kind:'grid-system',id:0},publishTarget:null};
    seam.setState(state);active={state,input,select,save,preDisabled,discard,close,slot,controls:[close,input,select,save,preDisabled,discard]};return active;
  }
  const original=mount();
  seam.ports({capture:s=>calls.push(['capture',s]),sync:s=>{calls.push(['sync',s]);if(syncOrphan)seam.syncOrphanDraft(s);},
    application:s=>calls.push(['application',s]),reveal:(...args)=>calls.push(['reveal',...args]),
    open:async(options,committed)=>{calls.push(['open',options,committed]);mount({locked:true});return true;}});
  function lessonUntouched(){assert.ok(lessonButtons.every(button=>!button.disabled),'all five shared lesson buttons remain enabled');assert.ok(lessonButtons.every(button=>button.writes.length===0),'grid locks never write a shared lesson disabled bit');}
  return {ui,seam,oc,dialog,canvas,lesson,lessonButtons,original,calls,lessonUntouched,mount,
    moveLesson:()=>canvas.append(lesson),setPending:value=>{pending=value;},setApproval:value=>{approval=value;},setObjects:value=>{objects=value;},setAttachment:value=>{attachment=value;},
    get attachment(){return attachment;},get active(){return active;},connection:sandbox.connection,
    renderReached:reached.promise,releaseRender:()=>renderReply.resolve(),operation:run=>seam.operation(original.state,run)};
}
function restored(owner){
  for(const control of owner.controls)assert.equal(control.disabled,control===owner.preDisabled,control.id+' restores its previous disabled bit');
}
function lockSnapshot(owner,key){return Array.from(owner.state[key]||[],row=>row[0]);}

test('held operation locks grid mutations without borrowing lesson controls or admitting a second operation',async()=>{
  const h=harness(),gate=deferred();let runs=0;const task=h.operation(async()=>{runs++;await gate.promise;});
  try{
    assert.equal(h.original.state.busy,true);assert.equal(h.oc.busy,true);
    assert.ok(h.original.controls.every(control=>control.disabled));h.lessonUntouched();
    await h.operation(async()=>{runs++;});assert.equal(runs,1,'busy owner cannot dispatch another operation');
  }finally{gate.resolve();await task;}
  restored(h.original);h.lessonUntouched();assert.equal(h.oc.busy,false);assert.equal(h.original.state.busy,false);
});

test('K2a M14b replacement requires old/new confirmation and rejects a previously lost identity',()=>{
  const h=harness(),before={kind:'grid-system',id:2,fingerprint:'a'.repeat(64),lost:true},next={kind:'grid-system',id:3,fingerprint:'b'.repeat(64)};
  h.setApproval(true);assert.equal(h.seam.approveInputReplacement(before,{...before,lost:undefined}),false);assert.equal(h.calls.length,0);
  const parameter={kind:'parameter-field',parameterId:2,fieldId:1,fingerprint:'a'.repeat(64),lost:true};
  assert.equal(h.seam.approveInputReplacement(parameter,{...parameter,fieldId:2,lost:undefined}),false);
  h.setApproval(false);assert.equal(h.seam.approveInputReplacement(before,next),false);
  assert.match(h.calls.at(-1)[1],/"before"/);assert.match(h.calls.at(-1)[1],/"after"/);
  h.setApproval(true);assert.equal(h.seam.approveInputReplacement(before,next),true);
});

test('K2a M15 two-way comparison follows integer and signed-cell parsing rather than raw spelling',()=>{
  const h=harness(),raw={igUStep:'1830 ',igCellI:' 001 ',igCellJ:'1e',igName:' room '};
  const same=h.seam.overwriteFields(raw,{igUStep:'1830',igCellI:'1',igCellJ:'0',igName:'room'});
  assert.deepEqual(Array.from(same,r=>r.field),['igCellJ']);
  const different=h.seam.overwriteFields(raw,{igUStep:'915',igCellI:'1',igCellJ:'0',igName:'room'});
  assert.equal(different[0].raw,'1830 ');assert.equal(different[0].current,'915');
});

test('K2a M05 changed input pin blocks preview until an explicitly selected current pin is recorded',async()=>{
  const h=harness(),row={id:1,mode:'infinite',name:'current',mainAlong:null,uDefinition:{source:'repeat',step:915,phase:0},vDefinition:{source:'none'}};
  const s=h.original.state;s.draftId='stale';s.source=row;s.initialRaw='not-the-form';s.rawOverrides=new Map();
  const rawForm=Object.fromEntries(P.Features.sourceFields.map(f=>[f,'']));rawForm.igUStepSource='2:1';
  const field={id:1,value:915},objects={ok:true,gridSystems:[row],parameters:[{id:2,card:{id:2,fields:[field]}}]};h.setObjects(objects);
  const stale={schema:P.Features.GRID_SCHEMA,draftId:'stale',kind:'source',intent:'edit',baseRef:null,inputRefs:[{kind:'parameter-field',parameterId:2,fieldId:1,fingerprint:'a'.repeat(64)}],rawForm};h.setAttachment(stale);
  await assert.rejects(()=>h.seam.validateDraftPins(s),/已變更／遺失/);
  const next={...stale.inputRefs[0],fingerprint:await P.sha(new TextEncoder().encode(JSON.stringify([2,field])))};
  h.setApproval(false);assert.equal(h.seam.approveInputReplacement(stale.inputRefs[0],next),false);
  assert.equal(stale.inputRefs[0].fingerprint,'a'.repeat(64));
  h.setApproval(true);assert.equal(h.seam.approveInputReplacement(stale.inputRefs[0],next),true);stale.inputRefs=[next];
  assert.equal((await h.seam.validateDraftPins(s)).draftId,'stale');
});

test('K2a M12 a late flush from the retired draft cannot write after another draft owns the editor',()=>{
  const h=harness(),old=h.original.state;Object.assign(old,{draftId:'old',draftSchema:P.Features.GRID_SCHEMA,baseRef:null,inputPins:new Map(),rawOverrides:new Map()});
  h.mount();assert.equal(h.seam.flush(old),undefined);assert.equal(h.calls.some(([name])=>name==='setGridDraft'),false);
  const ref={kind:'grid-system',id:1,fingerprint:'a'.repeat(64)};old.inputPins.set('grid-system:1',ref);
  h.setAttachment({draftId:'old',inputRefs:[{...ref,lost:true}]});h.seam.setState(old);h.seam.flush(old);
  assert.equal(h.calls.at(-1)[2].inputRefs[0].lost,true,'immediate save folds the deletion receipt into cached editor pins');
});

test('same-owner operation failures restore original grid bits and preserve raw input',async()=>{
  for(const kind of ['sync','async']){
    const h=harness(),raw=structuredClone(h.attachment);
    await h.operation(()=>{if(kind==='sync')throw Error('native rejected');return Promise.reject(Error('native rejected'));});
    restored(h.original);h.lessonUntouched();assert.deepEqual(h.attachment,raw);assert.equal(h.original.input.value,' Raw 001 ');
    assert.equal(h.seam.getState(),h.original.state);assert.equal(h.original.state.busy,false);
    assert.equal(h.dialog.querySelectorAll('#igDraftNote')[0].textContent,'native rejected');
    assert.equal(h.dialog.querySelectorAll('#igStatus')[0].classList.contains('ig-error'),true);
  }
});

test('successful owner replacement cannot carry disabled lesson nodes or unlock the new owner',async()=>{
  for(const foreignContext of [false,true]){
    const h=harness(),gate=deferred();const task=h.operation(()=>gate.promise);
    const next=h.mount({foreignContext,locked:true}),raw=structuredClone(h.attachment);h.moveLesson();
    gate.resolve();await task;
    assert.equal(h.seam.getState(),next.state);assert.equal(h.lesson.parentElement,h.canvas);h.lessonUntouched();
    assert.ok([next.input,next.select,next.save,next.preDisabled].every(control=>control.disabled),'stale finally must not unlock foreign controls');
    assert.equal(next.input.value,' Raw 001 ');assert.deepEqual(h.attachment,raw);
    assert.equal(h.calls.filter(([name])=>name==='application').length,0,'old finally cannot paint the replacement owner');
  }
});

test('project save locking is idempotent and restores only its owned controls after the lesson moves',()=>{
  const h=harness(),raw=structuredClone(h.attachment);h.ui.setProjectBusy(true);const snapshot=h.original.state.projectControls;
  assert.deepEqual(lockSnapshot(h.original,'projectControls').map(control=>control.id),h.original.controls.map(control=>control.id));
  h.ui.setProjectBusy(true);assert.equal(h.original.state.projectControls,snapshot,'nested busy notice does not overwrite original bits');
  assert.ok(h.original.controls.every(control=>control.disabled));h.lessonUntouched();h.moveLesson();h.ui.setProjectBusy(false);
  restored(h.original);h.lessonUntouched();assert.equal(h.original.state.projectControls,null);assert.deepEqual(h.attachment,raw);
  assert.deepEqual(h.calls.map(([name])=>name),['capture','sync']);
});

test('retiring a project-save owner leaves replacement raw and locks unchanged',()=>{
  const h=harness();h.ui.setProjectBusy(true);const next=h.mount({foreignContext:true,locked:true});h.moveLesson();h.ui.setProjectBusy(false);
  h.lessonUntouched();assert.equal(h.seam.getState(),next.state);
  assert.ok([next.input,next.select,next.save].every(control=>control.disabled));assert.equal(next.input.value,' Raw 001 ');
  assert.deepEqual(h.calls,[],'old project save completion cannot capture or sync the replacement');
});

async function heldConfirmation(h){
  h.setPending(true);await h.operation(async()=>{throw Error('receipt not yet known');});
  assert.equal(h.original.state.busy,false);assert.equal(h.original.close.disabled,false,'the established pending-result return action remains available');
  assert.ok(h.original.state.heldControls);return h.original.state;
}

test('held confirmation admission waits for the result and connection, then preserves rejected raw',async()=>{
  const h=harness(),raw=structuredClone(h.attachment),s=await heldConfirmation(h);
  assert.deepEqual(lockSnapshot(h.original,'heldControls').map(control=>control.id),h.original.controls.map(control=>control.id));h.lessonUntouched();
  await h.seam.releaseHeldControls(s);assert.deepEqual(h.calls,[],'unknown receipt is not released');
  h.setPending(false);h.connection.phase='disconnected';await h.seam.releaseHeldControls(s);assert.deepEqual(h.calls,[],'offline result is not released');
  h.connection.phase='ready';await h.seam.releaseHeldControls(s);
  assert.equal(s.heldControls,null);assert.equal(s.releasing,false);restored(h.original);h.lessonUntouched();assert.deepEqual(h.attachment,raw);
  assert.deepEqual(h.calls.map(([name])=>name),['application','sync']);
});

test('recovered native commit replaces the held owner without locking the shared lesson or releasing new controls',async()=>{
  const h=harness({holdRender:true}),s=await heldConfirmation(h);s.publishTarget={kind:'grid-system',id:0};h.setPending(false);h.setAttachment(null);
  const task=h.seam.releaseHeldControls(s);await h.renderReached;
  try{assert.equal(s.releasing,true);h.lessonUntouched();await h.seam.releaseHeldControls(s);assert.equal(h.calls.length,1,'recovery read is not duplicated');}
  finally{h.releaseRender();await task;}
  const next=h.active;assert.notEqual(next.state,s);assert.equal(s.releasing,false);h.moveLesson();h.lessonUntouched();
  assert.ok([next.input,next.select,next.save].every(control=>control.disabled),'recovery cannot release controls owned by reopened workspace');
  assert.deepEqual(h.calls.map(([name])=>name),['render','reveal','open']);
  assert.equal(h.calls[2][1].system,0);assert.equal(h.calls[2][2],true);assert.equal(h.attachment,null);
});

test('a replacement during held recovery read prevents old reveal or reopen and preserves new raw',async()=>{
  const h=harness({holdRender:true}),s=await heldConfirmation(h);s.publishTarget={kind:'grid-system',id:0};h.setPending(false);h.setAttachment(null);
  const task=h.seam.releaseHeldControls(s);await h.renderReached;
  const next=h.mount({foreignContext:true,locked:true}),newRaw={schema:'grid-editor-draft/1',rawForm:{igName:'New owner',igUStep:' 1e '}};h.setAttachment(newRaw);h.moveLesson();
  h.releaseRender();await task;
  assert.equal(h.seam.getState(),next.state);assert.equal(h.attachment,newRaw);h.lessonUntouched();
  assert.ok([next.input,next.select,next.save].every(control=>control.disabled));assert.deepEqual(h.calls.map(([name])=>name),['render']);
  assert.equal(s.releasing,false);
});

test('orphan restrictions keep raw mutations locked and Discard available without disabling the shared lesson on repeat sync',()=>{
  for(const mode of ['source','binding']){
    const h=harness({syncOrphan:true}),owner=h.mount({orphaned:true,mode}),raw=structuredClone(h.attachment);
    h.seam.syncOrphanDraft(owner.state);
    assert.ok([owner.input,owner.select,owner.save,owner.preDisabled].every(control=>control.disabled));assert.equal(owner.discard.disabled,false);h.lessonUntouched();
    h.ui.setProjectBusy(true);h.ui.setProjectBusy(false);
    assert.ok([owner.input,owner.select,owner.save,owner.preDisabled].every(control=>control.disabled));assert.equal(owner.discard.disabled,false);h.lessonUntouched();
    assert.deepEqual(h.attachment,raw);assert.equal(owner.input.value,' Raw 001 ');assert.match(h.dialog.querySelectorAll('#igTitle')[0].textContent,/已遺失/);
  }
});

/* ---- 草稿份數上限的說明（2026-11-16 雲端實機核對 D14 的發現 13）----
 * 執行出貨的 draftCapacityError 本文，並核對 flush 在寫入草稿之前呼叫它。
 * 真的累積到上限時畫面顯示什麼，由核對紀錄（evidence/l4-cloud-20261116）的瀏覽器腳本另外量。 */
{
  const start=source.indexOf('  function draftCapacityError('),end=source.indexOf('  function flush(s=state){');
  const message='未完成的網格草稿已有 16 份（上限），這份輸入沒有保存。請先完成或捨棄其中一份。';
  test('草稿滿了時，新的草稿得到看得懂的說明；既有草稿與未滿時不擋',()=>{
    assert.ok(start>0&&end>start,'draftCapacityError 定義在 flush 之前');
    const capacityError=vm.runInNewContext('('+source.slice(start,end).trim()+')');
    assert.equal(capacityError(16,false,16),message);
    assert.equal(capacityError(17,false,16),message);
    assert.equal(capacityError(15,false,16),null);
    assert.equal(capacityError(0,false,16),null);
    assert.equal(capacityError(16,true,16),null,'已經存在的草稿照常更新');
    assert.equal(capacityError(3,false,3),'未完成的網格草稿已有 3 份（上限），這份輸入沒有保存。請先完成或捨棄其中一份。');
  });
  test('寫入草稿之前先檢查份數上限，上限取自共用的常數',()=>{
    const body=source.slice(end,source.indexOf('  function capture(s)'));
    const check=body.indexOf('const full=draftCapacityError(ReferenceWorkspace.readGridDrafts().drafts.length,hasDraft,F.MAX_GRID_DRAFTS);if(full)throw Error(full);');
    const write=body.indexOf('ReferenceWorkspace.setGridDraft(s.draftId,value,s.contextToken)');
    assert.ok(check>0,'flush 呼叫 draftCapacityError');
    assert.ok(write>check,'檢查在寫入之前');
    assert.equal(P.Features.MAX_GRID_DRAFTS,16);
  });
}

/* ---- #118 審查留言 7254830222：grid-system-workspace.js 的具名回歸 ----
 * 在 vm 執行出貨的工作區閉包，只換掉測試替身的 DOM。期待值一律由本檔手算，
 * 不呼叫產品的 cellAtPoint／rectOf 或線段列舉當 oracle。 */
{
  const seamSource=source.replace(boundary,boundary+`__review118:{cellAtPoint,bindCamera,drawGrid,syncCard,anchor,
    getState:()=>state,setState:value=>{state=value;},ports:value=>{syncDraftState=value.sync;}},`);
  function element(tag,id=''){
    const attributes=new Map(),listeners=new Map();
    const n={tagName:String(tag).toUpperCase(),id,children:[],parentElement:null,attributes,value:'',textContent:'',dataset:{},style:{setProperty(){}},
      hidden:false,disabled:false,readOnly:false,open:false,clientWidth:720,clientHeight:460,
      classList:{add(){},remove(){},contains:()=>false,toggle(){}},
      setAttribute(k,v){attributes.set(k,String(v));},getAttribute(k){return attributes.has(k)?attributes.get(k):null;},
      addEventListener(type,fn){if(!listeners.has(type))listeners.set(type,[]);listeners.get(type).push(fn);},
      dispatch(type,event={}){for(const fn of listeners.get(type)||[])fn({type,currentTarget:n,target:n,preventDefault(){},stopPropagation(){},stopImmediatePropagation(){},...event});},
      append(...items){for(const x of items)if(x&&typeof x==='object'){x.parentElement=n;n.children.push(x);}},
      replaceChildren(...items){n.children=[];n.append(...items);},prepend(...items){n.append(...items);},after(){},remove(){},
      focus(){},scrollIntoView(){},close(){n.open=false;},closest(){return null;},querySelector(){return null;},
      querySelectorAll(selector){
        const out=[],visit=p=>{for(const c of p.children){out.push(c);visit(c);}};visit(n);
        const m=/^(\w+)?\[([\w-]+)(?:="([^"]*)")?\]$/.exec(selector);if(!m)return [];
        return out.filter(c=>(!m[1]||c.tagName===m[1].toUpperCase())&&c.attributes.has(m[2])&&(m[3]==null||c.attributes.get(m[2])===m[3]));
      },
      setPointerCapture(){},hasPointerCapture(){return false;},releasePointerCapture(){},
      // Identity CTM: clientX/clientY are SVG viewBox units of the 720×460 view.
      createSVGPoint(){const p={x:0,y:0,matrixTransform:()=>({x:p.x,y:p.y})};return p;},getScreenCTM(){return {inverse:()=>null};},
    };
    return n;
  }
  function workspace({drafts=[],setGridDraft=null,parameterCards=[]}={}){
    const nodes=new Map(),calls=[],body=element('body'),context={id:'review-118'},contextToken='review-118-token';let approval=false;
    const document={body,createElement:tag=>element(tag),createElementNS:(_ns,tag)=>element(tag),querySelector:()=>null,
      getElementById:id=>{if(!nodes.has(id))nodes.set(id,element('input',id));return nodes.get(id);}};
    const sandbox={document,oc:{gridBindings:[],gridSystems:[],parameters:parameterCards},console,TextEncoder,setTimeout,clearTimeout,matchMedia:()=>({matches:false}),
      window:{addEventListener(){},confirm:message=>{calls.push(['confirm',message]);return approval;}},GeometryProject:P,
      WorkspaceShell:{refresh(){},detach(){},attach(){}},GridRuleLines:{presentationState:()=>({})},
      ReferenceWorkspace:{escape:value=>value,context:()=>context,getProjectState:()=>({contextToken}),history:{frame:0},
        readGridDrafts:()=>({drafts,orphans:[]}),
        setGridDraft:(...args)=>{calls.push(['setGridDraft',...args]);return setGridDraft?.(...args);}}};
    vm.createContext(sandbox);vm.runInContext(seamSource,sandbox,{filename:'grid-system-workspace.production.js'});
    const ui=sandbox.window.InfiniteGridWorkspace,seam=ui.__review118,dialog=body.children.find(child=>child.id==='infiniteGridWorkspace');
    dialog.open=true;seam.ports({sync:s=>calls.push(['sync',s])});
    const $=id=>document.getElementById(id);
    const fill=values=>{for(const [id,value] of Object.entries(values))$(id).value=value;};
    const owner=extra=>{const s={context,contextToken,mode:'source',busy:false,initializing:false,orphaned:false,rawOverrides:new Map(),inputPins:new Map(),
      draftSchema:P.Features.GRID_RULE_SCHEMA,draftId:'review-118',baseRef:null,base:[0n,0n],...extra};seam.setState(s);return s;};
    return {ui,seam,dialog,calls,$,fill,owner,sandbox,approve:value=>{approval=value;}};
  }
  // u: repeat 0 2000; v: repeat 0 1830 stagger δ. Native D30 adds δ on v when
  // the selected u index is odd (grid_store.c binding base), so v lines in an
  // odd u band are …, δ−1830, δ, δ+1830, ….
  const staggerForm=delta=>({igName:'錯縫',igMainAlong:'none',igUSource:'repeat',igUPhase:'0',igUStep:'2000',igUStagger:'',
    igVSource:'repeat',igVPhase:'0',igVStep:'1830',igVStagger:String(delta)});

  test('IG_STAGGER_ODD_BAND_HIT_PRESERVES_SIGNED_CELL：單軸錯縫的點選寫入真正包含該點的 cell',()=>{
    // [delta, model point, independently computed cell]
    const cases=[[400,[2500,100],['1','-1']],[400,[2500,500],['1','0']],[400,[500,100],['0','0']],
      [400,[-1500,100],['-1','-1']],[-400,[2500,1500],['1','1']],[-400,[2500,-300],['1','0']],[-400,[2500,-500],['1','-1']]];
    for(const [delta,[u,v],cell] of cases){
      const h=workspace();h.fill({...staggerForm(delta),igCellI:'0',igCellJ:'0',igAnchorUN:'0',igAnchorUD:'1',igAnchorVN:'0',igAnchorVD:'1'});
      const source={id:1,name:'錯縫',mainAlong:null,uDefinition:{source:'repeat',phase:0,step:2000},vDefinition:{source:'repeat',phase:0,step:1830,stagger:delta}};
      // A 676×434 plot with a 676×434 mm camera keeps one model mm per view unit.
      const camera=[u-300,v-200,u-300+676,v-200+434],s=h.owner({mode:'binding',source,camera:camera.slice()});
      h.seam.bindCamera(s);h.seam.drawGrid(s);s.camera=camera.slice();s.fit=null;
      const view=h.$('igGridView'),event={clientX:44+300,clientY:26+200,button:0,pointerId:1};
      view.dispatch('pointerdown',event);view.dispatch('pointerup',event);
      assert.deepEqual([h.$('igCellI').value,h.$('igCellJ').value],cell,
        `IG_STAGGER_ODD_BAND_HIT_PRESERVES_SIGNED_CELL δ=${delta} point (${u}, ${v}) must select the D30 cell containing it`);
    }
  });

  test('IG_STAGGER_SEGMENTS_INCLUDE_LEADING_PARTIAL_BAND：錯縫段畫出視窗開頭尚未結束的 band',()=>{
    for(const requested of [[2500,0,3500,1000],[2500,0,4500,1000]]){
      const h=workspace();h.fill(staggerForm(400));const s=h.owner({mode:'source',camera:requested.slice()});h.seam.drawGrid(s);
      const [u0,v0,u1,v1]=s.camera,expected=[];
      // Every u band with positive-length overlap of [u0,u1], every v line k of that band inside [v0,v1].
      for(let band=Math.floor(u0/2000);band*2000<u1;band++){
        if(!(Math.max(band*2000,u0)<Math.min(band*2000+2000,u1)))continue;
        for(let k=Math.floor((v0-400)/1830)-1;k<=Math.ceil((v1+400)/1830)+1;k++){const y=k*1830+((band&1)?400:0);if(y>=v0&&y<=v1)expected.push(`${k}/${band}`);}
      }
      const drawn=h.$('igGridView').querySelectorAll('line[data-ig-axis="v"]').map(line=>`${line.getAttribute('data-ig-index')}/${line.getAttribute('data-ig-segment-band')}`);
      assert.ok(expected.length>0,'the oracle window contains at least one v segment');
      assert.deepEqual(drawn.sort(),expected.sort(),`IG_STAGGER_SEGMENTS_INCLUDE_LEADING_PARTIAL_BAND camera ${s.camera.map(n=>n.toFixed(1)).join(' ')}`);
    }
  });

  test('IG_FIELD_REFERENCE_SYNC_CARD_KEEPS_READONLY：逐欄參數引用的間距與面材在整卡同步後仍唯讀',()=>{
    const card={id:17,name:'板',fields:[{id:1,name:'寬',type:'dimension',value:{num:'600',den:'1'}}]};
    const h=workspace({parameterCards:[{id:17,card}]});
    // Shipped ParameterUI.bindSource, run as written against the same DOM double.
    const text=fs.readFileSync(path.join(__dirname,'../geometry-web/parameters.js'),'utf8'),from=text.indexOf('  function sourceRef(id) {'),to=text.indexOf('  function definition(c) {');
    assert.ok(from>0&&to>from,'parameters.js keeps sourceRef/bindSource together');
    const bindSource=vm.runInContext(`(()=>{const $=id=>document.getElementById(id),cards=()=>(oc.parameters||[]).map(o=>o.card);${text.slice(from,to)};return bindSource;})()`,h.sandbox);
    for(const [mode,key] of [['repeat','Step'],['repeat-panel','Panel']]){
      h.fill({...staggerForm(400),igUSource:mode,igCard:'',['igU'+key+'Source']:'17:1',['igU'+key]:'600'});
      const s=h.owner({mode:'source',restored:{rawForm:{}}});
      bindSource('igU'+key,()=>{},{preserveValue:true});
      assert.equal(h.$('igU'+key).readOnly,true,'ParameterUI marks the referenced field read-only');
      h.seam.syncCard(s); // render(): bindSource, then syncCard(s)
      assert.equal(h.$('igU'+key).readOnly,true,`IG_FIELD_REFERENCE_SYNC_CARD_KEEPS_READONLY igU${key} still shows param 17:1 and cannot be typed over`);
      assert.equal(h.$('igU'+key+'Source').disabled,false,'the per-field reference stays explicitly removable');
      h.fill({['igU'+key+'Source']:'',['igU'+key]:'600'});h.$('igU'+key).readOnly=false;h.seam.syncCard(s);
      assert.equal(h.$('igU'+key).readOnly,false,'a direct value stays editable');
    }
  });

  test('IG_ANCHOR_UINT32_REDUCES_BEFORE_MM_VALIDATION：無單位比例按 uint32 收下，交原生約分與整毫米驗證',()=>{
    const h=workspace();h.owner({mode:'binding'});
    h.fill({igCellI:'0',igCellJ:'0',igAnchorUN:'100000001',igAnchorUD:'200000002',igAnchorVN:'0',igAnchorVD:'1'});
    let accepted=null;
    assert.doesNotThrow(()=>{accepted=h.seam.anchor();},'IG_ANCHOR_UINT32_REDUCES_BEFORE_MM_VALIDATION 100000001/200000002 equals 1/2; a ratio token is not a D1 coordinate');
    assert.deepEqual(Array.from(accepted),[100000001,200000002,0,1],'the raw operands go to native, which reduces them');
    h.fill({igAnchorUN:'4294967295',igAnchorUD:'4294967295'});assert.deepEqual(Array.from(h.seam.anchor()),[4294967295,4294967295,0,1]);
    for(const [un,ud,why] of [['4294967296','4294967296',/0 至 4294967295/],['3','2',/介於 0 與 1/],['0','0',/1 至 4294967295/],['-1','2',/0 至 4294967295/],['1.5','2',/0 至 4294967295/]]){
      h.fill({igAnchorUN:un,igAnchorUD:ud});assert.throws(()=>h.seam.anchor(),why,`${un}/${ud} stays rejected before native`);
    }
  });

  test('IG_DRAFT_CAPACITY_REFUSAL_CANNOT_DROP_LATEST_RAW：草稿寫入被拒後，返回或 Escape 不得未經確認就丟掉這次輸入',()=>{
    const full=Array.from({length:P.Features.MAX_GRID_DRAFTS},(_,i)=>({draftId:'kept-'+i,inputRefs:[]}));
    const variants=[
      ['第 17 份新建草稿',{drafts:full},{draftId:'new-17'},'第17份待處理'],
      ['既有草稿的名稱超過欄位上限',{drafts:[{draftId:'old',inputRefs:[]}],setGridDraft:()=>{throw Error('網格草稿欄位 igName 超過 4096 字元。');}},{draftId:'old'},'名'.repeat(4097)],
    ];
    for(const [label,options,extra,name] of variants)for(const route of ['返回畫布','Escape']){
      const h=workspace(options);h.fill({...staggerForm(400),igName:name,igUStep:'1234'});
      const s=h.owner({mode:'source',initialRaw:'{}',...extra});h.approve(false);
      if(route==='返回畫布')h.ui.close();else h.dialog.dispatch('cancel');
      assert.ok(s.rawError,`${label}: the host refused this input`);
      assert.ok(h.dialog.open&&h.seam.getState()===s,
        `IG_DRAFT_CAPACITY_REFUSAL_CANNOT_DROP_LATEST_RAW ${label}／${route}: unsaved latest raw input closed without an explicit discard`);
    }
  });
}
