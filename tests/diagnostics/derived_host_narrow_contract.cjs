'use strict';
// Source and raw-output diagnostics. No measured cost or CI receipt is authored.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const WIDE='geometry-web/derived_host_workflow_test.js',NARROW='geometry-web/derived_host_narrow_workflow_test.js';
function checkCallsites(raw){
  // Use the same bundled parser source as canvas_registry; no new dependency.
  const acorn={};require('node:vm').runInNewContext(process.binding('natives')['internal/deps/acorn/acorn/dist/acorn'],{exports:acorn,module:{exports:acorn}});
  const tree=acorn.parse(raw,{ecmaVersion:'latest'}),found=[];
  function walk(node){
    if(node?.type==='CallExpression'&&node.callee.type==='Identifier'&&node.callee.name==='check')
      found.push(Array.from(node.arguments,argument=>raw.slice(argument.start,argument.end)));
    for(const value of Object.values(node||{})){
      if(Array.isArray(value)){for(const item of value)if(item&&typeof item==='object')walk(item);}
      else if(value&&typeof value==='object')walk(value);
    }
  }
  walk(tree);return found;
}
function source(root){
  const wide=fs.readFileSync(path.join(root,WIDE));
  assert.equal(sha(wide),'5890c7ec27a0aaf4422cb65d6e55cb8bff3d3a72b0fee421f44edd36c368c2f0','R205D_NARROW_WIDE_UNCHANGED');
  assert.ok(fs.existsSync(path.join(root,NARROW)),'R205D_NARROW_DRIVER_REGISTERED');
  const original=require(path.join(root,WIDE)),narrow=require(path.join(root,NARROW));
  assert.deepEqual(narrow.ASSERTIONS,original.ASSERTIONS,'R205D_NARROW_EXACT_53');
  assert.equal(narrow.ASSERTIONS.length,53,'R205D_NARROW_EXACT_53');
  assert.equal(narrow.panCardIntoView.toString(),original.panCardIntoView.toString(),'R205D_NARROW_PAN_UNCHANGED');
  assert.equal(narrow.nativeHost.toString(),original.nativeHost.toString(),'R205D_NARROW_NATIVE_ORACLE_UNCHANGED');
  const checks=checkCallsites(wide.toString('utf8'));
  assert.equal(checks.length,17,'R205D_NARROW_CHECK_CALLSITES');
  assert.deepEqual(checkCallsites(fs.readFileSync(path.join(root,NARROW),'utf8')),checks,'R205D_NARROW_EXACT_CHECK_EXPRESSIONS');
  const registry=require(path.join(root,'geometry-web/canvas_registry.js'));
  const identity=registry.driverIdentity(root,'P20551');
  assert.equal(registry.DRIVER_SECTIONS.P20551.flag,'GEOMETRY_DERIVED_HOST_NARROW_ONLY','R205D_NARROW_FLAG');
  assert.deepEqual(registry.DRIVER_SECTIONS.P20551.assertions,original.ASSERTIONS,'R205D_NARROW_REGISTRY_CENSUS');
  assert.deepEqual(Object.keys(identity.files),['geometry-web/cdp_bay_repeat_io.js','geometry-web/cdp_helpers.js',NARROW].sort(),'R205D_NARROW_CLOSED_CLOSURE');
  const raw=fs.readFileSync(path.join(root,'geometry-web/canvas_registry.js'),'utf8');
  const begin=raw.indexOf('\n  P20551:Object.freeze({'),end=raw.indexOf('\n});\nconst DRIVER_MEASUREMENT_SCHEMA',begin);
  assert.ok(begin>=0&&end>begin,'R205D_NARROW_CLOSED_ENTRY');
  assert.equal(sha(raw.slice(0,begin)+raw.slice(end)),'1f01e147e8337b3697f18a250bbe06078ee3bb59b757eaba3c6efae32dab50a5','R205D_NARROW_ALL_OLD_GUARDS_UNCHANGED');
  return {id:'P20551',identity:identity.sha256,authoredAssertions:53,exactCheckCallsites:checks.length,wideUnchanged:true,oldGuardsUnchanged:true,acceptance:false};
}
function census(root,text){
  const names=require(path.join(root,WIDE)).ASSERTIONS,lines=text.split(/\r?\n/);
  const actual=lines.filter(line=>/^P20551 .*?[✓✗]/.test(line));
  assert.ok(actual.every(line=>line.includes('✓')&&!line.includes('✗')),'R205D_NARROW_CENSUS_RED');
  assert.deepEqual(actual.map(line=>line.slice(7,line.indexOf('✓')).trim()),names,'R205D_NARROW_CENSUS_NAMES');
  const results=lines.filter(line=>line.startsWith('CDP_RESULT '));assert.equal(results.length,1,'R205D_NARROW_CDP_RESULT');
  const result=JSON.parse(results[0].slice(11));
  assert.equal(result.completed,true,'R205D_NARROW_COMPLETED');
  assert.equal(result.failedAssertions,0,'R205D_NARROW_FAILED');
  assert.equal(result.passedAssertions,53,'R205D_NARROW_COUNT');
  assert.deepEqual(result.sectionOrder,['P20551'],'R205D_NARROW_OWNER');
  assert.deepEqual(result.sections,{P20551:53},'R205D_NARROW_OWNER');
  const isolation=lines.filter(line=>line.startsWith('R205D_NARROW_ISOLATION '));
  assert.equal(isolation.length,1,'R205D_NARROW_ISOLATION_CENSUS');
  assert.equal(JSON.parse(isolation[0].slice('R205D_NARROW_ISOLATION '.length)).parentUnchanged,true,'R205D_NARROW_PARENT');
  const packages=lines.filter(line=>line.startsWith('R03A_BROWSER_PACKAGE '));assert.equal(packages.length,1,'R205D_NARROW_COLD_PACKAGE');
  const pack=JSON.parse(packages[0].slice('R03A_BROWSER_PACKAGE '.length));
  assert.equal(pack.savedSourceService.fresh,true,'R205D_NARROW_COLD_SOURCE_FRESH');
  assert.notEqual(pack.savedSourceService.pid,pack.nativeService.pid,'R205D_NARROW_COLD_DISTINCT_SERVICE');
  assert.notEqual(pack.savedSourceService.session,pack.nativeService.session,'R205D_NARROW_COLD_DISTINCT_SESSION');
  return {id:'P20551',passedAssertions:53,failedAssertions:0,parentUnchanged:true,acceptance:false};
}
module.exports={source,census};
if(require.main===module){const root=path.resolve(process.argv[2]||path.join(__dirname,'../..'));console.log('R205D_NARROW_CONTRACT '+JSON.stringify(process.argv[3]?census(root,fs.readFileSync(process.argv[3],'utf8')):source(root)));}
