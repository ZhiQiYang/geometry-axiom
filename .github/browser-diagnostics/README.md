# 瀏覽器診斷的 CI 接線

`Geometry integration` 的 `browser (diagnostics)` 使用既有 browser 矩陣的專用服務、
版本探測、字型及 Chrome。它不借用使用者的服務，沒有新增 token、secret 或 workflow 權限。
`GEOMETRY_TEST_URL=http://127.0.0.1:18839/` 與服務的 `--port 18839` 必須一起維持；
`GEOMETRY_FEEDBACK_DIR` 由 job 同時傳給服務和測試。

本片在 `claude/pr549-summary4-1796529398` 的
`972a9675deef2a8eda12f9626878e45646cfd606` 上接入兩個已存在的原測試：

- `tests/diagnostics/r13_summary_long_name_browser.cjs`
- `tests/diagnostics/r13_library_card_layout_browser.cjs`

兩支都會執行，任一退出失敗或檔案缺失都使 job 失敗；沒有依檔案是否存在而略過。
每支 stdout/stderr 原樣存入 `browser-diagnostics` artifact，末尾另記由 shell 取得的
實際 child／capture 結束碼，並保留服務 log；這些是原始執行輸出，不是正式成本收據。
既有 browser complete coverage 仍要求整個 browser 矩陣成功。

兩支 R13 測試各自啟動瀏覽器，各情境建立新 context，並先核對模型清單為空。
範例的 `base_scene` 由 `/model/space-examples` 提供；模型與核對附件加入當頁的
`ReferenceWorkspace`，不載入或改寫服務的活躍 World。因此本片採用順序執行共用
同一專用服務；這項依據是靜態呼叫鏈核對，真瀏覽器連跑仍須維護方驗證。
後續 R07 會換掉專案，C2 將它排在兩支 R13 之後。

Playwright 僅安裝於此目錄，版本及依賴由 `package-lock.json` 固定。
鎖檔由 npm 產生，不能手改 integrity；CI 用 `npm ci --ignore-scripts`，
沿用 `GEOMETRY_CHROME` 指定的既有 Chrome，不另下載瀏覽器。
產品根目錄的 `package.json` 不變。

## R07 的後續接線前提

`r07_close_prompt_browser.cjs` 的真實路徑是
`tests/integration/r07_close_prompt_browser.cjs`，目前位於
`claude/r07-followup8-1796534027` 的
`76dcb05af21687ad5739ae2b1d91cc4c366272f1`，不在本片基底。
必須先由維護方正常合流該測試及相依產品，再套本次另交的 C2 接線增量。
不能只搬測試、借另一分支服務，或把缺檔當成成功。

## 驗證範圍

`python3 -B .github/scripts/test_browser_diagnostics.py` 會用測試替身實際執行
workflow 的派發 shell，驗路徑、逐項執行、失敗傳遞、原始輸出保存、隔離服務設定及權限。
這是 CI 接線測試，不能當成 R07/R13 的真 Chromium 通過證據。
本次真 Chromium、GitHub Actions 執行及新增 job 在 15 分鐘內跑完的結果均未查證；
維護方須在產品合流後跑正式 CI。既有 job 與測試時限沒有改動。
