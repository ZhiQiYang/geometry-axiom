'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const F=require('./fixtures/r05_cutting_plan2_cases.cjs');
const {clone,capability,document,member,P}=F;
const declaration=()=>capability('geometry-web/timber-takeoff.js',['createReservation','prepare','validate']);
const zip=require('../geometry-web/vendor/fflate/umd/index.js');

test('R05 D<T1> cancelled owner-held reservations never reissue an exposed itemKey',()=>{
 const D=declaration(),before=D.empty('r05-test-project','main'),original=JSON.stringify(before);
 const owner=D.createReservation(before),proposal=document();proposal.items[0].itemKey=null;
 const cancelled=D.prepare(before,proposal,{reservation:owner});
 assert.equal(cancelled.items[0].itemKey,1);assert.equal(owner.highwater().nextItemKey,2);
 assert.equal(JSON.stringify(before),original,'preparing a candidate does not commit declarations');
 const next=D.prepare(before,proposal,{reservation:owner});
 assert.equal(next.items[0].itemKey,2,'discarding the first candidate does not return its issued key');
 assert.equal(next.nextItemKey,3);assert.equal(owner.highwater().nextItemKey,3);
 const persisted=D.preserveHighwater(before,owner.highwater());
 assert.deepEqual(persisted.items,[]);assert.equal(persisted.nextItemKey,3,'owner can preserve the reservation high-water without a candidate');
});

test('R05 D<T1> cancelled final uint32 reservation remains exhausted and cannot cross owners',()=>{
 const D=declaration(),before={...D.empty('r05-test-project','main'),nextItemKey:4294967295};
 const owner=D.createReservation(before),proposal=document();proposal.items[0].itemKey=null;
 const cancelled=D.prepare(before,proposal,{reservation:owner});
 assert.equal(cancelled.items[0].itemKey,4294967295);assert.equal(owner.highwater().nextItemKey,0);
 assert.throws(()=>D.prepare(before,proposal,{reservation:owner}),error=>error.code==='TAKEOFF_KEY_EXHAUSTED');
 const other=D.createReservation(D.empty('other-project','main'));
 assert.throws(()=>D.prepare(before,proposal,{reservation:other}),error=>error.code==='TAKEOFF_OWNER');
});

function legacyBrowser(){
 const context=vm.createContext({TextEncoder,TextDecoder,Uint8Array,crypto:require('node:crypto').webcrypto,
  GeometrySourcePlane:require('../geometry-web/source-plane.js'),EvidenceLinks:require('../geometry-web/evidence-links.js'),
  GeometryRuleCaseData:require('../geometry-web/rule-case-data.js'),GeometryRoomCandidateDraft:require('../geometry-web/room-candidate-draft.js'),
  CuttingSettings:require('../geometry-web/cutting-settings.js'),GeometryFramingRecipes:require('../geometry-web/framing-recipes.js'),
  GeometryScenarioCatalog:require('../geometry-web/scenario-catalog.js')});
 for(const file of ['feature-attachments.js','project-store.js'])
  vm.runInContext(fs.readFileSync(path.join(__dirname,'..','geometry-web',file),'utf8'),context,{filename:file});
 return context;
}

test('R05 I32/I62 legacy browser without takeoff script retains old capability and refuses /21 data',()=>{
 const browser=legacyBrowser(),project=browser.GeometryProject,features=browser.GeometryFeatureAttachments;
 const capabilities=project.readerCapabilities([],{cutting:true,takeoff:true});
 assert.ok(capabilities.includes('cutting-plan/1'));
 assert.equal(capabilities.includes('timber-takeoff-sets/1'),false,'unloaded takeoff owner is not advertised');
 assert.equal(project.supportedFormats.includes('geometry-canvas/21'),false,'unloaded owner cannot read /21');
 assert.throws(()=>features.record('timber-takeoff-sets',document()));
 assert.throws(()=>project.validate({format:'geometry-canvas/21'}));
 const history=new project.ContextHistory(()=>({id:'old-project',sources:new Map(),groups:new Map(),models:[],featureAttachments:[]}));
 history.push(history.snapshot(),'local','old edit');assert.equal(history.step('undo'),true);
 assert.deepEqual([...history.frame.context.featureAttachments],[],'legacy undo never dereferences an absent Takeoff module');
});

test('R05 I62 definition import reads a validated /21 source without carrying takeoff declarations',async()=>{
 declaration();const value=document([[member(0)]]);
 const manifest={format:P.FORMAT,projectId:'r05-test-project',name:'R05 import source',sources:[],faces:[],
  featureAttachments:{schema:P.Features.SCHEMA,records:[P.Features.record('timber-takeoff-sets',value)]}};
 const bytes=await P.pack('',manifest,new Map(),zip),opened=await P.unpack(bytes,zip);
 assert.deepEqual(opened.manifest.featureAttachments.records[0].value,value,'full-project open preserves declarations');
 const imported=await P.readForImport(bytes,zip);
 assert.equal(imported.scene,opened.scene);
 assert.equal(imported.manifest.featureAttachments?.records.some(record=>record.kind==='timber-takeoff-sets')||false,false);
 assert.equal(imported.manifest.requiredCapabilities?.includes('timber-takeoff-sets/1')||false,false);
 assert.deepEqual(opened.manifest.featureAttachments.records[0].value,value,'import filtering cannot mutate the opened source');
});
