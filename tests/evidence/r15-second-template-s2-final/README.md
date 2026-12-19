# R15 S2：完整 Mutation 採入與整合 CI 首輪紀錄

這是一份**獨立封存包**：保存完整 Mutation 的官方原件、將新證據採入 F 來源的原命令與結果，以及 F 的首輪整合 CI 觀察。原有 `../r15-second-template-s2/` 的 576 檔歷史封存保持原 bytes；其中較早的 pending、失敗或 `acceptance=false` 收據沒有被回改。

**本包證明 E 的完整 Mutation 已真執行，並經原工具採入 F 的來源。後續 G 的整合 CI 未由本包驗證。** F 的 registry／Win32 個別綠燈、E 的 Mutation 綠燈或本機採入成功，均不代表 G 的完整 native／browser／freshness CI 已通過。`final` 是此輪封存的目錄名稱，不是 App L4、需求全部完成或可合併的聲明。

## 1. 來源身分與時序

| 節點 | 完整身分 | 此包保存的事實 |
|---|---|---|
| E：CI 執行來源 | `725ba1c7621fae67cf10c535ff1550dba11ad5fa` | 完整 Mutation run `48034578420` 的來源，原 aggregate verify 成功。 |
| F：採入目的來源 | `499d0c6af98f4998a04889106cf4bcef1d8a18fd` | 獨立 checkout 以 F 啟動，原工具核對 E／F 的必要輸入後採入新紀錄。 |
| F：PR 首輪整合 | run `48035248927`；Win32 run `48035248507` | 保存當時失敗的 freshness／native 原 logs，以及已綠的 registry／Win32 原 logs。各 job 的實際 checkout 見原 logs。 |
| G：後續證據與文件提交 | 本包未指定或驗證 G head | 最終提交的整合 CI 應依其實際 head、checkout 與新 run 另核，不能借用前面節點的狀態。 |

`adoption/source-identity.json` 由原來源／oracle helper 得出：E／F 的 1,390 個架構輸入路徑與 836 個 Mutation 輸入路徑相同；E→F 的 62 個變更路徑是文件與封存資料。這是採入 E 原執行結果的來源依據，沒有以更換 commit 名稱替代來源驗證。完整路徑、閉包、工具與每一橋接 oracle 的雜湊均保留在該原件；執行 script、stdout、stderr 也原樣保留。

## 2. 官方完整 Mutation 原件

官方執行：[Mutation run 48034578420](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034578420)，attempt 1；[原 aggregate verify job 147390704913](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034578420/job/147390704913) 成功。使用的 artifact 是 `mutation-complete-evidence`，ID `16158342803`。

| 原 summary 欄位 | 值 |
|---|---:|
| 全表 ID／active | 152／149 |
| killed | 143 |
| crashed | 1 |
| equivalent | 5 |
| retired | 3 |
| survived／invalid／stale／blocked／unrun | 全為 0 |
| `full_table_strict_exit` | 0 |
| CI `binary_bytes_verified` | true |

143 killed、1 crashed 與 5 equivalent 合計 149 active；另有 3 retired。crashed 沒有併入 killed。七個實跑分片為 core `19／19／18／18`，bridge `26／26／26`。這份全表證據與前一包的三個 S2 局部語意撤回是不同範圍，沒有互相充數。

官方下載 ZIP 的 SHA-256 為 `d5943b3eb7b9d55f01cb9dbc7b8f6e7ce39421ad87a17d2be9c38738a29085e7`，與官方 artifact metadata 的 digest 相符。原 summary SHA-256 為 `cc2e19d262104ad06a3d5d9736001975d596b06bc024fbb43fcee1f24a481aba`；原 aggregate ledger SHA-256 為 `07cfecc50af0fc5b17d6b483b68ebc86179747469102666f5d6f8c0bccab7a5a`。

`official-mutation/` 保留官方 run、jobs、artifact 與 artifacts API JSON 的原 bytes、下載 digest 核對、CI 原 summary，以及原 `evidence_records._summary` 驗證結果。`summary-validation-command.json` 記載實際 argv、cwd、exit 0 與 stdin script；script 是執行後依實際輸入封存，沒有為了封存再跑一次或回改原 summary／ledger。

本包不再複製 ZIP，也不再收一份 14,855,719 bytes 的 aggregate ledger。原採入工具已把 origin ledger 以 `.json.gz` 放入正式 Mutation store；`archive-verification.json` 記載下載原件 digest、store 路徑及解壓後與原 ledger 逐 bytes 相同的核對。正式 store 的新增檔案均列於 `adoption/store-diff-manifest.json`，不在本包重複所有 raw 內容。

## 3. 原工具採入、檢查與固定 seed 還原

採入在 `/home/agent/r15-evidence-adoption-20261209` 的獨立 F checkout 執行。`adoption/prepared-checkout.json` 保留必要檔案及完整 store 的物化核對；`source-identity.json` 保留來源比對。本包略過可由 F Git tree 取得的巨大完整 tree 清單，但將其原檔大小與雜湊列入 `archive-verification.json`。

以下四個原命令的完整 argv、cwd、exit code、時間及 stdout／stderr 雜湊，見 `adoption/adoption-command-results.json`；原輸出各自保留，不以摘要替代。

| 階段 | 原命令 | 原始結果與輸出 |
|---|---|---|
| adopt | `python3 -B .github/scripts/evidence_records.py adopt --root . --artifact /home/agent/r15-evidence-adoption-logs/aggregate/unpacked` | exit 0；`adopt.stdout`／`adopt.stderr`。更新 78 個 ID，保留其餘 74 個。 |
| check | `python3 -B .github/scripts/evidence_records.py check --root .` | exit 0；`check.stdout`／`check.stderr`。 |
| materialize | `python3 -B .github/scripts/evidence_records.py materialize --root .` | exit 0；`materialize.stdout`／`materialize.stderr`；派生 view 的 bytes／SHA-256 見 `materialized-view-identity.json`。 |
| mutate check | `python3 -B tests/mutate.py --check` | exit 0；`mutate-check.stdout`／`mutate-check.stderr`。這是原嚴格檢查，沒有在本機重跑全部突變。 |

本機 adopt 原輸出為 `origin_binary_bytes_verified=true`、`binary_bytes_reverified=false`：CI 已核 binary bytes，本機採入沒有假稱再次執行或核驗全部二進位。這兩種證據保留各自範圍。

`adoption/adopt-verified-aggregate.py` 是實際操作 driver；其中 `finally` 將 `tests/mutants_results.json` 還原成 F 的固定 seed 原 bytes。`adoption/seed-restoration.json` 記錄 seed 路徑、來源、大小、雜湊及 `matches_fixed_seed=true`；還原後 SHA-256 為 `0066e4c0f027edfddb0edd4a9d851596a33ff92e4b5abacffd09086bf8b01ad0`。`materialize` 產生的派生 view 沒有作為新 seed 提交；採入的變更限於正式 store。

`adoption/store-diff-manifest.json` 是完整 store delta：本輪只新增 **158 檔、12,309,290 bytes，零修改、零刪除**；每個 repo-relative path、A／M、原與新 blob 身分、大小與 SHA-256 都保留。它同時記錄舊 immutable 檔案未改、既有 retained references 未改、只 stage store、尚未 commit／push 的當時狀態。這是採入代理自己的歷史操作收據；封存代理沒有 stage、commit 或 push。

## 4. F 首輪失敗與個別綠燈

[F 的 Geometry integration run 48035248927](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48035248927) 首輪使用當時尚未更新的 store。`repo evidence freshness` 與代表性的 `native (3/6)` 在原嚴格 Mutation 檢查遇到 **78 stale**，以失敗退出；不是一份成功的完整 native 驗收。

| 保留原件 | 當時可下的結論 |
|---|---|
| `integration-first/evidence-freshness-job-147371514094.log` | freshness 拒絕過期來源／oracle／restoration binding，原紀錄保留 78 stale。 |
| `integration-first/first-failure-native-3-job-147371514575.log` | 代表 native 分片在證據預檢被拒絕，沒有把未完成工作算成測試通過。 |
| `integration-first/native-complete-job-147374527215.log` | 首輪 native complete coverage 的失敗原件。 |
| `integration-first/registry-contract-job-147371514841.log` | 該次 registry contract job 成功。 |
| `integration-first/win32-job-147370248739.log` 與 `win32-run.json`／`win32-jobs.json` | [Win32 run 48035248507](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48035248507) 的個別成功原件。 |

`geometry-run-initial.json` 和 `geometry-jobs-045.json` 是當時取得的原始時點快照，不是重新製作的最終 run 摘要；快照內還有尚未完成的 browser jobs。其他未封存 job 的最後狀態不由本包推定。後來的 E 全表證據與採入成功不會把這批 F 失敗 logs 改成綠燈，也不能替代 G 實際 checkout 的 freshness、完整 native、browser 與終審。

## 5. 索引與封存核對

| 路徑 | 內容 |
|---|---|
| `official-mutation/` | 官方 API metadata、下載 digest、原 CI summary 與原 summary validator 執行資料。 |
| `adoption/` | 原採入／來源核對 scripts、完整 argv／結果、stdout／stderr、seed 還原及 store delta；`handoff.json` 與 `frozen-log-manifest.json` 保留產生方的凍結聲明和原件雜湊。 |
| `integration-first/` | 精選 F 首輪失敗與個別綠燈原 logs、原 API 快照；沒有重複整套輪詢資料。 |
| `archive-verification.json` | 封存代理的 bytes 核對，含原封存 576 檔未變、原命令輸出 digest、採入 checkout 之 store delta 原件與固定 seed 核對。此檔是封存完整性紀錄，不是產品測試。 |
| `manifest.json` | 每個 payload 檔案的大小、SHA-256、原始來源路徑與是否逐 bytes 保留。README 與封存核對屬新增說明，沒有冒充原執行輸出。 |
| `SHA256SUMS` | 含 `manifest.json` 的全部檔案校驗；它自身不自我雜湊。 |

在此目錄可執行：

```sh
sha256sum --check SHA256SUMS
```

所有被收錄的原始檔案均逐 bytes 複製，原命令、原結果、原時間與原 SHA 沒有重寫。檔案選取排除了 binary／ZIP、重複輪詢序列與已在正式 store 保存的大型原件。前一包的歷史狀態留在原處，後續正式採入與整合結果由各自收據追溯。
