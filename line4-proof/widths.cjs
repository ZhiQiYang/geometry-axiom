'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const realLoad = Module._load;
const proof = {head: process.env.P78_HEAD, stage: process.env.P78_STAGE, views: []};
const out = process.env.GEOMETRY_GRID_SYSTEM_SCREENSHOT_DIR;
const save = () => fs.writeFileSync(path.join(out, 'two-widths.json'), JSON.stringify(proof, null, 2) + '\n');

Module._load = function(request, parent, isMain) {
  const loaded = realLoad.call(this, request, parent, isMain);
  if (request !== './grid_system_test.js' || !parent?.filename.endsWith('/geometry-web/cdp_test.js')) return loaded;
  return async function(h) {
    const helpers = require(path.join(path.dirname(parent.filename), 'cdp_helpers.js'));
    const read = helpers.makeRead(h.eval_);
    const ctl = helpers.makeCtl(h, {scroll:'center', attempts:12, pollMs:80, settleMs:140, hitElement:true});
    const shot = helpers.makeShot(h.send, ['GEOMETRY_GRID_SYSTEM_SCREENSHOT_DIR']);
    const snapshot = async () => read(`(async()=>{const world=await apiRequest('objects'),dump=await apiRequest('dump');
      return {ready:connection.phase, width:innerWidth,height:innerHeight,name:$('igName')?.value,
        drafts:ReferenceWorkspace.readGridDrafts().drafts.length, names:world.gridSystems.map(x=>x.name),
        faces:world.faces.length, bindings:world.gridBindings.length, dump:dump.text,
        preview:!!document.querySelector('.reference-impact[open]'), error:$('igStatus')?.classList.contains('ig-error'),
        status:$('igDraftNote')?.textContent, clicks:window.__p78WitnessClicks.slice()};})()`);
    for (const [width,height] of [[1400,900],[390,844]]) {
      const view = {width,height}; proof.views.push(view);
      try {
        await h.send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width===390});
        await read(`(async()=>{if($('infiniteGridWorkspace')?.open)throw Error('前一案例的視窗未關閉');
          await setView3(false);resetSceneFocus();const reset=await api('reset');if(!reset.ok)throw Error('reset');
          await renderObjects();setOcTool('select');window.__p78WitnessClicks=[];
          if(!window.__p78WitnessObserver){window.__p78WitnessObserver=true;document.addEventListener('click',event=>{
            const id=event.target.closest?.('button')?.id;if(id)window.__p78WitnessClicks.push({id,trusted:event.isTrusted});
          }, {capture:true,passive:true});}return true;})()`);
        const hit = selector => read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});
          if(!e)return false;const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));})()`);
        let entry = '#btnNewGridSystem';
        if (!await hit(entry)) {
          if (await hit('#emptyNewGridSystem')) entry='#emptyNewGridSystem';
          else await ctl('#toggleLeft');
        }
        view.entry=entry;await ctl(entry);await h.waitForUI(`!!$('infiniteGridWorkspace')?.open && !!$('igSaveSource')`,20000);
        view.open=await snapshot();await shot(`${width}-01-default`);save();
        assert.equal(view.open.width,width);assert.equal(view.open.height,height);assert.equal(view.open.name,'無限網格');
        assert.equal(view.open.drafts,0);assert.deepEqual(view.open.names,[]);assert.ok(!view.open.preview);
        await ctl('#igSaveSource');
        if (proof.stage === 'original') {
          try {await h.waitForUI(`!!document.querySelector('.reference-impact[open]')`,20000);}
          catch (error) {view.waitError=String(error.message);}
          view.rejected=await snapshot();await shot(`${width}-02-original-refusal`);save();
          assert.match(view.waitError||'',/UI condition timed out/);assert.ok(view.rejected.error&&!view.rejected.preview);
          assert.equal(view.rejected.status,'目前網格草稿已變更，請重新開啟。');assert.equal(view.rejected.drafts,0);
          assert.equal(view.rejected.dump,view.open.dump);assert.deepEqual(view.rejected.names,[]);
        } else {
          await h.waitForUI(`!!document.querySelector('.reference-impact[open]')`,20000);
          view.preview=await snapshot();await shot(`${width}-02-real-preview`);save();
          assert.equal(view.preview.drafts,0);assert.equal(view.preview.dump,view.open.dump);assert.deepEqual(view.preview.names,[]);
          assert.ok(view.preview.preview&&!view.preview.error);await ctl('#impact-confirm');
          await h.waitForUI(`!document.querySelector('.reference-impact[open]') && !oc.busy && $('igSaveSource')?.textContent==='預覽來源變更'`,20000);
          view.confirmed=await snapshot();await shot(`${width}-03-explicit-confirm`);save();
          assert.deepEqual(view.confirmed.names,['無限網格']);assert.equal(view.confirmed.faces,0);assert.equal(view.confirmed.bindings,0);
          assert.equal(view.confirmed.drafts,0);assert.notEqual(view.confirmed.dump,view.open.dump);
          assert.doesNotMatch(view.confirmed.dump,/^(boundary|timber|grid-binding) /m);
        }
        const final=view.confirmed||view.rejected;
        const required=[entry.slice(1),'igSaveSource',...(proof.stage==='fixed'?['impact-confirm']:[])];
        assert.deepEqual(final.clicks.filter(event=>required.includes(event.id)),required.map(id=>({id,trusted:true})));
        await ctl('#igClose');await h.waitForUI(`!$('infiniteGridWorkspace').open`,20000);
        view.passed=true;save();
      } catch (error) {
        view.failure=String(error.stack||error);save();await shot(`${width}-unexpected-state`);throw error;
      }
    }
    return loaded(h);
  };
};
