# F1 客廳獨立核算與 R43 承接核對

核對基準：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。場景代號：`f1-living-room-20261209`。

## 結論與範圍

獨立核算者從本次 `scenario.json`、已採納公理與政策文字先列足跡、長度和副支記號，再與 oracle 實作者對照。兩路同得 **95 支、完成長度合計 102,904 mm**。這是本次固定選擇的「政策 A 構造料單」，不是歷史 108–116 支的代入值，也不是 App 已成功生成的數字。

同時得到兩個確定的 R43 失敗見證：水平板端縫 `y=1831`、`y=3663` 都在 `x∈(2727,2737)` 有 10 mm 的正長度空缺，兩側連續承接實寬各為 **0 mm < X=8 mm**。因此不能把這 95 支標成所有板縫均已承接。不可為了得到通過而擅增 10 mm 短料、挪動板縫、降低 X，或修改公理。

本輪核算沒有讀取既有 `oracle-golden.json`，在傳送自己的足跡、數量與總長之前，也沒有讀取本次 `oracle.py` 的計算結果；沒有呼叫產品核心、生成器或 App 的幾何輸出。最後只用 Python 標準庫的整數加總與 `Counter` 覆核手算表。本文件不主張已獨立完成所有原生 D7／I／R 合法性檢查。

輸入是來源中的 F1 診斷治具，尚非現場尺寸核對證明。採左上起鋪、板長沿 v、面材 915×1830×6、板縫 2、角材 27×33、X=8、治具 367、完成面高程 2361。現場柱高、門窗開口與實際天花核可仍待資料；本核算沒有補造它們。

## 1. 採用依據

以下連結固定在本次基底，不以後續分支變更替換本次依據；本文均為摘要或推導，不轉引其他文件中的使用者原話。

| 依據 | 本次使用的契約 |
|---|---|
| [公理 D15、D16、D17](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md#L412-L456) | 角色優先級；boundary 固定段與延伸段；同一主支方向 |
| [公理 I19–I22](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md#L1442-L1488) | 端面擋料、boundary 覆蓋、凹角延伸段側面以優先級 2 計 |
| [公理 R18、R19](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md#L2306-L2328) | 外牆貼料及凹角延伸、端點按側面量出、長主支保持連續 |
| [公理 I53、I54](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md#L1799-L1814) | 正體積障礙分層；接觸不扣；承接比對與幾何合法性分開驗，紅色試排仍可保存 |
| [公理 R43](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md#L2618-L2635) | 同宿主足跡聯集、縫兩側逐點連續覆蓋、極大開區間、逐側比較 X；只有有限個切點不判定 |
| [公理 D44](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md#L901-L913) | 承接不足保留紅色結果與實寬，不阻擋合法試排建立、修改或保存；X 只作比較，不能為圖或測試通過而暗改 |
| [決策佇列：2026-11-21 第 3 項](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/決策佇列.md#L64)；[#205 政策與限制核可](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7057036248) | 政策 A；公理與既定決定優先，oracle 通過不能取代完整原生合法性檢查 |
| [決策佇列：凹角沿牆料排序](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/決策佇列.md#L611-L627) | 沿牆料 custom 3；端面頂到它的副支用 custom 4，不改條文 |
| [決策佇列：27 mm 短料](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/決策佇列.md#L629-L645) | 短於料寬不放；該政策明確會留下 F1 的 9–10 mm 窄縫，不能把未放的料算成存在 |
| [決策佇列：同一治具 367](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/決策佇列.md#L693-L701) | 固定 367 記號；過小尾段的處理是文件標明的協調者推論，不能改稱使用者逐字規定 |
| [PROPOSAL §2.0](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-core/framing-template/PROPOSAL.md#L34-L51) | 現行政策的計算說明：主支、固定治具、末步碰料合併平分、R-butt、短料與凹角角色；不採下方已標歷史的舊拒絕表 |

需求帳所稱的「§十」是 #205 留言中的條文差異章節，並非目前 `公理層.md` 的第十章。其全文採納範圍見[決策佇列 2026-11-12 紀錄](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/決策佇列.md#L984-L986)。本次判定直接使用已落檔的現行公理文字。

## 2. 固定幾何與縫線

F1 為 5000×4800 外接矩形，扣右下 1800×1800 凹角，再扣柱投影 `[2300,2700]×[1300,1700]`。面積為 `5000×4800−1800×1800−400×400=20,600,000 mm²`。

左上起鋪，主支沿 v，因此板寬方向的縫中心為 `915+1+k×917`：

- x：916、1833、2750、3667、4584。
- 板長方向的縫中心為 `1830+1+k×1832`，得到 y：1831、3663。

本次無須挪板縫。置中 27 mm 角材的寬向區間為 `[c−13,c+14]`。面材 z 層為 `[2361,2367]`，角材層為 `[2367,2400]`；B1 樑底為 2400，依 I53 只有接觸、無正體積相交，故這個明選高度的兩層均不扣除 B1 足跡。這不是實際現場高度的核可。

## 3. 外牆、凹角、主支與柱邊：15 支

下表的矩形為完成面 uv 平面的完整足跡，各支截面皆 27×33。x/y 區間端點以閉區間表示；接觸端點不代表正體積重疊。

| 類別 | x 區間 | y 區間 | 支數 | 每支長度 mm |
|---|---|---|---:|---:|
| 上牆 boundary | [0,5000] | [0,27] | 1 | 5000 |
| 下牆 boundary | [0,3200] | [4773,4800] | 1 | 3200 |
| 凹角水平 boundary，含延伸 | [2764,5000] | [2973,3000] | 1 | 2236 |
| 左牆 primary | [0,27] | [27,4773] | 1 | 4746 |
| 右牆 primary | [4973,5000] | [27,2973] | 1 | 2946 |
| 三支長板縫 primary | [903,930]、[1820,1847]、[2737,2764] | 各 [27,4773] | 3 | 4746 |
| 兩支短板縫 primary | [3654,3681]、[4571,4598] | 各 [27,2973] | 2 | 2946 |
| 柱左、柱右 primary | [2273,2300]、[2700,2727] | 各 [27,4773] | 2 | 4746 |
| 凹角沿牆 custom 3 | [3173,3200] | [3000,4773] | 1 | 1773 |
| 柱上 secondary | [2300,2700] | [1273,1300] | 1 | 400 |
| 柱下 secondary | [2300,2700] | [1700,1727] | 1 | 400 |

凹角水平邊原固定段是 x=3200…5000。其延伸朝左，最近的連續主支右側為 x=2764，故長度 `5000−2764=2236`。x=3173…3200 的沿牆料上端頂 y=3000 的延伸段側面，下端頂 y=4773 的下牆 boundary；依 I22 的優先級及已採角色政策使用 custom 3。接續頂到其左側 x=3173 的橫料須用 custom 4。

上述 15 支總長：`5000+3200+2236+6×4746+3×2946+1773+2×400=50,323 mm`。

## 4. 固定 367 記號與橫料：80 支

| 板長方向格 | 獨立推導 | 最終記號 y |
|---|---|---|
| 起鋪格 [0,1831] | 從第一條板端縫向起鋪牆，每次減 367 | 363、730、1097、1464 |
| 完整格 [1831,3663] | 從 1831 每次加 367 | 2198、2565、2932、3299 |
| 末格 [3663,4800] | 原記號 4030、4397、4764；4764 的足跡 [4751,4778] 與牆邊材 [4773,4800] 重疊。合併末兩步：4800−4397=403；前段 ceil(403/2)=202 | 4030、4397、4599 |

對每個下列 y，橫料寬向足跡皆 `[y−13,y+14]`。表列的各 x 區間各自是一支。

| y 列 | x 區間 | 計數 |
|---|---|---:|
| 363、730、1097、1831、2198、2565、2932 | [27,903]、[930,1820]、[1847,2273]、[2300,2700]、[2764,3654]、[3681,4571]、[4598,4973] | 7 列×7 支 = 49 |
| 1464 | 同上但 [2300,2700] 位於柱孔，省去該支 | 6 |
| 3299、3663、4030、4397、4599 | [27,903]、[930,1820]、[1847,2273]、[2300,2700]、[2764,3173] | 5 列×5 支 = 25 |

合計 80 支：68 支記號橫料、12 支板端縫橫料。下半部最後一段 `[2764,3173]` 的長度為 409；五列各有一支端頂 custom 3，故這五支宣告 custom 4，其餘上述橫料為 secondary。

所有這些列，柱右 primary 的右側 x=2727 與 x=2750 主支的左側 x=2737 之間都只剩 10 mm。按已選的 27 mm 短料政策不放。不能把這 10 mm 寫成一支已存在的角材。

橫料總長：上半部 `7×4747+4347=37,576`；下半部 `5×3001=15,005`；合計 **52,581 mm**。

## 5. 料單交叉加總

| 完成長度 mm | 支數 |
|---:|---:|
| 375 | 8 |
| 400 | 14 |
| 409 | 5 |
| 426 | 13 |
| 876 | 13 |
| 890 | 29 |
| 1773 | 1 |
| 2236 | 1 |
| 2946 | 3 |
| 3200 | 1 |
| 4746 | 6 |
| 5000 | 1 |
| **合計** | **95** |

總完成長度 `50,323+52,581=102,904 mm`；理論幾何材積 `102904×27×33=91,687,464 mm³`。上述為完成料需求，不是採購支數；標準新料長度、鋸縫、留量、端修整、最小留用餘料與已宣告餘料尚缺，不能由總長直接猜採購量。

## 6. R43 的兩個失敗見證

### 6.1 無法靠主支貼邊消除 10 mm

原 x=2750 主支足跡是 `[2737,2764]`；其板縫為 `[2749,2751]`。若為了貼住柱右料而向左移 10，足跡變 `[2727,2754]`，右側板邊從 2751 起只承接 `2754−2751=3 mm`，小於 X=8。故不能把這次移動稱為滿足承接限制的 R-butt。

### 6.2 正長度缺口不能用有限點例外忽略

| 水平縫中心 y | 板縫 y 區間 | 未承接的縫向 x 開區間 | 兩側實寬 d_L / d_R | 判定 |
|---:|---|---|---|---|
| 1831 | [1830,1832] | (2727,2737) | 0 / 0 mm | 各小於 8 mm |
| 3663 | [3662,3664] | (2727,2737) | 0 / 0 mm | 各小於 8 mm |

取任意 `2727<x<2737`：左側縱料終於 2727，右側縱料始於 2737；此處橫料又依短料政策省略，因此該 x 上沒有承接足跡。R43 從兩側板邊量連續覆蓋，兩側立即遇到空隙，所以都是 0。兩條縫在此處的兩側都有實際板片，並非外緣單側非板縫。每段長 10 mm；只有區間端點是有限點，整段內部不能刪除。

### 6.3 分類與處置

- **不是條文未規定。** R43 明定足跡聯集、逐點覆蓋及逐子段比較，沒有短於 27 mm 的正長度空缺豁免。
- **95 支數量本身不是算術錯誤。** 它正是本次政策 A 構造與短料選擇的結果；兩路可重建相同足跡。
- **若 oracle 將這 95 支標為全縫承接通過，該成功判定屬 oracle 假設錯誤。** 正確交付應保留 95 支構造結果，同時將兩段 R43 承接判為不足。政策 A 的採納限制也沒有授權 oracle 凌駕公理。
- **這份手算不自行判定 App 的 R43 產品缺陷。** 尚未讓 App 建出同一 95 支並取其正式承接結果，不能虛構實測不符。App 的 L 形／孔骨架能力缺口須另由真實走查記錄。
- **這不是公理邏輯矛盾。** D44／I54 明確容許承接不足的合法試排保存，所以「95 支政策構造存在，仍有兩段紅燈」是可以表達的狀態。不成立的是「這 95 支必定全縫承接通過」的額外成功假設；保存本身不會把不足轉成通過，也不構成 R03 完整骨架的成功驗收或 L5。

本審查保留上述不足結果與能力界線，不修改公理、決策、產品、政策或 X 來消除失敗見證。

## 7. 普通手動替代路徑：靜態檢查，非實機走查

本節是對同一基底的程式接線與公理範圍檢查，不是點擊紀錄，也不冒充 1400／390 px 的實機證據。檢查問題是：三個整組模板若拒絕 F1，能否繼續用可見的一般角材欄位、逐條點線，把本文件的 95 支建立在已確認鋪排的派生宿主上。範圍不包含輸入 `tbSelector` 的進階引用式、console、直接 API 寫入或修改產品。

### 7.1 派生宿主沒有接上普通角材編輯入口

派生宿主和原始面放置是不同物件，不能因平面圖或位置相同便視為同一宿主。此區分會直接影響 R43，因為承接只計入同一實際宿主的角材。

| 靜態證據 | 對本場景的含義 |
|---|---|
| [派生宿主建立](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-templates/woodworking/native/derived_placement.c#L105-L115) 先清空 placement，再設 `id`、`derived_fill_id` 等派生資訊；[surfaces 輸出](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/web_bridge.c#L693-L721) 將其 `boundary_id` 原樣輸出，並給具來源鍵的派生外邊 | 派生宿主不是帶有可編輯 boundary 的普通放置。不能以來源 boundary 的外邊索引代替派生來源鍵。 |
| [普通面導覽](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L3048-L3084) 進入時讀取 `boundary id`；[placement 檢視器](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L10321-L10325) 停用 `inspEnter` | 不能從派生 placement 的檢視器進入普通邊界工作區，再接到角材表單。 |
| [feSurf／feSid](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L3450-L3455) 按目前可編輯 boundary 挑選放置；[單支建立](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L5324-L5375) 直接用該 sid | 在 F1 原始面按「放置角材」，建立目標仍是原始面放置，沒有可明選 PF 派生宿主的欄位。 |
| [重複／貼上角材表單](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/timber-edit.js#L222-L230) 的放置下拉仍只列 `item.boundary === boundaryId`；[互頂壁邊材](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/boundary-pair-workspace.js#L6-L13) 也沿用 feSid | 這兩個替代入口沒有補上派生宿主的手動建立路徑。 |
| [料單 scope](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/reference_bridge.inc#L661-L684) 能把來源面及其 PF 宿主列入聚合檢視，同時明列派生宿主 `boundaryId:null` | 聚合料單可讀到下游，不代表普通角材表單已能寫入同一宿主；不能以料單同頁顯示取代 R43 的身分條件。 |

因此，縱使另在原始面建立若干料件，也不能將它們報成「完成面／鋪排 → 同宿主 95 支」已完成。這是目前入口接線的能力缺口，不是公理禁止 L 形或派生宿主上的角材。

### 7.2 點格線不會把所有有效跨距一次展開

[角材工具的畫布點選](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L6110-L6188) 只把命中邊／參考線／格線轉成定位錨點，再呼叫一次單支建立。它沒有把游標所在跨距寫成選段資料。[格線浮卡](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L8723-L8746) 的「沿此線放置角材」也只呼叫同一個函式。單支建立只配一個 timber id，提交一筆宣告和一筆 place，沒有遍歷全部合法區間。

這與 [R6(c)](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md#L2185-L2201) 相符：同一直帶有多段合法跨距而沒有 `through`／`between` 時應拒絕，不能猜選。F1 的一條上半部橫料列即含七支，不能把「點同一條線七次」視為可自動依次建立七段的普通操作。

目前表單唯一明示的選段欄是[「進階：限定其中一段」](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L9177-L9198) 中的原始引用式。一般局部子格依 R6 可以篩選完整落在局部域的跨距，但不能假造端部；而本場景的「跟隨鋪排主格」又在 [SubgridEditor.begin](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L8177-L8185) 明確不提供子格建立。這些路徑沒有形成已可重跑的 95 支替代流程。

### 7.3 custom 3／4 本身有一般欄位；重複開間不能直接代替

單支角材表單有[角色與優先序欄](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L9187-L9200)，[提交邏輯](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/app.js#L5348-L5370) 會把 `custom` 與明選優先序寫入。因此不能將上述缺口誤報成「一般 UI 完全不能建立 custom 3／4」。真正問題仍是宿主、引用與各段來源能否經普通入口完整指定。

另外檢查了組構實例／重複開間作為替代。[前端三構件映射](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-templates/woodworking/frontend.js#L98-L142) 及[原生生成角色](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-templates/woodworking/native/assembly.c#L579-L595) 固定為兩主支與端接副支，沒有本案一支 custom 3 與五支 custom 4 的對等輸出；同一原生路徑也拒絕 from-fill、子格或相位格線定位。[公理 §四](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md#L2974-L2977) 明列柱孔造成的多段跨距、跨實例副支等尚未定案。不能把這個限定的組構入口稱為現成的 F1 整屋生成器。

**靜態結論：** 已檢查單支、點格線、格線浮卡、重複／貼上、互頂壁邊材、局部子格及重複開間。未找到在目前產品入口、且不輸入進階選段引用式的條件下，將同一 95 支政策構造完整寫入 PF 派生宿主的可執行路線。這支持將本次手動替代列為尚未打通；不能記成實機已嘗試全部組合，也不能據此宣稱核心在任何其他合法輸入下都不可能建立這些角材。實際模板拒絕、料單、裁切與保存狀態仍以本輪 Playwright 證據為準。

## 8. 獨立平面圖

[oracle-plan.svg](oracle-plan.svg) 直接讀取本次 `scenario.json` 與 `oracle.json`，依原始毫米座標繪出 95 支足跡，按角色和優先序區分顏色。兩段承接不足各有等比例放大框；主圖每支角材的 title 保留 oracle ID、長度、完整矩形座標，ID 不等同 App ID。

從 repo 根目錄可重跑：

```sh
python tests/diagnostics/f1-living-room-20261209/render_oracle.py
```

腳本只使用 Python 標準庫，不呼叫產品核心、不重新生成角材，也不修改兩份輸入。SVG metadata 保存輸入 SHA-256、數量與比例。本圖是獨立 oracle 資料的閱讀輔助，不是 App 截圖、實機走查或使用者驗收證據。
