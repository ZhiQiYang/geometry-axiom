'use strict';
// Observations only. Never changes position, focus, CSS or handlers.
function pointProbe(x,y){
  const layout=document.querySelector('#infiniteGridWorkspace .ig-layout'),dock=document.querySelector('#igHeightDock');
  const hit=Number.isFinite(x)&&Number.isFinite(y)?document.elementFromPoint(x,y):null;
  return {x,y,hit:hit?{id:hit.id,tag:hit.tagName,className:hit.getAttribute('class')||''}:null,
    insideDock:!!dock?.contains(hit),insideLayout:!!layout?.contains(hit),insideCanvas:!!hit?.closest('#igGridView')};
}
function pointWithinScrollOwner(point,requireDock=false){
  return Number.isFinite(point.x)&&Number.isFinite(point.y)&&point.insideLayout===true&&
    point.insideCanvas===false&&(!requireDock||point.insideDock===true);
}
function scrollProbe(selector){
  const target=document.querySelector(selector),layout=document.querySelector('#infiniteGridWorkspace .ig-layout'),
    dock=document.querySelector('#igHeightDock'),settings=document.querySelector('#infiniteGridWorkspace .ig-settings'),
    footer=document.querySelector('#infiniteGridWorkspace .ig-footer');
  const rect=e=>{const r=e?.getBoundingClientRect();return r?{left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height}:null;};
  const summary=e=>e?{id:e.id,tag:e.tagName,className:e.getAttribute('class')||''}:null;
  const lr=rect(layout),dr=rect(dock),sr=rect(settings),fr=rect(footer),tr=rect(target);
  const top=Math.max(0,lr?.top??0)+8,bottom=Math.min(innerHeight,lr?.bottom??innerHeight,fr?.top??innerHeight)-8;
  const dockTop=Math.max(top,dr?.top??0)+12,dockBottom=Math.min(bottom,dr?.bottom??0)-12;
  let x,y,room,owner;
  if(dr&&dockBottom-dockTop>=48){x=(dr.left+dr.right)/2;y=(dockTop+dockBottom)/2;room=dockBottom-dockTop;owner='dock';}
  else if(dr&&sr&&sr.top>=bottom){
    // The dock's full-width reserved column remains a normal layout surface
    // after its shorter controls scroll out. Never substitute the SVG edge.
    x=(dr.left+dr.right)/2;y=(top+bottom)/2;room=bottom-top;owner='reserved-column';
  }else if(sr){x=sr.left+Math.min(16,sr.width/4);y=(Math.max(top,sr.top)+bottom)/2;room=bottom-Math.max(top,sr.top);owner='settings';}
  const hit=Number.isFinite(x)&&Number.isFinite(y)?document.elementFromPoint(x,y):null;
  return {selector,target:tr,layout:lr,dock:dr,settings:sr,footer:fr,top,bottom,
    layoutY:layout?.scrollTop,dockY:dock?.scrollTop,settingsY:settings?.scrollTop,
    origin:{x,y,room,owner,hit:summary(hit),insideDock:!!dock?.contains(hit),insideLayout:!!layout?.contains(hit),insideCanvas:!!hit?.closest('#igGridView')},
    dockStyle:dock?{x:getComputedStyle(dock).overscrollBehaviorX,y:getComputedStyle(dock).overscrollBehaviorY}:null,
    active:summary(document.activeElement)};
}
module.exports={scrollProbe,pointProbe,pointWithinScrollOwner};
