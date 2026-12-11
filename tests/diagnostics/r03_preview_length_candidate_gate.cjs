'use strict';
// Diagnostic only. Execute the unchanged shipping loader with a private,
// read-only fs facade; never replace global fs methods or write registry data.
const fs=require('node:fs'),path=require('node:path');
const {createRequire}=require('node:module');
function registryFor(root,fileSystem){
  const filename=path.join(root,'geometry-web/canvas_registry.js');
  const source=fs.readFileSync(filename,'utf8'),moduleRecord={exports:{}};
  const readOnly=Object.freeze(Object.fromEntries(
    ['existsSync','lstatSync','realpathSync','readFileSync','readdirSync'].map(name=>
      [name,(...args)=>fileSystem[name](...args)])));
  const atFile=createRequire(filename),localRequire=name=>name==='node:fs'?readOnly:atFile(name);
  new Function('exports','require','module','__filename','__dirname',source)(
    moduleRecord.exports,localRequire,moduleRecord,filename,path.dirname(filename));
  return moduleRecord.exports;
}
function loadCandidateGate(root,{fileSystem=fs}={}){
  const registry=registryFor(root,fileSystem);
  // Validate every real declaration, legacy byte pin, module closure and
  // adopted cost/source receipt before making this one diagnostic's view.
  const current=registry.load(root,{allowCandidates:true});
  const own=current.extensions.find(row=>row.id==='P2054');
  if(own?.provenance.kind!=='candidate'||own.assertions!==0||own.cost!==null)
    return registry.load(root);
  // Only uncounted, explicitly declared pending modules may be isolated.
  // Drivers, legacy rows, counted or adopted peers and all non-null costs stay.
  const peers=current.extensions.filter(row=>row.id!=='P2054'&&row.execution.kind==='module' &&
    row.provenance.kind==='candidate' &&
    row.assertions===0 && row.cost===null);
  const omitted=new Set(peers.flatMap(row=>[
    path.resolve(root,registry.DIRECTORY,row.id+'.json'),path.resolve(root,row.execution.module)]));
  const isolated={...fileSystem,readdirSync(directory,...args){
    return fileSystem.readdirSync(directory,...args).filter(name=>!omitted.has(path.resolve(String(directory),name)));
  }};
  return registryFor(root,isolated).load(root);
}
module.exports={loadCandidateGate};
