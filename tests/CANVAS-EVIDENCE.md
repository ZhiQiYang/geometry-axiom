# Canvas 分片與原 golden 收據

`GEOMETRY_CDP_SHARD=1/3|2/3|3/3` 選擇真正執行的 canvas 片（C3S，2026-12-15 起三片）：

| 片 | 內容 | 開始狀態 |
|---|---|---|
| `1/3` | legacy 區塊 1（`Setup`…`P88`），只含封存的原內容 | 全新服務與 profile |
| `2/3` | legacy 區塊 2（`P72`…`P359`）＋錨定在區塊內的 driver 段；`P359` 最後 | 全新服務與 profile，先套用 P88 後切點的 localStorage 再整頁重載 |
| `3/3` | 全部獨立模組（`geometry-web/canvas_sections/*.js`），依登錄表的決定性順序 | 全新服務與 profile，**不套用任何交接** |

分片計畫與 golden 由 `geometry-web/cdp_sections.d/<段>.json` 確定性組成；
`canvas_registry.js` 是唯一讀取入口。原兩個單檔遷移到 `canvas-registry/legacy.*`，
其原 bytes／SHA-256 留作不可變歷史釘，不再是每張 PR 要改的登錄表。
數值入口只有 `1/3`、`2/3`、`3/3`，不提供另一套 `legacy`／`extensions`／`modules` 別名；舊的 `1/2`、`2/2` 一律拒絕。
沒有此變數時，原 full 與各 `*_ONLY` partial 入口保留原路由與原順序：完整模式仍是
區塊 1 → 區塊 2 的 legacy 尾段 → 全部獨立模組 → `P359`。
shard 不接受 partial flags、engineering modifiers 或更新 golden；不能先跑整條再隱藏斷言。

登錄表同時給出兩個計畫，來源相同、互相核對：

- `plan`（`canvas_registry.js plan`、`canvas_shards.loadPlan()`）：完整模式的序列，兩個 stateful unit，
  模組排在區塊 2 的 `P359` 之前。歷史投影 oracle 與完整模式的順序比對都看它，雜湊 `planSha256` 不因三片改變。
- `shardPlan`（`canvas_registry.js shard-plan`、`canvas_shards.loadShardPlan()`）：CI 實際執行的三片。
  第 3 片帶 `independent: true`；`boundaries` 仍只有 P88→P72 一個切點。分片收據綁的是它的雜湊。

保留 #369 的 P88 後切點、第一片結束時核對的 localStorage、第二片開始時的還原與核對；
每片的實跑段落順序須等於計畫，P83 producer 到 P86 consumer 的同片依賴不變。
第 3 片沒有切點：第 2 片交出交接、第 3 片接收交接都會被判紅。
`tests/helpers/canvas_shards.js` 在三片計畫上綁定當前 golden、harness、原分片驗證器及
require 來源閉包；每片是一個 journal unit。legacy 片的 journal 不接受模組段，模組片不接受 legacy 段。
新獨立段由 `canvas_sections/<段>.js` 與同名片段登錄，無須改 `cdp_test.js` 的名單，也不必選片。
片段與模組目錄雙向核對，少片段、孤兒模組、重複、未知欄位、父層 symlink、非 LF JSON 均拒絕。
零 assertion 段也必須實際到訪。既有段的計數、相對順序、hand-off storage 以及歷史原件 byte pin 不變。

原 `cdp_floor` 的每段精確比較、原 assertion 與 wait timeout 不變。
每片比對其擁有的原 golden 投影，聚合再要求三片的完整 key 聯集無重複、缺漏或額外段。
原獨立 assembly/grid 等 browser jobs 不充當 canvas 分片。

## 原件與核驗

CI 的 `canvas-shard-*` 保存父程序取得的實際 exit、runtime fresh probe、source/plan/golden
雜湊、run/attempt、PR head、實際 checkout SHA/tree、完整 stdout/stderr，以及受控 verdict journal。
一個 console.log 內的多個受控 verdict 逐一記錄；journal 與 shard raw 同步寫出，
不以任意 console 文字的勾號計數。沒有 unit end、截斷或第二個 CDP_RESULT 均拒絕。
來源閉包包含全部片段、動態模組及其 require 相依；舊檔名仍作收據中的虛擬 aggregate hash key，
hash 的輸入是工具產生的確定性 aggregate bytes，實體片段與封存原件另逐檔釘 hash。

`browser (canvas) complete coverage` 只接受同一 run/attempt 的**恰好三份**成功原件，重新核對 source、raw、
實際 scope、完整 unit/section journal、順序、切點交接與原 golden；通過後才產生
`canvas-complete-coverage` 內的 `summary.json`。原 `run.json`／`cdp.log` 由新的
`manifest.json`／分離的 `stdout.log`、`stderr.log` 取代；不把舊格式原件當作新來源驗收。
下載目錄必須恰含 `canvas-shard-1`、`canvas-shard-2`、`canvas-shard-3`；只有兩份、多出第四份、同一片重複、
片號與目錄不符、`1/2`／`2/2` 之類的舊 scope、缺 manifest、多出目錄或檔案都拒絕。
PR 合成 merge 的 execution SHA 與 PR head 分開記錄，不把任一個改寫成另一個。

跨環境重驗時，先簽出真正的 execution commit，保持乾淨來源；下載該 run 的三片：

```sh
gh run download <run-id> --repo ZhiQiYang/geometry-axiom --pattern 'canvas-shard-*' --dir <artifacts>
GITHUB_RUN_ID=<run-id> GITHUB_RUN_ATTEMPT=<attempt> PR_HEAD_SHA=<pr-head-sha> \
  python -B .github/scripts/canvas_evidence.py verify --artifacts <artifacts> --out <new-output>
```

此命令只核驗已保存的原輸出，不啟動瀏覽器或重跑原測試。官方 artifact ZIP 的 API digest
仍是外部來源根；自行重寫整份輸出再重算本地 hash 不等於官方原件。

## 純工具控制

```sh
node --test tests/test_canvas_shards.js
python -B tests/test_canvas_evidence.py
```

控制涵蓋缺片（含只收到兩份）、多片、重片、錯 head/tree/run/attempt、raw/golden 改動、zero key 遺失、計數漂移、
假 scope/summary（含舊的 `i/2`）、未擁有的實際執行、false verdict、不完整 journal、缺 producer、
數值片單一入口、原計畫順序及切點交接，以及三片專屬的：第 3 片漏任一模組、模組同時出現在兩片、
獨立片冒出交接、legacy 片跑模組段、計畫把獨立片排在 stateful 片之前。原斷言、golden 各段數值、等待條件與
每片 35 分鐘 job 上限均不因分片數改變而放寬。
這些純工具測試不替代真正三片及同來源原 full 的瀏覽器驗收。

本機單跑一片（服務要先在獨立埠啟動，來源樹須乾淨）：

```sh
GEOMETRY_TEST_URL=http://127.0.0.1:<埠>/ GEOMETRY_FEEDBACK_DIR=<暫存目錄> GITHUB_RUN_ID=<任意數字> GITHUB_RUN_ATTEMPT=1 \
  python -B .github/scripts/canvas_evidence.py run --shard 3/3 --out <新目錄>/canvas-shard-3
```

本機秒數只供參考，不是 CI 收據。

## R386／C3S：新增獨立段固定在第 3 片

遷移不把既有段當成可任意交換的測試：它們帶有場景、producer／consumer、教學偏好等相依，
原兩個完整區塊是不可拆的 execution units。遷移時沒有逐段 elapsed 原件，成本寫 `null`，
不以 assertion 數、平均數或猜值補齊。原每片 35 分鐘上限、各既有 wait 和 assertions 都不變。

新增模組一律在第 3 片（片段的 `unit` 仍寫 `2`，表示完整模式序列中它排在區塊 2 的 `P359` 之前；
`unit: "auto"` 已停用）。模組需要自備場景；`runSlotIsolation` 在每個模組外保存並還原 localStorage、
sessionStorage，還原後再次逐值核對。第 3 片從全新服務與 profile 開始，與 `GEOMETRY_CANVAS_MODULE_ONLY`
單段量測的起始條件相同；它不經過 P88 後的切點，也不會碰到會清空 origin 的 `P359`。
兩個 legacy 片因此只含自己的原內容：新增模組不再吃掉第 2 片的時間預算，
原 hand-off、P83→P86 相依與最後的 P359 都不動。

`order.after`／`order.before` 只引用其他獨立模組，形成明確的先後約束；未知節點或循環拒絕。
有相依的模組成為同一個不可拆群組。沒有額外約束時，依 ID 的固定字元順序執行，不依檔案列舉順序。
不同 PR 新增不同 ID 的檔案，不用同時修改順序陣列、總數、projection 名單或整檔 byte pin。
若修改的是同一段既有 assertions／來源，仍須處理其實質契約衝突；本次不准用遷移改小既有計數。

### 模組的起始狀態：隔離還原什麼、不還原什麼

`runSlotIsolation` 只保存並還原 localStorage、sessionStorage。第 3 片的 32 個模組共用同一個頁面文件，
下列頁面記憶體狀態會原樣留給下一個模組：

- 復原堆疊（`ReferenceWorkspace.history`）。它是有上限的視窗（`history.limit`，目前 32）；滿了以後每記一筆就丟掉最舊的一筆，長度不變。
  經 UI 開新專案不會清空它（那一步本身可復原）。
- 頁面已讀進記憶體的分頁恢復鍵。前面的模組若清過 origin 儲存並開了新文件（`P4549`），活著的頁面用新鍵，
  隔離還原後的 sessionStorage（`geometry-canvas-recovery-tab-v1`）卻是舊鍵；重新載入後頁面改讀舊鍵，找不到剛才存的恢復資料。
- 捲動位置、開著的對話框、恢復是否已上膛（上一個模組若以「不相符」收場，恢復不會再寫入）。

單段量測（`GEOMETRY_CANVAS_MODULE_ONLY`）從全新頁面開始，看不到這些；整片才看得到。所以模組不可假設：

| 不可假設 | 寫法 | 範例 |
|---|---|---|
| 復原堆疊是空的或還沒滿 | 「一次動作恰好一筆歷史」用條目身分算淨推入數，不用堆疊長度；同時要擋「視窗沒滿卻有條目從前端消失」，否則「記一筆、多丟一筆」會被當成正常 | `P5353.js` 的 `state()`（沒滿就掉條目時以 `H3_HISTORY_DROPPED_BELOW_LIMIT` 中止）；`cdp_helpers.js` 的 `isSingleHistoryStep` 是另一種較嚴的寫法 |
| 頁面的恢復鍵等於 sessionStorage 裡的鍵，且恢復已上膛 | 測「重新載入後還原」之前，先自己重新載入一次，再經「檔案 → 新專案」建立起始狀態 | `P5354.js` 的 `freshProject()` |
| `Page.reload` 回來時新文件已就緒 | 先等到「不是舊文件且 `readyState` 為 `complete`」，再等 App；尚未宣告的全域（`connection` 由較晚載入的 `app.js` 宣告）一律加 `typeof` 防護 | `P5354.js`、`P5355.js` 的 `reload()` |
| 剛出現的控制項第一次取樣就點得到 | 同一個命中測試在有限次數內重複取樣，仍點不到才報錯 | `P5353.js`、`P5354.js` 的 `ctl()` |

仍用長度判準的模組：`P4549` 依賴順序，現行第 3 片輪到它時堆疊是 16；本機探針起始 20 通過、起始 32 時 `D09_DISCOVERY_SINGLE_CONFIRM` 失敗。調整順序或新增模組後會出現同一類失敗，屆時照上表改。`P5193` 不受影響：輪到它時堆疊已是 32，但它的 fixture 先送原生 `reset` 清空歷史。

### 修改已採納模組的位元組

成本收據綁的是模組與其 require 閉包的雜湊。位元組一變，`check`、三片執行與 `import-cost` 都以 `R386_CANVAS_COST_SOURCE` 拒絕，
連量測 workflow 也載不進登錄表。處理順序（一次一個模組；其他模組此時必須是可載入的狀態）：

```sh
git rm geometry-web/cdp_sections.d/Pxxxx.json
git rm -r geometry-web/canvas-registry/costs/Pxxxx
node geometry-web/canvas_registry.js stage-module --id Pxxxx
```

之後與新模組相同：`check` 以 `R386_CANVAS_COST_RECEIPT_REQUIRED` 紅、該段計數暫為 0、全集總數少掉該段原計數，
直到維護方跑 `Canvas section measurement` 並 `import-cost`。舊收據不沿用、不手改。
同時有兩段以上是 candidate 時，`import-cost` 每導入一段都會做整體檢查：檔案已寫妥，但還有別段缺收據，所以以 `R386_CANVAS_COST_RECEIPT_REQUIRED: <下一段>` 非零結束；接著導入下一段，最後一段才 exit 0（2026-12-15 P5353、P5354 實測）。
架構排除釘（`product-architecture.d/exclusions/…/Pxxxx.js.json` 的 `sha256`，LF）要同步改成新位元組的雜湊，並用 `tests/architecture_contract.py` 核對。

### 1. 建模組，再從真 CI 取得 count 和 cost

先寫 `geometry-web/canvas_sections/Pxxxx.js`，CommonJS 預設 export 為 async 函式，接收現有 CDP helpers。
必須用現有受控 verdict 與 `=== Pxxxx.` 標頭；不得自行輸出 `CDP_RESULT`。
以傳入的 `helpers.makeCheck({prefix: 'Pxxxx ', throwOnFail: true})` 建立原框架的 assertion judge，
可直接使用 `send`、`eval_`、`waitForUI`、真 pointer／key helpers；不必另載入整個 driver。
新模組及其自帶 helper 採可靜態核對的保守子集：require／import 必須是單一字面路徑，
`.js`／`.cjs`／`.mjs`／JSON 相依整個閉包都入 module pin；不得用別名 require、module loader、
vm／eval／Function、反射 constructor 或動態 property 取得載入能力。動態陣列索引可用 `.at(i)`，
key lookup 可用 `Map.get(key)`。需要超出此子集的 helper 先擴充明確契約與反證，不默默忽略未追到的來源。
資料夾具以字面 `require('./fixture.json')` 納入閉包；新模組不提供 fs／fs.promises 的未登錄檔案讀取能力。
框架傳入的 CDP helpers 與其靜態相依、runtime／收據監督程式則共同入 slot protocol pin。

```sh
node geometry-web/canvas_registry.js stage-module --id Pxxxx
```

此工具產生 candidate 片段，`assertions: 0` 只是未驗收占位，`cost: null`、`balance: null`；
正式 `check` 必須紅。不要手填已驗收的 golden 或 cost。
執行 `Canvas section measurement` workflow，輸入該段 ID；它透過
`GEOMETRY_CANVAS_MODULE_ONLY=1`／`GEOMETRY_CANVAS_MODULE=Pxxxx` 在真瀏覽器單跑該模組。
原件記錄 head、execution SHA、tree、run／attempt、實際 exit、runtime、完整 stdout／stderr、
精確斷言數及 monotonic elapsed。這是 `capture_verified=true, acceptance=false` 的量測，不能冒充 full。

下載 GitHub 的原 artifact ZIP，再導入：

```sh
node geometry-web/canvas_registry.js import-cost --id Pxxxx --artifact-id ARTIFACT_ID --artifact ORIGINAL.zip
```

導入器即時向官方 API 核 artifact digest 與 workflow run／attempt／head，核原 ZIP、raw count、module bytes，
只修改該段片段和該段內容定址原件。正式計數由實跑寫入。之後該段在第 3 片走原 full／三片驗收。
`GEOMETRY_CDP_UPDATE_GOLDEN=1` 現只在 TEMP 寫 full candidate 原件；既有段計數有漂移就拒絕，
不重寫封存基線，也不把 capture 當採用。

### 2. 取得兩個不可拆區塊的真成本（時間預算用）

從一次正式 `Geometry integration` 的 `canvas-shard-1`、`canvas-shard-2` 原 artifact 分別導入：

```sh
node geometry-web/canvas_registry.js import-unit-cost --unit 1 --artifact-id ID1 --artifact ORIGINAL-1.zip
node geometry-web/canvas_registry.js import-unit-cost --unit 2 --artifact-id ID2 --artifact ORIGINAL-2.zip
```

原件必須是正式三片 run 的 `1/3`、`2/3`、完整 journal、精確 legacy census／相對次序、真 runtime 和來源身分；
兩片時代的 `i/2` 原件不再接受。只含 legacy 段的片使用原 `elapsedSeconds`；片內另有 driver 段時，
必須有本次 producer 的逐段 monotonic timing，只加總原區塊的實測段耗時。
不得拿新段的時間混入原區塊、用 assertion 數推估或把缺時間補零。
`units/1.json`、`units/2.json` 是獨立的校準收據；新增模組不需要改它們。重新校準是明確的證據更新。
它們只用來回答「每片離 35 分鐘還有多少」，不再參與任何配片。

已知限制（2026-12-15 查證，C3S 之前就存在）：`import-unit-cost` 目前會以 `R386_CANVAS_UNIT_LEGACY_CENSUS` 拒絕任何現行原件，
因為它拿原件的 golden 逐段比對封存基線，而 P420 的計數已由 R550 修訂（現行 187、封存 124），這一步沒有套用該修訂。
修好之前沒有 unit 成本收據；兩個 legacy 區塊的時間只能看正式 run 的 job 時間。

### 3. 每片的時間預算

- 第 3 片＝全部模組成本收據（`canvas-registry/costs/<段>/…/receipt.json` 的 `elapsedMs`）加總，加上 job 的固定開銷。
- 第 2 片＝區塊 2 的 unit 成本＋driver 成本收據＋固定開銷（含片尾的 R116／P90 flake 回歸）。
- 第 1 片＝區塊 1 的 unit 成本＋固定開銷。

模組片超過預算時的處理是再切一片獨立模組片（`validatePlan` 已允許多個尾端 `independent` 片；登錄表與 harness 目前固定三片，屆時要一起改），
不是把模組搬回 legacy 片，也不是放寬 35 分鐘。

### 4. 已停用：兩位置證明與自動配片

三片之後模組只有一個位置，`propose-balance`、`placement-candidate`、`import-slots`、片段的 `unit: "auto"`、
環境變數 `GEOMETRY_CANVAS_PLACEMENT_CANDIDATE` 與 `canvas_slot_proof.py run|assemble` 一律以
`CANVAS_PLACEMENT_RETIRED` 拒絕；`Canvas module two-slot proof` workflow（`canvas-slot-proof.yml`）已移除
（它的 `full` 範圍要在單一 35 分鐘 job 內跑完兩個區塊，早已跑不完）。repo 內沒有任何已採入的位置收據。

保留的部分：`runSlotIsolation` 的兩個真瀏覽器具名撤回仍可用
`python3 -B .github/scripts/canvas_slot_proof.py mutations --section Pxxxx --out <目錄>` 執行；
`solvePlacement`、`verifySlotRun`、`verifySlotProof` 與 `test_canvas_slot_proof.py` 作為已釘住的歷史協定留在庫內
（`canvas_registry_contract_check.cjs` 的 `STRICT_MODULE_PIN`），沒有任何入口會呼叫它們。
要不要連同這些測試一併刪除，交審查方決定。

合流後的新完整 head 仍須照常通過 full 與三片守門；單段量測只提供計數與成本，不代替當前整體驗收。

## 原件生命週期與中斷復原

`check --verify-ci true` 對新增／變動的成本收據即時核官方 artifact 及 run attempt。
總守門只從已核 PR 第一親代／main 前一版推導 `--trusted-ref <完整 SHA>`；若收據與 ZIP 的 bytes
都和可信 base Git blob 完全一致，可以繼承已採納的來源認證。每次仍重驗 raw、hash、module、count
和組合的完整性，不以 JSON 自稱 trusted。這避免已採納原件因 Actions 保留期到期阻擋無關 PR。
本機未明示可信 base 時不自動信任；只有 legacy、沒有新成本時完全不觸網。

總遷移以 `tests/.registry-migration-pending` 標記寫入中的交易。此標記存在時所有 registry loader 拒絕；
請完成同一份受核遷移計畫，不能以刪標記掩蓋半套檔案。再次遷移輸出相同片段與原件，
不重抄模組原始碼，也不把目前來源內容自動改成新的 byte pin。
