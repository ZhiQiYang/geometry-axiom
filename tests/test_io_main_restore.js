'use strict';
// B570-02：#549 的 IO 片 09–15 沒有條文出處，決策包第 13 題拍板「改回原樣」。
// 這裡鎖住 main 16f64b652 的可見文字與入口行為，直到使用者核可對應條文為止。
// 條文推得出而保留的部分（09 的拒絕本體，R4 公理層.md:2139–2140）也在此驗證文字形狀。
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const ROOT=path.resolve(__dirname,'..'),WEB=path.join(ROOT,'geometry-web');
const source=file=>fs.readFileSync(path.join(WEB,file),'utf8');
function between(text,begin,end){const a=text.indexOf(begin),b=text.indexOf(end,a+begin.length);assert.ok(a>=0&&b>a,'IO_MAIN_ANCHOR '+begin);return text.slice(a,b);}

function downloadEnv(stage){
 const messages=[],fault=Error('controlled '+stage+' failure');let urls=0,clicks=0,download='';
 const env={Blob,
  URL:{createObjectURL(){urls++;return 'blob:io-main';},revokeObjectURL(){}},
  document:{createElement(){if(stage==='element')throw fault;return {set download(v){download=v;},get download(){return download;},click(){clicks++;},remove(){}};}},
  setTimeout:()=>0,setStatus:s=>messages.push(s),toast:s=>messages.push(s),message:s=>messages.push(s),report:s=>messages.push(s)};
 return {env,messages,fault,get urls(){return urls;},get clicks(){return clicks;},get download(){return download;}};
}
function sceneExporter(d,reply){const button={};Object.assign(d.env,{$:()=>button,api:async()=>reply});
 vm.runInNewContext(between(source('app.js'),'$("btnExport").onclick = async () => {','window.addEventListener("keydown", async e => {'),d.env);return button.onclick;}

// 片 11（F3）：app.js 場景匯出。
test('IO_MAIN_SCENE_EXPORT_SUCCESS_TEXT',async()=>{
 const d=downloadEnv('none');await sceneExporter(d,{ok:true,text:'placement 1\n'})();
 assert.equal(d.clicks,1);assert.equal(d.download,'canvas_export.scene');
 assert.deepEqual(d.messages,['✓ 已匯出 canvas_export.scene'],'IO_MAIN_SCENE_EXPORT_SUCCESS_TEXT');
});
test('IO_MAIN_SCENE_EXPORT_REFUSAL_TEXT',async()=>{
 const d=downloadEnv('none');await sceneExporter(d,{ok:false,error:'場景文字寫出失敗'})();
 assert.equal(d.urls,0);assert.equal(d.clicks,0);
 assert.deepEqual(d.messages,['✗ 場景文字寫出失敗'],'IO_MAIN_SCENE_EXPORT_REFUSAL_TEXT');
});

// 片 11（F1）：保存失敗時，reference-workspace 不另寫「專案未保存」狀態列。
test('IO_MAIN_PROJECT_SAVE_FAILURE_STATUS',async()=>{
 const f=await fixture(),fault=Error('controlled create failure');
 f.env.window.showSaveFilePicker=async()=>({createWritable:async()=>{throw fault;}});
 const before=f.statuses.length;
 await assert.rejects(f.w.save(),error=>error===fault);
 assert.equal(f.w.getProjectState().saved,false);
 assert.deepEqual(f.statuses.slice(before).filter(s=>/專案未保存/.test(s)),[],'IO_MAIN_PROJECT_SAVE_FAILURE_STATUS');
});

// 片 11（F4）：其他下載匯出建立下載失敗時的可見結果。
const exportsUnderTest=[
 {name:'TIMBER_CSV',file:'app.js',begin:'async function feExportTimberSchedule() {',end:'const faceProjectionDrafts',call:'feExportTimberSchedule()',
  setup(env){const view={ids:[1],includeDerived:true,unit:'mm',order:'id'},context={},snapshot={sourceFingerprint:'pin',surface:1};
   Object.assign(env,{oc:{edit:{}},fe:{scheduleView:view,timberReferenceData:{},guidesLoadSeq:1},feTimberScheduleSnapshot:()=>snapshot,
    ReferenceWorkspace:{context:()=>context,getProjectState:()=>({revision:1})},apiRequest:async()=>({ok:true,sourceFingerprint:'pin'}),TimberSchedule:{csv:()=> 'id,length\n1,100\n'}});},
  main:'message'},
 {name:'PARAMETER',file:'parameters.js',begin:'  function exportPackage(selected) {',end:'  function relations(',call:'exportPackage([])',extras:{cards:()=>[]},main:'message'},
 {name:'ENGINEERING',file:'engineering-workspace.js',begin:'  async function exportPackage() {',end:'  return {configure,open,close',call:'exportPackage()',
  extras:{state:{snapshot:{materials:[],methods:[]}},packageRecords:x=>x,validatePackage:()=>{}},main:'message'},
 {name:'NOTES',file:'document-cases.js',begin:'    function exportNotes() {',end:'    function showCase(',call:'exportNotes()',
  extras:{bundle:{},currentNotes:()=>({}),serializeNotes:()=>'{"notes":[]}',downloads:new Set(),root:{append(){}}},main:'rejects'},
 {name:'SPACE_MODEL',file:'space-workspace.js',begin:'  function exportModel(){',line:true,call:'exportModel()',
  extras:{state:{result:{space:{schema:'model/3'}}},$:id=>({value:id==='smExportKind'?'space':'room'})},main:'rejects'},
];
for(const spec of exportsUnderTest)test('IO_MAIN_'+spec.name+'_ELEMENT_FAILURE',async()=>{
 const d=downloadEnv('element'),text=source(spec.file),begin=text.indexOf(spec.begin);assert.ok(begin>=0,'IO_MAIN_EXPORT_ANCHOR');
 const fragment=spec.line?text.slice(begin,text.indexOf('\n',begin)):between(text,spec.begin,spec.end);
 Object.assign(d.env,spec.extras||{});d.env.el=()=>d.env.document.createElement('a');spec.setup?.(d.env);
 vm.runInNewContext(fragment+'\nglobalThis.invoke=()=>'+spec.call+';',d.env);
 if(spec.main==='rejects'){await assert.rejects(async()=>d.env.invoke(),error=>error===d.fault,'IO_MAIN_'+spec.name+'_UNCAUGHT');assert.deepEqual(d.messages,[]);}
 else {await d.env.invoke();assert.deepEqual(d.messages,[d.fault.message],'IO_MAIN_'+spec.name+'_PLAIN_MESSAGE');}
});

// 片 14（F6）：回報視窗送出失敗的文字。
test('IO_MAIN_FEEDBACK_SEND_FAILURE_TEXT',async()=>{
 const text=source('feedback.js'),button={disabled:false},note={value:'回報內容'},msg={textContent:''};
 const env={busy:false,root:{querySelector:()=>button},note,msg,kind:'bug',
  collect:async()=>({kind:'bug',note:note.value,events:[]}),post:async()=>{throw Error('controlled server failure');},
  closePanel(){},notify(){},flushQueue(){},
  localStorage:{getItem:()=>'[]',setItem:()=>{throw Error('controlled storage quota');}}};
 const queue=between(text,'  const PENDING = "geometry-feedback-pending";','  async function flushQueue()');
 const send=between(text,'  async function send() {','  async function quickMark()');
 vm.runInNewContext(queue+send+'\nglobalThis.invoke=send;',env);await env.invoke();
 assert.equal(msg.textContent,'寫入失敗(已暫存在瀏覽器,伺服器恢復後自動補送):controlled server failure','IO_MAIN_FEEDBACK_SEND_FAILURE_TEXT');
});

// 片 10（B）：桌面視窗「匯出場景檔」的狀態列文字（GDI 只在 Windows 建置，這裡讀原始碼）。
test('IO_MAIN_GDI_EXPORT_STATUS_TEXT',()=>{
 const text=fs.readFileSync(path.join(ROOT,'current_geometry.c'),'utf8');
 const block=between(text,'if (LOWORD(wparam) == IDM_EXPORT_SCENE)','case WM_MOUSEMOVE:');
 assert.ok(block.includes('gdi_set_status(app, "✓ 已匯出 .scene");'),'IO_MAIN_GDI_SUCCESS_TEXT');
 assert.ok(block.includes('gdi_set_status(app, "✗ 無法寫入檔案");'),'IO_MAIN_GDI_OPEN_FAILURE_TEXT');
 assert.ok(!block.includes('原檔未變更'),'IO_MAIN_GDI_NO_UNCLAUSED_TEXT');
});

// 片 09：拒絕本體保留（R4 公理層.md:2139–2140），文字回到 main 的形狀，不帶 code。
test('IO_MAIN_DUMP_REFUSAL_TEXT',()=>{
 const block=between(fs.readFileSync(path.join(WEB,'web_bridge.c'),'utf8'),'static void emit_dump_text(bool deidentified)','\n}\n');
 assert.ok(block.includes('fputs("{\\"ok\\":false,\\"error\\":\\"暫存檔失敗\\"}\\n", stdout);'),'IO_MAIN_DUMP_TMPFILE_TEXT');
 assert.ok(block.includes('fputs("{\\"ok\\":false,\\"error\\":\\"場景文字寫出失敗\\"}\\n", stdout);'),'IO_R4_DUMP_WRITE_REFUSAL_TEXT');
 assert.ok(!block.includes('\\"code\\"'),'IO_MAIN_DUMP_NO_CODE_FIELD');
});
