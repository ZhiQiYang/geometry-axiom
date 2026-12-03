# V1 三面下角材：真瀏覽器重跑與證據範圍

`geometry-web/canvas_sections/P5091.js` 是可登錄的 UI 回歸。每個寬度在同一專案先建立三個 3740 × 3301 mm 的面，再經由正式 UI 選配方、來源、材料、門檻及 RC 條件，完成 preview → confirm。第三面另外走 cancel → retry，最後走 undo → redo。兩個 viewport 是 1400 × 900 及 390 × 844。

原生 API 只建立初始面、材料及參數 fixture；主流程以真 Chromium 的滑鼠和鍵盤輸入操作。World dump、配方、history identity 及 fetch 記錄是觀測，不取代產品回應。每個面須產生完整 53 根角材及 8 條 guide，三面總計 159 / 24；不得縮小 fixture 或放寬判定。

## 正式 dispatcher

使用已啟動的隔離 `geometry-web/serve.py` 服務，指定真 Chromium，再執行：

```sh
GEOMETRY_TEST_URL=http://127.0.0.1:8895/ \
GEOMETRY_FEEDBACK_DIR=/tmp/geometry-v1-official/feedback \
GEOMETRY_CHROME=/absolute/path/to/chromium \
GEOMETRY_CHROME_FLAGS=--no-sandbox \
GEOMETRY_CDP_PORT=9335 \
GEOMETRY_CANVAS_MODULE_ONLY=1 \
GEOMETRY_CANVAS_MODULE=P5091 \
node geometry-web/cdp_test.js
```

`--no-sandbox` 是此次隔離執行環境的 Chromium 啟動參數；一般使用者環境依自己的 Chromium 設定。服務和 dispatcher 必須位於相同網路 namespace。服務需使用欲驗證版本的原生 bridge 與產品來源，且執行期間產品來源不能變更，以免 runtime freshness 拒絕。

module-only 的成功收據應列出 P5091 的 57 個斷言、0 failure、0 browser exception。它仍是 `mode: partial`、`acceptance: false`，不比較 golden。候選 fragment 的 `assertions: 0` 是官方 `stage-module` 的未驗收佔位，`cost` 保持 `null`。必須用正式 CI measurement artifact 經 `canvas_registry.js import-cost` 匯入，不能用這次本機 elapsed 時間手填。完整及兩片 browser acceptance 仍須由正常 gate 驗證。

## 保存截圖、原流及真檔案

`v1_browser_flow.cjs` 呼叫同一份 P5091 module，透過 Playwright/CDP adapter 保存每面確認後的 PNG、每項 check、World dump、runtime identity、錯誤與 `.gcanvas`。此 driver 使用既有的下載儲存分支；它在頁面初始化時停用 `showSaveFilePicker`，讓產品 UI 下載真實檔案，沒有偽造保存結果。

需預先安裝 Playwright 並提供 Chromium executable。所有路徑均應為絕對路徑，輸出資料夾需專用：

```sh
V1_ROOT=/absolute/path/to/repo \
V1_SERVER_ROOT=/absolute/path/to/product-source \
V1_BRIDGE=/absolute/path/to/bridge \
V1_URL=http://127.0.0.1:8892/ \
V1_OUT=/tmp/geometry-v1-live \
V1_CHROMIUM=/absolute/path/to/chromium \
V1_PLAYWRIGHT_MODULE=/absolute/path/to/node_modules/playwright \
node tests/diagnostics/v1_browser_flow.cjs
```

`V1_ROOT` 提供測試 module；`V1_SERVER_ROOT` 提供產品服務與前端。因此可固定同一份 T，先以基底來源和 bridge 跑紅，再以 P 跑綠。若不指定 `V1_SERVER_ROOT`，driver 只連接明確指定的 `V1_URL`；既有服務應由呼叫端隔離及管理。`V1_PYTHON` 可指定 Python executable，預設為 `python3`；`GEOMETRY_CHROME` 可代替 `V1_CHROMIUM`。若 Playwright 可由 Node 標準模組解析取得，可省略 `V1_PLAYWRIGHT_MODULE`。

2026-11-29（台北時間；原始收據使用 UTC 2026-11-28）的實測橋接器以同一個 `ulimit -s 16384` 環境執行，基底及 P 相同。這是該次環境記錄，不代表其他 stack limit 已驗證。

## 冷開、往返及舊版拒絕

`v1_browser_cold_open.cjs` 使用前一步真正下載的 `three-faces.gcanvas` 和 `state.json`，啟動新的產品服務及全新的 Chromium process/context，再透過正式「檔案 → 開啟專案」與檔案選擇操作載入。初始服務本來有示例幾何，因此檢查的是新 context 尚無本案配方、World 不等於本案，不假設它是空白場景。

```sh
V1_NEW_ROOT=/absolute/path/to/new-product-source \
V1_NEW_BRIDGE=/absolute/path/to/new-bridge \
V1_OLD_ROOT=/absolute/path/to/baseline-product-source \
V1_OLD_BRIDGE=/absolute/path/to/baseline-bridge \
V1_FILE=/tmp/geometry-v1-live/three-faces.gcanvas \
V1_STATE=/tmp/geometry-v1-live/state.json \
V1_OUT=/tmp/geometry-v1-cold \
V1_CHROMIUM=/absolute/path/to/chromium \
V1_PLAYWRIGHT_MODULE=/absolute/path/to/node_modules/playwright \
node tests/diagnostics/v1_browser_cold_open.cjs
```

新服務預設 port 8893、舊服務 8894，可用 `V1_NEW_PORT` / `V1_OLD_PORT` 改為兩個未占用的不同 port。新版本以 390 × 844 驗證 World 與配方完全相同、24 guides / 159 timbers、不重新搜尋，再由正式 UI 保存並比較 `world.scene` 及 `manifest.json` 的逐位元組相等。

舊版本以 1400 × 900 開啟該檔案前，先保留一個非空的面 80 專案。它必須顯示包含 guide capacity 的明確拒絕，並保持 World、project identity / revision / dirty、配方、provenance、history 長度及 entry identity / frame 全部不變。driver 保存拒絕前後 JSON 與截圖。

這些是 Linux headless Chromium 的真 UI 證據。390 px viewport 不等於實體手機驗證；沒有宣稱 Windows、完整 canvas suite、正式 CI 成本或 golden acceptance 已完成。
