'use strict';
const path = require('node:path');
const originalSpace = require(process.env.SPACE11_ORIGINAL_MODULE || path.join(__dirname,'space.cjs'));

module.exports = async function witness(args) {
  const {L,S,check,snap}=args;
  const page=S.p;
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
  try {await originalSpace({...args,S:{...S,p:observedPage},mode:'after',group:'space11'});}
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
  const button='[data-pf-action="sources"]';
  if(!await L.visible(S,button)){
    const summary=await L.byText(S,'[data-pf-workspace] summary',/來源與本片能力/);
    if(!summary)throw Error('找不到材料來源區段');
    await L.click(S,summary.sel,{nth:summary.nth});
  }
  await L.click(S,button);
  await page.waitForFunction(()=>document.querySelector('#ewClose')?.closest('dialog')?.open);
  const label=await page.locator('#ewClose').textContent();
  check('SPACE11_UI_B183_MATERIAL_HAS_OWNED_RETURN',label==='返回原面鋪排',{label});
  await snap('11-material-source-return');
  await L.click(S,'#ewClose');
  await page.waitForFunction(()=>document.querySelector('[data-pf-status]')?.dataset.pfStatus==='editing');
  const after=await observe(),afterCheckpoint=await L.checkpoint(S);
  check('SPACE11_UI_B183_MATERIAL_RETURNS_TO_SAME_COPIED_FACE',after.visible&&after.id===before.id&&
        after.fields.name===name&&JSON.stringify(after.fields)===JSON.stringify(fields)&&after.confirmDisabled===true&&
        L.same(checkpoint,afterCheckpoint),{fields,after,before:L.strip(checkpoint),afterReturn:L.strip(afterCheckpoint)});
  await snap('11-unsubmitted-form-returned');
};
