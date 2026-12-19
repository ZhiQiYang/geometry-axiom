/* Y6 presentation only. The complete native message selects the explanation.
 * Unknown text, missing location, and same-code variants keep their exact bytes.
 * No candidate, source, World, history, policy or validation result is changed. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  if(root)root.NativeWorkflowRefusals=api;
})(typeof globalThis==='object'?globalThis:this,function(){
  'use strict';
  const validId=value=>Number.isSafeInteger(value)&&value>=0&&value<=4294967295;
  const framed=(context,field)=>validId(context.boundaryId)&&validId(context.on)?
    `下角材 · 邊界 #${context.boundaryId} · 承載面 #${context.on} · ${field}`:null;
  const filled=(context,field)=>validId(context.fillId)?`面材鋪排 #${context.fillId} · ${field}`:null;
  function explain(raw,context={}){
    if(typeof raw!=='string'||!context||typeof context!=='object')return null;
    let id,where,why,fix,match;
    if(context.flow==='framing'&&raw==='來源或 World 指紋已變更，請重新讀取'){
      id='SOURCE_STALE';where=framed(context,'來源');
      why='讀取後的來源或場景定義已變更，這次預覽仍使用舊資料。';
      fix='按「重新讀取來源」，重新明選框架、板材與門檻 X，再重新預覽。';
    }else if(context.flow==='framing'&&raw==='板寬、板長及板厚必須來自同一明選的固定 panel 版本'){
      id='PANEL_VERSION';where=framed(context,'板材來源');
      why='板寬、板長與板厚未能對應同一個明選的板材固定版本。';
      fix='選擇已發布且設有板厚的板材版本，把配方板寬與板長改成該版本的值並保存，再重新預覽。';
    }else if(context.flow==='framing'&&raw==='X 必須明選現存正 dimension ParameterRef；不可補隱藏預設'){
      id='THRESHOLD_REF';where=framed(context,'承接門檻 X');
      why='門檻 X 必須引用現存、可求值且大於 0 的尺寸欄位；目前來源不符合。';
      fix='在參數卡把所選尺寸欄位改為正值並確認，或明選另一個有效的正值尺寸欄位；重新讀取來源後再預覽。';
    }else if(context.flow==='framing'&&context.template?.id==='flat-ceiling'&&[1,2].includes(context.template.version)&&raw==='第一片只接受無孔矩形、且 World 無柱樑；主支不因障礙被切成多段'){
      id='SCOPE_SHAPE';where=framed(context,'矩形模板適用範圍');
      why='目前選用的無樑配方版本只接受無孔矩形，且整個場景不能有柱或樑；主支不會因障礙自動切段。';
      fix='檢查邊界與場景柱樑，改用符合上述範圍的來源；若要移除現有柱樑，須另行明確操作，再重新讀取來源並重新預覽。';
    }else if(context.flow==='framing'&&raw==='平釘天花首片只接受結構側朝上的水平框架'){
      id='FRAME_UP';where=framed(context,'框架方向');
      why='這次選定的框架不是此模板要求的水平、結構側朝上框架。';
      fix='明選符合設計的水平朝上框架，或先在面設定明確修正框架方向；重新讀取來源後再預覽。';
    }else if(context.flow==='framing'&&raw==='來源面已有主格；不覆寫或猜測替換'){
      id='EXISTING_GRID';where=framed(context,'主格');
      why='這個承載面已有主格，本次生成不會覆寫現有主格。';
      fix='選擇未建立主格的承載面；若確定要移除舊主格，先檢查其引用並另行明確刪除，再重新讀取來源並重新預覽。';
    }else if(context.flow==='panel-fill'&&(match=/^I55: panel-fill ([0-9]+) references missing finish surface ([0-9]+)$/.exec(raw))){
      if(match[0]!==raw)return null;
      const fillId=Number(match[1]),finishId=Number(match[2]);
      if(!validId(fillId)||!validId(finishId)||String(fillId)!==match[1]||String(finishId)!==match[2])return null;
      if(validId(context.fillId)&&context.fillId!==fillId)return null;
      id='MISSING_FINISH';where=`面材鋪排 #${fillId} · 完成面 #${finishId}`;
      why='這份鋪排引用的完成面不存在。';
      fix='返回完成面與鋪排設定，明選現有完成面；若需要新完成面，先明確建立，再重新預覽鋪排。';
    }else if(context.flow==='panel-fill'&&(match=/^I52: panel-fill ([0-9]+) needs an existing fixed panel material version$/.exec(raw))){
      if(match[0]!==raw)return null;
      const fillId=Number(match[1]);
      if(!validId(fillId)||String(fillId)!==match[1]||(validId(context.fillId)&&context.fillId!==fillId))return null;
      id='PANEL_FIXED_VERSION';where=`面材鋪排 #${fillId} · 板材固定版本`;
      why='所選材料固定版本不存在，或它的型別不是 panel 板材。';
      fix='在材料來源選擇已發布的 panel 板材固定版本，核對板寬、板長與板厚後重新預覽。';
    }else if(context.flow==='panel-fill'&&raw==='I52: panel-fill gap must be nonnegative integer mm'){
      id='GAP_NEGATIVE';where=filled(context,'縫寬');
      why='縫寬必須能求值為非負整數 mm，目前值不符合。';
      fix='把縫寬或它引用的尺寸欄位改成 0 或正整數 mm，確認來源修改後重新預覽。';
    }else if(context.flow==='panel-fill'&&raw==='I52: stagger is zero or a whole pitch; odd and even rows coincide'){
      id='STAGGER_COINCIDES';where=filled(context,'交丁相位差');
      why='相位差是 0 或被錯開軸節距的整數倍，奇偶列因此重合。';
      fix='把相位差改成非零且不是該軸節距整數倍的整數 mm，或明確改用正排，再重新預覽。';
    }else return null;
    if(!where)return null;
    return Object.freeze({known:true,id,where,why,fix,raw,text:`位置：${where}\n原因：${why}\n修改：${fix}`});
  }
  const text=(raw,context)=>explain(raw,context)?.text??raw;
  return Object.freeze({explain,text});
});
