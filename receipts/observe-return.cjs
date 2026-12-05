  const calls=[],pendingResponses=[];
  const command=req=>{
    if(req.method()!=='POST'||new URL(req.url()).pathname!=='/api')return null;
    return req.postDataJSON()?.cmd;
  };
  const onRequest=req=>{const cmd=command(req);if(cmd)calls.push({cmd,request:req});};
  const onResponse=res=>{
    const row=calls.find(x=>x.request===res.request());
    if(row?.cmd==='surfaces')pendingResponses.push(res.json().then(native=>{
      row.status=res.status();row.ok=native.ok;
      row.copy=(native.surfaces||[]).filter(p=>p.id===before.id&&p.boundary===before.id);
    }));
  };
  page.on('request',onRequest);page.on('response',onResponse);
