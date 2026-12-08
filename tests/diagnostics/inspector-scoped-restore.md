# 檢查器按窗格保存與還原

## 範圍與基準

本工作依 2026-12-08 的同功能重構任務，疊在 `claude/r07-followup8-1796534027` 的 `76dcb05af21687ad5739ae2b1d91cc4c366272f1`，交付分支為 `codex/inspector-scoped-restore-20261209`。背景是 [#550 R07 第八輪](https://github.com/ZhiQiYang/geometry-axiom/issues/550#issuecomment-7453500305) 與 [重複 id 清查](https://github.com/ZhiQiYang/geometry-axiom/issues/550#issuecomment-7494219996)。本文件是實作與測試紀錄，不是使用者逐字引言，也不增加公理。

指定基底已移除零房間候選的第二份表單。因此這次不再以刪除第二份表單作為修正，而是使保存、還原及欄位查找都帶有所屬窗格。`公理層.md` 沒有修改；以 CRLF 正規化為 LF 後，SHA-256 是 `480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd`。

## 結構改動

`inspectorState` 的 snapshot 加入 `{pane, bid}` 所有者；draft、details、focus 的欄位鍵是 `{pane, id}`。`restoreInspectorState`、延後回焦與 dirty edge 還原只接受相同窗格及相同 boundary 的快照。非同步 edge submission 同樣帶所有者，過期或外來窗格的提交不能結算新欄位。

還原前先完整建立該窗格的 id 索引。任一 id 在同一窗格重複，包括 hidden、disabled、button、details，或子元素重用窗格本身的 id，都在修改 flags、欄位或焦點之前拒絕。不同窗格仍可以各有同名欄位。`inspectorField(pane, id)` 要求明確窗格，拒絕把 Document 當作窗格；遇到同窗格多個匹配也拒絕，不取第一個或最後一個繼續寫值。

| 位置 | 欄位所有者 |
|---|---|
| `app.js` 的原字串、details、焦點、dirty edge 與提交狀態 | 呼叫方的 pane；snapshot 額外驗 pane／bid |
| 角材、參考圖、校準、來源參考線、房間輪廓 | `faceInspectorContent` 或現有 renderer 傳入的 pane |
| 參數編輯 | `ParameterUI.render`／`openLegacy` 明確綁定的 editor pane |
| 可在不同編輯器使用的參數來源選擇 | `sourceRef(root, id)`、`bindSource(root, id, …)` 明傳 root；網格工作區傳自己的 dialog |
| 參數／物件的來源定位、證據區 | main／face 中確切的欄位或 host |
| 投影勾選與套用 | face 中的 `faceProjectionEditor`；沒有改投影選取條件 |
| 格線同步高亮 | 明列 face canvas 與 face inspector 兩個 root，維持原本兩處同步 |
| 可搬入空間窗格的 3D 顯示設定 | 同一個 `v3ViewSettings` 元素，移動後仍由它查找子控制 |

三個 inspector root、工具列、選單、工作區切換、canvas 編輯浮層及獨立 dialog 根仍由 document 取得；它們是入口或容器。獨立 dialog 的私有欄位不因名稱相似而被改成 face 欄位。回報系統的全頁離線快照按節點索引複製，不用 id 對回 live DOM，也不屬於此次還原路徑。

## 同功能邊界

現行保留條件按原樣延續：placement 改變會採新模型值；首次放置時的角材預填、換 reference page、換 calibration points、換 grid identity 各走原有失效規則。select 在原生 rollback 後暫時缺少來源選項時，仍保留完整 raw reference 與等待核對選項。未新增 checkbox、textarea 或文字選取區段的通用持久化政策；原本由各 renderer 或工作區管理的狀態仍由原路徑管理。

焦點仍使用原先的 `preventScroll`、可見性與 disabled 條件；延後回焦不搶走同窗格另一個控制。捲動的 rAF 重套仍受原本 render sequence、boundary 及使用者後續捲動檢查保護。

已知 `placeOX` 的「下一步」焦點缺陷在這個基底仍存在。這次把查找寫成明確的 main 優先、face 後備，保持原選擇順序；沒有將它宣稱已修。原診斷的 `PLACE_NEXT_FOCUSES_VISIBLE_FACE_ORIGIN` 期待仍保留，不能把這個已知 FAIL 改寫成原 audit 通過。新的 pane id 守門須分別呈現自己的結果與原 audit 結果。

## 條文對照

| 依據 | 本次對應 | 不從該條推出的事項 |
|---|---|---|
| D53，`公理層.md:1057` | 房間候選保存表單原字串；同名欄位不能在重畫還原時互相覆蓋 | 不藉此指定一般 UI 的焦點、scroll 或 `draftRevision` schema |
| I65，`:1977` | UI snapshot／還原不能成為新的草稿寫入時點；純呈現探針核對 project、attachments 與 undo／redo 不變 | 保存、暫停、捨棄、接受仍交原工作區交易，未重訂其語意 |
| I65，`:1978` | 本次重畫不增加復原步驟；既有值相同判準未改 | 未用本次重構決定 `draftRevision` 是否應參與相等比較 |

拒絕同窗格歧義寫入是防止靜默覆值的改變。一般有效工作畫面的值、焦點、scroll 與 details 需以前後特徵逐項比較；如果發現差異，須保留具名路徑與原值，不能只報總數相同。

## 測試分層

### 原產品函式的 48 項合約

`tests/test_inspector_scoped_restore.cjs` 載入實際 `app.js` 的 inspector presentation 區段及真 `grid-rule-lines.js`，以明示 DOM 替身測行為。它不是整個瀏覽器或完整 App E2E。

同一份測具在指定基底是 **27 PASS／21 FAIL**，套入本次產品重構後為 **48 PASS／0 FAIL**；27 項 characterization 的具名 PASS 序列逐項、順序完全相同。21 項新增回歸覆蓋跨窗格、換 boundary、逐欄 pane key、歧義 id、還原前零部分寫入及非同步提交所有權。基底／本次 stdout 的 SHA-256 分別為 `4e6e629f0e02d2f9902602037c7d5e46cff3ee255a210c14ead9b6b062a7981b`、`96a5ebb12a42f7777f87faecf2bdfd604cf7349aedcbee82590a5f88b25d2c2b`。

`run_inspector_scoped_withdrawals.py` 在副本撤掉六項保護，要求具名行為斷言失敗；語法、setup、ReferenceError 等受阻不能冒充 killed。產品套入後重新執行為 **6 killed、0 survived、0 blocked**。M04 明確撤掉兩層重疊的 dirty snapshot 保護，不冒稱單行突變。這是本次具名 UI 撤回控制，不冒充官方 native mutation 帳本。

### 真工作畫面的特徵

`inspector_scoped_runs.json` 明列 27 個 family、1400×900 與 390×844，共 54 組。每組有自己的原生服務、runtime 身分驗證、browser context 與原始輸出。完整工作畫面及限制見 [覆蓋矩陣](inspector_scoped_coverage.md)。

每次 capture 都保存所有 pane 的 input、select、textarea（包含無 id、hidden、disabled）、值、勾選、選項、文字選取、焦點、捲動與 details；同一 Document 的跨窗格同名 id 合法，同一窗格或 root id 重複會失敗。真 renderer／公開 refresh／同項目 UI 重選與原 UI 流程 transition 分開記錄。只有純呈現操作要求持久化與歷史完全不變；確認、保存、關閉等原 UI 操作按原流程記錄兩端，不假裝它們是無副作用重畫。

`expectedCoverage` 是呼叫路徑；`reconstructionEvidence` 另保存實際 detached 欄位數與子樹變動。沒有替換欄位就不報整個表單重建。跨版本比較的裁判包含每一欄值、focus、scroll、details、renderer、操作類型與節點替換；MutationObserver 的批次數只作觀察，不當成瀏覽器排程契約。

### 已凍結的重構前基底

特徵測具先由三個測試提交建立，三者的產品碼都等於指定 `76dcb05af`。前兩版的失敗原件保留，沒有改寫成通過：

| 測具提交／CI | 原始結果 | 基底資格 |
|---|---|---|
| T1 `4f346bb8`；[48036747067](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48036747067) | 54 組、805 traces；50 exit 0，兩個已知焦點 FAIL，另有 assembly 觀察過早及窄版目錄輸入 blocked | 拒絕 |
| T2 `7a66e4b7`；[48040016570](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48040016570) | attempt 1 為 814 traces；兩個 attempts 都有 51 組 exit 0、兩個已知焦點 FAIL、同一窄版目錄輸入 blocked | 拒絕 |
| T3 `970ded5af1e35c4524ac24aea444c5a8363975a8`；[48047065913](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48047065913) | **54 組、820 traces；52 組 exit 0、兩個原已知焦點 FAIL**；沒有其他 blocked | 完整 coverage 已凍結 |

T3 的原執行 merge head 為 `5a068d998846d8859b6e0fae396be3cf48e37dc7`；165 份產品 JS 與指定基底逐份雜湊相同，54 份 archived helper／driver 均等於 T3 凍結來源。原 artifact 為 `16160819856`，56,058,272 bytes，ZIP SHA-256 `5f3fad89640a72f354f88e73516326d4b2ea7e132244df3f1cf865a8b6fca8d9`。

P 提交中的 `inspector_scoped_baseline_coverage.json` 是 T3 原 `freeze` 命令的成功輸出，411,999 bytes，SHA-256 `0742cd9c319b063b89bc6d79ae86f88243dbc582837439df42c8f70f9c7dfdfc`；該歷史版本仍保留，現行檔案改由下述完整 T4 基底產生。原 collector exit **仍是 1**；凍結只接受兩項明列的既有焦點失敗，不能把原 audit 宣稱全綠。T3 CI 當時因尚無此 coverage 檔而紅；完整原件回收後以相同 verifier 核對、凍結，再開始套入產品。

窄版文件案例的資料建立先以 1400 寬的原 input 匯入真檔案，之後還原 390×844 才採樣欄位、筆記與同項目重畫。T3 原事件記錄包含同一 input 的真 `input`／`change`、各 2 個檔案，還原後確為 390×844，沒有 cancel；這只證明受限 setup 成功，**390 寬目錄匯入及原生 picker 操作仍未驗**。完整界線見覆蓋矩陣。

T2→T3 的產品不變控制組按實際相同 driver hash 選出 46 組、678 個狀態。600 個狀態的原 exact 比較完全相同；其餘 78 個狀態共有 332 個原始葉差異，全部是獨立新專案的 SELECT 身分字串。另行分類核對同一欄位、相同 label、原 prefix、value／selected 關係及全檔一致的 UUID 雙射，沒有衝突或剩餘差異。**原 exact 結果仍保留為紅**，沒有加入 UUID ignore；此控制只辨識資料身分差異，不取代產品重構後的 54 組比較。

### 第一次完整前後比對與 T4 採樣修正

L 的完整 [48052638718](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48052638718) 同樣為 54 組、820 traces、52 exit 0 與兩個原放置焦點 FAIL。獨立 pane-ID verifier 通過，原 collector exit 仍是 1。原 artifact `16164317994` 為 56,116,692 bytes，ZIP SHA-256 `977cec1b8f3cba1b5a33ed315f37674bfad417eb28967db15a889907e752b4f6`；實際執行 merge head 是 `d02c613439bd952212d51d9860276e8efd28e473`，165 份產品 JS 與 L／P 對應來源一致。

T3→L 的原 exact 比較有 606 個葉差異，其中 584 個由同欄 SELECT 的 label、prefix、value／selected 關係與全檔 UUID 雙射逐項辨識；原 exact 仍為紅。另有 22 個非身分差異，全部在 `face-existingTimber-1400 / timber-batch-confirmed`：20 個表單控制、1 個 details、1 個捲動容器。T3 與 L 的原 inventory 取樣時都還在讀取資格；L 在兩個 rAF 的觀察期間先完成後續 batch 載入。這些是從不存在到表單預設值的結構差異，沒有既有欄值在這一筆被覆寫，但也不能據此自行豁免。

原 T3 的 55 個狀態、153 個純重畫葉差異，在 L 逐 path、before／after 原值、renderer 與分類完全保留：focus 92、文字選取 40、scroll 17、details 2、checkbox 2。L 的 175 正好是原 153 加上上述 22，沒有另外消失或變項。22 項的完整值、來源流程與每項路徑見 [同步缺口附錄](inspector-scoped-evidence/timber-settlement.md)；原資料與紅結果保留。

T4 `95e79737246b69361a038119c83e10b74e4b6462` 的 parent 是 T3，唯一改動是測具確認 native B===40 後，再等待原 batch 的 B 控制已存在、原 preview 按鈕可見且已啟用，才取 `timber-batch-confirmed`。未改 timeout、原斷言、renderer、欄值或產品碼。這個等待確認 `loadBatch` 的資格與 catalog 讀取已收尾，沒有直接呼叫內部方法或寫 UI 狀態。

新的完整 [T4 before 48059627503](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48059627503) 觸發 head 是 `36983967810d9940dc4614dbfd57c4a911fe6cf1`，實際 checkout／採集 head 是上述 T4；兩者身分分開記錄。原 artifact `16168598864` 為 56,104,755 bytes，ZIP SHA-256 `bee26b5dad14f260c6d203e1a0f9bdc482d026dea99355f1109beb7adc81478c`。165 份 JS 逐 byte 等於指定基底，12 份 producer 與 T4 Git 原件相符；以 T4 原 verifier 重算 freeze 的輸出與 CI coverage 逐 byte 相同。

| T4 基底項目 | 原始結果 |
|---|---|
| 完整採集 | 54 runs、820 traces；52 exit 0、兩個原 focus exit 1 |
| 操作分類 | 292 純呈現、224 靜態、304 真 UI transition |
| 純呈現的實際重建 | 132 全欄、40 部分、51 僅子樹、69 未觀察重建；不以 renderer 名稱冒稱每次全重建 |
| 原 153 個純重畫差異 | 整份差異 JSON 與 T3 byte-identical；五類計數均保留 |
| timber-batch-confirmed 兩寬 | before／after 現在各有 20 欄與 1 個 details，取樣不再從 loading 的 0 欄開始 |
| 現行 coverage | 411,999 bytes，SHA-256 `260d50b297b6e4e93bc876b3c665bdbde25724407fddd36f06884078b290b67a` |

T4 是完整重採的基底，沒有混拼 52 組舊資料與 2 組新資料。採入同版 fixture／coverage 後，由原 `inspector-pane-ids.yml` 在重構產品收完整 after；此階段只證明新基底準備成功，不能先宣稱產品前後驗收通過。

### 可重現的差異診斷

三個獨立診斷工具與 [使用說明](inspector_identity_review.md) 提供完整 census、單一 run 及原 exact 命令。它們不接入原 producer、native 登錄或 CI 放行條件，原比較器與期待不變；分析完成的 exit 0 只表示報告已寫出，`acceptance` 保持 false。

v2 身分分類要求同窗格同欄位 SELECT 的 label／prefix／value-selected 關係一致，再核對全部可比較字串中的 UUID、固定點與雙向一對一關係。未配對路徑、one-to-many、many-to-one 及固定點碰撞都拒絕分類。原五項合成控制為兩正、三負；控制結果與既有原件逐項相同，每一案原 exact 仍退出 1。這只辨識測試資料身分關係，不能把真正欄值、焦點、scroll、details 或結構差異抹掉，也不能用 D53／I65 自動豁免。

### 完整腳本載入與既有測試

`inspector_scoped_app_vm.cjs` 執行完整 `app.js`，先載入真 `touch-gestures.js`；到達尾端 init、未知 global 負控制及無未處理載入錯誤各有斷言。基底與本次產品都通過，事件註冊同為 190 筆；本次完整檔案 695,993 bytes、SHA-256 `6996605073b5cef13259ff11d75ed0c07cc4f71c6960844656ec20430461fdfc`。它不聲稱非同步 bootstrap、原生 I/O 或真 UI 已通過。

8 個既有 DOM fixture 只補明確 pane 容器及 root 參數，原有行為斷言、test 名稱、數量、golden 與 timeout 都未更改。另有兩項必要的測試登錄修正：

- `test_unittest_runner.py` 的歷史重播只新增 `node:inspector_scoped_restore` 這一個具名排除，並核對恰一次登記、精確 order、正式 reader 已驗證的成本；原 315／321 範圍及未知新增套件的拒絕保留。沒有概括排除所有 `new/`。
- `derived_host_registry_adversary.py` 保留正常狀態的完整無 mock 重播。只有正式 reader 在精確 throw 位置拒絕這個 suite 自己的過期來源時，才讓負控測具暫時排除自己、完整驗證其餘收據，再回到完整宣告並要求原 reader 在原位置拒絕假的成本宣稱。自身 API／ZIP 原件沒有排除；別套成本缺漏、過期、損壞仍須拒絕。這個自舉分支不代表完整 registry 綠，也不產生正式成本。

正式成本依現行 reader，須先量測並採入 `node:inspector_scoped_restore`，再量測修改 fixture 的 `node:derived_host_presentation`，最後重跑完整無 mock 登錄與六片 native 守門。derived host 原有 30,000 ms 規劃上界維持，實測須低於它才能採入。本批產品來源需要新的 Architecture evidence；`tests/test_unittest_runner.py` 的修改也會使 78 筆 bridge 突變的 oracle 指紋過期，須依官方完整 Mutation evidence 工作流程重新取得證據。舊成本與突變原件不以修改雜湊或 execution head 續綠。

### 已取得的 C1 正式量測

[Inspector 量測 48057481713](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057481713) 的 run／job `147446638371` 均 completed／success，attempt 1，實際 event 是 push；head／checkout 為 `c613dfd2a5bd6916582a6080506f7acb224938a7`。原 report 的套件耗時是 `0.0867917537689209` 秒，規劃上界採 1000 ms；沒有使用整個 job 或 runner 的總耗時當套件成本。

原 artifact `16167584860` 為 2046 bytes，ZIP SHA-256 `eaced55924c5fd0eb642c3cc4be45973cb537c38406fa70725619d469c10c2da`。`source_stable=true`、原 exit 0、registry_errors／expected_problems 皆空。原 exit-code-only row 維持 counted=false、total=0、passed=1；程式內 48 passed／0 failed 由原 suite log 另外證明，沒有改寫官方計數。

以未修改的 `native_registry.import_ci_cost` 匯入原 API／ZIP，原 receipt、current binding 與實測／上界驗證通過。新增的內容定址原件 SHA 是 `74bb67d3995d7ebf18bf65beaff466457f6858cb99b5e63376114dbe035afcde`；新 cost pointer 的 SHA 是 `bea29b37f7b22c979c1d88d03af94ac897bf615345f9564002f8b46aaee679cc`。這次量測的 acceptance=false 保留，不替代後續 C2、完整 registry、六片或 native-complete。

採入後的五項具名控制也通過：自身過期、其他成本缺漏、其他成本過期、其他原 ZIP 損壞、撤除原成本宣稱。外層控制程式原退出碼為 0；每個故障子程序原 exit 1 與指定拒絕位置都保留，來源檔案未改。

## draftRevision 尚未決定的相依

新 48 項 scope／duplicate 合約與新工作畫面觀察不指定 `draftRevision` 的數值、增量、持久化 schema 或 undo 判準。純重畫零寫入來自本次任務與 I65，不代表這個未決題已有答案。

| 既有測試 | 相依性 | 本次處置 |
|---|---|---|
| `r07_close_prompt_browser.cjs` R07-23／24／26 | 直接期待編輯／改回時的 revision 變動 | 未改；`draftRevision` 裁決後須重新對照 |
| 同檔 R07-31／33 | 同值同步、真修改與 metadata undo 的期待，間接涉及 revision 是否參與相等比較 | 未改；背景第八輪已列待重審 |
| 同檔 R07-34 | 直接測內容相同時的離開判定 | 條件式待重審：若未來相等判準或取消回存規則改變才受影響，不一律視為直接 revision 斷言 |
| `r07_close_guard_vm.cjs` 的 R07-V17／V18／V21／V22 | 直接固定原修訂號或 +1；斷言位於該版 :201、:211／214、:245、:262 | 未改；修訂號的持久化／回存規則裁決後須逐項重審 |
| 同檔 R07-V23／V24／V25 | `userValues` 只比較 points／dimensions／rawInputs；改回後不攔、不增步驟是相等與回存語意的條件式相依，沒有直接固定 revision 數值 | 若最後裁決改變相等或取消回存規則，須重審；不一律說成直接 revision 斷言 |
| 同檔 R07-V26 | 現行兩個「攔」斷言可能只靠修訂號差異成立，會遮住漏比 refRoomEdge 的問題；原 :313–316 已註記限制 | 已列為 draftRevision 裁決後必須重審的既有驗證，不拿本次 pane 測試替它補作設計決定 |
| R07-30 的結構與 raw string、此次原字串保護與純重畫不寫入 | 不需要決定 draftRevision 的持久化或相等政策 | 可獨立驗證 |

R07-33 另鎖住基底的保存被拒後仍先同步、可能新增一步歷史的行為。第八輪回報已指出這不是 D53／I65 明定的保存失敗語意；本次保留其原測試，不據此替使用者作決定。

## 證據與尚未驗證項目

最終前後逐項比較、具名差異表、原 stdout／stderr、來源雜湊、測具修正與環境受阻的原件，會與本文件一併保存。舊測具載入缺少 touch 模組、room 測具 teardown 的缺漏，以及 Chromium target crash 均不能算成產品斷言紅，也不能刪掉只留重跑成功。

本地雲端 Linux／Chromium 與正式 GitHub Actions 的結果分開列。Windows、實體手機、使用者自己的原生選檔／存檔對話框及 L5 使用者驗收未確認。是否進 main、是否可合併仍由後續獨立審查與維護方合流紀錄決定。
