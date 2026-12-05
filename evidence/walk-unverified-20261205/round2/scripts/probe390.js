const L = require('./lib.js');
(async () => {
  const { b, p } = await L.start({ w: 390, h: 844 });
  await p.screenshot({ path: process.env.OUT + '/probe390.png' });
  console.log(JSON.stringify(await p.$$eval('button', es => es.filter(e => e.offsetParent && e.getBoundingClientRect().width > 0).map(e => (e.id || '-') + ':' + (e.getAttribute('aria-label') || e.textContent.trim()).slice(0, 30)))));
  await b.close();
})();
