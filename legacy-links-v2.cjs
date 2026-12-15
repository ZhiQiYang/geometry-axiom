'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {chromium}=require('playwright');
const fixture=require(path.resolve('tests/fixtures/evidence_pdf.cjs'));
const zip=require(path.resolve('geometry-web/vendor/fflate/umd/index.js'));
const [mode,port]=process.argv.slice(2), out=process.env.OUT, url='http://127.0.0.1:'+port+'/';
const archive=path.join(out,'legacy.gcanvas'), ids=[1,2,7,8,3];
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const record=(name,value)=>fs.writeFileSync(path.join(out,mode+'-'+name+'.json'),JSON.stringify(value,null,2));
async function ready(page){
  await page.waitForFunction(()=>connection.phase==='ready'&&!ReferenceWorkspace.busy&&!oc.busy&&!ReferenceWorkspace.getEvidenceState().blocked);
}
async function view(page,label){
  await ready(page);
  const report=await page.evaluate(async()=>{
    const R=ReferenceWorkspace,E=EvidenceLinks,g=SourceInspector.index(await apiRequest('source-inspect'));
    const state=R.getEvidenceState(),v=await EvidenceLinksApp.getController().readView();
    const rows=v.links.map(l=>{
      const t=l.target,n=g.nodes.get(SourceInspector.key(t.kind,t.id));
      return {id:t.id,status:l.status,canConfirm:l.canConfirm,identity:E.identityStatusFromGraph(t,g,state.projectScope),
        sameDefinition:n?.definitionFingerprint===t.definitionPin,sameValue:n?.valueFingerprint===t.valuePin,
        sameIncarnation:n?.incarnation===t.incarnation,reviewed:!!l.humanConfirmation,basis:l.identityBasis};
    });
    return {rows,source:g.data.sourceFingerprint,ledger:g.data.identityLedger?.active,
      bundle:R.readFeatureAttachment(E.KIND),timbers:(await apiRequest('references')).timbers.length};
  });
  record(label,report);
  console.log('REPORT',mode,label,JSON.stringify(report.rows));
  assert.equal(report.timbers,33);
  assert.equal(report.ledger,true);
  assert.deepEqual(report.rows.map(r=>r.id).sort((a,b)=>a-b),[1,2,3,7,8]);
  for(const r of report.rows){
    assert.equal(r.identity,'continuous');
    assert(r.reviewed && r.sameValue && r.sameIncarnation && r.basis==='ledger');
  }
  return report;
}
async function create(page){
  console.log('BEGIN scene import');
  await page.locator('#file').setInputFiles(path.join(out,'original.scene'));
  await page.waitForFunction(()=>!document.getElementById('file').value);
  await ready(page);
  const n=await page.evaluate(async()=>(await apiRequest('references')).timbers?.length);
  assert.equal(n,33);
  await page.evaluate(async()=>{await renderObjects();await enterFocus('face',1);fiShowTab('underlay');});
  console.log('BEGIN PDF');
  await page.evaluate(()=>ReferenceWorkspace.chooseFile(1));
  await page.locator('#referenceFile').setInputFiles({name:'same.pdf',mimeType:'application/pdf',buffer:fixture()});
  await page.waitForFunction(()=>document.getElementById('referenceDialog').open&&!document.getElementById('refApply').disabled);
  await page.locator('#refApply').click();
  await page.waitForFunction(()=>!ReferenceWorkspace.busy&&!document.getElementById('referenceDialog').open);
  await ready(page);
  assert.equal(await page.evaluate(()=>ReferenceWorkspace.active(1)?.page),1);
  await page.waitForSelector('#refRecordDetails',{state:'attached'});
  await page.evaluate(()=>document.getElementById('refRecordDetails').open=true);
  for(const id of ids){
    console.log('BEGIN bind and confirm',id);
    await page.evaluate(async id=>{
      const R=ReferenceWorkspace,p=R.active(1),c=EvidenceLinksApp.getController();
      const link=await c.add({document:EvidenceLinks.documentFromReference(p,R.context().sources.get(p.sourceId)),
        region:[30,40,70,50],target:{kind:'timber',id},
        observations:{drawing:{rawText:'Timber '+id,rawValue:null,unit:null,note:''},measurement:null}});
      await c.setReviewed(link.evidenceId,true);
    },id);
    await ready(page);
  }
  const initial=await view(page,'original');
  assert(initial.rows.every(r=>r.status==='confirmed-content'&&r.sameDefinition));
  const bytes=Buffer.from(await page.evaluate(async()=>Array.from(await ReferenceWorkspace.exportBytes())));
  fs.writeFileSync(archive,bytes);
}
(async()=>{
  const runtime=await (await fetch(url+'runtime')).json();
  assert.equal(runtime.fresh,true);
  assert.equal(runtime.root,process.cwd());
  const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
  let page;
  const errors=[];
  try{
    const ctx=await browser.newContext({viewport:{width:1400,height:900}});
    page=await ctx.newPage();
    page.on('dialog',d=>d.type()==='prompt'?d.accept('Legacy test'):d.accept());
    page.on('pageerror',e=>{errors.push(e.message);console.log('PAGE_ERROR',e.message);});
    await page.goto(url);
    await ready(page);
    if(mode==='create')await create(page);
    const bytes=fs.readFileSync(archive), digest=hash(bytes);
    console.log('PACKAGE',mode,digest,bytes.length);
    const entries=zip.unzipSync(bytes),manifest=JSON.parse(Buffer.from(entries['manifest.json']).toString());
    const saved=manifest.featureAttachments.records.find(r=>r.kind==='evidence-links').value;
    assert.equal(saved.links.length,5);
    assert.equal(manifest.sources.length,1);
    assert(Buffer.from(entries[manifest.sources[0].path]).equals(fixture()));
    if(mode!=='create'){
      await page.evaluate(async data=>{await ReferenceWorkspace.importBytes(new Uint8Array(data),'legacy.gcanvas');},Array.from(bytes));
      const before=await view(page,'reopen');
      assert.deepEqual(before.bundle,saved);
      const original=JSON.parse(fs.readFileSync(path.join(out,'create-original.json')));
      assert.equal(before.source,original.source);
      for(const row of before.rows){
        const changed=mode==='fixed'&&row.id!==3;
        assert.equal(row.canConfirm,true);
        assert.equal(row.sameDefinition,!changed);
        assert.equal(row.status,changed?'target-changed':'confirmed-content');
      }
      if(mode==='fixed'){
        const link=saved.links.find(l=>l.target.id===1);
        await page.evaluate(async id=>{await EvidenceLinksApp.getController().setReviewed(id,true);},link.evidenceId);
        const after=await view(page,'reconfirmed');
        assert.equal(after.rows.find(r=>r.id===1).status,'confirmed-content');
        assert.equal(after.rows.find(r=>r.id===1).sameDefinition,true);
        assert.equal(after.source,before.source);
        for(const l of after.bundle.links)if(l.target.id!==1)assert.deepEqual(l,saved.links.find(old=>old.evidenceId===l.evidenceId));
        assert.equal(hash(fs.readFileSync(archive)),digest);
      }
    }
    record('check',{mode,digest,errors});
    assert.deepEqual(errors,[]);
    console.log('PASS',mode);
  }catch(e){
    console.error('Error: '+e.message);
    if(page)await page.screenshot({path:path.join(out,mode+'-error.png')}).catch(()=>{});
    throw e;
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
