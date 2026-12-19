/* I63a: exact scalar arithmetic; no template field names or geometry builders. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else Object.defineProperty(root,'GeometryReconstructionValues',{value:api});})(this,()=>{
  'use strict';
  const LIMIT=100000000;
  function fail(code,message){throw Object.assign(new Error(code+'：'+message),{code});}
  function integer(value,positive=false){
    if(!Number.isSafeInteger(value)||Math.abs(value)>LIMIT||(positive&&value<=0))
      fail('EXACT_DOMAIN','值必須是範圍內的整數 mm，正尺寸須大於零。');
    return value;
  }
  // D51c：字面合法且單位已選的觀察值都有精確十進位 mm 值 units/10^scale（cm 為精確十倍 mm），不論能否確認作幾何入值。
  function exact(raw,unit){
    if(typeof raw!=='string'||!/^[-+]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)$/.test(raw))
      fail('EXACT_DECIMAL_LITERAL','請輸入完整十進位字串；不接受算式、指數、分數或千分位。');
    if(unit!=='mm'&&unit!=='cm')fail('EXACT_DECIMAL_UNIT','單位只能是 mm 或 cm。');
    const negative=raw.startsWith('-'),unsigned=/^[-+]/.test(raw)?raw.slice(1):raw;
    const parts=unsigned.split('.'),fraction=parts[1]||'';
    return normal({units:BigInt((parts[0]||'0')+fraction)*(negative?-1n:1n)*(unit==='cm'?10n:1n),scale:fraction.length});
  }
  function normal(q){let {units,scale}=q;while(scale>0&&units%10n===0n){units/=10n;scale--;}return {units,scale};}
  function decimal(raw,unit,positive=false){
    const q=exact(raw,unit),numerator=q.units,scale=10n**BigInt(q.scale);
    if(numerator%scale!==0n)fail('EXACT_INTEGER_MM','換算結果不是整數 mm；不會四捨五入或截斷。');
    const value=numerator/scale;
    if(value < -BigInt(LIMIT)||value>BigInt(LIMIT)||(positive&&value<=0n))
      fail('EXACT_DOMAIN','換算結果超出整數 mm 範圍，或正尺寸不大於零。');
    return Number(value);
  }
  // I63a：三值關係只以精確值比較，不自定容差。值可為整數 mm 或 exact() 的結果。
  function common(values){
    const q=values.map(value=>typeof value==='number'?{units:BigInt(integer(value)),scale:0}:normal(value));
    const scale=Math.max(...q.map(item=>item.scale));
    return {units:q.map(item=>item.units*10n**BigInt(scale-item.scale)),scale};
  }
  function add(a,b){const {units,scale}=common([a,b]);return normal({units:units[0]+units[1],scale});}
  // c－（a＋b）的精確值。
  function residual(a,b,c){const {units,scale}=common([a,b,c]);return normal({units:units[2]-units[0]-units[1],scale});}
  // 精確十進位字串；不捨入、不截斷。
  function text(value){
    const q=typeof value==='number'?{units:BigInt(value),scale:0}:normal(value);
    const digits=(q.units<0n?-q.units:q.units).toString().padStart(q.scale+1,'0'),cut=digits.length-q.scale;
    return (q.units<0n?'-':'')+digits.slice(0,cut)+(q.scale?'.'+digits.slice(cut):'');
  }
  // 三值俱在時只比較（可含 exact() 的非整數值）；缺一值時以兩個整數 mm 求唯一解。
  function solve(a,b,c){
    const values=[a,b,c],missing=[];
    values.forEach((value,index)=>{if(value===null)missing.push(index);else if(typeof value==='number')integer(value);});
    if(missing.length>1)return null;
    if(!missing.length){
      if(residual(a,b,c).units!==0n)fail('SUM_CONFLICT','三個值不符合 a + b = c；保留原值，不選擇其中一個覆蓋。');
      return null;
    }
    values.forEach(value=>{if(value!==null&&typeof value!=='number')fail('EXACT_DOMAIN','推導只收兩個整數 mm 直接確認值。');});
    const index=missing[0],value=index===0?BigInt(c)-BigInt(b):index===1?BigInt(c)-BigInt(a):BigInt(a)+BigInt(b);
    if(value < -BigInt(LIMIT)||value>BigInt(LIMIT))fail('EXACT_DOMAIN','唯一推導結果超出整數 mm 範圍。');
    return {index,value:Number(value)};
  }
  return Object.freeze({LIMIT,integer,exact,decimal,common,add,residual,text,solve});
});
