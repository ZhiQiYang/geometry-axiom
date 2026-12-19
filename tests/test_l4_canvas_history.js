'use strict';
// L4 unit fixtures. No synthetic count/cost is adopted.
// Small on-disk fixtures call the ORIGINAL strict registry loader.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const vm=require('node:vm'),{createRequire}=require('node:module');
const root=path.resolve(__dirname,'..'),registry=require('../geometry-web/canvas_registry.js');
const r16=require('./diagnostics/r16_canvas_extension.cjs');
const clone=value=>structuredClone(value),json=file=>JSON.parse(fs.readFileSync(file,'utf8'));
function write(base,name,value){const file=path.join(base,name);fs.mkdirSync(path.dirname(file),{recursive:true});fs.writeFileSync(file,registry.encode(value));}
function withLegacyRepo(body){
  const base=fs.mkdtempSync(path.join(os.tmpdir(),'geometry-l4-canvas-'));
  try{
    for(const file of [registry.META,registry.ARCHIVE_PLAN,registry.ARCHIVE_GOLDEN]){
      fs.mkdirSync(path.dirname(path.join(base,file)),{recursive:true});fs.copyFileSync(path.join(root,file),path.join(base,file));
    }
    const golden=json(path.join(base,registry.ARCHIVE_GOLDEN));
    for(const id of Object.keys(golden.sections)){const file=registry.DIRECTORY+'/'+id+'.json';
      fs.mkdirSync(path.dirname(path.join(base,file)),{recursive:true});fs.copyFileSync(path.join(root,file),path.join(base,file));}
    return body(base);
  }finally{fs.rmSync(base,{recursive:true,force:true});}
}
function structuralCurrent(base){
  const current=registry.load(base);
  // Only structural callback inputs: not a measurement or scheduling oracle.
  const rows=fs.readdirSync(path.join(root,registry.DIRECTORY)).sort()
    .map(name=>json(path.join(root,registry.DIRECTORY,name))).filter(row=>!current.baseline.ids.includes(row.id));
  current.extensions=rows.filter(row=>row.execution.kind==='module');
  current.drivers=rows.filter(row=>row.execution.kind==='driver');current.fragments.push(...clone(rows));
  for(const row of current.drivers){
    const sections=current.plan.shards.find(unit=>unit.index===row.unit).sections,at=sections.indexOf(row.order.anchor.after);
    assert.equal(sections[at+1],row.order.anchor.before,'L4_FIXTURE_DRIVER_ANCHOR');sections.splice(at+1,0,row.id);
  }
  current.plan.shards[1].sections.splice(-1,0,...current.extensions.map(row=>row.id));
  for(const row of rows)current.golden.sections[row.id]=row.assertions;
  current.golden.total=Object.values(current.golden.sections).reduce((a,b)=>a+b,0);current.acceptance=false;return current;
}
function addModule(current,id,count){
  assert.ok(!Object.hasOwn(current.golden.sections,id),'L4_FIXTURE_FRESH_ID');
  const row={id,assertions:count,unit:2,order:{after:[],before:[]},execution:{kind:'module'}}; // order 照 cdp_sections.d schema（H5 的 r16 檢查會讀）
  current.extensions.push(row);current.fragments.push(clone(row));current.plan.shards[1].sections.splice(-1,0,id);
  current.golden.sections[id]=count;current.golden.total+=count;
}
function freshIds(current,count){
  const ids=[];
  for(let number=53691;ids.length<count;number++){
    const id='P'+number;if(!Object.hasOwn(current.golden.sections,id))ids.push(id);
  }
  return ids;
}
// The original r16 module with exactly one layer withheld: the H5 frozen
// legacy-count assertion. Every other assertion and computation is the real
// module's. Withheld mismatches are recorded so the caller can prove that
// layer was reached and was the only one bypassed.
function r16WithoutH5LegacyCount(){
  const filename=require.resolve('./diagnostics/r16_canvas_extension.cjs'),actual=createRequire(filename),strict=require('node:assert/strict'),withheld=[];
  const equal=(value,expected,message)=>{
    if(typeof message==='string'&&message.startsWith('H5_HISTORY_LEGACY_COUNT:')){if(value!==expected)withheld.push(message);return;}
    return strict.equal(value,expected,message);
  };
  const guarded=new Proxy(strict,{get:(target,key)=>key==='equal'?equal:target[key]});
  const module={exports:{}};
  vm.runInThisContext('(function(require,module,exports,__filename,__dirname){'+fs.readFileSync(filename,'utf8')+'\n})',{filename})(
    name=>name==='node:assert/strict'?guarded:actual(name),module,module.exports,filename,path.dirname(filename));
  return {module:module.exports,withheld};
}
function callbacks(relative,current,base,{r16Module=null}={}){
  const filename=path.join(root,relative),actual=createRequire(filename),captured=[];
  const register=(title,fn)=>captured.push({title,fn});register.test=register;
  const req=name=>{
    if(name==='node:test')return register;
    if(r16Module&&name==='./diagnostics/r16_canvas_extension.cjs')return r16Module;
    if(name==='../geometry-web/canvas_registry.js')return {...registry,load:()=>clone(current),
      legacyView:(_root,options)=>{assert.ok(!options?.allowCandidates,'L4_HISTORY_STRICT_LOADER_REQUIRED');return registry.legacyView(base);}};
    if(name==='../geometry-web/canvas_shards.js')return {...actual(name),loadGolden:()=>clone(current.golden),loadPlan:()=>clone(current.plan)};
    return actual(name);
  };
  const module={exports:{}},extra=relative.endsWith('test_framing_template_browser_scope.js')?'\nmodule.exports.synthetic=synthetic;':'';
  vm.runInThisContext('(function(require,module,exports,__filename,__dirname){'+fs.readFileSync(filename,'utf8')+extra+
    '\n})',{filename})(req,module,module.exports,filename,path.dirname(filename));
  return {...module.exports,one(title){const hits=captured.filter(row=>row.title===title);
    assert.equal(hits.length,1,'L4_ORIGINAL_CALLBACK_EXACTLY_ONCE:'+title);return hits[0].fn;}};
}
const derivedTitle='R205D_HISTORY_USES_VERIFIED_AGGREGATION_WITH_UNCHANGED_OLD_COUNTS';
test('L4_CANVAS_UNRELATED_REGISTERED_ADDITIONS_KEEP_ORIGINAL_R205D_ORACLE',()=>{
  withLegacyRepo(base=>{const available=freshIds(structuralCurrent(base),2);for(const ids of [available,[...available].reverse()]){
    const current=structuralCurrent(base);for(const id of ids)addModule(current,id,id===available[0]?3:7);
    const before=JSON.stringify(current);callbacks('tests/test_derived_host_presentation.js',current,base).one(derivedTitle)();
    assert.equal(JSON.stringify(current),before,'L4_HISTORY_FIXTURE_ZERO_WRITE');
  }});
});
test('L4_R03_HISTORICAL_IDS_AND_COUNTS_EXACT_WITH_UNRELATED_ADDITIONS',()=>{
  withLegacyRepo(base=>{
    const current=structuralCurrent(base),ids=freshIds(current,2);addModule(current,ids[0],3);addModule(current,ids[1],7);
    const got=callbacks('tests/test_framing_template_browser_scope.js',current,base).synthetic(),historical=registry.legacyView(base);
    assert.deepEqual(got.golden,historical.golden,'L4_R03_HISTORICAL_IDS_AND_COUNTS_EXACT');
    assert.deepEqual(got.plan,historical.plan,'L4_R03_HISTORICAL_OWNER_ORDER_EXACT');
  });
});
test('L4_R205D_HISTORICAL_COUNT_DRIFT_STILL_REJECTED',()=>{
  withLegacyRepo(base=>{
    const current=structuralCurrent(base),id=current.baseline.ids[0];current.golden.sections[id]++;current.golden.total++;
    // Two independent layers must each reject the drift. H5 (#561) in r16
    // rejects it first on the real path; with only that assertion withheld,
    // the original R205D oracle must still reject it by its own name.
    assert.throws(()=>callbacks('tests/test_derived_host_presentation.js',current,base).one(derivedTitle)(),
      /H5_HISTORY_LEGACY_COUNT:/,'L4_H5_FROZEN_COUNT_REJECTED');
    const isolated=r16WithoutH5LegacyCount();
    assert.throws(()=>callbacks('tests/test_derived_host_presentation.js',current,base,{r16Module:isolated.module}).one(derivedTitle)(),
      /R205D_HISTORY_EXACT_LEGACY_COUNTS/,'L4_R205D_FROZEN_COUNT_REJECTED');
    assert.ok(isolated.withheld.length>0&&isolated.withheld.every(message=>message==='H5_HISTORY_LEGACY_COUNT:'+id),
      'L4_R205D_ONLY_H5_LEGACY_COUNT_WITHHELD');
  });
});
test('L4_R205D_HISTORICAL_REMOVAL_STILL_REJECTED',()=>{
  withLegacyRepo(base=>{
    const current=structuralCurrent(base),id=current.baseline.ids[0];current.golden.total-=current.golden.sections[id];delete current.golden.sections[id];
    for(const shard of current.plan.shards)shard.sections=shard.sections.filter(name=>name!==id);
    assert.throws(()=>callbacks('tests/test_derived_host_presentation.js',current,base).one(derivedTitle)(),
      /R16_REGISTRY_EXACT_UNION/,'L4_R205D_MISSING_HISTORY_REJECTED');
  });
});
test('L4_CANVAS_REGISTERED_UNION_REJECTS_UNKNOWN_DUPLICATE_AND_COUNT_DRIFT',()=>{
  withLegacyRepo(base=>{
    const original=structuralCurrent(base);
    for(const mode of ['unknown','duplicate','count','partition']){
      const current=clone(original),unknown=freshIds(current,1)[0];
      if(mode==='unknown'){current.golden.sections[unknown]=1;current.golden.total++;current.plan.shards[1].sections.splice(-1,0,unknown);}
      if(mode==='duplicate')current.extensions.push(clone(current.extensions[0]));
      if(mode==='count'){current.golden.sections.P1231++;current.golden.total++;}
      if(mode==='partition')current.plan.shards[0].sections.push('P1231');
      assert.throws(()=>r16.registeredBeforeTouch(current),
        /R16_REGISTRY_UNIQUE_IDS|R16_REGISTRY_EXACT_UNION|R16_REGISTERED_COUNT|R16_REGISTRY_EXACT_PARTITION/,'L4_FULL_UNION_REJECTS_'+mode);
    }
  });
});
test('L4_CANVAS_STRICT_LOADER_REJECTS_HISTORICAL_COUNT_CHANGE',()=>{
  withLegacyRepo(base=>{const file=registry.DIRECTORY+'/P3.json',row=json(path.join(base,file));row.assertions++;write(base,file,row);
    assert.throws(()=>registry.legacyView(base),/R386_CANVAS_COUNT_DRIFT/);});
});
test('L4_CANVAS_STRICT_LOADER_REJECTS_REMOVED_HISTORY',()=>{
  withLegacyRepo(base=>{fs.unlinkSync(path.join(base,registry.DIRECTORY,'P3.json'));
    assert.throws(()=>registry.legacyView(base),/R386_CANVAS_MISSING_FRAGMENT/);});
});
test('L4_CANVAS_STRICT_LOADER_REJECTS_SAME_NAME_REPLACEMENT',()=>{
  withLegacyRepo(base=>{const row=json(path.join(base,registry.DIRECTORY,'P3.json'));fs.unlinkSync(path.join(base,registry.DIRECTORY,'P3.json'));
    write(base,registry.DIRECTORY+'/P53691.json',row);assert.throws(()=>registry.legacyView(base),/R386_CANVAS_FRAGMENT_NAME/);});
});
test('L4_CANVAS_STRICT_LOADER_REJECTS_HISTORICAL_COST_OR_OWNER_CHANGE',()=>{
  for(const mode of ['cost','owner'])withLegacyRepo(base=>{
    const file=registry.DIRECTORY+'/P3.json',row=json(path.join(base,file));
    if(mode==='cost')row.cost={receipt:'forged',sha256:'0'.repeat(64)};else row.unit=3-row.unit;
    write(base,file,row);assert.throws(()=>registry.legacyView(base),mode==='cost'?/R386_CANVAS_COST_LEGACY_OPAQUE/:/R386_CANVAS_OWNER/);
  });
});
function stage(base){
  const id='P53691',module=registry.MODULES+'/'+id+'.js';
  fs.mkdirSync(path.dirname(path.join(base,module)),{recursive:true});fs.writeFileSync(path.join(base,module),'module.exports = async helpers => {};\n');
  registry.stageModule(base,id);return {id,file:registry.DIRECTORY+'/'+id+'.json'};
}
test('L4_CANVAS_NEW_FRAGMENT_WITHOUT_RECEIPT_CANNOT_ENTER_HISTORY_ACCEPTANCE',()=>{
  withLegacyRepo(base=>{const {id}=stage(base),candidate=registry.load(base,{allowCandidates:true});
    assert.equal(candidate.acceptance,false);assert.ok(candidate.extensions.some(row=>row.id===id));
    assert.throws(()=>registry.legacyView(base),/R386_CANVAS_COST_RECEIPT_REQUIRED: P53691/);});
});
test('L4_CANVAS_NEW_FRAGMENT_FORGED_COST_CANNOT_BE_PROJECTED_AWAY',()=>{
  withLegacyRepo(base=>{const {file}=stage(base),row=json(path.join(base,file)),receipt='geometry-web/canvas-registry/costs/P53691/1/receipt.json';
    write(base,receipt,{schema:'forged',milliseconds:1});row.cost={receipt,sha256:'0'.repeat(64)};write(base,file,row);
    assert.throws(()=>registry.legacyView(base),/R386_CANVAS_COST_RECEIPT_HASH/);});
});
test('L4_CANVAS_ARCHIVED_BYTE_PIN_STILL_REJECTS_DRIFT',()=>{
  withLegacyRepo(base=>{fs.appendFileSync(path.join(base,registry.ARCHIVE_GOLDEN),' ');
    assert.throws(()=>registry.legacyView(base),/R386_CANVAS_ARCHIVE_PIN/);});
});

function adversaryProbe(body,marker){
  const python=process.env.GEOMETRY_PYTHON||(process.platform==='win32'?'python':'python3');
  const header=`import contextlib, io, pathlib, sys, tempfile
from unittest import mock
sys.path.insert(0, str(pathlib.Path('tests').resolve()))
sys.path.insert(0, str(pathlib.Path('tests/diagnostics').resolve()))
import derived_host_registry_adversary as adversary
expected = "R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]"
wrapped = 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS: ' + expected
`;
  const run=require('node:child_process').spawnSync(python,['-B','-c',header+body],{cwd:root,encoding:'utf8',timeout:60000});
  assert.equal(run.status,0,marker+'\n'+run.stdout+run.stderr);
  assert.equal(run.stdout.trim(),marker,marker+': completed original callback');
}
test('L4_R205D_ADVERSARY_ISOLATES_UNRELATED_PENDING_AND_STALE_SETUP',()=>{
  adversaryProbe(`original_load = adversary.registry.load_registry
for setup in ('R386_NATIVE_EXACT_EXPECTED: unrelated:pending',
              'R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: unrelated:stale'):
    def guarded_load(root, *args, **kwargs):
        if pathlib.Path(root).resolve() == adversary.ROOT.resolve():
            raise ValueError(setup)
        return original_load(root, *args, **kwargs)
    output = io.StringIO()
    with mock.patch.object(adversary.registry, 'load_registry', side_effect=guarded_load), contextlib.redirect_stderr(output):
        try:
            adversary.main()
        except (AssertionError, ValueError) as error:
            assert type(error) is AssertionError and str(error) == wrapped, 'L4_R205D_TARGET_NOT_SETUP: ' + str(error)
            cause = error.__cause__ or error.__context__
            assert type(cause) is ValueError and str(cause) == expected, 'L4_R205D_ORIGINAL_VALUEERROR_CONTEXT'
        else:
            raise AssertionError('L4_R205D_REAL_REJECTION_REQUIRED')
    assert output.getvalue().splitlines() == ['R205D_TARGET_NATIVE_RECEIPT: ' + expected], 'L4_R205D_EXACT_TARGET_ONCE'
print('L4_R205D_TARGET_NOT_SETUP')
`,'L4_R205D_TARGET_NOT_SETUP');
});
test('L4_R205D_ADVERSARY_REQUIRES_ORIGINAL_CAUSE_AND_FRAME',()=>{
  adversaryProbe(`def forged_value():
    raise ValueError(expected)
def forged_wrapper():
    try:
        forged_value()
    except ValueError as cause:
        raise AssertionError(wrapped) from cause
def detached_wrapper():
    raise AssertionError(wrapped)
for replay in (forged_value, forged_wrapper, detached_wrapper):
    output = io.StringIO()
    with mock.patch.object(adversary, 'replay', side_effect=replay), contextlib.redirect_stderr(output):
        try:
            adversary.expect_target_rejection({adversary.NODE_SUITE})
        except AssertionError as error:
            assert str(error) == 'R205D_ADVERSARY_WRONG_REJECTION', 'L4_R205D_CAUSE_FRAME_REQUIRED: ' + str(error)
        else:
            raise AssertionError('L4_R205D_CAUSE_FRAME_REQUIRED')
    assert not output.getvalue(), 'L4_R205D_FORGED_TARGET_MARKER_FORBIDDEN'
output = io.StringIO()
with mock.patch.object(adversary, 'replay', return_value=None), contextlib.redirect_stderr(output):
    try:
        adversary.expect_target_rejection({adversary.NODE_SUITE})
    except AssertionError as error:
        assert str(error) == 'R205D_ADVERSARY_FABRICATED_COST_ACCEPTED', 'L4_R205D_NO_REJECTION_NOT_ACCEPTED'
    else:
        raise AssertionError('L4_R205D_NO_REJECTION_NOT_ACCEPTED')
assert not output.getvalue(), 'L4_R205D_ACCEPTED_FAKE_COST_HAS_NO_TARGET_MARKER'
print('L4_R205D_CAUSE_FRAME_REQUIRED')
`,'L4_R205D_CAUSE_FRAME_REQUIRED');
});
test('L4_R205D_ADVERSARY_REJECTS_EARLY_REAL_RECEIPT_FAILURE',()=>{
  adversaryProbe(`from test_l4_native_history import fixed_baseline_fixture
with tempfile.TemporaryDirectory(prefix='geometry-l4-early-native-') as directory:
    isolated = pathlib.Path(directory)
    fixed_baseline_fixture(isolated)
    with mock.patch.object(adversary.checks.run_all, 'ROOT', isolated), \\
         mock.patch.object(adversary.checks.run_all, 'HERE', isolated / 'tests'), \\
         mock.patch.object(adversary.shards, '__file__', str(isolated / 'tests/native_shards.py')):
        adversary.replay()
        (isolated / adversary.registry.COSTS / (adversary.registry.key(adversary.NODE_SUITE) + '.json')).unlink()
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            try:
                adversary.expect_target_rejection({adversary.NODE_SUITE})
            except AssertionError as error:
                assert str(error) == 'R205D_ADVERSARY_WRONG_REJECTION', 'L4_R205D_EARLY_GUARD_NOT_TARGET: ' + str(error)
            else:
                raise AssertionError('L4_R205D_EARLY_GUARD_NOT_TARGET')
        assert not output.getvalue(), 'L4_R205D_EARLY_GUARD_HAS_NO_TARGET_MARKER'
print('L4_R205D_EARLY_GUARD_NOT_TARGET')
`,'L4_R205D_EARLY_GUARD_NOT_TARGET');
});
