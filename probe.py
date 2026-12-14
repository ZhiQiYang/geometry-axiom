"""Cloud-only withdrawal and overlay checks. Do not publish this injected test driver."""
from pathlib import Path
p=Path('geometry-web/space_model_test.js')
s=p.read_text(encoding='utf8')
anchor='  await viewport(1280,720);\n  // CDP can resize'
end="  await click('#smFit');\n  const frameSummary="
assert s.count(anchor)==s.count(end)==1
s=s.replace(anchor,r"""  // Freeze the pre-resize height only inside this isolated negative control.
  await evaluate("document.querySelector('#smWorkspace').style.setProperty('--r123h-layout-height','900px')");
  await viewport(1280,720);
  const inspectFit = async () => evaluate("(()=>{const e=document.querySelector('#smFit'),r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {w:innerWidth,h:innerHeight,bottom:document.querySelector('#smHeightDock').getBoundingClientRect().bottom,x,y,hit:document.elementFromPoint(x,y)?.id||null};})()");
  const rejectedFit = async reason => {
    let msg='';
    try{await point('#smFit');} catch(err){msg=String(err.message);}
    if(!msg.startsWith('Control is not usable: #smFit '))throw Error('expected an unusable control for '+reason+' but got '+msg);
    const detail=JSON.parse(msg.slice('Control is not usable: #smFit '.length));
    console.log('FIT REJECT '+reason+' '+JSON.stringify(detail));
    if(detail.hit||detail.disabled)throw Error('incorrect rejection '+reason);
    return detail;
  };
  const stale = await inspectFit();
  const stalePoint = await rejectedFit('stale dock, guard withdrawn');
  if(stale.h!==720||stale.w!==1280||stale.bottom!==900||stalePoint.y<720)throw Error('wrong stale condition '+JSON.stringify(stale));
  await shot('stale-dock');
  await evaluate("document.querySelector('#smWorkspace').style.removeProperty('--r123h-layout-height')");
  // CDP can resize""")
s=s.replace(end,r"""  const usable=await point('#smFit');
  const ready=await inspectFit();
  if(ready.h!==720||ready.w!==1280||ready.bottom!==720||ready.hit!=='smFit'||usable.y>=720)throw Error('wrong resized condition '+JSON.stringify(ready));
  console.log('FIT READY '+JSON.stringify(ready));
  await shot('realigned');
  await evaluate("(()=>{const c=document.createElement('div');c.id='fitBlocker';c.style.cssText='position:fixed;inset:0;background:#1238;z-index:2147483647;pointer-events:auto';document.querySelector('#smWorkspace').append(c)})()");
  const blocked = await rejectedFit('covered');
  if(blocked.hitId!=='fitBlocker')throw Error('unexpected overlay '+JSON.stringify(blocked));
  await shot('covered');
  await evaluate("document.getElementById('fitBlocker').remove()");
  fs.writeFileSync(path.join(RUN_DIR,'guards.json'),JSON.stringify({stale,stalePoint,ready,blocked},null,2));
  await click('#smFit');
  const frameSummary=""")
p.write_text(s,encoding='utf8')
