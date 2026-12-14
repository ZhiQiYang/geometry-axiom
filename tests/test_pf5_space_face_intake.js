/* One direct intake case for D41a (decision package item 10, H4-9 redone).
 * The real renderer shows the original per-face entry once the capability is
 * declared; the product module then turns a server read and explicit choices
 * into one request and accepts only the native candidate whose target frame is
 * O_t=O_s-d*n (n=s*N) with U/V/N and all loops unchanged.
 */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),test=require('node:test');
const web=path.join(__dirname,'../geometry-web'),clone=value=>JSON.parse(JSON.stringify(value));
function fixture(){
  const frame={origin:[17,-23,2800],U:'+X',V:'+Y',N:'+Z'};
  const region={outline:[[0,0],[120,0],[120,100],[0,100]],holes:[[[20,20],[20,40],[40,40],[40,20]]]};
  const record={id:'model-opaque',name:'明選真頂面',source:{boundary_id:1},input:{mode:'plan'},result:{space:{schema:'native-verified-fixture'},summary:{generated_faces:[{placement_id:902,purpose:'boundary',label:'頂面'},{placement_id:903,purpose:'calculation-cap',label:'計算封口'}]}}};
  const read={ok:true,source:{schema:'saved-space-finish-copy-read/1',modelId:record.id,modelName:record.name,faceKey:{kind:'generated-face',placementId:902},
    purpose:'boundary',orientation:1,label:'頂面',frame,region,sourceSha256:'1'.repeat(64),inputSha256:'2'.repeat(64),resultSha256:'3'.repeat(64)},
    native:{capability:'saved-space-finish-copy/1',declared:true,revision:12,capacity:{}}};
  return {record,read,frame,region};
}
function excerpt(file,first,last){
  const code=fs.readFileSync(path.join(web,file),'utf8'),start=code.indexOf(first),end=code.indexOf(last,start);
  assert.ok(start>=0&&end>start,'PF5_INTAKE_REAL_PRODUCT_FUNCTION');return code.slice(start,end);
}
function nativePreview(source,target,origin){
  const frame={origin,U:'+X',V:'+Y',N:'+Z'};
  return {ok:true,preview:{token:9,valid:true,revision:12,schema:'saved-space-finish-copy-preview/1',capability:'saved-space-finish-copy/1',
    retreat:{distance:target.retreat,structureSide:target.structureSide,n:target.structureSide===1?'+Z':'-Z',direction:target.retreat?'-n':'coplanar'},
    sourceFrame:clone(source.frame),targetFrame:clone(frame),
    created:{boundary:{id:31,kind:target.kind,outline:{vertices:clone(source.region.outline),fixity:clone(target.fixity.outline)},
      holes:source.region.holes.map((hole,i)=>({vertices:clone(hole),fixity:clone(target.fixity.holes[i])}))},
      placement:{id:31,boundaryId:31,frame:clone(frame)},finishSurface:{id:4,boundaryId:31,name:target.name,frame:clone(frame),structureSide:target.structureSide,obstacles:[]}},
    provenance:{schema:'saved-space-finish-provenance/1',modelId:source.modelId,inputSha256:source.inputSha256,resultSha256:source.resultSha256,faceKey:clone(source.faceKey),
      sourceSha256:source.sourceSha256,sourceFrame:clone(source.frame),structureSide:target.structureSide,retreat:target.retreat,targetFrame:clone(frame),
      targets:[{type:'boundary',id:31,definitionSha256:'4'.repeat(64)},{type:'placement',id:31,definitionSha256:'5'.repeat(64)},{type:'finish-surface',id:4,definitionSha256:'6'.repeat(64)}]},violations:[]}};
}

test('PF5_INTAKE_D41A_ONE_VALUE_TAKE_EXACT_RETREATED_FRAME',()=>{
  const f=fixture(),nodes=new Map(),node=id=>{if(!nodes.has(id))nodes.set(id,{options:[],dataset:{},after(){},replaceChildren(){}});return nodes.get(id);};
  const product=require(path.join(web,'panel-fill-space-face.js'));
  const state={input:{mode:'plan'},createdId:f.record.id,readonly:false,editing:null,spaceFinishCopyDeclared:true};
  const context={state,$:node,metric:()=>'',esc:String,drawResult(){},wallRequirementMissing:()=>false,
    dialog:{querySelector:()=>({append(){}})},PanelFillSpaceFace:product,window:{PanelFillSpaceFace:product},
    result:{summary:{...f.record.result.summary,closed:true,face_count:2,bottom:0,top:2800},space:{}}};
  vm.runInNewContext(excerpt('space-workspace.js','  function renderResult(','  function drawResult(')+'\nrenderResult(result);',context);
  const html=node('smGeneratedFaces').innerHTML;
  assert.deepEqual([...html.matchAll(/data-sm-finish-face="(\d+)"/g)].map(m=>m[1]),['902'],'PF5_INTAKE_D41A_ENTRY_ON_BOUNDARY_FACE_ONLY');

  const source=product.checkedSource(f.read,f.record,902);
  assert.deepEqual(source.frame,f.frame,'PF5_INTAKE_EXACT_SOURCE_FRAME');
  assert.deepEqual(source.region,f.region,'PF5_INTAKE_ALL_LOOPS');
  const choices=product.emptyChoices(source);
  assert.equal(product.target(choices,source).target,null,'PF5_INTAKE_NOTHING_DEFAULTED');
  Object.assign(choices,{name:'頂面完成面',kind:'room_plan',side:'-1',retreat:'0'});
  choices.fixity={outline:['FIXED','FREE','FIXED','FIXED'],holes:[['FIXED','FIXED','FIXED','FIXED']]};
  const zero=product.target(choices,source).target;
  assert.equal(zero.retreat,0,'PF5_INTAKE_EXPLICIT_ZERO');
  assert.ok(product.checkedPreview(nativePreview(source,zero,[17,-23,2800]),source,zero).preview,'PF5_INTAKE_ZERO_COPLANAR');
  choices.retreat='30';
  const down=product.target(choices,source).target,request=product.request(f.record,source,down);
  assert.deepEqual(request,{schema:'saved-space-finish-copy-request/1',expectedRevision:12,record:f.record,faceKey:{kind:'generated-face',placementId:902},
    expected:{inputSha256:'2'.repeat(64),resultSha256:'3'.repeat(64),sourceSha256:'1'.repeat(64)},target:down},'PF5_INTAKE_REQUEST_HAS_NO_SOURCE_VALUES');
  // s=-1: n=-N=-Z, O_t=O_s-30*(-Z) moves the new face up by 30 mm.
  assert.ok(product.checkedPreview(nativePreview(source,down,[17,-23,2830]),source,down).preview,'PF5_INTAKE_NEGATIVE_SIDE_FRAME');
  assert.throws(()=>product.checkedPreview(nativePreview(source,down,[17,-23,2770]),source,down),/不符/,'PF5_INTAKE_WRONG_DIRECTION_REFUSED');
  assert.deepEqual(f.record.source,{boundary_id:1},'PF5_INTAKE_MODEL_NOT_REBOUND');
});
