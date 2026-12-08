# F1 客廳：可重跑的端到端診斷

本目錄把 **有來源的 1:1 F1 治具**、獨立算術期望、真 App 操作與逐項比對分開保存。它不是已核對的現場施工案，也不是已全程通過的驗收。

基準產品為 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。本分支只增加診斷、文件及證據，沒有修改產品核心、現行公理或既有 oracle。

## 目前結論

- F1 是 5000×4800 mm 外包絡、右下缺 1800×1800 mm 的 L 形，內含 `(2300,1300)` 至 `(2700,1700)` 的柱孔，以及 B1 樑。完整來源及欠缺資料見 [SOURCES.md](../../../evidence/f1-living-room-20261209/SOURCES.md)。
- 本次明選來源 demo 的 F1 初值 `C=min(2500,2400−6−33)=2361 mm`。全域 2500 mm 保留為撞樑反例。2361 不是現場已確認高度。
- 獨立排板結果：16 張來源板、16 個分片、7 whole／9 cut；板本體面積 20,542,832 mm²。來源板數不是二維裁切最佳化後的購入數。
- 獨立政策 A 構造：27×33 mm 角材共 95 支、102,904 mm。兩段 R43 承接不足原樣保留；不能把此構造稱為全縫合格。
- 目前 App 的三個平釘入口都拒絕這個有孔 L 形，不能確認 F1 骨架。空料單及裁切空需求的拒絕，不是 0 用料的驗收通過。
- 原始骨架讀取還把正式場景的1個孔回報為0；兩寬的三個模板都重現。最終比較因此為 `FAIL`／結束碼1，與走查本身完成可達流程的結束碼2分開。
- `.gcanvas` 的檔名明列 `partial`；其中的建面、B1、完成面、鋪排、派生宿主與來源主格是 App 真正建立並下載的內容。沒有從 oracle 載入 95 支預製場景。

完整實測、畫面及原生讀回以 [evidence](../../../evidence/f1-living-room-20261209/README.md) 和 [COMPARISON.md](../../../evidence/f1-living-room-20261209/COMPARISON.md) 為準。

## 檔案分工

| 檔案 | 用途 |
|---|---|
| `scenario.json` | 有來源的輸入、診斷明選、未提供值；不是產品輸出 |
| `oracle.py` | 僅 Python 標準函式庫；座標壓縮求板片、區間構造逐支角材、R43 掃描及 R48／R49 一維排料；不 import 或執行產品 |
| `ORACLE.md` | 每一步推導、逐支區間與條文來源、採購缺項、2500 mm 反例 |
| `walk.py` | Python Playwright；新專案的一般 click／fill／select／pointer 路徑，兩寬分別建案；另存後用新服務及新瀏覽器重開 |
| `compare.py` | 只讀 oracle、App 原始觀察與 `.gcanvas`；環序正規化、板片逐項比對、95 支逐件缺項、另存及冷開核對 |
| `render_oracle.py` | 把獨立構造畫成精確 SVG；不是 App 截圖，也不參與期望值計算 |

## 重跑

從 repo 根目錄執行。需要 Python 3、Python Playwright、可執行的 Chromium，以及專案原有 `geometry-web/start_local.py` 所需的原生建置環境。瀏覽器執行檔請給本機實際路徑；本次使用的版本、啟動參數及 runtime 指紋都在 evidence 的 `run/execution.json` 與各次 `*-runtime-probe.txt`。

```bash
python3 tests/diagnostics/f1-living-room-20261209/oracle.py --self-test

python3 tests/diagnostics/f1-living-room-20261209/oracle.py \
  > /tmp/f1-oracle-replay.json

python3 tests/diagnostics/f1-living-room-20261209/walk.py \
  --out /tmp/f1-living-room-replay \
  --widths 1400 390 \
  --chromium /absolute/path/to/chromium \
  --binary-dir /tmp/f1-living-room-20261209/bin

python3 tests/diagnostics/f1-living-room-20261209/compare.py \
  --walk-dir /tmp/f1-living-room-replay \
  --oracle /tmp/f1-oracle-replay.json \
  --out /tmp/f1-living-room-replay-comparison
```

`walk.py` 預設使用埠 18909，可用 `--port` 改為其他空埠。它只啟停自己建立的服務。各寬使用全新 browser context，並由檔案選單建立空白專案；冷開再替換整個 native service 與 browser process。它不清空既有服務、不開發用熱重載，也不借用另一個工作階段的測試實例。

若瀏覽器需要不同暫存目錄，可在呼叫時設定 `TMPDIR`；原生 launcher 保留其正常 `/tmp` 執行規則。請使用新輸出目錄，保留前一次證據，不把失敗步驟的殘留圖片混入下一輪。

### 結束碼

| 程式 | 結束碼 | 意義 |
|---|---:|---|
| `oracle.py --self-test` | 0 | 獨立算術與見證測試通過；不代表 F1 全案通過 |
| `oracle.py` | 2 | 本版固定輸入仍有 R43 不足、採購缺值；輸出 `BLOCKED` |
| `walk.py` | 2 | 已執行到目前可達步驟、保存及冷開，並重現產品阻擋；不是完整驗收綠燈 |
| `walk.py` | 1 | 執行器、瀏覽器、未預期 UI／讀回或保存錯誤；不得當成已知阻擋通過 |
| `compare.py` | 2 | 有明列的產品阻擋／欠缺輸入／不成立的成功假設 |
| `compare.py` | 1 | 未預期不符、缺證據、檔案或冷開內容不一致 |
| `compare.py` | 0 | 才表示該比對器的完整驗收條件全部通過；本次沒有這個結果 |

本版 `walk.py` 明確等待三個 F1 拒絕狀態；產品日後開始支援時，這段會變紅，需增加真正的候選確認及逐支比對步驟，不能把超時改成忽略後繼續宣稱完整。相同地，補採購參數須建立新來源版本，再重算期望，不能修改期望數字迎合 App。

## 一般入口與觀察的界線

所有場景變更都透過實際 UI。`page.evaluate` 僅用於唯讀 `dump`／`panel-fill-read`／`references`／`engineering-read`、等待狀態，以及把 SVG 的實際座標轉成滑鼠座標。它不呼叫建立或匯入場景的內部函式，不改 `fe`／`oc`，不攔截或替換 API 回覆，也不使用 `force` 點擊或修改 CSS。

頭端 Chromium 無法操作作業系統的 File System Access picker，因此腳本只移除 `showSaveFilePicker` 這項瀏覽器能力，讓 App 走原有「另存新檔 → 下載」後備路徑。檔案由真 download event 收取，再核對 ZIP 內的 `world.scene`，重開使用普通檔案選擇器。這不代表已驗證 OS 原生另存對話框。

骨架未生成後，仍打開完整來源範圍的料單，嘗試裁切入口並記下空需求拒絕。沒有為了打開裁切表而加入假角材，也沒有暗設採購參數。實際沒有抵達的設定或排料步驟寫「未驗證」，不拿預期錯誤碼充當實際回覆。

## 驗收範圍

這次是雲端瀏覽器的指定 viewport 實測，390 px 不等於實體手機與觸控驗收。R03／R04 既有有限 L4 範圍及本次不能升級的部分，見 [REQUIREMENTS.md](../../../evidence/f1-living-room-20261209/REQUIREMENTS.md)。不由本次紀錄寫 L5。
