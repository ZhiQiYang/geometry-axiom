'use strict';
// Source-cascade and finite-DOM observer contracts. Real input/layout belongs to P5355.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {pointProbe,pointWithinScrollOwner}=require('./diagnostics/w2_scroll_probe.cjs');
const file=process.env.GEOMETRY_W2_HEIGHT_CSS||path.join(__dirname,'../geometry-web/workspace-height-dialogs.css');
const source=fs.readFileSync(file,'utf8').replace(/\/\*[\s\S]*?\*\//g,'');
function rules(text,minimum=0,maximum=Infinity){
  const result=[];let cursor=0;
  while(cursor<text.length){
    const open=text.indexOf('{',cursor);if(open<0)break;
    const heading=text.slice(cursor,open).trim();let depth=1,end=open+1;
    while(end<text.length&&depth){if(text[end]==='{')depth++;if(text[end]==='}')depth--;end++;}
    assert.equal(depth,0,'W2_CSS_BALANCED');const body=text.slice(open+1,end-1);
    if(heading.startsWith('@media')){
      const low=heading.match(/min-width:\s*(\d+)px/),high=heading.match(/max-width:\s*(\d+)px/);
      result.push(...rules(body,Math.max(minimum,low?Number(low[1]):0),Math.min(maximum,high?Number(high[1]):Infinity)));
    }else result.push({minimum,maximum,selectors:heading.split(',').map(s=>s.trim()),
      values:Object.fromEntries(body.split(';').filter(s=>s.includes(':')).map(s=>{const i=s.indexOf(':');return [s.slice(0,i).trim(),s.slice(i+1).trim()];}))});
    cursor=end;
  }
  return result;
}
function dock(width){
  const value={};
  for(const rule of rules(source))if(rule.minimum<=width&&width<=rule.maximum&&rule.selectors.includes('#igHeightDock')){
    for(const [key,text] of Object.entries(rule.values)){
      value[key]=text;
      if(key==='overscroll-behavior'){
        const [x,y=x]=text.split(/\s+/);value['overscroll-behavior-x']=x;value['overscroll-behavior-y']=y;
      }
    }
  }
  return value;
}
test('W2 mobile dock passes vertical gestures to the settings scroll owner',()=>{
  for(const width of [320,390,760])assert.equal(dock(width)['overscroll-behavior-y'],'auto','W2_MOBILE_VERTICAL_CHAIN '+width);
});
test('W2 preserves horizontal and desktop containment and the real footer lane',()=>{
  for(const width of [320,390,760,761,1400])assert.equal(dock(width)['overscroll-behavior-x'],'contain','W2_HORIZONTAL_CONTAINMENT '+width);
  for(const width of [761,1400])assert.equal(dock(width)['overscroll-behavior-y'],'contain','W2_DESKTOP_CONTAINMENT '+width);
  const mobile=rules(source).find(r=>r.maximum===760&&r.selectors.includes('#infiniteGridWorkspace .ig-inspector .ig-footer'));
  assert.equal(mobile.values.inset,'auto var(--r16-grid-scrollbar, 0px) 0 auto','W2_R16_FOOTER_GUTTER');
  assert.equal(mobile.values.width,'calc(var(--r123h-dialog-dock) - var(--r16-grid-scrollbar, 0px))','W2_R16_FOOTER_WIDTH');
});
test('W2 retains the full-height preview and existing scroll owners',()=>{
  assert.equal(dock(390).height,'calc(var(--r123h-layout-height, 100vh) - var(--r123h-dialog-header) - var(--r123h-grid-footer-height, 260px))','W2_DOCK_HEIGHT_POLICY');
  const canvas=rules(source).find(r=>r.selectors.includes('#infiniteGridWorkspace .ig-canvas'));
  assert.equal(canvas.values.flex,'1 0 calc(var(--r123h-layout-height, 100vh) - var(--r123h-dialog-header))','W2_PREVIEW_HEIGHT_POLICY');
  assert.equal(dock(390).overflow,'auto','W2_NATIVE_DOCK_SCROLL_OWNER');
});

// A finite, read-only DOM double checks the observer, not browser layout.
function withPointDom(hits,run){
  const queries=[],samples=[];
  const node=(id,parent=null)=>Object.freeze({id,parentElement:parent,tagName:'DIV',
    getAttribute:name=>name==='class'?'finite-point-probe':null,
    contains(candidate){for(let e=candidate;e;e=e.parentElement)if(e===this)return true;return false;},
    closest(selector){assert.equal(selector,'#igGridView');for(let e=this;e;e=e.parentElement)if(e.id==='igGridView')return e;return null;}});
  const layout=node('layout'),dock=node('igHeightDock',layout),dockChild=node('dock-child',dock),
    settings=node('settings',layout),canvas=node('igGridView',layout),canvasChild=node('canvas-child',canvas),
    overlay=node('overlay');
  const nodes={layout,dock,dockChild,settings,canvasChild,overlay};
  const document=Object.freeze({querySelector(selector){queries.push(selector);
    assert.ok(selector==='#infiniteGridWorkspace .ig-layout'||selector==='#igHeightDock');
    return selector==='#igHeightDock'?dock:layout;},
    elementFromPoint(x,y){samples.push({x,y});return nodes[hits[x+','+y]]||null;}});
  const previous=Object.getOwnPropertyDescriptor(globalThis,'document');
  Object.defineProperty(globalThis,'document',{value:document,configurable:true});
  try{return run({queries,samples,nodes});}finally{
    if(previous)Object.defineProperty(globalThis,'document',previous);else delete globalThis.document;
  }
}
function assertPointObserver(){
  assert.equal(typeof pointProbe,'function','W2_ACTUAL_START_POINT_PROBE');
  assert.equal(typeof pointWithinScrollOwner,'function','W2_ACTUAL_START_OWNER_PREDICATE');
}
test('W2 point observer samples the actual offset touch start and accepts a dock descendant',()=>{
  assertPointObserver();
  withPointDom({'90,200':'dock','90,270':'dockChild'},({samples})=>{
    const centre=pointProbe(90,200),actual=pointProbe(90,270);
    assert.deepEqual(samples,[{x:90,y:200},{x:90,y:270}],'W2_ACTUAL_START_COORDINATES');
    assert.equal(centre.hit.id,'igHeightDock');assert.equal(actual.hit.id,'dock-child');
    assert.deepEqual([actual.x,actual.y],[90,270]);
    assert.equal(pointWithinScrollOwner(actual,true),true,'W2_ACTUAL_START_DOCK_ACCEPT');
  });
});
test('W2 point observer rejects an actual touch start on SVG even when the centre hits the dock',()=>{
  assertPointObserver();
  withPointDom({'90,200':'dock','90,270':'canvasChild'},()=>{
    assert.equal(pointWithinScrollOwner(pointProbe(90,200),true),true);
    const actual=pointProbe(90,270);
    assert.equal(actual.insideLayout,true);assert.equal(actual.insideCanvas,true);
    assert.equal(pointWithinScrollOwner(actual,false),false,'W2_ACTUAL_START_CANVAS_REJECT');
  });
});
test('W2 point observer rejects an overlay outside the layout and a missing hit',()=>{
  assertPointObserver();
  withPointDom({'90,200':'dock','90,270':'overlay'},()=>{
    assert.equal(pointWithinScrollOwner(pointProbe(90,200),true),true);
    const actual=pointProbe(90,270);
    assert.equal(actual.insideLayout,false);
    assert.equal(pointWithinScrollOwner(actual,false),false,'W2_ACTUAL_START_OVERLAY_REJECT');
    assert.equal(pointWithinScrollOwner(pointProbe(90,340),false),false,'W2_ACTUAL_START_MISSING_REJECT');
  });
});
test('W2 first gesture requires the actual dock hit while later settings gestures remain valid',()=>{
  assertPointObserver();
  withPointDom({'90,200':'dock','90,270':'settings'},({samples})=>{
    assert.equal(pointWithinScrollOwner(pointProbe(90,200),true),true);
    const actual=pointProbe(90,270);
    assert.equal(actual.insideLayout,true);assert.equal(actual.insideDock,false);
    assert.equal(pointWithinScrollOwner(actual,true),false,'W2_ACTUAL_START_FIRST_DOCK_REJECT');
    assert.equal(pointWithinScrollOwner(actual,false),true,'W2_ACTUAL_START_LATER_SETTINGS_ACCEPT');
    const count=samples.length;
    assert.equal(pointWithinScrollOwner(pointProbe(90,NaN),false),false,'W2_ACTUAL_START_NONFINITE_REJECT');
    assert.equal(samples.length,count,'W2_ACTUAL_START_NONFINITE_NO_DOM_QUERY');
  });
});
