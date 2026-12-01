# 派生宿主讀取與呈現：A1 v3

本文件是 issue #461 R1 對 issue #454 A 的修訂實作契約，不是新公理。
v3 基底為 `48d5f3887e8cb8d222307db62dbdea287fda8442`；原 v2 基底為 `b3c4b981bb96b118c1c05b7a1bd98062d710c8b2`。
`公理層.md` D4、D12、I38、R33、R41 保持原文；正式 CI、Chrome 與 L4 另行驗收。

## 讀取契約

`objects.faces` 的派生宿主仍為 `kind: "placement"`，與普通承載面共用 id 空間。
以 `derived: true` 區分變體，並附 `fillId`、`componentCount`、`empty`。
不能由 `boundary_id == 0` 推定為自帶矩形，更不能另造 D12 未登記的畫布類別。
既有 `canvas-pos placement ID X Y` 原樣讀回。

| 欄位 | 意義 |
|---|---|
| `bbox: [minU,minV,maxU,maxV]` | native 對全部有效分量外環的逐軸聯集外框。孔不擴大外框；來源面外框、第一分量或未使用的 rect 都不能代替。只供排版、縮放、尺寸摘要 |
| `empty: false` | 存在有效分量；寬高由 bbox 相減。外框不能作為有效區域、合法性或生成輸入 |
| `empty: true`、`componentCount: 0` | 空有效區域；為相容既有 tuple 消費者，bbox 保留 `[0,0,0,0]` 佔位。此 tuple 不表示存在有限零尺寸區域，UI 必須先驗 empty，顯示「空有效範圍」、不畫外框、不顯示 0×0 或 1×1 |
| `fillId` | 真來源鋪排身分；不把來源 D3 與宿主 D4 視為同一個 id |

A1 只畫標為「外框」的無填色虛線；不顯示假造的「4 頂點」。普通邊界與普通自帶矩形保留既有圖形與正確名稱。
物件卡、左清單、檢查器、選單、工作區位置摘要與三視圖來源摘要均須辨別派生變體。
本片沒有派生面內工作區；既有不可編輯入口維持拒絕，但不得誤稱為自帶矩形。

## 使用清單與導覽

`objects.parameterUses` 是前端使用數、直接使用清單與關係線的單一輸入；
前端不再另掃參數算式或 gridSystems 後與 bridge 回覆相加。原生的 I38 引用保護另以逐類夾具核對 JSON 的精確來源清單與核心刪除預覽的具名引用者；這不是抽出整個 World 的所有 owner 做機械等號，也未窮舉所有軸槽與覆寫組合，不能只用 JSON 顯示數字代表核心已受保護。

使用處按實際來源定義列出：參數算式、工程綁定、組構槽位、guide／datum、
網格系統軸來源、panel-fill gap／stagger／threshold、
派生宿主 h、斷面構件 A／B 與 run length。已解除的引用、字面值與衍生複本不加計；
工程綁定若仍保存原參數來源和參數覆寫，兩者沿既有核心引用保護各列一筆，標明覆寫槽位。
同一張卡供 threshold、gap、h 三個來源槽位是三處；一處的多個畫布目標不增加次數。
D64 是已採納的例外：整卡引用列一處，保留兩個欄位至軸的路徑，不拆成兩處。
這是列舉與 UI 計數契約，不重新定義幾何依賴或將使用處數當作物件數。
核心另有非 from-system／from-fill 主格軸參數的防禦性列舉，但目前公開 DSL 不接受
有限主格的此種來源；原 `test_parameters_core.py` 的拒絕裁判保留。本片不新增這種
未提供的輸入，也不把讀到該段程式當成已存在可建立的漏計案例。有限主格既有工程綁定走原使用清單。

| 使用定義 | A1 導覽落點 |
|---|---|
| panel-fill 槽位 | 來源 finish-surface 的 D3 邊界卡／檢查器；關係線可同時連到真派生宿主 |
| derived-placement h | 同 id 的 placement 卡／檢查器，不進未提供的面內編輯器 |
| parameter／grid-system／assembly-binding | 原物件卡／檢查器 |
| guide／datum／timber／grid | 原既有 typed 導覽 |
| section-profile-member／section-profile-run | 導覽 kind 為 profile-member／profile-run，進原斷面工作區對應的構件／run |

語意 owner 的 `kind/id/slot` 不因導覽目標不同而改寫；按鈕使用 `navigationTarget`，
關係線使用 `canvasTargets`，兩者不能用對方的多筆數量充當引用數。需要開既有工作區時仍經原離開／草稿守門。

## h 與 I38 候選順序

派生宿主 h 的 ParameterRef 必須參與核心引用列舉。省略被引用欄位、刪卡／欄位後
於同一候選重建相同鍵，均不能靠最後的值相同續接舊引用；最後一次刪除後，仍引用該鍵的
宿主必須明示完整 `put-derived-placement`，或先明示改綁／解除。
刪除前的宣告不能代替刪除後的宣告。拒絕必須指名派生宿主與 h，整包不寫正式 World。
這只是補足 I38 既有義務，不改來源 fill 不可改指、同 id 變體不可互換、h/B 或全量合法性守門。

## 保存與觀測時點

不改 `.scene`／`.gcanvas` 格式，不遷移來源，不在讀取時生成骨架。
純原生 `objects`／`surfaces`／`references`／`panel-fill-read` 的讀取前後 dump 與 revision 必須相同。
原生歷史入口是 `line undo`／`line redo`，不是裸 `undo`／`redo`。

UI 首次 `renderObjects` 會沿既有行為為無位置卡安排 D12 canvas-pos；這是既有展示位置寫入，
不能把安排前後的差異當成純讀取。瀏覽器「讀取零寫入」基線取所有卡片位置安排完成後，
其後選卡、看檢查器、看使用處、返回與另存均不得改 World。生成確認仍只增加一筆歷史。
復原後須無宿主卡且 X 為零；重做與真冷開分別對確認後的完整正式資料核對。
冷開必須是新服務／session 與新 Chrome／profile，不能用同 session reload 代替。

worker 7175883900 在 v2 確認後讀到正確的 X 使用處文字，原可見性／命中裁判卻失敗；
該輸出沒有矩形或命中目標，具體遮擋原因未確認。v3 的瀏覽器 driver 在選取 X 卡後，
以既有中鍵平移事件將卡片置於畫布中央，再執行完全相同的文字、視窗內矩形與
elementFromPoint 判式。只新增矩形／命中診斷；不直接寫相機、canvas-pos 或 DOM，
也不等待判式變綠。最多四次有界導覽後仍須通過原裁判及其後的 World 零寫入核對。
真 Chromium 尚未重跑，Node 的事件路徑測試不能代替實際佈局與命中驗收。

## A2 交接（設計，未在本片實作）

A2 承接 PF-5 中的「派生宿主呈現與 typed 導覽」；PF-5 的空間完成面、高度、方向、
結構側與樑分層，及工作包 C 的 PF-6 建議候選／確認，不由 A1 或 A2 冒稱完成。
畫布位置與世界座標仍分離，來源面與宿主不合併、不搬移既有角材、不另存可編輯輪廓。

下列為工程呈現選擇，並非宣稱 D4 唯一規定這種 UI：

- 面卡的正式角材／格線縮圖共用同一呈現路徑，涵蓋普通與派生宿主；幾何只讀 native references。
- 三視圖角材選取摘要共用 native `references.timbers[].geometry` 的長度、A、B 與宿主身分，適用所有角材；不能把普通角材同樣缺少摘要的現況說成派生宿主專屬錯誤。
- 沿既有面內工作區呈現派生宿主，框架、分量、孔及來源為唯讀；本片規劃的檢視不新增放材、改材、編輯來源或重綁操作。後續要編輯仍須走已具備完整守門的既有正式物件入口。
- 來源面原角材／主格清單可列出帶宿主身分的相關結果，選取與檢視切換以 placement typed id 路由。來源面不再只有「尚無角材」，也不把派生物件誤記為來源面所有。
- 沿用原「進入面內工作區」按鈕／雙擊與既有面內屬性區，派生態改為檢視；合併原停用理由和重複空清單提示於同一狀態區，不另設全域 PF 按鈕、頂層分頁或獨立 PF 工作區。這是 GEO-219 的具體替換與合併計畫；A2 實作時須對實際 DOM 驗證，不能用本計畫冒充已刪除控制。

A2 在 A1 套用與真跑結果回來後再交 T/P。新增可見入口若無法按上述方式替換／合併，須先依 GEO-219 登記決策，不得自行多加。

## W1／A2：`surfaces` 的派生宿主投影欄位（2026-11-29，候選）

派生承載面在 `surfaces` 另帶 `derived: true`、`fillId`、`finishId`、`sourceBoundaryId`、`sourceVSign`、
`components: [{outline, holes}]`。全部直接序列化既有求值結果，不重跑生成、不寫 World、revision 不變；普通承載面欄位不變。
來源鏈是正式定義鏈 placement → panel fill → finish surface → boundary；`sourceVSign` 是完成面 structureSide（R41：板背 (u, s·v)）。
逐支長度、A、B 仍只讀 `references.timbers[].geometry`，外框與畫面像素不充當尺寸。
檢查器只顯示長度、A×B、角色與上述正式來源鏈，不另設任何生成或確認紀錄列。
呈現依 D16 決定 A（2026-11-29 使用者拍板）：支數與構件清單併入既有「詳細資料」（`#mainFaceTechnicalDetails`），不新增常駐區塊；選中單支時才顯示該支的暫時唯讀資訊。
