# 階段二連續走查：三房兩廳到整屋採購

這是 issue #535 工作包 H7 的診斷腳本，交付給可啟動真 Chromium 的套用端。它定義完整操作鏈與具名判定，所有報告保持 acceptance: false；即使一次診斷全過，也不取代正式 canvas acceptance、既有 CI、成本量測或合併審查。

階段一單房操作說明放在已放行的 [geometry-guide/stage-one-user-guide.md](../../geometry-guide/stage-one-user-guide.md)。該手冊沿用 H7 原件內容；版本與既有實跑結果的歸屬見手冊末節。

CALIBRATION 開始的「顯示取景範圍」位於「房間輪廓候選與人工修正」的 details 內；未校準圖頁預設收合，driver 必須先讀取狀態並真點 summary 展開，再點取景按鈕。`UI.fitReference()` 每次重新讀取狀態，已展開時不再點成收合；Node 自測執行真 CALIBRATION callback，不能用這項自測宣稱兩寬完整走查或排除所有版面遮擋。

共享底圖的房間在「人工描繪」模式下沒有顯示取景控制。走查透過公開選單切到「取得同頁候選」，點取景，再切回「人工描繪」繼續。這條路徑未按「分析」，也未驗證能否在人工模式內直接取景。是否需要在人工模式新增入口，仍待依產品規格判讀。

原 H7 產品基底為 PR #533 的 1f0716dfaa74ca86ad607e08e6e6a1016c7284cf；本次重出以 PR #546 head beebcbf4e485388c193bb843304153faeb3867a1 為補丁基底，該 PR 已接到 main 16f64b652bf9100c8db1d563dbba5b1c7f42a459。各次執行會另記錄實際 checkout head、產品來源指紋與 driver 檔案雜湊，不能把基底名稱當成已核對的執行身分。

## 這一個案子

場景由 stage2_fixture.cjs 產生 PDF 與輸入規格，沒有提交大型二進位檔。五個房間固定依序為 bedroom1、bedroom2、bedroom3、living、dining：三間矩形房、一間 L 形、一間有單樑的廳；其中 bedroom3 同時有維修孔與柱，bedroom2 要求交丁鋪排。

這些尺寸與材料都是測試輸入，不是替真實工程決定施工參數。交丁、孔柱、L 形或整批若尚未支援，腳本必須停在實際缺口，不能改成直排、刪掉障礙或只做部分房間來取得綠燈。

裁切試驗明設一種新料：長度 6000 mm、頭尾各修整 10 mm，截面沿用本案角材，材料鍵明選「材料未設定」，不宣告餘料；鋸縫 3 mm、加工餘量 2 mm、留用下限 500 mm。這些值必須經真 UI 保存，再由本次輸出的 CSV 逐根核對，不能用測具補算結果取代產品方案。

3D 段為同案角材另建可保存的視圖快照：底、頂用途都明選 calculation-cap，有孔的房間另明選 through，用於觀察原生世界座標與角材網格。此處的 through 只是這份模型的孔洞用途，不代表維修孔已貫穿實際樓板，也不從模型反向回寫或補建 live 完成面。

每個寬度都從自己新建的隔離服務與瀏覽器開始，但該寬度內始終使用同一專案：匯入同一 PDF → 校準 → 逐房正式輪廓 → 同案孔柱樑 → 房間放置 → 同一固定板材與門檻 → 每面完成面、鋪排、宿主與來源主格 → 五房整批骨架 → 復原重做 → 一般畫布、面內、3D → 來源面料單 → 整屋裁切採購 → 保存 → 新服務冷開同一份保存檔。

前一步產生的身分、來源雜湊與正式資料必須交給後一步；不得中途 reset、換場景檔、載入預先完成的骨架，或直接用原生命令補做 UI 尚未提供的操作。最後的冷開只重開本次真的保存出的檔案。

## 執行方式

在 repo 根目錄執行，輸出目錄必須不存在或為空；建議一般走查與負控制各用全新目錄。執行環境需有本 repo 所需的 Node、Python、原生建置工具、Node 可解析的 playwright 套件與可啟動的真 Chromium，runner 會自行啟動隔離服務。

```sh
node tests/diagnostics/stage2_runner.cjs --out /tmp/h7-stage2-normal
```

預設分別跑 1400 × 900 與 390 × 844，每個寬度各有隔離服務、瀏覽器及原始結果。若需指定執行檔或單寬診斷：

```sh
node tests/diagnostics/stage2_runner.cjs --out /tmp/h7-stage2-1400 --width 1400 --chrome /path/to/chromium --python python3
node tests/diagnostics/stage2_runner.cjs --out /tmp/h7-stage2-390 --width 390 --chrome /path/to/chromium --python python3
```

--width 接受 both、1400、390；沒有指定時等同 both。單寬通過不能替另一個寬度作結論，兩寬結果也不能拼成同一個成功場景。

## 輸出與分類

整體 summary.json 收錄預期／實際寬度及各寬結果；每寬 run.json 含 executionKind、acceptance、complete、status、exitCode、viewport、source、runtimeHistory、walk、infrastructureFailures、artifacts。manifest.json 記錄原件路徑、bytes 與 SHA-256，另外保留服務、瀏覽器、runtime probe 的原始輸出及當時可取得的畫面。

| 退出碼／狀態 | 意義 | 結果怎麼用 |
| --- | --- | --- |
| 0／全部完成 | 所有宣告步驟與具名斷言都執行通過 | 僅代表本次診斷完整，不調升為正式 acceptance |
| 1／product-gap | 已宣告的產品斷言在可觀察的操作狀態下失敗 | 保留具名 marker、原因、畫面與承接工作包 |
| 2／environment-blocked | 瀏覽器未啟動、runtime 身分不符、等待逾時等環境受阻 | 產品結論未驗，不把逾時改寫成缺功能 |
| 3／harness-error | 腳本未分類錯誤、步驟順序不符、漏執行宣告斷言或不完整 | 修正測具並重跑，不能算產品紅或通過 |
| not-run | 上游停止後尚未執行的步驟或斷言 | 保留 blockedBy，沒有通過數，也不當成已證實的另一個產品缺口 |

若產品紅燈後又發生清理或環境錯誤，報告保留兩者；程序退出碼依較高優先序回報，不能只看最後一個退出碼就抹除前面的原始紅燈。只有 executionKind: chromium 才是瀏覽器走查；synthetic-unit 是測具自測，不是 App 操作證據。

逐層返回前，走查先等房間交易允許離開，真點一次「返回」，再等焦點和整個上層路徑與預期相符。到時限仍未抵達，報告以 `H7_NAVIGATION_NOT_CONVERGED` 記下步驟、等待階段、操作前後路徑。一般控制找不到、被遮住或無法確認操作時記 `H7_UI_INTERACTION_UNVERIFIED`。這兩種情形都先核對當步的網路錯誤。

## 負控制：故意讓校準錯一毫米

```sh
node tests/diagnostics/stage2_runner.cjs --out /tmp/h7-stage2-calibration-negative --negative-control calibration
```

這個模式只把 UI 中應填的 4000 mm 改成 4001 mm；同一 PDF、兩個校準端點及正確期待值 20 mm／圖面單位保持不變。正確測具應在 H7_CALIBRATION_20MM_PER_UNIT 具名紅，該寬退出碼為 1，後續房間、鋪排、骨架與採購均為 not-run。

負控制本身也是預期退出 1，不能為了讓命令退出 0 而把反例判成成功；請讀回 marker 判定它是否殺到指定步驟。若在 Chromium 啟動或等待前就受阻，只有環境受阻，負控制仍未驗。

## 每一步的具名斷言與承接工作包

下表直接依 stage2_browser.cjs 的 makeSteps(spec) 宣告整理；runner 另在最前加入 H7_ENVIRONMENT，斷言為 H7_RUNTIME_CHECKOUT_MATCH 與 H7_CHROMIUM_READY。現行共 41 個步驟、161 條斷言；每寬獨立記錄，不使用跨寬通過加總代替完整性。

| 步驟 | 操作 | 承接工作包 | 具名斷言 |
| --- | --- | --- | --- |
| IMPORT | 匯入同一份 PDF | H6／H5 | `H7_IMPORT_UI`、`H7_IMPORT_PDF_HASH`、`H7_IMPORT_TRACE_FACE` |
| CALIBRATION | 在 PDF 兩端點校準 | H6／H5 | `H7_CALIBRATION_UI`、`H7_CALIBRATION_20MM_PER_UNIT`、`H7_CALIBRATION_SAME_SOURCE` |
| ROOM_BEDROOM1 | 描繪並確認 bedroom1 | H6／H5 | `H7_ROOM_BEDROOM1_UI`、`H7_ROOM_BEDROOM1_PREVIEW_ZERO_WRITE`、`H7_ROOM_BEDROOM1_OUTLINE`、`H7_ROOM_BEDROOM1_LINEAGE` |
| ROOM_BEDROOM2 | 描繪並確認 bedroom2 | H6／H5 | `H7_ROOM_BEDROOM2_UI`、`H7_ROOM_BEDROOM2_PREVIEW_ZERO_WRITE`、`H7_ROOM_BEDROOM2_OUTLINE`、`H7_ROOM_BEDROOM2_LINEAGE` |
| ROOM_BEDROOM3 | 描繪並確認 bedroom3 | H6／H5 | `H7_ROOM_BEDROOM3_UI`、`H7_ROOM_BEDROOM3_PREVIEW_ZERO_WRITE`、`H7_ROOM_BEDROOM3_OUTLINE`、`H7_ROOM_BEDROOM3_LINEAGE` |
| ROOM_LIVING | 描繪並確認 living | H6／H5 | `H7_ROOM_LIVING_UI`、`H7_ROOM_LIVING_PREVIEW_ZERO_WRITE`、`H7_ROOM_LIVING_OUTLINE`、`H7_ROOM_LIVING_LINEAGE` |
| ROOM_DINING | 描繪並確認 dining | H6／H5 | `H7_ROOM_DINING_UI`、`H7_ROOM_DINING_PREVIEW_ZERO_WRITE`、`H7_ROOM_DINING_OUTLINE`、`H7_ROOM_DINING_LINEAGE` |
| FEATURES | 同案新增維修孔、柱與樑 | H2／H4／H6／H5 | `H7_FEATURES_UI`、`H7_FEATURES_HOLE`、`H7_FEATURES_RC`、`H7_FEATURES_PREVIOUS_RETAINED` |
| PLACE_BEDROOM1 | 明設房間承載位置 bedroom1 | H6／H5 | `H7_PLACE_BEDROOM1_UI`、`H7_PLACE_BEDROOM1_FRAME`、`H7_PLACE_BEDROOM1_PREVIOUS_RETAINED` |
| PLACE_BEDROOM2 | 明設房間承載位置 bedroom2 | H6／H5 | `H7_PLACE_BEDROOM2_UI`、`H7_PLACE_BEDROOM2_FRAME`、`H7_PLACE_BEDROOM2_PREVIOUS_RETAINED` |
| PLACE_BEDROOM3 | 明設房間承載位置 bedroom3 | H6／H5 | `H7_PLACE_BEDROOM3_UI`、`H7_PLACE_BEDROOM3_FRAME`、`H7_PLACE_BEDROOM3_PREVIOUS_RETAINED` |
| PLACE_LIVING | 明設房間承載位置 living | H6／H5 | `H7_PLACE_LIVING_UI`、`H7_PLACE_LIVING_FRAME`、`H7_PLACE_LIVING_PREVIOUS_RETAINED` |
| PLACE_DINING | 明設房間承載位置 dining | H6／H5 | `H7_PLACE_DINING_UI`、`H7_PLACE_DINING_FRAME`、`H7_PLACE_DINING_PREVIOUS_RETAINED` |
| SOURCES | 明設同一固定板材與門檻 | H4／H5 | `H7_SOURCES_UI`、`H7_SOURCES_PANEL_FIXED`、`H7_SOURCES_THRESHOLD`、`H7_SOURCES_ZERO_GEOMETRY` |
| FILL_BEDROOM1 | 完成面、鋪排、宿主與來源主格 bedroom1 | H4／H1／H5 | `H7_FILL_BEDROOM1_UI`、`H7_FILL_BEDROOM1_PREVIEW_ZERO_WRITE`、`H7_FILL_BEDROOM1_FORMAL`、`H7_FILL_BEDROOM1_GRID`、`H7_FILL_BEDROOM1_RETAINED` |
| FILL_BEDROOM2 | 完成面、鋪排、宿主與來源主格 bedroom2 | H4／H1／H5 | `H7_FILL_BEDROOM2_UI`、`H7_FILL_BEDROOM2_PREVIEW_ZERO_WRITE`、`H7_FILL_BEDROOM2_FORMAL`、`H7_FILL_BEDROOM2_GRID`、`H7_FILL_BEDROOM2_RETAINED` |
| FILL_BEDROOM3 | 完成面、鋪排、宿主與來源主格 bedroom3 | H4／H1／H5 | `H7_FILL_BEDROOM3_UI`、`H7_FILL_BEDROOM3_PREVIEW_ZERO_WRITE`、`H7_FILL_BEDROOM3_FORMAL`、`H7_FILL_BEDROOM3_GRID`、`H7_FILL_BEDROOM3_RETAINED` |
| FILL_LIVING | 完成面、鋪排、宿主與來源主格 living | H4／H1／H5 | `H7_FILL_LIVING_UI`、`H7_FILL_LIVING_PREVIEW_ZERO_WRITE`、`H7_FILL_LIVING_FORMAL`、`H7_FILL_LIVING_GRID`、`H7_FILL_LIVING_RETAINED` |
| FILL_DINING | 完成面、鋪排、宿主與來源主格 dining | H4／H1／H5 | `H7_FILL_DINING_UI`、`H7_FILL_DINING_PREVIEW_ZERO_WRITE`、`H7_FILL_DINING_FORMAL`、`H7_FILL_DINING_GRID`、`H7_FILL_DINING_RETAINED` |
| BATCH | 整屋五房一次下角材 | H2／H1／H4／H5 | `H7_BATCH_UI`、`H7_BATCH_SOURCE_CHAINS`、`H7_BATCH_PREVIEW_ZERO_WRITE`、`H7_BATCH_CANCEL_ZERO_WRITE`、`H7_BATCH_CONFIRMABLE`、`H7_BATCH_ONE_HISTORY`、`H7_BATCH_ALL_HOSTS`、`H7_BATCH_RETAINED` |
| UNDO_REDO | 整屋一次復原、重做 | H2／H4 | `H7_UNDO_REDO_UI`、`H7_UNDO_REDO_UNDO_EXACT`、`H7_UNDO_REDO_REDO_EXACT` |
| GENERAL | 一般物件畫布骨架 | H3／H5 | `H7_GENERAL_UI`、`H7_GENERAL_ALL_IDS`、`H7_GENERAL_SELECT_EXACT` |
| FACE_BEDROOM1 | 面內同一批骨架 bedroom1 | H3／H5 | `H7_FACE_BEDROOM1_UI`、`H7_FACE_BEDROOM1_NATIVE_READMODEL`、`H7_FACE_BEDROOM1_ALL_IDS`、`H7_FACE_BEDROOM1_SELECT_EXACT` |
| FACE_BEDROOM2 | 面內同一批骨架 bedroom2 | H3／H5 | `H7_FACE_BEDROOM2_UI`、`H7_FACE_BEDROOM2_NATIVE_READMODEL`、`H7_FACE_BEDROOM2_ALL_IDS`、`H7_FACE_BEDROOM2_SELECT_EXACT` |
| FACE_BEDROOM3 | 面內同一批骨架 bedroom3 | H3／H5 | `H7_FACE_BEDROOM3_UI`、`H7_FACE_BEDROOM3_NATIVE_READMODEL`、`H7_FACE_BEDROOM3_ALL_IDS`、`H7_FACE_BEDROOM3_SELECT_EXACT` |
| FACE_LIVING | 面內同一批骨架 living | H3／H5 | `H7_FACE_LIVING_UI`、`H7_FACE_LIVING_NATIVE_READMODEL`、`H7_FACE_LIVING_ALL_IDS`、`H7_FACE_LIVING_SELECT_EXACT` |
| FACE_DINING | 面內同一批骨架 dining | H3／H5 | `H7_FACE_DINING_UI`、`H7_FACE_DINING_NATIVE_READMODEL`、`H7_FACE_DINING_ALL_IDS`、`H7_FACE_DINING_SELECT_EXACT` |
| SPACE_BEDROOM1 | 原生資料建立並顯示 3D bedroom1 | H3／H4／H5 | `H7_SPACE_BEDROOM1_UI`、`H7_SPACE_BEDROOM1_SAME_IDS`、`H7_SPACE_BEDROOM1_NATIVE_GEOMETRY`、`H7_SPACE_BEDROOM1_VISIBLE` |
| SPACE_BEDROOM2 | 原生資料建立並顯示 3D bedroom2 | H3／H4／H5 | `H7_SPACE_BEDROOM2_UI`、`H7_SPACE_BEDROOM2_SAME_IDS`、`H7_SPACE_BEDROOM2_NATIVE_GEOMETRY`、`H7_SPACE_BEDROOM2_VISIBLE` |
| SPACE_BEDROOM3 | 原生資料建立並顯示 3D bedroom3 | H3／H4／H5 | `H7_SPACE_BEDROOM3_UI`、`H7_SPACE_BEDROOM3_SAME_IDS`、`H7_SPACE_BEDROOM3_NATIVE_GEOMETRY`、`H7_SPACE_BEDROOM3_VISIBLE` |
| SPACE_LIVING | 原生資料建立並顯示 3D living | H3／H4／H5 | `H7_SPACE_LIVING_UI`、`H7_SPACE_LIVING_SAME_IDS`、`H7_SPACE_LIVING_NATIVE_GEOMETRY`、`H7_SPACE_LIVING_VISIBLE` |
| SPACE_DINING | 原生資料建立並顯示 3D dining | H3／H4／H5 | `H7_SPACE_DINING_UI`、`H7_SPACE_DINING_SAME_IDS`、`H7_SPACE_DINING_NATIVE_GEOMETRY`、`H7_SPACE_DINING_VISIBLE` |
| SCHEDULE_BEDROOM1 | 來源面料單加入整屋裁切 bedroom1 | H3／H5 | `H7_SCHEDULE_BEDROOM1_UI`、`H7_SCHEDULE_BEDROOM1_EXACT_ROWS`、`H7_SCHEDULE_BEDROOM1_ZERO_WRITE`、`H7_SCHEDULE_BEDROOM1_CUTTING_SCOPE` |
| SCHEDULE_BEDROOM2 | 來源面料單加入整屋裁切 bedroom2 | H3／H5 | `H7_SCHEDULE_BEDROOM2_UI`、`H7_SCHEDULE_BEDROOM2_EXACT_ROWS`、`H7_SCHEDULE_BEDROOM2_ZERO_WRITE`、`H7_SCHEDULE_BEDROOM2_CUTTING_SCOPE` |
| SCHEDULE_BEDROOM3 | 來源面料單加入整屋裁切 bedroom3 | H3／H5 | `H7_SCHEDULE_BEDROOM3_UI`、`H7_SCHEDULE_BEDROOM3_EXACT_ROWS`、`H7_SCHEDULE_BEDROOM3_ZERO_WRITE`、`H7_SCHEDULE_BEDROOM3_CUTTING_SCOPE` |
| SCHEDULE_LIVING | 來源面料單加入整屋裁切 living | H3／H5 | `H7_SCHEDULE_LIVING_UI`、`H7_SCHEDULE_LIVING_EXACT_ROWS`、`H7_SCHEDULE_LIVING_ZERO_WRITE`、`H7_SCHEDULE_LIVING_CUTTING_SCOPE` |
| SCHEDULE_DINING | 來源面料單加入整屋裁切 dining | H3／H5 | `H7_SCHEDULE_DINING_UI`、`H7_SCHEDULE_DINING_EXACT_ROWS`、`H7_SCHEDULE_DINING_ZERO_WRITE`、`H7_SCHEDULE_DINING_CUTTING_SCOPE` |
| PURCHASE | 整屋裁切與採購匯出 | H5 | `H7_PURCHASE_UI`、`H7_PURCHASE_PLAN_COMPLETE`、`H7_PURCHASE_EXACT_CONSERVATION` |
| SAVE | 另存本次完整專案 | H6／H5 | `H7_SAVE_UI`、`H7_SAVE_BYTES`、`H7_SAVE_UNCHANGED` |
| COLD_OPEN | 新服務及瀏覽器重開同一檔 | H6／H3 | `H7_COLD_OPEN_UI`、`H7_COLD_OPEN_NEW_PROCESS`、`H7_COLD_OPEN_SCENE_EXACT`、`H7_COLD_OPEN_METADATA_EXACT`、`H7_COLD_OPEN_NATIVE_EXACT` |

## 現在尚缺的整屋入口

此基底只有單面的骨架工作區。只讀核對 PR #510 的現行 head 0f09e683ac85017272127e1cc89a462fbb731988，交付仍是原生／HTTP 多面整批，PR 本文也明確說 App 多選入口未做；它不能提供正式 whole-house batch UI selectors。

在前面的實際鋪排與主格流程都通過後，driver 應在 H7_BATCH_UI 具名記錄此產品缺口，主要由 H2／H4 接續，容量另由 H1 處理。更早的真缺口仍須保留在原步驟，不能跳過它只為抵達 batch。

後續若提供 DOM hooks，只能先當作尚未落地的測試適配建議；不得把建議 selector 宣稱為現行產品契約。整合真入口後應改 adapter 接到實際控制，保持真實選五房、整批預覽／取消／確認及一筆歷史的檢查；不得把 readiness 改成 pass，也不得以 native batch calls 繞過 UI。

driver 的 batch 段預留以下 hook 建議，**全部尚未在這份產品基底落地**；H2／H4 可採用同樣的可觀察欄位，或在交付真實介面後調整 adapter 對應，不改各具名斷言的意思。

| 測試適配建議 | 用途 |
| --- | --- |
| `[data-ft-batch-open]` | 正常使用者的整屋入口。對已核對的單面產品指紋，入口不存在時紅在 `H7_BATCH_UI`。產品來源指紋改變且 adapter 找不到可用入口時，記錄測具未驗並重核實際介面。 |
| `[data-ft-batch-source="<fillId>"]` | 明選本次五條正式鋪排；同項的 `data-source-boundary`、`data-host-id`、`data-grid-id` 須反映原生來源鏈 |
| `[data-ft-batch-field="timberWidth"]`、`timberDepth`、`maxSecondarySpacing` | 實際輸入角材寬、厚、固定治具步距 |
| `[data-ft-batch-materials]` | 明確確認本次材料／RC 來源語意 |
| `[data-ft-batch-action="preview"]`、`cancel`、`confirm`、`close` | 真實預覽、取消、確認、返回控制 |
| `[data-ft-batch-status]`、`[data-ft-batch-preview-face]`、`[data-ft-batch-error]` | 觀察狀態、逐房預覽身分及原生拒絕訊息；不能用測具寫入的值充當產品結果 |

H3 面內骨架可參照 PR #527 已有的原生完整讀取模型與選取控制，但需以 H3 真正整合的 head 重核。3D 骨架要等實際原生世界座標與視圖資料，不由前端自行推算，也不能拿一般物件畫布結果代替。

## 自測與本次實跑界線

原交付的兩寬在校準處停止。後續已分別取得 Node 自測、真 Chromium 與正式登錄的結果。[原始走查](https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7325612891)

| 層級 | 本次已取得的原始結果 | 能支持的結論 |
| --- | --- | --- |
| PDF／輸入產生器的 Node 自測 | stage2_fixture_selftest.cjs：10／10；三條具名撤回各 0／1／0 | 產生器在宣告輸入上可重現，座標／PDF 損壞會被指定裁判拒絕 |
| 分類與完整性裁判的 Node 自測 | stage2_judge_selftest.cjs：20／20 | 產品、環境、腳本與 not-run 分類能分開；不能據此宣稱產品流程通過 |
| 真原生輸入探針 | 官方 bridge 接受五個面、一孔、一柱、一樑，唯讀查詢零寫入；exit 0 | 只證明場景輸入能進原生，不是從 PDF 經 UI 走到採購 |
| 研究 oracle | 四種直排場景回 geometry_ok；交丁以具名未支援保留 | research_only，product_authorized: false；不替產品授權或把交丁換成直排 |
| browser adapter 的純函式 Node 自測 | stage2_browser_selftest.cjs：8／8；五條具名撤回各 0／1／0 | 步驟宣告、來源鏈、資料保留、校準負控制輸入及逐身分角點核對成立；不證明任何 DOM 操作已跑通 |
| UI 導航、來源與網路分類的 Node 自測 | stage2_browser_adapter_selftest.cjs 共 17 項，原測具通過 13 項，新增 4 項各自具名失敗，修正後 17 項全過。[先紅](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471994465/job/145522509986) · [後綠](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472122086/job/145522934269) | 涵蓋逐層返回、交易尚未釋放、上層延後出現、無法操作與已知產品缺口的區分 |
| 校準／3D 控制、採購模組與保存欄位的 Node 自測 | stage2_browser_display_selftest.cjs 共 19 項，獨立審查全部通過 | 執行 CALIBRATION／SPACE callback、metadata 與產品指紋模組，觀察展開、重畫後再展開、面板捲動與 4001 mm 的判定 |
| 完整角材網格的獨立 Node 裁判 | stage2_mesh_contract_selftest.cjs：33／33 | 接受合法面內細分；逐身分與宿主核對原生角點、六面覆蓋、無重疊、封閉拓樸及 BigInt 精確體積，拒絕缺面、錯位或互換身分 |
| 隔離 runner 的 Node 自測 | stage2_runner_selftest.cjs 共 10 項，四條具名撤回各 0／1／0 | synthetic-unit 的啟停、身分、兩寬彙總與冷開控制成立。實際保存與新服務冷開須走到對應產品步驟再驗。 |
| 資料鏈／採購裁判的 Node 自測 | stage2_flow_contract_selftest.cjs：44／44；另用產品真 CSV 產生器核對 12 組輸出 | 確認指定輸入上的身分、逐根範圍、單料守恆與 CSV 解析，不等於整屋 UI 已走到採購 |
| 真 Chromium 一般走查 | 於 `456ea974` 的正式留存中，1400 × 900、390 × 844 各有一次完成 20／41 步，止於整屋批次入口。獨立審查以同一 head 重走，390 寬三次分別止於 7、8、20 步；前兩次發生在返回工作區。 | 同一版本已有互異觀察，逐次保留步數、窄版截圖與第一個具名錯誤。[兩寬原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47091492507) · [獨立重走](https://github.com/ZhiQiYang/geometry-axiom/pull/546#issuecomment-7430780631) |
| 真 Chromium 校準負控制 | `456ea974` 兩寬實際輸入 4001 mm，各自 exit 1 並停於 `H7_CALIBRATION_20MM_PER_UNIT`。獨立審查再次重現。 | 後續房間、填充及整屋操作均未執行。[兩寬原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47091492507) |

修正返回流程後，在 `37acb665cddf0e5a52013e7ebdcb839f42c70a1c` 以 Chromium 158.0.8127.88 一般走查兩寬各一次，再以獨立審查使用的 158.0.8127.36 各三次。八次都通過 20／41 步，保留五房正式輪廓、同案孔柱樑、房間放置、完成面與來源主格；各自首個錯誤為 `H7_BATCH_UI`、退出 1，基礎設施錯誤 0。同一版的 4001 mm 負控制在兩寬都通過 2／41 步後紅在 `H7_CALIBRATION_20MM_PER_UNIT`，實得每單位約 20.005 mm。[系統版本、審查版本三次與校準原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472247766)

十八項撤回逐項重跑 baseline、撤回、還原，全部取得 0／1／0 與指定失敗斷言。四個新增反例分別撤掉房間交易等候、把未退出工作區歸給產品、把缺一般 selector 歸給產品，以及把未核對的產品版本當成已知批次缺口。報告另附各次被撤回檔案的 SHA-256。[十八項撤回與原始輸出](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473322888/job/145526832840)

重跑測具自測可使用：

```sh
node --test tests/diagnostics/stage2_fixture_selftest.cjs tests/diagnostics/stage2_judge_selftest.cjs tests/diagnostics/stage2_flow_contract_selftest.cjs tests/diagnostics/stage2_mesh_contract_selftest.cjs tests/diagnostics/stage2_runner_selftest.cjs tests/diagnostics/stage2_browser_selftest.cjs tests/diagnostics/stage2_browser_adapter_selftest.cjs tests/diagnostics/stage2_browser_display_selftest.cjs
```

在 `456ea974` 八組已有正式計數與成本收據，獨立審查重跑 157／157，0 skip。新增四個反例後，官方量測取得 adapter 17／17（0.158536 秒）、display 19／19（0.117518 秒），規劃上界各 2,000 毫秒。八組正式計數現合計 161 項。逐組宣告、成本與原件雜湊分別存於 `tests/suites.d/`、`tests/native-costs.d/` 與 `tests/registry-evidence/native/`。[獨立審查](https://github.com/ZhiQiYang/geometry-axiom/pull/546#issuecomment-7430780631) · [adapter 正式量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472793782) · [display 正式量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473407420)

本 PR 另修正五分鐘證據作業的簽出範圍，並處理歷史登錄測試與現行資料的相容性。正式 native、browser、證據新鮮度與獨立終審各有自己的結果。整屋批次、面內與 3D 骨架、採購和冷開的完整使用者流程仍待實際走到。
