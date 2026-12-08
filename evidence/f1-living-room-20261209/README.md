# F1 客廳：真 App 走查與獨立比對證據

**已交付可重跑的紅燈驗收場景；完整骨架、料單及採購尚未通過。** 這個目錄保留真 App 建出的部分專案、獨立 oracle、兩寬走查、42 張逐步截圖與不符明細。它不把拒絕、空料單或缺參數寫成整案成功。

產品基準：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。正式走查於 **2026-12-08 17:34:50–17:35:31（Asia/Taipei）**執行；分支日期依任務指定為 `codex/f1-living-room-20261209`。本次沒有修改產品、公理或既有 oracle。

## 先看這些檔案

| 交付 | 連結及範圍 |
|---|---|
| 1400 px 範例專案 | [F1-living-room-partial-1400.gcanvas](run/1400/F1-living-room-partial-1400.gcanvas) |
| 390 px 範例專案 | [F1-living-room-partial-390.gcanvas](run/390/F1-living-room-partial-390.gcanvas) |
| 逐項比對 | [COMPARISON.md](COMPARISON.md)、[comparison.json](comparison.json) |
| 逐板／逐支明細 | [panel-comparison.csv](panel-comparison.csv)、[timber-comparison.csv](timber-comparison.csv)；每寬 16 張板與完整 95 支角材期望 |
| 產品與假設問題 | [FINDINGS.md](FINDINGS.md) |
| 原始來源、需要使用者提供 | [SOURCES.md](SOURCES.md)、[source-excerpts.json](source-excerpts.json) |
| 獨立推導 | [ORACLE.md](../../tests/diagnostics/f1-living-room-20261209/ORACLE.md)、[oracle.json](oracle.json)、[盲算交叉核對](INDEPENDENT-REVIEW.md) |
| 獨立構造平面圖 | [oracle-plan.svg](oracle-plan.svg)；明標非 App 結果，保留兩段 R43 不足 |
| R03／R04 可記層級 | [REQUIREMENTS.md](REQUIREMENTS.md) |
| 重跑腳本與操作說明 | [diagnostics/README.md](../../tests/diagnostics/f1-living-room-20261209/README.md) |

兩份 `.gcanvas` 都由一般 App 操作後的「另存新檔」產生，內含 `world.scene` 與 `manifest.json`。它們有 L 形外環、柱平面孔、B1 樑、915×1830×6 面材來源、X=8 參數、完成面、鋪排、派生宿主及來源主格；**沒有 95 支正式骨架，也沒有採購方案**。材質來源 id 隨新專案產生，所以兩份檔案的雜湊不相同；幾何與數量按各自正式來源核對。

## 主要結果

| 項目 | 獨立期望／判斷 | 兩寬 App 結果 |
|---|---|---|
| 平面與柱孔 | L 形，扣孔淨面積 20,600,000 mm² | 正式場景與冷開均相符 |
| B1、完成高與分層 | B1 為 x[0,5000]、y[1350,1650]、z[2400,2800]；C=2361，板層至2367、角材層至2400 | 相符，B1 不扣這兩層 |
| 面材 | 16 來源板／16 分片／7 整片／9 裁切板，板本體20,542,832 mm² | 逐板相符；不是採購最佳化張數 |
| 骨架讀取的孔數 | 同一來源有 1 孔 | **三個模板全部回 0：產品資料不符** |
| 生成骨架 | 政策構造95支、總長102,904mm | `FT_READ_CONTRACT`，生成器呼叫0次、沒有正式角材 |
| 全縫承接 | 獨立政策構造本身有2段0/0<X8 | 不能假定95支必然全縫合格；App空骨架是另一狀態 |
| 料單 | 95支各自應有身分與長度 | 正式來源面＋派生宿主共0支，阻擋不符 |
| 裁切入口 | 需正式角材需求件 | App因空料單拒絕，未進設定表 |
| 採購量 | 缺S/e/k/a/r_min/宣告餘料，應保持null | 沒有方案；不是0購入，也未實測MISSING_SETTING |
| 另存與冷重開 | 原場景及完整PF狀態守恆 | 兩寬均相符；新native session、新browser process |

**孔數錯誤與模板未支援是兩項不同結果。** 原生回覆 `ok:true` 並不表示欄位與正式場景一致；本次逐項比對因此要報紅。不能為了保留 `BLOCKED` 結束碼而忽略此資料不符，詳見 [FINDINGS F1-01](FINDINGS.md#f1-01骨架來源讀取把-1-個柱孔報成-0)。

最終比較為 **`FAIL`／結束碼1**。每寬65項檢查：56項相符、6項阻擋、3項產品來源孔數不符；兩寬共130項。執行器、觀測schema及檔案完整性錯誤為0。板片明細共32列，角材期望與缺件明細共190列。

## 執行與限制

- 環境：Python 3.12.16、Python Playwright 1.62.0、Chrome for Testing headless shell 158.0.8127.107；viewport 分別 1400×900、390×844。
- 執行原件：[execution.json](run/execution.json)，包含腳本／輸入 SHA-256、產品基準、瀏覽器參數與起訖時間。
- 版本核對：[建模 runtime probe](run/build-runtime-probe.txt)、[1400 冷開 probe](run/reopen-1400-runtime-probe.txt)、[390 冷開 probe](run/reopen-390-runtime-probe.txt)。腳本依這些 probe 驗原生來源與 binary 指紋。
- 每寬各有獨立新專案；冷開前替換服務和瀏覽器程序，並由普通「新增專案」清除服務預帶的起始範例，再由檔案選擇器載入保存檔。原始 `session` 確有改變。
- App 寫入全部走可見表單、選單、按鈕與滑鼠；只有狀態觀察、座標換算與等待使用唯讀查詢。沒有核心場景注入、API 回覆替換、強制點擊或 CSS 修改。
- 保存使用 App 內建下載後備；headless 環境只移除 `showSaveFilePicker` 瀏覽器能力。沒有宣稱已驗作業系統原生另存對話框。
- 正式走查沒有 page errors。早期腳本整理期間曾觀察到瀏覽器 target 被外部 SIGKILL（errorCode 9）及尚未等待 UI 載入的腳本錯誤；沒有把它們列為產品幾何缺陷。這個 `run/` 是完整重跑的單次正式證據，各步沒有拼接不同嘗試。
- `walk.py` 正式結束碼2：可達路徑、保存及冷開完成，骨架受阻。`compare.py` 會因真實孔數不符回1；兩者分別描述走查是否執行完與產品資料是否相符，不能互換。
- 這是雲端實際 App、指定viewport的走查；390px不等於實體手機驗收，不寫L5。沒有執行正式整合CI或使用者施工驗收。

## 每一步的截圖

每張 PNG 旁都有同名 `.txt`，保存當步可見文字；每寬完整原生讀回在 `result.json`，網路觀察在 `native-ui-responses.json`。

| 步驟 | 1400 px | 390 px |
|---|---|---|
| 01 新專案 | [畫面](run/1400/01-new-project.png) | [畫面](run/390/01-new-project.png) |
| 02 從普通入口建立面 | [畫面](run/1400/02-initial-face.png) | [畫面](run/390/02-initial-face.png) |
| 03 外框尺寸與2361高程 | [畫面](run/1400/03-outer-size-and-finish-height.png) | [畫面](run/390/03-outer-size-and-finish-height.png) |
| 04 L形缺角 | [畫面](run/1400/04-l-shaped-outer.png) | [畫面](run/390/04-l-shaped-outer.png) |
| 05 400×400柱孔 | [畫面](run/1400/05-column-footprint-hole.png) | [畫面](run/390/05-column-footprint-hole.png) |
| 06 B1明設尺寸 | [畫面](run/1400/06-b1-explicit-dimensions.png) | [畫面](run/390/06-b1-explicit-dimensions.png) |
| 07 B1建立 | [畫面](run/1400/07-b1-created.png) | [畫面](run/390/07-b1-created.png) |
| 08 材料發布預覽 | [畫面](run/1400/08-material-preview.png) | [畫面](run/390/08-material-preview.png) |
| 09 X=8正式來源 | [畫面](run/1400/09-threshold-source.png) | [畫面](run/390/09-threshold-source.png) |
| 10 完成面與鋪排輸入 | [畫面](run/1400/10-finish-and-layout-inputs.png) | [畫面](run/390/10-finish-and-layout-inputs.png) |
| 11 原生鋪排預覽 | [畫面](run/1400/11-finish-and-layout-preview.png) | [畫面](run/390/11-finish-and-layout-preview.png) |
| 12 正式確認鋪排 | [畫面](run/1400/12-finish-and-layout-confirmed.png) | [畫面](run/390/12-finish-and-layout-confirmed.png) |
| 13 跟隨鋪排的主格 | [畫面](run/1400/13-follow-fill-grid.png) | [畫面](run/390/13-follow-fill-grid.png) |
| 14 政策A固定治具拒絕 | [畫面](run/1400/14-framing-fixed-rejected.png) | [畫面](run/390/14-framing-fixed-rejected.png) |
| 15 矩形第一片拒絕 | [畫面](run/1400/15-framing-rejected.png) | [畫面](run/390/15-framing-rejected.png) |
| 16 單一直樑模式拒絕 | [畫面](run/1400/16-framing-beam-rejected.png) | [畫面](run/390/16-framing-beam-rejected.png) |
| 17 來源面與派生宿主料單 | [畫面](run/1400/17-timber-schedule-empty.png) | [畫面](run/390/17-timber-schedule-empty.png) |
| 18 裁切入口拒絕空需求 | [畫面](run/1400/18-cutting-entry-blocked.png) | [畫面](run/390/18-cutting-entry-blocked.png) |
| 20 另存下載 | [畫面](run/1400/20-project-downloaded.png) | [畫面](run/390/20-project-downloaded.png) |
| 21 新服務／新瀏覽器重開 | [畫面](run/1400/21-cold-reopen.png) | [畫面](run/390/21-cold-reopen.png) |
| 22 冷開後完成面結果 | [畫面](run/1400/22-cold-reopen-layout.png) | [畫面](run/390/22-cold-reopen-layout.png) |

步驟19是進入裁切設定後求方案的分支，本次在18就被空需求阻擋，因此沒有捏造第19張結果圖。正式截圖共42張。

## 檔案完整性

兩份 App 原生下載檔：

| 檔案 | bytes | SHA-256 |
|---|---:|---|
| `F1-living-room-partial-1400.gcanvas` | 2999 | `bf5f9c0aac82e196919b26ab092c0608d910d051834aec6e082ea99d520d4fa7` |
| `F1-living-room-partial-390.gcanvas` | 2999 | `bd1958d0d3dea3ef6b86da7099f16fbe559bdb63b0b12036158563e401d05f28` |

保存檔、現場觀察與冷重開的對照由 `compare.py` 重新計算，並非只相信走查腳本寫出的 `true`。所有輸入和逐項判斷詳列於 `comparison.json`。
