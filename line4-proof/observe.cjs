'use strict';
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const originalLoad = Module._load;
const out = process.env.OBS_OUTPUT;
const section = process.env.GEOMETRY_CANVAS_MODULE;
const observed = [];
function viewState() {
  const target = document.querySelector('#workspaceToggleRight');
  const strip = target?.closest('.object-workspace-actions');
  const box = element => {
    if (!element) return null;
    const rect = element.getBoundingClientRect();
    const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
    return {left:rect.left, top:rect.top, right:rect.right, bottom:rect.bottom, width:rect.width,
      height:rect.height, hidden:element.hidden, display:getComputedStyle(element).display,
      visibility:getComputedStyle(element).visibility, containsHit:!!hit&&element.contains(hit),
      topElement:hit?.id||hit?.className?.toString()||null};
  };
  return {width:innerWidth,height:innerHeight,focus:oc.focus,body:document.body.className,
    connection:connection.phase,toggle:box(target),tabs:box(document.querySelector('#faceInspectorTabs')),
    strip:box(strip),scroll:strip?.scrollLeft,client:strip?.clientWidth,scrollWidth:strip?.scrollWidth,
    events:window.__line4TrustedInspector||[],dialogs:[...document.querySelectorAll('dialog[open]')].map(d=>d.id)};
}
Module._load = function(request, parent, main) {
  const f = originalLoad.call(this,request,parent,main);
  if (!request.endsWith('/canvas_sections/' + section + '.js')) return f;
  return async function(h) {
    const evalState = () => h.eval_('('+viewState.toString()+')()');
    async function snapshot(label, picture=false) {
      const state = await evalState();
      if (state?.__err) throw Error(state.__err);
      const item = {label,...state};
      observed.push(item);
      if (picture) {
        const name = String(observed.length).padStart(3,'0')+'-'+label+'-'+state.width+'.png';
        const {result} = await h.send('Page.captureScreenshot',{format:'png',fromSurface:true});
        fs.writeFileSync(path.join(out,name),Buffer.from(result.data,'base64'));
        item.screenshot = name;
      }
      fs.writeFileSync(path.join(out,'observations.json'),JSON.stringify(observed,null,2));
      return item;
    }
    await h.eval_(`(()=>{window.__line4TrustedInspector=[];
      for(const type of ['pointerdown','pointerup','click','dblclick','wheel'])document.addEventListener(type,event=>{
        const id=event.target.closest('#workspaceToggleRight,[data-fi-tab],.object-row[data-kind="boundary"],.object-workspace-actions')?.outerHTML?.split('>')[0];
        if(id)window.__line4TrustedInspector.push({width:innerWidth,type,id:id.slice(0,220),trusted:event.isTrusted});
      },true);return true;})()`);
    return f({...h,waitForUI:async (condition,...args)=>{
      const originalTabs = typeof condition==='string' && condition.includes("querySelector('#faceInspectorTabs').getBoundingClientRect().width>0");
      const pointerGate = typeof condition==='string' && condition.includes('function inspectToggle()');
      if (!originalTabs && !pointerGate)
        return h.waitForUI(condition,...args);
      const beforeLabel=originalTabs?'before-tabs':'before-hit';
      const afterLabel=originalTabs?'tabs-ready':'center-hit';
      const before=await snapshot(beforeLabel,!observed.some(e=>e.width===390&&e.label===beforeLabel));
      try {
        const result=await h.waitForUI(condition,...args);
        await snapshot(afterLabel,!observed.some(e=>e.width===before.width&&e.label===afterLabel));
        return result;
      } catch(error) {
        const fail=await snapshot('original-timeout',true);
        if (originalTabs && fail.width===390 && fail.strip && fail.toggle && !fail.body.includes('drawer-right-open')) {
          const dx=Math.ceil(fail.toggle.right - fail.strip.right) + 4;
          if(dx>0) {
            await h.send('Input.dispatchMouseEvent',{type:'mouseWheel',x:fail.strip.left+12,
              y:fail.strip.top+fail.strip.height/2,deltaX:dx,deltaY:0});
            await h.waitForUI(`(()=>{const t=document.querySelector('#workspaceToggleRight'),r=t.getBoundingClientRect();return t.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));})()`,3000);
            const shifted=await snapshot('diagnostic-after-wheel',true);
            if(shifted.toggle.containsHit){
              await h.click(shifted.toggle.left+shifted.toggle.width/2,shifted.toggle.top+shifted.toggle.height/2);
              await h.waitForUI(condition,3000);
              await snapshot('diagnostic-after-trusted-click',true);
            }
          }
        }
        throw error;
      }
    }});
  };
};
