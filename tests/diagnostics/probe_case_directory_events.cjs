'use strict';
// Read-only browser probe for the directory chooser blocked in the auxiliary
// audit. This does not replace the 72 real-App assertions or their ten-run gate.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {chromium}=require('playwright');
const OUT=path.resolve(process.env.GEOMETRY_CASE_PROBE_OUT||fs.mkdtempSync(path.join(os.tmpdir(),'geometry-case-directory-')));
fs.mkdirSync(OUT,{recursive:true});
const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAk0lEQVR4AeyXUQ6AIAxDFy4GRxs3g5Op/SBhI9EfJ350SaMG0zbva6Rj8yTZPP8q0FoTVQ0VMmbohgAOofmHN9977+L9TQGElVJEgyjAW9wsBdx5+CcLkAAJkAAJkAAJkAAJkMBCAKtzrVUi5FdybLymANbmnLNc18UQwRsZCB5aCkTdCYbvbYHR6sunIRAR/OR5AgAA//8UdGFnAAAABklEQVQDAHuVY9A5h9xYAAAAAElFTkSuQmCC','base64');
const manifest=[{schema_version:'1.0',id:'D001',title:'自撰 DOM 案例',source_url:'https://example.invalid/no-fetch',license:'Self-authored',
  assets:[{id:'D001_A01',kind:'plan',path:'cases/D001/plan.png',caption:'像素測試',pixels:[32,32]}]}];
const report={browser:null,attempts:[]};
const pairs=[
  {name:'shared-1400-390',widths:[1400,390],shared:true},
  {name:'unique-1400-390',widths:[1400,390],shared:false},
  {name:'shared-390-1400',widths:[390,1400],shared:true},
  {name:'shared-390-390',widths:[390,390],shared:true},
  {name:'outer1400-390-390',widths:[390,390],shared:true,outerWidth:1400}
];
(async()=>{
  for(const pair of pairs){
    const browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||'/usr/bin/chromium',headless:true,args:['--no-sandbox','--no-proxy-server']});
    report.browser=browser.version();
    try{
      for(const [index,width] of pair.widths.entries()){
        const bundle=path.join(OUT,pair.name,pair.shared?'authored-case-bundle':index+'-authored-case-bundle');
        fs.mkdirSync(path.join(bundle,'cases','D001'),{recursive:true});
        fs.writeFileSync(path.join(bundle,'cases','D001','plan.png'),png);
        fs.writeFileSync(path.join(bundle,'case_index.json'),JSON.stringify(manifest));
        const context=await browser.newContext({viewport:{width,height:width===390?844:900},acceptDownloads:true});
        const page=await context.newPage(),receipt={pair:pair.name,index,width,bundle,events:[],warnings:[]};
        try{
          const session=await context.newCDPSession(page),window=await session.send('Browser.getWindowForTarget');
          receipt.windowBefore=window;
          const metrics=()=>page.evaluate(()=>({innerWidth,innerHeight,outerWidth,outerHeight,visualViewport:window.visualViewport?{
            width:visualViewport.width,height:visualViewport.height,scale:visualViewport.scale,offsetLeft:visualViewport.offsetLeft,offsetTop:visualViewport.offsetTop}:null}));
          receipt.viewportBefore=await metrics();
          if(pair.outerWidth)await session.send('Browser.setWindowBounds',{windowId:window.windowId,bounds:{width:pair.outerWidth,height:900}});
          receipt.windowAfter=await session.send('Browser.getWindowForTarget');await session.detach();
          receipt.viewport=await metrics();
          if(receipt.viewport.innerWidth!==width||receipt.viewport.innerHeight!==(width===390?844:900)||
             JSON.stringify(receipt.viewportBefore.visualViewport)!==JSON.stringify(receipt.viewport.visualViewport))
            throw Error('PROBE_CHANGED_CSS_OR_VISUAL_VIEWPORT '+JSON.stringify(receipt));
          await page.setContent('<dialog><button type="button">開啟案例資料夾</button><input type="file" multiple webkitdirectory hidden></dialog>');
          await page.evaluate(()=>{
            const dialog=document.querySelector('dialog'),input=document.querySelector('input');
            document.querySelector('button').onclick=()=>input.click();
            input.addEventListener('change',()=>{input.value='';});
            dialog.addEventListener('cancel',event=>{event.preventDefault();dialog.close();});
            for(const type of ['input','change','cancel','close'])document.addEventListener(type,event=>{
              if(event.target===input||event.target===dialog)console.log('PROBE_EVENT '+JSON.stringify({type,target:event.target===input?'input':'dialog',
                trusted:event.isTrusted,connected:input.isConnected,dialogOpen:dialog.open,
                files:[...input.files].map(file=>({name:file.name,path:file.webkitRelativePath,size:file.size}))}));
            },true);
            dialog.showModal();
          });
          page.on('console',message=>{
            if(message.text().startsWith('PROBE_EVENT '))receipt.events.push(JSON.parse(message.text().slice(12)));
            if(message.type()==='warning'&&message.text().includes('File chooser'))receipt.warnings.push(message.text());
          });
          const choosing=page.waitForEvent('filechooser');await page.getByRole('button',{name:'開啟案例資料夾',exact:true}).click();
          const chooser=await choosing;
          try{await chooser.setFiles(bundle,{timeout:5000});receipt.setFiles='resolved';}
          catch(error){receipt.setFiles='rejected';receipt.error=String(error);}
          receipt.after=await chooser.element().evaluate(input=>({connected:input.isConnected,dialogOpen:input.closest('dialog').open,files:input.files.length}));
        }finally{await context.close();report.attempts.push(receipt);console.log('CASE_DIRECTORY_PROBE '+JSON.stringify(receipt));}
      }
    }finally{await browser.close();}
  }
})().catch(error=>{report.error=String(error.stack||error);process.exitCode=1;}).finally(()=>{
  fs.writeFileSync(path.join(OUT,'report.json'),JSON.stringify(report,null,2)+'\n');
  console.log('CASE_DIRECTORY_PROBE_SUMMARY '+JSON.stringify({browser:report.browser,attempts:report.attempts.map(({pair,index,width,setFiles,events,after})=>({pair,index,width,setFiles,events,after})),error:report.error||null}));
});
