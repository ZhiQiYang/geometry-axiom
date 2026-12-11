# Browser test fixes：T → P 原件與驗收邊界

本批集中在 `codex/browser-test-fixes-20261209`／[draft PR #580](https://github.com/ZhiQiYang/geometry-axiom/pull/580)。基底為 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。產品變更只有 `geometry-web/app.js` 的面檢查器聚焦一行；其餘為瀏覽器啟動環境、測具、接線及原始證據。沒有修改公理、待決設計或 golden。

## 先查現況

下載探針 `33853fd610bc7f35fc184979fe45997769851c3c` 與 R07 診斷分支 `6841bf18587eb6f311aa3b54467e8a8d14a3de0f` 已提供原探針／紅測試，未完成本批修復。#577 的 `7a66e4b732dd95d132eeda782ae3b3c260c6c9ed` 仍是測試與接線。[#550 相關查證](https://github.com/ZhiQiYang/geometry-axiom/issues/550#issuecomment-7513380998)亦列出四個未解項目；起始時沒有已完成而可跳過的修復。main 的舊 Geometry run 46739198102 是 complete coverage 被取消，當次 browser jobs 已綠，不能把它誤稱為 main browser 紅燈，也不能用它代替獨立的 multiroom 34 項。

## 固定 T 與已取得的原件

T head：`c0e92f55fe1a616d5aae8a25ccaddfc10ac544b3`。四個回歸先提交，仍保留原產品／原測具行為，再由真 Actions 執行。瀏覽器為 Chrome 158.0.8127.88。

| 問題 | T 原始結果 | 修正及嚴格驗收 |
|---|---|---|
| 非 UTF-8 locale 的中文下載檔名 | [job 147413995862](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48047982711/job/147413995862)：四個實際啟動點在 C 環境下，8 個 ASCII 過、8 個中文紅；CDP suggestedFilename 與實體檔名都是 download，內容 bytes／hash 正確 | 四個 child launcher 明給 LANG／LC_ALL=C.UTF-8，正式 browser job 同步。原探針不變；[初次 P job 147417838318](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049091503/job/147417838318)在父環境 C 下 16/16 過 |
| multiroom undo 後永久等 stale | [UTF-8 job 147413995952](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48047982711/job/147413995952)：24 項過後原 wait 逾時。C 的 [job 147413995702](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48047982711/job/147413995702)則先被第 12 項下載擋住 | 驗兩步 undo／兩步 redo，各步完整比對 World、房間附件、持久草稿及 runtime owner／reviewed。仍要求完整 34/34，C 與 UTF-8 各跑一份 |
| 下一步放置聚焦隱藏副本 | [job 147413995699](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48047982711/job/147413995699)：1400／390 各一個 focus 紅，其餘 8 項過；flowErrors／pageErrors 均 0 | 在 faceInspectorContent 內查找 placeOX；原 PLACE_NEXT_FOCUSES_VISIBLE_FACE_ORIGIN 不變。兩寬各 5 項，總 10/10，頁面與流程錯誤都須 0 |
| auxiliary 晚出現教學卡攔住 preview | [job 147413996162](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48047982711/job/147413996162)：Promise gate 決定性晚掛載控制報 LATE_PARAMETER_LESSON_INTERCEPTS_PARAM_PREVIEW，4 tests 為 3 過／1 紅 | 兩個參數入口等教學卡 visible，按原方式收合，再等 collapsed visible。helper 要 4/4；完整雙寬四流程連跑 10 次，每次 72/72、0 BLOCKED、0 pageErrors、72 snapshots，任一次失敗整個 job 紅 |

T auxiliary 在 helper 紅後停止，沒有執行十回合，不能冒稱有十次修前產品測試。它證明同一 helper 的晚掛載順序缺陷；P 的十次必須來自完整真瀏覽器流程。

## multiroom 根因與後續原紅

依唯讀 [公理層.md](../../../公理層.md) 的 I65（正規化後 1977–1984）、R51（2710–2715）與 R52（2722）：

- C 的暫停是獨立中繼資料 history 步驟。第一次 undo 應回到 B 已接受的狀態，第二次才原子移除 B。T 原件確認第一次 undo 的 World、source-rooms、整份 room-candidates 與 B 接受後完全相等，沒有另一個 save history。
- 復原會退役舊 runtime owner 並重建候選；已保存草稿按領域指紋判新鮮度，不必變成 stale。恢復的列也不能恢復 reviewed。原 stale=true 等待把這兩層混在一起；沒有證據指向 Chromium 差異或應增加 timeout。
- 初次 P `2ded37b4f670383989621d108f892d9cd59dd5a6` 的 [C job 147417838471](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049091503/job/147417838471)已通過下載與兩步 undo／redo，但在先前到不了的第 29 項失敗，完整結果是 **28 過／1 紅**，不是 34 項通過。
- 第 29 項改透明度後，產品顯示未採用晚到候選的拒絕訊息；舊測試又要求既有候選 stale=true。R51 明確排除透明度，這個要求同樣不適用。修後須直接驗證真 Worker 已交付並終止、revision／undo 改變、晚到結果遭拒，以及候選資料與原生房間未被替換；不能只刪去 stale 斷言。

`raw/T-room-utf8-result.json` 與 `raw/P-initial-room-c-result.json` 是 artifact 內完整原 result.json，保留 World／附件／草稿／history trace。初次 P 紅燈也保留，不能用後來結果覆寫它。最終結論以 PR 當前 head 的完整 34 項 C／UTF-8 job 為準。

## app.js 改動後的證據

| 證據 | 本次處理 |
|---|---|
| Architecture source closure | 原 generator／adapter／import／check 已在 [job 147417837756](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049091503/job/147417837756)重跑成功；完整 10 原件採入 .github/evidence/architecture，逐檔 SHA-256／Git blob 相符。原 sourceHead 保留 2ded37b4，不改成採入 commit |
| 三個 geometry-web 啟動器 exclusion pins | 只同步 cdp_test.js、space_model_test.js、cdp_room_candidate_io.js 三檔實際 LF hash，沒有 refresh-all |
| 正式 canvas、space／R12 baseline、R14 browser receipt | 由當前 head 的自然 Geometry CI 重產，完整 browser coverage 亦須成功 |
| R06／R11 browser mutation 與 R12 六個 withdrawals | 舊 snapshot 含 app.js，僅保留為歷史，不能宣稱在本 head 新跑。已讀原 runner／checker 沒有要求這個 focus 修正一併重跑整套的跨 head freshness 守門 |
| R14 App mutations、native mutation 與歷史成本 | R14 App 的精確三檔閉包不含 app.js；native source／oracle 亦未變，仍交原 freshness 守門驗證。固定歷史成本不重寫、不假造新測量 |

新 architecture inputKey 為 `6be37d9c288a8b9bf969db34fa3116805a856c961c5459833a03dde3c1176d1d`；receipt SHA-256 為 `fcc3a7514a76a56b7a414017817051d62ae46c2d2bb22633bb696051a51833b5`。原件含 10 檔、556,644 bytes，來源 run 48049091503 attempt 1。臨時產證／傳輸 job 在採入後移除；該 workflow 與 root tests/room_multi_candidate_browser.js 不在架構輸入閉包內，正式 Geometry 的原守門仍必須選中並驗證新 bundle。

## 最終 head 的驗收與保存方式

永久 workflow `.github/workflows/browser-test-fixes.yml` 不放寬檔名、數量、內容或頁面錯誤斷言，不加接受第二次成功的重試。每個 job 的原始逐例報告、日誌、下載檔、截圖用 always-upload artifact 保留 30 天；十次 auxiliary 逐次輸出到 run-1 至 run-10，任何一次失敗仍使整體失敗。

此目錄封存取得的 T 與初次 P 原件，`manifest.json` 記錄 head／run／job／Git blob。最終自然 CI 的 head、run、job 與 artifact 連結在 [PR #580 正文](https://github.com/ZhiQiYang/geometry-axiom/pull/580)逐項列出，不為補最後日誌而再製造一次文件 commit／CI。queued、取消或單獨架構綠燈都不能當作全套綠燈。

本機可用的 VM／helper／語法檢查不冒充真 App 驗收；本機 Chromium 執行檔缺失，真瀏覽器結論採原 Actions。PR 為 L2 draft；沒有合併、關閉其他 PR、修改公理或替待決設計作決定。

## 初次 auxiliary 十連跑與目錄選取控制

[8e025fc4 的原 job 147428842658](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48052298826/job/147428842658) 實際跑完十回：教學卡 helper 4/4，但每一回都是 70 過、0 fail、1 BLOCKED、0 pageErrors、70 snapshots。十個 BLOCKED 都在 390x844 documents 的案例資料夾 `fileChooser.setFiles` 等待 30 秒。這輪不算通過；原失敗日誌保存為 `raw/P-initial-auxiliary-147428842658.log`，原 artifact 16169325964 的 ZIP SHA-256 為 `14cea2b3e848d36061a875fcd427b29fc115fcb64dc19feb6fe674cc8302db7d`。

失敗截圖顯示資料夾選取後 Documents dialog 關閉。官方 [Playwright v1.62.1 directory 上傳程式](https://github.com/microsoft/playwright/blob/v1.62.1/packages/playwright-core/src/server/dom.ts#L748-L758) 等待的是該 input 的一次 input 事件。官方 [Chromium 158.0.8127.88 FileSelectHelper](https://github.com/chromium/chromium/blob/158.0.8127.88/chrome/browser/file_select_helper.cc#L80-L108) 有桌面頂層視窗 400x300 的門檻，[目錄列舉也套用同一門檻](https://github.com/chromium/chromium/blob/158.0.8127.88/chrome/browser/file_select_helper.cc#L892-L917)。因此加入真瀏覽器對照探針，區分視窗門檻與共用實體資料夾的假說，不把猜測當已測結果。

後續 P 只調整測具的 native browser window：在真正目錄 chooser 之前，必要時把桌面外窗設為至少 1400x900；Playwright requested viewport 保持原值。前後真 innerWidth／innerHeight 必須等於要求的1400x900或390x844，visual viewport 的 width／height／scale／offset 也必須逐值相同，否則直接 BLOCKED。同一自撰資料夾、真 filechooser、原產品 input/change/cancel、原30秒等待及全部72條斷言都保留；沒有修改 Documents 產品事件，也沒有關閉 Chromium 的視窗門檻功能。

新增 `probe_case_directory_events.cjs` 在同一版本瀏覽器中比較共用／獨立資料夾、1400／390順序，以及桌面外窗1400但內容390的兩個正控制。CI 要求這兩個正控制實際送出2檔的 input/change、dialog維持開啟、無cancel或相關warning，且 CSS／visual viewport仍是390x844，才進入原正式十回驗收。探針的5秒只屬獨立事件觀察窗口，沒有改原App測試的30秒或其他timeout。

auxiliary 在matrix排第一，讓較長的十回驗收及早開始；各job仍相同，原34、10、10x72守門完全保留。本節記錄原紅與修法；本批最終通過結論及逐回合原件，以PR當前head的實際CI為準。
