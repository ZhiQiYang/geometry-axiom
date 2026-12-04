'use strict';
const fs=require('node:fs'),path=require('node:path');
const [root,mode,dir,which]=process.argv.slice(2);
const reg=require(path.join(root,'geometry-web/canvas_registry.js'));
const list=path.join(root,'geometry-web/cdp_sections.d');
const rows=fs.readdirSync(list).filter(x=>x.endsWith('.json')).map(k=>JSON.parse(fs.readFileSync(path.join(list,k))));
function identity(r){
  if(r.execution.kind==='driver') return reg.driverIdentity(root,r.id);
  return reg.sourceClosure(root,[r.execution.module],{strict:true});
}
if(mode==='view'){
  const out={legacy:[],measured:{}};
  for(const r of rows){
    if(!['module','driver'].includes(r.execution.kind)){out.legacy.push(r.id);continue;}
    const s=identity(r);
    const receipt=r.cost?JSON.parse(fs.readFileSync(path.join(root,r.cost.receipt))):null;
    out.measured[r.id]={kind:r.execution.kind,identity:s,assertions:r.assertions,cost:r.cost,receipt};
  }
  process.stdout.write(JSON.stringify(out));
}else{
  const r=rows.find(x=>x.id===which),s=identity(r);
  const members={};
  function read(sub){
    for(const ent of fs.readdirSync(path.join(dir,sub),{withFileTypes:true})){
      const k=path.join(sub,ent.name);
      if(ent.isDirectory())read(k);
      else members[k]=fs.readFileSync(path.join(dir,k));
    }
  }
  read('');
  const m=JSON.parse(members['manifest.json']);
  const result=r.execution.kind==='driver'?reg.verifyDriverMeasurement(members,r,s):
    reg.verifyMeasurement(m,members['stdout.log'],members['stderr.log'],r,s.sha256);
  process.stdout.write(JSON.stringify(result));
}
