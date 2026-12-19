'use strict';
/* Z4 presentation contract. Native-trigger/World/history tests live separately.
 * On T-only main, the absent presentation module deliberately behaves like the
 * existing raw-message path. A missing file is never the expected red. */
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const moduleFile = path.join(root, 'geometry-web/refusal-messages.js');
const read = name => fs.readFileSync(path.join(root, name), 'utf8');
const rawFallback = Object.freeze({explain: () => null, text: raw => raw});
const messages = fs.existsSync(moduleFile) ? require(moduleFile) : rawFallback;
const clone = value => JSON.parse(JSON.stringify(value));
function frozen(value) {
  if (value && typeof value === 'object') {
    Object.values(value).forEach(frozen);
    Object.freeze(value);
  }
  return value;
}
function known(raw, context, marker) {
  const explanation = messages.explain(raw, context);
  assert.ok(explanation, marker + ': known native refusal must have an explanation');
  return explanation;
}

test('Z4_MESSAGE_KNOWN: ten distinct native reasons provide location, reason and repair before code', () => {
  const cases = [
    ['I25a: DIVISION_NOT_EXACT source 7 rule 2', 'DIVISION_NOT_EXACT', /整除|整數毫米/],
    ['I25a: DIVISION_RANGE source 7 rule 2', 'DIVISION_RANGE', /1～65|1.?65/],
    ['I25a: SOURCE_KIND source 7 rule 2', 'SOURCE_KIND', /無限重複|錯縫/],
    ['I25a: RULE_REFERENCED source 7 rule 2', 'RULE_REFERENCED', /引用/],
    ['I25a: RULE_MISSING source 7 rule 2', 'RULE_MISSING', /不存在/],
    ['I25a: INDEX_RANGE source 7 rule 2', 'INDEX_RANGE', /索引/],
    ['I25a: SELECTOR_MISS source 7 rule 2', 'SELECTOR_MISS', /不涵蓋/],
    ['I25a: RULE_OVERLAP source 7 rules 2/3', 'RULE_OVERLAP', /重疊/],
    ['I25a: MANUAL_CONFLICT source 7 rule 2 manual 12 parent 10 cell (-2,1)', 'MANUAL_CONFLICT', /手動子格.*來源子規則|來源子規則.*手動子格/],
    ['R32: QUERY_CAPACITY requires 81 cells; limit 64', 'QUERY_CAPACITY', /81.*64/]
  ];
  for (const [raw, code, reason] of cases) {
    const message = known(raw, {systemId:7, ruleKey:2}, 'Z4_MESSAGE_KNOWN_' + code);
    assert.equal(message.code, code, 'Z4_MESSAGE_CODE_' + code);
    assert.equal(message.clause, code === 'QUERY_CAPACITY' ? 'R32' : 'I25a');
    assert.match(message.where, /來源 7/, 'Z4_MESSAGE_LOCATION_' + code);
    assert.match(message.why, reason, 'Z4_MESSAGE_REASON_' + code);
    assert.match(message.fix, /[\u3400-\u9fff]/, 'Z4_MESSAGE_REPAIR_' + code);
    assert.ok(message.fix.length > 15, 'Z4_MESSAGE_REPAIR_DETAIL_' + code);
    assert.equal(message.raw, raw, 'Z4_MESSAGE_RAW_' + code);
    const text = messages.text(raw, {systemId:7, ruleKey:2});
    assert.ok(text.startsWith('位置：'), 'Z4_MESSAGE_FIRST_LOCATION_' + code);
    assert.ok(text.indexOf('原因：') < text.indexOf('修改：'), 'Z4_MESSAGE_REASON_THEN_REPAIR_' + code);
    assert.ok(text.indexOf('修改：') < text.indexOf('診斷：'), 'Z4_MESSAGE_CODE_SECONDARY_' + code);
    assert.ok(text.endsWith('原文：' + raw), 'Z4_MESSAGE_RAW_DETAIL_' + code);
  }
});

test('Z4_MESSAGE_MANUAL_CONFLICT_PARENT: the parent id names a grid, not a cell', () => {
  const raw = 'I25a: MANUAL_CONFLICT source 7 rule 2 manual 12 parent 10 cell (-2,1)';
  const primary = messages.primary?.(known(raw, {}, 'Z4_MESSAGE_MANUAL_CONFLICT_PARENT')) || '';
  assert.ok(!primary.includes('父格 ') && primary.includes('父網格 10／主格 (-2, 1)'),
    'Z4_MESSAGE_MANUAL_CONFLICT_PARENT: ' + primary);
});

test('Z4_MESSAGE_RULE_OVERLAP_SCOPE: use the editor label for all-cells', () => {
  const raw = 'I25a: RULE_OVERLAP source 7 rules 2/3';
  const {fix} = known(raw, {}, 'Z4_MESSAGE_RULE_OVERLAP_SCOPE');
  assert.ok(fix.includes('「每個主格」規則') && !fix.includes('全域規則'), 'Z4_MESSAGE_RULE_OVERLAP_SCOPE: ' + fix);
});

test('unknown variants and same-code capability/budget reasons preserve their exact raw bytes', () => {
  const capability = 'I25a: SOURCE_KIND requires grid-subdivision-rules/2 capability for REPEAT_PANEL source rules';
  const base = 'I25a: RULE_MISSING source 7 rule 2';
  const unknown = [
    capability,
    'line 5: ' + capability,
    'R32: QUERY_CAPACITY requires 2 segments; limit 1',
    'R32: QUERY_CAPACITY requires 2 lines; limit 1',
    'R32: QUERY_CAPACITY exceeds cell budget',
    'R32: QUERY_CAPACITY',
    'I25a: SOURCE_KIND source 7 rule 2; requires a later capability',
    base + '; future constraint',
    base + '\n',
    base + '\r\n',
    'prefix: ' + base,
    'line 1: line 2: ' + base,
    ' ' + base,
    base + ' ',
    'I25a: FUTURE_RULE source 7 rule 2',
    'I25a: RULE_MISSING source 07 rule 2',
    'I25a: RULE_MISSING source 7 rule 02',
    '', null, undefined, 0, frozen({code:'RULE_MISSING', error:base})
  ];
  for (const raw of unknown) {
    assert.equal(messages.explain(raw, {systemId:7, ruleKey:2}), null, 'Z4_FALLBACK_EXPLAIN: ' + String(raw));
    assert.equal(messages.text(raw, {systemId:7, ruleKey:2}), raw, 'Z4_FALLBACK_BYTES: ' + String(raw));
  }
});

test('Z4_MESSAGE_LINE_WRAPPER: one native line wrapper preserves the original diagnostic', () => {
  const raw = 'line 184: I25a: DIVISION_NOT_EXACT source 7 rule 2';
  const message = known(raw, {}, 'Z4_MESSAGE_LINE_WRAPPER');
  assert.equal(message.code, 'DIVISION_NOT_EXACT');
  assert.equal(message.raw, raw);
  assert.match(message.where, /來源 7.*規則 2/);
  assert.ok(messages.text(raw).endsWith(raw), 'Z4_MESSAGE_WRAPPER_RAW_PRESERVED');
});

test('Z4_MESSAGE_ZERO_ID: source zero is real but rule zero is not an invented target', () => {
  const raw = 'I25a: DIVISION_RANGE source 0 rule 0';
  const message = known(raw, {}, 'Z4_MESSAGE_ZERO_ID');
  assert.match(message.where, /來源 0(?:$|／)/);
  assert.doesNotMatch(message.where, /規則 0|來源未確認|角材 0/, 'Z4_MESSAGE_RULE_ZERO_SENTINEL');
  const unspecified = known('R32: QUERY_CAPACITY requires 81 cells; limit 64', {}, 'Z4_MESSAGE_UNCONFIRMED_LOCATION');
  assert.match(unspecified.where, /來源未確認/);
  assert.doesNotMatch(unspecified.where, /來源 0|規則 \d|主格 \(/);
});

test('Z4_MESSAGE_MISSING_CONTEXT: a short missing-rule reason needs the actual command target', () => {
  const raw = 'I25a: RULE_MISSING';
  for (const context of [{}, {systemId:7}, {ruleKey:2}, {systemId:7,ruleKey:0}, {command:'grid-source-rule 7'}]) {
    assert.equal(messages.explain(raw, context), null, 'Z4_FALLBACK_MISSING_CONTEXT');
    assert.equal(messages.text(raw, context), raw, 'Z4_FALLBACK_MISSING_CONTEXT_BYTES');
  }
  const edit = known(raw, {command:'grid-source-rule 7 key 2 name-hex 72 selector all-cells divide 3 2'}, 'Z4_MESSAGE_EDIT_COMMAND_CONTEXT');
  assert.match(edit.where, /來源 7.*規則 2/);
  assert.doesNotMatch(edit.where, /主格|角材/);
  const place = known(raw, {command:'place 9 on 1 at-line rule 10 0 2 -2 1 u 0 +v +n'}, 'Z4_MESSAGE_PLACE_COMMAND_CONTEXT');
  assert.match(place.where, /角材 9.*來源 0.*規則 2.*主格 \(-2, 1\).*u 子線 0/);
});

test('Z4_MESSAGE_EXACT_INTEGER: R32 capacity counts remain exact decimal strings beyond JS safe integers', () => {
  const count = '18446744073709551615';
  const limit = '9007199254740993';
  const raw = `R32: QUERY_CAPACITY requires ${count} cells; limit ${limit}`;
  const message = known(raw, {systemId:'0'}, 'Z4_MESSAGE_EXACT_INTEGER');
  assert.ok(message.why.includes(count), 'Z4_MESSAGE_EXACT_REQUIRED_COUNT');
  assert.ok(message.why.includes(limit), 'Z4_MESSAGE_EXACT_LIMIT_COUNT');
  assert.doesNotMatch(message.why, /18446744073709552000|9007199254740992|e\+\d/i);
  assert.equal(message.raw, raw);
});

test('Z4_MESSAGE_CONTEXT_OWNERSHIP: conflicting context cannot lend another source its cell or timber', () => {
  const raw = 'I25a: INDEX_RANGE source 7 rule 2';
  const conflicts = [
    {systemId:99, ruleKey:2, cell:[55,66], timber:88},
    {systemId:7, ruleKey:9, cell:[55,66], timber:88},
    {systemId:99, ruleKey:9, cell:[55,66], timber:88,
      command:'grid-source-rule 7 key 2 name-hex 72 selector all-cells divide 3 2'}
  ];
  for (const context of conflicts) {
    const message = known(raw, context, 'Z4_MESSAGE_CONTEXT_OWNERSHIP');
    assert.match(message.where, /來源 7.*規則 2/);
    assert.doesNotMatch(message.where, /主格|角材|55|66|88|99/, 'Z4_MESSAGE_NO_FOREIGN_CELL');
  }
  const same = known(raw, {systemId:7,ruleKey:2,cell:[-2,1],timber:9}, 'Z4_MESSAGE_MATCHED_CONTEXT');
  assert.match(same.where, /角材 9.*主格 \(-2, 1\)/);
});

test('presentation preserves caller data, including frozen nested native diagnostics', () => {
  const context = frozen({systemId:7, ruleKey:2, cell:[-2,1],
    issue:{timber:9, clause:'I25a', expected:'original expectation', actual:'original actual'},
    command:'place 9 on 1 at-line rule 10 7 2 -2 1 u 0 +v +n'});
  const before = clone(context);
  for (const raw of ['I25a: INDEX_RANGE source 7 rule 2', 'I25a: RULE_MISSING', 'unknown native diagnostic']) {
    const explanation = messages.explain(raw, context);
    messages.text(raw, context);
    if (explanation && typeof messages.primary === 'function') messages.primary(explanation);
    assert.deepEqual(context, before, 'Z4_PRESENTATION_INPUT_UNCHANGED');
  }
});

test('Z4_GRID_QUERY_MESSAGES: live query presents known replies and separates them from unknown ones', async () => {
  // Exercise refresh() -> query() -> draw(); the VM supplies only the viewport,
  // snapshot pin and bridge replies. P4924 separately drives a real cell refusal.
  const raw = 'R32: QUERY_CAPACITY requires 81 cells; limit 64';
  const unknown = 'test-only unknown diagnostic';
  const snapshot = {ok:true, revision:1, sourceFingerprint:'pinned'};
  const requests = [];
  const note = {classList:{toggle(){}}};
  let scheduled;
  const browser = {
    window:{GeometryRefusalMessages:messages},
    $: id => ({feRuleDensity:note, faceEditorViewport:{getBoundingClientRect:()=>({width:600,height:400})}})[id],
    ReferenceWorkspace:{getEvidenceState:()=>({}), history:{frame:1}, context:()=>snapshot},
    GeometryProject:{Features:{gridSourceKey:source=>source.id}},
    SourceInspector:{index:()=>({})},
    oc:{edit:{}, focus:{t:'face'}, gridSystems:[{id:7, rules:[{ruleKey:1},{ruleKey:2}]}]},
    fe:{panX:0, panY:0, zoom:1, grids:[{id:10, sourceSystem:7}], timberReferenceData:snapshot},
    setTimeout: callback => { scheduled = callback; },
    drawFaceEditor: () => browser.window.GridRuleLines.draw(),
    apiRequest: async command => {
      requests.push(command);
      return command === 'source-inspect' ? snapshot : {ok:false, error:command.includes(' rule 1 ') ? raw : unknown};
    }
  };
  vm.runInNewContext(read('geometry-web/grid-rule-lines.js'), browser, {filename:'grid-rule-lines.js', timeout:1000});
  browser.window.GridRuleLines.refresh();
  await scheduled();
  assert.deepEqual(requests, ['source-inspect', 'grid-rule-query grid 10 rule 1 rect 0 0 600 400 mode sample limit 32',
    'grid-rule-query grid 10 rule 2 rect 0 0 600 400 mode sample limit 32', 'source-inspect']);
  assert.equal(note.hidden, false);
  assert.match(note.textContent, /^位置：來源 7／規則 1／子線查詢\n原因：[^\n]+\n修改：[^\n]+\n診斷：QUERY_CAPACITY · R32\n原文：R32: QUERY_CAPACITY requires 81 cells; limit 64/,
    'Z4_GRID_QUERY_PRESENTATION');
  assert.ok(note.textContent.endsWith('原文：' + raw + '\n\n來源 7／rule 2：' + unknown),
    'Z4_GRID_QUERY_MESSAGE_BOUNDARY: ' + note.textContent);
});

test('Z4_MESSAGE_LOAD_ORDER: the real page loads the shared presenter once before its consumers', () => {
  const html = read('geometry-web/index.html');
  const scripts = Array.from(html.matchAll(/<script\b[^>]*\bsrc=["']([^"']+)["'][^>]*>/gi), match => match[1]);
  const presenter = scripts.indexOf('refusal-messages.js');
  assert.equal(scripts.filter(name => name === 'refusal-messages.js').length, 1, 'Z4_MESSAGE_LOAD_ORDER_ONCE');
  for (const consumer of ['reference-ui.js', 'grid-rule-lines.js', 'app.js']) {
    assert.ok(scripts.indexOf(consumer) > presenter, 'Z4_MESSAGE_LOAD_ORDER_' + consumer);
  }
  const browser = {window:{}};
  vm.runInNewContext(read('geometry-web/refusal-messages.js'), browser, {filename:'refusal-messages.js', timeout:1000});
  assert.equal(typeof browser.window.GeometryRefusalMessages?.explain, 'function', 'Z4_MESSAGE_BROWSER_EXPORT');
  const native = 'I25a: RULE_MISSING source 7 rule 2';
  assert.equal(browser.window.GeometryRefusalMessages.text(native), messages.text(native), 'Z4_MESSAGE_NODE_BROWSER_PARITY');
});

test('Z4_WORKSPACE_HARD_REFUSAL: the actual no-preview commit exit explains the target and retains unknown text', async () => {
  // Expose the production closure's commit and owner setter without replacing
  // its current-owner guard, transport or refusal branch. No browser claim.
  const {createDOM} = require('./_model_update_dom.js');
  const {document} = createDOM(), context = {}, contextToken = 'same-project';
  const status = document.createElement('p');status.id='igStatus';document.body.append(status);
  const calls = [], replies = [
    frozen({ok:false,error:'I25a: RULE_MISSING'}),
    frozen({ok:false,error:'I25a: RULE_MISSING; future reason'})
  ];
  const sandbox = {document,TextEncoder,oc:{gridBindings:[]},GeometryProject:{Features:{}},
    ReferenceWorkspace:{escape:String,context:()=>context,getProjectState:()=>({contextToken})},
    window:{GeometryRefusalMessages:messages,addEventListener(){}},
    apiRequest:async command=>{calls.push(command);return replies.shift();}};
  const source=read('geometry-web/grid-system-workspace.js'), seam='window.InfiniteGridWorkspace={';
  assert.equal(source.split(seam).length,2,'Z4_WORKSPACE_SINGLE_EXPORT');
  vm.runInNewContext(source.replace(seam,seam+'__z4:{commit,setState:value=>{state=value;}},'),sandbox,
    {filename:'grid-system-workspace.production.js',timeout:1000});
  const state=frozen({context,contextToken}), workspace=sandbox.window.InfiniteGridWorkspace.__z4;
  workspace.setState(state);document.getElementById('infiniteGridWorkspace').open=true;
  const command='grid-source-rule 7 key 2 name-hex 72 selector all-cells divide 3 2';
  let error;
  try{await workspace.commit(state,command,'修改規則');}catch(caught){error=caught;}
  assert.match(error?.message||'',/^位置：來源 7／規則 2\n原因：[^\n]+\n修改：[^\n]+/,
    'Z4_WORKSPACE_HARD_REFUSAL_WHERE');
  assert.ok(error.message.endsWith('原文：I25a: RULE_MISSING'),'Z4_WORKSPACE_HARD_REFUSAL_RAW');
  try{await workspace.commit(state,command,'修改規則');}catch(caught){error=caught;}
  assert.equal(error?.message,'I25a: RULE_MISSING; future reason','Z4_WORKSPACE_UNKNOWN_RAW');
  assert.deepEqual(calls,['line preview '+command,'line preview '+command],
    'Z4_WORKSPACE_HARD_REFUSAL_NO_CANCEL_OR_COMMIT');
});

test('existing D16a exact expectation translation and unknown expectation fallback remain intact', () => {
  const context = {window:{GeometryRefusalMessages:messages},
    document:{getElementById:()=>({addEventListener(){}})}};
  vm.runInNewContext(read('geometry-web/reference-ui.js'), context, {filename:'reference-ui.js', timeout:1000});
  const expected = 'two real end faces with opposite normals, one plane and positive contact';
  const knownIssue = frozen({clause:'D16a', expected, actual:'native P1-A diagnostic'});
  assert.equal(context.referenceImpactExpected(knownIssue), '兩個真實端面須法向相反、位於同一平面，且有正長度接觸。');
  assert.equal(context.referenceImpactExpected({...knownIssue, clause:'future-clause'}), expected);
  assert.equal(context.referenceImpactExpected({...knownIssue, expected:expected + '; future constraint'}), expected + '; future constraint');
  assert.equal(messages.explain(knownIssue.actual, {issue:knownIssue}), null);
  assert.equal(messages.text(knownIssue.actual, {issue:knownIssue}), knownIssue.actual);
  assert.equal(knownIssue.expected, expected);
});
