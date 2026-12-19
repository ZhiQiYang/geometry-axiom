/* Explicit value copy from a verified saved model face into a fresh D3/D4.
 * The model namespace never becomes a World reference. Native owns geometry,
 * fresh ids, the single surface transaction and subsequent panel-fill preview.
 */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.PanelFillSpaceFace=api;
})(typeof globalThis!=='undefined'?globalThis:this,()=>{
  'use strict';
  const clone=value=>JSON.parse(JSON.stringify(value));
  const fail=message=>{throw new Error(message);};
  const id=value=>Number.isSafeInteger(value)&&value>=0&&value<=4294967295;
  const coordinate=value=>Number.isSafeInteger(value)&&Math.abs(value)<=100000000;
  const vectors={'+X':[1,0,0],'-X':[-1,0,0],'+Y':[0,1,0],'-Y':[0,-1,0],'+Z':[0,0,1],'-Z':[0,0,-1]};
  function checkedFrame(frame){
    if(!frame||!Array.isArray(frame.origin)||frame.origin.length!==3||!frame.origin.every(coordinate))fail('空間面的原點不是完整 D1 整數座標。');
    const u=vectors[frame.U],v=vectors[frame.V],n=vectors[frame.N];
    if(!u||!v||!n||u.some((_,i)=>u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3]!==n[i]))fail('空間面缺少明確的右手框架。');
    return clone(frame);
  }
  function checkedRegion(region){
    const valid=ring=>Array.isArray(ring)&&ring.length>=4&&ring.every(point=>Array.isArray(point)&&point.length===2&&point.every(coordinate));
    if(!region||!valid(region.outline)||!Array.isArray(region.holes)||!region.holes.every(valid))fail('空間面缺少完整輪廓與孔，未建立獨立副本。');
    return clone(region);
  }
  function select(record,placementId,reply){
    if(!record||typeof record.id!=='string'||!record.result?.space||record.input?.mode!=='plan'||!id(placementId))fail('請從已確認保存的空間模型明選一個實際邊界面。');
    const uses=(record.result.summary?.generated_faces||[]).filter(face=>face.placement_id===placementId);
    if(uses.length!==1||uses[0].purpose!=='boundary')fail('此面不是唯一的實際邊界；計算封口不可作為完成面來源。');
    const hosts=reply?.ok===true&&Array.isArray(reply.hosts)?reply.hosts.filter(host=>host.placementId===placementId):[];
    if(hosts.length!==1)fail('原生服務沒有回傳所選空間面的唯一完整來源。');
    const host=hosts[0];
    return {modelId:record.id,modelName:String(record.name||'未命名空間'),sourcePlacementId:placementId,
      label:String(uses[0].label||'面 #'+placementId),frame:checkedFrame(host.frame),region:checkedRegion(host.region)}; // PF5_SPACE_EXACT_NATIVE_FACE
  }
  function surfaceCommand(source,allocation){
    // Native next_surface_ids explicitly excludes zero: D4 boundary_id=0
    // means an intrinsic rectangle. Saved placement ids themselves may be 0.
    if(allocation?.ok!==true||!Array.isArray(allocation.surfaces)||allocation.surfaces.length!==1||!id(allocation.surfaces[0])||allocation.surfaces[0]===0)fail('未取得同時空閒的邊界與承載面編號，未建立副本。');
    const frame=checkedFrame(source.frame),region=checkedRegion(source.region),surfaceId=allocation.surfaces[0];
    const ring=points=>points.map(point=>point.join(',')).join(' ');
    const command=`surface ${surfaceId} origin ${frame.origin.join(' ')} u ${frame.U.toLowerCase()} v ${frame.V.toLowerCase()} outline ${ring(region.outline)}`+
      region.holes.map(hole=>' hole '+ring(hole)).join(''); // PF5_SPACE_ALL_NATIVE_HOLES
    return {id:surfaceId,command};
  }
  function operation(host,record){
    const pin=host.getState(),signature=JSON.stringify(record);let group=null;
    const sameModel=()=>JSON.stringify(host.getRecord())===signature;
    const ownsPresentation=()=>{
      const now=host.getState();
      return sameModel()&&pin.context===now.context&&pin.session===now.session&&now.phase==='ready'&&pin.phase===now.phase&&
        pin.frame===now.frame&&pin.view===now.view&&pin.navigation===now.navigation;
    };
    const sameOwner=()=>{const now=host.getState();return ownsPresentation()&&pin.undo===now.undo&&pin.redo===now.redo;};
    const sameDefinition=()=>{const now=host.getState();return pin.projectId===now.projectId&&pin.contextToken===now.contextToken&&pin.projectRevision===now.projectRevision&&pin.nativeRevision===now.nativeRevision;};
    const ownsNativeTransaction=()=>{const now=host.getState();return pin.context===now.context&&pin.session===now.session&&group!==null&&group===now.group;};
    const transactionCurrent=()=>sameOwner()&&ownsNativeTransaction()&&(group.dirty||sameDefinition());
    return {current:()=>sameOwner()&&sameDefinition()&&host.getState().group===pin.group,
      ownsPresentation,ownsNativeTransaction,transactionCurrent,
      beginTransaction(){group=host.getState().group;return group!==null&&transactionCurrent()&&sameDefinition();}};
  }
  function create(host){
    let generation=0,source=null,owner=null,copiedId=null,uncertain=false,phase='empty',reason='';
    const emit=()=>host.onChange?.({phase,reason,source:source&&clone(source),copiedId,uncertain});
    const assert=condition=>{if(!condition)fail('空間模型、專案或來源已改變；未繼續複製，請重新選取空間面。');};
    return {
      async prepare(placementId){
        if(phase==='copying'||uncertain)fail('前次複製結果尚未確認，請先完成原操作。');
        const run=++generation;host.assertEditable();const record=host.getRecord();
        source=null;copiedId=null;owner=operation(host,record);phase='loading';reason='正在核對保存模型的原生面…';emit();
        try{
          const reply=await host.readHosts(clone(record?.result?.space));
          assert(run===generation&&owner.current());
          source=select(record,placementId,reply);phase='ready';reason='核對後可複製為獨立面；尚未寫入場景。';emit();return clone(source);
        }catch(error){if(run===generation){phase='error';reason=error.message;emit();}throw error;}
      },
      cancel(){if(phase==='copying'||uncertain)return false;++generation;source=null;owner=null;copiedId=null;phase='empty';reason='';emit();return true;},
      async copy(){
        if(uncertain)fail('複製結果尚未確認；禁止再次送出，請先重新連線核對場景。');
        if(!source||!owner||phase==='copying')fail('請先核對一個保存空間的實際邊界面。');
        const run=generation;let attempted=false;
        try{
          host.assertEditable();assert(copiedId!==null?owner.ownsPresentation():owner.current());
          phase='copying';reason=copiedId===null?'正在建立獨立面…':'正在開啟已建立的獨立面…';emit();
          if(copiedId===null){
            const allocation=await host.allocate();
            assert(run===generation&&owner.current()); // PF5_SPACE_RECHECK_BEFORE_WRITE
            host.assertEditable();const planned=surfaceCommand(source,allocation);attempted=true;
            const committed=await host.mutate(planned.command,owner);
            if(!committed){attempted=false;phase='ready';reason='複製未提交；原模型與場景保持原交易結果。';emit();return false;}
            copiedId=planned.id;attempted=false;
          }
          assert(run===generation&&owner.ownsPresentation());
          const opened=await host.openCopied(clone(source),copiedId,owner);
          if(!opened)fail('獨立面 #'+copiedId+' 已建立，尚未開啟鋪排；請核對目前場景後再開啟此面。');
          phase='opened';reason='已建立獨立面 #'+copiedId+' 並開啟完成面與鋪排。';emit();return {id:copiedId,source:clone(source)};
        }catch(error){if(attempted)uncertain=true;phase='error';reason=error.message;emit();throw error;}
      },
      snapshot:()=>({phase,reason,source:source&&clone(source),copiedId,uncertain})
    };
  }
  return Object.freeze({select,surfaceCommand,operation,create});
});
