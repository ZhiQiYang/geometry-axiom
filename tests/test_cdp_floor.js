/* Run with node --test tests/test_cdp_floor.js.
   cdp_floor.js 是 cdp_test.js「每段斷言數地板」的純比對邏輯;這裡不啟動瀏覽器。 */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const F = require('../geometry-web/cdp_floor.js');

// The document driver owns a separate browser run. Its startup must not need
// Canvas measurement receipts, while the complete Canvas entry points still do.
const os = require('node:os');
const vm = require('node:vm');
const {createRequire} = require('node:module');
const driver = require('../geometry-web/cdp_test.js');
const canvasShards = require('../geometry-web/canvas_shards.js');
const isolatedEnvironment = () => ({
  GEOMETRY_TEST_URL:'http://127.0.0.1:18839/',
  GEOMETRY_FEEDBACK_DIR:path.join(os.tmpdir(),'documents-configuration-regression')
});
function documentConfiguration(env) {
  const file=path.join(__dirname,'../geometry-web/documents_browser_test.js');
  const source=fs.readFileSync(file,'utf8'),end=source.indexOf('const output=');
  assert.ok(end>0,'DOCUMENTS_BOOTSTRAP_BOUNDARY');
  const previous=process.env;
  try {
    process.env=env;
    return vm.runInNewContext(source.slice(0,end)+'\n;cfg;',{
      require:createRequire(file),process
    },{filename:file});
  } finally {process.env=previous;}
}
function withMissingCanvasReceipt(check) {
  // C3S：正式分片入口改讀三片執行計畫（loadShardPlan），full 仍讀完整序列（loadPlan）；
  // 兩個入口都經過同一個收據閘門，所以兩個都換成缺收據的替身。
  const original=canvasShards.loadPlan,originalShardPlan=canvasShards.loadShardPlan;
  const missing=Object.assign(Error('R386_CANVAS_COST_RECEIPT_REQUIRED: fixture'),{
    code:'R386_CANVAS_COST_RECEIPT_REQUIRED'
  });
  let calls=0;
  canvasShards.loadPlan=canvasShards.loadShardPlan=()=>{calls++;throw missing;};
  try {check(missing,()=>calls);} finally {canvasShards.loadPlan=original;canvasShards.loadShardPlan=originalShardPlan;}
}

test('DOCUMENTS_STARTUP_INDEPENDENT_OF_CANVAS_RECEIPTS',()=>{
  withMissingCanvasReceipt((_missing,calls)=>{
    const env=isolatedEnvironment(),cfg=documentConfiguration(env);
    assert.equal(cfg.url,env.GEOMETRY_TEST_URL);
    assert.equal(cfg.feedbackDirectory,env.GEOMETRY_FEEDBACK_DIR);
    assert.equal(calls(),0,'documents must not load a Canvas shard plan');
  });
});

test('CANVAS_FULL_AND_SHARD_KEEP_MISSING_RECEIPT_GATE',()=>{
  withMissingCanvasReceipt((missing,calls)=>{
    const env=isolatedEnvironment();
    for(const config of [env,{...env,GEOMETRY_CDP_SHARD:'1/3'}])
      assert.throws(()=>driver.runConfiguration(config),error=>error===missing);
    assert.equal(calls(),2,'both formal Canvas paths must verify their plan');
  });
});

test('DOCUMENTS_STARTUP_KEEP_ISOLATED_SERVICE_GATES',()=>{
  for(const [overrides,reason] of [
    [{GEOMETRY_TEST_URL:undefined},/GEOMETRY_TEST_URL is required/],
    [{GEOMETRY_TEST_URL:'file:///tmp/scene'},/HTTP\(S\)/],
    [{GEOMETRY_CDP_PORT:'0'},/integer from 1 to 65535/],
    [{GEOMETRY_CDP_PORT:'65536'},/integer from 1 to 65535/],
    [{GEOMETRY_FEEDBACK_DIR:undefined},/isolated server feedback/],
    [{GEOMETRY_FEEDBACK_DIR:'relative-feedback'},/isolated server feedback/],
    [{GEOMETRY_FEEDBACK_DIR:os.tmpdir()},/dedicated directory under TEMP/],
    [{GEOMETRY_FEEDBACK_DIR:path.dirname(os.tmpdir())},/dedicated directory under TEMP/]
  ]) {
    assert.throws(()=>documentConfiguration({...isolatedEnvironment(),...overrides}),reason);
  }
});

const golden = () => ({schema: F.GOLDEN_SCHEMA, mode: 'full', total: 60, sections: {Setup: 5, '1': 10, P3: 20, P48: 25}});
const actualOf = sections => ({sections});

test('全等 → 無差異', () => {
  assert.deepEqual(F.compare(golden(), actualOf({Setup: 5, '1': 10, P3: 20, P48: 25})), []);
});

test('某段數字變小 → 有差異,訊息指名該段與兩個數字', () => {
  const diffs = F.compare(golden(), actualOf({Setup: 5, '1': 10, P3: 19, P48: 25}));
  assert.equal(diffs.length, 1);
  assert.equal(diffs[0].kind, 'changed');
  assert.equal(diffs[0].section, 'P3');
  assert.match(diffs[0].message, /^段 P3:預期 20,實得 19/);
});

test('某段數字變大 → 有差異(嚴格相等,新增斷言須明確更新 golden)', () => {
  const diffs = F.compare(golden(), actualOf({Setup: 5, '1': 10, P3: 20, P48: 26}));
  assert.equal(diffs.length, 1);
  assert.equal(diffs[0].section, 'P48');
  assert.match(diffs[0].message, /預期 25,實得 26/);
  assert.match(diffs[0].message, /GEOMETRY_CDP_UPDATE_GOLDEN=1/);
});

test('某段消失 → 有差異', () => {
  const diffs = F.compare(golden(), actualOf({Setup: 5, '1': 10, P48: 25}));
  assert.equal(diffs.length, 1);
  assert.equal(diffs[0].kind, 'missing');
  assert.equal(diffs[0].section, 'P3');
  assert.match(diffs[0].message, /段 P3:預期 20,實得 0/);
});

test('多出 golden 沒有的段 → 有差異', () => {
  const diffs = F.compare(golden(), actualOf({Setup: 5, '1': 10, P3: 20, P48: 25, P99: 3}));
  assert.equal(diffs.length, 1);
  assert.equal(diffs[0].kind, 'extra');
  assert.equal(diffs[0].section, 'P99');
});

test('多種差異同時出現 → 逐條列出,不只報第一條', () => {
  const diffs = F.compare(golden(), actualOf({Setup: 4, P3: 20, P48: 25, P99: 1}));
  assert.deepEqual(diffs.map(d => d.kind + ':' + d.section).sort(),
    ['changed:Setup', 'extra:P99', 'missing:1']);
});

test('段被保留但計數為 0 與整段消失是兩回事,0 也要與 golden 相等', () => {
  const g = {sections: {A: 0, B: 3}};
  assert.deepEqual(F.compare(g, actualOf({A: 0, B: 3})), []);
  assert.equal(F.compare(g, actualOf({A: 1, B: 3}))[0].kind, 'changed');
  assert.equal(F.compare(g, actualOf({B: 3}))[0].kind, 'missing');
});

test('{min:N} 下限:達到(含超過)通過,低於才算差異;消失仍算差異', () => {
  const g = {sections: {X: {min: 4}, Y: 2}};
  assert.deepEqual(F.compare(g, actualOf({X: 4, Y: 2})), []);
  assert.deepEqual(F.compare(g, actualOf({X: 9, Y: 2})), []);
  const low = F.compare(g, actualOf({X: 3, Y: 2}));
  assert.equal(low.length, 1);
  assert.equal(low[0].kind, 'below-min');
  assert.match(low[0].message, /段 X:預期 ≥4,實得 3/);
  assert.equal(F.compare(g, actualOf({Y: 2}))[0].kind, 'missing');
});

test('golden 缺 sections 或 actual 缺 sections 不會丟例外', () => {
  assert.equal(F.compare({}, actualOf({A: 1}))[0].kind, 'extra');
  assert.equal(F.compare(golden(), {}).length, 4);
  assert.deepEqual(F.compare({}, {}), []);
});

test('sectionOf 只取主編號,子標頭歸到同一段', () => {
  const cases = {
    '=== Setup. 確認重置隔離驗收專案 ===': 'Setup',
    '=== 1. Phase 1 版面檢查點(§6) ===': '1',
    '=== 10. 三視圖覆層再開 ===': '10',
    '=== 9b. 點空間卡進入成員層 ===': '9',
    '=== P3-1. 已放置面(天花 surface 20)進入工作區 ===': 'P3',
    '=== P33. 主畫布外環邊 · 尺寸確認清單(§5.A.1.10) ===': 'P33',
    '=== P5b. 空間工作區投影 hover/pick ===': 'P5',
    '=== P8v2. 網格設計稿整合 ===': 'P8',
    '=== P48-6 孔邊 ===': 'P48',
    '=== P57–P61. PDF 與專案保存(GEO-198) ===': 'P57',
    '=== P73B. 網格延遲載入及切換邊界不吞草稿 ===': 'P73',
    '=== P72B. 更名保留相位差及來源 ===': 'P72B',
    '=== P72. 來源、配置與底部編輯面板 ===': 'P72',
    '=== P99Z. 未列入 STANDALONE_SECTIONS 的大寫後綴 ===': 'P99',
    '=== P76 畫布參數卡 ===': 'P76',
    '=== P77 原有組構流程 ===': 'P77',
    '=== R06 正式重複開間工作區與保存 ===': 'R06',
    '=== R06I 衍生重複開間與裁切合流保存 ===': 'R06I',
    '=== BF2. 一按就壞/會丟資料 ===': 'BF2'
  };
  for (const [header, name] of Object.entries(cases)) assert.equal(F.sectionOf(header), name, header);
  assert.equal(F.sectionOf('=== 結果:1482 通過斷言 ==='), null);
  assert.equal(F.sectionOf('P3-1 not a header'), null);
  assert.equal(F.sectionOf('=== R060 未登記段 ==='), null);
  assert.equal(F.sectionOf('=== R06IX 未登記段 ==='), null);
  assert.equal(F.sectionOf(undefined), null);
});

test('buildGolden 總數等於各段加總,且自己通過 validateGolden 與 compare', () => {
  const sections = {Setup: 3, P3: 7, P4: 0};
  const g = F.buildGolden(sections);
  assert.equal(g.total, 10);
  assert.equal(g.schema, F.GOLDEN_SCHEMA);
  assert.deepEqual(F.validateGolden(g), []);
  assert.deepEqual(F.compare(g, actualOf(sections)), []);
});

test('validateGolden 擋下格式錯誤', () => {
  assert.ok(F.validateGolden(null).length);
  assert.ok(F.validateGolden({schema: 'x', mode: 'full', sections: {}}).length);
  assert.ok(F.validateGolden({schema: F.GOLDEN_SCHEMA, mode: 'partial', sections: {}}).length);
  assert.ok(F.validateGolden({schema: F.GOLDEN_SCHEMA, mode: 'full', sections: {A: -1}}).length);
  assert.ok(F.validateGolden({schema: F.GOLDEN_SCHEMA, mode: 'full', sections: {A: 1.5}}).length);
  assert.ok(F.validateGolden({schema: F.GOLDEN_SCHEMA, mode: 'full', sections: {A: {min: 1, extra: 2}}}).length);
  assert.deepEqual(F.validateGolden({schema: F.GOLDEN_SCHEMA, mode: 'full', sections: {A: 1, B: {min: 2}}}), []);
});

test('已提交的 cdp_sections.golden.json 結構合格,且 total 等於各段加總(無 min 段時)', () => {
  const registry = require('../geometry-web/canvas_registry.js');
  const file = path.join(__dirname, '..', registry.META);
  assert.ok(fs.existsSync(file), '已提交的 golden 不可缺失');
  const g = registry.loadGolden();
  assert.deepEqual(F.validateGolden(g), []);
  const values = Object.values(g.sections);
  if (values.every(v => Number.isInteger(v))) assert.equal(g.total, values.reduce((a, b) => a + b, 0));
});
