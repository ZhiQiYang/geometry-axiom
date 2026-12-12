// usage: node tests/diagnostics/r16_gaps_chromium.cjs <port> <out.json>   (out outside the checkout)
// Needs an isolated running app (python3 geometry-web/start_local.py --port <port>) and Chrome at GEOMETRY_CHROME.
// Real Chromium (headless, deviceScaleFactor 1) verdicts for the R16 gap slice at 1400x900 and 390x844.
// Every verdict reads computed style / real hit-testing / real product handlers; nothing is stubbed.
const {chromium} = require('playwright');
const fs = require('fs');
const port = process.argv[2], out = require('path').resolve(process.argv[3] || '');
if (!port || !process.argv[3] || out.startsWith(require('path').resolve(__dirname, '../..') + require('path').sep)) throw Error('usage: <port> <out.json outside the checkout>');
const helpers = `(()=>{window.__lum=c=>{const n=c.match(/[\\d.]+/g).map(Number);return n.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0)};window.__contrast=(a,b)=>{const x=__lum(a),y=__lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};window.__bg=n=>{for(;n;n=n.parentElement){const c=getComputedStyle(n).backgroundColor;if(c!=='rgba(0, 0, 0, 0)'&&c!=='transparent')return c;}return 'rgb(255, 255, 255)'};window.__hit=e=>{if(!e)return {exists:false};const r=e.getBoundingClientRect();if(!r.width||!r.height)return {exists:true,visible:false};const t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {exists:true,visible:true,hit:!!t&&(e===t||e.contains(t)),w:Math.round(r.width),h:Math.round(r.height)}};window.__resolve=v=>{const p=document.createElement('div');p.style.color=v;document.body.append(p);const c=getComputedStyle(p).color;p.remove();return c};})()`;
async function run(width, height) {
  const browser = await chromium.launch({executablePath:process.env.GEOMETRY_CHROME||'/usr/bin/google-chrome', args:['--no-sandbox']});
  const ctx = await browser.newContext({viewport:{width,height}, deviceScaleFactor:1, isMobile: width<=560, hasTouch: width<=560});
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto(`http://127.0.0.1:${port}/`);
  await page.waitForFunction(() => typeof connection!=='undefined' && connection.phase==='ready', null, {timeout:90000});
  await page.evaluate(helpers);
  const V = {}; const raw = {};
  const verdict = (id, ok, data) => { V[id] = !!ok; raw[id] = data; };
  // ---------- space workspace ----------
  await page.evaluate(async () => {
    await api('line reset');
    await api('line surface 1 origin 0 0 0 u +y v +x outline 0,0 3000,0 3000,4000 0,4000');
    await api('line space 1 boundary 1');
    await api('line space 2');
    await api('line space 3');
    await api('line canvas-pos space 1 60 60');
    await api('line column 5 in 1 at 0 0 size 600 600 z 0 2500');
    await api('line column 7 at 1500 1500 size 400 400 z 0 2500');
    await api('line column 9 at 9000 9000 size 400 400 z 0 2500');
    await renderObjects();
    await enterFocus('space', 2);
  });
  await page.waitForTimeout(500);
  const empty = await page.evaluate(() => ({cta: __hit(document.getElementById('spacePlanAddMembers')),
    left: !!document.getElementById('spaceAddMembers'), right: !!document.getElementById('spEditMembers')}));
  verdict('C5_EMPTY_STATE_ENTRY', empty.cta.visible && empty.cta.hit && empty.left && !empty.right, empty);
  // The empty-state CTA still opens the real member dialog for this space.
  await page.locator('#spacePlanAddMembers').click();
  await page.waitForTimeout(300);
  const dlg = await page.evaluate(() => ({open: !document.getElementById('memberDialog').hidden, title: document.getElementById('memberDialog').textContent.slice(0,60)}));
  verdict('C5_EMPTY_STATE_OPENS_DIALOG', dlg.open, dlg);
  await page.evaluate(() => document.getElementById('memberClose').click());
  await page.evaluate(async () => { await leaveFocus?.(); await enterFocus('space', 1); });
  await page.waitForTimeout(600);
  const sp = await page.evaluate(() => {
    const root = getComputedStyle(document.documentElement);
    const col = document.querySelector('#spacePlanSvg .space-plan-col'), cs = col && getComputedStyle(col);
    const pane = document.getElementById('spaceInspectorContent');
    const name = document.querySelector('#spaceInspectorContent .slot-name'), axis = document.querySelector('#spaceInspectorContent .slot-axis');
    const n = name && getComputedStyle(name), a = axis && getComputedStyle(axis);
    const free = document.getElementById('spaceRcFreeList'), det = free?.closest('details');
    const memberButtons = [...document.querySelectorAll('#spaceWorkspaceLayout button')].filter(b => /成員/.test(b.textContent + (b.getAttribute('aria-label')||'') + (b.title||'')) && (b.closest('.inner-panel') || b.getBoundingClientRect().width > 0));
    const text = pane.innerText;
    return {
      X7: {fill: cs?.fill, stroke: cs?.stroke, soft: __resolve(root.getPropertyValue('--column-soft')), column: __resolve(root.getPropertyValue('--column'))},
      C4: {nw: n?.fontWeight, nc: n?.color, aw: a?.fontWeight, ac: a?.color, ink: __resolve(root.getPropertyValue('--ink')), muted: __resolve(root.getPropertyValue('--muted'))},
      C5: {ids: memberButtons.map(b => b.id || b.className), spEdit: !!document.getElementById('spEditMembers')},
      C6: {inDetails: !!det, open: det?.open ?? null, summary: det?.querySelector('summary')?.textContent ?? null, rows: free?.querySelectorAll('.rc-row').length,
        firstRowHit: __hit(free?.querySelector('.rc-row'))},
      C7: {text, idRow: [...pane.querySelectorAll('.kv span')].some(s => s.textContent.trim() === 'id'), tag: !!pane.querySelector('.ib-title .tag'),
        title: pane.querySelector('.ib-title')?.textContent, openCount: (text.match(/開放/g)||[]).length, idCount: (text.match(/空間 1/g)||[]).length},
      X5: [...document.querySelectorAll('#spaceWorkspaceLayout .face-layer-del')].map(b => ({t: b.textContent.trim(), svg: !!b.querySelector('svg'), label: b.getAttribute('aria-label')})),
    };
  });
  await page.screenshot({path: out.replace(/\.json$/, '') + `-space-${width}.png`});
  verdict('X7_PLAN_COLUMN_TOKENS', sp.X7.fill === sp.X7.soft && sp.X7.stroke === sp.X7.column, sp.X7);
  verdict('C4_SLOT_HIERARCHY', sp.C4.nw === '650' && sp.C4.nc === sp.C4.ink && sp.C4.aw === '400' && sp.C4.ac === sp.C4.muted, sp.C4);
  verdict('C5_SINGLE_MEMBER_ENTRY', !sp.C5.spEdit && sp.C5.ids.length === 1 && sp.C5.ids[0] === 'spaceAddMembers', sp.C5);
  verdict('C6_FREE_COLLAPSED_GLOBAL', sp.C6.inDetails && sp.C6.open === false && /全專案/.test(sp.C6.summary || '') && /2/.test(sp.C6.summary || '') && sp.C6.rows === 2 && sp.C6.firstRowHit.hit !== true, sp.C6);
  verdict('C7_INSPECTOR_DEDUP', !sp.C7.idRow && !sp.C7.tag && sp.C7.openCount === 1 && sp.C7.idCount === 1 && /1 面/.test(sp.C7.text), sp.C7);
  verdict('X5_SPACE_DELETE_SVG', sp.X5.length === 3 && sp.X5.every(b => b.svg && b.t === '' && /^刪除柱 \d+$/.test(b.label)), sp.X5);
  // C6 interaction: open the disclosure (drawer first on narrow screens), the rows become hit-testable,
  // a rerender keeps the user's open state, and the real 收進 handler writes the World.
  if (sp.C6.inDetails) {
    if (width <= 680) { await page.evaluate(() => document.getElementById('workspaceToggleLeft')?.click()); await page.waitForTimeout(400); }
    await page.locator('#spaceRcFreeList').locator('xpath=ancestor::details[1]/summary').click();
    await page.waitForTimeout(200);
    const opened = await page.evaluate(() => { const r = document.querySelector('#spaceRcFreeList .rc-row'); r?.scrollIntoView({block:'center'}); return __hit(r); });
    await page.evaluate(async () => { await renderSpaceWorkspace(); });
    await page.screenshot({path: out.replace(/\.json$/, '') + `-space-open-${width}.png`});
    const kept = await page.evaluate(() => document.getElementById('spaceRcFreeList').closest('details').open);
    await page.evaluate(() => document.querySelector('#spaceRcFreeList .rc-row')?.scrollIntoView({block:'center'}));
    await page.locator('#spaceRcFreeList .rc-row .rc-act').first().click();
    await page.waitForTimeout(700);
    const after = await page.evaluate(async () => ({dump: (await apiRequest('dump')).text,
      summary: document.getElementById('spaceRcFreeList').closest('details').querySelector('summary').textContent,
      open: document.getElementById('spaceRcFreeList').closest('details').open}));
    const moved = /column 7 in 1\b/.test(after.dump) || /column 7[^\n]*\bin 1\b/.test(after.dump);
    verdict('C6_DISCLOSURE_INTERACTION', opened.visible && opened.hit && kept && after.open && /1/.test(after.summary) && moved, {opened, kept, after: {summary: after.summary, open: after.open, moved}});
  } else verdict('C6_DISCLOSURE_INTERACTION', false, 'no disclosure');
  // ---------- face editor ----------
  await page.evaluate(async () => {
    await leaveFocus?.();
    await api('line reset');
    await api('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000');
    await api('line spec 線位置 500'); await api('line guide 1 1 u spec:線位置');
    await renderObjects();
    await enterFocus('face', 1);
  });
  await page.waitForTimeout(800);
  const face = await page.evaluate(() => {
    const marks = [...document.querySelectorAll('.fe-origin-mark')];
    const vp = document.getElementById('faceEditorViewport');
    return {
      B8: marks.map(m => ({stroke: getComputedStyle(m).stroke, contrast: __contrast(getComputedStyle(m).stroke, __bg(vp)), pe: getComputedStyle(m).pointerEvents})),
      X5: [...document.querySelectorAll('#faceLayerList .face-layer-del')].map(b => ({t: b.textContent.trim(), svg: !!b.querySelector('svg'), label: b.getAttribute('aria-label'), w: Math.round(b.getBoundingClientRect().width)})),
      dialogs: ['memberClose','shapeClose','rcClose'].map(id => { const b = document.getElementById(id); return {id, t: b.textContent.trim(), svg: !!b.querySelector('svg'), label: b.getAttribute('aria-label')}; }),
    };
  });
  verdict('B8_ORIGIN_CONTRAST', face.B8.length === 2 && face.B8.every(m => m.contrast >= 3 && m.pe === 'none'), face.B8);
  verdict('X5_FACE_DELETE_SVG', face.X5.length >= 1 && face.X5.every(b => b.svg && b.t === '' && /^刪除/.test(b.label)), face.X5);
  verdict('X5_DIALOG_CLOSE_SVG', face.dialogs.every(b => b.svg && b.t === '' && b.label === '關閉'), face.dialogs);
  // ---------- 3D workspace ----------
  await page.evaluate(async () => { await leaveFocus?.(); });
  await page.evaluate(() => document.getElementById('btnSpaceModels').click());
  await page.waitForFunction(() => document.getElementById('smWorkspace')?.open, null, {timeout:10000});
  await page.evaluate(() => document.getElementById('smTryRectangle').click());
  let summaryReady = true;
  try { await page.waitForFunction(() => (document.getElementById('smCommitSummary')?.textContent || '').length > 0, null, {timeout:30000}); } catch { summaryReady = false; }
  if (await page.evaluate(() => (document.getElementById('smCommitSummary')?.clientWidth || 0) === 0)) { await page.locator('#smMobileNext').click(); await page.waitForTimeout(400); }
  const sm = await page.evaluate(() => {
    const root = getComputedStyle(document.documentElement);
    const ws = document.getElementById('smWorkspace');
    const s = document.getElementById('smCommitSummary');
    s?.scrollIntoView({block:'center'});
    const r = s?.getBoundingClientRect();
    const cbs = [...ws.querySelectorAll('.sm-display-options input, .sm-edge input, .sm-check input')];
    const sheet = [...document.styleSheets].flatMap(x => { try { return [...x.cssRules]; } catch { return []; } });
    const sizeOf = sel => { const rule = sheet.find(x => x.selectorText === sel); return rule ? rule.style.fontSize : null; };
    return {font: s ? getComputedStyle(s).fontSize : null, clip: s ? {sw: s.scrollWidth, cw: s.clientWidth, right: Math.round(r.right), vw: innerWidth} : null,
      review: sizeOf('.sm-timber-review'), list: sizeOf('.sm-timber-list'), small: sizeOf('.sm-timber-list small'),
      accent: __resolve(root.getPropertyValue('--accent')), cbs: cbs.map(c => getComputedStyle(c).accentColor)};
  });
  verdict('F6_LONG_TEXT_12PX', summaryReady && sm.font === '12px' && sm.review === '12px' && sm.list === '12px' && sm.small === '11px' && sm.clip.cw > 0 && sm.clip.sw <= sm.clip.cw && sm.clip.right <= sm.clip.vw, {summaryReady, ...sm});
  verdict('F5_CHECKBOX_ACCENT', sm.cbs.length > 0 && sm.cbs.every(c => c === sm.accent), {accent: sm.accent, cbs: sm.cbs});
  // keyboard focus ring on a real sm button
  await page.evaluate(() => document.getElementById('smClose').focus());
  await page.keyboard.press('Tab');
  await page.keyboard.press('Shift+Tab');
  const focus = await page.evaluate(() => { const a = document.activeElement; const s = getComputedStyle(a); return {id: a.id, tag: a.tagName, fv: a.matches(':focus-visible'), w: s.outlineWidth, c: s.outlineColor, o: s.outlineOffset}; });
  const jumpRule = await page.evaluate(() => { const sheet = [...document.styleSheets].flatMap(x => { try { return [...x.cssRules]; } catch { return []; } }); return sheet.filter(r => r.selectorText && /sm-workspace[^{]*(button|sm-review-jump):focus-visible/.test(r.selectorText)).map(r => r.cssText); });
  verdict('F5_FOCUS_RING_SHARED', focus.fv && focus.w === '2px' && focus.c === 'rgba(78, 103, 232, 0.55)' && focus.o === '2px' && jumpRule.length === 0, {focus, jumpRule});
  await page.evaluate(() => document.getElementById('smClose').click());
  V.errors = errors.length === 0; raw.errors = errors;
  await browser.close();
  return {width, height, V, raw};
}
(async () => {
  const res = [];
  for (const [w,h] of [[1400,900],[390,844]]) res.push(await run(w,h));
  fs.writeFileSync(out, JSON.stringify(res, null, 1));
  for (const r of res) console.log(r.width, JSON.stringify(r.V));
})().catch(e => { console.error(e); process.exit(1); });
