# #381 A1：官方 suite count／cost 與傳輸紀錄

本目錄保存新 suite `py:test_geo381_key_exact` 的正式量測原件與實際導入紀錄。
三份 importer stage 已逐位元組複製到 repo 對應位置；沒有手填 count、成本原件或來源收據。
這份證據只採入 suite 的 count／cost，不能當成後續產品 P 的全量驗收。

## 原正式量測

| 欄位 | 原件值 |
| --- | --- |
| Workflow | Native suite measurement |
| Run／attempt | [48030274002](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48030274002)／1 |
| Job | [147353205436](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48030274002/job/147353205436)，completed／success |
| Artifact | `16152749362`，`native-suite-measurement` |
| Measurement head | `1da3b15470f94b402294be0bf657057688521713` |
| Suite 結果 | 3 tests、3 passed、0 failed、0 skipped、child exit 0 |
| Suite 實測 | `24.14181351661682` 秒 |
| Report 狀態 | `source_stable=true`、`acceptance=false` |

原 ZIP 為 1,813 bytes；SHA-256 與官方 artifact API 的 `digest` 相同：

```text
acec3373b0e04c6060f380f3af5da1075571e9690bdb9dc75dc6299b9173bd73
```

規劃上界按 `ceil(24.14181351661682 + 30) × 1000` 取 **55,000 ms**。
這是分片成本的規劃餘裕，suite 的 **1,200 秒 timeout 未改**。expected 的 3 tests 來自官方
`report.json` 的 `expected_candidate`，不是由文件或本機預估填入。

## 實際傳輸及原 importer

1. 透過 GitHub connector `download_workflow_artifact` 取得官方 ZIP，以 urllib 保存回傳
   的檔案參考。敏感簽章 URL 未納入本目錄；原 ZIP bytes 未改。
2. 先實際執行原 `tests/native_registry.py --import-suite py:test_geo381_key_exact`，指定上表
   run／job／artifact、`--member report.json`、`--planning-upper-ms 55000` 與 repo 外 stage。
   job／artifact metadata 可由官方 API 取得；原 CLI 在 ZIP endpoint 遇 HTTP 401，exit 1。
3. 依原 `import_ci_cost(..., fetch=...)` 入口，只替代 ZIP endpoint 的傳輸：返回 connector
   取得的原 ZIP，且先與原 `_github_bytes` 取得的官方 artifact `digest` 比對。job、artifact
   metadata、run attempt、checkout commit 四個 endpoint 仍呼叫原 `_github_bytes`；其原始
   回傳 bytes 存於 `official-api-originals/`。
4. 原 `import_ci_cost` 及全部 validators 未改，照原流程驗證 source binding、實際 count、
   report、run／job／attempt／checkout／artifact 身分、原 ZIP digest 與成本餘裕。導入 exit 0，
   stderr 為空。`import_with_connector_zip.py` 保留當次傳輸 adapter，供查核；它不是新增 CI 入口。

原 CLI 失敗與成功導入的 stdout／stderr 分別保存在 `import-cli.*.log`、`import-stage.*.log`；
`transport.json` 記錄實際 endpoint、原件 bytes／SHA-256、傳輸方式與產生檔案。
以上檔案由外部執行原件逐 bytes 複製，因此仍保留當次外部工作目錄，不改寫成假執行路徑。

## 已採入的三份 stage

| 路徑 | 採入內容 |
| --- | --- |
| `tests/suites.d/py__test_geo381_key_exact.json` | 原 pending expected 由官方 census 導成 3 tests；execution 與 timeout 不變 |
| `tests/native-costs.d/py__test_geo381_key_exact.json` | `ci-report`，規劃上界 55,000 ms，指向原正式收據 |
| `tests/registry-evidence/native/c6aa72624bc9607c92c91d207800dab76b19d6b2fdab6612aeaa05225507edae.json` | 原 importer 產生的內容定址收據，含原 API bytes 與原 ZIP |

`copied-files.json` 記錄三份 stage 與本目錄複製原件的 bytes／SHA-256。採入時逐一核對目標與
來源完整 bytes 相同，沒有改寫任何官方 JSON 欄位、ZIP 或測試輸出。

## 目前測試來源的綁定範圍

採入前後均呼叫原 `native_registry.measurement_binding()`，以目前工作樹的 suite 宣告與測試檔
比對官方 `report.suite_binding`，兩次均相同；結果記在 `source-binding-check.json`。
實際綁定的檔案只有：

```text
tests/test_geo381_key_exact.py
```

該測試檔為 13,454 bytes，SHA-256：

```text
a5fc9eda3d6001e61123fcb190e3e06cf0050419019359c6b7fc70d2dcc6012d
```

原 registry 的成本 binding 綁 suite 的 name／execution／files 與測試檔 bytes，**不包含**
`geometry-core/kernel/source.c`。所以產品 P 後續的 inline 提示不會單獨使這張 suite 成本收據
失效；這也**不代表舊 measurement head 已驗過後續產品 P**。新版 P 的正式測試、逐位元組
差分、效能量測、K 獨立審查與完整 CI 各自需要對應證據。

## 原件索引與未執行項目

- `native-suite-measurement-48030274002.zip`：官方下載原 ZIP。
- `report.json`、`logs/`：ZIP 內四個原檔的完整 bytes；`artifact-members.json` 記錄 ZIP 成員。
- `official-api-originals/`：原 `_github_bytes` 取得的 job、artifact、run attempt、checkout API bytes。
- `transport.json`、`import-*.log`、`import_with_connector_zip.py`：實際導入傳輸及執行紀錄。
- `source-binding-check.json`、`copied-files.json`：本次原 binding 比對與逐 bytes 複製紀錄，均不是另一次 suite 執行收據。

此次原件採入沒有執行 CPU suite、benchmark 或全 repo freshness 掃描，沒有更新 K pin；
也沒有據此宣稱六片、complete coverage、X7 預算或後續 P 版本全量驗收通過。
