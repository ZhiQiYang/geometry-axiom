'use strict';
// Author-only namespace regression, never a measured Canvas count/cost receipt.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {createRequire}=require('node:module'),{createHash}=require('node:crypto');
const ROOT=path.resolve(__dirname,'../..'),ID='P2056';
const MODULE='geometry-web/canvas_sections/'+ID+'.js';
const read=relative=>{const file=path.join(ROOT,relative);assert.ok(fs.existsSync(file),'R503_UNIQUE_SECTION_REQUIRED '+relative);return fs.readFileSync(file,'utf8');};
test('R503_UNIQUE_CANVAS_ID',()=>{
  const row=JSON.parse(read('geometry-web/cdp_sections.d/'+ID+'.json'));
  assert.equal(row.id,ID);
  assert.deepEqual(row.execution,{kind:'module',module:MODULE,export:'default'});
  assert.equal(fs.existsSync(path.join(ROOT,'geometry-web/canvas_sections/P2055.js')),false);
  const previous=path.join(ROOT,'geometry-web/cdp_sections.d/P2055.json');
  if(fs.existsSync(previous)){
    const other=JSON.parse(fs.readFileSync(previous,'utf8'));
    assert.equal(other.execution.kind,'driver');
    assert.equal(other.execution.driver,'geometry-web/derived_host_workflow_test.js');
  }
});
test('R503_EXECUTABLE_LOG_PREFIX',async()=>{
  const seen=[],stop=new Error('stop before browser work');
  const sandbox={module:{exports:{}},require:createRequire(path.join(ROOT,MODULE)),console:{log:(...args)=>seen.push(args)}};
  vm.runInNewContext(read(MODULE),sandbox,{filename:MODULE});
  let prefix=null;
  await assert.rejects(sandbox.module.exports({
    makeCheck:options=>{prefix=options.prefix;return ()=>{};},
    exceptionCount:()=>0,send:async()=>{throw stop;},
  }),error=>error===stop);
  assert.equal(prefix,ID+' ');
  assert.equal(seen.length,1);
  assert.ok(seen[0][0].startsWith('=== '+ID+'.'));
  assert.equal(seen[0][0].includes('P2055'),false);
});
test('R503_RENAMED_EXCLUSION_PIN',()=>{
  const row=JSON.parse(read('geometry-core/domain-decoupling/product-architecture.d/exclusions/'+MODULE+'.json'));
  assert.equal(row.collection,'exclusions');
  assert.equal(row.entry.path,MODULE);
  assert.equal(row.entry.hashMode,'lf');
  const bytes=fs.readFileSync(path.join(ROOT,MODULE)).toString('utf8').replace(/\r\n/g,'\n');
  assert.equal(row.entry.sha256,createHash('sha256').update(bytes).digest('hex'));
  assert.equal(fs.existsSync(path.join(ROOT,'geometry-core/domain-decoupling/product-architecture.d/exclusions/geometry-web/canvas_sections/P2055.js.json')),false);
});
