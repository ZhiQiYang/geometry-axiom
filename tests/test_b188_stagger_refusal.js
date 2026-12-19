'use strict';
/* B18-8 R18 presentation contract. Native evidence lives in the companion
 * Python suite. This renderer executes shipping closures in the finite DOM;
 * it is neither Chromium nor a replacement native implementation. */
const assert=require('node:assert/strict');
const test=require('node:test');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const messages=require('../geometry-web/refusal-messages.js');
const NEW='I24: 網格系統 0 的 u、v 兩軸都設了相位差。同一份網格只能有一軸錯開（D10b）；請只保留一軸的 stagger';
const LEGACY='I24: 網格系統 7 提交前後都是兩軸錯開，但 u 軸相位差由 400 改成 500。要改請先在同一筆編輯裡移除一軸，再改剩下那軸（D10b）';
function explained(raw,marker,context={}){
  const value=messages.explain(raw,context);
  assert.ok(value,marker+': exact known I24 refusal must reach the shared presenter');
  return value;
}
function freeze(value){
  if(value&&typeof value==='object'){Object.values(value).forEach(freeze);Object.freeze(value);}
  return value;
}
function render(raw){
  const reply={ok:true,history_changed:false,preview:{token:'b188-invalid',valid:false,
    command:'grid-system 0 name-hex 47 main-along none u repeat 0 2000 stagger 400 v repeat 0 1830 stagger 300',
    violations:[{clause:'I24',expected:'all world invariants pass',actual:raw}]}};
  const recovery={ok:true,preview:{token:'b188-corrected',valid:true,command:'corrected single-axis submission',violations:[]}};
  const child=spawnSync(process.execPath,[path.join(__dirname,'helpers/z4_refusal_render.js')],
    {input:JSON.stringify({reply,recovery}),encoding:'utf8',timeout:15000});
  assert.equal(child.status,0,'B188_R18_RENDER_EXECUTION: '+child.stderr);
  return JSON.parse(child.stdout);
}
test('B188_R18_NEW: new double-axis refusal has exact source, reason and repair',()=>{
  const message=explained(NEW,'B188_R18_NEW',{systemId:99,timber:88,ruleKey:2,cell:[55,66]});
  assert.equal(message.code,'STAGGER_TWO_AXES');assert.equal(message.clause,'I24');
  assert.equal(message.where,'網格系統 0／u、v 軸相位差','B188_R18_SOURCE_ZERO');
  assert.match(message.why,/這次.*兩軸/);assert.match(message.fix,/保留一軸/);
  assert.doesNotMatch(message.where,/99|88|規則|主格/,'B188_R18_NO_FOREIGN_CONTEXT');
  assert.equal(message.raw,NEW);
});
test('B188_R18_LEGACY: editing legacy values explains the same-edit recovery without banning replay',()=>{
  const message=explained(LEGACY,'B188_R18_LEGACY');
  assert.equal(message.code,'STAGGER_LEGACY_EDIT');assert.equal(message.clause,'I24');
  assert.equal(message.where,'網格系統 7／u 軸相位差');
  assert.match(message.why,/400.*500/);assert.match(message.fix,/同一筆編輯/);
  assert.match(message.fix,/移除另一軸.*再改/);
  assert.doesNotMatch(messages.primary(message),/舊資料.*無效|無法開啟|刪除.*網格/);
});
test('B188_R18_WRAPPER: exactly one native line wrapper retains byte-exact diagnostic',()=>{
  const raw='line 184: '+NEW;
  const message=explained(raw,'B188_R18_WRAPPER');
  assert.equal(message.raw,raw);
  const text=messages.text(raw);
  assert.ok(text.startsWith('位置：'));assert.ok(text.indexOf('修改：')<text.indexOf('診斷：'));
  assert.ok(text.endsWith('原文：'+raw));
});
test('B188_R18_INTEGER: signed native offsets are never rounded through JavaScript Number',()=>{
  const old='-9223372036854775808',next='9223372036854775807';
  const raw=LEGACY.replace('u 軸','v 軸').replace('400 改成 500',old+' 改成 '+next);
  const message=explained(raw,'B188_R18_INTEGER');
  assert.equal(message.where,'網格系統 7／v 軸相位差');
  assert.ok(message.why.includes(old));assert.ok(message.why.includes(next));assert.equal(message.raw,raw);
});
test('B188_R18_UNKNOWN: incomplete, extended and different I24 reasons retain exact raw fallback',()=>{
  const variants=[NEW+'\n',NEW+'\r\n',NEW+' future',NEW.replace('系統 0 ','系統 00 '),
    'line 1: line 2: '+NEW,' '+NEW,NEW+' ',LEGACY.replace('u 軸','w 軸'),
    LEGACY.replace('400 改成','0400 改成'),LEGACY.replace('400 改成','-0 改成'),
    'I24: 相位差提交缺少前後來源，不能比較，一律拒絕','I24: future constraint','',null,0];
  for(const raw of variants){assert.equal(messages.explain(raw),null);assert.equal(messages.text(raw),raw);}
});
test('B188_R18_IMMUTABLE: frozen caller state is preserved',()=>{
  const context=freeze({systemId:99,issue:{actual:NEW,clause:'I24',expected:'all world invariants pass'},cell:[1,2]});
  const before=JSON.stringify(context);
  messages.text(NEW,context);messages.explain(LEGACY,context);
  assert.equal(JSON.stringify(context),before);
});
for(const [name,raw,source] of [['NEW_UI',NEW,'0'],['LEGACY_UI',LEGACY,'7']]){
  test('B188_R18_'+name+': invalid preview offers a return path, then accepts corrected owner',()=>{
    const shown=render(raw);
    assert.equal(shown.replyUnchanged,true);assert.equal(shown.confirmDisabled,true);
    assert.equal(shown.cancelText,'返回修改');assert.equal(shown.cancelFocused,true);
    assert.deepEqual(shown.calls,[{action:'cancel',token:'b188-invalid'}]);
    assert.equal(shown.cancelResult.ok,false);assert.equal(shown.dialogRemoved,true);
    assert.deepEqual(shown.recoveryCalls,[{action:'confirm',token:'b188-corrected'}]);
    assert.equal(shown.recoveryResult.ok,true);assert.equal(shown.recoveryDialogRemoved,true);
    assert.match(shown.primary,new RegExp('^位置：網格系統 '+source+'／[^\\n]+\\n原因：[^\\n]+\\n修改：[^\\n]+$'),
      'B188_R18_'+name+'_HUMAN_PRIMARY');
    assert.doesNotMatch(shown.primary,/all world invariants pass|I24:|stagger/,'B188_R18_'+name+'_RAW_SECONDARY');
    assert.ok(shown.allText.includes(raw),'B188_R18_'+name+'_RAW_RETAINED');
  });
}
