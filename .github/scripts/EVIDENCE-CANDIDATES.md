# Y5：不可變候選與組車第一片

任務：issue #495「工作包 Y5」，交付於 issue #386。
固定基底：`f9c911cb17028e1fac633f15a0823f839de00ede`。
套用者：雲端 Claude。本片修改受保護的 `.github/scripts/` 與 CI 測試接線。

**本片不能作為 Y5 全部完成或縮小 freshness 判準的批准。**
本片實作儲存格式、工具化遷移、唯讀規劃、組車與前綴追溯。
`tests/mutate.py`、`tests/mutation_bridge.py`、`tests/binaries.py`、
`tests/bridge_mutation_oracle.py` 與完整 Mutation evidence supervisor 均保持原樣。
因此目前的 input key 仍綁住既有較大的來源與 oracle 指紋；
改一份無關的 `tests/*.py` 仍可能使全部 bridge 收據過期。
「實際讀取閉包收集器」及其生產接線未交付，不能用模型測試宣稱已解除這項相依。

## 1. 資料身分與選擇

```text
.github/evidence/mutations/
  seed.json
  refs/format.json
  refs/<id>.json
  candidates/<id>/<input-key>/<original-ref-sha256>.json
  objects/<object-sha256>.json
  origins/<original-summary-sha256>.json
  ledgers/<original-ledger-sha256>.json.gz
```

`refs/<id>.json` 的 v2 內容只有固定 schema 與 ID：

```json
{"schema":"geometry-mutation-record-selector/2","id":"M100"}
```

它不再保存可變的「最近一次採用哪個 run」。
同一 ID 的新證據增加候選檔，不覆寫另一分支的選擇器。
`refs/format.json` 是共同格式哨兵；即使只有 seed，舊 reader 也會明確拒絕新 store。
`format` 是這個 store 格式保留的引用名稱。

input key 是 canonical input identity 的 SHA-256，包括原 record 的來源、
include closure、oracle、突變定義、description、等價／退役 proof，以及 execution
的工具、編譯、平台、方法與 sidecar `files`／fingerprint／command。
一般 killed 的結果說明、執行輸出、時間、execution.head、run ID 與採入 head 不進 input key。
它只是**來源適用性的索引**；reader 必須重新呼叫原 judge，不能信路徑就判 fresh。

完整原收據仍包含 execution.head、日期、原 stdout／stderr hash 與原帳本身分。
候選檔案是原 v1 ref 的完整 bytes，檔名再以這些 bytes 定址。
所以「輸入身分」不受 head／日期影響，而「原始執行證據」仍保留兩個不同 run 的差別。
不能以 input key 相同為由互相覆寫原件。

同一 ID 的選擇規則：

1. 先驗每個明示候選的完整 provenance 鏈，再判來源是否適用。
2. stale 可以保留，不能拿它替當前來源背書。
3. 適用 survived／invalid／blocked 必須阻擋，不能被另一個綠候選遮住。
4. 多個 fresh 候選只有完整 record 全等時可以收斂。
   不同 record 即使都 killed，也報歧義；不挑最新、最大 head 或排序第一筆。
5. seed 只作沒有明示選擇器的 ID 的 fallback。
   遷移不把 seed 額外變成與 legacy 選擇競爭的候選。
6. 沒有引用的 loose objects 不參與選擇。

## 2. CLI 與一次遷移

原有 `init`、`check`、`materialize`、`adopt` 保留。
新增以下命令：

```sh
python -B .github/scripts/evidence_records.py migrate --root .
python -B .github/scripts/evidence_records.py plan --root .
```

`migrate` 由工具讀目前 legacy ref、驗原件，再把原 ref bytes 放進不可變候選路徑，
把選擇器轉成固定 descriptor。原 seed、record、summary、完整 ledger 均不重寫。
重複執行不改 bytes。stale 原件也可遷移，但輸出明寫 `freshness_recertified:false`。
這是容器遷移，不能把歷史收據改成未曾收集過的「實際讀取」新 execution schema。

新 reader 可同時讀 v1 與 v2 ID。v1 ID 仍以原 ref 為唯一選擇；
有候選卻沒有對應 v2 descriptor 是錯誤，不回退到 seed。
在途分支要接上已遷移的 main，順序是**先遷移、再合流**（#505 審查 L505-1）。
在 v1 格式下採入過新收據的 PR，其 `refs/<ID>.json` 與 merge-base 不同；main 遷移後同一檔成為 selector，
若先 merge main 必定衝突。保留 PR 的 v1 ref 會與 main 帶來的 `candidates/<ID>/` 並存，reader 與 `migrate`
都以 `Y5_IN_FLIGHT_MIGRATION_ORDER` 拒絕，並指示退回衝突 merge、先用 main 版工具遷移、提交後再合流；
改採 main 的 selector 則丟掉 PR 的收據。兩者都不可。
正確作法：在 PR 分支用 main 版 `evidence_records.py` 跑 `migrate --root .` 並提交，再 merge main。
此時兩邊的 selector 與 `refs/format.json` bytes 相同，候選路徑不相交，Git 不衝突，候選取聯集。
不要手選 ours／theirs 消除同 ID 舊 selector 的來源衝突。具名守門：
`test_in_flight_v1_pr_must_migrate_before_merging_migrated_main`。

候選集合是單調增加的 Git 歷史：base 已有的每一個
`candidates/<ID>/<input-key>/<ref-sha>.json`，head 必須保留相同路徑、mode 與 blob bytes；
只允許增加候選。CI 以兩個完整 commit SHA 執行：

```sh
python3 -B .github/scripts/evidence_candidate_monotonic.py \
  --root . --base "$BASE_SHA" --head "$HEAD_SHA"
```

刪除或重寫既有候選以 `Y5_CANDIDATE_SUBSET` 拒絕。這只證明不可變集合沒有倒退，
不宣稱候選 fresh，也不取代 `evidence_records.py check`。

`adopt` 的必要條件不變：**完整 incoming artifact 先過目前的分片／全 ID／全表 strict**，
再考慮保留現有 fresh 筆。不是只驗本次要換掉的幾筆。
新格式仍只對 stale／unrun 採入有效新候選；current bad 不可悄悄替換。
工具不接受把 partial runs 拼裝成 `geometry-mutation-ci-summary/1`。

`plan` 不寫視圖；回傳實際 checkout head／Git tree、每 ID 的候選與 origin、
原判決、stale 原因、rerun IDs 與 blocking IDs。只有原 judge 判 fresh 才填 selected。
對 stale 筆的 `expected_input_key` 為 null：本片沒有假造新的輸入收據。
在未提交工作樹使用 plan 時，head／tree 是 Git 提交身分，判決仍針對當下工作樹；
正式組車工具要求乾淨、固定的 prefix checkout，並在每次 adapter 後核對沒有漂移。

stale／unrun 是成功產生的待重跑規劃，CLI 可回 0，JSON 的 `strict_exit` 仍為非零。
壞 provenance、缺檔、錯 key、歧義等直接拒絕並回非零。
`plan` 的 CLI 0 不能代替 `check` 或 `materialize` 的 strict 成功。

### 多檔發布與恢復

所有待寫 bytes、路徑、原件來源與同名 immutable collision 先驗完。
寫入期間有 `transaction.json`；所有新 reader 遇到它都拒絕。
正常 IO 失敗會 rollback 原 selectors、移除本次新增檔案及空目錄。
rollback 本身失敗時保留 journal，維持拒讀。

確認沒有另一個 writer、並檢查 journal 所述變更後，工具可復原中斷交易：

```sh
python -B .github/scripts/evidence_records.py recover --root .
```

recover 先驗所有項目的相對路徑、目前 bytes 與前／後像，才做任何恢復；
若檔案已被別人獨立改動，就拒絕覆寫。
linked／malformed journal 不被當作可信 recovery 指令。
合作程序使用 OS advisory lock，repo 內的鎖放 Gitdir 的 `evidence-locks/`，
外部暫存 store 的鎖放旁邊，不污染來源 checkout，也不提交鎖檔。
程序結束會釋放 OS 鎖；程序崩潰仍由 journal 使 reader 拒絕。
這不是跨檔案系統、斷電或 GitHub 的分散式交易保證。

## 3. 組車工具

用已審查的共同版本啟動工具；不要從任一不可信 PR 改寫的 adapter 入口執行。
輸入 main 與每張 PR 的**完整 commit SHA**，順序即列車順序：

```sh
python -B .github/scripts/evidence_train.py \
  --repo /path/to/source-repository \
  --main FULL_MAIN_SHA \
  --pr 466=FULL_HEAD_SHA \
  --pr 468=FULL_HEAD_SHA \
  --dry-run
```

需要保存可供終審的候選時，將 `--dry-run` 換成：

```text
--output /path/to/new-candidate-directory
```

目標必須尚不存在。輸出包含 `repo/`、`train.json`、`review.md` 與逐站 `prefixes/NNN.json`。
`repo/` 有完整、獨立的 Git object database 與真正 parented prefix commits，
沒有 alternates，不依賴來源 repo 的暫存物件；原 repo 的 dirty 工作樹不作合流輸入。
工具不推送、不建立 PR、不更新來源 refs、不執行遠端合併。

來源使用正常 Git merge-tree，包括多 merge-base 情況；任何來源衝突拒絕。
證據先工具化遷移，再逐 byte 聯集；同一路徑不同 bytes 拒絕，
Git 自動文字合成的 evidence bytes 也不作原件。
固定 seed 不變。architecture store 保持原有 inputKey／receiptSha 的不可變結構與原檢查。

每個 prefix i 只使用 main 與前 i 張的來源／證據；
每站另起 Python 程序執行原 judge adapter，核對 head／tree、ID 集合、判決、strict exit、
rerun／blocking 分類及乾淨工作樹。末站收到的收據不提前放進前綴。
例如輸出 `[1,0]` 表示前站待重跑、末站 fresh，不能追溯改寫為 `[0,0]`。

`rerun_ids` 只列 stale／unrun；survived、invalid、blocked、歧義不是工具替人核准的重跑待辦。
待重跑的樹可以發布供檢查；來源衝突／壞證據／錯身分則不發布目標。
所有站點永遠寫 `review_required:true`、`merge_ready:false`。
freshness 不替代 native、browser、canvas、成本／slot、GitHub checks 或獨立終審。

發布前都在同 filesystem 的工具 stage 中工作，最後一次 directory rename 是發布點。
rename 前失敗沒有目標；rename 已成功後的 directory fsync 或 lock 清理失敗，
仍回報 `published:true`，分別附 durability 或 cleanup warning，不能謊稱零發布。
既有目標或另一個 publisher 的 lock 不會被覆寫／刪除。

每個輸入及每站合流後的樹均做路徑檢查；目前只支援正常檔案，
拒絕 symlink、gitlink、大小寫撞名、路徑穿越，
也拒絕需另外審查的自訂 merge／filter／encoding attributes。
Git 與 adapter 子程序有固定 timeout；沒有改原 workflow 的 5／35／45 分鐘時限。

## 4. 現行拒絕條件的保留矩陣

| 類別 | 保留方式／具名測試的要點 |
|---|---|
| G01 固定 seed pin、Git blob、bytes、SHA | `_seed` 原判準；seed 與 pin 一起改仍拒絕。 |
| G02 無效 JSON、重複 key、NaN／Infinity | `_json` 同一嚴格 parser；candidate 即使外部 hash 重算仍拒重複 key。 |
| G03 缺檔、檔案或父目錄連結、錯引用名稱 | `_read`／`_no_links`；候選、refs、journal 的 dangling symlink 也拒絕。 |
| G04 ref schema／精確欄位／ID／三個 hash、object ID | `_reference` 沿用原完整檢查；A 的原件搬到 B 不成立。 |
| G05 CAS 原 bytes、record seal | 外部 hash 與原 record seal 兩層分別驗；外部重封不洗掉內容竄改。 |
| G06 summary hash、gzip 原 ledger bytes hash | 原件先驗再解析；有效 gzip 但原 bytes 改了也拒。 |
| G07 原 ledger 完整 membership、同 ID 完整 record 相等 | 每個明示候選都驗；同 head 不足以借另一 run 的 summary。 |
| G08 原 execution head／tool／platform | `_origin_record` 不改；execution.head 不被 adoption／merge head 改寫。 |
| G09 summary verified／strict／counts／size／active | 原 `_summary` 型別與完整綠表規則不變。 |
| G10 shard schema／名稱／IDs／當前 assignment | 原完整分片與每 ID 恰一次；不接受缺漏或局部 artifact。 |
| G11 同 head、tool、supervisor、run／attempt | 每份原 summary 仍須同一次完整官方執行；候選聯集不冒充新 run。 |
| G12 原 binary 負向 probe | 每片的 ID、strict exit 1 與 expected reason 原樣核對。 |
| G13 當前全 ID、重複／未知／缺漏 | 原 strict 集合相等；plan 與 train 的 coverage 另外核對。 |
| G14 incoming 全表先驗 | 即使 current 全綠，壞 incoming 仍拒；測 survived／invalid／blocked／stale／unrun。 |
| G15 current bad 不可靜默替換 | legacy 原分支保留；v2 任一適用 bad 也不能被綠候選遮住。 |
| G16 驗證後才發布、immutable collision | 原檢查加 journal／rollback；失敗後檔案與可讀選擇均恢復。 |
| G17 原 ledger deterministic gzip、冪等 | 遷移與重複採入保留原件；不是重新 seal 歷史紀錄。 |
| G18 定義、anchor、kind、description、等價／退役 proof | `definition_kind` 與原 effective_record 未改。 |
| G19 source、include、mutant、oracle、tool／compile 不符 | 原閉包與所有 fingerprint 未縮小；本片不解除 broad oracle 過期。 |
| G20 core schema／command／baseline／attempt／判決 | 原 `execution_problems` 未改，仍從完整執行結果重判。 |
| G21 bridge methods／RESTORED／重試／restoration／sidecar | 原 bridge 判準未改；不造第二次 restored 執行。 |
| G22 現存 binary／baseline cache 不符 | 原 cache 檢查保留，現存不符仍拒；缺 binary 不宣稱本次重驗 bytes。 |
| G23 supervisor 空表起跑、binary／raw／負控／exact head | 完整 supervisor 不改，不把 partial output 變成完整證據。 |
| G24 全 shard download verify、原 workflow／native gate | 原驗證與 entry points 保留；既有 CI step 只增加新工具測試。 |

新增風險另外驗：每個候選先驗原件再篩來源、錯 input key、不同 fresh 完整 record 歧義、
舊 reader 明確拒絕、新 descriptor 缺候選、seed 不搶選、loose object 不搶選、
單一路徑 immutable 衝突、前綴不得偷借尾端、adapter 錯 head／tree 與更動 checkout。

CAS 與 record seal 是完整性校驗，不是官方 CI 數位簽章。
指定的篡改、截短、來源／ID／run 移植會被拒；
本片不宣稱能辨識能重造整條一致假證據鏈的攻擊者，原系統也沒有此簽章能力。

## 5. T／P 與原始證據

T 包含 `test_evidence_candidates.py`、`test_evidence_train.py`、
CI 必跑新測試的斷言，以及隔離的具名撤回 driver。
base 上的先紅走真 legacy reader／adopt／Git 合流，再在具名斷言失敗；
不是 import 或缺少 API 造成的假紅。原有拒絕測試本來就綠，列為守門保持。

P 套上後依序跑：

```sh
python -B .github/scripts/test_evidence_candidates.py
python -B .github/scripts/test_evidence_train.py
python -B .github/scripts/test_evidence_candidate_monotonic.py
python -B .github/scripts/test_evidence_records.py
python -B .github/scripts/test_evidence_architecture.py
python -B .github/scripts/test_evidence_workflow.py
```

具名撤回 spec 及 raw 在 issue #386 的驗證原件包；spec 綁定 P 的 SHA-256，
只能對相同 P 執行，工具只寫隔離副本，不改 repo 內 P。
必須逐項得到 `0/1/0`、errors=0、指定 assertion marker，才算測到被撤回的守門。
語法、import、setup、timeout、skip 或其他案例的失敗都不算。

合成 store／Git fixtures 與真歷史收據的 round trip 分開報告。
真 round trip 僅驗收據適用性與不改寫，沒有重跑 149 個 active mutations，
也沒有重新下載驗證所有歷史 binary bytes。

## 6. 套用與上線順序

1. 雲端 Claude 在固定 main 套 T，記具名 assertion red；套 P，跑上述五組、具名撤回
   及既有完整 checks。T／P 原件 bytes／SHA 與 apply 基底以 issue #386 交付清單為準。
2. 本片只改 adapter 與 workflow 測試接線，沒有改 mutation tool hash。
   先讓原格式的 main 收據在新 reader 下通過；再在同一候選分支用 `migrate` 生成格式遷移，
   保留原 bytes，跑 check、materialize 與原 `tests/mutate.py --check`。
   格式遷移提交若獨立成第二 PR，必須先合 reader，再合工具生成的遷移；任何提交都須原 gate 綠。
3. 共同遷移提交進 main 後，在途 PR **先遷移、再合流**（見 §2；未改過 refs 的 PR 可直接 merge main）：
   ```sh
   git fetch origin main
   git show origin/main:.github/scripts/evidence_records.py > "$RUNNER_TEMP/evidence_records.py"
   python3 -B "$RUNNER_TEMP/evidence_records.py" migrate --root .
   git add .github/evidence/mutations && git commit -m "以 main 版工具遷移本分支 legacy refs"
   git merge origin/main      # 不得以 ours／theirs 解 refs 衝突；出現衝突即停下回報
   python3 -B .github/scripts/evidence_records.py check --root .
   ```
   `$RUNNER_TEMP` 可換成任何 repo 外的暫存目錄；工具以 `--root` 讀本分支的 `tests/mutate.py` 原 judge。
   收據原件取聯集，來源正常合流。遇不同 fresh 完整 record 歧義必須停在終審，不手挑綠。
4. 每班以當下固定 main、完整 heads 和順序重新組車。前綴各留 rerun 清單與追溯。
   現階段原完整 Mutation evidence workflow 沒有改成 partial runner；
   rerun IDs 是規劃資訊，不能把幾個 partial runs 偽裝為新的完整 summary。
5. 實際讀取閉包是後續尚未實作部分：須在允許完整子程序追蹤的正式 CI 實作並驗收，
   收集 baseline build、完整 baseline oracle、mutant build、所有 attempts 與 restoration，
   supervisor 從原始 trace 獨立重建。舊證據不能事後補造 trace。
   若因此改 mutation tool hash，**在合併前**完成一次正式全量 bootstrap、原件採入與原 gate，
   不能先合併破壞 gate 再補跑。在途 PR 再接該共同 bootstrap。

目前環境實跑 `strace` 得到 `PTRACE_TRACEME`／`PTRACE_SETOPTIONS: Operation not permitted`。
已另交真 C 子程序反例證明父 Python audit 看不到其 `fopen`，因此沒有改用不完整監控續綠。
正式 collector、兩個真產品輸入新閉包合流 fresh、新 collector 的逐條撤回、完整 67 RESTORED、
正式 Mutation／Architecture／Geometry 全 CI、Windows 與產品 UI 操作仍未確認。
本片沒有 PR 或 merge，沒有調升需求帳 L2／L3／L4，也不是產品 App 交付。
