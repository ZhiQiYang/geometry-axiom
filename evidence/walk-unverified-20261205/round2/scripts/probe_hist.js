const L = require('./lib.js'), U = require('./ui.js');
const H = p => p.evaluate(() => ReferenceWorkspace.history.undo.map(e => JSON.stringify(e).slice(0, 160)));
(async () => {
  const { b, p } = await L.start({ w: +(process.env.WW || 1400), h: 844 });
  await L.newProject(p); await L.openProject(p, process.env.OUT + '/../r21/r21x.gcanvas');
  console.log('open', JSON.stringify(await H(p)));
  await U.click(p, (await L.visible(p, '#btnCreateObject')) ? '#btnCreateObject' : '#mobileCreateObject', 300); await U.click(p, '#btnNewAssembly', 1200); await L.lesson(p);
  await U.click(p, '[data-asm-rule="1:2"]', 700); await U.click(p, '#asmEdit', 900);
  console.log('draft', JSON.stringify(await H(p)));
  await U.click(p, '#asmSwap1', 600); console.log('swap', JSON.stringify(await H(p)));
  await U.click(p, '#asmDeleteDraft', 600); console.log('del', JSON.stringify(await H(p)));
  await U.click(p, '#asmClose', 800); console.log('close', JSON.stringify(await H(p)), JSON.stringify(await p.evaluate(() => ReferenceWorkspace.getAssemblyDrafts().length)));
  await b.close();
})();
