# 非瀏覽器CI確定性分片（2026-11-02）

## R386 後續來源格式

完成片段遷移後，套件宣告／精確計數改讀 `suites.d/`，新成本改讀 `native-costs.d/` 與 `registry-evidence/native/`；下文四份歷史原件及其原值保留。正式 CI 分片（現為十二片，見下節 NSN）拒絕缺成本，不以歷史 scalar replay 的 1000 ms 預設替新 suite 補值。新增流程、真 CI census／成本匯入、來源到期承繼、確定性遷移及與單次建置補丁的關係見 [FRAGMENTED-REGISTRIES.md](FRAGMENTED-REGISTRIES.md)。

## NSN：六片改十二片（2026-12-10）

- 原因：時間預算 `max(片負載) + 120000 + 30000 < 1200000`（R378 原式，`test_profile_balances_measured_work`）在六片下，列車四段三以後放不下。段三 head `8488669b` 的成本集六片最重 1275.9 s（逐套包絡 1422.6 s），段五之一 `e7cae92f` 包絡 1240.3 s；整疊（列車三＋段一～段五之一）的包絡總和約 7.6–7.8 M ms，六片容量上限 6 × 1050 s。改規劃、等量測都放不下。
- 為什麼是十二不是九：整疊再加 #567 的九套（未量測，按高估每套 py 60 s／node 20 s），九片最重 1255.5 s，下界已是 1211.2 s，九片在數學上放不下；十片 1147.0 s、十一片 1076.6 s、十二片 1024.7 s。十二片在同一高估下留 175 s 餘裕。低／中估及各段單獨成本集，十二片最重都是單一最大套件加 150 s＝905.2 s，已到下界。
- 做法：片數單一來源是 `tests/native_shards.py` 的 `CI_SHARD_COUNT`（12）；workflow 的 matrix、job 名、`max-parallel`、`--shard i/N`、`--parts N` 五處由 `NativeShardCoverage._assert_ci_native_workflow` 逐一釘住，`.github/scripts/test_evidence_workflow.py` 也讀同一個常數。測試名與反證名不寫死片數（`NSN_*`）。
- 值本身另有獨立的釘：`test_partition_covers_actual_suite_registry_once` 斷言 `CI_SHARD_COUNT == 12`（`NSN_CI_SHARD_COUNT_PINNED`）。常數與 workflow 五處一起改成 13 時，上面的接線檢查全綠，只有這條紅（反證 `NSN_SHIFT_COUNT_WITH_WORKFLOW`）。改片數要連這一行一起改、一起審。
- 規劃器：envelope 退路原本只在 `count == 6` 啟用，改為 `count >= ENVELOPE_GATE_MIN_SHARDS`（6）。三片／四片的凍結回放、六片歷史回放逐片不變。
- 不變：每個 native job 35 分鐘、每片收據 `0 <= seconds < 1200`、120 s 開銷與 30 s 餘裕、coverage job 5 分鐘、反證子程序 60 秒與並行 2；所有成本收據與 `planning_upper_ms` 未動；沒有略過或停用任何測試。依據是 `決策佇列.md` 🔒 2026-11-02：拆成並行 job、不放寬時限，片數屬實作細節。
- 歷史保留：R378 的六片 native／native-complete 區塊逐字凍結為 `HISTORICAL_SIX_NATIVE_WORKFLOW`，原 R378 具名反證改打這份 fixture；六片完整覆蓋與合成六片收據測試照跑。四片 fixture 與 R348 反證不變。
- NSN 具名反證 24 組（全部 0/1/0）：回退六片、job 名、runner 分母、少最後一個 matrix 項、coverage `--parts N-1`、`max-parallel`、放寬 job 時限、allow-skip、只下載部分收據、常數改回 6、常數與 workflow 一起改成 13、CI 片數少一個 suite、envelope 退路改回只限六片、收據核對拿掉 `index in seen`，以及規劃快取的十組（見下節）。
- 重複片號：原本只拿掉 `native_shard_receipts.py` 的 `index in seen` 不會讓任何測試變紅。`_assert_synthetic_receipts` 現在把第一片收據另存成最後一片的檔名，要求以「分片身分／規劃／真實退出不符」拒絕（`NSN_DUPLICATE_SHARD_RECEIPT_IDENTITY`）。

### coverage 反證加速（5 分鐘不放寬）

- 片數變多後，反證子程序重複規劃真 registry，complete job 會超過 5 分鐘。做法是減少重複工作，不放寬時限、不提高並行、不刪反證。
- 規劃快取：`native_shards._scenario_owners` 在 `PLAN_CACHE_DIR` 有值時，把結果存成檔案給其他子程序讀。鍵包含：
  - `native_shards.py` 整檔 bytes 的 sha256（CRLF→LF）：磁碟上的任何改動（含改預設參數）一定換鍵。
  - 執行中的規劃器指紋：從 `_scenario_owners` 出發，經 `co_names`、閉包、`__defaults__`／`__kwdefaults__` 追到的函式位元碼與常數；不是模組全域的名稱改查 builtins，被換掉的內建函式照樣進指紋（Mock 則不用快取）。集合常數（frozenset）排序後才雜湊，鍵不隨各子程序的雜湊種子變。記憶體裡的撤回因此也換鍵。
  - 片數與全部成本。
- 位置：只有 `native_sharding_mutation_check.py` 設定這個目錄。它用 `plan_cache_dir(--output)`：放在系統暫存目錄（`tempfile.gettempdir()`）下、以 `--output` 路徑雜湊命名，開始時先清空，結束時由 `atexit` 刪除；不在 `--output` 底下，所以不會跟著 `native-complete-coverage` 產物上傳。runner、收據彙總、workflow 與一般測試都不設定，`PLAN_CACHE_DIR` 預設 `None`。
- 內容校驗：檔案存 `count`、`owners`、每片各情境負載 `loads`、最大負載 `peak`。讀回時要全部成立才採用，否則拒用並重算：JSON 沒有重複的套件名（重複不會被默默合併）、`owners` 恰好是這批套件、片號都在 `0..count-1`、`count` 相符、每片負載等於成員成本和、`peak` 等於這些負載的最大值。
- 殘餘風險：格式與內容都自洽、但比重算差的偽造分配會被採用。要證明「不劣於重算」就得重算一次，等於沒有快取，所以不做。可接受的理由：快取只在同一次反證內由同一份程式碼寫入，開始時清空、結束時刪除，正式分片路徑不讀；能寫這個目錄的人也能直接改反證程式。
- 守門：`_assert_plan_cache_isolation` 檢查以上行為。十組快取反證各自讓它變紅：指紋改成常數、集合常數照雜湊種子順序雜湊、檔案雜湊改成常數、指紋不看預設值、不追 builtins、只驗格式不驗內容、重複套件名被合併、開始時不清空、快取放回 `--output` 底下、正式 runner 讀快取；另外五組改規劃器的反證，被改壞的那一輪快取命中數必須是 0（`NSN_PLAN_CACHE_MUTANT_ISOLATION`），收據記下 `plan_cache_totals`。
- 收據測試：`profile_digest()` 原本在合成收據測試裡算 124 次，改成每個情境算一次再傳入。
- 量測（本機，整疊聯集規模 519 套，in-memory 補 pending／stale，同一台機器）：九片版 775.1 s（子程序合計 1516.0 s，最慢 46.5 s）；十二片加速後 206.2 s（子程序合計 393.4 s，最慢 11.8 s）。以 CI／本機比例 0.49–0.56 換算 step 約 101–115 s，加 job 其餘約 40 s，約 141–155 s，低於 200 s。分支本身 registry 規模為 177.2 s。CI 實測以合流後 job 為準。

### coverage 反證第二輪加速：同一測試只嚴格讀一次註冊表（2026-12-15）

- 原因：慢的 runner 上這個步驟跑 238 s，整個 job 4 分 47 秒，超過 5 分鐘被取消（步驟本身全綠）。子程序八成以上的時間花在 `native_registry.timing_profile()`：它每次重讀並重驗 510 份套件宣告、510 份成本與 246 份原始收據，而同一個測試方法會對同一份 checkout 連續呼叫它 5～6 次。
- 做法：只改 `tests/test_unittest_runner.py` 的三個測試，把「同一測試內、中間沒有任何東西會改到註冊表」的重複讀取改成讀一次再傳入。這是歷史回放原本就在用的 `measured_profiles` 注入，也是上一輪對 `profile_digest()` 的同一做法。
  - `test_partition_covers_actual_suite_registry_once`：`added_suite_costs()` 讀一次，四個片數的規劃與結尾的成本斷言共用。5 次 → 1 次。
  - `test_profile_balances_measured_work`：`added_suite_costs()` 讀一次，`timing_weights()`、`measured_profiles()` 與 CI 片數規劃共用。5 次 → 1 次。
  - `test_added_suite_provenance_rejects_named_mutations`：三個「只改一份 legacy 來源」的負向檢查，共用測試自己那次 `source_digest()`。6 次 → 3 次。
- 前提：測試方法執行期間，checkout 的檔案與會影響這些讀取的 patch 都不變。反證子程序的撤回都在測試開始前裝好、只改記憶體；這三個測試自己只寫暫存目錄，`native_registry` 也不讀 `native_shards.ADDED_*`。之後若在這些測試中途加入會改註冊表內容的步驟，要在那一步之後重新讀取。
- 不變：92 組具名反證、276 個子程序、每組各自的 baseline／withdrawn／restored、60 秒上限、並行 2、5 分鐘與 35 分鐘；規劃器、`native_registry.py`、規劃快取與所有斷言都沒動。`timing_weights()`、`measured_profiles()` 仍自己讀取並驗證 `native_shard_timings.json`。
- 驗證：固定 `PYTHONHASHSEED=0`，改前改後各跑一次完整反證。276 個子程序的退出碼、`failure_ids`、`failure_markers`、失敗訊息與 traceback（行號與暫存目錄名正規化後）逐一相同；規劃快取命中 1061、未命中 39 也相同。
- 量測（本機，同一台機器交錯執行，各三次）：改前 328～333 s（子程序合計 630～646 s），改後 158～178 s（合計 302～338 s）。CI 尚未實測。

## 2026-12-05 收緊 7 個未釘值的 ci-report 上限

PR #540 的 native 1/6 跑了 1214 秒（建置加執行），`native_shard_receipts.py` 的 `<1200` 檢查因此拒收。

原因有兩層：

- `py:test_geo318_reading_a_oracle` 與 `py:test_gdi_contract` 的 `historical-timings` 成本已經失真。模型分別是 0.8 s 與 0.2 s，2026-12-02 到 12-05 的 CI 實測是 101–151 s 與 50–71 s。main 的分配把兩者和 `py:test_geo261_timber_capacity_host`（實測 404–656 s）放在同一片。
- 那份分配走的是 envelope 退路：scenario 計畫裡有一片的 envelope 達 1065 s，超過 1050 s，才退回 envelope 貪婪法。

歷史成本不可改寫（`R386_NATIVE_NO_REWRITE_HISTORICAL_UNIVERSE`）。8 個值為 120 s 的佔位上限都被 `tests/test_unittest_runner.py` 釘住，改它們會讓 bridge 突變紀錄過期。

本次只收緊沒有被測試釘值的 `ci-report` 上限。規則是取以下三者的最大值，再進位到 5 s：

- 同期 CI 最大值 × 1.25
- 收據秒數 + 1 s
- 5 s

| suite | 收據秒 | CI 次數 | CI 最大秒 | 舊上限 s | 新上限 s |
| --- | --- | --- | --- | --- | --- |
| `py:test_builder_token_owners` | 135.96 | 17 | 145.6 | 200 | 185 |
| `py:test_panel_fill_builder` | 41.76 | 19 | 52.8 | 80 | 70 |
| `py:test_source_timber_schedule` | 8.38 | 19 | 8.8 | 30 | 15 |
| `py:test_w1_derived_host_projection` | 3.62 | 19 | 7.1 | 30 | 10 |
| `node:source_schedule_app` | 0.13 | 18 | 0.2 | 10 | 5 |
| `node:source_timber_schedule` | 0.14 | 19 | 0.2 | 10 | 5 |
| `node:w1_skeleton_presentation` | 0.13 | 18 | 0.1 | 10 | 5 |

改後每片 envelope 都低於 1050 s，planner 保留 scenario 計畫，三個重 suite 分在 1、2、4 片。下列項目都沒變：來源原件、`source_sha256`、收據條件（`seconds*1000 < upper < 1200000`）、planner 程式碼、六片、35 分鐘、`<1200`。

這是重新平衡，不是根治。新增 suite 的 PR 會重新洗牌，兩個失真的歷史成本仍可能和重 suite 同片。要根治，得讓真 CI 收據只能「調高」歷史成本：這要改 planner 程式碼（突變裁判雜湊範圍），再由維護方跑 `Native suite measurement` 並匯入收據。

餘裕很薄：改後第 5 片的 scenario envelope 是 1049.905 s，離 1050 s 只差 95 ms。根因沒修：`historical-timings` 仍把 `py:test_geo318_reading_a_oracle` 記成 0.8 s、`py:test_gdi_contract` 記成 0.2 s。

### 這 7 個值是手改，不是重新匯入

[FRAGMENTED-REGISTRIES.md](FRAGMENTED-REGISTRIES.md)「首次計數與成本」第 5 步要求 stage 原樣採入、不手改任何 byte。這 7 個成本檔是事後手改 `planning_upper_ms`，沒有重跑 `--import-suite`。

不重新線上匯入的理由：

- 線上重抓會拿到新的 API JSON。2026-12-05 查，7 個中有 6 個的 run attempt JSON 的 `pull_requests` 已經變了。來源 bytes 和 `source_sha256` 會跟著變，成本指標會改指向一份新原件，結果不是逐位元組相同。
- `py:test_builder_token_owners`、`py:test_panel_fill_builder` 的 artifact 在 2026-12-06 05:03–05:06 UTC 到期。

等價性證據：

- `import_ci_cost` 唯一由呼叫者選的值是 `planning_upper_ms`（`native_registry.py` 的 docstring）。`source_sha256` 只雜湊來源原件，不涵蓋這個值。
- 把來源原件裡存的 API JSON 和 ZIP 當成 fetch，重播 `import_ci_cost`，用新上限匯入空 stage：7 個成本檔和 7 個來源檔都與 repo 逐位元組相同。
- 用舊上限重播，7 個成本檔都不同。上限不大於收據秒數時（例如 builder 給 135000）會被 `R386_NATIVE_CI_OBSERVED_COST_AND_MARGIN` 拒絕。
- `registry_migrate.py check --trusted-base <main 完整 SHA> --self-test` 與 `evidence_records.py plan`（stale 0）都過。

離線重播指令（在 checkout 根目錄執行，只寫暫存目錄，不改 repo）：

```bash
python3 -I - "$PWD" <<'PY'
import base64, json, sys, tempfile
from pathlib import Path
root = Path(sys.argv[1]); sys.path.insert(0, str(root / 'tests'))
import native_registry as nr
uppers = {'py:test_builder_token_owners': 185000, 'py:test_panel_fill_builder': 70000,
          'py:test_source_timber_schedule': 15000, 'py:test_w1_derived_host_projection': 10000,
          'node:source_schedule_app': 5000, 'node:source_timber_schedule': 5000,
          'node:w1_skeleton_presentation': 5000}
bad = 0
for name, upper in uppers.items():
    cost = json.loads((root / 'tests/native-costs.d' / (nr.key(name) + '.json')).read_text())
    src = json.loads((root / 'tests/registry-evidence/native' / (cost['source_sha256'] + '.json')).read_text())
    o, rep = src['api_originals'], src['report']
    run, job, art = src['run']['id'], src['job']['id'], src['artifact']['id']
    table = {'/actions/jobs/%d' % job: o['job'].encode(), '/actions/artifacts/%d' % art: o['artifact'].encode(),
             '/actions/artifacts/%d/zip' % art: base64.b64decode(src['archive_base64']),
             '/actions/runs/%d/attempts/%s' % (run, rep['ci_run_attempt']): o['run'].encode(),
             '/git/commits/' + rep['commit_sha']: o['checkout'].encode()}
    with tempfile.TemporaryDirectory() as stage:
        for f in nr.import_ci_cost(root, stage, name=name, run_id=run, job_id=job, artifact_id=art,
                                   member=src['member'], planning_upper_ms=upper, fetch=table.__getitem__):
            same = (Path(stage) / f['path']).read_bytes() == (root / f['path']).read_bytes()
            bad += not same
            print('SAME' if same else 'DIFF', f['path'])
sys.exit(bad)
PY
```

預期 14 行 `SAME`、exit 0。這個重播只在 suite 來源與 execution 沒變時成立；變了會先被 `R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION` 拒絕。

需要維護方：合併前在 PR 明示接受這 7 個手改值。

## R03 新 suite 的獨立工作樹量測（基底 fa83e6ad）

R03 本片的完整基底是 `fa83e6ad8444c569b9f2f5e91f2de9a5622a92cb`。新增
`py:test_framing_template`、`node:framing_recipe_project_store`、
`node:framing_template_session`、`node:framing_template_browser_scope`，全部獨立列入 registry／expected 與六片聯集；
不併入舊 Node aggregate，也不改歷史 315 套實跑、317／318 套回歸或原 main 的 324 套宇宙。

這四套在交付補丁時還沒有 GitHub job。`native_shard_added_evidence_r03.json` 因此使用
獨立 `native-shard-workspace-suite-evidence/2`，明寫 `kind: workspace`；不偽造
`source_run`、job、artifact id 或 head commit。三份原 GitHub `/1` 來源與它們的嚴格驗證
完全保留。工作樹原件由下列指令機械產生：

```sh
python3 -B tests/generate_r03_shard_costs.py --base fa83e6ad8444c569b9f2f5e91f2de9a5622a92cb --build
```

產生器只跑正式 registry 的四個新 child，透過原 `run_all.run_suite` 取得真退出碼、
發現數、通過／失敗／skip 與單調時鐘耗時。所有列均須通過，量測前後來源與原生二進位
指紋必須相同，才發布成本資料。來源清單保留完整 native 編譯閉包、測試與 runner、
oracle／golden、JS owner／動態讀取 fixture 的 raw bytes／SHA-256，以及 bridge 原件
SHA-256、編譯命令與來源指紋。每列原 stdout 和原 runner row 留在
`tests/native_shard_evidence/r03/`；這些是產生器原件，勿手填或修收據。
真 HTTP 的 runtime 來源由正式 `runtime_version.source_files` 列舉，包含公理層、
app／template 模組與明列的公開附件；同樣納入量測前後比對，並未修改這些原件。
Python child 的 stdout 可以原樣為空，但該原件必須存在且 hash 相符；另保留並交叉核對
`_unittest_runner` 直接產生的原 JSON 與原 `.unittest.log`，不以二次摘要替代原始發現數。

收據同時記 CPU 型號、`nproc`、cgroup `cpu.max`、作業系統及 Python／Node 版本。
量到的 `seconds` 與 `planning_upper_ms` 分欄：規劃值至少為實測三倍向上取整秒再加一秒，
原生最低 60 秒，Node 最低 5 秒。這些是保守排程權重，沒有改任何 child timeout 或正式
CI 收據 1200 秒上限，也不是對所有 CPU／配額組合的保證。

新增來源 validator 逐一拒絕：缺來源／stdout、原件 hash 不符、來源閉包或 native
fingerprint 不符、失敗 child、布林退出碼、非有限耗時、假計數、未留餘裕、重複 suite、
原 row 不符與把本機來源改稱 GitHub。現有 `profile_digest()` 同時綁定新頂層資料、
來源清單、逐列原 stdout／JSON；分片彙總使用的指紋不會漏掉這份來源。

現行 default coverage 反證保留原 41 個具名撤回及起始覆蓋三步，共 126 個 child；
每個 child 的 60 秒上限、兩個 workers 與 workflow 五分鐘上限均不變。本片的額外
19 組具名反證獨立執行，不暗加到該 job 的既有時間預算：

```sh
python3 -B tests/native_sharding_mutation_check.py --r03 --output /tmp/r03-native-sharding-proof
```

每個新反證使用實際 `test_unittest_runner` 方法，分別跑正常／單點撤回／還原，要求
0／1／0、指定 AssertionError、0 errors／0 skips；來源 pin、stdout、count、原生來源、
原 row、runner 欄位、來源種類、跨來源重複、expected、成本聯集與 digest 各有指定 marker。
另以兩組撤回守住原 main 的 324 套精確集合，以及原 600000／650000 毫秒三片相對權重
回歸的歷史宇宙；不降低新 suite 成本以把新工作量塞入該舊規劃。
嚴格 validator 的所有負例也在新增的 `test_r03_workspace_cost_provenance` 中，由正常
native suite 跑，不因完整 0／1／0 另有指令而略過正式 CI 守門。

容量修訂只消除分配器 score 的重複 Python 列舉：兩片的 load vector 直接相加，
多片使用 `chain.from_iterable`，仍以相同的 `tuple(sorted(..., reverse=True))`
比較全部值。回傳型別、ties、嚴格 `<`、候選遍歷順序、交換次數與 break 邊界不變。
沒有快取來源或驗證結果，每次原件／來源／指紋檢查照跑；所有既有 41 組及新增 19 組
具名撤回保留。等價性另以舊／新 score 逐值對照和歷史 317／318／324、現行 328
套的完整 assignment 對照證明，不能用此純計算證據冒稱正式 CI job 已完成。

這份本機量測只補足新 suite 的排程成本來源。正式容量仍須由採用後同一最新 head 的
十二片原收據、native complete coverage 與其餘必要 checks 判定。若未取得正式 CI，
回報必須明寫未驗；不能用本表或本機 0／1／0 宣稱 Geometry 已綠。

以下保留各歷史版本的原紀錄與當時範圍，不能把舊計數當成當前 registry。

## 原配置與歷史證據

目前配置為十二個native矩陣job（NSN，片數見 `native_shards.CI_SHARD_COUNT`；下文「六片」各段是當時的歷史紀錄），每個`timeout-minutes: 35`保持，各片收據仍須嚴格小於1200秒。2026-11-02依P-186授權建立的三片為歷史安排；R348在2026-11-12的慢runner收據超時後，先改為下方的完整三輪／四片規劃；後續保留#378完整第四輪，並合流R380兩套、R379三套、R396四套獨立來源；六片時期的最後配置見本文末節（現行十二片見上方 NSN 節），正式CI驗收另核對。原始main `405f8c5e1a637a16cbe47470faf5ae1fa02b8676` 的[GitHub native job](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/40185639126/job/124015759512)量測繼續保留；不延長期限、不豁免失敗。

`native_shard_timings.json`保留完整來源SHA／run／job／原log SHA256及原main的224個suite實測毫秒；這224筆是上述main來源的量測，不改造為其他分支的套件數。初版按耗時遞減、名稱破同分，指派至目前累計最小的片（再以片號破同分）；此規則仍供明確傳入`weights`的呼叫使用。正式預設沿用R348情境分配器及R379等價計分修正，輸入完整四輪量測與R380／R379／R396共九套獨立觀測上界。片內保留原完整runner的順序；未量測新suite仍用1000ms且必分到某片，但當前預算測試要求量測集合完整覆蓋registry，新增套件須同步補齊量測。配置不依本機cache、即時耗時、亂數或Python hash seed。

```sh
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
  python3 tests/run_all.py --build --shard $i/12 --report /tmp/native/shard-$i.json
done
python3 tests/native_shard_receipts.py --input /tmp/native --parts 12 --output /tmp/native-complete.json
```

上述十二個runner命令由不同GitHub job執行。單一片只代表該片，不能獨自宣稱完整驗收。`native complete coverage`下載十二份原始收據，核對同一完整checkout SHA、耗時表／expected雜湊、計畫與實跑套件清單；每列必實跑、無fail／crash／環境問題、數量等於原expected、計數守恆。各片suite聯集必須等於原完整registry，且彼此不重疊。十二份收據缺一、重複、漏列、來源不同、片內耗時達20分鐘均拒絕。GitHub各job由setup至complete的時間另外直接由Actions API核對，不把suite時間冒稱全部job時間。

分片本身保留各checkout拆分前的完整suite清單，不增減suite。224個suite及「只有runner案例1改12」是原main基底的實測範例；其他PR以各自完整registry／expected及全部分片實跑聯集為準，不能固定宣稱224個。R396與R379本次合流的`py:test_unittest_runner`整檔實跑為17項，expected由指定main的15更新為17；下方13／14項等記錄屬各自歷史版本；各分支另有自身功能與驗證案例的expected變動，仍須逐項通過原嚴格數量核對。`check_registry`仍在每片執行；selected suite逐列嚴格比數量，另以完整universe檢查expected中已不存在的suite。`mutation:check`保留原套件、原指令、原退出碼及嚴格度，恰在某一片執行；不因分片跳過它。

每列另保留真實子程序`process_exit_code`，彙總必須收到整數0；缺失、布林、非0、未啟動或逾時的空值均拒絕。帳本inventory沿用原本的零斷言計數，不能偽造為一個通過斷言；其餘僅退出碼腳本保留原通過計數1。負控制同時驗證原runner記錄真實退出碼與彙總拒收偽綠列。這項修正來自首輪真CI彙總誤拒inventory的實際紅燈；不是放寬原mutation檢查。

```sh
python3 tests/native_sharding_mutation_check.py --output /tmp/native-sharding-proof
```

此GitHub CI反證使用同一支真實`test_partition_covers_actual_suite_registry_once`：基準exit0；只從其中一片拿掉一個suite，必須以該測試的正常AssertionError紅exit1（非error／skip／timeout）；恢復後exit0。原始0／1／0、移除的suite與stderr均上傳artifact。

`--shard`拒絕與`--only`／`--extra-py`／`--simulate-missing`混用，也不能更新expected。原`--allow-skip`的人工用途及具名允許清單不變；CI不設它，彙總只接受原允許skip。

本機單元測試與具名反證可驗接線、來源、聯集與裁判嚴格度；合成收據只用於validator測試，不能冒稱實跑。正式容量與全量驗收仍以GitHub Actions原收據為準。bridge突變裁判另涵蓋`tests/*.py`、`tests/*.c`、`tests/fixtures/**/*.scene`與根目錄場景；這些來源改變會使舊收據過期，必須由GitHub真重產完整帳本並保留原strict check，不手改hash或當成環境豁免。

## R378容量後續：四輪來源與317套六片配置（基底f3ee80cf）

本片獨立於#378產品修正，before固定`f3ee80cf07a548089bfe705e50c93fc7632d8720`。原三輪`measured_runs`的945筆、來源、失敗狀態與原224筆權重全部保留；`native_shard_added_evidence.json`完全不變。新增第四輪來自[#378 run 43271258668](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43271258668)，PR head `17842571811d5af74bd8f4caac7c20f28ca2b056`、實際checkout `3b9678f4dafd80c3c5f680b5cc56fb4cde30eeb9`，是跨PR觀測，不能標成main的實跑。四份原ZIP重新下載並逐一核對SHA-256，profile逐套毫秒由`round(row.seconds * 1000)`生成；完整job/artifact URL與ZIP/JSON雜湊寫入同一profile。

| 來源片 | source job | artifact | 原receipt seconds | 原套數 |
| --- | --- | --- | ---: | ---: |
| 1/4 | 131368074344 | 13968469446 | 874.314958249 | 51 |
| 2/4 | 131368074007 | 13969622666 | 1226.295112309 | 87 |
| 3/4 | 131368074243 | 13968288670 | 624.795111106 | 89 |
| 4/4 | 131368073555 | 13969218634 | 1040.761293962 | 88 |

第四輪仍是315套。#380的`py:test_panel_fill_grid_source`與`node:panel_fill_grid_read_compat`繼續使用其獨立來源的65000/2000ms規劃上界，只在讀取時合併為現行317套，不補進任何歷史實跑。`native_shards.py`的現行多起點、有界交換演算法完全不改，也不特判H7名稱或拆suite。相同registry、profile與片數會得到相同規劃，片內仍保留完整runner原順序。

六片套數為**1／59／71／62／61／63**，精確聯集317且零重疊；第一片只有H7是成本規劃的結果，不是略過其他suite。以下是整數毫秒回放模型，已加上#380兩套獨立規劃上界，**不是六片正式執行收據**：

| 觀測情境 + #380上界 | 片1秒 | 片2秒 | 片3秒 | 片4秒 | 片5秒 | 片6秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 43162989157 | 348.065 | 470.818 | 571.970 | 563.993 | 533.077 | 570.271 |
| 43150038015 | 688.444 | 385.559 | 553.401 | 565.140 | 470.592 | 481.188 |
| 43177620127 | 755.187 | 461.389 | 531.007 | 543.244 | 521.208 | 505.171 |
| 43271258668 | 701.108 | 572.200 | 572.200 | 572.199 | 572.200 | 572.199 |
| 每套四輪最大值 | 755.187 | 616.862 | 669.773 | 635.983 | 664.625 | 645.380 |
| 上列 +120秒開銷 +30秒餘裕 | 905.187 | 766.862 | 819.773 | 785.983 | 814.625 | 795.380 |

原35分鐘native job期限、coverage job五分鐘期限、每片真收據`0 <= seconds < 1200`、原120秒開銷及30秒規劃餘裕都不變。相同四輪/317套若仍用四片，最差逐套包絡加150秒為1218.460秒，正常AssertionError拒收；六片最差為905.187秒，規劃餘裕294.813秒。這仍不保證任意更慢CPU；H7單項時間不能靠增加分片縮短。

### 紅綠與具名反證的範圍

先只套新增來源與測試，保留四片workflow：原13項出現兩個正常AssertionError，分別是缺第五/第六片接線，以及上述1218.460秒預算。再改六片matrix/job名/runner分母/coverage parts後，13/13通過，expected與golden完全不改。

歷史三片的原`+100000+30000 <1200000`與四片的原`+120000+30000 <1200000`全部保留。四片workflow測試fixture逐字取自本before的native及native-complete兩區塊；原R348/R380共15組具名反證繼續驗各自歷史斷言，不把歷史kill稱為六片效能證據。另增15組R378具名反證：回退四片、錯job名/runner分母/coverage parts/max-parallel、漏第五/第六matrix項、放寬job時限、allow-skip、六片少一suite、刪第四輪/改來源/壓低時間、收據上限放寬與把`<1200`改為`<=1200`。每組都獨立產出真實baseline/mutant/restored的0/1/0、原stderr與指定正常AssertionError，error/skip/timeout不能算kill。

新增的合成六片收據測試實際呼叫原`native_shard_receipts.main()`，驗第五/第六片缺失必拒、1200秒及非有限/負值必拒、1199.999秒通過；這是validator邊界測試，不是容量實測。反證只修改各子程序的記憶體，不改checkout；最多兩個獨立proof子程序並行，每組三次執行仍循序，保留原每個子程序60秒與coverage job五分鐘期限。

### 合入前仍需的正式證據

本補丁不推程式碼、不觸發或冒稱正式六片CI。套用並採入由ME真產生的新帳本後，仍須檢查同一最新head及test merge checkout的六份native原收據、native complete coverage、全部browser/canvas job與其coverage；`mutation:check`仍保留原執行與嚴格度。若repo保護已要求舊四片名稱，需由有管理權限的人把四個`native (i/4)`換成六個`native (i/6)`，其他required contexts全保留；現行管理設定未確認，本補丁不改它。一般workflow job數由13變為15，不代表自動改了required checks。

## R06 分支的同一基礎設施

R06 以 `bf178770a0e10e996014ec0b6487e186db561c7f` 的純 CI 差異三向套用，保留 R06 新增的兩個 Python suite，第一次以 5ed 交付時為 226 套。完整 [Actions run 41335411500](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/41335411500) 的三份原始收據為 75／76／75 套，聯集精確等於 226、全部 ran、無重疊；記錄的 suite 時間為 727.680／730.221／427.026 秒。這次仍有真實回歸與舊 mutation ledger stale，不能當作驗收綠燈。

依該完整 census，只補上新 suite 的實際發現數 48／7，以及 Node aggregate 737→753；其餘原數量不變。Node 22 的 `node:test` 非隔離 run 沒有套用本 adapter 所需的名稱篩選，嚴格控制正確回報完整性錯誤；native CI 與 R06 專項一致明確選 Node 24，保留同一篩選、精確 test stream 與負控制，不把全部測試的錯誤當成指定案例的 kill。

## 合入已批准主線後的 R06 來源（2026-11-02）

使用者續授權正常合入主線 `8f82b207e87c086705a1d8b7a00e2f215c07cbcf`，保留原 R06 與主線歷史。核心、產品 JS 與測試 Python 凍結來源為 `0c56690b46747fbc6e460b677b92acb401cfa4de`；主線新增六個 suite，R06 的兩套仍保留。

[同來源完整 census run 41361134169](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/41361134169) 的三份原始收據為 77／78／77 套，聯集精確 232，無重疊、漏列或多列，全部實跑；三份 registry／expected 問題均空。套件時間依序為 790.129615／817.702027／584.680204 秒，Actions 完整 job 時間為 876／899／649 秒，兩種時間分開記錄，皆低於20分鐘。沿用原耗時表與新套件1000ms預設權重，沒有延長35分鐘期限。

原生 R06 48／48、裁判 7／7、分片守門 12／12、Node 753／753 全部通過，四套均無 skip。全量 counted 為 5411＝5410 pass＋原具名 Windows GDI 允許 skip 1；不能宣稱全量無 skip。該次唯一紅列是舊帳本 `mutation:check` 真退出碼1：123筆中120 stale、3 retired，其他231列真子程序退出碼均整數0。原分片刪除 `c:integrity` 的正常 AssertionError 反證仍為0／1／0，彙總也正確拒收紅列。這是來源合併後的完整 census，不能當成最後驗收綠燈；新來源帳本與最後完整 CI 另依 PR 收據核對。

## R348歷史：兩輪315套／三片規劃（2026-11-12，已被慢runner反證）

本節保留原方案、來源與當時模型；正式安排由下一節四片方案取代，不將歷史回放視為最終通過。

基底`6c41bd14f4cab19ace45ae4d55bbf86256455cb7`的420000ms補充權重，只把H7與reader分開；兩片真收據仍超時。新`measured_runs`從六份原始`native-shard-*`收據生成，保留每一輪獨立的315套成本；每筆為`round(row.seconds * 1000)`，630筆逐項符合PR留言6816253268。頂層224筆歷史資料、來源欄位及原`supplemental`原樣保留，沒有把420000冒稱H7實測。兩輪來源如下（job依片1／2／3）：

| Run | PR head | 實際checkout | Source jobs |
|---|---|---|---|
| [43162989157](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43162989157) | `6c41bd14f4cab19ace45ae4d55bbf86256455cb7` | `66aad332b3833db916fd0717f52e045450d1f0a5` | 130998274222／130998274260／130998273909 |
| [43150038015](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43150038015) | `8239dbf195a09506e6429f38229e134bbd846909` | `4ec020d8236385b617d98463473523c22a5cde10` | 130956793594／130956793236／130956793618 |

每片資料另外帶完整job／artifact連結、原ZIP與JSON SHA-256、原收據`seconds`及`exit_code`。43162989157片2原`exit_code=1`（mutation freshness）照錄；耗時可用於規劃，不表示該次驗收通過。`profile_digest()`仍雜湊同一份完整JSON，涵蓋新增來源與成本，不另開未被收據綁定的配置檔。

預設規劃以每套的兩輪成本向量工作：依最大觀測值遞減、名稱打破平手；逐套選加入後「該片各輪累計的最大值」最小的片，平手依各輪累計總和及片號。接著只做一次有界交換掃描：片對依`i < j`、名稱依字典序，交換必須讓全部片／情境的累計值降冪tuple嚴格下降；每個左側套件找到第一個改善交換即繼續下一套。不用亂數、不反覆搜尋至收斂，不平均掉不同runner的成本差異。最後按原registry順序輸出，完整聯集與不重疊守門不變。

對本次315套產生99／108／108套；以下是**以原JSON浮點成本回放同一配置**，不是新head的實際CI收據：

| Run | 片1套件秒數 | 片2套件秒數 | 片3套件秒數 | 加100秒後最大值 |
|---|---:|---:|---:|---:|
| 43162989157 | 854.940 | 1068.132 | 1068.127 | 1168.132 |
| 43150038015 | 1066.979 | 968.505 | 1041.845 | 1166.979 |

原六片最大「收據秒數－套件秒數」為92.194565秒（向上顯示）；規劃另預留100秒，再要求至少30秒餘裕。因此預算測試逐輪驗`max(suite_ms) + 100000 + 30000 < 1200000`，本次最大1198.131秒（整數毫秒表）通過。100／30是規劃預留，不能寫成實測。收據計時包含建置及runner成本；GitHub整個job的checkout／setup／upload則另計，35分鐘上限未改。

原`<600000`歷史profile與`<650000`補充相對權重assertion保留，後者明確回放原224筆加420000的配置；正式預設另由上面的兩輪真成本預算驗收，仍驗H7與reader分離。新增assertion併入原method，`py:test_unittest_runner`仍12項、expected未改。

`native_sharding_mutation_check.py`除原刪一套件反證外，新增兩組正常AssertionError的0／1／0，全部由現有coverage job執行並保留原始log：

- `R348_REVERT_MEASURED_PROFILE`：只撤回預設路由為歷史224筆加420000，完整量測與裁判不動，預算回到1384.929秒而紅。
- `R348_REMOVE_SCENARIO_SWAP`：只拿掉交換掃描，完整兩輪及greedy保留，預算回到1213.442秒而紅；還原為1198.131秒綠。不能用KeyError、timeout或skip代替kill。

限制：本方案涵蓋兩個完整觀測情境，**不保證任意逐套最慢值混搭**。逐套取兩輪最大值的總套件成本3463.371118秒，加三片各100秒等於3763.371118秒，已超過三片3600秒總預算。把舊輪H7單點改成713秒的敏感度為片1加100後1191.536秒；把同樣713秒混入新輪則片1為1319.874秒，不通過。整批成本再乘1.7亦不通過，不能據此宣稱任意慢CPU已獲保證。

上述三片當時仍須由exact head原收據各`seconds < 1200`裁決，後來的d7515daf正式收據未通過；不能以模型或ME採入解除超時。

## R348歷史：保留完整來源，四片驗收（基底f10c4791）

固定基底`f10c4791ee5adfa5d645caea784410b1afa3b060`。原兩輪`measured_runs`的全部630筆、來源與失敗狀態原樣保留，另追加[43177620127](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43177620127)完整315筆；不是退回20套樣本。最新PR head為`d7515dafd8933ca2d0d071184d1884031038333f`，真checkout為`ec80875d0723768b90166691d3119ed7b25984de`，三個source jobs依序為131045589092／131045588729／131045589006。原ZIP／JSON SHA-256、artifact／job URL、receipt seconds／exit均寫入同一profile，毫秒仍為`round(row.seconds * 1000)`。完整profile由既有`profile_digest()`綁定。

最新原收據為1406.750756／1132.062105／944.636343秒；片1的99套合計1291.186713秒，開銷115.564043秒。H7為755.187043秒、10/10通過，原mutation freshness的exit=1照錄。採入ME不能改變這份超時收據。f10c4791相對d7515daf只改原樣ME及兩份架構產物，分片來源相同；歷史執行不重標為f10c4791。

`native_shards.py`不需修改：原情境規劃器已接受任意有效片數及至少兩輪完整資料。以完整三輪規劃四片為51／87／89／88套，聯集315、零重疊，片內維持原registry順序。下表均為逐套整數毫秒模型的回放，不是四片新head的正式執行：

| 原始Run | 片1套件秒數 | 片2套件秒數 | 片3套件秒數 | 片4套件秒數 |
|---|---:|---:|---:|---:|
| 43162989157 | 455.303 | 845.592 | 845.150 | 845.149 |
| 43150038015 | 787.753 | 751.737 | 798.970 | 738.864 |
| 43177620127（d7515daf） | 845.583 | 809.795 | 819.060 | 775.768 |

新守門同時驗每個完整觀測情境，及每套取三輪最大值的更保守組合。開銷預留由100增為120秒（已觀測最大115.564秒上取整），原30秒規劃餘裕保留，總限制仍是嚴格小於1200秒；這使守門更嚴，不是增加時限。

| 每套取三輪最大值 | 片1 | 片2 | 片3 | 片4 |
|---|---:|---:|---:|---:|
| 套件秒數 | 862.898 | 912.666 | 898.140 | 907.489 |
| 加120秒開銷＋30秒餘裕 | 1012.898 | 1062.666 | 1048.140 | 1057.489 |

全部套件再乘1.7的敏感度如下，公式為`套件合計 * 1.7 + 120`；若120秒也乘1.7，每格再加84秒。這個壓力情境不通過，不能宣稱四片保證任意慢CPU：

| 原始Run | 片1預估秒數 | 片2預估秒數 | 片3預估秒數 | 片4預估秒數 |
|---|---:|---:|---:|---:|
| 43162989157 | 894.0151 | 1557.5064 | 1556.7550 | 1556.7533 |
| 43150038015 | 1459.1801 | 1397.9529 | 1478.2490 | 1376.0688 |
| 43177620127（d7515daf） | 1557.4911 | 1496.6515 | 1512.4020 | 1438.8056 |

這不是再調權重就能保證的情境：最新總成本3250.206秒，`3250.206 * 1.7 / 4 + 120 = 1501.33755`已是四片最大值的理論下界；H7單套755.187043秒乘1.7亦已1283.817973秒。後續n²依賴記帳效能另案設計，不在本補丁改K來源圖。四片仍須正式收據通過才可收尾，不能以分片取代產品測試。

### 回歸與具名反證

新增assertion併入原method，`py:test_unittest_runner`仍12項，expected與golden不變。先只採T（完整量測＋測試），保留原三片workflow：覆蓋接線及預算兩個正常AssertionError紅；再採P四片workflow後應全綠。原`<600000`／`<650000`、兩輪三片`+100000+30000 <1200000`保持；舊兩輪內容及新輪內容另固定canonical SHA-256，防止來源被重標或時間被降低。

原`R348_REVERT_MEASURED_PROFILE`與`R348_REMOVE_SCENARIO_SWAP`繼續以原兩輪／三片歷史回放殺死。新四片移除swap的模型仍可低於1200，因此不把歷史kill冒稱四片性能證據。新增具名撤回驗三片回退、native job名稱、runner分母、漏第四matrix項、coverage parts、35分鐘放寬、來源刪改及只在四片漏一套。每組均要求真0／1／0、指定assertion、0 error／0 skip，不以異常或逾時算kill。全由既有native coverage job執行及上傳，不手改mutation ledger。

### Repo端required checks

一般CI改為13個job，不代表repo目前已設定13個required contexts；GitHub是按名稱設定，沒有「12改13」數字欄位。2026-11-12讀取rulesets為空清單；classic branch protection因連接器403未讀得，現行required清單未確認。補丁不修改repo管理設定。

等grokbot FF推送後正式PR CI成功產生新名稱，再由具管理規則權限的人操作：

1. 開[Branches設定](https://github.com/ZhiQiYang/geometry-axiom/settings/branches)，找到適用main的Branch protection rule，按Edit。
2. 在Require status checks to pass before merging中，同次編輯移除`native (1/3)`、`native (2/3)`、`native (3/3)`，加入`native (1/4)`、`native (2/4)`、`native (3/4)`、`native (4/4)`。
3. 保留`native complete coverage`、`browser (canvas) complete coverage`、`browser (canvas 1/2)`、`browser (canvas 2/2)`、`browser (timber)`、`browser (space)`、`browser (grid)`、`browser (assembly)`、`browser (documents)`及其他既有要求；若原12項全required，替換後就是13項。保留原來源App及分支更新等設定，按Save changes。
4. 如果實際使用[Rulesets](https://github.com/ZhiQiYang/geometry-axiom/settings/rules)，到Settings的Rules／Rulesets，編輯適用main的啟用規則，在required status checks清單做相同替換並Save changes；若兩種保護同時存在，所有適用規則都要核對。
5. 回PR最新head／GitHub test merge commit檢查13項結果與四份原收據，確認沒有舊`/3`名稱繼續等待。不刪coverage或停用保護以繞過等待。

## R380 新套件的獨立登錄與有界規劃（2026-11-12）

本次新增兩套測試，原三份 `measured_runs` 各自仍是 315 套，原檔及 canonical SHA-256 不變。`native_shard_added_evidence.json` 獨立保存新增套件的來源與規劃上界；讀取時才合併成目前的 317 套 registry，不把新增成本寫成歷史實測。`profile_digest()` 同時涵蓋原 profile 與此追加證據的 LF bytes。

來源是 [run 43231596387](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43231596387) 的 [native 2/4 job 131228034964](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43231596387/job/131228034964)，source head `a4ea8327bd4a7c0b4089a89ea6d0f270a8f01659`、實際 checkout `2b9d0eea17155c2d857447466aa4a9abce649036`。該 job 整體因 expected 登錄缺漏而失敗；下列兩個 suite 自身全部通過。秒數來自原日誌的一位小數摘要，不能冒充更精確的量測。先前 run `43212366533`／job `131162945568` 的 35.5 秒原日誌保留在補丁證據包，規劃改採最新 61.9 秒來源，沒有降低任何已知實測。

| suite | 原收據 passed / discovered | 原摘要秒數 | 本次規劃上界 ms |
| --- | ---: | ---: | ---: |
| `py:test_panel_fill_grid_source` | 13 / 13 | 61.9 | 65000 |
| `node:panel_fill_grid_read_compat` | 11 / 11 | 0.1 | 2000 |

追加證據必須提供 source run／head／checkout、每套 source job、完整通過計數及高於日誌摘要秒數的整數規劃上界；缺來源、重複名稱、失敗測試、低估成本或與原實測 registry 重疊均拒收。這兩套的 expected 計數按完整實跑精確補入；`py:test_geo314_commit_paths`、`py:test_unittest_runner`、`node:room_candidate_cold_contract` 分別以新增的實際 method／case 更新為 12、13、9。

原單輪兩套交換在完整 317 套的三片重播超過預算；最新 65000／2000 ms 上界也使單一起點的兩輪 pair swap 加四輪 two-for-one 改善不足。本次保留原 greedy 起點，另外最多八個固定起點，將成本最高的套件依序與接下來八套同片，再填入其他套件。每個起點先執行兩輪原 pair swap，以原完整跨情境字典序評分選唯一最佳，再執行四輪「一次最佳 two-for-one exchange，加一輪原 pair swap」。每個 shard 只選成本最高的 16 套作 two-for-one 候選，同成本以名稱穩定排序；四片每輪最多 `4 * 3 * C(16,2) * 16 = 23040` 個候選。起點數、候選數、搜尋輪數皆有固定上限，只有嚴格改善才交換，不依套件名稱、PR 或預算門檻特判。

三片歷史重播仍包含全部 317 套，原 `+100000+30000 <1200000` 不變。正式四片仍驗全部 registry 恰好一次、三份來源成本及 per-suite 最大包絡的 `+120000+30000 <1200000`。新增具名撤回 `R380_REVERT_SINGLE_PAIR_SWEEP`、`R380_REMOVE_MULTISTART_SCREENING`、`R380_DROP_ADDED_SUITE_EVIDENCE`，連同原具名突變全部要求正常 AssertionError 的 0／1／0；不以 crash、timeout 或 skip 算 kill。正式四份 wall-clock 收據與完整 CI 仍須另外驗收。

官方說明：[required checks與最近七日成功條件](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)、[classic設定](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/managing-a-branch-protection-rule)、[rulesets設定](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository)、[多規則聚合](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)。最終合併判斷仍需最新來源全部正式CI、六份`seconds <1200`原收據、完整coverage及mutation freshness通過。

## R379 合入六片 main：保留兩份獨立來源與歷史預算（2026-11-13）

本節是 PR #379 head `290110d83270feb9ebbb824f7de77e74dd7e18ac` 合入 main
`1400a05c4b365103aad1aa1d81b692521cabb319` 的 native 結構整合。正式配置仍是六片；
原 `native_shard_timings.json` 的四輪量測、main 的 `native_shard_added_evidence.json`
與其兩筆 R380 來源逐 byte 保留。新增 `native_shard_added_evidence_r14.json`，直接複製
R379 head 原有的 1313-byte `/1` 證據，SHA-256
`222909ccdb5aa6c3c581acc6bb9701401207616520febde589c62e59c1504257`。

R14 來源為 [Geometry 43212357528](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43212357528)，
source head `eeb8616665d0e0944fc1a7cf4a4786e15872cbe6`、checkout
`657b9a40fbeba818a7a8ed698b94e0f680c75f86`；原 job 整體紅，但下列個別 suite 全通過。
時間只有原日誌一位小數精度，上界是規劃餘量，不是改寫或補造歷史實測。

| Suite | Source job | Passed / discovered | 原摘要秒數 | Planning upper ms |
|---|---|---:|---:|---:|
| `node:r14_app` | [131162916639](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43212357528/job/131162916639) | 7 / 7 | 0.1 | 2000 |
| `node:r14_host` | [131162916639](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43212357528/job/131162916639) | 15 / 15 | 4.9 | 7000 |
| `py:test_r14_browser_receipt` | [131162916621](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43212357528/job/131162916621) | 10 / 10 | 0.4 | 2000 |

兩份 `/1` 各自走原欄位、來源、全通過及成本上界驗證，再合流為五套 added costs，
跨來源重複名稱必須拒收。`profile_digest()` 為三份 LF bytes 以 NUL 分隔的 SHA-256，
順序固定為 timings、R380 原證據、R14 原證據；六片收據因此同時綁定所有來源。
`run_all.expected.json` 追加 R14 三套原有的 7／15／10 精確計數，並將新增獨立歷史測法後
實得的 `py:test_unittest_runner` 計數由 13 更新為 14；其餘 main 既有 316 筆不變。

歷史回放分成兩個明確凍結的對象，使用同一份未改的規劃演算法：main 歷史 317 套
是原 315 套加 R380 兩套；R379 歷史 318 套是原 315 套加 R14 三套。兩者都保留原
兩輪三片 `+100000+30000 <1200000`，以及原三輪四片與逐套最大包絡
`+120000+30000 <1200000`。這些歷史集合不冒充現行執行範圍；正式六片驗全部
320 套、全部四輪情境及逐套最大包絡，同樣嚴格小於 1200000ms。每套恰好一次、
反向 registry 決定性、片內原順序與真實收據 `seconds <1200` 皆保留。

全部 R348、R380、R378 六片撤回保留；另恢復具名
`R379_REVERT_SINGLE_START_ONE_SWEEP`。即使它與 R380 的單輪 pair sweep 對這組資料
得到相同配置，仍分別保留各自 0／1／0 原收據，不把等價理由當成刪除證據的授權。
新增 `R379_DROP_R14_SUITE_EVIDENCE`、`R379_DROP_R14_EXPECTED_ENTRIES`、
`R379_ALLOW_DUPLICATE_SOURCE`、`R379_OMIT_R14_SOURCE_FROM_DIGEST`，每組要求指定的
正常 AssertionError、0 error、0 skip；兩份來源各自原有五種 provenance 負控仍在。
`test_r14_historical_budget` 獨立執行 R379 原 318 套的三／四片預算，並作為
`R379_REVERT_SINGLE_START_ONE_SWEEP` 的直接 target；其他 main 具名撤回不用重算這份
不同歷史範圍。所有斷言仍實際執行，未共用任何 baseline／withdrawn／restored 結果，
完整 `py:test_unittest_runner` 為 14 項。

本片不改 workflow、35 分鐘 native timeout、5 分鐘 coverage timeout、60 秒撤回子程序
限制或既有 golden；本機模型與撤回證據不能代替採入後六份正式 CI 原收據及 ME freshness。

## R379：coverage 的固定工作量與來源簽出（2026-11-14 台北）

反證 runner 的35組名稱、每組獨立 baseline／withdrawn／restored 子程序、並行上限2及60秒子程序時限全部保留。規劃器仍按原次序枚舉每個候選、只接受嚴格改善、保留原多起點與固定交換輪數。效能修正只減少候選評分：兩個分片以外的負載在比較兩側完全相同；從降序多集合的字典序比較中消去共同部分，結果不變。pair swap 直接比較變動的兩片；two-for-one exchange 只以兩片排除不可能改善的候選，通過者仍與完整全域最佳向量比較。因此不改規劃目標、成本來源、同分處理、suite歸屬或片內順序。

`tests/native_score_reference.py` 凍結修正前兩個 sweep；既有 `test_partition_is_deterministic` 以60組不同分片／情境／成本（每組兩個 sweep）比對完整歸屬與負載。另以平衡且所有候選皆應拒絕的夾具計算排序的純量輸入數，限制每個候選只處理兩個受影響分片；這是工作量斷言，不以機器快慢判斷。具名撤回 `R379_RESTORE_GLOBAL_SWAP_SCORING`／`R379_RESTORE_GLOBAL_EXCHANGE_SCORING` 分別還原舊 sweep，必須命中 `R379_NATIVE_SWAP_LOCAL_SCORE`／`R379_NATIVE_EXCHANGE_LOCAL_SCORE` 的正常 AssertionError，恢復後再綠。原 NativeShardCoverage 的13個方法（整檔另含 RunnerClassification 一個方法，共14個）、所有舊斷言、expected與量測原件不變。

`native-complete` 的 checkout 使用 `filter: blob:none` 及 non-cone `/*`、`!/evidence/`；僅省略根目錄歷史證據封包，保留完整 `tests/`（含 `tests/evidence/`）、核心、網頁、原workflow及Git HEAD。沿用文件job已有的簽出方式，5分鐘時限與所有後續命令不變。`R379_RESTORE_FULL_COVERAGE_CHECKOUT` 只撤回本job的該設定，應使原coverage測試以 `R379_NATIVE_COVERAGE_SPARSE_CHECKOUT` 正常紅；不能順手改其他job。稀疏簽出須實際執行原35組反證、archive反證與六片原收據核對，不能僅以設定字串或舊job成功宣稱完成；新head仍需正式CI。

下節保留R396較早合入六片main的原始來源、數值與撤回紀錄；其中321套、三來源digest及當時P1161狀態均屬該歷史版本，最新整合以最後一節為準。

## R396：四個工作區 suite 接入六片 main（2026-11-13）

本次整合的 parents 為 R11 head `07b8772c2ee98d981249c9b81a88ead129c69d4f` 與六片 main `1400a05c4b365103aad1aa1d81b692521cabb319`。原 `native_shard_timings.json` 現有四輪315套、`native_shard_added_evidence.json` 的R380兩套，以及 `native_shard_added_receipts.json` 的R396四套原件全部保留，不把新增 suite 寫成舊輪實跑，也不手改原始失敗狀態。`native_shards.py` 與 `run_all.expected.json` 的自動合併內容已足夠；本整合不改規劃演算法或現有321套 census。

R396四套的原始來源為 [Geometry 43336972629](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43336972629)，head `1d304b10ee4451f0557c9b96b28cf31d3f5bde80`、實際checkout `500eecece499773d085a92952729ea8fcc7cebfc`，兩者tree同為 `0d81cbf4051a877b3907fd9f7eb42c0c673d8d24`。下列child自身通過；原shard因漏登expected或其他runner測試失敗而紅，不能將整片改記為成功。

| Suite | 原始片／job | 原始結果 | 原始秒數 | 規劃上界 ms |
|---|---|---|---:|---:|
| `py:test_workspace_view` | 2/4／131596120108 | counted，10/10，exit 0 | 2.3255774974823 | 3000 |
| `node:workspace_context_menu_state` | 2/4／131596120108 | exit-only，total 0、passed 1，exit 0 | 0.05653810501098633 | 1000 |
| `py:test_workspace_view_server` | 3/4／131596120030 | counted，2/2，exit 0 | 0.765249490737915 | 2000 |
| `node:workspace_view_state` | 4/4／131596119719 | counted，15/15，exit 0 | 0.18236732482910156 | 1000 |

四個規劃上界合計7000ms，嚴格高於原始浮點秒數乘1000；不是重標歷史實測。exit-only的passed=1是既有runner成功旗標，沒有虛構discovered=1。新收據保存完整原row（含當時expected_problem）、run／head／checkout／job／artifact及原ZIP／JSON的SHA-256；其LF SHA-256維持 `55c6c00be8984fad5bf475993e55b1808fc67c96716a46d9630e9c411ea70ff4`。讀取仍要求真整數exit 0、實際執行、完整合法計數、零failure／skip／crash／環境問題，且拒絕新舊來源的同名覆寫。

現行六片以四輪315套與全部六個獨立added上界規劃，共321套，分配為 **1／55／71／65／65／64**，精確聯集、零重疊，片內保留registry順序。`profile_digest()`仍以三份LF來源加兩個NUL分隔符綁定全部成本，整合後為 `30056311c006ff25b7bdbfa0cd2fa611c1c1a2658d2f046f90eb2a85930c2095`。

以下全部是整數毫秒成本回放除以1000，**不是合併後正式六片收據**。每輪各加全部六項added規劃上界。

| 成本情境 | 片1 | 片2 | 片3 | 片4 | 片5 | 片6 |
|---|---:|---:|---:|---:|---:|---:|
| 43162989157 | 348.065 | 472.213 | 572.465 | 566.106 | 538.347 | 567.998 |
| 43150038015 | 688.444 | 375.369 | 554.144 | 566.941 | 487.455 | 478.971 |
| 43177620127 | 755.187 | 467.946 | 532.158 | 546.494 | 520.377 | 502.044 |
| 43271258668 | 701.108 | 573.599 | 573.599 | 573.600 | 573.600 | 573.600 |
| 每suite四輪最大包絡 | 755.187 | 618.750 | 671.211 | 638.663 | 667.828 | 643.171 |
| 包絡＋120秒開銷＋30秒餘裕 | 905.187 | 768.750 | 821.211 | 788.663 | 817.828 | 793.171 |

歷史兩輪三片仍固定原315名稱加R380兩項的317套，分配91／115／111，原100秒開銷＋30秒餘裕後最大1199.061秒。R396原三輪四片321套也保持33／97／96／95；原120秒開銷＋30秒餘裕後包絡為1042.699／1065.848／1077.510／1069.136秒。兩者的原預算斷言均保留，不因現行改六片而縮減歷史對象或放寬門檻。

合併衝突若把 `native_sharding_mutation_check.py` 整檔取main，普通13項測試原本仍會綠，但R396七組具名撤回消失。本次在既有provenance method加入七組原名稱／baseline／marker的保全斷言，保持13項；先只採T應以 `R396_NAMED_WITHDRAWALS_RETAINED` 正常AssertionError紅，再採P恢復原七組。R348／R380原15組、R378六片15組、R396原7組全部保留；另加 `R396_DROP_WORKSPACE_WITHDRAWAL`，只撤回其中一個原登錄，證明此保全斷言正常紅。每組均由原裁判要求0／1／0、指定AssertionError、零error／skip，不能以crash或timeout計kill。

正式六片workflow、35分鐘native job、5分鐘coverage job、每個proof子程序60秒、收據嚴格 `0 <= seconds < 1200` 及原120／30秒預留完全不變。仍須在採入補丁並原樣採ME後，取得同一最新head／test-merge checkout的六份真收據、完整coverage及全部正式CI；Canvas P1161的完整golden取證另行處理，本節不能解除該阻擋。

## R396 × 已合併R379：四來源、324套與雙方撤回聯集（2026-11-14）

本次固定兩個parents：PR `25d3c38bd525d8ba94a00c8237207b37522d2ec1` × main
`724d0370bbace543357ab06d1ce3efc54d6f5581`；merge base為
`6bdd67fea5187e61ae4c3b5101c682b9db9d6dae`。先做正常合併，保留所有無衝突的雙方內容；
六個交付檔案以指定main原件為before，再套T測試差異及P整合差異。
這不是新的正式merge commit或CI收據。

四份來源原件完全不改，沒有將新suite回填成任一輪315套歷史實跑：

| tests/來源 | Bytes | SHA-256 |
|---|---:|---|
| `native_shard_timings.json` | 82779 | `d6daa376fbcef3d0248b76f1c37486b1aefd7bb718422bbff235d9ced39c9052` |
| `native_shard_added_evidence.json` | 1339 | `c04d1975e25e0be292c501e1093a7f742dd9572cd4b5b6f63b9c30d609ae1b04` |
| `native_shard_added_evidence_r14.json` | 1313 | `222909ccdb5aa6c3c581acc6bb9701401207616520febde589c62e59c1504257` |
| `native_shard_added_receipts.json` | 4987 | `55c6c00be8984fad5bf475993e55b1808fc67c96716a46d9630e9c411ea70ff4` |

`added_suite_costs()`保留原兩種schema的完整來源、計數、退出碼及成本上界檢查。
R380與R14之間、以及這兩者與R396收據之間的同名suite都拒收，不能以dict後值覆蓋前值。
`profile_digest()`順序固定為上表四份LF bytes，以三個NUL分隔：
`cbee86e10891e40a84e7b04fbf705ad43925d5408e66662945011c41eb8fe8f1`。
main的local-score最佳化、完整參考實作等價檢查及工作量上界全部保留；PR的receipt驗證函式原樣保留。

### 歷史對象與現行分配

317套是315＋R380兩套；318套是315＋R14三套；321套是315＋R380兩套＋R396四套。
它們各自按原來源與原片數回放，不因新main加入R14而改寫R396的歷史對象。
317／318各自的前兩輪三片仍驗`+100000+30000 <1200000`與H7／reader分離；
317／318／321各自的前三輪四片與逐套最大包絡仍驗`+120000+30000 <1200000`。
原224筆scalar `<600000`及supplemental `<650000`也保留。

| 歷史對象 | 每片套數 | 各輪加原預留後最大秒數 | 逐套包絡加150秒，各片 |
|---|---|---|---|
| 317套／前兩輪三片 | 91／115／111 | 1198.947／1199.061 | 原歷史無此包絡斷言 |
| 318套／前兩輪三片 | 91／113／114 | 1184.069／1184.366 | 原歷史無此包絡斷言 |
| 317套／前三輪四片 | 32／94／98／93 | 1008.321／961.477／1008.321 | 1040.442／1062.659／1077.684／1067.408 |
| 318套／前三輪四片 | 6／104／105／103 | 994.827／966.486／994.830 | 1024.865／1052.000／1049.430／1065.898 |
| 321套／前三輪四片 | 33／97／96／95 | 1009.944／964.041／1009.944 | 1042.699／1065.848／1077.510／1069.136 |

合流後真實`run_all.build_suites()`與expected聯集皆為324套；六片套數
**1／56／74／63／65／65**，每套恰好一次、零重疊、片內保留registry順序。
以下為四輪315套成本各加九套added規劃上界後的整數毫秒模型除以1000，並非新head實跑：

| 成本情境 | 片1 | 片2 | 片3 | 片4 | 片5 | 片6 |
|---|---:|---:|---:|---:|---:|---:|
| 43162989157 | 348.065 | 486.456 | 575.368 | 571.550 | 539.033 | 555.722 |
| 43150038015 | 688.444 | 405.432 | 551.242 | 564.616 | 477.861 | 474.729 |
| 43177620127 | 755.187 | 483.806 | 531.656 | 551.129 | 520.225 | 493.203 |
| 43271258668 | 701.108 | 575.800 | 575.800 | 575.799 | 575.800 | 575.799 |
| 每suite四輪最大包絡 | 755.187 | 630.877 | 670.432 | 638.459 | 670.156 | 640.699 |
| 包絡＋120秒開銷＋30秒餘裕 | 905.187 | 780.877 | 820.432 | 788.459 | 820.156 | 790.699 |

### 先紅回歸，再完整具名撤回

只套T、保留這六個檔案的main before時，真實合流registry的兩個測試正常紅：
`R396_COMPLETE_EXPECTED_REGISTRY`與`R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS`，
2 tests／2 failures／0 errors／0 skips。套P後，完整`py:test_unittest_runner`實跑
17/17，沒有skip或import error；expected只追加PR四套並將該suite的15改17，main其餘列原值不變。

雙方helper的具名聯集為46組，全部保留；新增`R396_ALLOW_DUPLICATE_R14_COST`，共47組。
原移除一個suite的覆蓋反證另保留。每組繼續獨立跑baseline／withdrawn／restored，
要求實際0／1／0、指定測試與正常AssertionError、零error／skip，不共用結果、不以逾時作kill。
R379五組及R396原七組、`R396_DROP_WORKSPACE_WITHDRAWAL`自驗均保留原名。
R396的receipt負控移至獨立的`test_workspace_receipt_provenance_rejects_named_mutations`，
其baseline標籤改為`workspace-provenance-baseline`；七組catalog保全斷言同步要求這個精確目標。
R379原provenance目標繼續保留，兩個omit-digest撤回各自只漏自己的來源，避免一個marker遮住另一個。
跨來源重複撤回也只拿掉具名的那一個交集檢查，其餘來源驗證繼續生效。

`geometry-web/cdp_test.js`同時保留`WORKSPACE_CONTEXT_MENU_ONLY`、`R14_PANEL_ONLY`及
兩個main分支，PR既有capture／P1161相關改動也保留。局部驗證直接呼叫原
`runConfiguration()`：兩種scope各自為partial，非法值、同時兩種scope、scope混shard皆拒絕；
移除任一新增scope各自正常AssertionError。這不是實際瀏覽器產品路徑收據。

六片workflow、35分鐘native job、5分鐘coverage job、每個反證子程序60秒與並行上限2都不改；
真收據仍嚴格`0 <= seconds <1200`，原120／30秒規劃預留不改。P1161 golden採既有PR原件，
本整合不更改任何golden段。product-architecture path聯集及LF來源hash、三份衍生證據由grokbot
在最終合流來源上機械重產並原樣採入；此處不手修帳本。最終仍須同一head／test-merge來源的
六份正式native收據、完整coverage、browser/canvas與mutation freshness通過。

## R17 新套件的第三份獨立來源（PR #419，2026-11-16）

PR #419（需求帳 R17 host／App 第一片）新增四個 native suite。原四輪 `measured_runs`、R380 與 R14 兩份 `/1` 追加證據逐 byte 不變；另新增 `native_shard_added_evidence_r17.json`，用同一個 `_added_evidence_costs()` 驗欄位、來源、全通過及成本上界，讀取時才與前兩份合流（現行 registry 324 套）。三份來源之間不得有重複名稱（`R17_NEW_SUITE_UNIQUE_ACROSS_SOURCES`）。`profile_digest()` 改為四份 LF bytes 以 NUL 分隔的 SHA-256，順序固定為 timings、R380、R14、R17。

來源是 [Geometry 43725356267](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43725356267)，source head `735144edeb0cd5918b1e5c365dd6f63a63d9cd62`、實際 checkout `c5f0876e2c6185fdc00896489627b69e50040020`。native 2／3／5／6 片整體紅，原因正是這四套尚未登記在 expected／profile（2 片另有 `py:test_unittest_runner` 的兩項同因失敗）；下列個別 suite 自身全部通過。秒數取自原日誌的一位小數摘要，上界是規劃餘量，不是歷史實測。

| Suite | Source job | Passed / discovered | 原摘要秒數 | Planning upper ms |
|---|---|---:|---:|---:|
| `py:test_boundary_pair_host` | [132845985362](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43725356267/job/132845985362)（6/6） | 19 / 19 | 4.6 | 7000 |
| `node:boundary_pair_ui` | [132845985393](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43725356267/job/132845985393)（3/6） | 12 / 12 | 0.2 | 2000 |
| `node:boundary_pair_project` | [132845985292](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43725356267/job/132845985292)（5/6） | 8 / 8 | 0.1 | 2000 |
| `node:boundary_pair_browser_scope` | [132845985322](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/43725356267/job/132845985322)（2/6） | 7 / 7 | 0.1 | 2000 |

`run_all.expected.json` 只追加這四套由原 runner 實跑得到的 19／12／8／7，其餘既有 320 筆不變、不降低任何舊計數。這次沒有用 `--update-expected` 重寫整份檔：該旗標要求整次完整跑可信，而 `mutation:check`（exit-code-only）在突變帳本採入前必為 STALE，會被原 runner 拒絕；因此依原 runner 的 `{'mode','count','unit'}` 格式只插入四筆，並以原 runner 的完整嚴格比對確認全部 suite 計數相符。

歷史回放範圍不變：main 歷史 317 套與 R379 歷史 318 套都排除 R17 四套；正式六片驗全部 324 套、全部四輪情境及逐套最大包絡，同樣嚴格小於 1200000ms。`py:test_unittest_runner` 只在既有 method 內加斷言，仍為 15 項。新增具名撤回 `R17_DROP_SUITE_EVIDENCE`、`R17_DROP_EXPECTED_ENTRIES`、`R17_OMIT_SOURCE_FROM_DIGEST`，各自要求指定的正常 AssertionError、0 error、0 skip（0／1／0）；R379 原有撤回的目標斷言與順序保留。新 head 仍需正式 CI 的六份原收據與 coverage 確認。

## 第三班合併列車：R396 收據 × R17 第三份來源（#426＋#419＋#420，2026-11-16）

固定 parents：#426 head `7881c0d4862fab1ac4a211c124bdd0a0b3093b0a`（main ＋ #396 ＋ #425）× #419 head `2a8b1d6c924d94b8746c7d7152433d5a1ff1fde8`，再併 #420 head `e487e778be57df6a61f677ededd461875d0f4b93`（#420 不新增 native suite）。上面兩節分別是 R396 與 R17 各自對 324 套的紀錄，原文保留；本節只記兩者合流後的實況。

- 五份成本來源原件逐 byte 不變：`native_shard_timings.json`、`native_shard_added_evidence.json`（R380）、`native_shard_added_evidence_r14.json`（R14）、`native_shard_added_receipts.json`（R396）、`native_shard_added_evidence_r17.json`（R17）。沒有新增或改寫任何成本數字；本節的毫秒全部來自這五份既有 CI 實測／上界。
- `added_suite_costs()`：先保留 R379 與 R396 原有的重名拒收，再要求 R17 不得與前三份任何一份重名（`R17_NEW_SUITE_UNIQUE_ACROSS_SOURCES`），回傳四份聯集。
- `profile_digest()`：五份 LF bytes 以四個 NUL 分隔，順序固定為 timings、R380、R14、R396 收據、R17，合流後為 `fae3c8f94e6ce33e4436784b604ddf5dab2fd52cab436f1c602c5303b1c3c983`。
- 真實 `run_all.build_suites()` 與 expected 聯集皆為 **328 套**（320 ＋ R396 四套 ＋ R17 四套）；六片套數 **1／61／69／64／67／66**，每套恰好一次、零重疊、片內保留 registry 順序。
- 歷史回放各自只排除不屬於自己的套件：main 317 套排除 R379／R396／R17；R379 318 套與 R396 321 套各排除另外兩方。`py:test_unittest_runner` 仍是 17 項，只在既有 method 內補上對方集合的排除與第五份來源的 digest。
- 具名撤回：雙方的具名撤回全部保留，共 50 組（R396 側 47 組 ＋ R17 三組）。每組改寫成本或 digest 時都帶上其他來源，只拿掉自己指名的那一份，避免一個 marker 遮住另一個。

以下是四輪 315 套實測加十三項 added 規劃上界的整數毫秒模型除以 1000，**不是合流後正式六片收據**：

| 成本情境 | 片1 | 片2 | 片3 | 片4 | 片5 | 片6 |
|---|---:|---:|---:|---:|---:|---:|
| 43162989157 | 348.065 | 481.811 | 571.544 | 572.353 | 544.265 | 571.156 |
| 43150038015 | 688.444 | 383.984 | 560.084 | 567.921 | 486.779 | 488.112 |
| 43177620127 | 755.187 | 480.806 | 531.428 | 550.837 | 513.517 | 516.431 |
| 43271258668 | 701.108 | 578.400 | 578.399 | 578.399 | 578.400 | 578.400 |
| 每suite四輪最大包絡 | 755.187 | 628.267 | 671.742 | 639.959 | 669.310 | 654.345 |
| 包絡＋120秒開銷＋30秒餘裕 | 905.187 | 778.267 | 821.742 | 789.959 | 819.310 | 804.345 |

六片 workflow、35 分鐘 native job、5 分鐘 coverage job、每個反證子程序 60 秒都不改；真收據仍須嚴格 `0 <= seconds < 1200`。合流後的正式六片收據與 complete coverage 以本分支 head 的正式 CI 為準。

## R12／Q38j 七套的獨立原收據（PR #430，2026-11-17）

> 本節保留 R12 合流前分支的來源、模型與驗證紀錄；當前兩組聯集以文末「R12 與 PF-4A 合流」為準。

修補基底 `d1738db971b05311efa4289443c73942273c8a37` 已普通 merge main
`0c796e308da770041dfb41111562d594a389671a`。新增的
`native_shard_added_receipts_r12.json` 從正式 [Geometry 44006220200](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/44006220200)
原始 `native-shard-*` ZIP 生成：source head 是 `e078f29165c5c757b6528329562989f83d9bd824`，
實際 test-merge checkout 是 `35aee48b458fc07b093457e42fac74f491468cdb`，不改標成修補後 head。
ZIP 的 bytes／GitHub digest、各 receipt SHA-256 已逐份核對；每個 `row` 原樣保留原 runner 的
真退出碼、計數、浮點秒數及其他欄位。整次 run 是 failure；native 3／4／5／6 片因其他 suite
失敗，2 片成功；下列七個子程序本身均實跑通過，不能據此宣稱整片或產品驗收成功。

| Suite | Source job（片） | Passed / discovered | 原收據秒數（本表六位小數） | 規劃上界 ms |
|---|---|---:|---:|---:|
| `py:test_r12_browser_evidence` | 133782119528（2/6） | 4 / 4 | 0.165649 | 1000 |
| `node:space_profile_view` | 133782119730（3/6） | 16 / 16 | 0.140283 | 1000 |
| `py:test_space_profile_runs` | 133782119532（4/6） | 21 / 21 | 76.274915 | 300000 |
| `node:profile_space_browser_contract` | 133782119532（4/6） | 3 / 3 | 0.145499 | 1000 |
| `py:test_space_profile_update` | 133782119694（5/6） | 12 / 12 | 118.892360 | 300000 |
| `node:space_profile_ui` | 133782119694（5/6） | 19 / 19 | 0.334957 | 1000 |
| `node:space_profile_update_ui` | 133782119651（6/6） | 12 / 12 | 0.225253 | 1000 |

上界是另列的保守規劃成本，不是時限或實測耗時。修補新增回歸後，本地完整 runs 為
23／23、197.87 秒，update 為 13／13、219.05 秒，均零 skip／failure；當時另有原生負控
並行，不能稱為空閒主機或正式 CI 上界。已知新套件成本超過先前 100000／150000ms 規劃，
所以兩者明示提高至 300000ms；沒有把舊官方 21／12 案的秒數改標成新觀測，也沒有把單案時間
相加冒充完整套件。這兩份本地完整 runner report 的 SHA-256 依序為
`bb6aab7dda5e259da65028f56cdcf1dfd8dbd5d912ab327c245cd8fb1a00ae93`、
`55515e5233c5caeac0f4de7b8bbe9b0ee48f86eef88e58fcc580fe7d135bd73c`，原件隨補丁交付。
歷史四輪的 1260 筆、原 224 筆
權重與既有 R380／R14／R396／R17 來源逐 byte 不變。原 `_added_receipt_costs()` 的所有驗證
共用到新來源：成功必須是整數退出碼 0、實跑、計數守恆、零失敗／skip／crash／環境錯誤，
且成本上界嚴格高於原秒數；跨來源同名拒收。`profile_digest()` 再綁第六份 LF bytes，順序為
timings、R380、R14、R396、R17、R12，以 NUL 分隔。新來源自身 SHA-256 為
`cac85f68a1eba8f5ceac2a55f740cf25b03eb54840eca93dca79d8e9d3de07cf`。

原三片 `<600000`／`<650000` 相對權重斷言是歷史回放，固定 R12 加入前的 328 套 registry，
其權重集合也固定在同一來源，原 `max(weights.values())` 的 129900ms 不均衡界線不被 R12 的
300000ms 調高；沒有改任何上限。317／318／321 套的歷史預算亦保持各自原集合。當前六片則完整核對 **335 套**
（328＋R12 七套），四輪情境及逐套最大包絡全部含 R12 原收據與明示規劃成本，不以預設 1000ms 代替
兩個昂貴 native suite。當前六片套數為 **1／66／64／67／67／70**；包絡加原 120 秒開銷及
30 秒餘裕依序為 **905.187／893.403／894.101／906.641／979.657／944.821 秒**，均嚴格低於
1200 秒。這是成本模型回放，正式容量仍須修補後 head 的六份原收據與 complete coverage。

新增的回歸先在未接來源的程式上以 `R12_INDEPENDENT_RECEIPT_SOURCE_REQUIRED` 正常
AssertionError 紅；原先完整量測缺七名的 `R348_MEASURED_PROFILE_COVERS_REGISTRY` 紅亦保留原件。
新增一個 provenance method 後，`py:test_unittest_runner` 為 18 項。原 50 個具名撤回全部保留，
各自的成本／digest 撤回也保留 R12 來源；追加 `R12_DROP_SUITE_EVIDENCE`、
`R12_DROP_EXPECTED_ENTRIES`、`R12_OMIT_SOURCE_FROM_DIGEST`、`R12_ACCEPT_FAILED_CHILD`、
`R12_ALLOW_DUPLICATE_SOURCE`。規劃成本上調另先以舊 100000／150000ms 成本得到
`R12_ADDED_SUITE_PLANNING_UPPER_BOUNDS` 正常 AssertionError 紅，再追加
`R12_RESTORE_PRE_REPAIR_COSTS`，只撤回這兩個規劃成本。共 56 個具名撤回由原反證 runner
各取 baseline／withdrawn／restored，要求指定
正常 AssertionError 的 **0／1／0**、零 error／skip。35／5 分鐘 workflow 時限、每子程序 60 秒、
並行上限 2 與真收據 `<1200` 全部不變。

## PF-4A 新套件的第四份獨立來源（PR #429，2026-11-17）

> 本節保留 PF-4A 合流前分支的來源、模型與驗證紀錄；當前兩組聯集以文末「R12 與 PF-4A 合流」為準。

PR #429（需求帳 R02 PF-4A）新增兩個 native suite：`py:test_panel_fill_grid_transaction`、`node:panel_fill_grid_ui`。上述五份成本來源逐 byte 不變；另新增 `native_shard_added_evidence_pf4a.json`，沿 R17 做法用同一個 `_added_evidence_costs()` 驗欄位、來源、全通過及成本上界，讀取時才合流（現行 registry **330 套**）。不得與前四份任何一份重名（`PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES`）。`profile_digest()` 改為六份 LF bytes 以 NUL 分隔，順序固定為 timings、R380、R14、R396 收據、R17、PF-4A，值為 `6d4f3930ba7957f131813528473597f7fdc4142e4d48a83deb959beef62f11ca`。

來源：Geometry [44014636612](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/44014636612)，PR head `ba9d4fa3424a947ffd2fc6a8904029c497f76a6e`，實際 checkout `d7c314b2bd9f37be14fe630fc2da09fcdf3b4443`（pull/429/merge，parent 為 main `0c796e30` 與該 head）。該次 native 4/6、5/6 整體失敗，原因是兩個新 suite 尚未登記（另有舊帳本 stale 與兩個既有計數漂移）；兩個 suite 本身均 13/13 通過。

| suite | job | 發現／通過 | 原摘要秒數 | 規劃上界 |
|---|---|---:|---:|---:|
| `py:test_panel_fill_grid_transaction` | 133809508770 | 13／13 | 6.4 | 10000 ms |
| `node:panel_fill_grid_ui` | 133809508659 | 13／13 | 0.1 | 2000 ms |

上界是保守規劃值，不是觀測值。同一 suite 在較早的 run 44004069347（head `4e108857`，job 133774968143）摘要為 5.2 秒；本來源採 exact-head 的 6.4 秒。

歷史回放範圍不變：main 317 套、R379 318 套、R396 321 套都排除 PF-4A 兩套；正式六片驗全部 330 套、四輪情境與逐套最大包絡，同樣嚴格小於 1200000ms。`py:test_unittest_runner` 仍是 17 項，只在既有 method 內加斷言：`PF4A_COMPLETE_EXPECTED_REGISTRY`（兩套各 13）、`PF4A_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS`、`PF4A_NEW_SUITES_NOT_FORGED_IN_OLD_RUNS`、`PF4A_SOURCE_IDENTITY`、`PF4A_SOURCE_OBSERVATIONS`、`PF4A_ADDED_SUITE_OBSERVED_UPPER_BOUNDS`、`PF4A_PROFILE_DIGEST_BINDS_PF4A_SOURCE`，以及 duplicate／missing-job／understated-upper（6400ms＝觀測值，不得通過）／unverified-source／failed-suite／missing-suite 與三份 cross-source duplicate 的拒收。

新增具名撤回 6 組（共 56 組）：`PF4A_DROP_SUITE_EVIDENCE`、`PF4A_DROP_ONE_SUITE`、`PF4A_DROP_EXPECTED_ENTRIES`、`PF4A_OMIT_SOURCE_FROM_DIGEST`、`PF4A_TAMPER_SOURCE_IDENTITY`、`PF4A_ACCEPT_UNVALIDATED_EVIDENCE`。既有改寫成本聯集或 digest 的撤回（R379／R396／R17）都補帶 PF-4A 來源，仍只拿掉自己指名的那一份。

以下是四輪 315 套實測加十五項 added 規劃上界的整數毫秒模型除以 1000，**不是正式六片收據**。六片套數 **1／58／74／64／66／67**（transaction 在片 2、grid UI 在片 6）：

| 成本情境 | 片1 | 片2 | 片3 | 片4 | 片5 | 片6 |
|---|---:|---:|---:|---:|---:|---:|
| 43162989157 | 348.065 | 465.603 | 579.495 | 568.789 | 563.625 | 575.617 |
| 43150038015 | 688.444 | 385.938 | 561.618 | 559.076 | 501.668 | 490.580 |
| 43177620127 | 755.187 | 466.403 | 529.599 | 559.655 | 531.100 | 518.262 |
| 43271258668 | 701.108 | 580.800 | 580.800 | 580.799 | 580.799 | 580.800 |
| 每suite四輪最大包絡 | 755.187 | 620.003 | 670.955 | 647.853 | 685.560 | 651.252 |
| 包絡＋120秒開銷＋30秒餘裕 | 905.187 | 770.003 | 820.955 | 797.853 | 835.560 | 801.252 |

本機（Linux，Python 3.11）實跑：`test_profile_balances_measured_work`、`test_added_suite_provenance_rejects_named_mutations`、R14／R396 歷史回放及 receipt／path-scope 相關方法全部通過；56 組具名撤回中，以非 registry baseline 為對照的 41 組逐一 0／1／0（正常 AssertionError、0 error、0 skip、指定 marker）。其餘 15 組（含 `PF4A_DROP_EXPECTED_ENTRIES` 與原 drop-one-suite）以 `test_partition_covers_actual_suite_registry_once` 為對照，該方法在 `run_all.expected.json` 由完整跑 `--update-expected` 登記新 suite 之前必紅（`PF4A_COMPLETE_EXPECTED_REGISTRY`），須在採入新突變帳本、產生 expected 之後由正式 CI 證明。時限、六片 workflow 與預算都不改。


## R12 與 PF-4A 合流（PR #429，2026-11-20）

合流輸入固定為 PR head `59a54e75ffb335b29f44a937457043923601b834` 與 main
`f5be8dd8c57173fdbdb008c5a6bcf6fc14ef79ef`，共同基底為
`0c796e308da770041dfb41111562d594a389671a`。前兩節各自的 330／335 套、六份
來源與 56 組撤回屬合流前歷史，不改寫成這次執行的新收據。

七份來源的原 bytes 全部保留；載入與 digest 的次序固定為
timings、R380、R14、R396 receipts、R17、R12、PF-4A。`profile_digest()` 仍只將
各份 LF bytes 以 NUL 分隔後取 SHA-256，合流值為
`de99f76d348b98ed99f3dc707015d75c9c48e42928d7ba2a60974c691b134793`。
R12 沿用 `_added_receipt_costs()`，PF-4A 沿用 `_added_evidence_costs()`；不因格式
不同而略過驗證。後加入的 PF-4A 必須同時與 R12 及全部舊來源驗重，聯集不得覆寫同名套件。

當前完整 registry 是 **337 套＝315 套凍結歷史＋22 套獨立 added**，六片套數為
**1／66／64／67／67／72**。PF-4A transaction 屬片 3，grid UI 屬片 5。
下表以原整數毫秒模型除以 1000，**不是新的正式六片執行收據**：

| 成本情境 | 片1 | 片2 | 片3 | 片4 | 片5 | 片6 |
|---|---:|---:|---:|---:|---:|---:|
| 43162989157 | 348.065 | 588.330 | 690.312 | 687.761 | 693.902 | 697.824 |
| 43150038015 | 688.444 | 519.991 | 680.893 | 671.639 | 569.887 | 661.470 |
| 43177620127 | 755.187 | 565.788 | 691.409 | 695.765 | 596.831 | 660.226 |
| 43271258668 | 701.108 | 701.799 | 701.800 | 701.799 | 701.800 | 701.800 |
| 每 suite 四輪最大包絡 | 755.187 | 746.012 | 742.669 | 764.316 | 827.941 | 799.685 |
| 包絡＋120秒開銷＋30秒餘裕 | 905.187 | 896.012 | 892.669 | 914.316 | 977.941 | 949.685 |

315／317／318／321 套的歷史集合與預算保持不變。R12 原有的三片相對權重回放
仍固定 **328 套**；其 registry 與 weights 都排除 R12 和 PF-4A，保持原
`129900`、`600000`、`650000` 斷言。不能把自動合流後的 330 改稱原 328 套歷史，
也不能把新增 suite 塞入舊量測。`py:test_unittest_runner` 仍為 main 的 **18 項**。

新增雙向重名回歸：保留各自合法 JSON 格式，只把 PF-4A observation 的名稱改成 R12
套件，或把 R12 row 的名稱改成 PF-4A 套件；先證明兩個 loader 各自接受，再要求聯集
以 `PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES` 拒絕。不能用不同 schema 的檔案互換，
讓較早的格式錯誤冒充唯一性守門。新增具名撤回 `PF4A_ALLOW_R12_DUPLICATE` 只移除
PF-4A 驗重集合內的 R12，須由 `PF4A_ADDED_SUITE_MUTATION_cross-r12-duplicate`
正常 AssertionError 打紅。

兩側原 56 組撤回的聯集為 62 組，加上上述新撤回共 **63 組**，每組原 baseline／marker
保留。任何撤掉單一來源或 digest 的舊控制仍保留另一組來源；duplicate 控制只撤自己
指名的唯一性檢查。原入口前置的 baseline／drop-one-suite／restored 也保持。
完整 registry 尚缺 PF-4A expected 時，包括兩個 `*_DROP_EXPECTED_ENTRIES` 在內的
16 組不可取得有效綠對照；不得手填 expected、換弱 baseline，或把這種前置紅算成 kill。
其餘 47 組可用原 `PROGRAM` 與未改判定的 `prove()` 做明示局部的 0／1／0 檢查；
局部結果不代替完整入口的 63 組與 native complete coverage。

合流來源定稿後，正式 ME／架構原件採入沿已合併 #418 的 repo store 流程，固定歷史
四檔不覆寫。expected 仍須由完整原 `run_all.py --build --update-expected` 產生；
之後原 `native_sharding_mutation_check.py` 必須完整通過。原 35／5 分鐘 workflow、
每個反證子程序 60 秒、並行上限 2、真收據與模型 `<1200` 秒全部不變。

## L4 實機發現修正的兩個新 suite（PR #443，2026-11-21；併入 #434 後改為片段）

PR #443 新增 `node:face_length_overlay`（D02，`tests/test_face_length_overlay.js`）與
`node:engineering_override_display`（D09，`tests/test_engineering_override_display.js`）兩套 node --test 套件。
舊單檔格式下曾以第八份 `/1` 來源 `native_shard_added_evidence_r443.json`（取自 CI 原 log 摘錄）、
`run_all.expected.json` 兩筆與 `R443_ADDED_SUITES` 守門登記（提交 `bb460d89`／`5a182a90`，Git 歷史可考）。

併入 main `e0db7e478f15df4a90ea130ad17d74406db75586`（#434）後依 `tests/FRAGMENTED-REGISTRIES.md`「新增 native 套件」改為：

- 宣告：`python3 -B tests/native_registry.py --init-suite <名稱> --kind node-test --file <檔>` 產生
  `tests/suites.d/node__face_length_overlay.json`、`tests/suites.d/node__engineering_override_display.json`，
  order 為 `new/…`，不進封存的 `native-legacy-execution.json`。
- 計數與成本：只接受 `Native suite measurement` 官方 artifact 由 `--import-suite` 導入。舊 `/1` 摘錄不是官方 artifact ZIP，
  也不在 `native-legacy.json` 具名的歷史來源內，不能沿用；舊單檔、`R443_ADDED_SUITES` 與舊格式撤回一併移除，不做雙重登記。
- 歷史 328／324／317 集合：沿用 main 的定義（由已知層與歷史量測推得），新 `new/` 套件自動在外；舊斷言與具名撤回不變。

35／5 分鐘 workflow、每個反證子程序 60 秒、並行上限 2、真收據與模型 `<1200` 秒全部不變。
