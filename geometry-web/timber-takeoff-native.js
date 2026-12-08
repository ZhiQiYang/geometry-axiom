/* R05 S1 H: owner-bound, read-only acquisition of ordinary timber representations.
 * D⟨T1⟩ / I⟨T1⟩ on #540. No geometry evaluation or persisted verdict. */
(function(root,factory){
  const api=typeof module==='object'&&module.exports?
    factory(require('./timber-takeoff.js'),require('./source-inspector.js'),require('./identity-ledger.js'),require('../geometry-app/application.js').cutting):
    factory(root.GeometryTimberTakeoff,root.SourceInspector,root.IdentityLedger,root.GeometryApplication?.cutting);
  if(typeof module==='object'&&module.exports)module.exports=api;else root.GeometryTimberTakeoffNative=api;
})(typeof globalThis!=='undefined'?globalThis:this,(Takeoff,Inspector,Identity,Cutting)=>{
  'use strict';
  const uint=n=>Number.isSafeInteger(n)&&n>=0&&n<=4294967295;
  const hash=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
  const copy=value=>JSON.parse(JSON.stringify(value));
  const canonical=value=>Array.isArray(value)?value.map(canonical):value&&typeof value==='object'?
    Object.fromEntries(Object.keys(value).sort().map(key=>[key,canonical(value[key])])):value;
  const stable=value=>JSON.stringify(canonical(value));
  const equal=(a,b)=>stable(a)===stable(b);
  const order=(a,b)=>a<b?-1:a>b?1:0;
  const key=(kind,id)=>kind+':'+id;
  const tuple=member=>Takeoff.tupleOf(member);
  const memberKey=member=>stable(tuple(member));
  const identity=member=>[member.projectScope,member.scenario,member.timber.id,member.timber.mark,member.placement.id,member.placement.mark];
  const rank={EMPTY:0,COMPLETE:0,INCOMPLETE:1,UNSUPPORTED:2,INVALID:3};
  const fail=(code,severity='INCOMPLETE',detail=null)=>{throw Object.assign(Error(code),{code,severity,detail});};

  function typedRoot(graph,kind,id){
    const node=graph.nodes.get(key(kind,id)),raw=node?.id;
    const numeric=typeof raw==='string'&&/^(0|[1-9][0-9]*)$/.test(raw)?Number(raw):raw;
    if(!uint(id)||!node||node.key!==key(kind,id)||node.kind!==kind||!uint(numeric)||numeric!==id)
      fail('TAKEOFF_TYPED_ROOT_UNPROVEN');
    return node;
  }
  function graphOf(raw,live){
    if(raw?.ok!==true||raw.schema!=='source-inspector/1'||raw.complete!==true||raw.live!==live||
       !hash(raw.sourceFingerprint)||!Number.isSafeInteger(raw.revision))fail('TAKEOFF_NATIVE_READ_INCOMPLETE');
    // Detach each native reply before another asynchronous transport call.
    try{return Inspector.index(copy(raw));}catch{fail('TAKEOFF_NATIVE_READ_INVALID');}
  }
  function rootsOf(graph,member){
    const timber=typedRoot(graph,'timber',member.timber.id),placement=typedRoot(graph,'placement',member.placement.id);
    if(timber.nativeOwner!==null)fail('TAKEOFF_OWNED_UNSUPPORTED','UNSUPPORTED');
    if(timber.placed!==true||timber.surface!==member.placement.id)fail('SCOPE_STALE','INVALID');
    return {timber,placement};
  }
  function nativeReferences(raw,graph){
    if(raw?.ok!==true||raw.sourceFingerprint!==graph.data.sourceFingerprint||!Array.isArray(raw.timbers)||
       !equal(raw.timberSupports,graph.data.timberSupports))fail('TAKEOFF_MIXED_NATIVE_READ');
    return copy(raw);
  }
  function rowContent(row){
    const value=copy(row);delete value.sourceFingerprint;
    return value;
  }
  function pinsOf(roots,field){return {timber:roots.timber[field],placement:roots.placement[field]};}
  function assertPins(member,roots){
    if(!equal(member.definitionPin,pinsOf(roots,'definitionFingerprint'))||
       !equal(member.effectivePin,pinsOf(roots,'valueFingerprint')))fail('TAKEOFF_DECLARATION_PIN_CHANGED');
  }
  function assertContinuity(member,live){
    const roots=['timber','placement'].map(kind=>({role:kind,kind,id:member[kind].id,incarnation:member[kind].mark}));
    const verdict=Identity.judgeRoots({roots},live);
    if(verdict.length!==2||verdict.some(root=>root.status!=='continuous'))
      fail('TAKEOFF_SOURCE_NOT_CONTINUOUS','INCOMPLETE',{roots:verdict});
  }
  function assertRow(row,member,graph){
    if(!row||row.id!==member.timber.id||row.surface!==member.placement.id||row.assembly!==null||row.supportOwner!==null)
      fail('TAKEOFF_ORDINARY_ROW_UNPROVEN');
    if(![row.A,row.B,row.L].every(n=>Number.isSafeInteger(n)&&n>0)||
       !['start','finish'].every(end=>row.supports?.[end]?.status==='exact'))fail('TAKEOFF_EXACT_ROW_UNPROVEN');
    const support=graph.supportEntries.get(key('timber',member.timber.id));
    if(!support||!equal(row.supports,{start:support.start,finish:support.finish}))fail('TAKEOFF_SUPPORT_READ_MISMATCH');
    if(!Array.isArray(row.sources))fail('TAKEOFF_DIMENSION_SOURCES_INCOMPLETE');
    const fields=new Set();
    for(const source of row.sources){
      const field=source.target?.field;
      if(source.target?.kind!=='timber'||source.target.id!==row.id||!['A','B'].includes(field)||
         fields.has(field)||source.effective!==row[field])fail('TAKEOFF_DIMENSION_SOURCES_INCOMPLETE');
      fields.add(field);
      // An absent typed terminal is an unavailable native capability, not a literal.
      if(!Object.hasOwn(source,'terminal'))fail('NATIVE_CAPABILITY','UNSUPPORTED');
      const terminal=source.terminal;
      if(terminal===null)fail('MATERIAL_UNRESOLVED');
      const material=terminal?.kind==='material';
      if(!terminal||typeof terminal!=='object'||Array.isArray(terminal)||
         (material?Object.keys(terminal).length!==4||typeof terminal.id!=='string'||!/^[A-Za-z0-9_-]{1,64}$/.test(terminal.id)||
           !uint(terminal.version)||terminal.version===0||!hash(terminal.fingerprint):
           !['literal','spec','parameter'].includes(terminal.kind)||Object.keys(terminal).length!==1))
        fail('TAKEOFF_MATERIAL_TERMINAL_INVALID');
    }
    try{Inspector.checkDimensionSources(row,graph);}catch{fail('TAKEOFF_DIMENSION_SOURCES_INCOMPLETE');}
    const classification=Cutting.classifyRowMaterial(row);
    if(classification.diagnostics.length)fail(classification.diagnostics[0].code,classification.diagnostics[0].status);
    return classification.material;
  }
  function closureContent(graph,member){
    const selected=new Set(),pending=[key('timber',member.timber.id),key('placement',member.placement.id)];
    // References remain definitions even when an explicit override masks their
    // effective values. Exact supports are dependencies; span candidates are not.
    const used=edge=>edge.relation!=='span-candidate'&&
      !(edge.relation==='member'&&['column','beam'].includes(graph.nodes.get(edge.from)?.kind));
    while(pending.length){
      const at=pending.pop();if(selected.has(at))continue;
      if(selected.size>=2048||!graph.nodes.has(at))fail('TAKEOFF_SOURCE_CLOSURE_INCOMPLETE');
      selected.add(at);for(const edge of graph.out.get(at)||[])if(used(edge))pending.push(edge.to);
    }
    const nodes=[...selected].sort().map(at=>{
      const node=copy(graph.nodes.get(at));delete node.incarnation;delete node.label;return node;
    });
    const edges=[...selected].flatMap(at=>(graph.out.get(at)||[]).filter(used).map(edge=>({from:edge.from,to:edge.to,relation:edge.relation,field:edge.field,active:edge.active})))
      .sort((a,b)=>order(stable(a),stable(b)));
    return {nodes,edges};
  }

  function createSession({context,stamp,scenario,read,readReferences,readSnapshot,replayModel,project,timberSchedule}){
    if(!Takeoff||!Inspector||!Identity||[context,stamp,scenario,read,readReferences,readSnapshot,replayModel,
      project?.validateSpaceModel,project?.validateSpaceModelHashes,project?.sha,timberSchedule?.derive,
      Inspector?.checkDimensionSources,Cutting?.classifyRowMaterial].some(fn=>typeof fn!=='function'))
      throw Error('TAKEOFF_READER_UNAVAILABLE');
    let sequence=0,controller=null;
    const receipts=new WeakMap();
    function ownersCurrent(ticket){
      try{
      if(sequence!==ticket.sequence||context()!==ticket.owner||stamp()!==ticket.stamp||scenario()!==ticket.scenario||
         ticket.owner.id!==ticket.projectScope||JSON.stringify(ticket.value)!==ticket.valueBytes)return false;
      return ticket.records.every(pin=>{
        const found=(ticket.owner.models||[]).filter(record=>record?.id===pin.id);
        return found.length===pin.entries.length&&found.every((record,index)=>
          record===pin.entries[index].record&&JSON.stringify(record)===pin.entries[index].bytes);
      });
      }catch{return false;}
    }
    function seal(answer,ticket){receipts.set(answer,{ticket,bytes:JSON.stringify(answer)});return answer;}
    function assertCurrent(ticket){if(!ownersCurrent(ticket))fail('TAKEOFF_READ_STALE');}
    async function inspect(value){
      controller?.abort();controller=new AbortController();
      const signal=controller.signal,seq=++sequence;
      const answer={schema:'timber-takeoff-read/1',status:'INCOMPLETE',diagnostics:[],rawRows:[],items:[],itemCount:null,
        accounting:{rawRepresentedLengthMm:0,excludedLengthMm:0,includedRepresentedLengthMm:0,physicalItemLengthMm:null,removedAliasLengthMm:null}};
      const diagnostic=(code,severity='INCOMPLETE',member=null,detail=null)=>answer.diagnostics.push({severity,code,member:member?tuple(member):null,...(detail?{detail}: {})});
      let document,ticket,owner;
      try{
        Takeoff.bounded(value);
        // Well-formed requests for a source outside this executor are capability
        // refusals. Malformed/missing declaration fields remain schema errors.
        const proposed=Array.isArray(value?.items)?value.items.flatMap(item=>Array.isArray(item?.members)?item.members:[]):[];
        if(Array.isArray(value?.excluded))proposed.push(...value.excluded);
        for(const member of proposed){
          if(typeof member?.kind==='string'&&!['live','model'].includes(member.kind)||
             typeof member?.timber?.kind==='string'&&member.timber.kind!=='timber'||
             typeof member?.placement?.kind==='string'&&member.placement.kind!=='placement')
            fail('TAKEOFF_SOURCE_KIND_UNSUPPORTED','UNSUPPORTED');
          if(typeof member?.projectScope==='string'&&member.projectScope!==value.projectScope||
             typeof member?.scenario==='string'&&member.scenario!==value.scenario)
            fail('TAKEOFF_CONTEXT_OUTSIDE_SCOPE','UNSUPPORTED');
        }
        document=JSON.parse(Takeoff.canonical(value));
        owner=context();
        ticket={sequence:seq,owner,stamp:stamp(),scenario:scenario(),projectScope:document.projectScope,
          value,valueBytes:JSON.stringify(value),records:[]};
        if(!owner||owner.id!==document.projectScope||ticket.scenario!==document.scenario)
          fail('TAKEOFF_CONTEXT_OUTSIDE_SCOPE','UNSUPPORTED');
        if(!Array.isArray(owner.models))fail('TAKEOFF_MODEL_OWNER_UNAVAILABLE');
        const declared=[...document.items.flatMap(item=>item.members),...document.excluded];
        ticket.records=[...new Set(declared.filter(member=>member.kind==='model').map(member=>member.recordId))].map(id=>({
          id,entries:owner.models.filter(record=>record?.id===id).map(record=>({record,bytes:JSON.stringify(record)}))
        }));
        assertCurrent(ticket);
      }catch(error){
        diagnostic(error.code||(document?'TAKEOFF_CONTEXT_UNAVAILABLE':'TAKEOFF_DOCUMENT_INVALID'),
          error.severity||(error.code==='TAKEOFF_CAPACITY'?'UNSUPPORTED':document?'INCOMPLETE':'INVALID'));
        return answerWithDiagnostics(answer);
      }
      if(!document.items.length){
        answer.status='EMPTY';answer.itemCount=0;answer.accounting.physicalItemLengthMm=0;answer.accounting.removedAliasLengthMm=0;
        answer.observation={declaredCount:document.excluded.length,observedCount:0,missingExcluded:document.excluded.map(tuple)};
        return seal(answer,ticket);
      }
      const included=document.items.flatMap(item=>item.members),all=[...included,...document.excluded],
        excluded=new Set(document.excluded.map(memberKey)),byMember=new Map(),models=new Map(),liveRows=new Map();
      let live,references;
      try{
        const first=await read(signal);assertCurrent(ticket);live=graphOf(first,true);
        references=nativeReferences(await readReferences(signal),live);assertCurrent(ticket);
      }catch(error){diagnostic(error.code||'TAKEOFF_NATIVE_READ_FAILED',error.severity||'INCOMPLETE');return answerWithDiagnostics(answer);}
      const currentRow=member=>{
        const at=memberKey({...member,kind:'live'});
        if(!liveRows.has(at)){
          const roots=rootsOf(live,member);let rows;
          try{rows=timberSchedule.derive(references,member.placement.id,[member.timber.id]).rows;}
          catch(error){fail('ROW_NOT_READY:'+(error.code||'NATIVE_UNVERIFIED'),'INCOMPLETE');}
          if(rows.length!==1)fail('TAKEOFF_NATIVE_ROW_MISSING');
          const material=assertRow(rows[0],member,live);closureContent(live,member);
          liveRows.set(at,{row:rows[0],roots,graph:live,material});
        }
        return liveRows.get(at);
      };
      async function modelOf(member){
        if(models.has(member.recordId))return models.get(member.recordId);
        const pending=(async()=>{
        const pin=ticket.records.find(pin=>pin.id===member.recordId),entries=pin?.entries||[];
        if(entries.length!==1)fail(entries.length?'TAKEOFF_MODEL_OWNER_AMBIGUOUS':'TAKEOFF_MODEL_MISSING');
        const bytes=entries[0].bytes,saved=JSON.parse(bytes);
        project.validateSpaceModel(saved);await project.validateSpaceModelHashes(saved);assertCurrent(ticket);
        if(saved.input?.mode!=='plan'||!Array.isArray(saved.input.timbers)||!saved.input.timbers.length||
           saved.input.profile_runs?.length||saved.input.assemblyOwned)fail('TAKEOFF_MODEL_KIND_UNSUPPORTED','UNSUPPORTED');
        if(!saved.sourceIdentity)fail('TAKEOFF_MODEL_IDENTITY_MISSING');
        const recordSha256=await project.sha(new TextEncoder().encode(bytes));assertCurrent(ticket);
        // The trusted transport must return the complete native replay result.
        const replayed=await replayModel(copy(saved),signal);assertCurrent(ticket);
        if(!replayed||typeof replayed!=='object'||!equal(replayed,saved.result))fail('TAKEOFF_MODEL_REPLAY_MISMATCH');
        const baseline=graphOf(await readSnapshot(saved.input.base_scene,signal),false);assertCurrent(ticket);
        const resultScene=saved.result.timbers?.definitions?.base_scene;
        if(typeof resultScene!=='string')fail('TAKEOFF_MODEL_TIMBERS_UNAVAILABLE');
        const packageSourceSha=await project.sha(new TextEncoder().encode(resultScene));assertCurrent(ticket);
        if(packageSourceSha!==saved.result.source_sha256)fail('TAKEOFF_MODEL_RESULT_PIN');
        const packageBaseline=graphOf(await readSnapshot(resultScene,signal),false);assertCurrent(ticket);
        if(packageBaseline.data.sourceFingerprint!==baseline.data.sourceFingerprint)fail('TAKEOFF_MODEL_DUAL_READ_MISMATCH');
        // Input/result integrity covers every saved model root. Current-world
        // continuity is checked below only for declared members and their closure.
        for(const graph of [baseline,packageBaseline]){
          typedRoot(graph,'placement',saved.input.placement_id);
          for(const selected of saved.input.timbers){
            if(selected.kind!=='timber')fail('TAKEOFF_MODEL_KIND_UNSUPPORTED','UNSUPPORTED');
            rootsOf(graph,{timber:{id:selected.id},placement:{id:saved.input.placement_id}});
          }
          for(const root of Identity.expectedRoots({...saved.input,boundary_id:saved.source.boundary_id}).roots||[])
            typedRoot(graph,root.kind,root.id);
        }
        const derived=Inspector.deriveModelSchedule(saved,{baseline,packageBaseline,packageSourceSha,graph:live,context:owner},timberSchedule,project);
        const derivedResult=Inspector.deriveModelSchedule(saved,{baseline:packageBaseline,packageBaseline:baseline,packageSourceSha,graph:live,context:owner},timberSchedule,project);
        if(!equal(derived.rows.map(rowContent),derivedResult.rows.map(rowContent)))fail('TAKEOFF_MODEL_DUAL_ROW_MISMATCH');
        for(const selected of saved.input.timbers){
          const member={timber:{id:selected.id},placement:{id:saved.input.placement_id}};
          const inputRoots=rootsOf(baseline,member),resultRoots=rootsOf(packageBaseline,member);
          if(!equal(pinsOf(inputRoots,'definitionFingerprint'),pinsOf(resultRoots,'definitionFingerprint'))||
             !equal(pinsOf(inputRoots,'valueFingerprint'),pinsOf(resultRoots,'valueFingerprint'))||
             !equal(closureContent(baseline,member),closureContent(packageBaseline,member)))fail('TAKEOFF_MODEL_DUAL_READ_MISMATCH');
        }
        pin.sha256=recordSha256;pin.sourceFingerprint=baseline.data.sourceFingerprint;
        const result={record:saved,recordSha256,graph:baseline,packageGraph:packageBaseline,derived};
        return result;
        })();
        models.set(member.recordId,pending);return pending;
      }
      for(const member of all){
        try{
          assertCurrent(ticket);
          // R57 must diagnose missing/replaced roots before typed geometry lookup.
          if(!excluded.has(memberKey(member)))assertContinuity(member,live);
          const current=currentRow(member);let result=current;
          if(member.kind==='model'){
            const model=await modelOf(member);assertCurrent(ticket);
            if(model.recordSha256!==member.recordSha256)fail('TAKEOFF_MODEL_RECORD_CHANGED');
            if(!model.record.input.timbers.some(root=>root.kind==='timber'&&root.id===member.timber.id)||
               model.record.input.placement_id!==member.placement.id)fail('TAKEOFF_MODEL_INPUT_ROOT');
            const rows=model.derived.rows.filter(row=>row.id===member.timber.id);
            if(rows.length!==1)fail('TAKEOFF_MODEL_ROW_MISSING');
            result={row:rows[0],roots:rootsOf(model.graph,member),graph:model.graph};
            result.material=assertRow(result.row,member,result.graph);
            for(const kind of ['timber','placement']){
              const root=model.record.sourceIdentity.roots.find(root=>root.role===kind&&root.kind===kind&&root.id===member[kind].id);
              if(!root||root.incarnation!==member[kind].mark||root.uncovered||
                 Object.hasOwn(root,'definitionPin')&&root.definitionPin!==result.roots[kind].definitionFingerprint)
                fail('TAKEOFF_MODEL_SOURCE_IDENTITY_CHANGED');
            }
            if(Inspector.freshness(result.graph,live,[key('timber',member.timber.id),key('placement',member.placement.id)]).contentStatus!=='consistent'||
               !equal(closureContent(result.graph,member),closureContent(live,member))||!equal(rowContent(result.row),rowContent(current.row)))
              fail('TAKEOFF_SOURCE_CONTENT_CHANGED');
          }
          if(!excluded.has(memberKey(member))){assertPins(member,result.roots);assertPins(member,current.roots);}
          const row={member:copy(member),excluded:excluded.has(memberKey(member)),A:result.row.A,B:result.row.B,L:result.row.L,
            material:copy(result.material),sourceFingerprint:result.graph.data.sourceFingerprint,nativeRow:copy(result.row)};
          byMember.set(memberKey(member),row);answer.rawRows.push(row);
        }catch(error){
          if(!excluded.has(memberKey(member)))diagnostic(error.code||'TAKEOFF_REPRESENTATION_UNVERIFIED',error.severity||'INCOMPLETE',member,error.detail);
          if(error.code==='TAKEOFF_READ_STALE')break;
        }
      }
      try{
        const last=graphOf(await read(signal),true);assertCurrent(ticket);
        if(!equal(last.data,live.data))fail('TAKEOFF_NATIVE_READ_CHANGED');
      }catch(error){diagnostic(error.code||'TAKEOFF_NATIVE_READ_FAILED',error.severity||'INCOMPLETE');}
      const seenSources=new Map();
      for(const item of document.items){
        const first=stable(identity(item.members[0]));
        for(const member of item.members){
          const source=stable(identity(member));
          if(source!==first)diagnostic('TAKEOFF_GROUP_SOURCE_MISMATCH','INCOMPLETE',member);
          if(seenSources.has(source)&&seenSources.get(source)!==item.itemKey)
            diagnostic('DUPLICATE_SOURCE_NEEDS_REVIEW','INCOMPLETE',member);
          seenSources.set(source,item.itemKey);
        }
      }
      answer.rawRows.sort((a,b)=>order(memberKey(a.member),memberKey(b.member)));
      const sum=rows=>rows.reduce((total,row)=>total+row.L,0);
      answer.accounting.rawRepresentedLengthMm=sum(answer.rawRows);
      answer.accounting.excludedLengthMm=sum(answer.rawRows.filter(row=>row.excluded));
      answer.accounting.includedRepresentedLengthMm=sum(answer.rawRows.filter(row=>!row.excluded));
      answer.observation={declaredCount:all.length,observedCount:answer.rawRows.length,
        missingIncluded:included.filter(member=>!byMember.has(memberKey(member))).map(tuple),
        missingExcluded:document.excluded.filter(member=>!byMember.has(memberKey(member))).map(tuple)};
      if(answer.diagnostics.length)return answerWithDiagnostics(answer);
      for(const item of document.items){
        const representative=byMember.get(stable(item.representative));
        if(!representative){diagnostic('TAKEOFF_REPRESENTATIVE_UNAVAILABLE');return answerWithDiagnostics(answer);}
        answer.items.push({itemKey:item.itemKey,A:representative.A,B:representative.B,L:representative.L,
          material:copy(representative.material),nativeRow:copy(representative.nativeRow),
          representative:copy(item.representative),aliases:item.members.map(member=>({
            ...copy(member),sourceFingerprint:byMember.get(memberKey(member)).sourceFingerprint}))});
      }
      answer.items.sort((a,b)=>a.itemKey-b.itemKey);answer.itemCount=answer.items.length;answer.status='COMPLETE';
      answer.accounting.physicalItemLengthMm=sum(answer.items);
      answer.accounting.removedAliasLengthMm=answer.items.reduce((total,item)=>total+(item.aliases.length-1)*item.L,0);
      try{
        answer.attachmentFingerprint=await project.sha(new TextEncoder().encode(stable(document)));
        answer.nativeRevision=live.data.revision;
        answer.sourceReads={live:{sourceFingerprint:live.data.sourceFingerprint,revision:live.data.revision},
          models:ticket.records.filter(pin=>pin.sha256&&pin.sourceFingerprint).map(pin=>({recordId:pin.id,recordSha256:pin.sha256,sourceFingerprint:pin.sourceFingerprint})).sort((a,b)=>order(a.recordId,b.recordId))};
        answer.sourceReadsFingerprint=await project.sha(new TextEncoder().encode(stable(answer.sourceReads)));
        assertCurrent(ticket);
      }catch(error){diagnostic(error.code||'TAKEOFF_FINGERPRINT_FAILED');return answerWithDiagnostics(answer);}
      return seal(answer,ticket);
    }
    function answerWithDiagnostics(answer){
      answer.diagnostics=[...new Map(answer.diagnostics.map(entry=>[stable(entry),entry])).values()]
        .sort((a,b)=>order(stable(a),stable(b)));
      answer.status=answer.diagnostics.reduce((status,entry)=>rank[entry.severity]>rank[status]?entry.severity:status,'INCOMPLETE');
      answer.items=[];answer.itemCount=null;answer.accounting.physicalItemLengthMm=null;answer.accounting.removedAliasLengthMm=null;return answer;
    }
    return {inspect,cancel(){++sequence;controller?.abort();},valid(result){
      const receipt=receipts.get(result);
      try{return !!receipt&&ownersCurrent(receipt.ticket)&&JSON.stringify(result)===receipt.bytes;}catch{return false;}
    }};
  }
  return Object.freeze({createSession});
});
