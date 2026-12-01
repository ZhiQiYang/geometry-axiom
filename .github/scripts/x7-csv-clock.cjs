'use strict';
// Diagnostic sidecar, never used for budget acceptance. Keep each API's result intact.
const fs = require('node:fs');
const path = require('node:path');
const {performance, PerformanceObserver} = require('node:perf_hooks');
const schedule = require(path.resolve('geometry-web/timber-schedule.js'));
const calls=[], gc=[];
const observer = new PerformanceObserver(list => {
  for (const row of list.getEntries()) gc.push({start:row.startTime, duration:row.duration, kind:row.detail.kind});
});
observer.observe({entryTypes:['gc']});
function sample() {
  const [cpu, ready, dispatches] = fs.readFileSync('/proc/thread-self/schedstat','utf8').trim().split(/\s+/).map(Number);
  const own=process.threadCpuUsage();
  return {ms:performance.now(), cpu, ready, dispatches, usage:own.user+own.system};
}
for (const name of ['derive','csv']) {
  const original=schedule[name];
  schedule[name]=function(...args) {
    const start=sample();
    const result=original.apply(this,args);
    const end=sample();
    const host=name==='derive'?args[1]:args[0].surface;
    calls.push({name,host,start_ms:start.ms,end_ms:end.ms,cpu_ms:(end.cpu-start.cpu)/1e6,
      thread_ms:(end.usage-start.usage)/1000,runnable_wait_ms:(end.ready-start.ready)/1e6,schedules:end.dispatches-start.dispatches});
    return result;
  };
}
setImmediate(()=>setImmediate(()=>{
  observer.disconnect();
  fs.writeFileSync(process.env.X7_SIDECAR,JSON.stringify({calls,gc},null,2)+'\n');
}));
