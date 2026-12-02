/* Presentation of known native refusals. Native validation and raw diagnostics
 * remain authoritative; a code alone never chooses a translation. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  if(root)root.GeometryRefusalMessages=api;
})(typeof window==='undefined'?null:window,function(){
  'use strict';
  const full=(pattern,text)=>{const match=pattern.exec(text);return match&&match[0]===text?match:null;};
  const unsigned=value=>full(/^(0|[1-9]\d*)$/,String(value??''))?String(value):null;
  const positive=value=>{const text=unsigned(value);return text&&text!=='0'?text:null;};
  const cellValue=value=>full(/^(0|-?[1-9]\d*)$/,String(value??''))?String(value):null;
  function contextOf(context){
    const out={systemId:unsigned(context.systemId),ruleKey:positive(context.ruleKey),
      timber:positive(context.timber??context.issue?.timber)};
    if(Array.isArray(context.cell)&&context.cell.length===2&&context.cell.every(v=>cellValue(v)!==null))
      out.cell=context.cell.map(String);
    const command=typeof context.command==='string'?context.command:'';
    const edit=/^grid-source-rule (0|[1-9]\d*) key ([1-9]\d*)(?: |$)/.exec(command);
    if(edit){
      if(out.systemId!==null&&out.systemId!==edit[1]||out.ruleKey&&out.ruleKey!==edit[2]){
        delete out.cell;out.timber=null;
      }
      out.systemId=edit[1];out.ruleKey=edit[2];
    }
    const place=/^place (0|[1-9]\d*) on (0|[1-9]\d*) at-line rule (0|[1-9]\d*) (0|[1-9]\d*) ([1-9]\d*) (0|-?[1-9]\d*) (0|-?[1-9]\d*) ([uv]) (0|[1-9]\d*)(?: |$)/.exec(command);
    if(place){out.timber=place[1];out.systemId=place[4];out.ruleKey=place[5];out.cell=[place[6],place[7]];out.axis=place[8];out.innerIndex=place[9];}
    return out;
  }
  function location(context){
    const parts=[];
    if(context.timber!==null&&context.timber!==undefined)parts.push('角材 '+context.timber);
    parts.push(context.systemId!==null&&context.systemId!==undefined?'來源 '+context.systemId:'來源未確認');
    if(context.ruleKey)parts.push('規則 '+context.ruleKey);
    if(context.cell)parts.push('主格 ('+context.cell.join(', ')+')');
    if(context.axis)parts.push(context.axis+' 子線 '+context.innerIndex);
    return parts.join('／');
  }
  function explain(raw,context={}){
    if(typeof raw!=='string')return null;
    // Only the native line wrapper is optional. Full-string matching below
    // preserves capability errors, future variants and unknown suffixes.
    const native=raw.replace(/^line [0-9]+: /,''),target=contextOf(context);
    const make=(code,clause,where,why,fix)=>({code,clause,where,why,fix,raw});
    let match=full(/^I24: 網格系統 (0|[1-9]\d*) 的 u、v 兩軸都設了相位差。同一份網格只能有一軸錯開（D10b）；請只保留一軸的 stagger$/,native);
    if(match)return make('STAGGER_TWO_AXES','I24',`網格系統 ${match[1]}／u、v 軸相位差`,
      '這次編輯讓 u、v 兩軸同時設了相位差；新提交只能有一軸錯開。',
      '返回網格設定，只保留一軸的相位差，移除另一軸的相位差後再重新預覽。');
    match=full(/^I24: 網格系統 (0|[1-9]\d*) 提交前後都是兩軸錯開，但 ([uv]) 軸相位差由 (0|-?[1-9]\d*) 改成 (0|-?[1-9]\d*)。要改請先在同一筆編輯裡移除一軸，再改剩下那軸（D10b）$/,native);
    if(match)return make('STAGGER_LEGACY_EDIT','I24',`網格系統 ${match[1]}／${match[2]} 軸相位差`,
      `這份舊資料原有兩軸相位差；這次將 ${match[2]} 軸由 ${match[3]} 改成 ${match[4]}，同時保留了另一軸的相位差。`,
      '返回網格設定，在同一筆編輯裡先移除另一軸的相位差，再改要保留的那一軸，最後重新預覽。');
    match=full(/^I25a: (DIVISION_NOT_EXACT|DIVISION_RANGE|SOURCE_KIND|RULE_REFERENCED|RULE_MISSING|INDEX_RANGE|SELECTOR_MISS) source (0|[1-9]\d*) rule (0|[1-9]\d*)$/,native);
    if(match){
      const code=match[1],source=match[2],rule=positive(match[3]);
      // A context for a different source/rule must not misattribute a cell.
      const same=(target.systemId===null||target.systemId===source)&&(!target.ruleKey||target.ruleKey===rule);
      const at={...(same?target:{}),systemId:source,ruleKey:rule};
      const where=location(at);
      if(code==='DIVISION_NOT_EXACT')return make(code,'I25a',where,
        '來源主格的格距不能被目前的等分數整除；子線必須落在整數毫米。',
        '修改 u／v 等分數，讓各軸格距可整除；若要修改來源格距，先核對受影響的配置後再預覽。');
      if(code==='DIVISION_RANGE')return make(code,'I25a',where,
        'u／v 等分數必須各為 1～65 的整數，而且至少一軸大於 1。',
        '修改等分數到上述範圍，再重新預覽。');
      if(code==='SOURCE_KIND')return make(code,'I25a',where,
        '目前來源不符合子規則所需的雙軸無限重複、無錯縫條件。',
        '改選兩軸皆為無限重複格距或板寬加縫的無錯縫來源；若沒有合適來源，先新增來源，再建立子規則。');
      if(code==='RULE_REFERENCED')return make(code,'I25a',where,
        '已有物件引用這條規則的子線，不能變更等分數、範圍或刪除規則。',
        '先修改或移除使用這些子線的放置／參考線引用，再修改規則並預覽；只改規則名稱可保留引用。');
      if(code==='RULE_MISSING')return make(code,'I25a',where,
        '這條來源子規則不存在，不能繼續使用原來的規則編號。',
        '重新讀取來源，選擇現有規則；若要新增，請從建立子規則開始。');
      if(code==='INDEX_RANGE')return make(code,'I25a',where,
        '所選子線索引不存在於這條規則目前的等分結果。',
        '重新查詢該主格的子線，選擇存在的索引，再預覽放置或參考線。');
      if(code==='SELECTOR_MISS')return make(code,'I25a',where,
        '這條規則不涵蓋所選主格，無法取得該格的子線。',
        '查詢規則涵蓋的主格，或選擇涵蓋目前格子的規則；修改範圍前先核對既有引用。');
    }
    match=full(/^I25a: RULE_OVERLAP source (0|[1-9]\d*) rules ([1-9]\d*)\/([1-9]\d*)$/,native);
    if(match)return make('RULE_OVERLAP','I25a',`來源 ${match[1]}／規則 ${match[2]}、${match[3]}`,
      '兩條規則涵蓋同一主格，範圍重疊。',
      '保留其中一條，或修改規則範圍以避開同一格；「每個主格」規則不能與其他規則並存。');
    match=full(/^I25a: MANUAL_CONFLICT source (0|[1-9]\d*) rule ([1-9]\d*) manual (0|[1-9]\d*) parent (0|[1-9]\d*) cell \((0|-?[1-9]\d*),(0|-?[1-9]\d*)\)$/,native);
    if(match)return make('MANUAL_CONFLICT','I25a',`來源 ${match[1]}／規則 ${match[2]}／父網格 ${match[4]}／主格 (${match[5]}, ${match[6]})／手動子格 ${match[3]}`,
      '同一主格的手動子格與來源子規則互相衝突。',
      '取消這次變更，改選沒有衝突的主格；或先移除手動子格／修改來源規則範圍，再重新預覽。');
    if(native==='I25a: RULE_MISSING'&&target.systemId!==null&&target.ruleKey)
      return make('RULE_MISSING','I25a',location(target),
        '這條來源子規則不存在，不能繼續使用原來的規則編號。',
        '重新讀取來源，選擇現有規則；若要新增，請從建立子規則開始。');
    match=full(/^R32: QUERY_CAPACITY requires ([0-9]+) cells; limit ([0-9]+)$/,native);
    if(match){return make('QUERY_CAPACITY','R32',location(target)+'／子線查詢',
      `完整查詢需要 ${match[1]} 格，超過本次上限 ${match[2]} 格。`,
      '縮小查詢範圍或分區查詢；若改用抽樣，結果不完整，僅供檢視。');}
    return null;
  }
  const primary=message=>`位置：${message.where}\n原因：${message.why}\n修改：${message.fix}`;
  function text(raw,context){
    const message=explain(raw,context);
    return message?primary(message)+`\n診斷：${message.code} · ${message.clause}\n原文：${message.raw}`:raw;
  }
  return Object.freeze({explain,primary,text});
});
