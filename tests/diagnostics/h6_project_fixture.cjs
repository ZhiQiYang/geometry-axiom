'use strict';
// Generate a portable input with the real S2 producer and real ZIP writer.
// This is test input generation, not an acceptance receipt or cost record.
const fs=require('node:fs'),path=require('node:path');
const P=require('../../geometry-web/project-store.js'),zip=require('../../geometry-web/vendor/fflate/umd/index.js');
const {fixture,nativeReply}=require('../fixtures/h6_native_project.cjs'),old=require('../h6_legacy_reader.cjs').reader;
(async()=>{
  const out=path.resolve(process.argv[2]||'');if(!process.argv[2]||fs.existsSync(out))throw Error('H6_NEW_FIXTURE_DIRECTORY_REQUIRED');
  fs.mkdirSync(out,{recursive:true});const d=fixture();
  const manifest=record=>({projectId:d.projectId,name:'H6 載體保存',sources:[],faces:[],models:[record]});
  // Keep the exact scene-byte assertion: prepare display positions through the
  // real native verifier, so normal renderObjects need not auto-place cards.
  const positioned=d.scene+[0,1,2,3].map((id,i)=>'canvas-pos placement '+id+' '+(i*300)+' 0\n').join('');
  const prepared=await P.unpack(await P.pack(positioned,manifest(d.record),new Map(),zip),zip);
  const verified=nativeReply('/scenarios/verify-native',{manifest:prepared.manifest,scene:prepared.scene});
  if(verified.ok!==true||typeof verified.final_scene!=='string')throw Error('H6_POSITIONED_NATIVE_FIXTURE_REQUIRED');
  d.scene=verified.final_scene;
  const bad=structuredClone(d.record);bad.carrierHistory[0].comparison[0].status='continuous';
  for(const [name,record,writer] of [['valid',d.record,P],['forged',bad,P],['legacy',d.legacy,old]]){
    const bytes=await writer.pack(d.scene,manifest(record),new Map(),zip);
    fs.writeFileSync(path.join(out,name+'.gcanvas'),bytes);
  }
  fs.writeFileSync(path.join(out,'native-input.json'),JSON.stringify(d)+'\n');
  console.log(JSON.stringify({output:out,files:['valid.gcanvas','forged.gcanvas','legacy.gcanvas','native-input.json']}));
})().catch(e=>{console.error(e);process.exitCode=1;});
