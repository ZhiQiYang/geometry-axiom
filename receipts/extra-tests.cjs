test('SPACE11_COPY_RETURN_REAUTHENTICATES_NATIVE_FRAME_BEFORE_RESTORING_DRAFT',async()=>{
  const f=fixture();
  assert.equal(await f.copy(),true);
  const first=f.sessions.at(-1),source=clone(first.spaceFace);
  first.draft.name='已變更的副本框架待核對';
  await f.window.materialAction();
  f.setPlacement({...placement,origin:[17,-23,2801]});
  assert.equal(await f.returned(),null,'SPACE11_CHANGED_NATIVE_COPY_CANNOT_RESUME');
  assert.deepEqual(f.requests,['surfaces','surfaces'],'SPACE11_COPY_RETURN_REREADS_NATIVE_PLACEMENT');
  const refused=f.sessions.at(-1);
  assert.equal(refused.phase,'invalid');
  assert.equal(refused.retired,true);
  assert.equal(refused.draft.name,'已變更的副本框架待核對');
  assert.match(refused.reason,/已複製面的原生框架已改變/);
  assert.ok(!refused.spaceFace,'SPACE11_CHANGED_NATIVE_COPY_NEVER_MARKED_VERIFIED');
  f.setPlacement(placement);
  const retried=await f.returned();
  assert.deepEqual(f.requests,['surfaces','surfaces','surfaces']);
  assert.deepEqual(clone(retried.spaceFace),source,'SPACE11_NATIVE_FRAME_RESTORATION_REOPENS_AUTHENTIC_COPY');
  assert.equal(retried.draft.name,first.draft.name);
  assert.equal(await f.returned(),null,'SPACE11_COPY_RETURN_BOOKMARK_CONSUMED_ONCE');
});

test('SPACE11_VALIDATED_COPY_DOES_NOT_QUERY_THE_ORDINARY_PLACEMENT_FALLBACK',async()=>{
  // Both paths have the same genuine frame values. Record which source supplies the draft.
  function observeOrdinaryPlacementReads(f){
    let reads=0;
    f.hooks.afterRead=()=>{
      const session=f.sessions.at(-1),placements=session.placements;
      Object.defineProperty(session,'placements',{get(){reads++;return placements;}});
    };
    return ()=>reads;
  }
  const copied=fixture({placements:[placement]}),copyReads=observeOrdinaryPlacementReads(copied);
  assert.equal(await copied.copy(),true);
  assert.equal(copyReads(),0,'SPACE11_AUTHENTICATED_COPY_BYPASSES_ORDINARY_FRAME_PREFILL');
  const ordinary=fixture({placements:[placement]}),ordinaryReads=observeOrdinaryPlacementReads(ordinary);
  ordinary.oc.focus={t:'face',id:71,placementId:71};
  assert.equal(await ordinary.panel.open(71,null),true);
  assert.ok(ordinaryReads()>0,'SPACE11_ORDINARY_FACE_STILL_READS_PLACEMENT_PREFILL');
  const draft=s=>[s.draft.origin,s.draft.U,s.draft.V,s.draft.N,s.draft.side];
  assert.deepEqual(clone(draft(copied.sessions.at(-1))),[['17','-23','2800'],'+X','+Y','+Z','']);
  assert.deepEqual(clone(draft(ordinary.sessions.at(-1))),clone(draft(copied.sessions.at(-1))));
});
