
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('geometry-web/parameters.js','utf8');
const a=source.indexOf('  function discard('),b=source.indexOf('  function mayLeave',a);
assert(a>0 && b>a); const discard=source.slice(a,b);
const rows=[];
for(const [name,returning,items,expected] of [
  ['來源返回、空選取保留導航序號',true,[],0],
  ['來源返回、非空選取仍清除並使舊導航失效',true,[{kind:'boundary',id:45}],1],
  ['一般捨棄、空選取仍走既有導航',false,[],1],
  ['一般捨棄、非空選取仍清除並使舊導航失效',false,[{kind:'parameter',id:8}],1],
]){
  const oc={sel:items[0]??null,selection:items,parameterCreating:true,navigationSequence:7};
  const c={oc,state:{fresh:true,card:{id:60}},clearTimeout(){},timer:null,retirePreview(){},paintDraft(){},serial:0,$(){return{};},renderInspector(){},
    ocSetSelection(items){oc.navigationSequence++;oc.selection=items;oc.sel=null;return true;}};
  vm.createContext(c);vm.runInContext(discard,c);c.discard(c.state,{returningToSource:returning});
  assert.equal(oc.navigationSequence,7+expected,name);assert.equal(oc.selection.length,0,name);assert.equal(oc.sel,null,name);
  rows.push({name,navigationBefore:7,navigationAfter:oc.navigationSequence});
}
console.log(JSON.stringify(rows));
