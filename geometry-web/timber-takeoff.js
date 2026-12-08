/* H: explicit takeoff declarations. Geometry and successful checks are never saved here. */
(function (root, factory) {
  const api = factory(typeof module === 'object' && module.exports ? require('./identity-ledger.js') : root.IdentityLedger);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.GeometryTimberTakeoff = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (Ledger) {
  'use strict';
  const KIND = 'timber-takeoff-sets', SCHEMA = 'timber-takeoff-sets/1', CAPABILITY = SCHEMA;
  const MAX_KEY = 4294967295;
  const LIMITS = Object.freeze({items:64, representations:128, models:8, bytes:128*1024, nodes:4096, depth:12});
  const copy = value => JSON.parse(JSON.stringify(value));
  const uint = n => Number.isSafeInteger(n) && n >= 0 && n <= MAX_KEY;
  const hash = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);
  const name = value => typeof value === 'string' && value.length > 0 && value.length <= 100;
  const fail = (code, detail) => { throw Object.assign(new Error(code + ': ' + detail), {code}); };
  const keys = (value, fields) => value !== null && typeof value === 'object' && !Array.isArray(value) &&
    Object.keys(value).length === fields.length && fields.every(key => Object.hasOwn(value, key));
  const maximumNext = (a,b) => a === 0 || b === 0 ? 0 : Math.max(a,b);
  const nextAfter = key => key === MAX_KEY ? 0 : key + 1;
  const reservations = new WeakMap(), implicitReservations = new WeakMap();

  // Inspect descriptors before reading values; serialization cannot hide getters,
  // sparse arrays, non-finite numbers, inherited data, cycles or excess depth.
  function bounded(value) {
    let count = 0;
    const ancestors = new Set();
    function visit(item, depth) {
      if (++count > LIMITS.nodes || depth > LIMITS.depth) fail('TAKEOFF_CAPACITY', '附件節點或深度超限。');
      if (item === null || typeof item === 'boolean' || typeof item === 'number' && Number.isFinite(item)) return;
      if (typeof item === 'string' && item.length <= 4096) return;
      if (!item || typeof item !== 'object' || ancestors.has(item) || Object.getOwnPropertySymbols(item).length)
        fail('TAKEOFF_JSON', '附件必須是有限 plain JSON。');
      const array = Array.isArray(item), proto = Object.getPrototypeOf(item);
      const ctor = proto && Object.getOwnPropertyDescriptor(proto, 'constructor')?.value;
      const native = typeof ctor === 'function' && ctor.prototype === proto &&
        Function.prototype.toString.call(ctor) === Function.prototype.toString.call(array ? Array : Object);
      if (array ? !native : proto !== null && (!native || Object.getPrototypeOf(proto) !== null))
        fail('TAKEOFF_JSON', '附件必須是有限 plain JSON。');
      const fields = Object.getOwnPropertyNames(item).filter(key => !array || key !== 'length');
      if (array && item.length > LIMITS.representations) fail('TAKEOFF_CAPACITY', '附件陣列超限。');
      if (array && fields.length !== item.length) fail('TAKEOFF_JSON', '附件陣列不完整。');
      ancestors.add(item);
      for (let i=0; i<fields.length; i++) {
        const key = fields[i], descriptor = Object.getOwnPropertyDescriptor(item,key);
        if (!descriptor.enumerable || !Object.hasOwn(descriptor,'value') || array && key !== String(i) ||
            !array && (key.length > 100 || ['__proto__','constructor','prototype'].includes(key)))
          fail('TAKEOFF_JSON', '附件欄位不合法。');
        visit(descriptor.value, depth+1);
      }
      ancestors.delete(item);
    }
    visit(value,0);
    if (new TextEncoder().encode(JSON.stringify(value)).length > LIMITS.bytes) fail('TAKEOFF_CAPACITY','附件 bytes 超限。');
    return value;
  }
  function tupleOf(member) {
    return [member.kind, member.kind === 'model' ? member.recordId : null, 'timber', member.timber.id, 'placement', member.placement.id];
  }
  const tupleKey = member => JSON.stringify(tupleOf(member));
  function validateMember(member, document) {
    const fields = ['kind','projectScope','scenario','timber','placement','definitionPin','effectivePin'];
    if (member?.kind === 'model') fields.push('recordId','recordSha256');
    if (!keys(member,fields) || !['live','model'].includes(member.kind) ||
        member.projectScope !== document.projectScope || member.scenario !== document.scenario)
      fail('TAKEOFF_MEMBER','表示與專案／方案不一致。');
    for (const kind of ['timber','placement']) {
      const root = member[kind];
      if (!keys(root,['kind','id','mark']) || root.kind !== kind || !uint(root.id) || !Ledger.validMark(root.mark))
        fail('TAKEOFF_MEMBER','表示來源的型別、id 或存在期不合法。');
    }
    for (const field of ['definitionPin','effectivePin'])
      if (!keys(member[field],['timber','placement']) || !hash(member[field].timber) || !hash(member[field].placement))
        fail('TAKEOFF_MEMBER','表示內容指紋不完整。');
    if (member.kind === 'model' && (!name(member.recordId) || !hash(member.recordSha256))) fail('TAKEOFF_MEMBER','模型紀錄指紋不合法。');
    return member;
  }
  function validate(value) {
    bounded(value);
    if (!keys(value,['schema','projectScope','scenario','nextItemKey','items','excluded']) || value.schema !== SCHEMA ||
        !name(value.projectScope) || !name(value.scenario) || !uint(value.nextItemKey) ||
        !Array.isArray(value.items) || !Array.isArray(value.excluded))
      fail('TAKEOFF_INVALID','計量集合欄位或版本不合法。');
    if(value.items.length > LIMITS.items)fail('TAKEOFF_CAPACITY','計量件數超限。');
    const itemKeys = new Set(), tuples = new Set(), models = new Set();
    let representations = 0;
    function member(value) {
      validateMember(value,document);
      if (++representations > LIMITS.representations) fail('TAKEOFF_CAPACITY','表示數量超限。');
      const tuple = tupleKey(value);
      if (tuples.has(tuple)) fail('TAKEOFF_DUPLICATE_MEMBER','同一表示不可重複納入或同時排除。');
      tuples.add(tuple);
      if (value.kind === 'model') models.add(value.recordId);
      if (models.size > LIMITS.models) fail('TAKEOFF_CAPACITY','模型數量超限。');
      return tuple;
    }
    const document = value;
    for (const item of value.items) {
      if (!keys(item,['itemKey','members','representative']) || !uint(item.itemKey) || item.itemKey === 0 ||
          itemKeys.has(item.itemKey) || value.nextItemKey !== 0 && item.itemKey >= value.nextItemKey ||
          !Array.isArray(item.members) || !item.members.length || !Array.isArray(item.representative))
        fail('TAKEOFF_ITEM','計量件 key、高水位或表示清單不合法。');
      itemKeys.add(item.itemKey);
      const members = item.members.map(value=>member(value));
      if (!members.includes(JSON.stringify(item.representative))) fail('TAKEOFF_REPRESENTATIVE','代表必須是本件明列的精確表示。');
    }
    value.excluded.forEach(value=>member(value));
    return value;
  }
  function empty(projectScope,scenario) {
    return validate({schema:SCHEMA,projectScope,scenario,nextItemKey:1,items:[],excluded:[]});
  }
  function preserveHighwater(value,observed) {
    if (!value && !observed) return null;
    if(value)validate(value);
    if(observed)validate(observed);
    if(value && observed && value.projectScope!==observed.projectScope)
      fail('TAKEOFF_OWNER','不同專案不可共用 itemKey 高水位。');
    const owner = value || observed, next = copy(value || empty(owner.projectScope,owner.scenario));
    next.nextItemKey = maximumNext(next.nextItemKey,observed?.nextItemKey ?? 1);
    return validate(next);
  }
  function transition(previous,value,{projectScope,scenario,highwater}={}) {
    if (previous) validate(previous);
    if (value) validate(value);
    const owner = value || previous;
    if (!owner) return null;
    if (projectScope !== undefined && owner.projectScope !== projectScope || scenario !== undefined && owner.scenario !== scenario ||
        previous && value && (previous.projectScope !== value.projectScope || previous.scenario !== value.scenario))
      fail('TAKEOFF_OWNER','計量集合不屬於目前專案／方案。');
    const before = preserveHighwater(previous || empty(owner.projectScope,owner.scenario),highwater);
    // Deleting declarations preserves issued keys as a small empty tombstone.
    const after = value || preserveHighwater(null,before);
    if (maximumNext(before.nextItemKey,after.nextItemKey) !== after.nextItemKey) fail('TAKEOFF_KEY_HIGHWATER','itemKey 高水位不可回退。');
    const prior = new Set(before.items.map(item=>item.itemKey));
    for (const item of after.items)
      if (!prior.has(item.itemKey) && (before.nextItemKey === 0 || item.itemKey < before.nextItemKey))
        fail('TAKEOFF_KEY_REUSE','已發出的 itemKey 不得重用。');
    return after;
  }
  // A host keeps this reservation with its project context, including after a
  // candidate is discarded. Only the high-water snapshot is portable; the
  // reservation itself is runtime state and is not a saved verification token.
  function createReservation(value) {
    validate(value);
    const state={projectScope:value.projectScope,scenario:value.scenario,nextItemKey:value.nextItemKey};
    const reservation=Object.freeze({highwater:()=>({...empty(state.projectScope,state.scenario),nextItemKey:state.nextItemKey})});
    reservations.set(reservation,state);
    return reservation;
  }
  // Returning a real key issues it. Retained reservations never return issued
  // keys on cancellation; a direct caller with a stable previous value also
  // shares one reservation. A new context must explicitly retain its owner.
  function prepare(previous,proposal,owner={}) {
    bounded(proposal);
    const next = copy(proposal);
    if(!next || typeof next!=='object' || Array.isArray(next))fail('TAKEOFF_INVALID','計量集合草稿必須是物件。');
    const before = previous || empty(next.projectScope,next.scenario);
    validate(before);
    let reservation=owner.reservation;
    if(reservation===undefined && previous){
      reservation=implicitReservations.get(previous);
      if(!reservation){reservation=createReservation(before);implicitReservations.set(previous,reservation);}
    }
    if(reservation===undefined)fail('TAKEOFF_RESERVATION_REQUIRED','新計量集合須由專案 owner 保留配號預留。');
    const state=reservations.get(reservation);
    if(!state || state.projectScope!==before.projectScope || state.scenario!==before.scenario)
      fail('TAKEOFF_OWNER','itemKey 預留不屬於目前專案／方案。');
    const observed=preserveHighwater(owner.highwater||null,reservation.highwater());
    let counter=maximumNext(before.nextItemKey,observed.nextItemKey);
    if (!Array.isArray(next.items)) fail('TAKEOFF_INVALID','計量件清單缺失。');
    for (const item of next.items) if (item.itemKey === null) {
      if (counter === 0) fail('TAKEOFF_KEY_EXHAUSTED','itemKey 已耗盡。');
      item.itemKey = counter; counter = nextAfter(counter);
    }
    next.nextItemKey = maximumNext(next.nextItemKey,counter);
    const result=transition(previous,next,{...owner,highwater:observed});
    state.nextItemKey=maximumNext(state.nextItemKey,result.nextItemKey);
    return result;
  }
  function canonical(value) {
    validate(value);
    const next = copy(value), order=(a,b)=>a<b?-1:a>b?1:0;
    next.items.sort((a,b)=>a.itemKey-b.itemKey);
    next.items.forEach(item=>item.members.sort((a,b)=>order(tupleKey(a),tupleKey(b))));
    next.excluded.sort((a,b)=>order(tupleKey(a),tupleKey(b)));
    function emit(item) {
      if (Array.isArray(item)) return '['+item.map(emit).join(',')+']';
      if (item && typeof item === 'object') return '{'+Object.keys(item).sort(order).map(key=>JSON.stringify(key)+':'+emit(item[key])).join(',')+'}';
      return JSON.stringify(item);
    }
    return emit(next);
  }
  return {KIND,SCHEMA,CAPABILITY,LIMITS,MAX_KEY,bounded,validate,validateMember,tupleOf,empty,createReservation,prepare,transition,preserveHighwater,canonical};
});
