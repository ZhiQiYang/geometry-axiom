'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {chromium}=require(process.env.V1_PLAYWRIGHT_MODULE);
const helpers=require('./common.cjs');
const {click,action,openScene,enterFace,selectSources,leaveFace,saveProject}=helpers;
const report={width:Number(process.env.WIDTH),product:process.env.PRODUCT,mode:process.env.ROLE,steps:[],trusted:[],errors:[],requests:[]};
const dir=process.env.V1_OUT; fs.mkdirSync(dir,{recursive:true});
const sha=s=>crypto.createHash('sha256').update(s).digest('hex');
async function main() {
  const b=await chromium.launch({executablePath:process.env.V1_CHROMIUM,headless:true,args:['--no-sandbox','--disable-gpu']});
  const p=await b.newPage({viewport:{width:report.width,height:report.width===390?844:900},acceptDownloads:true});
  const capture=async name=>{const dest=path.join(dir,name+'.png');await p.screenshot({path:dest});return dest;};
  try{
    await p.exposeBinding('__logTrusted',(_,ev)=>report.trusted.push(ev));
    await p.addInitScript(()=>{
      // Exercise the supported Chromium download/chooser path consistently in CI.
      for(const key of ['showSaveFilePicker','showOpenFilePicker'])Object.defineProperty(window,key,{configurable:true,value:undefined});
      document.addEventListener('click',ev=>{let el=ev.target.closest('button,input,select,.object-row');if(el&&ev.isTrusted)window.__logTrusted({id:el.id,tag:el.tagName,ds:{...el.dataset},title:el.innerText?.slice(0,84)});},true);
    });
    p.on('pageerror',e=>report.errors.push(String(e)));
    p.on('dialog',d=>d.accept());
    await p.goto(process.env.V1_URL);
    await p.waitForFunction(()=>typeof connection!=='undefined'&&connection.phase==='ready',null,{timeout:30000});
    const runtime=await (await p.request.get(process.env.V1_URL+'runtime')).json();
    assert.ok(runtime.fresh&&runtime.root===process.env.V1_ROOT,'H1_RUNTIME_FRESH');
    Object.assign(report,{runtime,chromium:b.version()});
    if(report.mode==='rejection'){
      report.rejection=await require('./named-rejection.cjs')({page:p,helpers,directory:dir,width:report.width,capture});
    }else{
      const fixture=path.join(__dirname,'three-authored.scene');
      report.initial={fixture:'three-authored.scene',sha256:sha(fs.readFileSync(fixture))};
      await openScene(p,fixture);
      let projectId=null;
      for(const id of [101,102,103]){
        await enterFace(p,id);await selectSources(p,id);
        const preview=p.waitForResponse(r=>new URL(r.url()).pathname==='/framing-template/preview'&&r.request().method()==='POST');
        await click(p,action('preview'));const detail=await preview,reply=await detail.json();report.requests.push(reply);
        assert.ok(reply.ok&&reply.preview?.valid,'H1_TRIPLET_PREVIEW '+id+' '+JSON.stringify(reply).slice(0,550));
        assert.equal(reply.preview.members.length,53,'H1_TRIPLET_MEMBERS');
        assert.equal(reply.preview.supportComplete,true,'H1_TRIPLET_SUPPORT');
        assert.equal(reply.preview.existing.fillId,id+700);
        assert.equal(reply.preview.existing.hostId,id+800);
        assert.equal(reply.preview.existing.gridId,id+900);
        await p.locator('[data-ft-status="confirmable"]').waitFor();
        await click(p,action('confirm'));
        await p.locator('[data-ft-status="committed"]').waitFor({timeout:15000});
        await p.locator('[data-ft-status]').scrollIntoViewIfNeeded();
        await capture('confirmed-'+id);
        const status=await p.locator('[data-ft-status]').innerText();
        await leaveFace(p);
        const saved=await saveProject(p,path.join(dir,'after-'+id+'.gcanvas'));
        const lines=saved.scene.split(/\r?\n/);
        const count=key=>lines.filter(line=>line.startsWith(key+' ')).length;
        assert.deepEqual([count('timber'),count('guide'),count('grid')],[53*(id-100),8*(id-100),3]);
        const places=lines.filter(line=>line.startsWith('place ')).map(l=>l.split(' '));
        for(let f=101;f<=id;f++)assert.equal(places.filter(w=>w[2]==='on'&&Number(w[3])===f+800).length,53,'H1_ALL_MEMBERS_ON_HOST');
        const chain=lines.filter(l=>/^(?:finish-surface|panel-fill|derived-placement|grid) /.test(l)).join('\n');
        const initial=fs.readFileSync(fixture,'utf8').split(/\r?\n/).filter(l=>/^(?:finish-surface|panel-fill|derived-placement|grid) /.test(l)).join('\n');
        assert.equal(chain,initial,'H1_ORIGINAL_CHAIN_UNCHANGED');
        assert.ok(saved.manifest.projectId);projectId??=saved.manifest.projectId;assert.equal(saved.manifest.projectId,projectId,'H1_SAME_PROJECT');
        report.steps.push({face:id,selected:reply.preview.existing,guides:count('guide'),timbers:count('timber'),projectId,status,sha256:sha(saved.scene)});
      }
      assert.equal(report.trusted.filter(e=>e.ds.ftAction==='confirm').length,3);
    }
    assert.deepEqual(report.errors,[]);
    report.ok=true;
  }catch(e){
    report.error=String(e.stack||e);
    await capture('failure').catch(()=>{});
    const state=await p.locator('body').innerText().catch(()=>null);
    fs.writeFileSync(path.join(dir,'failure-ui.txt'),state||'');
    throw e;
  }finally{
    fs.writeFileSync(path.join(dir,'result.json'),JSON.stringify(report,null,2));
    await b.close();
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
