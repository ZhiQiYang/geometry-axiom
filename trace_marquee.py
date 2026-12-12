from pathlib import Path
p=Path('geometry-web/marquee_test.js')
s=p.read_text()
def rep(start,add):
    global s
    assert s.count(start)==1,start
    s=s.replace(start,start+add)
rep('  const tight=await at(timber(0));',"""
  const inspectAt=async(tag,x,y)=>console.log('M_TRACE',tag,JSON.stringify(await eval_(`(()=>{
    const x=${x},y=${y},rect=e=>e?[e.id||e.className?.baseVal||e.className,e.getBoundingClientRect().toJSON()]:null;
    return {x,y,pan:[fe.panX,fe.panY,fe.zoom],size:[innerWidth,innerHeight],view:rect($('faceEditorViewport')),focus:oc.focus,sel:fe.sel?.kind,tool:fe.tool,hits:document.elementsFromPoint(x,y).slice(0,6).map(rect)};
  })()`)));
  await inspectAt('tight0',tight.l-1,tight.t-1);await inspectAt('tight1',tight.r+1,tight.b+1);
  """)
rep('    const p=await facePoint(1000,1500),old=await timberIds(),pan=await eval_(`({x:fe.panX,y:fe.panY})`);',"await inspectAt('pan-'+mode,p.x,p.y);")
rep('  const inside=await facePoint(2000,1500);',"await inspectAt('dbl',inside.x,inside.y);")
p.write_text(s)
