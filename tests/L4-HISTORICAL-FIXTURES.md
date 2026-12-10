# L4：由登錄推導歷史夾具

對應 issue #536 的 L4。補丁基底是
`43d7e01f98515d894cbd3a539391efcb0cc51e7c`。這是測試基礎設施改造，
不提升產品需求的 L3／L4／L5，也不取代或關閉任何產品 PR。

## 歷史集合與新增集合

歷史測試要保護當時已驗收的那一批身分、順序、計數、成本與預算。
任意新增項目不應被誤算進那一批，但必須通過目前完整登錄及原收據守門。
因此先驗目前登錄，再取固定歷史集合；不能把「所有看起來像新項目」無條件排除。

| 夾具 | 固定來源與仍保留的契約 | 推導方式 |
|---|---|---|
| native 歷史預算與成本 | `native-legacy.json`、`native-legacy-execution.json` 原 bytes；315／317／318／321／324／328 等原歷史範圍、原預算與既有具名 accounting | 七批已封存的 cohort 依原來源路徑取得；目前 registry 減不可追加的歷史集合為新增；`classify()` 必經原 `timing_profile()`，核對完整來源、收據、成本與集合。 |
| R205D canvas | 原 archive golden、P2052=28、P1162=504、原順序與零寫入斷言 | expected 由固定歷史原值建立；actual 仍經原 call site 與 `registeredBeforeTouch` 驗完整 current union。 |
| R03 canvas | 原 count／owner／order 與 R03A 自己的精確契約 | `legacyView()` 先以原 strict loader 驗全部 current fragments，再選歷史集合；不維護後加段 ID 黑名單。 |
| mutation 歷史全表 | 既有 frozen seed 的 13,985,837 bytes 與原 SHA-256、原 R17／PF6 契約、owner／bridge／judge | 從 Git 讀 immutable seed，而非 materialize 後的工作樹帳本；歷史集合完整性先驗，再作正向投影。所有 current mutants 仍跑原 anchor 檢查；duplicate、retired、equivalent 仍對全表驗。 |

兩份 native catalog 新增的 pin 釘的是基底已存在的原 bytes，防止 catalog 與
fragment 一起被改後自洽縮小歷史。mutation pin 與原
`.github/scripts/evidence_records.py` 的 `FROZEN_SEED` 完全相同。
這些 helper 不產生 count、cost、mutation 判決或正式收據。

R396／R16／R433 等固定投影、原 golden byte pin、已審 cohort 的正向
精確 expected、具名錯誤注入仍保留。掃描命中不代表可刪除那些契約。

`derived_host_registry_adversary.py` 一併接續新的 native 呼叫路徑。
它在固定離線原件中先跑完整 baseline，再只撤掉 A1 的一份成本指標，
保留原記憶體成本；原 `timing_profile()` 完全不 mock。
診斷要求 runner → `classify()` → 原 `timing_profile()` 的確切 code frames、
原 ValueError context 及原 missing/extra 內容全部相符才印出 target marker。
偽造相同文字、缺 context、在較早步驟真被拒絕都不能冒充指定紅。
目前分支的 pending／stale 仍由正式 registry gate 判定；這個隔離診斷不驗收它們。

## 守門拒絕對照

下列原 validator 均未修改。完整交付另附對應行號、原始輸出與命令。

| 原先會拒絕的情形 | 改造後的拒絕點 | 本片直接驗證 |
|---|---|---|
| 偷改歷史 native count／刪 suite／同名改標 new | `native_registry.load_registry()` 的 `R386_NATIVE_LEGACY_EXECUTION_PIN` | `test_l4_native_history.py` 的 count、remove、same-name 個案 |
| 偷改 native 歷史成本 | 原 `R386_NATIVE_ADDED_NAMED_OBSERVATION` | historical cost 個案 |
| 新 native suite 無收據或成本 | 原 `R386_NATIVE_EXACT_COST_COVERAGE`；helper 必經原 `timing_profile()` | missing receipt 個案 |
| 同名同 count 但 source／execution 不同 | 原 `R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION` | source replacement 個案 |
| 以假 row 搭配假成本字典冒充收據 | 原 validator 加 `L4_NATIVE_COSTS_MATCH_VERIFIED_REGISTRY`／exact accounting | forged in-memory row 個案 |
| 同時改歷史 catalog 與 fragment | `L4_NATIVE_HISTORY_CATALOG_PIN`／`L4_NATIVE_EXECUTION_CATALOG_PIN` | 兩份 catalog 負控制 |
| 偷改 canvas 歷史 count／刪段／同名換檔／owner | 原 `R386_CANVAS_COUNT_DRIFT`／`MISSING_FRAGMENT`／`FRAGMENT_NAME`／`OWNER` | `test_l4_canvas_history.js` strict-loader 個案 |
| 改歷史 canvas cost、archive bytes | 原 `R386_CANVAS_COST_LEGACY_OPAQUE`／`ARCHIVE_PIN` | strict-loader cost 與 archive 個案 |
| 新 canvas 段缺收據、偽造成本 | 原 `R386_CANVAS_COST_RECEIPT_REQUIRED`／`COST_RECEIPT_HASH` | 缺收據與 forged-cost 個案 |
| canvas 未登錄段、重複、錯 partition、count 漂移 | 原 `r16_canvas_extension.cjs` 完整 union 守門 | registered-union 個案 |
| 歷史 mutant 被移除、換 owner／bridge／judge／PF6 相對順序 | 歷史集合完整性加原 `R360_*`、`NATIVE_BRIDGE_IDS_EXACT`、`PF6_NATIVE_IDS_IN_DECLARATION_ORDER` | `test_l4_mutation_history.py` 精確拒絕原因負控制 |
| mutant 重複、未核可 retired／equivalent、新 anchor 無效 | 原全表檢查與 `mutate.definition_kind()` | duplicate、exemption、invalid-anchor 個案 |
| 新 mutant 未跑、同名換定義、沒有 execution receipt | 原 `mutate.evaluate_table()`／`effective_record()`／strict `exit_code()` | unrun、stale、`require_execution=True` 負控制 |
| frozen mutation seed 不在 Git／bytes 改變 | `L4_MUTATION_HISTORY_UNAVAILABLE`／`L4_MUTATION_HISTORY_BYTES_PIN` | frozen seed 負控制 |
| A1 假成本實際被接受、假造相同錯誤或在錯步驟提前紅 | `R205D_ADVERSARY_FABRICATED_COST_ACCEPTED`／`R205D_ADVERSARY_WRONG_REJECTION` | L4 canvas 的 isolation、cause/frame、early-guard 三項 |

合成 CI 資料僅存在隔離測試樹，標記 `acceptance:false`。unit mutation record
沒有正式 execution receipt，T 亦驗它在 `require_execution=True` 下仍被拒絕。

native 的離線夾具 `fixtures/l4_native_history.json` 由固定基底 Git blobs
機械產生並釘住完整 bytes；內含 753 份必要原件及 388 個明示的「只驗存在、
從不執行」占位檔。11 個受收據來源綁定的 source 保留原 bytes。
正式跑這個測試不需 Git 歷史、不 fetch；交付亦在 depth-one、無 BASE commit
的 checkout 實跑。需要重產固定測試資料時才執行：

```sh
python3 -B tests/diagnostics/l4_native_fixture_snapshot.py --root . --output /tmp/l4-native-fixture.json
```

輸出必須逐 byte 等於已提交的 snapshot。它是歷史 unit-test 輸入，
不可採入 `native-costs.d` 或當成目前分支的 census／成本收據。

## 直接重跑與撤回

依交付索引先套 T，四個新測試入口必須在具名斷言失敗；套 P 後同一份 T 全綠。
不能把 import／setup error、逾時、OS killed 或磁碟不足算成指定紅。

```sh
python3 -B tests/test_l4_native_history.py
node --test --test-reporter=spec tests/test_l4_canvas_history.js
python3 -B tests/test_l4_mutation_history.py
python3 -B tests/test_l4_fixture_inventory.py
```

各撤回執行器輸出原 stdout／stderr、精準突變 patch、結束碼與 SHA-256；
要求原版 0、撤回指定斷言 1、原 bytes 復原後 0。
輸出目錄必須是新的空目錄。mutation／canvas 撤回會暫改自己測的檔案，
使用獨立 checkout，避免和其他程序同時修改同一檔案。

```sh
python3 -B tests/diagnostics/l4_native_history_withdrawals.py --output /tmp/l4-native-withdrawals
python3 -B tests/diagnostics/l4_canvas_history_withdrawal.py --out /tmp/l4-canvas-withdrawals
python3 -B tests/diagnostics/l4_mutation_history_withdrawal.py --out /tmp/l4-mutation-withdrawals
python3 -B tests/diagnostics/l4_fixture_inventory_withdrawals.py --out /tmp/l4-inventory-withdrawals
```

原 R447／R443F 撤回亦保留並在交付中重播。原歷史方法的隔離固定資料重播，
與正式當前合流樹完整 native／browser 驗收是不同結果；完整 CI 不由本機回放取代。

## 可重算的全庫盤點

`diagnostics/l4_fixture_inventory.py` 只讀指定 Git tree，不執行被掃來源。
Python 以 AST scope，JS 以具名 function／test 區間找候選，涵蓋程式、宣告與 workflow
來源；版本化證據、release archive、vendor 不當作目前執行的測試，排除項記在 JSON。
候選仍要語意核對：固定歷史 oracle 不因出現數字或清單而變成可刪除項。

```sh
python3 -B tests/diagnostics/l4_fixture_inventory.py \
  --ref 43d7e01f98515d894cbd3a539391efcb0cc51e7c \
  --since 2026-11-02T02:40:36+08:00 \
  --until 2026-12-02T02:40:36+08:00 \
  --pr-snapshot /path/to/open-prs.json \
  --out /tmp/l4-inventory
```

PR snapshot 是 JSON array，每列至少有 `number`、完整 40 碼 `head`。
報告列檔案行號、scope、來源 hash、日期窗內可達非 merge commit 次數及原 commit
清單。函式內容與首父逐一比較，不把行號位移當改動；精確路徑、不追蹤改名。
shallow、缺 blob、缺 PR head 或歷史均明示不完整，不能把未確認記成 0。

## 正式採入仍走原流程

本片新增四個 suite：`py:test_l4_native_history`、`node:l4_canvas_history`、
`py:test_l4_mutation_history`、`py:test_l4_fixture_inventory`。
四份宣告均用 `native_registry.py --init-suite` 產生，只有 `pending-ci-census`；
沒有手填計數、成本或變更任何既有 suite 宣告。

套用端在最終分支以 `Native suite measurement` 真量測，依
`FRAGMENTED-REGISTRIES.md` 的原 `--import-suite` 流程採入原 stage。
變動既有測試來源後，需重驗其原來源綁定，特別是
`node:derived_host_presentation`；當原工具判定 stale，必須真重產。
同名、同測試數不能免掉這個步驟。mutation／architecture freshness 亦走原
workflow／evidence 工具；沒有任何本片腳本可把 pending 或 stale 直接重標成通過。

正式完整 registry、native 十二片、complete、必要 browser 與 mutation／architecture
結果仍由原 CI 決定。本片不改 `.github/`、公理層、正典閱讀器、時限、預算、
既有 golden 或既有 byte pin；不提供自動推送或合併入口。

## 接回 main 16f64b65（PR #539）

J3 亦將 canvas 的「撤回到舊扣除式 expected」負控制改為從 checkout 真實宣告
推導當時已知 ID；新增的記憶體夾具 ID 仍故意漏算。原要求失敗的測試清單、
marker、AssertionError 及 0／1／0 均不變。這避免 #533 新段造成另一個先紅，
遮住「歷史 count 被抄成 actual」的指定反證；不在撤回器追加 PR ID 清單。

合流後仍使用固定歷史集合的正向投影；`P5121`、`P4921`、`P5191`
由完整 current canvas registry 驗證，不再加入 R205D 扣除清單。
`test_unittest_runner.py` 保留 #533 的 W1、U1、X1 具名 accounting，
包括 X1 原 5／14 census 及兩項 120000 ms 成本。這些是正向精確契約，
不參與 `fragment_additions` 的推導；新集合仍只由 `classify()` 回傳。

原 `fixtures/l4_native_history.json` 與其 `25d6e1e2…` pin 保持原 bytes。
其後只在暫存測試樹套入固定 main 的
`fixtures/l4_native_main_16f64b65_overlay.json`，涵蓋 #533 的已採入
宣告、原收據及受收據綁定的原來源。overlay 由兩個固定 Git tree 的
snapshot 差異產生，`acceptance:false`，不產生或採入目前 PR 的量測證據。
在目前合流樹的四個 L4 pending suite 仍須正式量測；derived host
來源改動仍須重量，mutation freshness 仍交原裁判判定。

重產 overlay（結果必須逐 byte 相同）：

```sh
python3 -B tests/diagnostics/l4_main_fixture_overlay_snapshot.py \
  --root . --output /tmp/l4-main-overlay.json
```

原 snapshot builder 的預設 BASE 與輸出保持不變；新增 `ref` 參數只供
上述固定 main snapshot 呼叫。新增四個 native 回歸驗新 main 的完整
cohort，以及 W1 缺列、U1 順序被換、X1 census 被換時仍紅在原具名
assertion。負控制先以原 registry 驗整份 fixture，再只改 runner
收到的記憶體輸入，以便精確辨識原 assertion 是否被保留。

```sh
python3 -B tests/diagnostics/l4_main_reconnect_withdrawals.py \
  --out /tmp/l4-main-reconnect-withdrawals
```

四條具名撤回分別撤掉 overlay、W1 count accounting、U1 order accounting、
X1 exact census；每條要求原版 0、指定 assertion 紅 1、復原 0。
原 native 撤回裡的手寫新增集合只用作故意退化的反例，已包含 #533 的
W1／U1／X1，確保它紅在下一個無關新增 suite，而非漏列本次合流資料。
