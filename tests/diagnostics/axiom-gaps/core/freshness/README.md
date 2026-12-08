# 原正式突變收據 freshness 核驗

**結果：未完成，不能宣稱正式突變收據 fresh。** 原 `evidence_records.py materialize` 實際執行 38.608 秒後收到 `SIGKILL`（子程序 returncode `-9`），原 stdout 與 stderr 均為空。沒有產生通過原嚴格裁判的視圖，因此未執行後續 `tests/mutate.py --check`；也沒有直接拿 frozen seed 的結果冒充物化後的核驗。

本次只做收據核驗，沒有重跑正式突變。中止的確切來源未確認，不能把沒有診斷文字的 `SIGKILL` 自行寫成原裁判發現 stale 或確定 OOM。可讀環境未提供 cgroup memory counters。

## 完整原件與實際嘗試

稀疏 checkout 沒有 `.github/evidence`，因此從同一個 Git HEAD 逐一讀取原 blob，保存全部 `refs`、全部 `candidates`、固定 seed pin 及它們所引用的全部 CAS objects、origin summaries、壓縮原 ledgers。沒有依新舊或預期 freshness 過濾候選，沒有更改任何 blob。原物化器自行選取及核驗候選。

| 類別 | 檔數 | Bytes |
|---|---:|---:|
| refs | 150 | 11,091 |
| candidates | 1,497 | 517,209 |
| referenced objects | 1,497 | 152,199,951 |
| referenced origins | 13 | 148,629 |
| referenced gzip ledgers | 13 | 34,246,370 |
| seed pin | 1 | 299 |
| 合計 | 3,171 | 187,123,549 |

原件完整放入 `/tmp` 的獨立暫存目錄後，使用原 CLI 的 `--store`、`--destination` 參數執行 materialize。失敗後清除這份可重建的外部副本。沒有修改輸入集合來避開失敗，也沒有改原工具、原 seed 或產品。固定 seed 的前後 SHA-256 仍為 `0066e4c0f027edfddb0edd4a9d851596a33ff92e4b5abacffd09086bf8b01ad0`；原五支工具的前後雜湊一致，保護檔案的 Git diff 為空。

- [result.json](result.json)：實際命令、回傳碼、時間、前後工具及 seed 雜湊。
- [materialize.receipt.json](materialize.receipt.json)：原物化命令的執行收據。
- [原 stdout](materialize.stdout)、[原 stderr](materialize.stderr)：均為原始空檔，未填入推測診斷。
- [store-manifest.json](store-manifest.json)：完整 refs／candidates 清單與每個必要原件的 Git blob id、bytes。
- [resources-after.json](resources-after.json)：中止後可讀資源資訊與保護檔案 diff。
- [counts.json](counts.json)：現行表與 frozen seed 的筆數；只是盤點，不是 freshness 證明。不能把需求提到的歷史 78 筆直接當成現行完整表的筆數。

可重跑的 [run_original_check.py](run_original_check.py) 只負責提取原件與呼叫兩個原 CLI。若 materialize 成功，它才會短暫將通過原裁判的視圖放到原 `tests/mutants_results.json` 路徑，執行原 `--check`，並在 `finally` 還原原 seed 檔本體。本次因物化失敗，沒有換入任何 ledger。

## C fixture 的 native registry measurement binding

此項另做了只讀核對，沒有調整測試或 registry 規則。原 `native_registry.py` 對 `unittest` 強制 `files` 只有一個 Python 入口檔；`measurement_binding()` 只對 `record.files` 列出的檔案計雜湊，沒有遞移追蹤該 Python 測試編譯的 C fixture。

| suite | measurement binding 所列檔案 | 另行編譯而未列入 binding 的 fixture |
|---|---|---|
| 新增 `py:axiom_gaps_core_native` | `tests/integration/axiom_gaps_core_native.py` | `tests/integration/axiom_gaps_core_native.c` |
| 既有 `py:test_geo261_native_grid` | `tests/test_geo261_native_grid.py` | `tests/geo261_grid_harness.c` |
| 既有 `py:test_geo261_wood_contacts` | `tests/test_geo261_wood_contacts.py` | `tests/geo261_contacts_harness.c` |
| 既有 `py:test_geo261_wood_world_validation` | `tests/test_geo261_wood_world_validation.py` | `tests/geo261_world_validation_harness.c` |

所以新增 suite 符合現行 schema 與上述既有模式，但 **不能由 measurement binding 宣稱 C fixture 受到遞移 freshness 綁定**。本次 axiom-gap 的獨立突變收據另有 Python 與 C 測試原件的雜湊；兩種證據的作用不同。實際呼叫原 `measurement_binding()` 所得內容與 fixture 雜湊完整保留在 [native-registry-binding.json](native-registry-binding.json)。
