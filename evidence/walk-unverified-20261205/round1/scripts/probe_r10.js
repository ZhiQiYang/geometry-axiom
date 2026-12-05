const L = require('./lib.js'), E = require('./r10lib.js');
(async () => {
  const { b, p, errs } = await L.start();
  await L.newProject(p);
  await p.click('#fileMenuBtn'); await p.waitForTimeout(200); await p.click('#exampleMenuBtn'); await p.waitForTimeout(200);
  p._accept = true; await p.click('#btnEx'); await p.waitForTimeout(1800); p._accept = false;
  const sc = await L.snap(p); console.log(sc.split('\n').filter(l => /^(boundary|surface|timber|place|guide)/.test(l)).join('\n'));
  await b.close();
})();
