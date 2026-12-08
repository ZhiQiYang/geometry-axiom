# 完整突變原件採入：來源 59f9094

## 正式來源與結果

[Mutation evidence run 48037241535](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535) 在 `59f9094691e972309b50dc7abe7e56192ae06908`、attempt 1 執行，四片 core、三片 bridge 及 [verify job 147400804715](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535/job/147400804715) 全部 success。原 supervisor 核驗完整 binary bytes、負向損壞反例、原始輸出與嚴格全表；原 `summary.json` 的 `binary_bytes_verified=true`、`full_table_strict_exit=0`。

152 筆／149 active：**143 killed、1 crashed、5 equivalent、3 retired**；survived、invalid、stale、blocked、unrun 全部 0。M20 的同一夾具連續三次存取違規，依原裁判列為 crashed，沒有混計為 killed。

| 原件 | 身分及實際 bytes 核對 |
|---|---|
| [官方完整 aggregate artifact](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535/artifacts/16160032256) | ID `16160032256`；ZIP 2626068 bytes；SHA-256 `dd2ff5021d516df76dcee868f85dab67e27003f9857a8d5a8b19cb3c2eab2c79`。 |
| `summary.json` | 原 bytes 11433；SHA-256 `078900bcefb4e0d1ae5f2fa10710c779124130c608136c4abe514da0dca96fbc`；本目錄直接複製原檔，沒有重寫 JSON。 |
| 完整 `mutants_results.json` | 原 bytes 14795647；SHA-256 `bcef897f1e1ecd6e6982115f8636a78123f2dda92d35d0bc0d55d66f610e464b`；由原 adopter 可逆壓縮保存於 `.github/evidence/mutations/ledgers/bcef897f1e1ecd6e6982115f8636a78123f2dda92d35d0bc0d55d66f610e464b.json.gz`。 |

官方 ZIP 已下載並核對上述實際長度與 digest。本目錄不再重複保存整份 ZIP 或七片大型 binary cache；完整原 ledger 已由正式 store 保留。此保存界線不影響原 CI supervisor 已做的 binary bytes 核驗，也不能稱為本機再次核驗 binary bytes。

`verify-complete-job.log` 是 connector 取得的正式 verify job 完整 decoded log，沒有裁切或改寫。`source-provenance.json` 是本次取得來源的靜態連結與雜湊索引，`store-files.json` 是新增 store 檔的本機 bytes／SHA-256／Git blob SHA 清單；這兩份索引不是冒充官方 API 原始回覆或新的 CI 收據。

## 原工具採入與再核

採入使用該 source head 的原 `evidence_records.py`、`tests/mutate.py` 及原依賴，未改來源、裁判、輸入閉包、記錄 seal、計數或任何收據 head。稀疏 checkout 遺漏的三份實際 C 依賴只從 HEAD 的原 Git bytes 補齊，路徑及 SHA 保存於 `hydrated-source-files.json`。

第一次執行原 adopter 已原子新增 store 檔，但外層命令紀錄寫入 `/tmp` 時遇 ENOSPC，stdout／stderr 為空，沒有可證明該次原命令 exit 0 的輸出。`attempt-1-environment-failure.json` 如實記錄原命令 exit code 未確認；沒有以空輸出補造成功。當時 store 無未完成 journal，從 6415 個檔增至6573，歷史 seed 尚未物化。

將觀察輸出改存有空間的 `/dev/shm` 後，重新使用相同原命令：

| 步驟 | 原命令（在 repository 根目錄） | 實際結果 |
|---|---|---|
| adopt | `python -B .github/scripts/evidence_records.py adopt --root . --artifact <完整 aggregate 目錄>` | exit 0；完整新原件仍先驗全表，已採入資料保持 fresh，updated 0、retained 152。 |
| check | `python -B .github/scripts/evidence_records.py check --root .` | exit 0；152 筆，所有不良／stale 計數為0。 |
| materialize | `python -B .github/scripts/evidence_records.py materialize --root .` | exit 0；只建立供原守門讀取的當前視圖。 |
| strict | `python -B tests/mutate.py --check` | exit 0；143 killed、1 crashed、5 equivalent、3 retired，其餘0。 |

`original-command-results.json` 是本機觀察器記錄的實際 argv、exit code、耗時與 stdout／stderr SHA。各步 `*.stdout`／`*.stderr` 是實際原輸出；本機守門的 `binary_bytes_reverified=false` 保持原樣。它們不是新造的正式 CI 收據，也不修改正式 CI 執行來源。

相對 source head 的 store 差分恰為 **158 個全新檔案／12232292 bytes**：78 candidates、78 objects、1 origin、1壓縮原 ledger。既有 refs 與既有內容均未改寫；仍 fresh 的歷史記錄保留。新檔以原 bytes 建 Git blobs，每個回傳 SHA 均與本地 Git blob SHA 相符。

## 固定歷史 seed

物化視圖只用於原嚴格檢查，沒有提交到固定歷史帳本。結束後從事前保留的 `HEAD:tests/mutants_results.json` 原 bytes 還原；`seed-restored.json`／`seed-restored.diff` 記錄：

- 原檔 13985837 bytes。
- SHA-256 `0066e4c0f027edfddb0edd4a9d851596a33ff92e4b5abacffd09086bf8b01ad0`。
- 對 HEAD 的 Git diff exit 0，差分為空。

`files.json` 僅是本目錄保存檔案的 bytes／SHA-256 索引，不是 CI 驗收收據。這些證據不替代最終 PR head 的完整 Geometry integration、獨立審查或 App 驗收。
