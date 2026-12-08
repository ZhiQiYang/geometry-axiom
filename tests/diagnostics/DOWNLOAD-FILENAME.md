# #550 A：無頭下載檔名的分層診斷

基底：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。
本包沒有更動產品、三支原瀏覽器測試、斷言、時限、golden 或收據。
目前交付的是診斷入口；共同根因與修復成效 **未查證**，不能記為已修復。

## 已親自讀取的來源

| 路徑（基底行號） | 目前行為 | 可以排除／尚不能排除什麼 |
|---|---|---|
| `geometry-web/profile_space_test.js:207–219` | 設 `Browser.setDownloadBehavior` 為 `allow`，在專屬目錄輪詢 `.gcanvas` | 可能受實體檔名改變影響；單靠逾時訊息不能證明產品沒有完成下載 |
| `geometry-web/cdp_room_candidate_io.js:138–164` | P358 同樣設定專屬目錄與 `allow`，要求一個新的 `.gcanvas`、沒有 `.crdownload` 且檔案非空 | 沒有讀取 CDP 建議檔名或下載 GUID；不知檔名在哪一層遺失 |
| `tests/room_multi_candidate_browser.js:186–196` | 先等 Playwright `download`，用 `saveAs` 落盤，再驗 `suggestedFilename().endsWith('.gcanvas')` 及大小 | 它已經區分實體路徑與建議檔名；不能把三者共同失敗一概歸因於目錄輪詢 |
| `geometry-web/reference-workspace.js:1822–1824,1848–1849,1866` | 建議名加 `.gcanvas`；fallback 建立 detached `<a>`，設定 `a.download=name` 後點擊 | 靜態上有設定屬性；特定 Chromium 是否保留，仍需下載事件證據 |

不能把名為 `download` 的任意檔案改名後，讓三支原測試視為成功。尤其
`room_multi_candidate_browser.js` 已要求瀏覽器建議檔名帶副檔名；改成只驗
`saveAs` 的目的路徑會放寬既有斷言。

## 已查證的歷史 CI

以下是本次親自讀取 GitHub 原始 job log 的結果，**不是本次重新執行**。

| 基底的 Geometry integration run | 原始輸出 | 結論 |
|---|---|---|
| [46739198102／space job 142971654714](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46739198102/job/142971654714) | `PASS R12_SAVE_FORMAT`、`PASS R12_SAVE_NATIVE_SOURCE`、`PASS R12_SAVE_MODEL_PACKAGES`；`SPACE_RESULT` 的 profile-space 為 60／0，整組 302／0、completed=true | 這一輪 CI 沒有重現 profile 的下載失敗 |
| [同 run／canvas 2/2 job 142971654723](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46739198102/job/142971654723) | P358 的 `BASELINE_FILE`、`IMMEDIATE_SAVE_FILE` 及其餘 14 項都是 passed=true | 這一輪 CI 沒有重現 P358 的下載失敗 |
| `tests/room_multi_candidate_browser.js` | `tests/run_all.py:469,510,534` 把它列為必要獨立瀏覽器入口，且明列 aggregate 未驗；上述兩份 log 不能代替它 | 這支的 CI 下載結果 **未查證** |

整個 run 的 conclusion 是 cancelled；原始 jobs 顯示被取消的是後續 native
complete coverage，不能據整體 conclusion 宣稱 browser 失敗。其他分支、較新
環境、使用者提到的失敗原件與其瀏覽器版本，**未查證**。

## 最小探針

```sh
GEOMETRY_CHROME=/完整路徑/chrome node tests/diagnostics/download_filename_probe.cjs
```

探針只啟動自有 loopback HTTP 夾具、自有 Chrome process 與全新暫存 profile，
不連既有產品服務、不重置場景。它原樣擷取目前 checkout 的 `download()`，
由 CDP 真指標事件點擊按鈕，做四個獨立比較：產品 detached 函式／附加到 DOM
的對照，各配英文與中文 `.gcanvas` 名稱。下載內容是現行 vendor 產生的真 ZIP。

每案保留 requestedName、`Browser.downloadWillBegin.suggestedFilename`、
同 GUID 的完成事件、實體檔名、bytes 與 SHA-256。`Browser.getVersion`、
啟動 stderr 與完整事件也會保存。結果目錄由 stdout 的 `A550_PROBE_OUT`
列出；任何啟動失敗或未達四案都不會宣稱通過。

這不是三支原測試的替代品，也不替 Playwright 做驗收。比較組只用來定位：

| 取得的證據 | 後續處置 |
|---|---|
| 建議檔名正確，同 GUID 完成，但實體檔名變成 `download` | 才能研究測具如何用完成事件定位正確檔案；保留 `.gcanvas` 建議檔名與完整 bytes 斷言 |
| 建議檔名本身是 `download`，產品 detached 失敗而 attached 對照成功 | 記錄瀏覽器版本及事件，交產品維護方裁定；本任務不改產品 |
| 產品函式與對照均丟失建議名 | 比較失敗環境和已通過 CI 的瀏覽器／政策；不透過關閉安全政策、改名或放寬斷言繞過 |
| 四案通過，原完整流程仍失敗 | 保留原流程的事件與 Save 當下狀態，繼續查完整 App 路徑；不能據最小探針宣稱產品已修復 |

## 本次可執行範圍與需要維護方

本次 `node --check` 通過。環境的 `/usr/bin/chromium` 是 wrapper，目標
`/usr/lib/chromium/chromium` 不存在；嘗試啟動退出 127。真 Chromium 的四個
下載案例 **未查證**。這是環境受阻，不是先紅後綠的行為證據。

需要維護方在原失敗環境及能成功下載的 CI 環境各跑一次探針，再以專屬
`GEOMETRY_TEST_URL`、`GEOMETRY_FEEDBACK_DIR` 重跑：

1. `GEOMETRY_SPACE_PROFILE_ONLY=1 node geometry-web/space_model_test.js`。
2. `GEOMETRY_ROOM_CANDIDATE_ONLY=1 node geometry-web/cdp_test.js`（包含 P358 的原候選群組入口）。
3. `node tests/room_multi_candidate_browser.js`。

同時回傳實際 executable、`Browser.getVersion`、Chrome flags、下載事件、
下載目錄列舉及原始 stdout/stderr。確認是測具缺陷後，再以不放寬原契約的
T → P → 撤回交付修復；若是產品缺陷，只回報，本包不代改。
