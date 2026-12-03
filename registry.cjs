'use strict';
const root=process.cwd(), R=require(root+'/geometry-web/canvas_registry.js'),assert=require('node:assert/strict');
const state=R.load(root,{allowCandidates:true});
const files=['geometry-web/uiux_review_test.js','geometry-web/grid_workspace_draft_test.js','geometry-web/panel_fill_workflow_test.js'];
const rows=Object.fromEntries(['P73','P128'].map(id=>[id,require(root+'/geometry-web/cdp_sections.d/'+id+'.json')]));
const closures={};
for(const row of [...state.extensions,...state.drivers]){
  const list=row.execution.kind==='driver'?R.driverIdentity(root,row.id).files:R.sourceClosure(root,[row.execution.module],{strict:true}).files;
  closures[row.id]=Object.keys(list).sort();
}
const matching=Object.fromEntries(files.map(file=>[file,Object.entries(closures).filter(([,list])=>list.includes(file)).map(([id])=>id)]));
console.log(JSON.stringify({rows,matching,closures},null,2));
assert.equal(rows.P73.execution.kind,'legacy');assert.equal(rows.P73.cost,null);assert.equal(rows.P73.assertions,69);
assert.deepEqual(matching['geometry-web/uiux_review_test.js'],[]);
