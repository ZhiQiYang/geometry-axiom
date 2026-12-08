/* D/I/R<FT1>: project intent only. No generated geometry or search is stored here. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.GeometryFramingRecipes=api;})(typeof globalThis!=='undefined'?globalThis:this,()=>{
  'use strict';
  const KIND='framing-template-recipes',SCHEMA='framing-template-recipes/1',CAPABILITY=SCHEMA;
  const POLICY_FINGERPRINT='21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83';
  const TEMPLATE=Object.freeze({id:'flat-ceiling',version:1,policyFingerprint:POLICY_FINGERPRINT});
  const POLICY_A_TEMPLATE=Object.freeze({id:'flat-ceiling',version:2,policyFingerprint:'3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58'});
  const TEMPLATE_V7=Object.freeze({id:'flat-ceiling',version:7,policyFingerprint:'927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15'});
  const TEMPLATE_V3=Object.freeze({id:'flat-ceiling',version:3,policyFingerprint:'8d734a5128ac6e9e7ed486dbd7f86fc22997bb9a0f38cefd2ad314ecf14f87fc'});
  const RBUTT_TEMPLATE=Object.freeze({id:'flat-ceiling-rbutt',version:1,policyFingerprint:'2e4d5dc2507d00558dfd5a02389391101210c999bed8265bbee0a2656e2b9de7'});
  const TEMPLATE_V4=Object.freeze({id:'flat-ceiling',version:4,policyFingerprint:'48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225'});
  const RC_COLUMN_TEMPLATE=Object.freeze({id:'flat-ceiling-rc-column',version:1,policyFingerprint:'c168340bcb42fda02fc7b5207db0e33ee08a5d404153b731a5e568ed9091dbbf'});
  const TEMPLATES=Object.freeze([TEMPLATE,POLICY_A_TEMPLATE,TEMPLATE_V7,TEMPLATE_V3,RBUTT_TEMPLATE,TEMPLATE_V4,RC_COLUMN_TEMPLATE]);
  // H2: registration does not ship a generator. Each feature slice explicitly enables its own pair.
  // Read protocols are independent identities: R-butt/1 and RC-column/1 use read/2.
  const PROFILES=Object.freeze({
    'flat-ceiling/1':Object.freeze({enabled:true,readVersion:1,generator:'common',reuse:true,scope:'rectangle-common-policy',readTemplate:false,versionedPreview:false,beam:false,ready:'矩形第一片：先保存配方，再明選本次框架與材料語意。'}),
    'flat-ceiling/2':Object.freeze({enabled:true,readVersion:2,generator:'fixed-jig',reuse:true,scope:'rectangle-fixed-jig-no-retreat',readTemplate:true,versionedPreview:true,beam:false,ready:'政策 A 固定治具：先保存配方，再明選本次框架與材料語意；需退縫或貼邊移主支的排法仍拒絕。'}),
    'flat-ceiling/7':Object.freeze({enabled:true,readVersion:7,generator:'beam',reuse:false,scope:'single-through-beam',readTemplate:true,versionedPreview:true,beam:true,ready:'單一直樑：明選完成面框架與正式 RC 樑；保留原高度與起鋪，預覽逐層檢查。'}),
    'flat-ceiling/3':Object.freeze({enabled:false,readVersion:3,generator:'notch',reuse:false,scope:'rectangle-or-single-notch-l-centered-no-retreat',readTemplate:true,versionedPreview:true,beam:false,ready:'矩形／單凹室 L 形：明選來源與材料，保留主骨通長及固定治具。'}),
    'flat-ceiling-rbutt/1':Object.freeze({enabled:false,readVersion:2,generator:'rbutt',reuse:false,scope:'rectangle-rc-parallel-rbutt-no-retreat',readTemplate:true,versionedPreview:true,beam:false,ready:'矩形 R-butt：明選來源及承接門檻，預覽原生完整候選後再確認。'}),
    'flat-ceiling/4':Object.freeze({enabled:false,readVersion:4,generator:'openings',reuse:false,scope:'rectangle-ordinary-openings-no-obstacles',readTemplate:true,versionedPreview:true,beam:false,ready:'普通孔：明選孔的用途與分類來源，再預覽整組骨架。'}),
    'flat-ceiling-rc-column/1':Object.freeze({enabled:false,readVersion:2,generator:'column',reuse:false,scope:'rectangle-explicit-rc-column',readTemplate:true,versionedPreview:true,beam:false,ready:'獨立 RC 柱：明選已核對紀錄與目前正式柱，再預覽四周邊料。'}),
  });
  const DEFAULTS=Object.freeze({panelWidth:915,panelLength:1830,gap:2,timberWidth:27,timberDepth:33,maxSecondarySpacing:367});
  const SLOTS=Object.freeze(['boundary','frame','material-semantics','panel-version','support-threshold']);
  const CORNERS=Object.freeze(['min-min','max-min','min-max','max-max']);
  const MAX_RECIPES=32;
  const clone=v=>JSON.parse(JSON.stringify(v));
  const hash=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
  const ident=v=>typeof v==='string'&&/^[a-zA-Z0-9_-]{1,100}$/.test(v);
  const integer=(v,min=0,max=100000000)=>Number.isSafeInteger(v)&&v>=min&&v<=max;
  function fail(code,message){throw Object.assign(new Error(code+'：'+message),{code});}
  function exact(v,fields){return !!v&&typeof v==='object'&&!Array.isArray(v)&&Object.getOwnPropertySymbols(v).length===0&&Object.keys(v).length===fields.length&&fields.every(k=>{const d=Object.getOwnPropertyDescriptor(v,k);return d?.enumerable&&Object.hasOwn(d,'value');});}
  function availability(recipe){
    const t=recipe?.template,known=TEMPLATES.find(v=>t?.id===v.id&&t?.version===v.version);
    const enabled=known&&PROFILES[known.id+'/'+known.version]?.enabled===true;
    return {canGenerate:!!enabled&&t.policyFingerprint===known.policyFingerprint,
      reason:enabled&&t.policyFingerprint===known.policyFingerprint?'':'此不可變模板身分尚未啟用或政策指紋不符；配方原樣保留，只能查看。'};
  }
  function validateRecipe(r){
    if(!exact(r,['id','name','template','defaults','preference','sourceSlots','sourceHints'])||!ident(r.id)||typeof r.name!=='string'||!r.name.trim()||r.name.length>160)
      fail('FT_RECIPE_FIELDS','配方只能保存名稱、固定版本、字面預設、偏好與來源槽／提示。');
    if(!exact(r.template,['id','version','policyFingerprint'])||!ident(r.template.id)||!integer(r.template.version,1,4294967295)||!hash(r.template.policyFingerprint))
      fail('FT_RECIPE_VERSION','模板版本或指紋不合法。');
    const known=TEMPLATES.find(v=>r.template.id===v.id&&r.template.version===v.version);
    if(known&&r.template.policyFingerprint!==known.policyFingerprint)
      fail('FT_RECIPE_POLICY','已知版本的規則指紋不符，未載入專案。');
    if(!exact(r.defaults,Object.keys(DEFAULTS))||Object.entries(r.defaults).some(([k,v])=>!integer(v,k==='gap'?0:1)))
      fail('FT_RECIPE_DEFAULTS','預設必須是合法整數 mm；長邊使用 length 欄位語意，不依尺寸大小換軸。');
    if(!exact(r.preference,['corner','lengthAlong'])||!CORNERS.includes(r.preference.corner)||!['u','v'].includes(r.preference.lengthAlong))
      fail('FT_RECIPE_PREFERENCE','起鋪角與板長軸向必須明示。');
    if(!Array.isArray(r.sourceSlots)||r.sourceSlots.length!==SLOTS.length||new Set(r.sourceSlots).size!==SLOTS.length||!SLOTS.every(s=>r.sourceSlots.includes(s)))
      fail('FT_RECIPE_SLOTS','來源槽必須完整且不重複。');
    if(!Array.isArray(r.sourceHints)||r.sourceHints.length>1||r.sourceHints.some(h=>!exact(h,['slot','kind','id','fingerprint'])||h.slot!=='boundary'||h.kind!=='boundary'||!integer(h.id,0,4294967295)||!hash(h.fingerprint)))
      fail('FT_RECIPE_HINT','提示只能保存來源內容線索，不能宣稱原生身分或自動重指。');
    return r;
  }
  function validate(value){
    if(!exact(value,['schema','recipes'])||value.schema!==SCHEMA||!Array.isArray(value.recipes)||value.recipes.length>MAX_RECIPES)
      fail('FT_RECIPE_SCHEMA','配方集合版本或容量不支援。');
    const ids=new Set();for(const recipe of value.recipes){validateRecipe(recipe);if(ids.has(recipe.id))fail('FT_RECIPE_DUPLICATE','配方 id 重複。');ids.add(recipe.id);}
    return value;
  }
  function assertGeneratable(recipe){validateRecipe(recipe);if(!availability(recipe).canGenerate)fail('FT_GENERATOR_UNAVAILABLE','此模板版本不可生成，不會自動換成另一版。');return recipe;}
  const empty=()=>({schema:SCHEMA,recipes:[]});
  function upsert(value,recipe){const current=value||empty();validate(current);assertGeneratable(recipe);const previous=current.recipes.find(r=>r.id===recipe.id);if(previous)assertGeneratable(previous);const next=clone(current),index=next.recipes.findIndex(r=>r.id===recipe.id);if(index<0)next.recipes.push(clone(recipe));else next.recipes[index]=clone(recipe);return validate(next);}
  function remove(value,id){validate(value);if(!value.recipes.some(r=>r.id===id))fail('FT_RECIPE_MISSING','配方不存在。');return validate({...clone(value),recipes:value.recipes.filter(r=>r.id!==id).map(clone)});}
  // L511-2: an explicit {id, version} selects exactly that template. A bare number is the pre-/7 calling
  // convention and is resolved through this closed table of shipped templates, never by "the version number is
  // unique": another id reusing a number (flat-ceiling-rbutt/1) must not make flat-ceiling/1 unavailable.
  const LEGACY_VERSIONS=Object.freeze({1:TEMPLATE,2:POLICY_A_TEMPLATE,7:TEMPLATE_V7});
  function resolveTemplate(selector,table=TEMPLATES){
    if(selector&&typeof selector==='object')return table.find(t=>t.id===selector.id&&t.version===selector.version)||null;
    if(!Number.isSafeInteger(selector)||!Object.hasOwn(LEGACY_VERSIONS,selector))return null;
    const shipped=LEGACY_VERSIONS[selector];return table.includes(shipped)?shipped:null;
  }
  function create(id,name,defaults={...DEFAULTS},preference={corner:'min-min',lengthAlong:'v'},version=1){
    const template=resolveTemplate(version);if(!template||!availability({template}).canGenerate)fail('FT_GENERATOR_UNAVAILABLE','請明選可用的不可變模板版本。');return validateRecipe({id,name,template:{...template},defaults:clone(defaults),preference:clone(preference),sourceSlots:[...SLOTS],sourceHints:[]});}
  return Object.freeze({KIND,SCHEMA,CAPABILITY,POLICY_FINGERPRINT,TEMPLATE,POLICY_A_TEMPLATE,TEMPLATE_V7,TEMPLATE_V3,RBUTT_TEMPLATE,TEMPLATE_V4,RC_COLUMN_TEMPLATE,TEMPLATES,PROFILES,DEFAULTS,SLOTS,CORNERS,MAX_RECIPES,validate,validateRecipe,availability,assertGeneratable,empty,upsert,remove,create,resolveTemplate});
});
