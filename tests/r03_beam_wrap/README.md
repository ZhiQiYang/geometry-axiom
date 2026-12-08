# R03 包樑 S2：可定幾何的獨立 oracle

**這不是使用者要求的完整逐支骨架 oracle。** 它只交付現有條文及明示輸入足以唯一決定的幾何：單一 D14 軸向樑的 AABB，以及一個可選、完整明設矩形面的投影、板層／角材層開區間相交和板背框架映射。它不產生任何骨架，也沒有原生核心或 App 提交入口。

每次成功計算仍明列：

```json
{
  "status": "underdetermined",
  "members": null,
  "support_relations": null,
  "complete_wrap": false,
  "product_authorized": false,
  "native_validated": false
}
```

`null` 表示沒有足夠依據給出逐支答案，**不是零支、零承接、已經完成或原生拒絕**。幾何計算通過也不代表可以施工。

## 來源與界線

本片基底是 H2 PR #567 `754d880a890d8628d88628e0e416b58ee1d97998`，其前置為 PR #566、main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。以下公理行號以該基底 `公理層.md` 先 CRLF→LF 後計數。

| 依據 | 本 oracle 只取用的內容 |
|---|---|
| D1 | 整數 mm 與範圍；不將字串、浮點或布林值轉成合法尺寸 |
| D14；D51c LF 1014、1022 | 水平 x／y 走向、中線、寬、軸向區間、樑底＝樑頂−樑深；奇寬多出的 1 mm 在正側 |
| D41 LF 845–857 | 每面框架、結構側與 F 明設；不由一支樑補出側封／底面 |
| I53 LF 1801–1811 | 板層與角材層各自判正體積相交，只有接觸不算相交 |
| R41 LF 2575、2579–2597 | 軸向投影、法向 q、板背 `(O+t·n,U,s·V,n)` 與 `(u,v)→(u,s·v)` |
| I19 LF 1454–1460 | 狹窄 RC 例外有角色、端點與真木接觸前提；本片不套用這個端面例外，也不由整樑寬判斷其成立 |

包樑五行全文已由 [J8 第 6 項核可紀錄](https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7324188112) 核可，並在 [PR #540](https://github.com/ZhiQiYang/geometry-axiom/pull/540) head `b3b21eb8216b717e6723cc310628b4047021bafe` 的公理 LF 1105–1109；它仍是本基底之外的前置。這五行要求各面明設、轉角未選不自動收邊、承接限自己宿主、不建立跨宿主同件。本片不改公理，也不把較早文件的「全文未核可」當成最新狀態。

完整逐支答案仍需要完整的明選面集合、每面材料與排法來源、同宿主合法擋面，以及足以求出轉角形狀的明選定義。只有房間與樑的尺寸，不能唯一推出側封高度、底面寬度、各面退縮、封板先後或每支角材。上述輸入與真正缺少的轉角契約，應在條文／決策對照文件分開列明；不能用 oracle 自行填預設來代替。

## 輸入不是產品資料契約

`r03-beam-wrap-geometry/1` 是此獨立研究工具的有限輸入，不是 `.gcanvas` 格式、模板配方或產品能力宣告。

所有欄位必填，包括明示 `face: null`；沒有隱含材料或尺寸預設。`cases.json` 每案保存完整輸入和手寫期望幾何，數字是計算見證，沒有宣稱來自真實案場。

- `room.min/max`：三維 AABB 的明示座標。只用來報幾何包含與橫向距離，不建立 D5、牆材料或空間歸屬。
- `beam`：`axis,start,end,center,width,top,depth`。這是待比對的一個軸向盒子；不建立正式 bN，也**不證明它已被某個 D41 明選為障礙**。
- `timber_width`：明選正整數料寬，只有寬帶必要條件會用到；不產生角材。
- `face`：`kind,origin,U,V,N,side,bounds,panel_thickness,timber_depth,width_axis`，或 `null`。框架為右手系的有號座標單位軸，`bounds=[u0,v0,u1,v1]` 是完整矩形 F。這個純數值輸入沒有 fixity 或 RC 材料來源，因此不可能證明任何端面承接。

`kind=bottom` 只啟用「明選水平底面寬度」觀測，且 `width_axis` 必須明填 u 或 v，並與樑的水平長軸垂直。`kind=side` 的法向必須水平。`kind=independent` 不賦予工法角色。side／independent 的 `width_axis` 明填 `null`；名稱不選方向，不創造任何預設面。

## 推導

### 1. 單樑

設樑寬 w、中線 c、樑頂 T、深 d，軸向區間為 `[a,b]`：

- 樑底 `z0=T−d`。
- 橫向負端 `c−floor(w/2)`，正端 `c+w−floor(w/2)`。
- x 向樑的世界盒為 `[a,b] × [負端,正端] × [z0,T]`；y 向交換前兩軸。
- `room_footprint_inside` 只比較世界 x/y 足跡的閉區間包含，不驗 z 包含，也不聲稱正式 D5 歸屬或 World 合法。
- `transverse_clearances` 是橫向兩側有號距離。0 是幾何邊界接觸，1 是仍有 1 mm 間隙；不由這個數字猜測實際牆體材料。

### 2. 明選面的兩層

令 `n=s·N`。將樑盒端點沿 U、V、n 精確投影到面原點，分別得到 u、v、q 的閉區間。先看 u/v 矩形與 F 的關係：兩軸都有正長重疊為 `interior-overlap`，無分離但至少一軸只有零長接觸為 `touching`，其他為 `separated`。

板層為 q=`[0,t]`，木層為 `[t,t+h]`。每層的 `intersects` 為：u/v 內部有交集，且 `max(q0,層低端) < min(q1,層高端)`。嚴格小於保留接觸不裁的界線；垂直側封沿自己的 n 計算，不改成只看 z。

這些布林值是**指定兩個幾何量的相交觀測**。只有它們後續成為正式且明選的 D41 輸入時，才可用於相應 R41 裁切；本工具不自動附加障礙引用，也不計算裁切後 G。

### 3. 板背與未裁切設計區域的映射

板背框架是 `(O+t·n,U,s·V,n)`。side=+1 時局部 F 矩形不變；side=−1 時 `[u0,v0,u1,v1]` 映成 `[u0,−v1,u1,−v0]`。

**輸出 `board_back_bounds` 只表示這個「未裁切 F」的座標映射，絕不是 R41 的有效 G，也不是有效衍生宿主輪廓。** 侵入 1 mm 的固定案例中，樑投影覆蓋全部 F；若正式選它為障礙，對應木層 G 會為空，不能拿輸出的未裁切矩形冒充有可用木層。這裡有意不做第二套裁切／宿主引擎。

### 4. 明選底面寬度的必要條件

`stock_width_check` 的 scope 名稱 `selected_bare_bottom_only` 表示只觀察本次明選底面的原始設計矩形寬度，**不是只允許等於裸 RC 投影的底面**。本工具不加包邊厚度、不裁切、不轉角讓位。

明選底面寬 D 小於料寬 A 時，這片矩形在該寬度方向容不下一個完整 A 寬帶；D≥A 時僅通過這一個必要條件，`sufficient_for_skeleton` 仍為 false。它不選主軸，不判定整支樑可否包覆，不套 I19 例外三。

同一支 26 mm 樑可有兩個不同的明選輸入：一案底面 26 mm，另一案明填 104 mm。後者的 104 是輸入值，不是程式把 26 自動擴成 104。兩案都沒有完整骨架答案。

## 手算案例

`cases.json` 的每一個 expected 都是獨立列值，沒有由 oracle 或產品產生；測試逐值比較完整 geometry，而非只比總數。

| 案例 | 手算重點 |
|---|---|
| room-center-x | 1500±50 得 1450/1550；底 2700−300=2400 |
| beam-touches-room-side | 中線50、寬100得0/100；明確0間隙 |
| beam-one-mm-from-room-side | 中線51得1/101；不得把1改0 |
| odd-width-positive-side | 寬101分50/51，側界1450/1551 |
| narrow-26-explicit-bottom-26 | 樑1487..1513，明選底寬26<27；木層頂與樑底相切 |
| same-26-explicit-bottom-104 | 同一樑，另一個明選面1448..1552；投影v39..65，面寬104 |
| equal-27-explicit-bottom-27 | 樑1487..1514；面寬恰27只通過寬帶必要條件 |
| y-beam-negative-coordinates | y區間−200..1600，x中線−100、寬101得−150/−49 |
| bottom-timber-penetrates-one-mm | 面2362、板6、木33得木層2368..2401，正侵樑底1 |
| vertical-side-tangent-negative-side | U+x、V+z、N−y、s−1；q39..139；板背V−z與v−300..0 |
| vertical-side-penetrates-one-mm | 原點y加1，q38..138，木層侵入1；不能只比z |
| planar-touch-no-layer-cut | u/v只共邊；q有重疊仍不構成正體積 |
| planar-separated-no-layer-cut | u/v分離；q有重疊仍不相交 |

額外拒絕測試檢查缺欄、未知欄、非整數、布林尺寸、斜軸、退化房間／面、零尺寸、奇寬計算後越界、錯手徵框架、未選或選錯底面寬度軸。拒絕不改寫輸入。

## 重跑

```sh
python -B tests/r03_beam_wrap/test_r03_beam_wrap_geometry_oracle.py -v
```

獨立 CLI 從 stdin 讀一份完整 input JSON，從 stdout 輸出結果；輸入不合有限契約時 stderr 回傳具名原因、exit 2：

```sh
python -c 'import json; print(json.dumps(json.load(open("tests/r03_beam_wrap/cases.json"))[4]["input"]))' | python -B tests/r03_beam_wrap/oracle.py
```

T 先加入手寫案例與測試，oracle 缺席時測試必須在 `S2_ORACLE_ENTRY` 真 AssertionError 失敗，不能拿 ImportError 冒充產品紅燈。O 才加入本計算器。這裡以 T→O 區別研究工具與使用者要求的產品 T→P；它不是「原生核心 → App」兩片已實作的證據。正式 native、App、1400／390、一般畫面可見可選、尺寸來源、undo／redo、保存冷開仍未在本片查證。套件候選登記亦不等於正式 CI 計數／成本已採入。

具名撤回只在暫存副本上更動 oracle；原 T 測試與手算值維持相同，逐項要求基線／撤回／恢復為 exit 0／1／0 且紅燈來自指定 AssertionError：

```sh
python -B tests/diagnostics/r03_beam_wrap_withdrawals.py --out /tmp/r03-beam-wrap-withdrawals
```

五項分別撤回奇寬正側多 1 mm、開區間接觸、結構側法向、明選面寬與未知結果的 `null` 語意。這是本研究工具的撤回診斷，不改正式突變帳本，不代表原生或 App 的具名撤回已通過。原始輸出與當次來源雜湊另存於本片 evidence。
