# B570-04／05 局部真瀏覽器修復證據

來源：PR #570 head `57570e0b52fa7f892b39d2b3697800aad972db3d`；新審查留言 `7520663277`。父代理已核對後續 head `7fda2994249f07f3ee92dead62e2bc3c07379b3a` 未更動這兩個待修檔案。本目錄只記自己的實際執行，不代替後續 PR head 的自然 CI。

## 範圍與修補

`b04-b05.patch` 只有兩個測試檔案。產品檔、工作流程、公理層、P4313／P4314 及所有歷史斷言計數均未修改。

### B04：P42-9 的底圖控制項範圍

核對 `公理層.md` D51（982–990 行）、D51a（992–1000 行）、I63b/c（1939–1960 行）：人工補資料是專案層紀錄，可以直接手填，與某張目前底圖的移除不是同一操作。這個結論未指定編輯器必須放在哪個分頁或以何種版型呈現。

原測試及 GEO-190 的重點是移除底圖及其調整欄位。實際 `app.js` 的 `feUnderlayRemove` 只移除目前圖頁；`reconstruction-workspace.js` 的 `#rdPanel` 明確呈現本專案的人工輸入，與目前面或圖頁沒有持續關聯。原掃描把整個分頁內的 20 個補資料控制項誤算成底圖調整欄位。

修正仍掃整個底圖分頁，只排除 `#rdPanel` 的獨立人工補資料，保留原六個通用入口與保存入口例外。另明列十個底圖調整控制項在整個分頁都必須消失，並要求補資料入口仍在。這些條件全部放在原 P42-9 的同一個 `check`，P42 原有 12 個斷言的登錄不變。

底圖控制項清單：`ulCalibStart`、`ulCalibDist`、`ulCalibUnit`、`ulCalibApply`、`ulOpacity`、`ulLock`、`ulX`、`ulY`、`ulRot`、`ulRemove`。

### B05：P4921 自己建立完整的視圖前提

原 P4313 及 P4314 都在結束後留下 camera `zoom=1.9333333333333333`、`panX=208.46666666666664`、`panY=593.5333333333333`。原 P4921 重設場景但沿用這個 camera；在 390 寬時，boundary 1 的 card-enter 中心為 `x=544.8666687011719`，原 `elementFromPoint` 命中檢查正確拒絕。

修補只在 P4921 fixture 建立前呼叫既有 `ocHome()`。已讀回它的完整語意：設定 panX／panY 為 0、zoom 為 1，再呼叫 `ocApply()`；它不計算舊場景的 fit，也不改 World。呼叫位於 close dialogs、resetSceneFocus、setView3(false)、closePanels 之後，native reset 與新 fixture 的 renderObjects 之前。P4921 全部原斷言及 trusted hit 測試保持原樣。

改後相同的窄畫面按鈕中心是 `(282,330)`，命中為 true。

## 已完成的讀回

| 執行標籤 | 結果 | 證明範圍 |
|---|---|---|
| b04-baseline-target9 | exit 1；P42-9 0/1，othersLeft=20 | 原問題可重現 |
| b04-fixed-target9-serial | exit 0；P42-9 1/0 | 修正後原失敗點轉綠 |
| b04-negative-unknown-serial | exit 1；只 P42-9 紅，othersLeft=1 | 未知控制項在分頁內仍被擋 |
| b04-negative-underlay-in-record | exit 1；只 P42-9 紅，underlayLeft=1 | 把 ulX 藏進 rdPanel 仍被擋 |
| b04-negative-missing-record | exit 1；只 P42-9 紅，recordsKept=false | 誤刪人工補資料入口仍被擋 |
| b05-baseline-4313-valid | exit 1；P4313 40 過、P4921 20 過後 FATAL | 390 寬不可點到 card-enter |
| b05-baseline-4314 | exit 1；P4314 44 過、P4921 20 過後 FATAL | 第二個前置重現同一 camera 與座標 |
| b05-fixed-4313-serial | exit 0；P4313 40、P4921 40，合計 80/0 | 保留兩段全部原斷言、390 與 1400 寬 |
| b05-fixed-4314 | exit 0；P4314 44、P4921 40，合計 84/0 | 第二個前置的全部原斷言仍過 |
| b05-fixed-standalone | exit 0；P4921 40/0 | 原單段入口通過，不用外部連跑組合器 |
| b05-withdrawn-4313 | exit 1；P4313 40 過、P4921 20 過後同座標 FATAL | 只撤回 P4921 的註解與 ocHome 兩行，再次重現原失敗 |
| b04-withdrawn-target9 | exit 1；P42-9 0/1，othersLeft=20 | 只撤回 P42-9 的範圍修補，再次重現原失敗 |

順序是原紅 → 修正綠 → 撤回紅；最後由 `finally` 恢復修正檔案，並重核來源位元組。恢復後沒有再跑一輪瀏覽器，因此不聲稱最後恢復狀態又實跑綠燈。最後正式綠燈仍待分支自然 CI。

`run-final-batch.py` 的整體 exit 是 0，代表四輪均符合各自預期（兩輪綠、兩輪指定原紅），不是把撤回輪的 child exit 1 當成產品通過。兩檔最後已恢復下列固定內容：

| 檔案 | 原 Git blob | 修正 Git blob | 修正檔案 SHA-256 |
|---|---|---|---|
| geometry-web/cdp_test.js | eff429b090a679c35011daa5fa13e5f7983f1020 | bda5ac1ba4a3775c6666fbb2a5efdbf920b9016e | dd6d8c7dfce7f52cb9e3da4a695a77dfe63a18b63d0a6a32305a07c3b203f70e |
| geometry-web/canvas_sections/P4921.js | 935ddd1d6d2dc31caa621a8f14af439784754ad7 | 25ad0b75586ffbc1c38bfb08a4aa294ae03104f4 | 82209da808ddd05a803946447801e18738056fdab51ddb79a3f4d402baa18ba3 |

所有已完成的目標紅綠與三個負測都是實際 Chromium；目標結果的 `unexpectedBrowserExceptions` 均為 0。它們仍是 `partial`／`acceptance:false`，不能作為原分片、完整 App 驗收或正式成本收據。

## 執行方式與限制

`run-sequence.py` 在同一個執行命名空間啟動獨立 `start_local.py` 服務及 Node CDP；每輪結束只停止自己的服務。Node 為 v24.22.3，Chrome 是既有 Chromium headless shell 156.0.8078.129。Chrome flags 沿用 `--no-sandbox`，沒有放寬產品斷言或調整等待上限。

`sequence-preload.cjs` 是外部診斷組合器：用同一份原 harness helpers 依序執行原 P4313／P4314 export 與 P4921 export，保留原 section 標頭、所有斷言及 CDP_RESULT。額外印出的 camera 與位置只供觀察。

`p42-preload.cjs` 從實際 cdp_test.js 逐字擷取原 P42-9、原建圖 fixture 及其所需 helper，印出被執行片段的 SHA-256；它以部分模式借用原 harness helpers，實際只計 P42-9 一條。負測只在移除後加入指定的錯誤 DOM 或移除 rdPanel，不更動斷言。未聲稱這是完整 P42 或 canvas 1/2。

其他嘗試也保留原始檔：

- `b05-baseline-4313`：服務與瀏覽器位於不同執行命名空間，導向 ERR_CONNECTION_REFUSED；不是產品紅。
- `b04-baseline`：曾嘗試抽離整段 P42，停在 P42-5 前的 viewport 等待，未到 P42-9；原因未確認，不列入本次紅綠結論。
- `b04-fixed-target9`：並行啟動撞到既有 build.lock，沒有執行目標斷言。
- `b05-fixed-4313` 與 `b04-negative-unknown`：曾在共用執行資源忙碌時並行；出現 target crashed／GPU exit 9 後由本代理停止，未完成，不列成功或有效撤回證據。資源壓力的具體因果未確認。
- batch 在暫停旗標成立後停止下一輪，未啟動下一個服務或 Chrome。

## 成本與後續 CI

P42 是原 unit 1 的 legacy section，登錄仍為 12，不新增或改寫歷史 golden/count。P4921 登錄仍是 40，但模組閉包已改變，必須重新量測。

- 舊 P4921 module closure：`ee12b674762932be5d1a208b604c6ca1dad22bf60e284bdd57d618913a3b13fc`
- 新 P4921 module closure：`4a5762f1e96c96d94fbbe1ad8279a882a215d2635088656ad6f7b47a4669656f`
- 閉包只有 P4921.js 與未變的 `geometry-core/framing-template/oracle/oracle-golden.json`。

修改後的局部診斷已將本地 P4921 登錄標為 candidate、cost=null，沒有冒用舊成本；原 40 斷言值未改。該宣告另存 `p4921-cost-candidate.patch`，與兩個測試檔案的修補分開。原 registry 的 allowCandidates 載入成功且 acceptance=false；其他既有成本通過原核對。

正式後續為：採入新的 P4921 section cost，再由 PR 最新 head 自然執行 canvas 1/2、2/2 及 complete coverage。architecture freshness 依合流後的全部來源重新驗證。本目錄沒有觸發、取消、重跑或宣稱自然 CI 成功；也沒有更新任何 ref、合併或關閉 PR。

層級：這是待接入既有 PR 的技術測試修補。發佈後屬 L2；未進 main，不增加產品 L4 或使用者驗收 L5。
