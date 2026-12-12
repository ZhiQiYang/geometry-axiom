'use strict';
// Isolated observation only. Leave every browser action, wait and assertion intact.
const fs=require('node:fs');
const hooks=require('node:async_hooks');
const {performance}=require('node:perf_hooks');
const now=()=>performance.now();
const first=now(), pending=new Map(), timers=new Map(), groups=new Map(), events=[];
function add(name,start,end) {
  const t=groups.get(name)||{calls:0,ms:0,max:0};
  const ms=end-start;
  t.calls++; t.ms+=ms; t.max=Math.max(t.max,ms);
  groups.set(name,t);
  events.push([Math.round(start*1000),Math.round(end*1000),name]);
}
const hook=hooks.createHook({
  init(id,type,trigger,object){
    if(type==='Timeout' && object._idleTimeout>0 && object._idleTimeout<=10000 && !object._repeat)
      timers.set(id,[now(),object._idleTimeout]);
  },
  before(id){
    const t=timers.get(id); if(!t)return;
    timers.delete(id); add('timer/'+t[1], t[0],now());
  },
  destroy(id){timers.delete(id);}
});
hook.enable();
const seen=new WeakSet();
const actual=WebSocket.prototype.send;
WebSocket.prototype.send=function(message){
  try{
    if(!seen.has(this)){
      seen.add(this);
      this.addEventListener('message',ev=>{
        if(typeof ev.data!=='string'||!ev.data.startsWith('{"id":'))return;
        const end=now(), m=/^\{"id":(\d+),/.exec(ev.data);
        if(!m)return;
        const id=Number(m[1]),t=pending.get(id);
        if(t){add(t[1],t[0],end);pending.delete(id);}
      });
    }
    const {id,method,params}=JSON.parse(message);
    let key=method;
    if(method==='Runtime.evaluate'){
      const s=params.expression;
      key+='.'+(s.includes('pending.delete(')?'release':s.includes('__cdpSettleUI')?'settle':s.includes('requestAnimationFrame')?'frame':s.includes('apiRequest(')?'request':'other');
    } else if(method.startsWith('Input.'))key+='.'+(params.type||'text');
    pending.set(id,[now(),key]);
  }catch{}
  return Reflect.apply(actual,this,arguments);
};
process.once('exit',code=>{
  hook.disable();
  const out={code,wallMs:now()-first,unmatched:pending.size,stats:Object.fromEntries(groups),events};
  fs.writeFileSync(process.env.TIME_AUDIT_DIR+'/driver.json',JSON.stringify(out));
});
