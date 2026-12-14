/* GEO-198: portable reference data. Geometry remains the bridge's .scene. */
(function (root, factory) {
  const api = factory(typeof module === "object" && module.exports ? require("./feature-attachments.js") : root.GeometryFeatureAttachments, typeof module === "object" && module.exports ? require("./scenario-catalog.js") : root.GeometryScenarioCatalog);
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.GeometryProject = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (Features, ScenarioCatalog) {
  "use strict";
  const FORMAT = "geometry-canvas/1", MODEL_FORMAT = "geometry-canvas/2", PROJECTION_FORMAT = "geometry-canvas/3", TIMBER_FORMAT = "geometry-canvas/4", ENGINEERING_FORMAT = "geometry-canvas/5", MAX_SOURCE = 128 * 1024 * 1024;
  const ASSEMBLY_FORMAT = "geometry-canvas/7", ASSEMBLY_CAPABILITY = "assembly-rule-authoring/1", ASSEMBLY_DRAFT_SCHEMA = "assembly-drafts/1";
  const OUTLINE_FORMAT = "geometry-canvas/9";
  const FEATURE_FORMAT = "geometry-canvas/10";
  const CARD_FORMAT = "geometry-canvas/18", CARD_CAPABILITY = "grid-card-reference/1";
  const ROOM_CANDIDATE_FORMAT = "geometry-canvas/19";
  const PROFILE_RUN_FORMAT = "geometry-canvas/20";
  const RECONSTRUCTION_FORMAT = "geometry-canvas/21", RECONSTRUCTION_CAPABILITY = Features.Reconstruction.CAPABILITY;
  const MODEL_CARRIER_CAPABILITIES = Object.freeze(["model-carrier-edit/1", "source-reassociation/1"]);
  // D41a/I52a: the explanation attachment is admitted only once its operation capability is declared.
  const SpaceFinish = Features.SpaceFinishProvenance, SPACE_FINISH_CAPABILITIES = SpaceFinish.DECLARED ? [SpaceFinish.CAPABILITY] : [];
  // Shared /19 envelope; each owner still validates its own data and capability.
  const BAY_REPEAT_FORMAT = ROOM_CANDIDATE_FORMAT, BAY_REPEAT_CAPABILITY = "assembly-bay-repeat/1";
  const PANEL_FILL_FORMAT = ROOM_CANDIDATE_FORMAT, PANEL_FILL_CAPABILITY = "panel-fill/1";
  const BOUNDARY_PAIR_FORMAT = ROOM_CANDIDATE_FORMAT, BOUNDARY_PAIR_CAPABILITY = "boundary-pair/1";
  const GRID_DRAFTS_FORMAT = "geometry-canvas/17";
  // P-054: /17 is shared; registered owners validate their own attachments.
  const format17Capabilities = [Features.GRID_DRAFTS_SCHEMA, Features.Cutting?.CAPABILITY].filter(Boolean);
  const CUTTING_FORMAT = GRID_DRAFTS_FORMAT, CUTTING_CAPABILITY = Features.Cutting.CAPABILITY;
  const SECTION_FORMAT="geometry-canvas/16", SECTION_CAPABILITY="section-profile/1";
  const CASE_FORMAT="geometry-canvas/15", CASE_CAPABILITY=Features.CASE_SCHEMA;
  const SCENARIO_FORMAT="geometry-canvas/14", SCENARIO_CAPABILITY=ScenarioCatalog.SCHEMA;
  const GRID_RULE_FORMAT = "geometry-canvas/13";
  const EVIDENCE_FORMAT = "geometry-canvas/12", EVIDENCE_CAPABILITY = Features.Evidence.SCHEMA, EVIDENCE_V2_CAPABILITY = Features.Evidence.SCHEMA_V2;
  const SUBDIVISION_FORMAT = "geometry-canvas/11", SUBDIVISION_CAPABILITY = "grid-subdivision-rules/1";
  const SUBDIVISION_V2_CAPABILITY = "grid-subdivision-rules/2";
  const isSubdivisionCapability = capability => capability === SUBDIVISION_CAPABILITY || capability === SUBDIVISION_V2_CAPABILITY;
  const GENERATION_FORMAT="geometry-canvas/8", GENERATION_CAPABILITY="assembly-timber-generation/1";
  const PARAMETER_FORMAT = "geometry-canvas/6", PARAMETER_CAPABILITY = "parameters/1";
  // Finite policies shared by the archive and the formal app reader. A new
  // format must explicitly choose its guards; unknown formats fail closed.
  const policy=(modelCollections,engineeringCandidate=false,canonicalScene=false)=>Object.freeze({modelCollections,engineeringCandidate,canonicalScene});
  const FORMAT_POLICIES=Object.freeze(Object.fromEntries([
    [FORMAT,policy(false)],[MODEL_FORMAT,policy(false)],[PROJECTION_FORMAT,policy(true)],[TIMBER_FORMAT,policy(true)],
    ...[ENGINEERING_FORMAT,PARAMETER_FORMAT,ASSEMBLY_FORMAT,GENERATION_FORMAT,OUTLINE_FORMAT,FEATURE_FORMAT].map(format=>[format,policy(true,true)]),
    ...[SUBDIVISION_FORMAT,EVIDENCE_FORMAT,GRID_RULE_FORMAT,SCENARIO_FORMAT,CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].map(format=>[format,policy(true,true,true)])
  ]));
  const supportedFormats=Object.freeze(Object.keys(FORMAT_POLICIES));
  function formatPolicy(format){
    if(typeof format!=="string"||!Object.hasOwn(FORMAT_POLICIES,format))fail("專案版本不支援，請使用相容版本開啟。");
    return FORMAT_POLICIES[format];
  }
  const ENGINEERING_CAPABILITY = "engineering-spec/1", DRAFT_SCHEMA = "engineering-drafts/1", MAX_ENGINEERING_DRAFTS = 256;
  const IDENTITY_CAPABILITY = "identity-ledger/1";
  function stripIdentityLedger(text) {
    const normalized = String(text == null ? "" : text).replace(/\r\n/g, "\n");
    const trailing = normalized.endsWith("\n");
    const body = trailing ? normalized.slice(0, -1) : normalized;
    const kept = body.split("\n").filter(line => {
      const code = line.split("#")[0].trim();
      if (code === "requires identity-ledger/1" || code === "identity-ledger activate") return false;
      if (code.startsWith("identity ")) return false;
      return true;
    });
    if (!kept.length) return "";
    const joined = kept.join("\n");
    return trailing ? joined + "\n" : joined;
  }
  function restoreAfterProbe(recordProject, fullOk, fullHash, recordHash) {
    const project = recordProject && typeof recordProject === "object" ? recordProject : {};
    if (fullOk === true && fullHash === recordHash) {
      return {dirty:!!project.dirty, dirtyReason:String(project.dirtyReason || ""), saved:!!project.saved, downloaded:!!project.downloaded};
    }
    /* 不得沿用已保存：帳不完整 */
    if (fullOk !== true) return {dirty:true, dirtyReason:"身分帳不完整，須先復原上一步才能保存", saved:false, downloaded:false};
    return {dirty:true, dirtyReason:String(project.dirtyReason || "") || "有未保存的變更", saved:false, downloaded:false};
  }
  const SCENE_CAPABILITIES = [ENGINEERING_CAPABILITY, PARAMETER_CAPABILITY, ASSEMBLY_CAPABILITY, GENERATION_CAPABILITY, SUBDIVISION_CAPABILITY, SUBDIVISION_V2_CAPABILITY, BOUNDARY_PAIR_CAPABILITY, SECTION_CAPABILITY, PANEL_FILL_CAPABILITY, CARD_CAPABILITY, BAY_REPEAT_CAPABILITY, IDENTITY_CAPABILITY];
  const MAX_MANIFEST = 8 * 1024 * 1024, MAX_MODELS = 64;
  const MAX_PACKAGE = 256 * 1024 * 1024, MAX_EXPANDED = 512 * 1024 * 1024;
  const TYPES = new Set(["application/pdf", "image/png", "image/jpeg", "image/webp", "image/gif"]);
  const hashRE = /^[a-f0-9]{64}$/;
  const copy = x => JSON.parse(JSON.stringify(x));
  const fail = message => { throw new Error(message); };
  const finite = (n, lo, hi) => typeof n === "number" && Number.isFinite(n) && n >= lo && n <= hi;
  const str = (v, max = 1000) => typeof v === "string" && v.length <= max;
  const id = v => typeof v === "string" && /^[\w-]{1,100}$/.test(v);
  const pt = p => Array.isArray(p) && p.length === 2 && p.every(n => finite(n, 0, 1e7));
  const object = v => !!v && typeof v === "object" && !Array.isArray(v);
  const uint = v => Number.isSafeInteger(v) && v >= 0 && v <= 4294967295;
  function keys(value, required, optional = []) {
    return object(value) && required.every(k => Object.hasOwn(value, k)) &&
      Object.keys(value).every(k => required.includes(k) || optional.includes(k));
  }
  function validateFaceProjection(projection) {
    if (!keys(projection, ["kind", "view", "region", "wallSide"]) || projection.kind !== "space-boundary-plan" ||
        !["top", "bottom"].includes(projection.view) || projection.region !== "interior" || projection.wallSide !== "outside")
      fail("面的平面投影定義不合法。");
    return projection;
  }
  const positiveId = v => uint(v) && v > 0;
  function validateFaceProjectionList(records) {
    if (!Array.isArray(records) || records.length > 10000) fail("平面投影定義清單不合法。");
    const pairs = new Set();
    for (const record of records) {
      if (!keys(record, ["bid", "placement_id", "projection"]) || !positiveId(record.bid) || !uint(record.placement_id)) fail("面的平面投影關聯不合法。");
      validateFaceProjection(record.projection);
      const key = record.bid + ":" + record.placement_id;
      if (pairs.has(key)) fail("面的平面投影關聯重複。");
      pairs.add(key);
    }
  }
  const horizontalAxes = (u, v) => /^[+-][xy]$/.test(u) && /^[+-][xy]$/.test(v) && u[1] !== v[1];
  // Read only the declaration references needed by metadata. The bridge remains
  // responsible for validating geometry and commits the scene transactionally.
  function sceneProjectionRefs(scene) {
    const boundaries = new Set(), placements = new Map();
    for (const raw of scene.replace(/\r\n/g, "\n").split("\n")) {
      const line = raw.split("#")[0].trim();
      if (/^(reset|default)$/.test(line)) { boundaries.clear(); placements.clear(); continue; }
      const deletion = line.match(/^delete\s+(boundary|placement)\s+(\d+)(?:\s|$)/);
      if (deletion) { (deletion[1] === "boundary" ? boundaries : placements).delete(+deletion[2]); continue; }
      const boundary = line.match(/^(?:boundary|surface)\s+(\d+)\s/);
      if (boundary) boundaries.add(+boundary[1]);
      const declaration = line.match(/^(placement|surface)\s+(\d+)\s/);
      if (!declaration) continue;
      const id = +declaration[2], ref = declaration[1] === "surface" ? id : +(line.match(/\bon\s+boundary\s+(\d+)\b/)?.[1] || 0);
      const axes = line.match(/\bu\s+([+-][xyz])\s+v\s+([+-][xyz])(?:\s|$)/);
      placements.set(id, { bid: ref, horizontal: !!axes && horizontalAxes(axes[1], axes[2]),
        embedded: declaration[1] === "placement" && ref === 0 && !/\bon\s+boundary\b/.test(line) && /\brect\s/.test(line) });
    }
    return { boundaries, placements };
  }
  function validateFaceProjectionRefs(records, scene) {
    const refs = sceneProjectionRefs(scene);
    for (const record of records) {
      const placement = refs.placements.get(record.placement_id);
      if (!refs.boundaries.has(record.bid) || placement?.bid !== record.bid) fail("平面投影關聯的面或放置不存在於場景。");
      if (!placement.horizontal) fail("平面投影必須關聯水平放置面。");
    }
  }
  function validateProjectObjectRefs(manifest, objects) {
    if (!objects || !Array.isArray(objects.boundaries) || !Array.isArray(objects.placements) ||
        !objects.boundaries.every(positiveId) || !objects.placements.every(p =>
          keys(p,["id","bid","horizontal"]) && uint(p.id) && uint(p.bid) && typeof p.horizontal === "boolean"))
      fail("服務未提供完整的原生候選物件清單，未變更目前專案。");
    const boundaries = new Set(objects.boundaries), placements = new Map(objects.placements.map(p => [p.id,p]));
    // Native identities are unique; a colliding receipt must not resolve by row order.
    if (boundaries.size !== objects.boundaries.length || placements.size !== objects.placements.length)
      fail("服務未提供完整的原生候選物件清單，未變更目前專案。");
    for (const face of manifest.faces) if (!boundaries.has(face.bid)) fail("來源關聯的面不存在於原生候選場景。");
    for (const record of manifest.reconstructionReviews || []) if (!boundaries.has(record.bid)) fail("輪廓核對收據的面不存在於原生候選場景。");
    for (const record of manifest.faceProjections || []) {
      const placement = placements.get(record.placement_id);
      if (!boundaries.has(record.bid) || placement?.bid !== record.bid) fail("平面投影關聯的面或放置不存在於原生候選場景。");
      if (!placement.horizontal) fail("平面投影必須關聯水平放置面。");
    }
    if (manifest.featureAttachments) {
      Features.validateNativeRefs(manifest.featureAttachments, objects);
      const rooms = Features.sourceRooms(manifest.featureAttachments);
      if (rooms?.rooms.some(room => room.reviewState !== "needs-reassociation")) {
        const entries = objects.boundaryFingerprints;
        if (!Array.isArray(entries) || entries.length !== boundaries.size || entries.some(entry =>
            !keys(entry, ["id", "geometryFingerprint"]) || !positiveId(entry.id) || !boundaries.has(entry.id) || typeof entry.geometryFingerprint !== "string" || !hashRE.test(entry.geometryFingerprint)) ||
            new Set(entries.map(entry => entry.id)).size !== entries.length)
          fail("服務未提供完整的原生候選邊界指紋，未變更目前專案。");
        Features.validateNativePins(manifest.featureAttachments, new Map(entries.map(entry => [entry.id, entry])));
      }
    }
  }
  function validateEvidenceTargets(manifest, graph) {
    const value = manifest.featureAttachments && Features.evidenceLinks(manifest.featureAttachments, undefined, manifest.projectId);
    if (!value) return [];
    if (graph?.ok !== true || graph.schema !== "source-inspector/1" || graph.complete !== true || !Array.isArray(graph.nodes) || graph.nodes.length > 2048)
      fail("服務未提供完整候選參數來源，未變更目前專案。");
    const nodes = new Map();
    for (const node of graph.nodes) {
      if (nodes.has(node.key)) fail("候選參數來源重複。");
      nodes.set(node.key,node);
    }
    return value.links.map(link => {
      if (link.target.kind === "boundary" || link.target.kind === "timber") {
        const node = nodes.get(`${link.target.kind}:${link.target.id}`);
        if (!node) return {evidenceId:link.evidenceId,status:"target-missing"};
        return {evidenceId:link.evidenceId,status:"needs-reassociation",definitionMatches:node.definitionFingerprint===link.target.definitionPin};
      }
      const node = nodes.get(`parameter-field:${link.target.parameterId}:f${link.target.fieldId}`);
      if (!node) return {evidenceId:link.evidenceId,status:"target-missing"};
      const target = Features.Evidence.targetFromNode(manifest.projectId,node);
      // Saved pins verify content only. Import never grants an incarnation lease.
      return {evidenceId:link.evidenceId,status:"needs-reassociation",definitionMatches:target.definitionPin === link.target.definitionPin};
    });
  }
  function sceneCapabilities(scene) {
    const result = new Set(), declared = new Set();
    let usesSubdivision = false, usesPanelSubdivision = false, usesSection = false, usesCard = false, usesBayRepeat = false, usesPanelFill = false, usesBoundaryPair = false;
    // Read only source kind and keyed-rule presence for capability admission.
    // Native replay still validates all syntax, closure, dimensions and geometry.
    // The /2 requirement accumulates: later deletion/reset/conversion cannot
    // make an input understood by a /1-only host.
    const subdivisionSources = new Map(), sourceId = id => id.replace(/^0+(?=\d)/, "");
    const ruleSource = id => {
      const key = sourceId(id);
      if (!subdivisionSources.has(key)) subdivisionSources.set(key, {panel:false, hasRules:false});
      return subdivisionSources.get(key);
    };
    for (const raw of scene.replace(/\r\n/g, "\n").split("\n")) {
      const line = raw.split("#", 1)[0].trim();
      if (/^(?:reset|default)(?:\s|$)/.test(line)) subdivisionSources.clear();
      const deletedSource = line.match(/^delete\s+grid-system\s+(\d+)(?:\s|$)/);
      if (deletedSource) subdivisionSources.delete(sourceId(deletedSource[1]));
      const source = line.match(/^grid-system\s+(\d+)(?:\s|$)/);
      const rule = line.match(/^grid-source-rule\s+(\d+)\s+key\s+\d+(?:\s|$)/);
      if (source || rule) {
        const owner = ruleSource((source || rule)[1]);
        if (source) owner.panel = /(?:^|\s)[uv]\s+repeat-panel(?:\s|$)/.test(line);
        if (rule) owner.hasRules = true;
        if (owner.panel && owner.hasRules) usesPanelSubdivision = true;
      }
      if (/^(?:finish-surface|panel-fill|derived-placement)(?:\s|$)/.test(line)) {
        result.add(PANEL_FILL_CAPABILITY); result.add(ENGINEERING_CAPABILITY); result.add(PARAMETER_CAPABILITY); usesPanelFill = true;
      }
      if (/^grid-system\b/.test(line) && /\b(?:card-reference|card)\b/.test(line)) { result.add(CARD_CAPABILITY); result.add(PARAMETER_CAPABILITY); usesCard = true; }
      if (/^section-profile(?:\s|$)/.test(line)) { result.add(SECTION_CAPABILITY); usesSection = true; }
      if (/^grid-source-rule(?:-highwater)?\b/.test(line) || /(?:^|\s)gridrule:/.test(line) || /\bat-line\s+rule\b/.test(line)) {
        usesSubdivision = true;
      }
      if (/^engineering(?:\s|$)/.test(line) || /(?:^|\s)eng:/.test(line)) result.add(ENGINEERING_CAPABILITY);
      if (/^parameters(?:\s|$)/.test(line) || /(?:^|[^\w])param:\d+:\d+/.test(line)) result.add(PARAMETER_CAPABILITY);
      if (/^owned(?:\s|$)/.test(line)) result.add(GENERATION_CAPABILITY);
      if (/^boundary-pair(?:\s|$)/.test(line)) {result.add(BOUNDARY_PAIR_CAPABILITY);usesBoundaryPair=true;}
      if (/^owned\s+\d+\s+bay-(?:primary|secondary)\b/.test(line)) { result.add(BAY_REPEAT_CAPABILITY); usesBayRepeat = true; }
      if (/^assembly(?:\s|$)/.test(line)) result.add(ASSEMBLY_CAPABILITY);
      const requires = line.match(/^requires\s+(.+)$/);
      if (requires) {
        if (requires[1] === Features.ROOM_CANDIDATE_CAPABILITY) fail("房間候選草稿不是場景能力。");
        if (!SCENE_CAPABILITIES.includes(requires[1])) fail("場景需要尚未支援的工程能力。");
        result.add(requires[1]);
        declared.add(requires[1]);
      }
    }
    if (usesCard && (!declared.has(CARD_CAPABILITY) || !declared.has(PARAMETER_CAPABILITY))) fail("整卡場景缺少 grid-card-reference/1 或 parameters/1 能力宣告。");
    if ((usesBayRepeat || declared.has(BAY_REPEAT_CAPABILITY)) && (!declared.has(BAY_REPEAT_CAPABILITY) || !declared.has(GENERATION_CAPABILITY))) fail("重複開間場景缺少 assembly-bay-repeat/1 或 assembly-timber-generation/1 能力宣告。");
    if (usesSection && !declared.has(SECTION_CAPABILITY)) fail("斷面場景缺少 section-profile/1 能力宣告。");
    if (usesBoundaryPair && !declared.has(BOUNDARY_PAIR_CAPABILITY)) fail('互頂組場景缺少 boundary-pair/1 能力宣告。');
    if ((usesPanelFill || declared.has(PANEL_FILL_CAPABILITY)) &&
        (!declared.has(PANEL_FILL_CAPABILITY) || !declared.has(ENGINEERING_CAPABILITY) || !declared.has(PARAMETER_CAPABILITY)))
      fail("衍生承載面場景缺少 panel-fill/1、engineering-spec/1 或 parameters/1 能力宣告。");
    if (usesPanelSubdivision && !declared.has(SUBDIVISION_V2_CAPABILITY)) fail("面材來源子規則場景缺少 grid-subdivision-rules/2 能力宣告。");
    if (usesSubdivision && ![...declared].some(isSubdivisionCapability)) fail("來源子規則場景缺少 grid-subdivision-rules/1 或 /2 能力宣告。");
    if (usesSubdivision) result.add(declared.has(SUBDIVISION_V2_CAPABILITY) ? SUBDIVISION_V2_CAPABILITY : SUBDIVISION_CAPABILITY);
    return [...result].sort();
  }
  function engineeringSceneCapabilities(scene) {
    return sceneCapabilities(scene).filter(capability => capability !== IDENTITY_CAPABILITY);
  }
  function modelRequiresEngineering(model) {
    return engineeringSceneCapabilities(model.input?.base_scene || "").length || Object.values(model.result || {}).some(pkg =>
      pkg?.manifest?.capabilities?.includes(ENGINEERING_CAPABILITY) ||
      (typeof pkg?.definitions?.base_scene === "string" && engineeringSceneCapabilities(pkg.definitions.base_scene).length));
  }
  function assertPanelFillDefinitions(scene, canonicalScene) {
    // Native owns source resolution and geometry. The archive reader only
    // ensures that its isolated candidate did not drop or rewrite PF records
    // or a D10 live grid's authored fill/host/main preference. from-fill is
    // still an existing grid record, not a fourth PF definition-reader kind.
    const records = text => text.replace(/\r\n/g, "\n").split("\n")
      .map(line => line.split("#", 1)[0].trim().replace(/\s+/g, " "))
      .filter(line => /^(?:finish-surface|panel-fill|derived-placement)(?:\s|$)/.test(line) || /^grid \d+ on \d+ from-fill(?:\s|$)/.test(line)).sort();
    if (JSON.stringify(records(scene)) !== JSON.stringify(records(canonicalScene)))
      fail("完成面與鋪排的原生候選定義與保存來源不一致，未變更目前專案。");
  }
  function boundaryPairRecords(scene) {
    // Scope admission only: native replay owns dependency, source and geometry
    // validation. This first H slice never turns parameter/engineering fields
    // into frozen literal values to make an archive appear supported.
    const groups=[];let group=null;
    for(const raw of scene.replace(/\r\n/g,'\n').split('\n')){
      const line=raw.split('#',1)[0].trim().replace(/\s+/g,' ');if(!line)continue;
      const begin=line.match(/^boundary-pair begin (\d+) (\d+)$/);
      if(begin){if(group)fail('互頂保存包不可巢狀。');group={ids:begin.slice(1).map(id=>BigInt(id).toString()),rows:[]};continue;}
      if(line==='boundary-pair end'){
        if(!group||group.rows.length!==4||group.ids[0]===group.ids[1])fail('互頂保存包缺少完整兩成員。');
        for(const id of group.ids){
          if(group.rows.filter(row=>row.startsWith('timber '+id+' ')).length!==1||group.rows.filter(row=>row.startsWith('place '+id+' ')).length!==1)
            fail('互頂保存包須各有一份 timber 與 place。');
        }
        groups.push({ids:[...group.ids].sort((a,b)=>BigInt(a)<BigInt(b)?-1:1),rows:group.rows.sort()});group=null;continue;
      }
      if(group){
        if(!/^timber \d+ [1-9]\d* [1-9]\d* role boundary$/.test(line)&&!/^place \d+ on \d+ at-face e\d+ [+-][uv] [+-]n$/.test(line))
          fail('此 App 首片只讀完整字面截面的互頂包；工程／參數來源尚未支援，未降級載入。');
        group.rows.push(line);
      }else if(/^boundary-pair(?:\s|$)/.test(line))fail('保存檔只能包含完整互頂定義，不能含互動 token 或刪組命令。');
    }
    if(group)fail('互頂保存包尚未結束。');return groups;
  }
  function assertBoundaryPairDefinitions(scene, canonicalScene) {
    const before=boundaryPairRecords(scene),after=boundaryPairRecords(canonicalScene);
    if(!before.length||JSON.stringify(before)!==JSON.stringify(after))
      fail('互頂組的原生候選與保存定義不一致，未變更目前專案。');
  }
  const hasCaseData = m => !!m.featureAttachments?.records?.some(r=>r.kind===Features.CASE_KIND) || !!m.scenarioCatalog?.scenarios.some(s=>hasCaseData(s.snapshot.projectManifest));
  function hasRepeatDefinitions(manifest,scene){
    if(manifest.assemblyDrafts){validateAssemblyDrafts(manifest.assemblyDrafts);
      if(manifest.assemblyDrafts.records.some(r=>r.kind==='instance'&&r.data.layout==='bay-repeat'))return true;}
    return typeof scene==='string'&&/^owned\s+\d+\s+bay-(?:primary|secondary)\b/m.test(scene);
  }
  function hasPanelFillDefinitions(manifest,scene){
    const records=text=>typeof text==='string'&&/^\s*(?:finish-surface|panel-fill|derived-placement)(?:\s|$)/m.test(text);
    return records(scene)||
      (manifest.models||[]).some(model=>records(model.input?.base_scene)||Object.values(model.result||{}).some(pkg=>records(pkg?.definitions?.base_scene)))||
      (manifest.scenarioCatalog?.scenarios||[]).some(s=>hasPanelFillDefinitions(s.snapshot.projectManifest,s.snapshot.worldScene));
  }
  const modelHasProfileRuns = model => Object.hasOwn(model.input || {}, "profile_runs") || model.result?.schema === "geometry-space-preview/3";
  const hasProfileRunModels = manifest => !!manifest.models?.some(modelHasProfileRuns) ||
    !!manifest.scenarioCatalog?.scenarios.some(scenario => hasProfileRunModels(scenario.snapshot.projectManifest));
  const hasReconstructionData = manifest => !!manifest.featureAttachments?.records.some(record=>record.kind===Features.Reconstruction.KIND) ||
    !!manifest.scenarioCatalog?.scenarios.some(scenario=>hasReconstructionData(scenario.snapshot.projectManifest));
  // Choosing a format asks for the same manifest's capabilities once per format test, and the capability
  // computation asks again for every catalog scenario in six separate tests; each answer re-validates every
  // feature attachment. One outermost synchronous call therefore keeps what it has already computed, keyed by
  // manifest object and scene text. Nothing is kept once that call returns or throws.
  const hasCarrierModels = manifest => !!manifest.models?.some(record => record.schema === "geometry-saved-space-model/1") ||
    !!manifest.scenarioCatalog?.scenarios.some(scenario => hasCarrierModels(scenario.snapshot.projectManifest));
  function modelCarriers() {
    if (typeof GeometryModelCarrierStore !== "undefined") return GeometryModelCarrierStore;
    if (typeof module === "object" && module.exports) return require("./model-carrier-store.js");
    fail("永久載體保存能力尚未載入。");
  }
  function carrierReaderCapabilities() {
    return typeof GeometryModelCarrierStore !== "undefined" || typeof module === "object" && module.exports
      ? [...modelCarriers().CAPABILITIES] : [];
  }
  let capabilityScope = null;
  function scopedCapabilities(compute) { capabilityScope = new Map(); try { return compute(); } finally { capabilityScope = null; } }
  function projectFormat(manifest, scene = "") {
    if (!capabilityScope) return scopedCapabilities(() => projectFormat(manifest, scene));
    if (hasReconstructionData(manifest)) return RECONSTRUCTION_FORMAT;
    if (hasProfileRunModels(manifest) || hasCarrierModels(manifest)) return PROFILE_RUN_FORMAT;
    if(projectCapabilities(manifest,scene).includes(Features.Framing.CAPABILITY)) return ROOM_CANDIDATE_FORMAT;
    if(projectCapabilities(manifest,scene).includes(SpaceFinish.CAPABILITY)) return ROOM_CANDIDATE_FORMAT;
    if(projectCapabilities(manifest,scene).includes(BOUNDARY_PAIR_CAPABILITY)) return BOUNDARY_PAIR_FORMAT;
    if(projectCapabilities(manifest,scene).includes(BAY_REPEAT_CAPABILITY)) return BAY_REPEAT_FORMAT;
    if(projectCapabilities(manifest,scene).includes(PANEL_FILL_CAPABILITY)) return PANEL_FILL_FORMAT;
    if(projectCapabilities(manifest,scene).includes(Features.ROOM_CANDIDATE_CAPABILITY)) return ROOM_CANDIDATE_FORMAT;
    if(projectCapabilities(manifest,scene).includes(CARD_CAPABILITY)) return CARD_FORMAT;
    if(projectCapabilities(manifest,scene).some(capability=>format17Capabilities.includes(capability))) return GRID_DRAFTS_FORMAT;
    if(projectCapabilities(manifest,scene).includes(SECTION_CAPABILITY)) return SECTION_FORMAT;
    if(projectCapabilities(manifest,scene).includes(CASE_CAPABILITY)) return CASE_FORMAT;
    if (manifest.scenarioCatalog) return SCENARIO_FORMAT;
    if (projectCapabilities(manifest, scene).includes(Features.GRID_RULE_SCHEMA)) return GRID_RULE_FORMAT;
    if (manifest.featureAttachments && Features.evidenceLinks(manifest.featureAttachments)) return EVIDENCE_FORMAT;
    if (projectCapabilities(manifest, scene).some(isSubdivisionCapability)) return SUBDIVISION_FORMAT;
    if (Object.hasOwn(manifest, "featureAttachments") && Features.validate(manifest.featureAttachments,true).records.length) return FEATURE_FORMAT;
    if (manifest.reconstructionReviews?.length) return OUTLINE_FORMAT;
    if (projectCapabilities(manifest, scene).includes(GENERATION_CAPABILITY)) return GENERATION_FORMAT;
    if (projectCapabilities(manifest, scene).includes(ASSEMBLY_CAPABILITY)) return ASSEMBLY_FORMAT;
    if (projectCapabilities(manifest, scene).includes(PARAMETER_CAPABILITY)) return PARAMETER_FORMAT;
    if ((manifest.requiredCapabilities || []).some(capability => capability !== IDENTITY_CAPABILITY) || manifest.engineeringDrafts?.records?.length ||
        engineeringSceneCapabilities(scene).length || manifest.models?.some(modelRequiresEngineering)) return ENGINEERING_FORMAT;
    if (manifest.models?.some(model => Object.hasOwn(model.input || {}, "timbers") || model.result?.schema === "geometry-space-preview/2")) return TIMBER_FORMAT;
    return manifest.faceProjections?.length || manifest.models?.some(model => Object.hasOwn(model.source, "projection"))
      ? PROJECTION_FORMAT : manifest.models?.length ? MODEL_FORMAT : FORMAT;
  }
  function validateEngineeringDraft(record) {
    jsonData(record);
    if (!keys(record, ["id", "kind", "base_ref", "data", "updated_at"]) || !id(record.id) ||
        !["material", "method", "application"].includes(record.kind) || !object(record.data) ||
        !str(record.updated_at, 100) || !Number.isFinite(Date.parse(record.updated_at))) fail("工程規格草稿不合法。");
    const ref = record.base_ref;
    if (ref !== null && (!keys(ref, ["id", "version", "fingerprint"]) || !id(ref.id) || ref.id.length > 64 ||
        !positiveId(ref.version) || !hashRE.test(ref.fingerprint))) fail("工程規格草稿的原始版本不合法。");
    if (new TextEncoder().encode(JSON.stringify(record)).length > 256 * 1024) fail("單份工程規格草稿超過 256 KB。");
    return record;
  }
  function validateEngineeringDrafts(drafts) {
    if (!keys(drafts, ["schema", "records"]) || drafts.schema !== DRAFT_SCHEMA ||
        !Array.isArray(drafts.records) || drafts.records.length > MAX_ENGINEERING_DRAFTS) fail("工程規格草稿版本或清單不合法。");
    const ids = new Set();
    for (const record of drafts.records) {
      validateEngineeringDraft(record);
      if (ids.has(record.id)) fail("工程規格草稿 ID 重複。");
      ids.add(record.id);
    }
    return drafts;
  }
  function validateBayRepeatDraftData(d) {
    // D56: these are bounded raw inputs, not a second geometry validator.
    // Empty selections and invalid decimal text survive save/reopen; the native
    // candidate checks complete inputs, duplicates, live references and geometry.
    // World reference ID 0 is valid; null alone means an unselected reference.
    const list=(a,n,check)=>Array.isArray(a)&&a.length<=n&&a.every(check);
    const reference=v=>v===null||uint(v);
    const at=(v,primary)=>v===null || object(v) && (
      v.kind==='guide'&&keys(v,['kind','id'])&&reference(v.id) ||
      v.kind==='grid-line'&&keys(v,['kind','gridId','axis','index'])&&reference(v.gridId)&&v.axis===(primary?'u':'v')&&str(v.index,256) ||
      primary&&v.kind==='outline-edge'&&(
        keys(v,['kind','edge'])&&(v.edge===null||uint(v.edge)) ||
        keys(v,['kind','edgeKey'])&&(v.edgeKey===null||Array.isArray(v.edgeKey)&&v.edgeKey.length>0&&
          new TextEncoder().encode(JSON.stringify(v.edgeKey)).length<512&&v.edgeKey.every(term=>
            Array.isArray(term)&&term.length===3&&str(term[0],100)&&uint(term[1])&&positiveId(term[2])&&term[1]<term[2]))));
    const endpoint=v=>keys(v,['kind','id'])&&v.kind==='timber'&&reference(v.id);
    if(!keys(d,['id','name','bindingId','rule','surfaceId','layout','primaries','secondaryLines'],['omit'])||
      !positiveId(d.id)||!str(d.name,256)||!positiveId(d.bindingId)||!reference(d.surfaceId)||d.layout!=='bay-repeat'||
      !keys(d.rule,['id','version','fingerprint'])||!positiveId(d.rule.id)||!positiveId(d.rule.version)||!hashRE.test(d.rule.fingerprint)||
      !list(d.primaries,12,p=>keys(p,['key','at','ends'])&&positiveId(p.key)&&at(p.at,true)&&keys(p.ends,['start','finish'])&&endpoint(p.ends.start)&&endpoint(p.ends.finish))||
      !list(d.secondaryLines,24,l=>keys(l,['key','at'])&&positiveId(l.key)&&at(l.at,false))||
      Object.hasOwn(d,'omit')&&!list(d.omit,24,o=>keys(o,['line','left','right'])&&positiveId(o.line)&&positiveId(o.left)&&positiveId(o.right)))
      fail('重複開間實例草稿結構不合法。');
    for(const rows of [d.primaries,d.secondaryLines])if(new Set(rows.map(r=>r.key)).size!==rows.length)fail('重複開間草稿的身分鍵重複。');
    return d;
  }
  function validateAssemblyDraft(record) {
    jsonData(record);
    if (!keys(record, ["id", "kind", "base_ref", "data", "updated_at"], ["binding_intent"]) || !id(record.id) ||
        !["rule", "binding", "instance"].includes(record.kind) || !object(record.data) ||
        !str(record.updated_at, 100) || !Number.isFinite(Date.parse(record.updated_at))) fail("組構草稿不合法。");
    const ref = record.base_ref;
    if (ref !== null && (!keys(ref, record.kind==="instance"?["id","fingerprint"]:["id", "version", "fingerprint"]) || !positiveId(ref.id) ||
        (record.kind!=="instance"&&!positiveId(ref.version)) || !hashRE.test(ref.fingerprint))) fail("組構草稿的固定版本不合法。");
    if (Object.hasOwn(record, 'binding_intent')) {
      const intent=record.binding_intent;
      if(record.kind!=='binding'||!object(intent)||
        !(intent.mode==='create'&&keys(intent,['mode'])||intent.mode==='update'&&keys(intent,['mode','source'])))fail('組構配置草稿的操作意圖不合法。');
      if(intent.mode==='update'){
        validateAssemblyDraft({...record,data:intent.source,binding_intent:{mode:'create'}});
        if(intent.source.id!==record.data.id)fail('組構配置草稿的原始身分不一致。');
      }
    }
    if (new TextEncoder().encode(JSON.stringify(record)).length > 256 * 1024) fail("單份組構草稿超過 256 KB。");
    const d=record.data, list=(a,n,check)=>Array.isArray(a)&&a.length<=n&&a.every(check);
    const source=v=>v===null || object(v)&&(
      v.kind==='literal'&&keys(v,['kind','value'])&&(typeof v.value==='string'||Number.isSafeInteger(v.value)) ||
      v.kind==='spec'&&keys(v,['kind','name'])&&str(v.name,100) ||
      v.kind==='parameter'&&keys(v,['kind','parameterId','fieldId'])&&uint(v.parameterId)&&uint(v.fieldId) ||
      v.kind==='material'&&keys(v,['kind','id','version','field'])&&id(v.id)&&positiveId(v.version)&&['A','B'].includes(v.field));
    if(record.kind==='rule'){
      const joint=j=>keys(j,j.kind==='end-to-side'?['id','kind','scope','terminatedMember','targetMember','end','side','dir']:['id','kind','scope','continuousMember','splitMembers','side','dir'])&&positiveId(j.id)&&str(j.scope,256)&&['+u','-u','+v','-v'].includes(j.side)&&['u','v'].includes(j.dir)&&
        (j.kind==='end-to-side'?positiveId(j.terminatedMember)&&positiveId(j.targetMember)&&['start','finish'].includes(j.end):j.kind==='ortho-split'&&positiveId(j.continuousMember)&&Array.isArray(j.splitMembers)&&j.splitMembers.length===2&&j.splitMembers.every(positiveId));
      if(!keys(d,['id','version','name','slots','members','joints'])||!positiveId(d.id)||!positiveId(d.version)||!str(d.name,256)||
        !list(d.slots,8,v=>keys(v,['id','name'])&&positiveId(v.id)&&str(v.name,256))||
        !list(d.members,12,v=>keys(v,['id','slotId'])&&positiveId(v.id)&&positiveId(v.slotId))||!list(d.joints,16,joint))fail('組構規則草稿結構不合法。');
    }else if(record.kind==='instance'){
      if(Object.hasOwn(d,'layout')){validateBayRepeatDraftData(d);return record;}
      const endpoint=v=>object(v)&&((v.kind==='timber'&&keys(v,['kind','id'])&&uint(v.id))||(v.kind==='member'&&keys(v,['kind','memberId'])&&positiveId(v.memberId)));
      if(!keys(d,['id','name','bindingId','rule','surfaceId','members'])||!positiveId(d.id)||!str(d.name,256)||!positiveId(d.bindingId)||!uint(d.surfaceId)||!keys(d.rule,['id','version','fingerprint'])||!positiveId(d.rule.id)||!positiveId(d.rule.version)||!hashRE.test(d.rule.fingerprint)||!list(d.members,3,v=>keys(v,['memberId','role','guideId','dir','depthSide','ends'])&&positiveId(v.memberId)&&['primary','secondary'].includes(v.role)&&uint(v.guideId)&&['+u','+v'].includes(v.dir)&&v.depthSide==='+n'&&keys(v.ends,['start','finish'])&&endpoint(v.ends.start)&&endpoint(v.ends.finish)))fail('組構實例草稿結構不合法。');
    }else if(!keys(d,['id','name','rule','slots'])||!positiveId(d.id)||!str(d.name,256)||!keys(d.rule,['id','version'])||!positiveId(d.rule.id)||!positiveId(d.rule.version)||
      !list(d.slots,8,v=>keys(v,['slotId','A','B','contactFace','orientation'])&&positiveId(v.slotId)&&source(v.A)&&source(v.B)&&[null,'A','B'].includes(v.contactFace)&&[null,'A','B'].includes(v.orientation)))fail('組構配置草稿結構不合法。');
    return record;
  }
  function validateAssemblyDrafts(drafts) {
    if (!keys(drafts, ["schema", "records"]) || drafts.schema !== ASSEMBLY_DRAFT_SCHEMA ||
        !Array.isArray(drafts.records) || drafts.records.length > 256) fail("組構草稿版本或清單不合法。");
    const ids = new Set();
    for (const record of drafts.records) {
      validateAssemblyDraft(record);
      if (ids.has(record.id)) fail("組構草稿 ID 重複。");
      ids.add(record.id);
    }
    return drafts;
  }
  function validateProjectCapabilities(capabilities) {
    if (!Array.isArray(capabilities) || capabilities.length > SCENE_CAPABILITIES.length || new Set(capabilities).size !== capabilities.length ||
        capabilities.some(capability => !SCENE_CAPABILITIES.includes(capability))) fail("專案需要尚未支援的工程能力。");
    return capabilities;
  }
  function nativeReaderCapabilities(available) {
    // A native service can offer more capabilities than this reader supports.
    // Keep its supported subset; required manifest/scene capabilities still
    // pass their separate finite validation and must be present in the subset.
    if(!Array.isArray(available)||available.length>43||new Set(available).size!==available.length||
       available.some(capability=>!str(capability,100)||!capability.length))fail('服務可用能力清單不合法。');
    const supported=available.filter(capability=>SCENE_CAPABILITIES.includes(capability));
    return validateProjectCapabilities(supported);
  }
  function assertProjectCapabilities(manifest, available) {
    const required = manifest.requiredCapabilities || [];
    validateManifestCapabilities(required);
    if (!Array.isArray(available) || required.some(capability => !available.includes(capability)))
      fail("目前服務不支援此專案所需的工程規格能力，未變更目前專案。");
  }
  // Editor capabilities are checked by this reader, never advertised as native
  // scene or model-producer capabilities.
  const manifestCapabilities = [...new Set([...SCENE_CAPABILITIES, ...MODEL_CARRIER_CAPABILITIES, ...SPACE_FINISH_CAPABILITIES, Features.Framing.CAPABILITY, Features.GRID_SCHEMA, Features.GRID_RULE_SCHEMA, Features.GRID_CARD_CAPABILITY, ...format17Capabilities, Features.ROOM_CAPABILITY, Features.ROOM_HISTORY_CAPABILITY, Features.ROOM_DISPLAY_CAPABILITY, Features.ROOM_CANDIDATE_CAPABILITY, EVIDENCE_CAPABILITY, EVIDENCE_V2_CAPABILITY, SCENARIO_CAPABILITY, CASE_CAPABILITY, RECONSTRUCTION_CAPABILITY])];
  function validateManifestCapabilities(capabilities) {
    // /1 and /2 share one active grid-draft kind; capacity follows the finite registry.
    if (!Array.isArray(capabilities) || capabilities.length > manifestCapabilities.length || new Set(capabilities).size !== capabilities.length ||
        capabilities.includes(Features.GRID_SCHEMA) && capabilities.includes(Features.GRID_RULE_SCHEMA) && !capabilities.includes(Features.GRID_DRAFTS_SCHEMA) ||
        capabilities.some(capability => !manifestCapabilities.includes(capability)))
      fail("專案需要尚未支援的能力。");
    return capabilities;
  }
  function readerCapabilitiesWithBoundaryPair(boundaryPairNative) {
    return (nativeCapabilities,nativeProfiles,manifest,scene,recordProfile,options,panelFillReader) =>
      readerCapabilities(nativeCapabilities,nativeProfiles,manifest,scene,recordProfile,options,panelFillReader,boundaryPairNative);
  }
  function readerCapabilities(nativeCapabilities,nativeProfiles=[],manifest=null,scene=null,recordProfile=null,options={},panelFillReader=null,boundaryPairNative=null) {
    // Keep K1 options and #355's explicit scoped reader overload separate
    // from R06's finite native-profile list. Neither object is a profile list.
    if(arguments.length<=2 && keys(nativeProfiles,[],['cutting'])) {
      options=nativeProfiles;nativeProfiles=[];
    } else if(arguments.length<=2 && object(nativeProfiles) &&
              (Object.hasOwn(nativeProfiles,'schema')||Object.hasOwn(nativeProfiles,'supportedRecords'))) {
      panelFillReader=nativeProfiles;nativeProfiles=[];
    }
    if(panelFillReader!==null && (!keys(panelFillReader,['schema','capability','supportedRecords','complete'])||
       panelFillReader.schema!=='panel-fill-definition-reader/1'||panelFillReader.capability!==PANEL_FILL_CAPABILITY||panelFillReader.complete!==false||
       !Array.isArray(panelFillReader.supportedRecords)||panelFillReader.supportedRecords.length!==3||
       !['finish-surface','panel-fill','derived-placement'].every(record=>panelFillReader.supportedRecords.includes(record))))
      fail('完成面與鋪排的定義閱讀能力不相容。');
    if(!keys(options,[],['cutting']) || Object.hasOwn(options,'cutting')&&typeof options.cutting!=='boolean')
      fail('專案讀取能力選項不合法。');
    const cutting=options.cutting===true;
    const shared=format17Capabilities.filter(capability=>capability!==CUTTING_CAPABILITY||cutting);
    // A bare full capability is not a scoped definition-reader credential.
    // nativeReaderCapabilities itself still preserves every finite scene kind.
    const supported=nativeReaderCapabilities(nativeCapabilities).filter(c=>c!==PANEL_FILL_CAPABILITY&&c!==BOUNDARY_PAIR_CAPABILITY);
    if(boundaryPairNative!==null&&boundaryPairNative!==undefined){
      if(!keys(boundaryPairNative,['schema','capability','complete','supported','memberDimensionSources','unsupported'])||
         boundaryPairNative.schema!=='boundary-pair-native/1'||boundaryPairNative.capability!==BOUNDARY_PAIR_CAPABILITY||boundaryPairNative.complete!==false||
         JSON.stringify(boundaryPairNative.memberDimensionSources)!=='["literal"]'||
         !Array.isArray(boundaryPairNative.supported)||!['scene-package','joint-evaluation','preview-confirm-cancel','group-delete','dump-load-undo-redo','host-app-literal-entry'].every(kind=>boundaryPairNative.supported.includes(kind))||
         !Array.isArray(boundaryPairNative.unsupported)||!['engineering-dimension-source','parameter-dimension-source'].every(kind=>boundaryPairNative.unsupported.includes(kind)))
        fail('互頂組的有限原生閱讀能力不相容。');
      if(typeof scene==='string'&&[BOUNDARY_PAIR_FORMAT,PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest?.format)&&boundaryPairRecords(scene).length)
        supported.push(BOUNDARY_PAIR_CAPABILITY);
    }
    // A repeat archive must still prove R06's finite native host profile. The
    // standalone PF definition-reader credential cannot replace that proof.
    const repeatHost=[BAY_REPEAT_FORMAT,PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest?.format)&&typeof scene==='string'&&hasRepeatDefinitions(manifest,scene);
    if(panelFillReader!==null && !repeatHost && [ENGINEERING_CAPABILITY,PARAMETER_CAPABILITY].every(c=>supported.includes(c)))
      supported.push(PANEL_FILL_CAPABILITY);
    if(!Array.isArray(nativeProfiles)||nativeProfiles.length>43||new Set(nativeProfiles).size!==nativeProfiles.length||nativeProfiles.some(c=>!str(c,100)||!c.length))fail('服務原生子能力清單不合法。');
    // This H reader owns only R06's /19 host-definition replay scope. The
    // existing native profile supports finish-surface/panel-fill/derived-placement;
    // it does not advertise the complete panel-fill UI/actions capability.
    if(repeatHost&&
       nativeProfiles.includes('panel-fill-native/1')&&
       recordProfile?.ok===true&&recordProfile.schema==='panel-fill-native/1'&&recordProfile.capability===PANEL_FILL_CAPABILITY&&recordProfile.complete===false&&
       Array.isArray(recordProfile.supportedRecords)&&recordProfile.supportedRecords.length===3&&
       ['finish-surface','panel-fill','derived-placement'].every(record=>recordProfile.supportedRecords.includes(record))&&
       [ENGINEERING_CAPABILITY,PARAMETER_CAPABILITY].every(c=>supported.includes(c))&&!supported.includes(PANEL_FILL_CAPABILITY))
      supported.push(PANEL_FILL_CAPABILITY);
    return [...supported, Features.Framing.CAPABILITY, Features.GRID_SCHEMA, Features.GRID_RULE_SCHEMA, Features.GRID_CARD_CAPABILITY, ...shared, Features.ROOM_CAPABILITY, Features.ROOM_HISTORY_CAPABILITY, Features.ROOM_DISPLAY_CAPABILITY, Features.ROOM_CANDIDATE_CAPABILITY, EVIDENCE_CAPABILITY, EVIDENCE_V2_CAPABILITY, SCENARIO_CAPABILITY, CASE_CAPABILITY, RECONSTRUCTION_CAPABILITY, ...carrierReaderCapabilities(), ...SPACE_FINISH_CAPABILITIES];
  }
  function projectCapabilities(manifest, scene) {
    if (!capabilityScope) return scopedCapabilities(() => projectCapabilities(manifest, scene));
    const scenes = capabilityScope.get(manifest) || capabilityScope.set(manifest, new Map()).get(manifest);
    if (!scenes.has(scene)) scenes.set(scene, requiredCapabilities(manifest, scene));
    return [...scenes.get(scene)];
  }
  function requiredCapabilities(manifest, scene) {
    const required = new Set([...(manifest.requiredCapabilities || []), ...sceneCapabilities(scene)]);
    if (hasProfileRunModels(manifest)) required.add(SECTION_CAPABILITY);
    if (hasCarrierModels(manifest)) for (const capability of MODEL_CARRIER_CAPABILITIES) required.add(capability);
    if (manifest.scenarioCatalog) required.add(SCENARIO_CAPABILITY);
    if (hasReconstructionData(manifest)) required.add(RECONSTRUCTION_CAPABILITY);
    if(manifest.scenarioCatalog?.scenarios.some(s=>projectCapabilities(s.snapshot.projectManifest,s.snapshot.worldScene).includes(Features.Framing.CAPABILITY)))required.add(Features.Framing.CAPABILITY);
    if(manifest.scenarioCatalog?.scenarios.some(s=>projectCapabilities(s.snapshot.projectManifest,s.snapshot.worldScene).includes(SpaceFinish.CAPABILITY)))required.add(SpaceFinish.CAPABILITY);
    if (manifest.scenarioCatalog?.scenarios.some(s => projectCapabilities(s.snapshot.projectManifest, s.snapshot.worldScene).includes(PANEL_FILL_CAPABILITY)))
      for (const capability of [PANEL_FILL_CAPABILITY, ENGINEERING_CAPABILITY, PARAMETER_CAPABILITY]) required.add(capability);
    for(const scenario of manifest.scenarioCatalog?.scenarios||[])for(const capability of projectCapabilities(scenario.snapshot.projectManifest,scenario.snapshot.worldScene))if(format17Capabilities.includes(capability))required.add(capability);
    if(manifest.scenarioCatalog?.scenarios.some(s=>projectCapabilities(s.snapshot.projectManifest,s.snapshot.worldScene).includes(Features.GRID_CARD_CAPABILITY)))required.add(Features.GRID_CARD_CAPABILITY);
    if(manifest.scenarioCatalog?.scenarios.some(s=>projectCapabilities(s.snapshot.projectManifest,s.snapshot.worldScene).includes(CARD_CAPABILITY))){required.add(CARD_CAPABILITY);required.add(PARAMETER_CAPABILITY);}
    if(manifest.scenarioCatalog?.scenarios.some(s=>projectCapabilities(s.snapshot.projectManifest,s.snapshot.worldScene).includes(BAY_REPEAT_CAPABILITY))){required.add(BAY_REPEAT_CAPABILITY);required.add(GENERATION_CAPABILITY);}
    if (manifest.scenarioCatalog?.scenarios.some(s => sceneCapabilities(s.snapshot.worldScene).includes(SECTION_CAPABILITY))) required.add(SECTION_CAPABILITY);
    if (manifest.scenarioCatalog?.scenarios.some(s => projectCapabilities(s.snapshot.projectManifest,s.snapshot.worldScene).includes(SUBDIVISION_V2_CAPABILITY))) required.add(SUBDIVISION_V2_CAPABILITY);
    if (hasCaseData(manifest)) required.add(CASE_CAPABILITY);
    if (Object.hasOwn(manifest, "featureAttachments")) for (const capability of Features.capabilities(manifest.featureAttachments)) required.add(capability);
    if (manifest.assemblyDrafts?.records?.length) required.add(ASSEMBLY_CAPABILITY);
    if (manifest.assemblyDrafts?.records?.some(r=>r.kind==="instance")) required.add(GENERATION_CAPABILITY);
    if (manifest.assemblyDrafts?.records?.some(r=>r.kind==="instance"&&r.data?.layout==='bay-repeat')) required.add(BAY_REPEAT_CAPABILITY);
    for (const model of manifest.models || []) {
      for (const c of sceneCapabilities(model.input?.base_scene || "")) required.add(c);
      for (const pkg of Object.values(model.result || {})) {
        for (const c of pkg?.manifest?.capabilities || []) if (c !== IDENTITY_CAPABILITY && SCENE_CAPABILITIES.includes(c)) required.add(c);
        for (const c of sceneCapabilities(pkg?.definitions?.base_scene || "")) required.add(c);
      }
    }
    return [...required].sort();
  }
  function validateEngineeringScene(manifest, scene) {
    // I63c（公理層.md:1949、:1961）：房間高度、RC 柱、RC 樑同屬一份附件與一項同名能力。
    const reconstruction = hasReconstructionData(manifest);
    if (reconstruction !== !!manifest.requiredCapabilities?.includes(RECONSTRUCTION_CAPABILITY) ||
        reconstruction && manifest.format !== RECONSTRUCTION_FORMAT ||
        manifest.format === RECONSTRUCTION_FORMAT && !reconstruction)
      fail("補資料使用第 21 版並保留補資料能力。");
    const profileModels = hasProfileRunModels(manifest), carrierModels = hasCarrierModels(manifest);
    if (carrierModels && ![PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format) ||
        MODEL_CARRIER_CAPABILITIES.some(capability => !!manifest.requiredCapabilities?.includes(capability) !== carrierModels))
      fail("永久載體資料須使用第 20 或 21 版格式並保留兩項專案能力。");
    if (profileModels && (![PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format) || !manifest.requiredCapabilities?.includes(SECTION_CAPABILITY)) ||
        manifest.format === PROFILE_RUN_FORMAT && !profileModels && !carrierModels)
      fail("含拉伸件的空間模型須使用第 20 版格式並保留 section-profile/1 能力。");
    if ((hasCaseData(manifest) || manifest.requiredCapabilities?.includes(CASE_CAPABILITY)) && (![CASE_FORMAT,SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format) || !hasCaseData(manifest) || !manifest.requiredCapabilities?.includes(CASE_CAPABILITY)) || manifest.format===CASE_FORMAT && !hasCaseData(manifest))
      fail("規則案例須使用第 15 版格式並保留對應附件與能力。");
    if (manifest.format===SCENARIO_FORMAT && (!manifest.scenarioCatalog || !manifest.requiredCapabilities?.includes(SCENARIO_CAPABILITY)) ||
        (manifest.scenarioCatalog || manifest.requiredCapabilities?.includes(SCENARIO_CAPABILITY)) && ![SCENARIO_FORMAT,CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format))
      fail("候選方案須使用第 14 版格式並保留完整目錄與能力。");
    const evidence = manifest.featureAttachments && Features.evidenceLinks(manifest.featureAttachments);
    const evidenceDeclared = !!(manifest.requiredCapabilities?.includes(EVIDENCE_CAPABILITY) || manifest.requiredCapabilities?.includes(EVIDENCE_V2_CAPABILITY));
    if (manifest.format === EVIDENCE_FORMAT && (!evidence || !evidenceDeclared) ||
        (evidence || evidenceDeclared) && ![EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format))
      fail("證據連結須使用第 12 版格式並保留對應附件與能力。");
    const needed = projectCapabilities({...manifest, requiredCapabilities: []}, scene ?? "");
    if(needed.includes(Features.GRID_CARD_CAPABILITY)!==!!manifest.requiredCapabilities?.includes(Features.GRID_CARD_CAPABILITY))fail("整卡原始草稿與 grid-card-draft/1 能力宣告不一致。");
    const card = scene === null ? manifest.requiredCapabilities?.includes(CARD_CAPABILITY) : needed.includes(CARD_CAPABILITY);
    if(card && (![CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format) || !manifest.requiredCapabilities?.includes(CARD_CAPABILITY)) || manifest.format === CARD_FORMAT && !card) fail("整卡資料須使用第 18 版格式並保留 grid-card-reference/1 能力。");
    const repeat = needed.includes(BAY_REPEAT_CAPABILITY) || scene===null && manifest.requiredCapabilities?.includes(BAY_REPEAT_CAPABILITY);
    if((repeat || manifest.requiredCapabilities?.includes(BAY_REPEAT_CAPABILITY)) &&
      (!repeat || ![BAY_REPEAT_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format) || !manifest.requiredCapabilities?.includes(BAY_REPEAT_CAPABILITY) || !manifest.requiredCapabilities?.includes(GENERATION_CAPABILITY)))
      fail("重複開間須使用第 19 版格式並保留 assembly-bay-repeat/1 與 assembly-timber-generation/1 能力。");
    const hasRoomCandidate = !!manifest.featureAttachments?.records?.some(record => record.kind === Features.ROOM_CANDIDATE_KIND);
    const declaresRoomCandidate = !!manifest.requiredCapabilities?.includes(Features.ROOM_CANDIDATE_CAPABILITY);
    if (hasRoomCandidate !== declaresRoomCandidate || hasRoomCandidate && ![ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format))
      fail("房間候選草稿須使用第 19 版格式並保留 room-candidate-drafts/1 能力。");
    const hasFraming = !!manifest.featureAttachments?.records?.some(record=>record.kind===Features.Framing.KIND)||
      !!manifest.scenarioCatalog?.scenarios.some(s=>projectCapabilities(s.snapshot.projectManifest,s.snapshot.worldScene).includes(Features.Framing.CAPABILITY));
    if(hasFraming!==!!manifest.requiredCapabilities?.includes(Features.Framing.CAPABILITY)||hasFraming&&![ROOM_CANDIDATE_FORMAT,PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format))
      fail('模板配方須使用第 19 版格式並保留 framing-template-recipes/1 能力。');
    const hasSpaceFinish = !!manifest.featureAttachments?.records?.some(record=>record.kind===SpaceFinish.KIND)||
      !!manifest.scenarioCatalog?.scenarios.some(s=>projectCapabilities(s.snapshot.projectManifest,s.snapshot.worldScene).includes(SpaceFinish.CAPABILITY));
    if(hasSpaceFinish!==!!manifest.requiredCapabilities?.includes(SpaceFinish.CAPABILITY)||hasSpaceFinish&&![ROOM_CANDIDATE_FORMAT,PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format))
      fail('空間面取值說明須使用第 19 版以上格式並保留 saved-space-finish-copy/1 能力。');
    const panelFill=scene===null?manifest.requiredCapabilities?.includes(PANEL_FILL_CAPABILITY):needed.includes(PANEL_FILL_CAPABILITY);
    const boundaryPair=scene===null?manifest.requiredCapabilities?.includes(BOUNDARY_PAIR_CAPABILITY):needed.includes(BOUNDARY_PAIR_CAPABILITY);
    if((boundaryPair||manifest.requiredCapabilities?.includes(BOUNDARY_PAIR_CAPABILITY))&&
       (!boundaryPair||![BOUNDARY_PAIR_FORMAT,PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format)||!manifest.requiredCapabilities?.includes(BOUNDARY_PAIR_CAPABILITY)||scene!==null&&!boundaryPairRecords(scene).length))
      fail('互頂組須使用第 19 版格式並保留完整組定義及 boundary-pair/1 能力。');
    if(manifest.format===BAY_REPEAT_FORMAT&&!repeat&&!hasRoomCandidate&&!panelFill&&!hasFraming&&!hasSpaceFinish)
      if(!boundaryPair)fail("第 19 版格式缺少重複開間、房間候選草稿、完成面鋪排或互頂組的對應資料及能力。");
    if((panelFill||manifest.requiredCapabilities?.includes(PANEL_FILL_CAPABILITY))&&
       (!panelFill||![PANEL_FILL_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format)||
        scene!==null&&(!hasPanelFillDefinitions(manifest,scene)||repeat&&!hasRepeatDefinitions(manifest,scene))||
        ![PANEL_FILL_CAPABILITY,ENGINEERING_CAPABILITY,PARAMETER_CAPABILITY].every(c=>manifest.requiredCapabilities?.includes(c))))
      fail("衍生承載面須使用第 19 版格式並保留定義與完整來源能力；宣告重複開間時仍須保留其來源或草稿。");
    if ((needed.includes(Features.GRID_DRAFTS_SCHEMA) || manifest.requiredCapabilities?.includes(Features.GRID_DRAFTS_SCHEMA)) &&
        (!needed.includes(Features.GRID_DRAFTS_SCHEMA) || !manifest.requiredCapabilities?.includes(Features.GRID_DRAFTS_SCHEMA))) fail("草稿集合須使用第 17 版格式並保留集合附件及能力。");
    if((needed.some(capability=>format17Capabilities.includes(capability))||manifest.requiredCapabilities?.some(capability=>format17Capabilities.includes(capability)))&&![GRID_DRAFTS_FORMAT,CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format))fail("第 17 版附件不可降版。");
    if(manifest.format===GRID_DRAFTS_FORMAT&&!needed.some(capability=>format17Capabilities.includes(capability)))fail("第 17 版格式缺少對應附件及能力。");
    for(const capability of format17Capabilities)if(needed.includes(capability)!==!!manifest.requiredCapabilities?.includes(capability))fail("第 17 版附件與功能能力不一致。");
    const sections = scene === null ? manifest.requiredCapabilities?.includes(SECTION_CAPABILITY) : needed.includes(SECTION_CAPABILITY);
    if ((sections || manifest.requiredCapabilities?.includes(SECTION_CAPABILITY)) && ![SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format) || manifest.format === SECTION_FORMAT && (!sections || !manifest.requiredCapabilities?.includes(SECTION_CAPABILITY))) fail("斷面資料須使用第 16 版格式並保留 section-profile/1 能力。");
    if (manifest.format === GRID_RULE_FORMAT && (!needed.includes(Features.GRID_RULE_SCHEMA) || !manifest.requiredCapabilities?.includes(Features.GRID_RULE_SCHEMA)) ||
        (needed.includes(Features.GRID_RULE_SCHEMA) || manifest.requiredCapabilities?.includes(Features.GRID_RULE_SCHEMA)) && ![GRID_RULE_FORMAT,SCENARIO_FORMAT,CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format))
      fail("來源規則原始草稿須使用第 13 版格式並保留對應附件與能力。");
    if (manifest.requiredCapabilities?.includes(Features.GRID_RULE_SCHEMA) && !needed.includes(Features.GRID_RULE_SCHEMA))
      fail("來源規則草稿能力缺少對應附件。");
    if (manifest.format === FEATURE_FORMAT && !manifest.featureAttachments?.records.length) fail("第 10 版專案缺少功能附件。");
    if (manifest.requiredCapabilities?.includes(Features.GRID_SCHEMA) && !needed.includes(Features.GRID_SCHEMA)) fail("網格草稿能力缺少對應附件。");
    if (manifest.requiredCapabilities?.includes(Features.ROOM_CAPABILITY) && !Features.sourceRooms(manifest.featureAttachments || {schema:Features.SCHEMA,records:[]})) fail("房間來源能力缺少對應附件。");
    if (manifest.requiredCapabilities?.includes(Features.ROOM_HISTORY_CAPABILITY) && !needed.includes(Features.ROOM_HISTORY_CAPABILITY)) fail("來源歷史能力缺少對應附件。");
    if (manifest.requiredCapabilities?.includes(Features.ROOM_DISPLAY_CAPABILITY) && !needed.includes(Features.ROOM_DISPLAY_CAPABILITY)) fail("逐房顯示能力缺少對應附件。");
    if(manifest.format===GENERATION_FORMAT&&!manifest.requiredCapabilities?.includes(GENERATION_CAPABILITY))fail("第 8 版專案缺少組構生成能力。");
    if (manifest.format === SUBDIVISION_FORMAT && !manifest.requiredCapabilities?.some(isSubdivisionCapability)) fail("第 11 版專案缺少來源子規則能力。");
    if ((needed.some(isSubdivisionCapability) || manifest.requiredCapabilities?.some(isSubdivisionCapability)) && ![SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format))
      fail("來源子規則須使用第 11 版格式並保留所需能力。");
    // Identity is declared by the complete scene, including legacy containers.
    // Manifest engineering capabilities still govern every engineering feature.
    if (needed.some(c => c !== IDENTITY_CAPABILITY && !manifest.requiredCapabilities?.includes(c)) ||
        (needed.some(capability => [Features.GRID_SCHEMA, Features.GRID_RULE_SCHEMA, Features.GRID_DRAFTS_SCHEMA, Features.ROOM_CAPABILITY, Features.ROOM_HISTORY_CAPABILITY, Features.ROOM_DISPLAY_CAPABILITY, Features.ROOM_CANDIDATE_CAPABILITY, EVIDENCE_CAPABILITY, EVIDENCE_V2_CAPABILITY, SCENARIO_CAPABILITY, CASE_CAPABILITY].includes(capability)) && ![FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format)) ||
        (needed.includes(PARAMETER_CAPABILITY) && ![PARAMETER_FORMAT, ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format)) ||
        (needed.includes(ASSEMBLY_CAPABILITY) && ![ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format)) ||
        (needed.includes(GENERATION_CAPABILITY) && ![GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format)) ||
        (needed.some(c => c !== IDENTITY_CAPABILITY) && ![ENGINEERING_FORMAT, PARAMETER_FORMAT, ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format)))
      fail("含參數的專案必須使用第 6 版，含工程來源須使用第 5 版以上，並保留所需能力。");
  }
  // Bound and reject non-JSON values before cloning: JSON.stringify otherwise hides NaN.
  function jsonData(value) {
    let count = 0;
    function visit(v, depth) {
      if (++count > 600000 || depth > 64) fail("空間模型資料過大或巢狀過深。");
      if (v === null || typeof v === "boolean") return;
      if (typeof v === "number" && Number.isFinite(v)) return;
      if (typeof v === "string" && v.length <= MAX_MANIFEST) return;
      if (Array.isArray(v)) { for (const item of v) visit(item, depth + 1); return; }
      if (object(v) && [Object.prototype, null].includes(Object.getPrototypeOf(v))) {
        for (const [k, item] of Object.entries(v)) {
          if (["__proto__", "constructor", "prototype"].includes(k) || k.length > 200) fail("空間模型欄位不合法。");
          visit(item, depth + 1);
        }
        return;
      }
      fail("空間模型必須是完整且有限的 JSON 資料。");
    }
    visit(value, 0);
    if (new TextEncoder().encode(JSON.stringify(value)).length > MAX_MANIFEST) fail("空間模型資料超過 8 MB。");
  }
  function validateModelPackage(p, {profileRuns = false} = {}) {
    if (!keys(p, ["manifest", "definitions", "request", "derived", "diagnostics"], ["presentation"])) fail("空間模型套件欄位不合法。");
    const m = p.manifest;
    if (!keys(m, ["schema", "profile", "axiom_revision", "axiom_sha256", "generator", "capabilities", "units", "coordinate_system", "source_sha256", "geometry_sha256"]) ||
        m.schema !== "geometry-model-package/1" || m.profile !== "orthogonal-model/1" || m.units !== "mm" ||
        !str(m.axiom_revision, 100) || !hashRE.test(m.axiom_sha256) || !hashRE.test(m.source_sha256) || !hashRE.test(m.geometry_sha256) ||
        !keys(m.generator, ["name", "version"]) || !str(m.generator.name, 200) || !m.generator.name.trim() || !str(m.generator.version, 100) || !m.generator.version.trim() ||
        !keys(m.coordinate_system, ["handedness", "up"]) || m.coordinate_system.handedness !== "right" || m.coordinate_system.up !== "+Z" ||
        !Array.isArray(m.capabilities) || m.capabilities.length > 42 || !m.capabilities.every(c => str(c, 100))) fail("空間模型版本或座標資訊不合法。");
    if (!keys(p.definitions, ["base_scene", "extensions"]) || !str(p.definitions.base_scene, MAX_MANIFEST) ||
        !Array.isArray(p.definitions.extensions) || p.definitions.extensions.length > 512 || !p.definitions.extensions.every(object)) fail("空間模型定義不合法。");
    if (m.capabilities.some(isSubdivisionCapability) || sceneCapabilities(p.definitions.base_scene).some(isSubdivisionCapability))
      fail("模型 adapter 尚未支援來源子規則能力，未變更目前專案。");
    if (m.capabilities.includes(BAY_REPEAT_CAPABILITY) || sceneCapabilities(p.definitions.base_scene).includes(BAY_REPEAT_CAPABILITY))
      fail("模型 adapter 尚未支援重複開間所有權，未變更目前專案。");
    if (sceneCapabilities(p.definitions.base_scene).some(c => c !== IDENTITY_CAPABILITY && !m.capabilities.includes(c)))
      fail("空間模型缺少工程來源能力宣告。");
    const req = p.request;
    if (!keys(req, ["roots", "role", "target"], ["allow_partial"]) || !Array.isArray(req.roots) || !req.roots.length || req.roots.length > 512 ||
        !req.roots.every(r => keys(r, ["kind", "id"]) && str(r.kind, 100) && uint(r.id)) ||
        !["geometry", "enclosure", "clearance"].includes(req.role) || !["surface-set", "solid-set"].includes(req.target) ||
        (Object.hasOwn(req, "allow_partial") && typeof req.allow_partial !== "boolean")) fail("空間模型請求不合法。");
    if (!keys(p.derived, ["status", "objects"]) || !["COMPLETE", "EMPTY", "INCOMPLETE"].includes(p.derived.status) ||
        !Array.isArray(p.derived.objects) || p.derived.objects.length > 10000 || !Array.isArray(p.diagnostics) || p.diagnostics.length > 10000) fail("空間模型結果不合法。");
    for (const mesh of p.derived.objects) {
      if (!keys(mesh, ["root", "member_path", "role", "status", "representation", "closure", "component", "vertices_mm", "triangles", "face_sources", "boundary_shells", "volume_mm3", ...(profileRuns ? ["section_profile"] : [])]) ||
          !keys(mesh.root, ["kind", "id"]) || !str(mesh.root.kind, 100) || !uint(mesh.root.id) ||
          !Array.isArray(mesh.member_path) || !mesh.member_path.every(uint) || !(profileRuns ? ["geometry", "reference"] : ["geometry", "enclosure", "clearance"]).includes(mesh.role) ||
          !["COMPLETE", "EMPTY"].includes(mesh.status) || mesh.representation !== "mesh" || !["open", "closed", "empty"].includes(mesh.closure) ||
          !(mesh.component === null || uint(mesh.component)) || !Array.isArray(mesh.vertices_mm) || mesh.vertices_mm.length > 200000 ||
          !mesh.vertices_mm.every(v => Array.isArray(v) && v.length === 3 && v.every(n => finite(n, -1e8, 1e8))) ||
          !Array.isArray(mesh.triangles) || mesh.triangles.length > 200000 ||
          !mesh.triangles.every(t => Array.isArray(t) && t.length === 3 && t.every(n => uint(n) && n < mesh.vertices_mm.length)) ||
          !Array.isArray(mesh.face_sources) || mesh.face_sources.length !== mesh.triangles.length || !mesh.face_sources.every(Array.isArray) ||
          !Array.isArray(mesh.boundary_shells) || !(mesh.volume_mm3 === null || (str(mesh.volume_mm3, 100) && /^\d+$/.test(mesh.volume_mm3)))) fail("空間模型網格不合法。");
    }
    return p;
  }
  function validateProfileRunModel(record) {
    const {input, source, result} = record, pkg = result.profile_runs, refs = input.profile_runs;
    const snapshot = result.source_snapshot;
    if (!keys(snapshot, ["schema", "input_sha256", "canonical_scene"]) ||
        snapshot.schema !== "geometry-space-source/1" || !hashRE.test(snapshot.input_sha256) ||
        !str(snapshot.canonical_scene, MAX_MANIFEST) || !snapshot.canonical_scene.endsWith("\n") ||
        snapshot.canonical_scene.includes("\r")) fail("拉伸件模型缺少原生來源快照收據。");
    if (input.mode !== "plan" || !Array.isArray(refs) || !refs.length || refs.length > 512 ||
        !refs.every(ref => keys(ref, ["kind", "id"]) && ref.kind === "profile-run" && uint(ref.id)) ||
        new Set(refs.map(ref => ref.id)).size !== refs.length)
      fail("納入拉伸件必須是非空、無重複的明確拉伸件引用；不納入請省略此欄。");
    if (source.placement_id !== input.placement_id || source.scene_hash !== result.source_sha256 ||
        result.summary.source_placement !== input.placement_id)
      fail("拉伸件模型與來源快照不一致。");
    const sourceRefs = sceneProjectionRefs(input.base_scene), placed = sourceRefs.placements.get(input.placement_id);
    if (!placed?.horizontal || (source.boundary_id === null ? !placed.embedded :
        !positiveId(source.boundary_id) || placed.embedded || placed.bid !== source.boundary_id || !sourceRefs.boundaries.has(source.boundary_id)))
      fail("拉伸件來源邊界或內含矩形與保存放置面不一致。");
    validateModelPackage(pkg, {profileRuns:true});
    const sorted = refs.map(ref => ref.id).sort((a,b) => a-b), ids = new Set(sorted), request = pkg.request;
    if (request.role !== "geometry" || request.target !== "solid-set" || request.allow_partial !== false ||
        request.roots.length !== sorted.length || request.roots.some((ref,index) => ref.kind !== "profile-run" || ref.id !== sorted[index]) ||
        pkg.definitions.base_scene !== snapshot.canonical_scene || pkg.definitions.extensions.length || pkg.derived.status !== "COMPLETE" ||
        !pkg.manifest.capabilities.includes(SECTION_CAPABILITY))
      fail("拉伸件套件須完整輸出同一來源快照的明選清單，並保留原生能力。");
    if (result.timbers && result.timbers.definitions.base_scene !== snapshot.canonical_scene)
      fail("角材與拉伸件須使用同一來源快照。");
    // Native canonicalization reorders generated boundaries and placements.
    // Compare complete native lines, never normalize or strip the raw input.
    // The I31 native replay additionally rebuilds all definitions and geometry.
    const sourceLines = snapshot.canonical_scene.split("\n").filter(Boolean);
    for (const key of ["space", "volume", "clearance", "walls"]) if (result[key]) {
      const counts = new Map();
      for (const line of result[key].definitions.base_scene.split("\n")) counts.set(line, (counts.get(line) || 0) + 1);
      if (sourceLines.some(line => counts.get(line) !== 1)) fail("全部交換包須保留同一來源快照的完整定義。");
    }
    const envelopes = new Map(sorted.map(id => [id,0])), members = new Set(), profileIds = new Map();
    let volume = 0n;
    const integerPoint = point => Array.isArray(point) && point.length === 3 && point.every(n => Number.isSafeInteger(n) && finite(n,-1e8,1e8));
    const decimal = value => typeof value === "string" && value.length <= 100 && /^(0|[1-9]\d*)$/.test(value);
    for (const mesh of pkg.derived.objects) {
      const details = mesh.section_profile, run = mesh.root.id;
      if (mesh.root.kind !== "profile-run" || !ids.has(run) || mesh.status !== "COMPLETE" || mesh.closure !== "closed" ||
          !mesh.triangles.length || !mesh.vertices_mm.length || !mesh.vertices_mm.every(integerPoint) ||
          !keys(details,["run_id","profile_id","member_id","kind","coordinate_space","dimensions_mm","orientation","bounds_mm","material_volume_mm3"]) ||
          details.run_id !== run || !uint(details.profile_id) || details.coordinate_space !== "world" ||
          !decimal(details.material_volume_mm3) || !decimal(mesh.volume_mm3) || BigInt(mesh.volume_mm3) <= 0n ||
          !Array.isArray(details.bounds_mm) || details.bounds_mm.length !== 2 || !details.bounds_mm.every(integerPoint))
        fail("拉伸件網格須具有完整世界座標、精確材料量及原生身分。");
      if (profileIds.has(run) && profileIds.get(run) !== details.profile_id) fail("同一拉伸件的斷面身分不一致。");
      profileIds.set(run,details.profile_id);
      for (let axis=0; axis<3; axis++) {
        let low=Infinity,high=-Infinity;
        for (const point of mesh.vertices_mm) {low=Math.min(low,point[axis]);high=Math.max(high,point[axis]);}
        if (details.bounds_mm[0][axis] !== low || details.bounds_mm[1][axis] !== high) fail("拉伸件的世界範圍與網格不一致。");
      }
      const envelope = mesh.role === "reference";
      if (envelope) {
        if (details.kind !== "envelope" || details.member_id !== null || mesh.member_path.length ||
            details.dimensions_mm !== null || details.orientation !== null || details.material_volume_mm3 !== "0")
          fail("拉伸件包絡只能是零材料量的參考。");
        envelopes.set(run,envelopes.get(run)+1);
      } else {
        const dimensions=details.dimensions_mm, memberKey=run+":"+details.member_id;
        if (!uint(details.member_id) || members.has(memberKey) || mesh.member_path.length !== 1 || mesh.member_path[0] !== details.member_id ||
            !["timber","panel"].includes(details.kind) ||
            !(details.kind === "timber" ? ["A-u","A-v"] : ["thickness-u","thickness-v"]).includes(details.orientation) ||
            !Array.isArray(dimensions) || dimensions.length !== 3 || !dimensions.every(n => Number.isSafeInteger(n) && finite(n,1,1e8)))
          fail("拉伸件構件的身分、方向或三維尺寸不合法。");
        const amount=dimensions.reduce((total,n) => total*BigInt(n),1n);
        if (details.material_volume_mm3 !== amount.toString() || mesh.volume_mm3 !== amount.toString())
          fail("拉伸件材料量須等於構件三維尺寸的精確乘積。");
        members.add(memberKey);volume+=amount;
      }
      for (const face of mesh.face_sources) {
        if (!face.length || face.some(ref => !keys(ref,["origin","feature","placement_id","boundary_id","loop_index","edge_index","operation_path","role","normal_sign"]) ||
            !keys(ref.origin,["kind","id"]) || ref.origin.kind !== "profile-run" || ref.origin.id !== run ||
            ref.placement_id !== null || ref.boundary_id !== null || !["bottom_cap","top_cap","outer_side"].includes(ref.feature) ||
            !Number.isSafeInteger(ref.loop_index) || !Number.isSafeInteger(ref.edge_index) ||
            !Array.isArray(ref.operation_path) || ref.operation_path.length !== 2 ||
            ref.operation_path[0] !== (envelope ? "profile" : "members") ||
            ref.operation_path[1] !== String(envelope ? details.profile_id : details.member_id) ||
            ref.role !== (envelope ? "reference" : "boundary") || ![1,-1].includes(ref.normal_sign)))
          fail("拉伸件網格來源與構件或參考包絡不一致。");
      }
    }
    if ([...envelopes.values()].some(count => count !== 1) || result.summary.profile_run_count !== ids.size ||
        result.summary.profile_member_count !== members.size || result.summary.profile_material_volume_mm3 !== volume.toString() ||
        result.summary.profile_overlap_checked !== false)
      fail("拉伸件清單、構件數、材料量或未扣重疊註記不一致。");
  }
  function timberSnapshotHosts(input, source, pkg) {
    if (!/^\s*derived-placement\s/m.test(input.base_scene)) return null;
    if (pkg.manifest.generator.name !== "geometry-axiom-space-panel-fill" ||
        !pkg.manifest.capabilities.includes(PANEL_FILL_CAPABILITY))
      fail("派生宿主的角材須使用明確支援此來源的產製器。");
    assertPanelFillDefinitions(input.base_scene, pkg.definitions.base_scene);
    // Read only typed declaration links, not UV coordinates or box geometry.
    // Native verify/replay remains responsible for every derived value. These
    // maps live within one validation call, so changed content cannot be stale.
    function links(scene) {
      const hosts=new Map(), fills=new Map(), finishes=new Map(), placed=new Map(), timbers=new Map();
      function put(map,id,value,replace=false) {
        if (!uint(id) || (!replace && map.has(id))) fail("角材來源定義重複或編號不合法。");
        map.set(id,value);
      }
      for (const raw of scene.replace(/\r\n/g,"\n").split("\n")) {
        const line=raw.split("#",1)[0].trim().replace(/\s+/g," ");
        let match=line.match(/^(derived-placement|panel-fill) (\d+) definition-hex ([0-9a-fA-F]+)$/);
        if (match) {
          let value;
          try {
            if (match[3].length % 2) throw new Error("hex");
            value=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(
              Uint8Array.from(match[3].match(/../g),byte=>parseInt(byte,16))));
          } catch (_) { fail("派生宿主或鋪排的來源定義無法讀取。"); }
          const field=match[1]==="derived-placement"?"fillId":"finishSurfaceId";
          if (!object(value) || value.id !== +match[2] || !uint(value[field]))
            fail("派生宿主與鋪排的來源編號不一致。");
          put(match[1]==="derived-placement"?hosts:fills,+match[2],value[field]);
          continue;
        }
        match=line.match(/^finish-surface (\d+) on boundary (\d+)(?: |$)/);
        if (match) {put(finishes,+match[1],+match[2]);continue;}
        match=line.match(/^place (\d+) on (\d+)(?: |$)/);
        if (match) {put(placed,+match[1],{host:+match[2],line},true);continue;}
        match=line.match(/^timber (\d+)(?: |$)/);
        if (match) put(timbers,+match[1],line,true);
      }
      return {hosts,fills,finishes,placed,timbers,ordinary:sceneProjectionRefs(scene).placements};
    }
    const before=links(input.base_scene),after=links(pkg.definitions.base_scene),result=new Map();
    for (const ref of input.timbers) {
      const a=before.placed.get(ref.id),b=after.placed.get(ref.id);
      // Native replay owns complete definitions and their canonical spelling;
      // this read-only link check preserves the selected timber's actual host.
      if (!a || !b || a.host!==b.host || !before.timbers.has(ref.id) || !after.timbers.has(ref.id))
        fail("角材宿主或來源定義與模型快照不一致。");
      if (a.host===input.placement_id && !before.hosts.has(a.host)) {
        result.set(ref.id,{placement:a.host,boundary:source.boundary_id});
        continue;
      }
      const fill=before.hosts.get(a.host),finish=before.fills.get(fill),boundary=before.finishes.get(finish);
      if (before.ordinary.has(a.host) || !before.hosts.has(a.host) || !before.fills.has(fill) ||
          !before.finishes.has(finish) || boundary!==source.boundary_id ||
          before.ordinary.get(input.placement_id)?.bid!==boundary)
        fail("角材派生宿主未沿鋪排與完成面連到所選來源邊界。");
      result.set(ref.id,{placement:a.host,boundary:null});
    }
    return result;
  }
  function validateTimberModel(record) {
    const {input, source, result} = record, pkg = result.timbers, refs = input.timbers;
    if (input.mode !== "plan" || !Array.isArray(refs) || !refs.length || refs.length > 512 ||
        !refs.every(ref => keys(ref, ["kind", "id"]) && ref.kind === "timber" && uint(ref.id)) ||
        new Set(refs.map(ref => ref.id)).size !== refs.length) fail("納入角材必須是非空、無重複的明確角材引用。");
    if (source.placement_id !== input.placement_id || !positiveId(source.boundary_id) || source.scene_hash !== result.source_sha256 ||
        result.summary.source_placement !== input.placement_id) fail("角材模型與來源放置面不一致。");
    validateModelPackage(pkg);
    const ids = new Set(refs.map(ref => ref.id)), request = pkg.request;
    if (request.role !== "geometry" || request.target !== "solid-set" || request.allow_partial !== false ||
        request.roots.length !== ids.size || request.roots.some(ref => ref.kind !== "timber" || !ids.has(ref.id)) ||
        new Set(request.roots.map(ref => ref.id)).size !== ids.size || pkg.definitions.extensions.length || pkg.derived.status !== "COMPLETE")
      fail("角材套件必須完整輸出所選角材的材料實體。");
    // These are original-scene timber roots, not generated walls or shell members.
    validateFaceProjectionRefs([{bid:source.boundary_id,placement_id:input.placement_id}], input.base_scene);
    validateFaceProjectionRefs([{bid:source.boundary_id,placement_id:input.placement_id}], pkg.definitions.base_scene);
    const snapshotHosts=timberSnapshotHosts(input,source,pkg);
    const present = new Set();
    let volume = 0n;
    for (const mesh of pkg.derived.objects) {
      if (mesh.root.kind !== "timber" || !ids.has(mesh.root.id) || present.has(mesh.root.id) || mesh.member_path.length ||
          mesh.role !== "geometry" || mesh.status !== "COMPLETE" || mesh.closure !== "closed" || !mesh.triangles.length ||
          mesh.volume_mm3 === null || BigInt(mesh.volume_mm3) <= 0n) fail("角材套件缺少完整實體，或含有未選取的角材。");
      present.add(mesh.root.id); volume += BigInt(mesh.volume_mm3);
      const host=snapshotHosts?.get(mesh.root.id) || {placement:input.placement_id,boundary:source.boundary_id};
      for (const face of mesh.face_sources) {
        if (!face.length || face.some(ref => !keys(ref, ["origin", "feature", "placement_id", "boundary_id", "loop_index", "edge_index", "operation_path", "role", "normal_sign"]) ||
            !keys(ref.origin, ["kind", "id"]) || ref.origin.kind !== "timber" || ref.origin.id !== mesh.root.id ||
            ref.placement_id !== host.placement || ref.boundary_id !== host.boundary || !str(ref.feature, 100) || !ref.feature ||
            ref.loop_index !== -1 || ref.edge_index !== -1 || !Array.isArray(ref.operation_path) || ref.operation_path.length ||
            ref.role !== "boundary" || ![1, -1].includes(ref.normal_sign))) fail("角材網格來源與所選角材或放置面不一致。");
      }
    }
    if (present.size !== ids.size || result.summary.timber_count !== ids.size || result.summary.timber_volume_mm3 !== volume.toString())
      fail("角材支數或材料體積與模型不一致。");
  }
  function modelIdentity() {
    if (typeof IdentityLedger !== "undefined" && IdentityLedger && typeof IdentityLedger.validateSourceIdentity === "function") return IdentityLedger;
    if (typeof module === "object" && module.exports) return require("./identity-ledger.js");
    fail("模型來源身分能力尚未載入。");
  }
  function validateSpaceModel(record) {
    jsonData(record);
    if (Object.hasOwn(record, "schema")) return modelCarriers().validate(record, validateSpaceModel);
    if (!keys(record, ["id", "name", "created_at", "source", "input", "result"], ["sourceIdentity"]) || !id(record.id) || !str(record.name, 200) || !record.name.trim() ||
        !str(record.created_at, 100) || !Number.isFinite(Date.parse(record.created_at))) fail("空間模型紀錄不合法。");
    const s = record.source, i = record.input, r = record.result;
    if (!keys(s, ["kind", "placement_id", "boundary_id", "scene_hash"], ["projection"]) || !["scene", "example"].includes(s.kind) ||
        ![s.placement_id, s.boundary_id].every(v => v === null || uint(v)) || !hashRE.test(s.scene_hash)) fail("空間模型來源不合法。");
    const withTimbers = Object.hasOwn(i || {}, "timbers"), withProfileRuns = Object.hasOwn(i || {}, "profile_runs");
    if (!keys(i, ["mode", "base_scene", "obstacles"], ["placement_id", "settings", "uses", "timbers", "profile_runs"]) || !["plan", "faces"].includes(i.mode) ||
        !str(i.base_scene, MAX_MANIFEST) || !Array.isArray(i.obstacles) || i.obstacles.length > 512 ||
        !i.obstacles.every(o => keys(o, ["kind", "id"]) && ["column", "beam"].includes(o.kind) && uint(o.id))) fail("空間模型輸入不合法。");
    const normalizedBase = String(i.base_scene).replace(/\r\n/g, "\n");
    if (modelIdentity().deidentifiedBase(normalizedBase) !== normalizedBase) fail("模型基準必須是去身分場景。");
    if (sceneCapabilities(i.base_scene).some(isSubdivisionCapability)) fail("模型 adapter 尚未支援來源子規則能力，未變更目前專案。");
    if (sceneCapabilities(i.base_scene).includes(BAY_REPEAT_CAPABILITY)) fail("模型 adapter 尚未支援重複開間所有權，未變更目前專案。");
    const use = u => keys(u, ["placement_id", "orientation", "purpose"]) && uint(u.placement_id) && [1, -1].includes(u.orientation) && ["boundary", "calculation-cap"].includes(u.purpose);
    if (i.mode === "plan") {
      const settings = i.settings;
      if (!keys(i, ["mode", "base_scene", "obstacles", "placement_id", "settings"], ["timbers", "profile_runs"]) || !uint(i.placement_id) ||
          !keys(settings, ["bottom", "height", "edges", "floor", "ceiling", "holes", "wall_thickness"]) ||
          !Number.isSafeInteger(settings.bottom) || !finite(settings.bottom, -1e8, 1e8) || !Number.isSafeInteger(settings.height) || !finite(settings.height, 1, 1e8) ||
          !Array.isArray(settings.edges) || !settings.edges.length || settings.edges.length > 512 || !settings.edges.every(uint) || new Set(settings.edges).size !== settings.edges.length ||
          !["none", "boundary", "calculation-cap"].includes(settings.floor) || !["none", "boundary", "calculation-cap"].includes(settings.ceiling) ||
          !["none", "through"].includes(settings.holes) || !(settings.wall_thickness === null || (Number.isSafeInteger(settings.wall_thickness) && finite(settings.wall_thickness, 1, 1e8)))) fail("平面建立空間的設定不合法。");
    } else if (!keys(i, ["mode", "base_scene", "obstacles", "uses"]) || !Array.isArray(i.uses) || !i.uses.length || i.uses.length > 512 || !i.uses.every(use)) fail("組合邊界面的設定不合法。");
    if (Object.hasOwn(s, "projection")) {
      validateFaceProjection(s.projection);
      if (i.mode !== "plan" || !positiveId(s.boundary_id) || s.placement_id !== i.placement_id) fail("空間模型的平面投影來源不一致。");
      validateFaceProjectionRefs([{bid:s.boundary_id,placement_id:s.placement_id}], i.base_scene);
    }
    if (!keys(r, ["schema", "space", "volume", "clearance", "walls", "summary", "source_sha256", ...(withTimbers ? ["timbers"] : []), ...(withProfileRuns ? ["profile_runs", "source_snapshot"] : [])], ["ok", "diagnostics"]) ||
        r.schema !== (withProfileRuns ? "geometry-space-preview/3" : withTimbers ? "geometry-space-preview/2" : "geometry-space-preview/1") ||
        !object(r.summary) || !hashRE.test(r.source_sha256) || (Object.hasOwn(r, "ok") && r.ok !== true) ||
        (Object.hasOwn(r, "diagnostics") && !Array.isArray(r.diagnostics))) fail("空間預覽紀錄不合法。");
    validateModelPackage(r.space);
    for (const key of ["volume", "clearance", "walls"]) if (r[key] !== null) validateModelPackage(r[key]);
    const summary = r.summary;
    if (!keys(summary, ["source_placement", "source_z", "bottom", "top", "generated_faces", "missing", "face_count", "closed", "volume_mm3", "clearance_mm3", "wall_volume_mm3", "wall_diagnostics", ...(withTimbers ? ["timber_count", "timber_volume_mm3"] : []), ...(withProfileRuns ? ["profile_run_count", "profile_member_count", "profile_material_volume_mm3", "profile_overlap_checked"] : [])]) ||
        !(summary.source_placement === null || uint(summary.source_placement)) ||
        ![summary.source_z, summary.bottom, summary.top].every(v => v === null || (Number.isSafeInteger(v) && finite(v, -1e8, 1e8))) ||
        !Array.isArray(summary.generated_faces) || summary.generated_faces.length > 512 ||
        !summary.generated_faces.every(f => keys(f, ["placement_id", "label", "orientation", "purpose"]) && str(f.label, 300) && use({placement_id:f.placement_id, orientation:f.orientation, purpose:f.purpose})) ||
        !Array.isArray(summary.missing) || summary.missing.length > 512 || !summary.missing.every(v => str(v, 1000)) || !uint(summary.face_count) ||
        typeof summary.closed !== "boolean" || summary.closed !== (r.volume !== null) || !Array.isArray(summary.wall_diagnostics)) fail("空間摘要不合法。");
    for (const [key, field] of [["volume", "volume_mm3"], ["clearance", "clearance_mm3"], ["walls", "wall_volume_mm3"]]) {
      const pkg = r[key], values = pkg?.derived.objects.map(o => o.volume_mm3);
      const volume = values?.every(v => v !== null) ? values.reduce((n, v) => n + BigInt(v), 0n).toString() : null;
      if (summary[field] !== volume) fail("空間摘要與已保存的模型不一致。");
    }
    for (const key of ["volume", "clearance"]) if (r[key] && r[key].manifest.source_sha256 !== r.space.manifest.source_sha256) fail("空間與體積模型的來源不一致。");
    if (withTimbers) validateTimberModel(record);
    if (withProfileRuns) validateProfileRunModel(record);
    if (Object.hasOwn(record, "sourceIdentity")) {
      try { modelIdentity().validateSourceIdentity(record.sourceIdentity, {...i, boundary_id: s.boundary_id}); }
      catch (error) { fail(error && error.message ? error.message : "模型來源身分不合法。"); }
    }
    return record;
  }
  async function sha(bytes) {
    return Array.from(new Uint8Array(await globalThis.crypto.subtle.digest("SHA-256", bytes)), b => b.toString(16).padStart(2, "0")).join("");
  }
  function normalizedManifest(manifest, scene = "", sceneHash = "0".repeat(64), reserveNative = false) {
    if (Object.hasOwn(manifest, "format") && [PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(manifest.format) && hasCarrierModels(manifest) &&
        MODEL_CARRIER_CAPABILITIES.some(capability => !manifest.requiredCapabilities?.includes(capability)))
      fail("明示永久載體格式缺少必要能力，不可正規化補回。");
    const grid=manifest.featureAttachments?.records.find(r=>r.kind===Features.GRID_KIND&&r.schema===Features.GRID_DRAFTS_SCHEMA);
    if(grid){
      const value=Features.gridDraftValue(grid.value.drafts,grid.value.orphans,true,true);
      if(value.schema!==grid.schema)manifest={...manifest,requiredCapabilities:(manifest.requiredCapabilities||[]).filter(c=>c!==Features.GRID_DRAFTS_SCHEMA),
        featureAttachments:{...manifest.featureAttachments,records:manifest.featureAttachments.records.map(r=>r===grid?Features.record(Features.GRID_KIND,value,true):r)}};
    }
    const m = {...manifest,format:projectFormat(manifest,scene),sceneHash};
    if ([ENGINEERING_FORMAT,PARAMETER_FORMAT,ASSEMBLY_FORMAT,GENERATION_FORMAT,OUTLINE_FORMAT,FEATURE_FORMAT,SUBDIVISION_FORMAT,EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format)) {
      m.requiredCapabilities = projectCapabilities(manifest,scene);
      if (reserveNative) m.requiredCapabilities = [...new Set([...m.requiredCapabilities,ENGINEERING_CAPABILITY,PARAMETER_CAPABILITY,ASSEMBLY_CAPABILITY,GENERATION_CAPABILITY])].sort();
      if (!m.assemblyDrafts?.records.length) delete m.assemblyDrafts;
      if (!m.engineeringDrafts?.records.length) delete m.engineeringDrafts;
    } else {delete m.requiredCapabilities;delete m.engineeringDrafts;delete m.assemblyDrafts;}
    if (!m.featureAttachments?.records.length) delete m.featureAttachments;
    if (m.format === FORMAT) delete m.models;
    if ([PROJECTION_FORMAT,TIMBER_FORMAT,ENGINEERING_FORMAT,PARAMETER_FORMAT,ASSEMBLY_FORMAT,GENERATION_FORMAT,OUTLINE_FORMAT,FEATURE_FORMAT,SUBDIVISION_FORMAT,EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format)) {m.models ||= [];m.faceProjections ||= [];}
    else delete m.faceProjections;
    return m;
  }
  function gridUnmarkedManifest(manifest,scene) {
    if(!manifest.featureAttachments?.records.some(record=>record.kind===Features.GRID_KIND&&record.schema===Features.GRID_DRAFTS_SCHEMA&&
        (record.value.orphans.length||record.value.drafts.some(draft=>draft.inputRefs.some(ref=>ref.lost)))))return manifest;
    const featureAttachments=Features.gridUnmarkedEnvelope(manifest.featureAttachments,true);
    const requiredCapabilities=(manifest.requiredCapabilities||[]).filter(cap=>cap!==Features.GRID_DRAFTS_SCHEMA);
    const normalized=normalizedManifest({...manifest,featureAttachments,requiredCapabilities},scene||"",manifest.sceneHash);
    return {...manifest,featureAttachments,format:normalized.format,requiredCapabilities:normalized.requiredCapabilities};
  }
  function assertManifestCapacity(manifest, scene = null, stored = false) {
    Features.jsonBytes(manifest,MAX_MANIFEST+(stored?Features.MAX_GRID_DRAFTS*(20*12+103)+512:0),0,"專案清單超過 8 MB，請拆成較小的專案。");
    if(manifest.featureAttachments)Features.validate(manifest.featureAttachments,stored);
    if(stored)Features.jsonBytes(gridUnmarkedManifest(manifest,scene),MAX_MANIFEST,0,"專案清單超過 8 MB，請拆成較小的專案。");
    const rooms = manifest.featureAttachments ? Features.sourceRooms(manifest.featureAttachments) : null;
    const reserve = rooms ? Features.lifecycleReserve(rooms) : 0;
    // New metadata edits reserve all native capabilities without a scene read.
    // Reads and saves retain the old four-capability allowance plus capabilities
    // actually declared/used, so unused future syntax cannot shrink old files.
    const admitted = normalizedManifest(manifest,scene || "",manifest.sceneHash || "0".repeat(64),!!rooms);
    if (rooms && scene === null) admitted.requiredCapabilities = [...new Set([...admitted.requiredCapabilities,SUBDIVISION_CAPABILITY])].sort();
    const records=admitted.featureAttachments?.records;
    if(!stored&&records?.some(record=>record.kind===Features.GRID_KIND)){
      const projected={...admitted,featureAttachments:{...admitted.featureAttachments,records:records.map(record=>record.kind!==Features.GRID_KIND?record:Features.record(Features.GRID_KIND,Features.gridLifecycleValue(record.value),true))}};
      Features.jsonBytes(normalizedManifest(projected,scene||"",admitted.sceneHash,!!rooms),MAX_MANIFEST,reserve,"專案未保留網格來源缺失補標容量（上限 8 MB）。");
    }
    Features.jsonBytes(stored?gridUnmarkedManifest(admitted,scene):admitted,MAX_MANIFEST,reserve,
      "專案清單未保留完整保存與房間狀態更新所需容量（上限 8 MB）。");
    return manifest;
  }
  function validate(m) {
    if (!m || ![FORMAT, MODEL_FORMAT, PROJECTION_FORMAT, TIMBER_FORMAT, ENGINEERING_FORMAT, PARAMETER_FORMAT, ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format)) fail("專案版本不支援，請使用相容版本開啟。");
    if (Object.hasOwn(m, "featureAttachments") && ![FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format)) fail("功能附件須使用第 10 版格式。");
    assertManifestCapacity(m,"",true);
    if ([ENGINEERING_FORMAT, PARAMETER_FORMAT, ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format)) {
      if (!keys(m, ["format", "projectId", "name", "sceneHash", "sources", "faces", "models", "faceProjections", "requiredCapabilities"], ["reconstructionReviews", "engineeringDrafts", ...([ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format) ? ["assemblyDrafts"] : []), ...([FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format) ? ["featureAttachments"] : []), ...([SCENARIO_FORMAT,CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format)?["scenarioCatalog"]:[])]))
        fail("第 5 版工程專案的欄位不完整或含未知定義。");
      validateManifestCapabilities(m.requiredCapabilities);
      if (Object.hasOwn(m, "featureAttachments")) Features.validate(m.featureAttachments,true);
      if (Object.hasOwn(m, "assemblyDrafts")) validateAssemblyDrafts(m.assemblyDrafts);
      if (Object.hasOwn(m, "engineeringDrafts")) validateEngineeringDrafts(m.engineeringDrafts);
    } else if (Object.hasOwn(m, "assemblyDrafts") || Object.hasOwn(m, "requiredCapabilities") || Object.hasOwn(m, "engineeringDrafts"))
      fail("工程能力與草稿必須使用第 5 版格式。");
    if (m.format === FORMAT && Object.hasOwn(m, "models") && (!Array.isArray(m.models) || m.models.length)) fail("含空間模型的專案必須使用第 2 版格式。");
    if (m.format === MODEL_FORMAT && (!Array.isArray(m.models) || m.models.length > MAX_MODELS)) fail("空間模型清單不合法。");
    if ([PROJECTION_FORMAT, TIMBER_FORMAT, ENGINEERING_FORMAT, PARAMETER_FORMAT, ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format) && (!Array.isArray(m.models) || m.models.length > MAX_MODELS || !Array.isArray(m.faceProjections))) fail("平面投影專案清單不合法。");
    if (Object.hasOwn(m, "faceProjections")) validateFaceProjectionList(m.faceProjections);
    if (![PROJECTION_FORMAT, TIMBER_FORMAT, ENGINEERING_FORMAT, PARAMETER_FORMAT, ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format) && (m.faceProjections?.length || m.models?.some(model => Object.hasOwn(model.source || {}, "projection")))) fail("含平面投影定義的專案必須使用第 3 版格式。");
    if (![TIMBER_FORMAT, ENGINEERING_FORMAT, PARAMETER_FORMAT, ASSEMBLY_FORMAT, GENERATION_FORMAT, OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format) && m.models?.some(model => Object.hasOwn(model.input || {}, "timbers") || model.result?.schema === "geometry-space-preview/2")) fail("含角材模型的專案必須使用第 4 版格式。");
    if (Object.hasOwn(m, "reconstructionReviews")) {
      if (![OUTLINE_FORMAT, FEATURE_FORMAT, SUBDIVISION_FORMAT, EVIDENCE_FORMAT, GRID_RULE_FORMAT, SCENARIO_FORMAT, CASE_FORMAT, SECTION_FORMAT, GRID_DRAFTS_FORMAT, CARD_FORMAT, ROOM_CANDIDATE_FORMAT, PROFILE_RUN_FORMAT, RECONSTRUCTION_FORMAT].includes(m.format)) fail("輪廓核對收據須使用第 9 版格式。");
      validateReconstructionReviews(m.reconstructionReviews, m.faces);
    }
    validateEngineeringScene(m, null);
    const modelIds = new Set();
    for (const model of m.models || []) {
      validateSpaceModel(model);
      if (model.schema === "geometry-saved-space-model/1" && model.sourceIdentity.projectId !== m.projectId)
        fail("正式載體模型不能跨專案移入。");
      if (modelIds.has(model.id)) fail("空間模型 ID 重複。");
      modelIds.add(model.id);
    }
    if (!id(m.projectId) || !str(m.name, 200) || !hashRE.test(m.sceneHash)) fail("專案資訊不完整。");
    if (!Array.isArray(m.sources) || m.sources.length > 256 || !Array.isArray(m.faces) || m.faces.length > 10000) fail("專案資料數量不合法。");
    const sources = new Map(), refs = new Set(), faces = new Set();
    for (const s of m.sources) {
      if (!s || !hashRE.test(s.id) || s.id !== s.hash || sources.has(s.id) || !str(s.name, 500) || !TYPES.has(s.type) ||
          !Number.isSafeInteger(s.size) || s.size < 1 || s.size > MAX_SOURCE || s.path !== "sources/" + s.id) fail("來源檔案清單不合法。");
      sources.set(s.id, s);
    }
    if (m.featureAttachments) {
      Features.sourceRooms(m.featureAttachments, sources);
      Features.evidenceLinks(m.featureAttachments, sources, m.projectId);
    }
    for (const f of m.faces) {
      if (!f || !Number.isInteger(f.bid) || f.bid < 1 || f.bid > 4294967295 || faces.has(f.bid) ||
          !Array.isArray(f.pages) || !f.pages.length || f.pages.length > 500) fail("面的來源關聯不合法。");
      faces.add(f.bid);
      for (const p of f.pages) {
        if (!p || !id(p.id) || refs.has(p.id) || !sources.has(p.sourceId) || !Number.isInteger(p.page) || p.page < 1 || p.page > 100000 ||
            !finite(p.imgW, 1, 1e7) || !finite(p.imgH, 1, 1e7) || !finite(p.mmPerPx, 1e-9, 1e8) ||
            !finite(p.x, -1e8, 1e8) || !finite(p.y, -1e8, 1e8) || ![0,90,180,270].includes(p.rot) ||
            typeof p.reviewRequired !== "boolean") fail("圖頁對位資料不合法。");
        refs.add(p.id);
        Features.ReferenceDisplay.validate({crop:p.crop,opacity:p.opacity,locked:p.locked},[p.imgW,p.imgH]);
        if (sources.get(p.sourceId).type !== "application/pdf" && p.page !== 1) fail("圖片只能使用第 1 頁。");
        if (p.calibration !== null) {
          const q = p.calibration;
          if (!q || !Array.isArray(q.points) || q.points.length !== 2 || !q.points.every(pt) ||
              q.points.some(v => v[0] > p.imgW || v[1] > p.imgH) || !Number.isSafeInteger(q.distanceMm) || !finite(q.distanceMm, 1, 1e8) ||
              !finite(q.inputValue, 1e-9, 1e8) || !["mm", "cm"].includes(q.inputUnit)) fail("校準紀錄不合法。");
          const d = Math.hypot(q.points[0][0] - q.points[1][0], q.points[0][1] - q.points[1][1]);
          if (!(d > 0) || Math.abs(q.distanceMm / d - p.mmPerPx) > 1e-8 * p.mmPerPx ||
              Math.abs(q.inputValue * (q.inputUnit === "cm" ? 10 : 1) - q.distanceMm) > 1e-7) fail("校準紀錄與比例不一致。");
        }
        Features.validateSourceRecords(p.records);
      }
      if (!f.pages.some(p => p.id === f.activePageId)) fail("目前顯示的圖頁不存在。");
    }
    if (m.scenarioCatalog) {
      ScenarioCatalog.validate(m.scenarioCatalog);
      for (const record of m.scenarioCatalog.scenarios) {
        const leaf=record.snapshot.projectManifest; validate(leaf);
        if (leaf.projectId!==m.projectId) fail("方案目錄不能混用不同專案識別。");
        validateEngineeringScene(leaf,record.snapshot.worldScene);
        for (const asset of leaf.sources) {
          const root=sources.get(asset.id);
          if (!root || root.hash!==asset.hash || root.size!==asset.size)
            fail("方案的原始資產閉包不完整。");
        }
      }
    }
    return m;
  }
  async function validateScenarioHashes(manifest) {
    for (const record of manifest.scenarioCatalog?.scenarios || []) {
      if (await sha(new TextEncoder().encode(record.snapshot.worldScene))!==record.snapshot.projectManifest.sceneHash)
        fail("方案場景完整性檢查失敗。");
      const {closureHash,...content}=record;
      if (await sha(new TextEncoder().encode(ScenarioCatalog.canonical(content)))!==closureHash)
        fail("方案完整閉包檢查失敗。");
    }
  }
  async function validateCaseHashes(manifest) {
    for(const record of manifest.featureAttachments?.records||[])if(record.kind===Features.CASE_KIND)await Features.Cases.verifyHashes(record.value);
    for(const scenario of manifest.scenarioCatalog?.scenarios||[])await validateCaseHashes(scenario.snapshot.projectManifest);
  }
  async function validateProfileRunHashes(manifest) {
    for (const record of manifest.models || []) if (record.schema === "geometry-saved-space-model/1")
      await modelCarriers().verifyHashes(record, sha);
    for (const record of manifest.models || []) if (modelHasProfileRuns(record)) {
      const pkg=record.result.profile_runs, encode=value=>new TextEncoder().encode(ScenarioCatalog.canonical(value));
      const snapshot=record.result.source_snapshot;
      if (await sha(new TextEncoder().encode(record.input.base_scene)) !== snapshot.input_sha256 ||
          await sha(new TextEncoder().encode(snapshot.canonical_scene)) !== record.source.scene_hash ||
          await sha(encode(pkg.definitions)) !== pkg.manifest.source_sha256 ||
          await sha(encode(pkg.derived)) !== pkg.manifest.geometry_sha256)
        fail("拉伸件模型的來源快照或套件完整性檢查失敗。");
    }
    for (const scenario of manifest.scenarioCatalog?.scenarios || []) await validateProfileRunHashes(scenario.snapshot.projectManifest);
  }
  async function validateSpaceModelHashes(record) {
    validateSpaceModel(record);
    await validateProfileRunHashes({models:[record]});
    return record;
  }
  // The caller passes an isolated manifest. First prove every archived closure;
  // missing-record marking may then rebuild only that same retained fork chain.
  async function validateReconstructionModelReviews(manifest) {
    const catalog=manifest.scenarioCatalog;
    if (catalog) {ScenarioCatalog.validate(catalog);await validateScenarioHashes(manifest);}
    for (const record of manifest.featureAttachments?.records || []) if (record.kind === Features.Reconstruction.KIND)
      record.value=await Features.Reconstruction.verifyReviews(record.value,manifest.models || []);
    if (catalog) {
      const table=new Map(catalog.scenarios.map(scenario=>[scenario.scenarioId,scenario])),completed=new Set();
      async function normalize(scenario) {
        if (completed.has(scenario.scenarioId)) return;
        const before=JSON.stringify(scenario),oldBasisHash=scenario.basis?.snapshotHash;
        const base=scenario.basis ? table.get(scenario.basis.scenarioId) : null;
        if (base) await normalize(base);
        await validateReconstructionModelReviews(scenario.snapshot.projectManifest);
        if (base && base.closureHash!==oldBasisHash) {
          scenario.basis.snapshotHash=base.closureHash;
          for (const pair of scenario.originMapping) {
            // Types, IDs, versions and ordering stay exactly as admitted above.
            if (pair.snapshotHash!==oldBasisHash) fail("方案原始來源指紋已變更，未補標缺失紀錄。");
            pair.snapshotHash=base.closureHash;
          }
        }
        if (JSON.stringify(scenario)!==before) {
          const {closureHash,...content}=scenario;
          scenario.closureHash=await sha(new TextEncoder().encode(ScenarioCatalog.canonical(content)));
        }
        completed.add(scenario.scenarioId);
      }
      for (const scenario of catalog.scenarios) await normalize(scenario);
      ScenarioCatalog.validate(catalog);await validateScenarioHashes(manifest);
    }
    assertManifestCapacity(manifest,"",true);
    return manifest;
  }
  function spaceModelGeometryRecord(record) {
    validateSpaceModel(record);
    return record.schema === "geometry-saved-space-model/1" ? modelCarriers().geometryRecord(record) : copy(record);
  }
  function reviewBasis(p) {
    return JSON.stringify([p.sourceId,p.id,p.page,p.imgW,p.imgH,p.crop,p.mmPerPx,p.x,p.y,p.rot,p.calibration]);
  }
  function outlineFingerprint(loops) {
    return JSON.stringify((loops || []).map(l=>[l.verts,l.fixity]));
  }
  function validateReconstructionReviews(records, faces) { return Features.validateReconstructionReviews(records, faces); }
  function reference(p) {
    const keys = ["id","sourceId","page","imgW","imgH","crop","mmPerPx","x","y","rot","opacity","locked","calibration","reviewRequired","records"];
    return Object.fromEntries(keys.map(k => [k, copy(p[k])]));
  }
  async function pack(scene, manifest, sources, zip) {
    // An explicit version must be readable before normalization can select an
    // output format. Inspect the descriptor without invoking an input getter.
    const declaredFormat = Object.getOwnPropertyDescriptor(manifest, "format");
    if (declaredFormat) {
      if (!Object.hasOwn(declaredFormat, "value")) fail("專案資料欄位不合法。");
      formatPolicy(declaredFormat.value);
    }
    const sceneBytes = new TextEncoder().encode(scene);
    assertManifestCapacity(manifest,scene,true);
    for (const model of manifest.models || []) validateSpaceModel(model);
    if (Object.hasOwn(manifest, "faceProjections")) validateFaceProjectionList(manifest.faceProjections);
    if (Object.hasOwn(manifest, "requiredCapabilities")) validateManifestCapabilities(manifest.requiredCapabilities);
    if (Object.hasOwn(manifest, "assemblyDrafts")) validateAssemblyDrafts(manifest.assemblyDrafts);
    if (Object.hasOwn(manifest, "engineeringDrafts")) validateEngineeringDrafts(manifest.engineeringDrafts);
    if (Object.hasOwn(manifest, "featureAttachments")) Features.validate(manifest.featureAttachments,true);
    // Freeze the admitted JSON before the asynchronous scene hash; late caller
    // changes cannot reach a whole-container copy beyond the admitted budget.
    const m = copy(normalizedManifest(manifest,scene));
    for (const record of m.featureAttachments?.records || []) if (record.kind === Features.GRID_KIND && record.schema === Features.GRID_DRAFTS_SCHEMA) {
      record.value.drafts.sort((a,b)=>a.draftId<b.draftId?-1:a.draftId>b.draftId?1:0);record.value.orphans.sort();
    }
    // Snapshot original assets before any asynchronous validation or ZIP work.
    const admittedSources = new Map(m.sources.map(s => {
      const bytes = sources.get(s.id);
      if (!(bytes instanceof Uint8Array) || bytes.length !== s.size) fail("來源檔案已遺失或變更：" + s.name);
      return [s.id, bytes.slice()];
    }));
    m.sceneHash = await sha(sceneBytes);
    validate(m);
    validateEngineeringScene(m, scene);
    await validateScenarioHashes(m);
    await validateCaseHashes(m);
    await validateProfileRunHashes(m);
    await validateReconstructionModelReviews(m);
    const manifestBytes = new TextEncoder().encode(JSON.stringify(m));
    assertManifestCapacity(m,scene,true);
    const entries = { "world.scene": sceneBytes, "manifest.json": manifestBytes };
    for (const s of m.sources) {
      const bytes = admittedSources.get(s.id);
      if (!(bytes instanceof Uint8Array) || bytes.length !== s.size || await sha(bytes) !== s.hash) fail("來源檔案已遺失或變更：" + s.name);
      entries[s.path] = bytes;
    }
    const total = Object.values(entries).reduce((n,b) => n + b.length, 0);
    if (total > MAX_EXPANDED) fail("專案過大，請拆成較小的專案。");
    const bytes = await new Promise((resolve, reject) => zip.zip(entries, { level: 0 }, (e,d) => e ? reject(e) : resolve(d)));
    if (bytes.length > MAX_PACKAGE) fail("專案超過 256 MB，請減少來源檔案。");
    return bytes;
  }
  async function unpack(bytes, zip) {
    if (!(bytes instanceof Uint8Array) || bytes.length > MAX_PACKAGE) fail("專案檔案超過 256 MB。");
    let total = 0, count = 0;
    // A bounded streaming decoder prevents trusting forged ZIP size headers.
    const entries = Object.create(null);
    await new Promise((resolve, reject) => {
      let pending = 0, ended = false, failed = false;
      const die = e => { failed = true; reject(e); };
      const done = () => { if (ended && pending === 0 && !failed) resolve(); };
      const unzip = new zip.Unzip(file => {
        if (failed) return;
        if (++count > 2048 || Object.hasOwn(entries, file.name) ||
            !/^(manifest\.json|world\.scene|sources\/[a-f0-9]{64})$/.test(file.name)) return die(new Error("專案內含重複或不支援的檔案。"));
        entries[file.name] = null; pending++;
        let size = 0; const chunks = [];
        const limit = file.name === "manifest.json" ? MAX_MANIFEST+Features.MAX_GRID_DRAFTS*(20*12+103)+512 : file.name === "world.scene" ? 16 * 1024 * 1024 : MAX_SOURCE;
        file.ondata = (err, data, final) => {
          if (failed) { file.terminate?.(); return; }
          if (err) return die(err);
          size += data.length; total += data.length;
          if (size > limit || total > MAX_EXPANDED) { file.terminate?.(); return die(new Error("專案解壓縮後超過大小上限。")); }
          chunks.push(data);
          if (final) { const result = new Uint8Array(size); let pos = 0; for (const c of chunks) { result.set(c, pos); pos += c.length; }
            entries[file.name] = result; pending--; done(); }
        };
        file.start();
      });
      unzip.register(zip.UnzipInflate);
      try {
        // Feed bounded chunks so a forged uncompressed size cannot force a giant single allocation.
        for (let at = 0; at < bytes.length && !failed; at += 65536)
          unzip.push(bytes.subarray(at, at + 65536), at + 65536 >= bytes.length);
        if (!bytes.length) unzip.push(bytes, true);
        ended = true; done();
      } catch (e) { die(e); }
    });
    if (!entries["manifest.json"] || !entries["world.scene"]) fail("專案缺少清單或場景。");
    const decoder = new TextDecoder("utf-8", { fatal: true });
    const m = validate(JSON.parse(decoder.decode(entries["manifest.json"])));
    if (await sha(entries["world.scene"]) !== m.sceneHash) fail("場景完整性檢查失敗。");
    const sources = new Map();
    for (const s of m.sources) {
      const data = entries[s.path];
      if (!data || data.length !== s.size || await sha(data) !== s.hash) fail("來源檔案完整性檢查失敗：" + s.name);
      sources.set(s.id, data);
    }
    if (Object.keys(entries).length !== m.sources.length + 2) fail("專案含有未列入清單的檔案。");
    if (!m.models) m.models = [];
    if (!m.faceProjections) m.faceProjections = [];
    const scene = decoder.decode(entries["world.scene"]);
    validateEngineeringScene(m, scene);
    await validateScenarioHashes(m);
    await validateCaseHashes(m);
    await validateProfileRunHashes(m);
    await validateReconstructionModelReviews(m);
    // Top-level scene references are resolved from the native import candidate,
    // after all reset/delete/redeclaration commands, before its atomic commit.
    return { manifest: m, scene, sources };
  }
  async function readForImport(bytes, zip) {
    const opened = await unpack(bytes, zip);
    return { manifest: opened.manifest, scene: opened.scene, sources: opened.sources };
  }
  // Core entries mirror bridge transactions; local entries change saved metadata.
  // Sources stay shared (PDF runtime objects cannot be cloned), saved values are snapshots.
  class ContextHistory {
    constructor(makeContext, limit = 32) {
      this.makeContext = makeContext; this.limit = limit; this.undo = []; this.redo = []; this.group = null;
      this.blockCoreRedo = false;
      this.cuttingHighwater = new WeakMap();
      this.reconstructionHighwater = new WeakMap();
      this.frame = { context: makeContext(), ids: new Map() };
    }
    snapshot() {
      return { context: this.frame.context, ids: new Map(this.frame.ids),
        sources: new Map(this.frame.context.sources || []),
        groups: this.copyGroups(this.frame.context.groups),
        reconstructionReviews: new Map([...(this.frame.context.reconstructionReviews || new Map())].map(([k,v])=>[k,copy(v)])),
        assemblyDrafts: copy(this.frame.context.assemblyDrafts || []),
        featureAttachments: copy(this.frame.context.featureAttachments || []),
        scenarioCatalog: copy(this.frame.context.scenarioCatalog || null),
        ...(Array.isArray(this.frame.context.models) ? { models: copy(this.frame.context.models) } : {}),
        ...(this.frame.context.faceProjections instanceof Map ? { faceProjections: new Map([...this.frame.context.faceProjections].map(([key, value]) => [key, copy(value)])) } : {}) };
    }
    restore(frame, preserveFrame = false) {
      // P-047: only cutting edits restore declarations; counters belong to the
      // context's system state and survive both directions of its history.
      const previousContext=this.frame.context;
      const previousCutting=previousContext.featureAttachments?.find(r=>r.kind===Features.Cutting.KIND)?.value;
      const restoredCutting=frame.featureAttachments?.find(r=>r.kind===Features.Cutting.KIND)?.value;
      let cutting=frame.context===previousContext&&frame.action!=="裁切設定"?previousCutting:restoredCutting;
      let highwater=this.cuttingHighwater.get(frame.context);
      for(const observed of [frame.context===previousContext?previousCutting:null,restoredCutting])if(observed)highwater=Features.Cutting.preserveHighwater(highwater,observed);
      if(highwater){this.cuttingHighwater.set(frame.context,highwater);if(cutting||highwater.nextStockKey!==1||highwater.nextRemnantKey!==1)cutting=Features.Cutting.preserveHighwater(cutting,highwater);}
      const reconstructionKind = Features.Reconstruction.KIND;
      const previousReconstruction = previousContext.featureAttachments?.find(r=>r.kind===reconstructionKind)?.value;
      const restoredReconstruction = frame.featureAttachments?.find(r=>r.kind===reconstructionKind)?.value;
      const rememberReconstruction = (owner,value) => {
        if (!value) return this.reconstructionHighwater.get(owner);
        const next=Features.Reconstruction.preserveHighwater(value,this.reconstructionHighwater.get(owner));
        const water={nextId:next.nextId,nextRevision:next.nextRevision};
        this.reconstructionHighwater.set(owner,water);return water;
      };
      rememberReconstruction(previousContext,previousReconstruction);
      const reconstructionHighwater=rememberReconstruction(frame.context,restoredReconstruction);
      const reconstruction=Features.Reconstruction.preserveHighwater(restoredReconstruction,reconstructionHighwater);
      this.boundaryPreview = null;
      // Rolling back the currently open group restores its data while its
      // owner still holds the same frame lease. Undo/redo create a fresh frame.
      if (preserveFrame && this.frame.context === frame.context) this.frame.ids = new Map(frame.ids);
      else this.frame = { context: frame.context, ids: new Map(frame.ids) };
      if (frame.groups) this.frame.context.groups = this.copyGroups(frame.groups);
      if (frame.sources) this.frame.context.sources = new Map(frame.sources);
      this.frame.context.reconstructionReviews = new Map([...(frame.reconstructionReviews || new Map())].map(([k,v])=>[k,copy(v)]));
      this.frame.context.assemblyDrafts = copy(frame.assemblyDrafts || []);
      this.frame.context.featureAttachments = copy(frame.featureAttachments || []);
      this.frame.context.featureAttachments=this.frame.context.featureAttachments.filter(r=>r.kind!==Features.Cutting.KIND);
      if(cutting)this.frame.context.featureAttachments.push(Features.record(Features.Cutting.KIND,copy(cutting)));
      this.frame.context.featureAttachments=this.frame.context.featureAttachments.filter(r=>r.kind!==reconstructionKind);
      if(reconstruction)this.frame.context.featureAttachments.push(Features.record(reconstructionKind,reconstruction));
      this.frame.context.scenarioCatalog = copy(frame.scenarioCatalog || null);
      if (frame.models) this.frame.context.models = copy(frame.models);
      if (frame.faceProjections) this.frame.context.faceProjections = new Map([...frame.faceProjections].map(([key, value]) => [key, copy(value)]));
    }
    copyGroups(groups) {
      return new Map([...(groups || new Map())].map(([key, group]) => [key, {...group,
        ...(Array.isArray(group.pages) ? {pages:group.pages.map(page => ({...page,
          ...Object.fromEntries(["crop","calibration","records"].filter(field => Object.hasOwn(page,field)).map(field => [field,copy(page[field])]))}))} : {})}]));
    }
    push(frame, kind = "core", action = null) {
      this.undo.push({ ...frame, kind, action }); if (this.undo.length > this.limit) this.undo.shift(); this.redo = [];
      // A new core transaction discards its redo branch. A local branch cannot do that,
      // so the browser must refuse any leftover bridge redo beyond its own timeline.
      this.blockCoreRedo = kind === "local";
    }
    changeModels(models, featureAttachments) {
      if (this.group) fail("請先完成目前的操作再變更空間模型。");
      // Admit the new value before touching history: a rejected write leaves none.
      const nextModels = copy(models), nextFeatures = featureAttachments === undefined ? undefined : copy(featureAttachments);
      if (nextFeatures !== undefined) Features.validate({schema:Features.SCHEMA,records:nextFeatures},true);
      this.push(this.snapshot(), "local");
      this.frame.context.models = nextModels;
      if (nextFeatures !== undefined) this.frame.context.featureAttachments = nextFeatures;
    }
    changeFaceProjections(projections) {
      if (this.group) fail("請先完成目前的操作再變更平面投影定義。");
      const next = new Map([...projections].map(([key, value]) => [key, copy(value)]));
      this.push(this.snapshot(), "local");
      this.frame.context.faceProjections = next;
    }
    pruneFaceProjections(keep) {
      const previous = this.frame.context.faceProjections;
      if (!(previous instanceof Map)) return;
      const next = new Map(), bids = new Map([...this.frame.ids].map(([bid,key]) => [key,bid]));
      for (const [key, records] of previous) {
        const filtered = records.filter(record => bids.has(key) && keep(bids.get(key), record.placement_id));
        if (filtered.length) next.set(key, filtered);
      }
      if (JSON.stringify([...next]) !== JSON.stringify([...previous])) {
        this.frame.context.faceProjections = next;
        this.frame.context.faceProjectionsDirty = true;
      }
    }
    step(op) {
      const from = op === "undo" ? this.undo : this.redo, to = op === "undo" ? this.redo : this.undo;
      const previous = from.pop();
      if (!previous) return false;
      to.push({ ...this.snapshot(), kind: previous.kind || "core", action: previous.action || null }); if (to.length > this.limit) to.shift();
      this.restore(previous); this.group = null; return true;
    }
    actionLabel(op) {
      if (op !== "undo" && op !== "redo") return null;
      return (op === "undo" ? this.undo : this.redo).at(-1)?.action || null;
    }
    tryLocal(command) {
      const match = command.split("#", 1)[0].match(/^line\s+(undo|redo)\s*$/);
      if (!match) return null;
      if (this.group) return { ok: false, local: true, error: "請先完成目前的操作再復原或重做。" };
      const op = match[1], stack = op === "undo" ? this.undo : this.redo;
      if (stack.at(-1)?.kind === "local") { this.step(op); return { ok: true, local: true }; }
      if (op === "redo" && !stack.length && this.blockCoreRedo)
        return { ok: false, local: true, error: "沒有可重做的操作。" };
      return null;
    }
    sync(ids) {
      const live = new Set(ids);
      for (const bid of this.frame.ids.keys()) if (!live.has(bid)) {
        this.frame.ids.delete(bid); this.roomBoundaryChanged(bid, true);
      }
      for (const bid of live) if (!this.frame.ids.has(bid)) this.frame.ids.set(bid, globalThis.crypto.randomUUID());
      this.pruneFaceProjections(() => true);
    }
    roomBoundaryChanged(id, retired = false) {
      const records = this.frame.context.featureAttachments || [], room = records.find(record => record.kind === Features.ROOM_KIND);
      if (!room) return;
      const value = retired ? Features.retireRoomBoundary(room.value, id) : Features.changedRoomBoundary(room.value, id);
      this.frame.context.featureAttachments = records.map(record => record === room ? Features.record(Features.ROOM_KIND, value) : record);
    }
    replace(context, ids, action = null) {
      const next = { context, ids: new Map(ids || []) };
      this.boundaryPreview = null;
      this.push(this.snapshot(), "core", action); this.group = null;
      this.frame = next;
    }
    observe(command, result, session = null) {
      // The bridge accepts blank/comment lines without a native history step.
      // Treating one as a mutation would also unblock an abandoned core redo.
      if (command.startsWith("line ")) {
        command = "line " + command.slice(5).split("#", 1)[0].trim();
        if (command === "line ") return;
      }
      if (command === "objects" && result.ok && Array.isArray(result.faces)) { this.sync(result.faces.filter(f => f.kind === "boundary").map(f => f.id)); return; }
      if (command === "surfaces" && result.ok && Array.isArray(result.surfaces)) {
        this.pruneFaceProjections((bid, pid) => result.surfaces.some(s => s.id === pid && s.boundary === bid && s.u?.[2] === 0 && s.v?.[2] === 0));
        return;
      }
      if (!/^(boundary-pair|framing-template|pf6|space-finish-copy)-confirm /.test(command))
        if (!/^(line |drag |reset$|default$|loadfile |engineering-confirm |assembly-confirm |section-profile-confirm |panel-fill-confirm |definition-import-confirm |timber-edit-confirm )/.test(command)) return;
      const op = command.startsWith("line ") ? command.slice(5).trim().split(/\s+/)[0] : command.split(/\s+/)[0];
      if (result.preview) {
        // Candidate geometry remains native. Keep only the affected typed IDs
        // and retirement flags until this exact candidate is confirmed.
        const preview = result.preview, rows = preview.boundaries;
        this.boundaryPreview = preview.valid === true && uint(preview.token) && preview.token > 0 &&
          Array.isArray(rows) && rows.length <= 10000 && rows.every(row => object(row) && positiveId(row.id) && (row.after === null || row.after?.id === row.id)) &&
          new Set(rows.map(row => row.id)).size === rows.length ?
          {token:String(preview.token),frame:this.frame,session,changes:rows.map(row => ({id:row.id,retired:row.after === null}))} : null;
        return;
      }
      if (!result.ok) {
        if (op === "confirm" || op === "cancel-preview") this.boundaryPreview = null;
        // A preview rejection preserves the core's open group; other failures roll it back.
        if (this.group && !result.preview && op !== "history-begin" && op !== "loadfile") {
          this.restore(this.group.base, true); this.group = null;
        }
        return;
      }
      if (op === "cancel-preview") {this.boundaryPreview = null; return;}
      if (op === "canvas-pos" || op === "preview") return;
      if (op === "history-begin") { this.group = { base: this.snapshot(), dirty: false }; return; }
      if (op === "history-abort") { if (this.group) this.restore(this.group.base, true); this.group = null; return; }
      if (op === "history-end") { if (this.group?.dirty) this.push(this.group.base); this.group = null; return; }
      if (op === "undo" || op === "redo") {
        const before = this.snapshot();
        if (!this.step(op)) {
          // Earlier core history has no trustworthy reference associations. Independent
          // models and unpublished drafts remain saved values; a core-only step
          // cannot silently delete them.
          const assemblyDrafts = copy(this.frame.context.assemblyDrafts || []);
          const featureAttachments = copy(this.frame.context.featureAttachments || []);
          const room = featureAttachments.find(record => record.kind === Features.ROOM_KIND);
          // Scenario snapshots are complete saved projects: keep the catalog and its asset closure.
          const scenarioCatalog = copy(this.frame.context.scenarioCatalog || null);
          const sourceIds = [...new Set([...Features.sourceIds({schema:Features.SCHEMA,records:featureAttachments}),
            ...(scenarioCatalog?.scenarios || []).flatMap(record => record.snapshot?.assetHashes || [])])];
          const attachmentSources = new Map(sourceIds.filter(id => this.frame.context.sources?.has(id))
            .map(id => [id, this.frame.context.sources.get(id)]));
          if (room) room.value = Features.unknownRoomHistory(room.value);
          const models = this.frame.context.models, engineeringDrafts = this.frame.context.engineeringDrafts;
          this.frame = { context: this.makeContext(), ids: new Map() };
          // Core-only fallback remains in the same editor project. It retires
          // native associations, while saved typed annotations retain their scope.
          this.frame.context.id = before.context.id;
          this.frame.context.assemblyDrafts = assemblyDrafts;
          this.frame.context.featureAttachments = featureAttachments;
          this.frame.context.sources = attachmentSources;
          if (scenarioCatalog) this.frame.context.scenarioCatalog = scenarioCatalog;
          if (models) this.frame.context.models = copy(models);
          if (engineeringDrafts) this.frame.context.engineeringDrafts = copy(engineeringDrafts);
          const to = op === "undo" ? this.redo : this.undo;
          to.push({ ...before, kind: "core" }); if (to.length > this.limit) to.shift();
        }
        this.group = null; return;
      }
      // Controls and undo/redo above have their own history semantics. An
      // ordinary successful no-op has no native frame to pair with ours.
      if (result.history_changed === false) {
        if (op === "confirm") this.boundaryPreview = null;
        return;
      }
      if (command === "reset" || command === "default") { this.undo = []; this.redo = []; this.group = null; this.blockCoreRedo = false; }
      else if (this.group) this.group.dirty = true;
      else this.push(this.snapshot());
      if (op === "reset" || op === "default" || op === "loadfile") this.frame = { context: this.makeContext(), ids: new Map() };
      if (op === "confirm") {
        const preview = this.boundaryPreview, token = command.match(/^line\s+confirm\s+(\d+)\s*$/)?.[1];
        if (preview && preview.frame === this.frame && preview.session === session && preview.token === token) {
          for (const change of preview.changes) {
            if (change.retired) this.frame.ids.delete(change.id);
            this.roomBoundaryChanged(change.id, change.retired);
          }
        } else {
          const records = this.frame.context.featureAttachments || [];
          this.frame.context.featureAttachments = records.map(record => record.kind === Features.ROOM_KIND ?
            Features.record(Features.ROOM_KIND, Features.unknownRoomHistory(record.value)) : record);
        }
        this.boundaryPreview = null;
      }
      // A batch may recreate a deleted id before the next objects refresh.
      // Retire the old incarnation at the successful delete, not at render time.
      const deletion = command.match(/^line\s+delete\s+boundary\s+(\d+)(?:\s|$)/);
      if (deletion) {this.frame.ids.delete(+deletion[1]); this.roomBoundaryChanged(+deletion[1], true);}
      const birth = command.match(/^line\s+(?:boundary|surface)\s+(\d+)\s/);
      if (birth && !this.frame.ids.has(+birth[1])) this.frame.ids.set(+birth[1], globalThis.crypto.randomUUID());
      if (birth) this.roomBoundaryChanged(+birth[1]);
      const removedPlacement = command.match(/^line\s+delete\s+placement\s+(\d+)(?:\s|$)/);
      const changedPlacement = command.match(/^line\s+(?:placement|surface)\s+(\d+)\s/);
      const placed = changedPlacement && sceneProjectionRefs(command.slice(5)).placements.get(+changedPlacement[1]);
      this.pruneFaceProjections((bid,pid) => !((removedPlacement && pid === +removedPlacement[1]) ||
        (changedPlacement && pid === +changedPlacement[1] && (placed?.bid !== bid || !placed.horizontal))));
    }
  }
  return { Features, RECONSTRUCTION_FORMAT, RECONSTRUCTION_CAPABILITY, validateReconstructionModelReviews, PROFILE_RUN_FORMAT, validateProfileRunModel, BOUNDARY_PAIR_FORMAT, BOUNDARY_PAIR_CAPABILITY, assertBoundaryPairDefinitions, readerCapabilitiesWithBoundaryPair, PANEL_FILL_FORMAT, PANEL_FILL_CAPABILITY, assertPanelFillDefinitions, CUTTING_FORMAT, CUTTING_CAPABILITY, CARD_FORMAT, CARD_CAPABILITY, ROOM_CANDIDATE_FORMAT, BAY_REPEAT_FORMAT, BAY_REPEAT_CAPABILITY, validateBayRepeatDraftData, GRID_DRAFTS_FORMAT, ScenarioCatalog, SECTION_FORMAT, SECTION_CAPABILITY, CASE_FORMAT, CASE_CAPABILITY, validateCaseHashes, SCENARIO_FORMAT, SCENARIO_CAPABILITY, formatPolicy, GRID_RULE_FORMAT, EVIDENCE_FORMAT, EVIDENCE_CAPABILITY, SUBDIVISION_FORMAT, SUBDIVISION_CAPABILITY, SUBDIVISION_V2_CAPABILITY, FEATURE_FORMAT, readerCapabilities, validateManifestCapabilities, OUTLINE_FORMAT, reviewBasis, outlineFingerprint, validateReconstructionReviews, GENERATION_FORMAT, GENERATION_CAPABILITY, ASSEMBLY_FORMAT, ASSEMBLY_CAPABILITY, ASSEMBLY_DRAFT_SCHEMA, validateAssemblyDraft, validateAssemblyDrafts, PARAMETER_FORMAT, PARAMETER_CAPABILITY, FORMAT, MODEL_FORMAT, PROJECTION_FORMAT, TIMBER_FORMAT, ENGINEERING_FORMAT, ENGINEERING_CAPABILITY, DRAFT_SCHEMA, MAX_ENGINEERING_DRAFTS,
    MODEL_CARRIER_CAPABILITIES, MAX_SOURCE, MAX_PACKAGE, MAX_MODELS, TYPES, sha, validate, validateSpaceModel, validateSpaceModelHashes, spaceModelGeometryRecord, validateModelPackage, assertManifestCapacity,
    validateEngineeringDraft, validateEngineeringDrafts, validateProjectCapabilities, nativeReaderCapabilities, assertProjectCapabilities, sceneCapabilities, stripIdentityLedger, restoreAfterProbe,
    validateFaceProjection, validateFaceProjectionRefs, validateProjectObjectRefs, validateEvidenceTargets, supportedFormats, projectFormat, reference, pack, unpack, readForImport, ContextHistory };
});
