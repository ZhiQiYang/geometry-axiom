'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ROOT=process.env.H2_DISPATCH_SOURCE_ROOT||path.resolve(__dirname,'..');
const F=require(path.join(ROOT,'geometry-web/framing-recipes.js'));
const S=require(path.join(ROOT,'geometry-web/framing-template-session.js'));
const native=fs.readFileSync(path.join(ROOT,'geometry-web/framing_template_bridge.inc'),'utf8');
const session=fs.readFileSync(path.join(ROOT,'geometry-web/framing-template-session.js'),'utf8');
const transport=fs.readFileSync(path.join(ROOT,'geometry-web/framing_template_transport.py'),'utf8');
const rows=[
  ['flat-ceiling',1,1],['flat-ceiling',2,2],['flat-ceiling',7,7],
  ['flat-ceiling',3,3],['flat-ceiling-rbutt',1,2],['flat-ceiling',4,4],
  ['flat-ceiling-rc-column',1,2],
];
const key=t=>t.id+'/'+t.version;
function dispatchViolations(text){
  return [
    /(?:c->profile|profile)->version\s*(?:==|!=|<=|>=|<|>)\s*\d/,
    /(?:this\.template|template|tpl)\.version\s*(?:===|!==|==|!=|<=|>=|<|>)\s*\d/,
    /framing-template-read(?:-result)?\/['"]\s*\+\s*this\.template\.version/,
    /framing-template-read\/%u[^\n]*p->version/,
    /\bdefault\s*:\s*(?:return\s+)?(?:wood_flat|FRAMING_GENERATOR)/,
  ].filter(pattern=>pattern.test(text));
}
test('H2_COMPLETE_TUPLE_CATALOG keeps seven identities without collapsing equal version numbers',()=>{
  assert.deepEqual(F.TEMPLATES.map(t=>[t.id,t.version]),rows.map(r=>r.slice(0,2)),'H2_COMPLETE_TUPLE_CATALOG');
  assert.equal(new Set(F.TEMPLATES.map(key)).size,7,'H2_TUPLE_KEYS_UNIQUE');
  for(const [id,version,readVersion] of rows){
    const p=F.PROFILES?.[id+'/'+version];
    assert.ok(p,'H2_EXPLICIT_REGISTRATION_LOOKUP '+id+'/'+version);
    assert.equal(p.readVersion,readVersion,'H2_READ_PROTOCOL_IS_EXPLICIT '+id+'/'+version);
    assert.equal(typeof p.enabled,'boolean');
  }
});
test('H2_NATIVE_TUPLE_CATALOG lists the same seven pairs and explicit read protocol',()=>{
  const block=native.match(/g_framing_profiles\[\]\s*=\s*\{([\s\S]*?)\n\};/)?.[1]||'';
  const got=Array.from(block.matchAll(/\{"([a-z-]+)",(\d+),(\d+),/g),m=>[m[1],Number(m[2]),Number(m[3])]);
  assert.deepEqual(got,rows,'H2_NATIVE_TUPLE_CATALOG');
  assert.match(native,/uint32_t version,read_version/,'H2_NATIVE_READ_PROTOCOL_FIELD');
});
test('H2_NO_VERSION_ONLY_OR_DEFAULT_DISPATCH guards all dispatch paths and catches counterexamples',()=>{
  assert.deepEqual(dispatchViolations(native+'\n'+session),[],'H2_NO_VERSION_ONLY_OR_DEFAULT_DISPATCH');
  for(const bad of ['if(c->profile->version==3){}','if(template.version===1){}',
    "const schema='framing-template-read/'+this.template.version;",
    'snprintf(schema,sizeof schema,"framing-template-read/%u",p->version);',
    'default: return wood_flat_build();']){
    assert.ok(dispatchViolations(bad).length,'H2_GUARD_COUNTEREXAMPLE '+bad);
  }
});
test('H2_READ_PROTOCOL_IS_EXPLICIT is used by Session, native and Python transport',()=>{
  assert.match(session,/readVersion/,'H2_READ_PROTOCOL_IS_EXPLICIT: session');
  assert.match(native,/framing-template-read\/%u[^\n]*p->read_version/,'H2_READ_PROTOCOL_IS_EXPLICIT: native');
  assert.match(transport,/READ_PROTOCOLS/,'H2_READ_PROTOCOL_IS_EXPLICIT: transport');
  assert.doesNotMatch(transport,/version['"]\]\s*!=\s*int\(schema/,'H2_NO_VERSION_IS_PROTOCOL');
});
test('H2_LEGACY_SELECTORS remain exactly 1/2/7 and explicit pairs do not fall back',()=>{
  for(const [n,t] of [[1,F.TEMPLATE],[2,F.POLICY_A_TEMPLATE],[7,F.TEMPLATE_V7]])assert.equal(F.resolveTemplate(n),t);
  for(const n of [0,3,4,5,6,8,128,'1',null])assert.equal(F.resolveTemplate(n),null,'H2_NO_NEW_BARE_VERSION_ALIAS '+n);
  for(const t of [{id:'unknown',version:1},{id:'flat-ceiling-rbutt',version:2},{id:'flat-ceiling',version:99}]){
    assert.equal(F.resolveTemplate(t),null,'H2_UNKNOWN_PAIR_NO_FALLBACK');
  }
  const foreign={id:'other-template',version:1,policyFingerprint:'a'.repeat(64)};
  assert.equal(F.resolveTemplate(1,[...F.TEMPLATES,foreign]),F.TEMPLATE,'H2_SAME_VERSION_OTHER_ID');
});
test('H2_UNKNOWN_RECIPE_IS_READ_ONLY keeps saved bytes and rejects known wrong policy',()=>{
  const recipe=F.create('r','原配方');
  recipe.template={id:'future-template',version:1,policyFingerprint:'a'.repeat(64)};
  const before=JSON.stringify(recipe);F.validateRecipe(recipe);
  assert.equal(F.availability(recipe).canGenerate,false,'H2_UNKNOWN_READ_ONLY');
  assert.equal(JSON.stringify(recipe),before,'H2_UNKNOWN_RECIPE_BYTE_STABLE');
  assert.throws(()=>F.assertGeneratable(recipe),/FT_GENERATOR_UNAVAILABLE/);
  recipe.template={...F.TEMPLATE,policyFingerprint:'0'.repeat(64)};
  assert.throws(()=>F.validateRecipe(recipe),/FT_RECIPE_POLICY/,'H2_KNOWN_WRONG_POLICY');
});
test('H2_UNLISTED_SESSION refuses unknown tuple before transport or writes',async()=>{
  let calls=0,writes=0;
  const host={getProjectState:()=>({contextToken:'project',revision:0}),getEvidenceState:()=>({session:'session'}),assertEditable(){},readFeatureAttachment:()=>null,setFeatureAttachment(){writes++;}};
  const s=new S.Session({host,transport:{post:async()=>{calls++;return {ok:false};}},boundaryId:1});
  await assert.rejects(()=>s.open({id:'flat-ceiling-rbutt',version:7,policyFingerprint:F.TEMPLATE_V7.policyFingerprint}),/FT_GENERATOR_UNAVAILABLE|FT_TEMPLATE_DISPATCH/);
  assert.equal(calls,0,'H2_UNLISTED_SESSION_NO_REQUEST');assert.equal(writes,0,'H2_UNLISTED_SESSION_ZERO_WRITE');
  assert.deepEqual(s.template,F.TEMPLATE,'H2_UNLISTED_SESSION_IDENTITY_UNCHANGED');
});
test('H2_DISABLED_IS_NOT_SHIPPED does not expose a merely registered generator',()=>{
  assert.ok(F.PROFILES,'H2_EXPLICIT_REGISTRATION_LOOKUP');
  for(const t of F.TEMPLATES){
    const p=F.PROFILES[key(t)];
    assert.equal(F.availability({template:t}).canGenerate,p.enabled,'H2_ENABLED_ONLY '+key(t));
    if(!p.enabled)assert.throws(()=>F.create('later','尚未啟用',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},t),/FT_GENERATOR_UNAVAILABLE/,'H2_DISABLED_CREATE '+key(t));
  }
});
