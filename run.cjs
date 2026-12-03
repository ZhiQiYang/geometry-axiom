'use strict';
const fs = require('node:fs');
const path = require('node:path');
const L = require(process.env.WITNESS_LIB);
const width = Number(process.env.WIDTH), mode = process.env.MODE;
const group = process.env.GROUP, out = process.env.OUT;
const checks = [], shots = [], errors = [];
const report = {sha:process.env.TESTED_SHA, group, mode, width, checks, shots, errors};
const check = (name, pass, observation) => {
  checks.push({name, pass:pass === true, observation});
  console.log(pass ? 'PASS' : 'FAIL',name,JSON.stringify(observation));
};
async function run() {
  let S;
  try {
    S = await L.start({viewport:{width, height:width === 390 ? 844 : 900}});
    report.browser = S.version;
    await L.lesson(S);
    await L.newProject(S);
    await L.openProject(S,process.env.FIXTURE);
    await S.p.waitForFunction(() =>
      ReferenceWorkspace.getSpaceModels().length === 1 &&
      !!document.querySelector('.ocard[data-kind="boundary"][data-id="1"]'),
      null,{timeout:30000,polling:250});
    await L.lesson(S);
    const ids = (await L.dump(S)).match(/^timber \d+ /gm) || [];
    if (ids.length !== 15) throw Error('flow-B 冷開場景不符，角材筆數 '+ids.length);
    const snap = async name => shots.push(await L.shot(S,name));
    const enterSourceFace = async () => {
      if (await S.p.evaluate(()=>oc.focus?.t === 'face' && oc.focus.id === 1)) return;
      const card = '.ocard[data-kind="boundary"][data-id="1"]';
      await L.click(S,card);
      const enter = card + ' .card-enter';
      const reachable = await S.p.evaluate(sel => {
        const el=document.querySelector(sel); if (!el) return false;
        const r=el.getBoundingClientRect();
        return el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
      },enter);
      if (reachable) await L.click(S,enter);
      else await L.click(S,'#inspEnter');
      await S.p.waitForFunction(()=>oc.focus?.t === 'face' && oc.focus.id === 1);
      await L.lesson(S);
    };
    const moduleName=group==='space11-seam' ? 'space11-seam-browser' :
      ['space11','space12'].includes(group) ? 'space' : group;
    await require('./'+moduleName+'.cjs')({L,S,width,mode,group,out,check,snap,enterSourceFace});
  } catch (e) {
    errors.push(String(e.stack || e)); console.error(e);
    if (S) shots.push(await L.shot(S,'error').catch(()=>null));
  } finally {
    if (S) {report.console = S.errs; await S.b.close();}
    fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(report,null,2)+'\n');
  }
  if (!checks.length || checks.some(x=>!x.pass) || errors.length) process.exitCode=1;
}
run().catch(e=>{console.error(e); process.exitCode=1;});
