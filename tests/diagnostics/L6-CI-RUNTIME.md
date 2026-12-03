# L6 第一片：CI 啟動重試、前置回饋與等價提速

固定基底：`43d7e01f98515d894cbd3a539391efcb0cc51e7c`。
本片的來源是 issue #536 L6；共同規則沿用 #454 與 #535。
這是可套用的第一片，不能解讀為整包 L6、正式 CI 或產品 App 功能已驗收。

## 交付範圍與尚欠項目

| L6 項目 | 本片處理 | 驗收界線 |
|---|---|---|
| 最近 100 run 的資料與統計 | `ci_history.py` 取所有 attempts/jobs/第一失敗 step；完整 snapshot、477 個失敗 log、summary 另附 | collect CLI 的實際網路取數未驗；本輪以同 GET API 的 GitHub 連接器取數，離線重算已驗 |
| Chrome 尚未進段的偶發 | 最多兩次啟動；共用原 120 輪；保留各次 raw；段落、斷言、endpoint 或 WS 開始後封死重試 | Node 子行程負控制已驗；真 Chromium／runner 未驗 |
| canvas 單片重跑 | 提供下述設計；現行 `CANVAS_WRONG_RUN_ATTEMPT` 完整保留 | 跨 attempt 採集／驗證器未實作，現狀仍必須同 attempt |
| 混合前五的提速 | producer 排除 vendor 子樹的重複走訪；另附閱讀器等價快路徑 | 前五只交一個獨立提速；閱讀器為混排第六，不能充數為第二個 |
| 前置單一摘要 | 五個受監督 worker 共用 45 秒；一份 JSON／Step Summary；確認待量測／過期時停止矩陣 | 從推送起一分鐘未驗，也未由這個預算保證；原正式 gates 保留 |
| T/P 與權限 | 本檔、測試、原始輸出、具名撤回、原件 hash 與機械套用紀錄 | 不自動採入、推送、開 PR、合併；沒有新增 repo 寫權限 |

依 #454 第 12 條，後續片等第一片套用結果再出。優先補上真 Chromium、原 native／Node 完整測試與前置 runner 實測，再選定混合前五的第二個獨立修正。

## 100 run：口徑與結果

快照為 UTC 2026-11-29 11:10:19 至 2026-12-01 17:26:33 的 100 個 run ID，
臺灣時間 11 月 29 日 19:10:19 至 12 月 2 日 01:26:33。
共 102 attempts、1,858 jobs；最新 run 結論為成功 28、失敗 38、取消 34。
Jobs 是成功 1,143、失敗 477、取消 237、略過 1。

統計使用 `completed_at-started_at`，不含排隊；P90 為 nearest rank。
成功 job、全部已結束 job、只取 latest attempt 三種分母分開保存；不讓立即紅或取消縮短成功 job 的耗時。
各 job 的完整表在交付的 `history-report.md`／`summary.json`。

| 成功 job | 中位秒 | P90 秒 | 最大秒 |
|---|---:|---:|---:|
| canvas 1/2 | 1260 | 1336 | 1425 |
| canvas 2/2 | 1699 | 1877 | 2048 |
| native 2/6 | 915 | 1101 | 1167 |
| native 6/6 | 860 | 1129 | 1275 |
| native complete coverage | 192 | 247 | 279 |
| registry contract（整個 job） | 108 | 129 | 166 |
| repo evidence freshness | 154 | 208 | 292 |

477 筆 failed job：331 證據／登錄前置、101 上游失敗的 coverage 連鎖紅、38 產品／正式契約檢查失敗、4 native registry 自測逾時、3 尚未進段的 no CDP。
這是 job 失敗分類，不是 38 個已診斷的獨立產品缺陷。第一失敗 step 按 API step.number 與該步時間窗核對，後續 upload 無檔不當根因。

只有 run `46577724066` 有三個 attempts：先 no CDP，重跑後 native 自測 60 秒逾時，再整輪重跑成功。
額外 attempts 共 2，其中 1 次接在環境失敗後、1 次接在逾時後；重跑動機是依序列推論，API 沒有動機欄位。
不把另兩個 no CDP 或新的 push 計為已證實的重跑。
registry 的 108 秒是整 job；原 60 秒仍逐支自測子行程計算，沒有修改。

## 混合前五與方案

取同一次綠 run `46682329368` attempt 1，361 個 native suite 列及 110 個 canvas 計時鍵。
PR head 是 `21226c7960c48b6897ccb15be453888f58aff422`；實際 execution 是
`ebbece994011b1525b82b772774c9d517f343e78`；tree 是
`f384b16abbab880fe6c7b87e73a3b7beffa40e16`。
此表是單次排序，不是每個 suite 的 100 次中位數。

| 排名 | suite／段 | 秒 | 不減驗證的提案與本片處理 |
|---|---|---:|---|
| 1 | `py:test_geo261_timber_capacity_host` | 511.5 | 分解建置與逐筆 bridge 往返；只考慮同 flags／完整內容鍵／獨立可寫副本的建置共用。不可拿一次快照代替 512 次交易歷史。本片未交此 P。 |
| 2 | `P88` | 268.886 | 在同一狀態觀測點合併純 DOM 讀取；focus、失焦、暫態與逐筆負控制不得合併。需真 Chromium 證明；未實作。 |
| 3 | `P128` | 198.911 | 以既有正式量測與 solver 調整完整相依單位的分片；保留段落順序、每條斷言與互斥覆蓋。未重填成本、未改預算；未實作。 |
| 4 | `py:test_model_update` | 197.9 | 已實作 producer 走訪剪枝；只略過原集合排除的 vendor 子樹，全部入選來源仍每次重讀／重算。 |
| 5 | `node:tests-js` | 194.4 | 其模型更新呼叫可受同一 producer 修正影響；其餘 runtime／binary／replay 共用須先證明內容鍵與隔離。本片沒有第二個獨立修正，不能把共同效益算兩片。 |

額外 reader 修正在 `axiom_matrix.py`：無目標條號時不做無用函式歸屬解析；不在 block comment 中且沒有註解／字串起始字元的普通行原樣返回。
完整 include 閉包仍每次讀取。沒有跨呼叫 cache，不靠 size／mtime 判新鮮。
獨立原演算法、170 檔／225 條號、隨機文字、同 size／mtime 變內容、include 增刪／越界／缺檔、回傳值污染均在 T 內。

本輪本地原 53 項 reader：基底 340.079 秒，候選 312.314 秒，各一次、共享環境，只能說觀測少 27.765 秒。
三次真來源追溯中位 1.547158 → 0.609820 秒；lexer 呼叫 37,677 → 29,659，輸出全等。
producer 的 128 vendor 合成樹：Python 3.12 scandir 520 → 4（vendor 514 → 0），中位 4.916 → 0.311 ms；Python 3.13 另已驗。
合成微量測不是 runner wall 收據，不能據此承諾 model update／Node suite 節省比例。

原 reader 53 個 test IDs／208 個直接 assertion 呼叫不變；正式 rebuild/check 後正典
7,628,926 bytes 及 SHA-256 `35c90672a6d8559e47ce18f9313e54d9cf9e94c70fbd1f7e294d89a9a93f4aef` 不變。
原 model 26 個 IDs／110 個 AST `assert*` 呼叫點不變（原件與前後 inventory 同附）。

## Chrome 重試邊界與 raw

`l6_chrome_startup.cjs` 只持有自身 launch 的 child。正常第一啟動沿用原路徑；在未有 endpoint／段落／斷言／WS 時，若 early exit 或已用到第 60 輪，請求停止第一個 child。
清理與第二次啟動仍扣同一份 120 輪；SIGTERM／SIGKILL 只送 owned child，等 `close` 後才重啟並重新核 port。
不重置原 250 ms wait、兩處 3,000 ms fetch timeout，亦不增加既有 job／suite 時限。
endpoint、段落、斷言或 WS 任一出現後封鎖永久成立，即使後來消失也不能再重試。

每次 stdout／stderr chunk 記 attempt、pid、UTC、monotonicNs、rawBase64 與 text；close 記 code／signal。
原 supervisor 收集到同一份 raw 日誌，沒有丟棄第一次失敗。
`main()` 496,800 bytes、recordLog、fatal 與 ownership 函式逐 bytes 不變。
12 項 T 包含實際 Node child raw pipes／close 次序與首段真失敗；故意首段失敗時，不能再啟動第二次拿綠燈覆蓋。
它們證明控制器邊界，不冒充真 Chromium 操作。

原 source-review／exclusion JSON 由 `architecture_contract.source_review_files` 與 `fragment_manifest_files` 產生：

```sh
python3 -B tests/diagnostics/l6_browser_source_review.py --write
python3 -B tests/diagnostics/l6_browser_source_review.py
```

這只是正式工具產生的來源宣告，不是架構執行證據；仍需原 architecture 三命令與 evidence 採入。
實際完整 plan 的 223 個來源鍵全部對齊。helper 保持同 size／mtime 改 bytes 時，plan hash 改變，還原回原 hash。

## 單片重跑設計：本片保留同 attempt

若後續允許跨 attempt，應以一個獨立可信的 verifier 從 GitHub API 指定 run／attempt／job／artifact 身分抓原件，不能直接以 `download-artifact` 廣泛集合挑綠片。
每片必須成功且有完整 raw、正式 supervisor 收據與完整來源；API 身分及 digest 也要核對。
兩片 execution tree、完整 sourceHashes、plan、golden、runtime／命令與版本都一致；索引剛好兩片、互不重疊、聯集完整。
同片新的產品紅必須阻擋，不准悄悄回頭選舊綠；缺片、重複、額外片、任何來源漂移或未觀測 provenance 都拒絕。
不同 attempt 僅在這些條件全通過後成為可接受的新組合。

目前 verifier 用 `CANVAS_WRONG_RUN_ATTEMPT` 明確拒絕不同 attempt；artifact 選取、可信最新失敗語意與上述負控制尚未實作／在 runner 驗證。
因此本片不修改該檢查，也不宣稱已支援單片跨 attempt 重跑。先用同 job、段落前的啟動重試減少所見 no CDP 整輪重跑。

## 前置訊息與原拒絕對照

宣告掃描、native、canvas、mutation、architecture 五個 child 同時受同一 deadline 監督。
每個 child 的 argv、exit、elapsed、timeout、stdout、stderr 都保存。
宣告直接讀 bytes；同 size／mtime 更改也能反映。native 用原 allow_pending reader 及 timing_profile；canvas 用原 registry；mutation 用原 plan 的 `strict_exit`／完整 IDs，不能把 plan 命令 exit 0 當成證據全綠；architecture 用原 check_store。
I/O／權限／Git 例外（包括 reader 包裝的 cause）及無法證實的 canvas 錯誤是 unknown，繼續原正式 gates。

| 現在會拒絕的情形 | 本片拒絕位置／保留原守門 | 對應 T |
|---|---|---|
| native pending census／缺成本 | `probe(native)`、`declared_pending`、`summarize` → readiness exit 1，原 registry 仍在 | 01、02、04 |
| 新 canvas driver/module 無正式 cost | `declared_pending` 與原 `R.load(allowCandidates)`；原 import-cost／formal load 不變 | 01、14 |
| mutation stale／unrun／blocked／invalid | `mutation_result` 檢查 `integrity_ok`、`strict_exit`、rerun/blocking IDs；原 strict_records 不變 | 04、10 |
| architecture 完整輸入無對應原件 | `probe(architecture)` 的原 `check_store` STALE；原 freshness job 仍無條件執行 | 04、09 |
| 壞 JSON、重複 key、symlink、缺 probe、偽造結果形狀 | 不認定 ready；`valid_row`／`summarize_workers`／`summarize`；原 gates 判定 | 03、07、11 |
| probe timeout／I/O／Git失敗 | unknown，不製造 acceptance；共用 deadline 包含宣告掃描 | 05、06、12、13、14 |
| readiness/evidence 失敗或被跳過卻由 always join 假綠 | 兩個 complete 的第一步逐一要求 success；native 另要求 native success；原 registry／browser scope guards 保留 | 09、15；既有 canvas workflow 斷言 |
| Chrome 已進任何產品段的失敗 | 永久 seal；原 main/fatal/ownership 不變 | `L6_CHROME_FIRST_SECTION_FAILURE_CANNOT_RETRY_GREEN` 等 |
| 第二次啟動重置額度或未等舊 raw pipes 關閉 | 共用 polls、owned close；具名撤回各自紅 | Chrome 四組撤回 |
| 不同 attempt／tree／plan／重複或不完整 canvas 覆蓋 | 原 canvas_evidence／canvas_shards verifier 不變 | 原相關測試仍須正式完整跑綠 |
| producer 或 reader 內容變了卻沿用結果 | 無跨呼叫 cache，讀全內容／closure；同 size/mtime 變動對抗 | producer 03、04；reader 內容變動 T |

readiness 成功仍不是驗收通過：輸出固定 `acceptance:false`、`original_gates_required:true`。
確認前置不足時，不啟動 native 六片、registry 與 browser 矩陣；evidence-store 與兩個必須拒絕的 complete checks 仍可能顯紅。
所以「單一訊息」指一份彙整回饋，不是把必要失敗 check 偷改成 skipped/success。

45 秒只限制 probe 工作，不含 checkout、直譯器啟動、報告寫檔與新自測。
同 sparse checkout 的歷史 registry 成功 job：checkout 中位31、P90 37、最大50秒；因此不能承諾 31+45 在一分鐘內。
若 probe 實際18至20秒，約49至51秒後可出摘要，這只是估計，還未加 queue／startup，也不是 runner 實測。
新增自測約數秒，原 evidence-store 292秒最大值距300秒僅8秒，故新自測放新 readiness，不加在原 freshness job。

## 權限與攻擊面

觸發仍為原 pull_request／push main，沒有新的 workflow_dispatch、issue_comment 或自動 publisher。
執行的是該次 checkout 的 CI 測試碼；這與原 integration 執行候選測試的信任邊界相同。
workflow 檔頭、concurrency、原 evidence-store 整個 job 逐 bytes 不變；現有 `contents:read`、`actions:write` 權限未增加。
checkout 繼續 `persist-credentials:false`。新增腳本不取模型 API 金鑰、不用遠端指令、不 push、不改 refs、不採入證據。
輸出只進 runner temp、Step Summary 與 Actions artifact。既有 actions:write 的 artifact／Actions 影響面仍存在，不能宣稱整條 workflow 已變成無寫能力。
一般 PR 是否來自 fork 仍依原 GitHub 事件權限處理，本片沒有新增具 repo 寫權的 fork 路徑。

本片沒有自動寫入 repo 的 workflow，因此不包含需要使用者新增核可的 publisher 權限設計。
若之後串接 L2 自動採入，該 publisher 仍獨立遵守 owner-only、same repo、protected path、不得推 main／force push 與使用者核可，不能用本片代為放行。

## 跨包、來源／必修／關閉三表

| 來源 | 採入內容 | 沒有冒認的部分 |
|---|---|---|
| 固定 main 與 #504 no CDP 案例 | 新啟動 guard、既有 supervisor 原 raw | 沒搬入任何在途 PR 提交；未推定 D-Bus stderr 就是根因 |
| #508 的 registry 封存讀取修正 | 原 main 已有的程式保留 | 不重交舊 #386 預取方案、不放寬60秒、不聲稱這是本片節省 |
| #536 L6 歷史取數 | collector、snapshot、分母、失敗分類與 top5 原件 | 不把歷史 job 時間當新 P 的量測收據 |
| 本片 producer／reader／preflight | 真實基底上的 T/P 與具名撤回 | 不改公理、產品規則、正式成本／count／golden |

| 本輪必修 | 修正位置 | 證明／界線 |
|---|---|---|
| 初期前置判讀不可把 exit 0 當證據新鮮 | `mutation_result` 及15項 readiness T | strict_exit 撤回具名紅 |
| 宣告掃描也必須有界，例外不得假判資料無效 | declarations worker／exception cause 分類 | shared-deadline、wrapped-IO、canvas-prefix 撤回 |
| 新依賴鏈不能使 skipped 矩陣讓 complete 假綠 | workflow 兩組 success checks | 實際 Bash 正反結果與撤回 |
| 既有 canvas test 鎖死單一 needs 字串 | T 僅把一條 `assert.match` 強化成精確三依賴＋具名訊息 | 該檔228 assertion calls／原test IDs不變；base workflow 紅，候選綠 |
| 文件不能把額外 reader 算成第二個混合前五修正 | 本檔與交付索引 | 第二個前五獨立 P 尚欠 |
| 實跑中斷不得拼成全綠 | 保留 model／Node 三輪 raw | 見下列未驗，不冒稱 full CI |

| 關閉清單 | 理由 |
|---|---|
| 空集合 | 本片是新 CI 基建交付，沒有整合在途產品 PR，不授權關閉任一張 |

L4 已交 T/P；本輪解碼核對 L4 P 的9路徑與本片無交集，完整組合實跑未驗。
L2 的 integration workflow 設計若一起套用，須保留雙方新依賴與原 guards，不可整檔覆蓋。
L1 Schema 已有定稿，但本片 `.github/` 受保護路徑與基建入口不在現有 profiles：本片由雲端 Claude 套用，機器索引明示 L1 intake 不相容，不擴張其白名單。

## 重要未驗與實跑限制

新 T 共57項，各自先紅後綠；具名撤回與原始輸出另附。
原 reader 53與原 evidence-workflow 6已完整綠。model 26完整跑為25 pass／1 fail，故障投影夾具的 `cc1` 被訊號終止；單獨原案例重跑仍同樣失敗，終止者及 OOM 根因未確認，不能稱26全綠。
相關7個Node檔共89項：第一輪88/89唯一依賴字串真紅已由上述T修正；後續並行輪在canvas檔級中止，序列輪在boundary檔級中止。
沒有把不同輪通過的案例拼成一次89綠，完整同輪驗證仍待套用端。

真 Chromium、Windows、正式runner、修改後的端到端淨節省、推送起一分鐘、原全部 native／canvas／integration、mutation／architecture fresh evidence均未驗。
本片不新增正式 native suite或canvas段，五份新診斷由readiness顯式執行；沒有手填宣告count/cost。
未修改 `tests/*.py`，但不能僅憑檔案位置保證整庫所有證據仍新鮮；架構來源宣告已變，必須用原流程重產架構證據，突變仍由原完整檢查決定。
