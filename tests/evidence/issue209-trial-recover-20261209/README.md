# #209 第一片：試擺查詢失敗後在同工作區恢復

基準：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。分支：`codex/209-trial-recover-20261209`。
舊交付：[清查 7254953523](https://github.com/ZhiQiYang/geometry-axiom/issues/209#issuecomment-7254953523)、[T／P 7255010382](https://github.com/ZhiQiYang/geometry-axiom/issues/209#issuecomment-7255010382)。
本片只處理 `grid-trial-query` 失敗後的操作恢復。**原 P78 自然逾時根因仍未確認，#209 其他時間型症狀沒有因此閉合。**

## 實作前的條文邊界

以下是固定 main 的 `公理層.md` 先 CRLF→LF 後的行號；沒有修改公理。

| 逾時後的狀態或動作 | 條文依據 | 本片採取的界線 |
|---|---|---|
| 試擺失敗不留下正式建立了一半的物件 | I8 K/H，1281、1285–1293 | 正式 World、已保存定義、配號狀態保持原樣。 |
| 試擺與重試均不是確認提交 | I8a K/H，1297、1308–1318；R56，2766–2768、2782 | 試擺查詢本身只更新派生顯示，不自動確認 World，也不新增其自身 history；重連仍沿既有回執核對與草稿掃描，真來源缺失依 D57／I68／R54 補標。 |
| 未取得 exact 結果時不能顯示為完成的當前試擺 | D9，259、266–270；I37，1638、1644–1646；R32，2445、2454–2455 | 顯示查詢錯誤，不保留舊角材鬼影，不用 sample 或殘缺結果補上。 |
| 查詢失敗不把合法來源變成非法 | I37，1644–1645；R32，2455 | 傳輸錯誤與來源／容量拒絕分開；只有傳輸失敗有重新連線入口。 |
| 取消、換工作區、改輸入後不得回填舊結果 | I8，1281；I8a，1297、1313–1317、1326–1327 | 保留 serial、context、dialog 與啟用狀態檢查；取消沿既有 close 流程保留原始草稿。 |
| 恢復期間來源改變，必須沿既有來源核對流程處理 | I8a，1313–1316；D57，1093–1110；R54，2735–2750；I68，2011–2022 | 不自動重新取得基底、改綁、清除曾缺失旗標或重建草稿；沿既有來源／草稿守門拒絕。 |

預期畫面：查詢錯誤、沒有當前完整角材投影，輸入及既有草稿仍在。使用者可明示重新連線並重試當前輸入，也可取消並返回。重試成功只恢復當前試擺顯示；再次失敗仍顯示錯誤。取消或上下文改變後，舊工作不得恢復試擺。

「同一工作區可重試」是本次使用者任務的明示要求；I8／I8a 提供其候選與取消界線。按鈕位置、文字與 HTTP 期限不是條文唯一指定的介面。唯讀重查在內部重新計算暫存候選是允許的，不能將它說成另一筆正式交易。

### 未由條文推出，沒有加入的行為

- 自動重試、背景輪詢、退避策略或自動恢復所有工作區。
- 延長 15 秒 API、20 秒 P78 或原 180 ms debounce。
- 將 HTTP abort 當成已取消 server／bridge 計算。
- 自動縮小矩形、增加格距、改 sample，或沿用舊結果冒充 exact。
- 重送未知結果的 mutation；其回執仍由原 `recoverConnection` 處理。
- 自動換來源／重新取基底、清除草稿缺失標記，或新增持久化 transport 狀態。

## 實作差異與重基

- `grid-trial.js`：只在 transport 失敗顯示條件式重試；沿原 `recoverConnection` 恢復後，使同一 query key 失效並重新排程一次。原先只恢復連線不會清除失敗 key，因此無法重新查詢。重複按、未啟用、已 dispose 或世代改變不重送；沒有自動重試。
- `grid-system-workspace.js`：接回既有 recovery；所有試擺送出前沿原 `validateDraftPins`、`stillSame` 核對，兩次 await 後檢查是否仍擁有當前試擺。驗證拒絕是來源錯誤，不繼續顯示傳輸重試按鈕。沒有 pin 的未改既有來源也經 `stillSame` 本體核對。
- `app.js`：連線失敗時，保留 document shortcut 阻擋，只放行目前 grid modal 的原生 Tab／Escape、既有返回鍵及重試鍵的 Enter／Space。既有 busy、確認與草稿 close 守門仍負責是否能離開；inline 捨棄確認開啟時不額外放行外層取消。

原 T、P 都可在指定 main 直接套用；重基後增加上列「取消鍵被擋住」與「來源已變仍可重試舊資料」的具名紅綠。原 T 診斷腳本保留原文，另外新增真 App 與 query 接線判官。舊 P 不是本片的全部變更。

| 歷史輸入 | SHA-256 |
|---|---|
| `T.diff` | `fe0b09ddec4105fd3b5a5d92d1cdadeec81d1153cc1c3928b3b6ab8eb993f9ce` |
| `P.diff` | `cc06c0ce40dfcac67e916e32b852768509041571caba135dcd1cd8ec0ee20b57` |

## 真 App 故障注入如何做

使用自有 ephemeral loopback server、真 `start_local.py` 編出的 core／bridge／model-base、全新 Chromium context。實際瀏覽器為 Chrome for Testing **158.0.8127.107**。第一筆 `grid-trial-query` 確實送入 native 並取得 `exact:true, mode:exact` 回覆；Playwright 只將該 HTTP 回覆暫扣 **18 秒**，讓 App 原有 **15 秒 `AbortSignal.timeout`** 真正產生 `TimeoutError`。沒有替換產品函數、native 結果、deadline 或輸入。

這是人為傳輸逾時：native 已正常回覆，不是原歷史 P78 的計算／佇列延遲重現。每輪原件含 tool snapshot、source hashes 前後、runtime PID/root/fresh、browser 版本與 SHA、瀏覽器與主機時間線、值快照及截圖。測試時 Git HEAD 仍是指定 main 加未提交的 T/P；**真正受測身分以當輪 sourceHashes 為準**，提交後逐 blob 比對相同 bytes，不冒稱當時已跑最終 commit。

正常重試以 1400×1000 的真 Enter 與 390×844 的真點擊操作。比較同一 dialog、trial DOM、context 與 history frame；同一 query 恰好重新送一次；`dump`、native revision、project（含 dirty/local revision）、undo/redo、raw draft 完整相等。成功顯示真 exact 的 5 個角材投影，遲到的第一回覆不覆寫它。

來源過期測試先明示以 native fixture 建立 600×400 正式來源，再從真 UI 開來源、改名稱以留下 raw draft/baseRef。逾時後用隔離 HTTP 的合法 preview／confirm 將外部正式來源改為 700×400；重試須拒絕、零 ghost、沒有第二筆 trial query且保留原稿。World/native revision 比較的是 **afterExternal**，沒有把外部合法變更誤算成重試寫入。此案例不代表已逐一驗過 lost／orphan 或所有來源種類；缺失標記仍交既有 observer 處理，不保證真刪除來源時本地 metadata 一律零變更。

## 原始結果

[raw.tar.gz](raw.tar.gz) 保存下表全部原件；[raw-manifest.json](raw-manifest.json) 列出逐檔 SHA-256、位元組數與省略項目。[sources.json](sources.json) 核對指定 main 與最終交付的來源身分。原始 stdout/stderr、工具失敗與崩潰均保留，沒有改成通過。

| 輪次（raw 內目錄／前綴） | 1400 px | 390 px | 判定 |
|---|---|---|---|
| `full-app-baseline`（指定 main） | `P78_RETRY_REACHABLE` 紅 | 同左 | 真逾時後停在原工作區錯誤，沒有可用重試入口；exit 1 |
| `full-app-green` | PASS，12 項 | PASS，11 項 | 同工作區重試、相同 query／輸入／值快照、exact 與晚回覆守門；exit 0 |
| `full-app-cancel-baseline` | `P78_ERROR_ESCAPE_CLOSE` 紅 | 同左 | Tab 焦點不移動，Escape 無法關閉；exit 1 |
| `full-app-cancel-green` | PASS，7 項 | PASS，7 項 | Tab／Escape、保留完整快照、不重查；exit 0 |
| `full-app-stale-baseline`（舊 P） | `P78_STALE_SOURCE_REFUSED` 紅 | 未跑此輪 | 舊 600 query 被再送，ready／5 ghost，沒有拒絕已更新來源；exit 1 |
| `full-app-stale-green` | PASS，12 項 | **Target crashed；未完成** | 原輪 exit 2，崩潰根因未確認 |
| `full-app-stale-green-390-rerun` | 未重跑 | PASS，11 項 | 同 script／產品 bytes，新服務與 browser 復測；exit 0；不覆蓋前輪 |
| `full-app-withdraw-requery` | `P78_CURRENT_REQUERY_SCHEDULED` 紅 | 同左 | 只撤回成功 recovery 後的 invalidate：連線 ready、試擺仍 error、僅一筆 query；exit 1 |
| `p78-original-green` | 原模組包含 | 原模組包含 | 原 P78 **23／0**，0 exception；無注入，完整單模組通過 |
| `cdp-grid-green`（起跑目標名稱） | **P70 Target crashed** | 未到 | 原網格組 harness 尚未到 P78；工具中止 exit 130，無自然 harness exit／CDP_RESULT，不是綠燈 |

其餘局部回歸：原 T component 在 main 為 `P78_RETRY_REACHABLE` 紅，舊 P、最終版與撤回恢復後均雙寬綠；撤回 invalidate 時為 `P78_CURRENT_REQUERY_SCHEDULED` 紅。query guard 只執行真 mount options closure，pin/source/API 函數是明示替身：舊 P 1 pass／5 fail，最終版 **6／0**，兩次使用同一判官。既有 connection-recovery／trial-geometry Node 測試 **17／0**；既有 native trial contract **5／0**；三個 JS 解析成功，registry 檢查 `[]`。既有測試、golden、registry 與期限均未更動；三個新腳本是獨立診斷入口，沒有假稱已納入正式 CI census。

撤回後逐位元組恢復 `grid-trial.js`，SHA-256 為 `d7d7c9d71a09b04183daaad6f2d550638d345544ed47ef779293c2d486b85014`，並重跑 component 雙寬綠。`withdraw-isolated.diff` 是精確撤回點；`withdraw-requery.diff` 保留當時相對 main 的完整 mutant diff，兩者用途不同。

另保留三個初期工具／治具失敗：`component-red` 使用不可用的 `/usr/bin/chromium` wrapper；`full-app-red` 的窄版首次未打開 drawer；`full-app-stale-old-p` 的外部治具未先 preview／confirm，被 I8a 正確拒絕。這些均不算產品反例。後續指定 working browser、補合法 UI 入口／fixture 後，才取得上述具名產品紅。

## 重現入口

依賴：Python Playwright 與可執行的 headless Chromium，以及 repo 的既有 native 編譯工具。以下在此分支執行；輸出目錄必須是尚未存在的自有 TEMP 目錄。

```sh
python geometry-web/start_local.py --build-only --binary-dir /tmp/g209-native
python tests/diagnostics/p78_retry_full_app.py   --out /tmp/g209-retry --browser /path/to/chromium --native-dir /tmp/g209-native
python tests/diagnostics/p78_retry_full_app.py   --out /tmp/g209-cancel --browser /path/to/chromium --native-dir /tmp/g209-native --action cancel
python tests/diagnostics/p78_retry_full_app.py   --out /tmp/g209-stale --browser /path/to/chromium --native-dir /tmp/g209-native --action stale
python tests/diagnostics/p78_retry_regression.py --browser /path/to/chromium
node tests/diagnostics/p78_retry_query_guard.cjs --json /tmp/g209-guard.json
```

要復現 main 紅燈，另建獨立 checkout 到 `16f64b652`，只將本片 `p78_retry_full_app.py` 複製到該 checkout 的相同路徑，再建置／執行；不要在有使用者工作內容的 checkout 還原產品檔。`--width 1400`／`--width 390` 可縮小至單一視窗。完整命令、argv 與測試範圍存於各輪 identity／commands／recorder JSON。

## 可審狀態與剩餘界線

狀態限 **L2：實作 PR 待審**；未合併、不升 L3／L4／L5，不關閉 #209。正式 CI、完整 canvas／golden、整組網格 CDP 仍未核過；正式架構／Mutation evidence 是否接受以該 PR 實際 check 為準，這包本地診斷沒有冒充 GitHub Actions runId／attempt 或正式帳本。其最新狀態在 PR／#209 交付留言記錄。

三個 JS 都在 architecture 完整輸入閉包；修改內容需要與新輸入相符的正式 bundle，沒有理由修改其 H layer manifest 登錄。`architecture-evidence.yml` 只有 `workflow_dispatch`；現有 connector 無新派工方法，`gh` 唯讀能力檢查因未登入而 exit 4，不能宣稱 GitHub 已拒絕 Actions 權限。維護方可於本分支派工：

```sh
gh workflow run architecture-evidence.yml --repo ZhiQiYang/geometry-axiom --ref codex/209-trial-recover-20261209
```

完成後下載 `architecture-repo-evidence`，將完整輸入鍵目錄原樣加入 `.github/evidence/architecture/`，再跑 `python -B .github/scripts/evidence_architecture.py check --root .`。不得用本地假 runId／attempt 代替，亦不覆寫固定歷史 seed。Native mutation 沒有僅因三個 JS 改動就宣稱失效，須以原 freshness gate 實測為準。上述是執行能力／證據缺項，不是新的產品政策拍板。

原 P78 自然逾時與本輪兩次 Chromium 頁面崩潰的根因均**未確認**。原單模組通過不證明歷史自然逾時已解決；人為回覆逾時不證明 server 計算已取消。實體手機、Windows、跨專案切換、所有來源刪除／重建案例及原 #209 其他時間型症狀未由本片驗收。query 前置 await 的取消競態有局部 closure 判官；已送出的舊 API 對全域 connection 的所有競態沒有在本片擴大處理。
