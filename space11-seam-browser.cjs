'use strict';
const path = require('node:path');
const originalSpace = require(process.env.SPACE11_ORIGINAL_MODULE || path.join(__dirname,'space.cjs'));

module.exports = async function witness(args) {
  const {L,S,check,snap}=args;
  const page=S.p;
  const enterSourceFace=async()=>{
    await args.enterSourceFace();
    if(args.width!==390)return;
    const toolbar='#workspaceToggleRight';
    const open=await page.evaluate(()=>document.body.classList.contains('drawer-right-open'));
    if(!open){
      const move=await page.evaluate(sel=>{
        const button=document.querySelector(sel),strip=button?.closest('.object-workspace-actions');
        if(!strip||strip.scrollWidth<=strip.clientWidth)return null;
        const v=strip.getBoundingClientRect(),r=button.getBoundingClientRect();
        const dx=r.right>v.right?Math.ceil(r.right-v.right)+4:r.left<v.left?Math.floor(r.left-v.left)-4:0;
        return dx?{x:v.left+12,y:v.top+v.height/2,deltaX:dx}:null;
      },toolbar);
      // The narrow face toolbar is horizontally scrollable. Follow the existing
      // material-return witness and deliver wheel input before testing the hit.
      if(move)await S.cdp.send('Input.dispatchMouseEvent',{type:'mouseWheel',...move,deltaY:0});
      await page.waitForFunction(sel=>{const e=document.querySelector(sel);if(!e)return false;
        const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
      },toolbar,{timeout:10000});
      const point=await page.$eval(toolbar,e=>{const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};});
      await L.clickAt(S,point.x,point.y);
    }
    await page.waitForFunction(()=>document.body.classList.contains('drawer-right-open')&&
      !!document.querySelector('[data-fi-tab="prop"]')?.getClientRects().length,null,{timeout:10000});
    await snap('11-phone-open-face-inspector');
  };
  const selector='[data-pf-status="editing"]';
  const observe=()=>page.evaluate(async()=>{
    const id=oc.focus?.id,reply=await apiRequest('surfaces');
    return {id,kind:oc.focus?.t,visible:!!document.querySelector('[data-pf-status="editing"]'),
      status:document.querySelector('[data-pf-status]')?.dataset.pfStatus,
      note:document.querySelector('[data-pf-space-source]')?.textContent,
      placements:(reply.surfaces||[]).filter(s=>s.id===id&&s.boundary===id),
      savedModels:ReferenceWorkspace.getSpaceModels().length,
      fields:Object.fromEntries(['name','origin.0','origin.1','origin.2','U','V','N','side'].map(k=>
        [k,document.querySelector(`[data-pf-field="${k}"]`)?.value])),
      confirmDisabled:document.querySelector('[data-pf-action="confirm"]')?.disabled};
  });
  let namedRed;
  const observedPage=new Proxy(page,{get(target,key){
    if(key==='waitForSelector')return async function(sel,...rest){
      try{return await target.waitForSelector(sel,...rest);}
      catch(err){
        if(sel!==selector || err.name!=='TimeoutError')throw err;
        const state=await observe();
        // Isolate the seam: the native independent copy and face focus must already exist.
        if(state.kind!=='face'||!(state.id>2)||state.placements.length!==1||state.visible||state.savedModels!==1)throw err;
        await snap('11-current-copy-held-before-form');
        check('SPACE11_UI_H4_CURRENT_COPY_REACHES_FORM',false,{...state,wait:err.message});
        namedRed=err;throw err;
      }
    };
    const value=Reflect.get(target,key);return typeof value==='function'?value.bind(target):value;
  }});
  // This candidate already includes the H4 entry. In both stages the same original
  // selectors, pointer actions and waiting conditions must reach the workspace.
  try {await originalSpace({...args,S:{...S,p:observedPage},enterSourceFace,mode:'after',group:'space11'});}
  catch(err){if(err===namedRed)return;throw err;}

  const before=await observe();
  const native=before.placements[0];
  const axis=v=>({ '1,0,0':'+X','-1,0,0':'-X','0,1,0':'+Y','0,-1,0':'-Y','0,0,1':'+Z','0,0,-1':'-Z' })[String(v)];
  check('SPACE11_UI_H4_CURRENT_COPY_REACHES_FORM',before.visible&&before.placements.length===1&&
    before.kind==='face'&&before.id>2&&before.savedModels===1&&before.note?.includes('頂面')&&
    native.origin.every((v,i)=>before.fields['origin.'+i]===String(v))&&before.fields.U===axis(native.u)&&
    before.fields.V===axis(native.v)&&before.fields.N===axis(native.normal)&&before.fields.side==='',before);
  await snap('11-native-copied-frame');

  // Travel through the existing material-source return on the just-copied face.
  const name='V533 原頂面材料回程 '+args.width;
  await L.fill(S,'[data-pf-field="name"]',name);
  const fields=(await observe()).fields,checkpoint=await L.checkpoint(S);
  if(fields.name!==name)throw Error('材料回程前未能透過表單輸入原草稿名稱');
  async function trustedClick(locator,label){
    if(await locator.count()!==1)throw Error(label+' 的控制項數量不等於一');
    await locator.scrollIntoViewIfNeeded();
    await locator.click({trial:true,timeout:10000});
    await locator.evaluate((element,label)=>{
      window.__space11ActionTrace ??= {};
      element.addEventListener('click',event=>{
        window.__space11ActionTrace[label]={trusted:event.isTrusted,own:element.contains(event.target),
          x:event.clientX,y:event.clientY,text:element.textContent.trim(),target:event.target.tagName};
      },{capture:true,once:true,passive:true});
    },label);
    await locator.click({timeout:10000});
    const pointer=await page.evaluate(label=>window.__space11ActionTrace[label],label);
    if(!pointer?.trusted||!pointer.own)throw Error(label+' 未收到自己的原生指標點擊');
    return pointer;
  }
  const button='[data-pf-action="sources"]';
  const sourceButton=page.locator(button);
  const wasOpen=await sourceButton.evaluate(el=>el.closest('details')?.open);
  if(typeof wasOpen!=='boolean')throw Error('原材料來源按鈕沒有可展開的詳細區段');
  let disclosure=null;
  if(!wasOpen){
    const summary=page.locator('[data-pf-workspace] summary').filter({hasText:/^來源與本片能力$/});
    if(!await summary.evaluate((el,sel)=>el.parentElement===document.querySelector(sel)?.closest('details'),button))
      throw Error('來源區段標題與材料按鈕的擁有區段不同');
    disclosure=await trustedClick(summary,'展開來源與本片能力');
    await page.waitForFunction(sel=>document.querySelector(sel)?.closest('details')?.open===true,button,{timeout:10000});
  }
  const entered=await trustedClick(sourceButton,'前往工程規格準備來源');
  await page.waitForFunction(()=>document.querySelector('#ewClose')?.closest('dialog')?.open);
  const label=await page.locator('#ewClose').textContent();
  check('SPACE11_UI_B183_MATERIAL_HAS_OWNED_RETURN',label==='返回原面鋪排',{label,wasOpen,disclosure,entered});
  await snap('11-material-source-return');
  const calls=[],pendingResponses=[];
  const command=req=>{
    if(req.method()!=='POST'||new URL(req.url()).pathname!=='/api')return null;
    return req.postDataJSON()?.cmd;
  };
  const onRequest=req=>{const cmd=command(req);if(cmd)calls.push({cmd,request:req});};
  const onResponse=res=>{
    const row=calls.find(x=>x.request===res.request());
    if(row?.cmd==='surfaces')pendingResponses.push(res.json().then(native=>{
      row.status=res.status();row.ok=native.ok;
      row.copy=(native.surfaces||[]).filter(p=>p.id===before.id&&p.boundary===before.id);
    }));
  };
  page.on('request',onRequest);page.on('response',onResponse);

  const returned=await trustedClick(page.locator('#ewClose'),'返回原面鋪排');
  await page.waitForFunction(()=>document.querySelector('[data-pf-status]')?.dataset.pfStatus==='editing');
  await page.waitForFunction(expected=>document.querySelector('[data-pf-field="name"]')?.value===expected,name);
  page.off('request',onRequest);page.off('response',onResponse);await Promise.all(pendingResponses);
  const after=await observe(),afterCheckpoint=await L.checkpoint(S);
  check('SPACE11_UI_B183_MATERIAL_RETURNS_TO_SAME_COPIED_FACE',after.visible&&after.id===before.id&&
        after.fields.name===name&&JSON.stringify(after.fields)===JSON.stringify(fields)&&after.confirmDisabled===true&&
        L.same(checkpoint,afterCheckpoint),{fields,after,returned,before:L.strip(checkpoint),afterReturn:L.strip(afterCheckpoint)});
  await snap('11-unsubmitted-form-returned');
  const note=page.locator('[data-pf-space-source]');
  const displayed=await note.count()===1&&await note.isVisible();
  const anchor=displayed?note:page.locator('#pfTitle');
  await anchor.scrollIntoViewIfNeeded();
  const box=await anchor.boundingBox(),view=page.viewportSize();
  const onScreen=!!box&&box.width>0&&box.height>0&&box.x<view.width&&box.x+box.width>0&&box.y<view.height&&box.y+box.height>0;
  const responses=calls.map(({request,...row})=>row);
  const lastRead=responses.map(x=>x.cmd).lastIndexOf('panel-fill-read');
  const lastNative=responses.slice(lastRead+1).filter(x=>x.cmd==='surfaces');
  const secondFrame=lastNative.at(-1)?.copy?.[0];
  const reread=lastRead>=0&&lastNative.length>=1&&lastNative.at(-1).ok===true&&
    lastNative.at(-1).status===200&&lastNative.at(-1).copy.length===1&&
    ['id','boundary','origin','u','v','normal'].every(k=>JSON.stringify(secondFrame[k])===JSON.stringify(native[k]));
  check('SPACE11_UI_RETURN_REAUTHENTICATES_AND_PRESERVES_COPY_SOURCE',displayed&&onScreen&&
    before.note===after.note&&after.note?.includes('框架已核對')&&reread,
    {noteBefore:before.note,noteAfter:after.note??null,displayed,onScreen,box,responses,lastRead,secondFrame});
  await snap('11-source-identity-after-material-return');

};
