'use strict';
/* R22 was fixed by #441 before B188. Execute the current shipping room closure,
 * ReferenceWorkspace receipt adapter and project history unchanged. Only DOM,
 * source-provider and native responses are fixture boundaries. These are not
 * Chromium, OCR, PDF recognition or native geometry acceptance results. */
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const P=require('../geometry-web/project-store.js');
const R=require('../geometry-web/room-outline.js'),PolyDraft=require('../geometry-web/polydraft.js');
const code=fs.readFileSync(require.resolve('../geometry-web/room-outline-workspace.js'),'utf8');
const rectangle=[[0,0],[800,0],[800,700],[0,700]];
const loops=pts=>[{verts:structuredClone(pts),fixity:pts.map(()=>1)}];
const cases=[
  {name:'PDF_CROP',method:'pdf-vector',points:[[100,100],[700,100],[700,500],[400,500],[400,600],[100,600]]},
  {name:'PDF_MANUAL_NOTCH',method:'pdf-vector',points:[[100,100],[700,100],[700,600],[500,600],[500,400],[300,400],[300,600],[100,600]]},
  {name:'PNG_SEPARATOR',method:'image-lines',points:[[100,100],[500,100],[500,600],[100,600]],type:'image/png'},
];
async function room(spec){
  const f=await fixture();
  f.env.oc.edit={bid:1};f.env.oc.bmap[1]=loops(rectangle);
  if(spec.type)f.source.meta.type=spec.type;
  f.w.calibrated(1,[[0,0],[10,0]],100);
  Object.assign(f.env,{RoomOutline:R,ReferenceWorkspace:f.w,PolyDraft,feSyncDraftMirror(){},feLenShow(){}});
  vm.runInNewContext(code,f.env,{filename:'room-outline-workspace.js:shipping'});
  f.room=f.env.window.RoomOutlineWorkspace;
  return f;
}
function stamp(f,spec){
  const page=f.w.active(1);
  return {bid:1,contextToken:f.w.getProjectState().contextToken,incarnation:f.w.history.frame.ids.get(1),
    pageId:page.id,basis:P.reviewBasis(page),baseGeometry:P.outlineFingerprint(f.env.oc.bmap[1]),
    method:spec.method,warnings:[],committing:true};
}
function pane(f,state,marker){
  assert.equal(f.w.reconstructionState(1),state,marker+'_RECEIPT');
  const html=f.room.paneHTML(1);
  assert.ok(html.includes('data-reconstruction-state="'+state+'"'),marker+'_VISIBLE_BADGE');
  const status=html.match(/<p id="refRoomStatus" role="status">([^<]*)<\/p>/)?.[1];
  const expected={confirmed:'已確認來源輪廓。',unreviewed:'尚未核對來源輪廓。',recheck:'來源或輪廓已變更，請重新核對。'}[state];
  assert.ok(status?.startsWith(expected),marker+'_VISIBLE_HINT: '+status);
}
for(const spec of cases)test('B188_R22_'+spec.name+': receipt and inspector follow the same undo/redo transaction',async()=>{
  const f=await room(spec),s=stamp(f,spec),n=f.w.history.undo.length;
  pane(f,'unreviewed','B188_R22_'+spec.name+'_BEFORE');
  // Model the completed native response boundary; geometry itself is not tested here.
  const command='line boundary 1 outline '+spec.points.map(p=>p.join(',')).join(' ');
  f.w.observe(command,{ok:true});f.env.oc.bmap[1]=loops(spec.points);
  f.room.afterCommit(s,true);
  assert.equal(f.w.history.undo.length,n+1,'B188_R22_ONE_ATOMIC_HISTORY_ENTRY');
  pane(f,'confirmed','B188_R22_'+spec.name+'_COMMIT');
  const receipt=structuredClone([...f.w.context().reconstructionReviews.values()][0]);
  assert.equal(receipt.geometry,P.outlineFingerprint(loops(spec.points)),'B188_R22_RECEIPT_EXACT_GEOMETRY');
  assert.equal(receipt.method,spec.method,'B188_R22_RECEIPT_METHOD');
  f.w.observe('line undo',{ok:true});f.env.oc.bmap[1]=loops(rectangle);
  assert.equal(f.w.context().reconstructionReviews.size,0,'B188_R22_UNDO_REMOVES_RECEIPT');
  pane(f,'unreviewed','B188_R22_'+spec.name+'_UNDO');
  f.w.observe('line redo',{ok:true});f.env.oc.bmap[1]=loops(spec.points);
  pane(f,'confirmed','B188_R22_'+spec.name+'_REDO');
  assert.deepEqual([...f.w.context().reconstructionReviews.values()][0],receipt,'B188_R22_REDO_EXACT_RECEIPT');
  // A formal geometry change after redo must not inherit the former success text.
  f.env.oc.bmap[1][0].verts[0][0]+=1;
  pane(f,'recheck','B188_R22_'+spec.name+'_GEOMETRY_CHANGED');
});
