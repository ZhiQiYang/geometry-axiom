const L = require('./lib.js'), U = require('./ui.js');
(async () => {
  const { b, p, errs } = await L.start();
  await L.newProject(p); await L.openProject(p, process.env.OUT + '/r06-host.gcanvas');
  console.log(JSON.stringify(await p.$$eval('.ocard', es => es.map(e => e.dataset.kind + '#' + e.dataset.id + ' enter=' + !!e.querySelector('.card-enter') + ' :' + e.textContent.replace(/\s+/g, ' ').trim().slice(0, 60)))));
  const card = p.locator('.ocard[data-kind="placement"][data-id="2"]');
  if (await card.count()) { await card.click(); await p.waitForTimeout(300); const en = card.locator('.card-enter'); if (await en.count()) { await en.click(); await p.waitForTimeout(1800); await L.lesson(p); } else { const bb = await card.boundingBox(); await p.mouse.dblclick(bb.x + 30, bb.y + 30); await p.waitForTimeout(1800); await L.lesson(p);} }
  await p.screenshot({ path: process.env.OUT + '/probe-face.png' });
  console.log('title', await L.text(p, '#workspaceTitle'), await L.text(p, '.workspace-title'));
  await U.click(p, '#faceInspectorTabs [data-fi-tab="components"]', 500).catch(e => console.log('notab', String(e).slice(0, 100)));
  await U.click(p, '#faceComponentSwitch [data-component-tab="timber"]', 500).catch(e => console.log('notimber', String(e).slice(0, 100))); await L.lesson(p);
  console.log('mode', JSON.stringify(await p.$$eval('#tbPlacementMode option', os => os.map(o => o.value + ':' + o.text)).catch(() => null)));
  console.log('anchor', JSON.stringify(await p.$$eval('#tbAnchor option', os => os.map(o => o.value + ':' + o.text)).catch(() => null)));
  console.log('role', JSON.stringify(await p.$$eval('#tbRole option', os => os.map(o => o.value + ':' + o.text)).catch(() => null)));
  console.log('tb', JSON.stringify(await p.$$eval('#faceInspector input, #faceInspector select, #faceInspector button', es => es.filter(e => e.offsetParent).map(e => e.id + ':' + (e.value || e.textContent).slice(0, 20))).catch(() => null)));
  await p.screenshot({ path: process.env.OUT + '/probe-face-timber.png' });
  await U.click(p, '#faceComponentSwitch [data-component-tab="guide"]', 500).catch(e => console.log('noguide', String(e).slice(0, 100))); await L.lesson(p);
  console.log('guide', JSON.stringify(await p.$$eval('#faceInspector input, #faceInspector select, #faceInspector button', es => es.filter(e => e.offsetParent).map(e => e.id + ':' + (e.value || e.textContent).slice(0, 20))).catch(() => null)));
  console.log('guideMode', JSON.stringify(await p.$$eval('#refGuideMode option, #refGuideAxis option', os => os.map(o => o.value + ':' + o.text)).catch(() => null)));
  await p.screenshot({ path: process.env.OUT + '/probe-face-guide.png' });
  console.log(errs);
  await b.close();
})();
