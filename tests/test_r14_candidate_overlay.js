'use strict';
/* R14 / #514 redesign (D19a, I8a, R32; H4-01 arbitration).
 * Part 1 runs the shipped GridRuleLines transport validator: a candidate
 * overlay accepts only this preview's closed envelope and never a formal line
 * reference for source-level lines. Part 2 runs the shipped boundary-pair
 * workspace in the existing finite-DOM fixture of tests/test_boundary_pair_ui.js
 * (loaded unchanged, without its test cases): the pair preview must consult
 * the central preflight with its own lease before any HTTP preview, and a
 * refusal (e.g. a held grid-editor candidate) must neither POST nor keep a
 * lease. HTTP replies there are scripted protocol fixtures, not native or
 * browser evidence; the real-browser overlay walk is canvas section P5514. */
const {test:nodeTest}=require('node:test'),assert=require('node:assert/strict');
const test=(name,fn)=>nodeTest(name,{timeout:5000},fn);
const fs=require('node:fs'),path=require('node:path'),{createRequire}=require('node:module');
const root=process.env.GEOMETRY_R14_OVERLAY_ROOT||path.resolve(__dirname,'..');
const lines=require(path.join(root,'geometry-web/grid-rule-lines.js'));

const target={token:41,side:'after',systemId:31,ruleKey:1,cell:['0','0']};
function reply(){
  return {ok:true,candidate:{kind:'reference',token:41,side:'after',revision:'7'},
    source:{id:31,rules:[{ruleKey:1}]},
    metrics:{u:{pitch:917,divisions:7,innerStep:131},v:{pitch:400,divisions:2,innerStep:200}},
    query:{ok:true,systemId:31,ruleKey:1,cell:['0','0'],bounds:[916,0,1833,400],lines:[
      {axis:'u',innerIndex:0,coordinate:1047,segments:[[[1047,0],[1047,400]]],ref:null},
      {axis:'v',innerIndex:0,coordinate:200,segments:[[[916,200],[1833,200]]],ref:null}]}};
}

test('R14CO_COMMAND: only the explicit reference token, a side and an exact signed cell are queried',()=>{
  assert.equal(lines.candidateCommand(target),'grid-rule-candidate-query reference 41 side after system 31 rule 1 cell 0 0');
  assert.equal(lines.candidateCommand({...target,side:'before',cell:['-9223372036854775808','12']}),
    'grid-rule-candidate-query reference 41 side before system 31 rule 1 cell -9223372036854775808 12');
  for(const bad of [{token:0},{token:'41'},{token:4294967296},{side:'live'},{ruleKey:0},{cell:['0']},{cell:['01','0']},{cell:[0,0]},{systemId:-1}])
    assert.throws(()=>lines.candidateCommand({...target,...bad}),/目標不完整/,JSON.stringify(bad));
});

test('R14CO_ROWS: a closed native envelope yields display rows without formal references',()=>{
  const out=lines.candidateRows(reply(),target);
  assert.deepEqual(out.bounds,[916,0,1833,400]);assert.deepEqual(out.cell,['0','0']);
  assert.deepEqual(out.metrics.u,{pitch:917,divisions:7,innerStep:131});
  assert.deepEqual(out.lines.map(l=>[l.axis,l.innerIndex,l.coordinate,l.ref]),[['u',0,1047,null],['v',0,200,null]]);
});

test('R14CO_NO_FORGED_REF: a source-level candidate line carrying a formal tuple is refused (D19a)',()=>{
  const forged=reply();
  forged.query.lines[0].ref={kind:'grid-rule-line',appliedGridId:5,systemId:31,ruleKey:1,cellI:'0',cellJ:'0',axis:'u',innerIndex:0};
  assert.throws(()=>lines.candidateRows(forged,target),/引用與查詢目標不符/);
});

test('R14CO_ENVELOPE: another token, side, kind, source or an open envelope is not this preview',()=>{
  const cases={
    token:r=>{r.candidate.token=42;},tokenText:r=>{r.candidate.token='41';},side:r=>{r.candidate.side='before';},
    kind:r=>{r.candidate.kind='engineering';},revision:r=>{r.candidate.revision=7;},source:r=>{r.source.id=32;},
    extra:r=>{r.preview={token:41};},missing:r=>{delete r.metrics;},
    metrics:r=>{r.metrics.u.innerStep=130;},zero:r=>{r.metrics.v={pitch:0,divisions:1,innerStep:0};},
    cell:r=>{r.query.cell=['1','0'];},rule:r=>{r.query.ruleKey=2;}};
  assert.equal(typeof lines.candidateRows,'function','shipped validator must exist');
  for(const [name,damage] of Object.entries(cases)){const r=reply();damage(r);
    assert.throws(()=>lines.candidateRows(r,target),/不屬於本次預覽|尺寸摘要不完整|身分不符/,name);}
});

test('R14CO_STALE_CODE: native refusals keep their code and never yield geometry',()=>{
  for(const code of ['CANDIDATE_STALE','CANDIDATE_KIND','QUERY_NOT_FOUND']){
    let caught=null;
    try{lines.candidateRows({ok:false,code,error:'native '+code},target);}catch(error){caught=error;}
    assert(caught,code);assert.equal(caught.code,code);
  }
});

/* I25a lists a selector change as a legal edit: each side is read in a cell its
 * own rule covers. A cell selector names its own cell; all-cells borrows the
 * other side's cell, else the explicitly selected main cell, else (0,0). The
 * order is the same for both sides: a cell a selector names outranks the canvas
 * selection, which is only a display sample (R32), so the two sides differ in
 * cell only when both selectors name different cells. */
const cellRule=(i,j)=>({ruleKey:1,selector:{kind:'cell',cell:[i,j]}}),allRule={ruleKey:1,selector:{kind:'all-cells'}};
test('R14CO_CELLS_SELECTOR_EDIT: each side of an edit is read in a cell its own rule covers (I25a)',()=>{
  assert.equal(typeof lines.candidateCells,'function','shipped cell chooser must exist');
  const c=args=>lines.candidateCells(args);
  assert.deepEqual(c({intent:'edit',before:cellRule('0','0'),after:cellRule('1','0'),selected:null}),{before:['0','0'],after:['1','0']});
  assert.deepEqual(c({intent:'edit',before:cellRule('1','0'),after:allRule,selected:null}),{before:['1','0'],after:['1','0']});
  assert.deepEqual(c({intent:'edit',before:cellRule('1','0'),after:allRule,selected:['2','-2']}),{before:['1','0'],after:['1','0']});
  assert.deepEqual(c({intent:'edit',before:allRule,after:cellRule('1','0'),selected:['5','5']}),{before:['1','0'],after:['1','0']});
  assert.deepEqual(c({intent:'edit',before:allRule,after:allRule,selected:['3','-4']}),{before:['3','-4'],after:['3','-4']});
  assert.deepEqual(c({intent:'edit',before:allRule,after:allRule,selected:null}),{before:['0','0'],after:['0','0']});
  assert.deepEqual(c({intent:'edit',before:cellRule('-9223372036854775808','9223372036854775807'),after:cellRule('0','0'),selected:null}),
    {before:['-9223372036854775808','9223372036854775807'],after:['0','0']});
});
test('R14CO_CELLS_CREATE_DELETE: a new rule reads only after, a deleted rule only its own before cell',()=>{
  const c=args=>lines.candidateCells(args);
  assert.deepEqual(c({intent:'create',before:null,after:cellRule('-3','-2'),selected:['9','9']}),{after:['-3','-2']});
  assert.deepEqual(c({intent:'create',before:null,after:allRule,selected:['1','1']}),{after:['1','1']});
  assert.deepEqual(c({intent:'delete',before:cellRule('4','0'),after:null,selected:['1','1']}),{before:['4','0']});
  assert.deepEqual(c({intent:'delete',before:allRule,after:null,selected:null}),{before:['0','0']});
  assert.deepEqual(c({intent:'delete',before:allRule,after:null,selected:['2','-2']}),{before:['2','-2']});
  assert.deepEqual(c({intent:'create',before:null,after:allRule,selected:null}),{after:['0','0']});
});
test('R14CO_CELLS_REFUSE: a missing side, an unknown selector or an inexact cell draws nothing',()=>{
  const c=args=>()=>lines.candidateCells(args);
  for(const [name,args] of Object.entries({
    editNoBefore:{intent:'edit',before:null,after:cellRule('0','0'),selected:null},
    editNoAfter:{intent:'edit',before:cellRule('0','0'),after:null,selected:null},
    createNoAfter:{intent:'create',before:null,after:null,selected:null},
    deleteNoBefore:{intent:'delete',before:null,after:null,selected:null},
    kind:{intent:'edit',before:{ruleKey:1,selector:{kind:'rows'}},after:allRule,selected:null},
    leadingZero:{intent:'edit',before:cellRule('01','0'),after:allRule,selected:null},
    overflow:{intent:'create',before:null,after:cellRule('9223372036854775808','0'),selected:null},
    selected:{intent:'create',before:null,after:allRule,selected:['1.5','0']},
    intent:{intent:'move',before:allRule,after:allRule,selected:null}}))
    assert.throws(c(args),/候選/,name);
});

/* D19a: a selector is all-cells or one cell. The overlay names each side by its
 * selector; the cell it queried for an all-cells rule is only an example (R32:
 * a display sample never stands in for the selector). "Range changed" compares
 * the two selectors, never the queried cells. */
const ALL=(i,j)=>`每個主格（以 cell (${i}, ${j}) 為例）`,ONE=(i,j)=>`指定 cell (${i}, ${j})`;
const labelsOf=(intent,before,after,selected=null)=>{
  const cells=lines.candidateCells({intent,before,after,selected});
  return {cells,...lines.candidateLabels({intent,before,after,cells})};
};
const spoken=l=>[l.what,...l.figures.flatMap(f=>[f.name,f.kind])].join('\n');
test('R14CO_LABELS_CELL_TO_ALL_PICKED: an all-cells candidate is never named as the picked cell',()=>{
  assert.equal(typeof lines.candidateLabels,'function','shipped label composer must exist');
  const l=labelsOf('edit',cellRule('1','0'),allRule,['1','1']);
  assert.deepEqual(l.cells,{before:['1','0'],after:['1','0']});
  assert.equal(l.changed,true);assert.equal(l.split,false);
  assert.equal(l.what,`範圍改變：原範圍為${ONE(1,0)}，候選範圍為${ALL(1,0)}；虛線為目前子線，實線為候選子線`);
  assert.deepEqual(l.figures,[{sides:['before','after'],name:`原範圍：${ONE(1,0)}；候選範圍：${ALL(1,0)}`,kind:'目前與候選子線'}]);
  assert.doesNotMatch(spoken(l),/範圍 cell \(|cell \(1, 1\)/);
});
test('R14CO_LABELS_BY_SELECTOR: whatever cell was queried, the name comes from the selector',()=>{
  // The chooser is not consulted here: an all-cells side sampled in another cell is still "每個主格".
  const l=lines.candidateLabels({intent:'edit',before:cellRule('1','0'),after:allRule,cells:{before:['1','0'],after:['1','1']}});
  assert.equal(l.changed,true);assert.equal(l.split,true);
  assert.deepEqual(l.figures,[{sides:['before'],name:`原範圍：${ONE(1,0)}`,kind:'目前子線'},{sides:['after'],name:`候選範圍：${ALL(1,1)}`,kind:'候選子線'}]);
  assert.equal(l.what,`範圍改變：原範圍為${ONE(1,0)}，候選範圍為${ALL(1,1)}；左圖虛線為目前子線，右圖實線為候選子線`);
  assert.doesNotMatch(spoken(l),/指定 cell \(1, 1\)|範圍 cell \(/);
  // Same selectors sampled in two cells are not a range change.
  const same=lines.candidateLabels({intent:'edit',before:allRule,after:allRule,cells:{before:['0','0'],after:['3','-4']}});
  assert.equal(same.changed,false);assert.equal(same.split,true);assert.doesNotMatch(same.what,/範圍改變/);
  assert.match(same.what,/^範圍未變：/);
});
test('R14CO_LABELS_RANGE_CHANGE: cell→all and all→cell say the range changes even in one shared cell',()=>{
  const toAll=labelsOf('edit',cellRule('1','0'),allRule);
  assert.equal(toAll.changed,true);assert.equal(toAll.split,false);
  assert.equal(toAll.what,`範圍改變：原範圍為${ONE(1,0)}，候選範圍為${ALL(1,0)}；虛線為目前子線，實線為候選子線`);
  const toCell=labelsOf('edit',allRule,cellRule('2','-1'),['5','5']);
  assert.deepEqual(toCell.cells,{before:['2','-1'],after:['2','-1']});
  assert.equal(toCell.changed,true);assert.equal(toCell.split,false);
  assert.equal(toCell.what,`範圍改變：原範圍為${ALL(2,-1)}，候選範圍為${ONE(2,-1)}；虛線為目前子線，實線為候選子線`);
  assert.deepEqual(toCell.figures,[{sides:['before','after'],name:`原範圍：${ALL(2,-1)}；候選範圍：${ONE(2,-1)}`,kind:'目前與候選子線'}]);
  const moved=labelsOf('edit',cellRule('0','0'),cellRule('1','0'),['7','7']);
  assert.equal(moved.changed,true);assert.equal(moved.split,true);
  assert.equal(moved.what,`範圍改變：原範圍為${ONE(0,0)}，候選範圍為${ONE(1,0)}；左圖虛線為目前子線，右圖實線為候選子線`);
  assert.deepEqual(moved.figures.map(f=>f.name),[`原範圍：${ONE(0,0)}`,`候選範圍：${ONE(1,0)}`]);
});
test('R14CO_LABELS_SAME_RANGE: an unchanged selector is not announced as a range change',()=>{
  const cell=labelsOf('edit',cellRule('-3','-2'),cellRule('-3','-2'),['1','1']);
  assert.equal(cell.changed,false);assert.equal(cell.split,false);
  assert.equal(cell.what,`${ONE(-3,-2)}：虛線為目前子線，實線為候選子線`);
  assert.deepEqual(cell.figures,[{sides:['before','after'],name:ONE(-3,-2),kind:'目前與候選子線'}]);
  const all=labelsOf('edit',allRule,allRule,['3','-4']);
  assert.equal(all.changed,false);assert.equal(all.split,false);
  assert.equal(all.what,`${ALL(3,-4)}：虛線為目前子線，實線為候選子線`);
  assert.deepEqual(all.figures,[{sides:['before','after'],name:ALL(3,-4),kind:'目前與候選子線'}]);
});
test('R14CO_LABELS_CREATE_DELETE: a new or deleted all-cells rule is shown in an example cell and says so',()=>{
  const created=labelsOf('create',null,allRule);
  assert.equal(created.what,`${ALL(0,0)}：實線為候選子線`);
  assert.deepEqual(created.figures,[{sides:['after'],name:ALL(0,0),kind:'候選子線'}]);
  assert.equal(labelsOf('create',null,allRule,['1','1']).what,`${ALL(1,1)}：實線為候選子線`);
  assert.equal(labelsOf('create',null,cellRule('-3','-2'),['9','9']).what,`${ONE(-3,-2)}：實線為候選子線`);
  const deleted=labelsOf('delete',allRule,null);
  assert.equal(deleted.what,`${ALL(0,0)}：確認後移除虛線所示的子線`);
  assert.deepEqual(deleted.figures,[{sides:['before'],name:ALL(0,0),kind:'目前子線'}]);
  assert.equal(labelsOf('delete',allRule,null,['2','-2']).what,`${ALL(2,-2)}：確認後移除虛線所示的子線`);
  assert.equal(labelsOf('delete',cellRule('4','0'),null,['1','1']).what,`${ONE(4,0)}：確認後移除虛線所示的子線`);
  for(const l of [created,deleted])assert.equal(l.changed,false);
});
test('R14CO_LABELS_REFUSE: labels are composed only for a complete, exact target',()=>{
  const c=args=>()=>lines.candidateLabels(args);
  for(const [name,args] of Object.entries({
    noCells:{intent:'edit',before:allRule,after:allRule},
    missingSide:{intent:'edit',before:allRule,after:allRule,cells:{after:['0','0']}},
    inexact:{intent:'create',before:null,after:allRule,cells:{after:['01','0']}},
    kind:{intent:'create',before:null,after:{ruleKey:1,selector:{kind:'rows'}},cells:{after:['0','0']}},
    foreignCell:{intent:'create',before:null,after:cellRule('1','0'),cells:{after:['2','0']}},
    intent:{intent:'move',before:allRule,after:allRule,cells:{before:['0','0'],after:['0','0']}}}))
    assert.throws(c(args),/候選/,name);
});

/* Load the existing boundary-pair fixture text unchanged, up to its first case. */
function pairFixture(){
  const file=path.join(root,'tests/test_boundary_pair_ui.js'),source=fs.readFileSync(file,'utf8');
  const cut=source.indexOf("\ntest('R335-UI-RAW");
  assert(cut>0,'boundary-pair fixture boundary must remain identifiable');
  const load=new Function('require','__dirname','process',source.slice(0,cut)+'\nreturn {fixture,tick};');
  return load(createRequire(file),path.dirname(file),{env:{...process.env,GEOMETRY_BOUNDARY_PAIR_UI_ROOT:root}});
}

test('R14CO_PAIR_PREFLIGHT_REFUSAL: a refused central preflight sends no pair preview and keeps no lease',async()=>{
  const {fixture}=pairFixture(),f=await fixture(),seen=[];
  f.env.ReferenceWorkspace.prepareExternalPreview=async request=>{
    seen.push({kind:request.kind,owner:request.owner,lease:f.env.timberPreview,posts:f.requests('preview').length});
    throw Error('網格工作區有候選待確認；請回網格工作區確認或取消後再預覽。');
  };
  await f.open();f.pick();
  assert.equal(await f.adapter.preview(),false);
  assert.equal(seen.length,1,'pair preview must consult the central preflight');
  assert.equal(seen[0].kind,'boundary-pair');
  assert(seen[0].owner&&seen[0].owner===seen[0].lease&&seen[0].owner.kind==='boundary-pair','preflight names the exact pair lease');
  assert.equal(seen[0].posts,0,'preflight runs before any HTTP preview');
  assert.equal(f.requests('preview').length,0,'refusal sends no pair preview');
  assert.equal(f.env.timberPreview,null,'refusal releases only this new lease');
  assert.equal(f.commands().length,0,'refusal cancels nothing');
  assert.match(f.node('tbPairStatus').textContent,/網格工作區有候選待確認/);
});

test('R14CO_PAIR_PREFLIGHT_PASS: an accepted preflight precedes the unchanged pair preview',async()=>{
  const {fixture,tick}=pairFixture(),f=await fixture(),order=[];
  f.env.ReferenceWorkspace.prepareExternalPreview=async request=>{order.push('preflight:'+request.kind);};
  await f.open();f.pick();
  const pending=f.adapter.preview();await f.awaitDialog();
  order.push('posts:'+f.requests('preview').length);
  assert.deepEqual(order,['preflight:boundary-pair','posts:1']);
  await f.node('impact-cancel').onclick();await tick();
  assert.equal(await pending,false);assert.equal(f.env.timberPreview,null);
});
