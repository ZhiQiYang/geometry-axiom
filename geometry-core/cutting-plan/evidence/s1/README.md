# R05／F4b S1 原始驗證證據

基準為 #540 的 `b3b21eb8216b717e6723cc310628b4047021bafe`。本目錄保存本輪實跑輸出；本機測試結果不是 GitHub 六片／完整覆蓋驗收，也不是 App L4。

## T → P

| 階段 | 遠端測試提交 | 原始輸出 | 實跑結果 |
|---|---|---|---|
| T：集合、原生及保存契約；產品仍為 #540 | `6ce5a25272097bf7b1ba1a9b6398b6bf0418d58b` | `declarations-T-red.log`、`native-T-red.log`、`storage-T-red.log` | JS 22 項中 21 紅／1 舊回歸綠；原生能力 8 紅；保存 4 紅。新功能失敗為具名斷言，不以模組缺失例外冒充產品紅。 |
| T：補舊檔明選 scopes | `4ba4da4aa0426294be1be219d66e3ee30e267c28` | `native-archive-T-red.log` | 原生能力與舊檔契約 9 紅。 |
| 補強 T：輸出追溯不得跨世界或內容矛盾 | `bc2e0a385cdaa149478fe8c4cb3c09d15beebd66` | `planner-trace-T-red.log` | 對初步 P 跑出 1 個具名紅，再提交測試、修正 P。此 log 不是宣稱只在該 T tree 上重播的結果。 |
| 補強 T：已連續、但明選錯面的分類 | `7d05c2b5344eac0072d9b774d85835e13d4b6237` | `reader-scope-T-red.log` | 對初步 P 跑出 INCOMPLETE 不等於條文要求 INVALID；提交測試後才修產品。 |
| 補強 T：合法舊模型可缺選用 definitionPin | `c3bb89ec8adcbee82a3b02ab57833e26e0ff5590` | `native-optional-pin-T-red.log` | 真原生證明存在期與兩軸內容完整，原 guard 仍拒絕；提交測試後才修正只核對實際保存的選用欄位。 |

本地執行的 T 提交依序為 `22386dca2`、`b17c2c195`、`ec90b58fc`、`ce5cdb8d1`。遠端透過 GitHub Git Data API 建立同一 tree；每次逐一核對 tree SHA 相同。作者／時間資訊不同會形成不同 commit SHA，不把本地 SHA 當作遠端已存在提交。

最後一份舊模型相容 T 的本地提交為 `933fd2e9e`，其中也納入先前已驗證成功的 CSV 整合測試。

## 本機 P 結果

| 驗證 | 結果 | 原始輸出 |
|---|---:|---|
| 集合／reader／planner 與既有 layering | 24 + 15，共 39／39，0 skip | `declarations-and-layering-P-green.log` |
| 新保存／reservation 套件 | 4／4 | `storage-P-green.log` |
| 真原生 CLI | 主路徑 10／10，另舊模型相容 1／1 | `native-P-green.log`、`native-optional-pin-P-green.log` |
| 舊裁切回歸 | 47／47 | `legacy-P-green.log` |
| 六份既有保存／裁切套件 | 69／69，0 skip | `storage-existing-P-green.log` |
| 架構原掃描 | 379 sources、885 edges、0 diagnostics | `architecture-local/scan.stdout` |
| 架構產品與 scanner 單元測試 | 18／18、205／205 | `architecture-local/product.stderr`、`architecture-local/unit.stderr` |

上述套件存在重疊，不相加宣稱獨立總數。共有 39 個新增具名測試（24 + 4 + 11）；原生第 11 項在發現具體舊模型風險後單獨先紅後綠。後續完整正式量測已取得原生 11／11、零 skip，來源與原件見下方正式 CI 記錄。

保存回歸初次 68／69 的唯一差異是已知格式名單尚未列 `/21`；只精確新增該格式，保留全等斷言後 69／69。`storage-existing-format-red.log` 保留該原輸出。既有 53 組 golden 不改。

`files.json` 僅是本目錄原件的 bytes／SHA-256 索引，`acceptance: false`；不是正式 CI 收據。`native-observations/` 保存真原生命令回覆、CLI stdout／stderr 及成功的完整 CSV。

`legacy-baseline.log` 是產品變更前的 47/47 基準。原始 53 組 `/1` JSON／CSV golden 及其輸入均未修改；新增 `/2` 的共同裁切本體比較涵蓋其中 15 組 ordinary、COMPLETE 的單表示案例。R48 的不同排序鍵及 R50 的新增追溯欄位，決定了任意 `/2` 完整 wire 不可能與 `/1` 全同；詳見 [條文與範圍說明](../../TAKEOFF-S1.md)。

## 重跑

在 repository 根目錄執行：

```bash
python -B tests/run_all.py --build --only node:r05_cutting_plan2 --only node:r05_takeoff_storage --only py:test_r05_cutting_native
node --test --test-reporter=spec tests/test_cutting_layering.js tests/test_cutting_plan.js tests/test_cutting_project_store.js
```

第一條沿用正式 runner 的建置與環境設定；`--only` 是指定套件的局部驗證，不是六片完整覆蓋。原生測試會建立隔離 World、真正啟用 K3、取得原生 source-inspect／references、建立 ordinary-plan 保存模型，再以 CLI 子程序完整重播及核對。單元測試的注入式 reader seam 只作純邊界驗證，並未冒充原生成功證據。

本輪使用原 `tests.binaries` 建置器，將 `OUT_DIR` 設為 `/tmp/r05-s1-evidence/bin` 以隔離其他工作；沒有改建置器或新鮮度守門。測試以 `GEOMETRY_TEST_BRIDGE`、`GEOMETRY_MODEL_BASE` 指向兩個真建置檔；完整命令與 stdout／stderr 收在本目錄。原生執行檔不提交。

## CLI

```bash
node geometry-app/cutting-plan2-cli.js capabilities
node geometry-app/cutting-plan2-cli.js inspect --input request.json
node geometry-app/cutting-plan2-cli.js solve --input request.json
node geometry-app/cutting-plan2-cli.js csv --input request.json --output plan.csv
node geometry-app/cutting-plan2-cli.js solve --project project.gcanvas --input selection.json
```

可加 `--bridge PATH --base PATH` 明示原生執行器。輸入格式是 `cutting-plan2-request/1`，固定 `owner: {id, scenario, revision}`。直接讀取須提供 `scene`、`models`、`settings` 及 `takeoff`；沒有 `takeoff` 時只能以明示 `scopes` 求舊 `/1`。讀 `.gcanvas` 時，場景、模型與集合必須取自明選的保存方案，請求不可覆寫它們；裁切設定可在請求明示，或取保存設定。

`inspect` 回 `timber-takeoff-read/1`；`solve` 對新集合回 `cutting-plan/2`；`csv` 每次重新進入完整原生核對，不接收先前已求得的 COMPLETE 裁切輸出。CSV 檔案在來源、設定與輸入檔最後核對後原子發布。這些命令不修改來源專案、World 或身分帳。

## 正式 CI

三份新增 suite 使用原登錄工具建立，並已由 `Native suite measurement` 真 artifact 採入正式計數與成本：原生 11／11、集合 24／24、保存 4／4，全部零 skip，來源為產品 head `c56b0cea1de07ae82b4a2d59e40506bbce42c513`。原件、run 連結與傳輸適配說明見 [正式量測證據](../s1-native-ci/README.md)。首次量測的 `acceptance: false` 不代表正式六片完整驗收。

[Architecture evidence 48033717420](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48033717420) 在同一產品 head 通過原掃描（379 owned、885 edges、0 diagnostics）、scanner 205 項與產品 18 項；官方原始 bundle 已按內容定址採入 `.github/evidence/architecture/`。後續 R06 突變掛點修正改了受管來源，這份原件保留為該來源版本的歷史證據，不能冒充修正後版本的新架構收據。

第一輪 R06 在 baseline 通過後發現本片保存格式使既有突變字串掛點過期，尚未真正執行突變。修正僅同步掛點、保留破壞意圖與原斷言，並更新該受管 runner 的單一來源 pin；原始紅／綠掛點核對見 `ci-r06/`。正式 R06、Mutation evidence 及完整 Geometry integration 仍使用 repository 原守門；靜態掛點命中不算 killed，不覆寫舊證據、不手填成本或執行收據。

**#540 未進 main 前本片不得合併。** 即使本機與遠端檢查通過，本片仍只有原生／CLI，沒有 App 入口。後續工作集中在 [App 入口後續一頁](../../APP-NEXT-SLICES.md)。

## 發布來源與完整 CI 結果

產品 P 的本地提交 `768bb16ab9447a28a6cd9eab4d45c283babbccf5` 與遠端 `c56b0cea1de07ae82b4a2d59e40506bbce42c513` 共用 tree `cf86cff0ab1c2baf9093f610f5256531603a8900`。正式量測、R06 掛點與需求帳提交的本地 `c60018b4e1b8e2fa44c69f5c41e03941de1c541b` 與遠端 `59f9094691e972309b50dc7abe7e56192ae06908` 共用 tree `e5989bbfdbe99aa071ab80adafa5e4a950033e6a`。以下成功記錄的來源不因後續文件／證據提交而改寫。

| 正式執行 | 實際來源與結果 | 保存及界線 |
|---|---|---|
| [完整 Mutation evidence 48037241535](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535) | head `59f9094`，attempt 1；七片與 verify 全部 success。152 筆／149 active：143 killed、1 crashed、5 equivalent、3 retired；survived、invalid、stale、blocked、unrun 全為 0。 | 原 supervisor 的 `binary_bytes_verified=true`、`full_table_strict_exit=0`；下載 aggregate ZIP 的實際 SHA-256 為 `dd2ff5021d516df76dcee868f85dab67e27003f9857a8d5a8b19cb3c2eab2c79`。不把 crashed 合算成 killed；未將七片大型 binary cache ZIP 重複提交。 |
| [同 run 架構 job 147377049047](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535/job/147377049047) | head `59f9094`；692 inputs、379 owned、313 exclusions、885 edges、0 diagnostics；scanner 205、產品 18 項，全部 exit 0。 | artifact `16157795377` 原 ZIP 96730 bytes，SHA-256 `701a5e5f99e08c3ebfbae272b3a4291a50d508b8f1847451badc271004f362e6`；新的內容定址 bundle 保留原 bytes。 |
| [Registry contract job 147377722010](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867/job/147377722010) | PR head `59f9094`；實際 checkout 為 test merge `7d047e348b43002b9fd4434639de0d6912dbc542`，可信 base 為 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。三份新量測來源在線驗真成功；五組 self-test 共 98 項、exit 0。 | [原 ZIP、報告、完整 decoded log 與 API 原件](ci-registry/README.md)。這是該 job 的成功，整個 integration run 後來取消。 |
| [R06 48037021827](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021827) | head `59f9094`；card-archive 與 browser 兩 job success；native 前置 1、browser 5、card archive 6 個具名突變均 killed，相關 baseline／restored 通過。 | [成功原件](ci-r06/success-59f9094/README.md)。保存 card ZIP、完整 decoded job logs 及 API 原件；未下載／採入 14.58 MB browser ZIP，不能宣稱封存其全部內容。 |
| [Win32 48037021978](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021978) | PR head `59f9094`；實際 checkout 為 test merge `7d047e348b43002b9fd4434639de0d6912dbc542`，success；1 項 `_WIN32` 編譯與 scene-load stack guard。 | 這不是新 CLI 在 Windows 上的完整整合或 App 驗收。 |

### 前一次完整 integration 的失敗與取消

[Geometry integration 48037021867](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867) 最終為 `cancelled`。六片 native 在套件執行前的原 `evidence_records.py materialize` 因舊突變證據 stale 78 筆而失敗；repo evidence freshness 的同一原因也保留為失敗，native complete 缺少完整分片收據。已通過的 registry job 不改寫這些結果。

已確定需採入新完整突變原件後，這輪尚在執行的八組 browser jobs 被取消，canvas complete 因 cancelled 結果失敗。這輪不能記為完整 CI 綠燈。最終證據提交後的新一輪 Geometry integration，仍須對它真正 checkout 的來源通過原六片、browser 與完整覆蓋守門；上述獨立成功不替代它。

本機來源在線驗真曾遇 401、registry self-test 曾遇原 60 秒時限，均不記為本機通過；後來正式 registry CI 的獨立成功如上。重建暫存工作區沒有重造已遺失的補充本機 stdout／stderr；已提交的 T → P 原件及官方 CI 原件仍保留。

## 正式採入與本機原守門再核

在 `59f9094691e972309b50dc7abe7e56192ae06908` 的完整相關來源上，使用 repository 未修改的 `evidence_records.py adopt → check → materialize`，再執行原 `tests/mutate.py --check`，四步均 exit 0。當前完整視圖 152 筆，143 killed、1 crashed、5 equivalent、3 retired，其餘全 0。原始命令、stdout／stderr、來源及歷史 seed 還原核對見 [完整突變採入紀錄](ci-mutation/README.md)。

證據庫相對來源 head 新增 158 個檔案：78 candidates、78 原始 objects、1 origin summary 與1份壓縮原 ledger；既有 refs 未改寫。第一次原工具已原子發布，但外層記錄遇暫存容量不足、沒有保留下可證明該次 exit 0 的輸出，因此不宣稱那一輪成功；改用有空間的暫存位置重跑原命令，已保存第二輪 adopt 的成功與冪等結果（updated 0、retained 152），其後三步也取得實際 exit 0。沒有修改收據的來源 head、輸入雜湊或計數。

物化視圖僅供原嚴格檢查；結束後 `tests/mutants_results.json` 恢復為固定歷史 Git bytes：13985837 bytes，SHA-256 `0066e4c0f027edfddb0edd4a9d851596a33ff92e4b5abacffd09086bf8b01ad0`，對 HEAD 的 diff 為空，沒有將物化視圖提交到該固定路徑。

本機採入與 freshness 核對均如實保留 `binary_bytes_reverified=false`；完整執行檔 bytes 的核驗來自上方正式 CI supervisor。架構亦以未修改的原 `evidence_architecture.py check` 得 exit 0／`ok:true`，692 個完整輸入與官方 bundle 相符；[本機核對原件](ci-architecture-adoption-48037241535/README.md) 同時保留稀疏 checkout 缺少輸入時被拒絕的輸出，以及從 HEAD 補齊原 bytes 後的成功。這些採入檢查沒有重跑或改寫原 CI 執行紀錄。
