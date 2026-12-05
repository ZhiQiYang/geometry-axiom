const L = require('./lib.js'), E = require('./r10lib.js');
(async () => {
  const { b, p, errs } = await L.start();
  await L.newProject(p);
  await p.click('#fileMenuBtn'); await p.waitForTimeout(200); await p.click('#exampleMenuBtn'); await p.waitForTimeout(200);
  p._accept = true; await p.click('#btnEx'); await p.waitForTimeout(1800); p._accept = false;
  await E.enterFace(p, 1);
  console.log(JSON.stringify(await p.evaluate(() => fe.timbers.map(t => Object.fromEntries(Object.entries(t).filter(([k, v]) => typeof v !== 'object' || Array.isArray(v)))))).slice(0, 2000));
  await b.close();
})();
