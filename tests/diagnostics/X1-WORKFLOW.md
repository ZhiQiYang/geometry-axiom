# Z7 / X1：全流程接縫診斷與第一片 UI 段

基底：`f9c911cb17028e1fac633f15a0823f839de00ede`。本診斷不修改公理層，不建立新產品資料格式。

## 三種執行範圍

`x1_pdf_to_procurement.py` 先用 repo 現成的
`geometry-web/docs/fixtures/issue54-public-rooms.pdf`。Node 輔助程式載入真正的 vendored PDF.js、
`RoomOutline.pdfObstacles/region/integerProposal`，並從當前 `app.js` 取出真正的
`feUnderlayApplyScale` 與座標轉換函式執行。校準的 DOM、繪圖與 metadata callback 是明示替代的
測試 plumbing；這不驗證瀏覽器匯檔、事件、ReferenceWorkspace 保存或人工核對操作。
兩點距離 200 個來源單位，試驗輸入指定為 2000 mm；取得的內緣為
`[[320,320],[2280,320],[2280,1480],[320,1480]]`，即 1960 × 1160 mm。

| 模式 | 真的執行的接點 | 判定 |
|---|---|---|
| `audit` | PDF → 校準 → 整數房間 → native boundary/placement；另行明示高度，呼叫真 D07 與 model-base | R13 無記錄接點、D07 頂面未進 live World，具名紅；其後全流程步驟標 blocked |
| `existing-chain` | repo 既有 F4 走道輸入另建獨立 live 試驗面 → 真 R02 完成面／鋪排／派生宿主／from-fill 主格 → R03 明選沿用 → 真 native references → 真料單與裁切／採購模組 | 第一片 baseline 紅在 `X1_R02_EXISTING_CHAIN_REACHES_R03`；P 後局部接點預期綠，仍不代表全流程 |
| `all`（預設） | 以上兩個範圍分開記錄 | 即使第一片轉綠，R13 與 D07 接點仍紅，總 exit 1 |

`audit` 的 D07 探測明列獨立輸入高度 2800 mm、無材料牆、空 obstacles；這些是試驗輸入，
不是從 PDF 或 R13 推得的量測或「沒有 RC」證明。D07 產出的 6 面封閉模型體積應為
6,366,080,000 mm³，並確認原 live dump 不變。程式不把 package 的 `base_scene` 載入 live World
來冒充產品接點。

`existing-chain` 只讀 `geometry-core/framing-template/oracle/oracle-golden.json` 既有的
`rooms.F4走道.room.outer` 輸入，與原 P205 的可接受房間一致；不讀 oracle 的角材輸出來產生產品結果。
完成面高度明選為 2500 mm。它不是 PDF 的房間、D07 的頂面或 R13 的輸出。
原 PDF 的 1960 × 1160 mm 矩形在 `flat-ceiling/1` 另會被既有政策判為 `POLICY_RULE_CONFLICT`；
因此沒有縮放或重畫 PDF 來冒稱全流程接通。材料與工法值均為明列的試驗輸入：915 × 1830 × 6 mm 板、2 mm 縫、
27 × 33 mm 角材、8 mm 承接、367 mm 副骨間距上限。裁切試料為 6000 mm、兩端各修 5 mm、
鋸縫 3 mm、加工餘量 0 mm、留用下限 300 mm。程式以真 `CuttingPlan.verify` 核對
構件覆蓋與長度守恆，不以硬寫數量作通過條件。

## 原生執行

先按 repo `tests/binaries.py` 正常流程建立獨立的 bridge 與 model-base，明傳路徑。
診斷使用官方 `inspect_one` 驗 freshness；stale/missing 是 exit 2，不能算測試先紅。
輸出目錄必須是新目錄，避免覆寫上一輪的原件。

```bash
python -B tests/diagnostics/x1_pdf_to_procurement.py \
  --bridge /tmp/geometry-z7-x1-tests/bridge \
  --model-base /tmp/geometry-z7-x1-tests/model-base \
  --mode all --out /tmp/x1-all-new
```

每輪保存：PDF/產品來源 SHA-256、實際校準與候選、所有 native request/reply、原始 bridge stdout/stderr、
D07 原 request/preview、正式 `.scene`、references、料單、裁切結果、採購量與總報告。
Python/Node 錯誤保留原訊息；不把啟動、匯入或 fixture 建置錯誤算成指定產品斷言被殺。

本腳本故意不登錄為綠 CI 套件。第一片的原生回歸由 `tests/test_x1_existing_fill.py`
與對應 suite 片段負責；它們的通過不會讓這份全流程診斷假綠。

## Chromium 全流程走查（待套用端實跑）

安裝既有 Playwright/Chromium，啟動專用服務並通過 `/runtime` 的 fresh/root 驗證。
此程式只操作自己的新瀏覽器 context；`GEOMETRY_X1_ISOLATED=1` 是操作者對服務隔離的明示聲明。

```bash
GEOMETRY_TEST_URL=http://127.0.0.1:PORT/ \
GEOMETRY_X1_ISOLATED=1 GEOMETRY_X1_OUT=/tmp/x1-browser-new \
node tests/diagnostics/x1_pdf_workflow_browser.cjs
```

1400 × 900 與 390 × 844 各走一次：新專案 → 真檔案選擇器匯入現成 PDF → 兩點校準 →
拾取 PDF 候選 → 勾選核對 → 正式確認。正式 ring 必須與上面的整數輪廓一致。
目前應紅在 `X1_BROWSER_R13_HEIGHT_RC_HANDOFF`；D07 以後列 blocked，不補假記錄、不重畫頂面續綠。
R13 合入後仍需把該版真正的輸入與交接接進此診斷；僅宣告能力字串不會自行變成通過。

## 第一片狹域撤回

```bash
python -B tests/diagnostics/x1_existing_fill_withdrawal.py --out /tmp/x1-narrow-new \
  --only X1_PANEL_VERSION X1_FINISH_OBSTACLES X1_FRAME_AXES X1_STAGGER \
  X1_GRID_MAIN_ALONG X1_SECOND_FINISH X1_SECOND_FILL X1_HOST_GUIDE
```

每次只在暫存來源副本撤掉一條檢查，先用原版跑同一組 subTest，再驗具名失敗、還原後重跑。
障礙物撤回後原本的 World 柱樑守門仍拒絕，失去的是 `EXISTING_LAYOUT_MISMATCH` 拒絕碼，
不是障礙物變得可接受。「宿主另有格」另用正式建格指令證明「一面一格」在 R03 之前就會拒絕且零寫入；
宿主內容的具名撤回使用可合法保存的輔助線，而非人工構造非法 World。

## 第一片 Chromium 模組 P4921

`geometry-web/canvas_sections/P4921.js` 是獨立局部 UI 驗收，不是上述全流程的替代。
它在專用服務用真 native 交易建立 R02 fixture，再用真正的 UI 點擊與鍵盤操作：
開啟該面 → 屬性 → 完成面與鋪排 → 下角材 → 明選既有鋪排／宿主／主格與材料來源 →
預覽／取消 → 再預覽／確認 → 復原／重做。1400 與 390 px 都檢查：

- 既有鏈可明選，但不自動代選。
- 預覽、取消零寫入；確認恰好一筆歷史。
- 完成面、鋪排、宿主與主格宣告逐字保留，沒有另建一套。
- 角材引用所選 host，原板材與 threshold 引用保留。
- 一次 undo/redo 恢復精確 dump，表單不超出視窗，沒有新瀏覽器例外。

依 `AGENTS.md` 啟動隔離服務後，可單跑局部模組（`GEOMETRY_FEEDBACK_DIR` 同服務且在 TEMP 下）：

```bash
GEOMETRY_TEST_URL=http://127.0.0.1:8799/ \
GEOMETRY_CANVAS_MODULE_ONLY=1 GEOMETRY_CANVAS_MODULE=P4921 node geometry-web/cdp_test.js
```

桌面直接走屬性頁籤；只有在檢查器切換鈕可見且收合時才點它。
上面的 partial 模式不比較 golden、不算正式 canvas 片驗收。

候選 `geometry-web/cdp_sections.d/P4921.json` 只由
`node geometry-web/canvas_registry.js stage-module --id P4921` 產生。
目前零 count 是未採納 placeholder；不得直接改成猜測數字。
請套用端在真 Chromium 全綠後跑 `Canvas section measurement`，依
`tests/FRAGMENTED-REGISTRIES.md` 用官方 artifact 的 `import-cost` 導入真正 count/cost，
再跑正式 canvas 兩片與 complete coverage。

P4921 不涵蓋冷開新瀏覽器的 `.gcanvas` 驗收、實體手機、IME 或輔助技術。
局部 Chromium／native／Node 不算全鏈驗收，也不變更需求層級。
