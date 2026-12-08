# #381 A1：目前測試定義的正式 Native count／cost

本目錄保存重新量測後的目前正式成本來源。測量 head 是
`41e0a8e4de2f817e3e93a218c7fd9432a17fd4ab`；測試已改成完整 gzip 保存及解壓逐 byte 比對，
其 bytes 與前一次測量不同，因此沒有沿用舊 script binding 的成本。

## 官方結果與規劃上界

| 欄位 | 原件值 |
| --- | --- |
| Workflow | Native suite measurement |
| Run／attempt | [48034518962](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034518962)／1 |
| Job | [147367752021](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034518962/job/147367752021) |
| Artifact | `16155568265`，`native-suite-measurement` |
| Measurement head | `41e0a8e4de2f817e3e93a218c7fd9432a17fd4ab` |
| Suite | `py:test_geo381_key_exact` |
| 實際結果 | **3／3 passed，0 failed，0 skipped，child exit 0** |
| Suite row elapsed | `34.702239751815796` 秒 |
| Runner elapsed | `155.136969988` 秒 |
| 原 report | `source_stable=true`、`census_pending=true`、`acceptance=false` |
| Planning upper | **65,000 ms**，`ceil(34.702239751815796 + 30) × 1000` |

planning upper 是依同一公式重新取得的成本餘裕，不是測試期限；suite 的 **1,200 秒 timeout**
保持原值，沒有放寬任何既有斷言或時限。官方 `expected_candidate` 仍為 3 tests。

原 ZIP 為 1,813 bytes，SHA-256 與官方 artifact API 的 digest 相同：

```text
dd25aaf4fc14a19cf8f36d2d77d232ce7dfb383e21891dbbe26171990e714756
```

## 原 importer 與 ZIP-only 傳輸

官方 ZIP 透過 GitHub connector `download_workflow_artifact` 取得，再以 urllib 保存檔案參考，
敏感簽章 URL 未納入證據。前一次 run 已實際確認匿名 CLI 在 ZIP endpoint 遇 HTTP 401；本次
依已確認的傳輸條件直接使用授權的 ZIP-only callback，**沒有宣稱本次又執行一次 CLI 401**。

`import_with_connector_zip.py` 呼叫未修改的 `native_registry.import_ci_cost`。callback 只在
本 artifact 的 ZIP endpoint 返回下載原件，並先核對原 `_github_bytes` 取得的官方
artifact.digest；job、artifact metadata、run attempt、checkout commit 四個 endpoint 都仍
呼叫原 `_github_bytes`，回傳 bytes 原樣保存在 `official-api-originals/`。

原 importer 與全部原 validators 照原流程核對 source binding、report/count/result、
run／job／attempt／checkout／artifact 身分、ZIP digest 及成本餘裕。導入 exit 0，stderr 為空，
原件與實際輸出見 `transport.json`、`import-stage.stdout.log`、`import-stage.stderr.log`。

## 採入範圍與目前來源綁定

原 importer 本次產生兩份 stage 原件，均已逐 bytes 採入：

| 路徑 | 作用 |
| --- | --- |
| `tests/native-costs.d/py__test_geo381_key_exact.json` | 目前 active cost：65,000 ms，指向本次新收據 |
| `tests/registry-evidence/native/405ec385bd138c080f14fd4d7124be7aab0f9f4821ffb62150ab9b844cdba66b.json` | 本次原 importer 產生的內容定址 CI receipt，含原 API bytes 與原 ZIP |

本地 `tests/suites.d/py__test_geo381_key_exact.json` 在導入前已是 count=3，且與新官方 census
完全相同。因此原 importer 沒有另產生 descriptor；這個檔案保留原 bytes，沒有重造 pending、
手填 census 或為湊三個 stage 檔而另造資料。`source-binding-check.json` 記錄該核對及其 hash。

採入前後均使用原 `native_registry.measurement_binding()`，目前 suite 宣告與測試檔的 binding
都符合新官方 report。綁定檔案是 `tests/test_geo381_key_exact.py`，大小 **14,398 bytes**，SHA-256：

```text
c6138e853810f55bcfcf97a92dde47831f9aa32f01163c7a1655493c0032ff83
```

成本 binding 不包含 `geometry-core/kernel/source.c`，但本次測試檔本身已變，故必須重新量測。
本張量測只證明該固定 head／suite 的正式執行與成本，不代表 native 六片、complete coverage、
X7 預算、K 獨立審查或後續 head 的全量產品驗收。

## 歷史保留與原件索引

前次 run `48030274002`（head `1da3b154…`、舊測試 SHA `a5fc9eda…`）的原件保留於
`../ci-historical/`，其原 receipt `c6aa7262…` 也保留作歷史；目前 active cost 不再引用它。
歷史目錄中的原 API、ZIP、report 與當時紀錄沒有改成新來源資料。

- `report.json`、`logs/`、`native-suite-measurement-48034518962.zip`：本次官方原件完整 bytes。
- `artifact-members.json`：原 ZIP 四個成員的 bytes／SHA-256。
- `official-api-originals/`：四個官方 API 原始回傳 bytes。
- `job-147367752021.connector-decoded.log`：官方 job log 經 connector 解碼後，原樣以 UTF-8 保存；原測試檔 bytes 仍以 ZIP 內檔案為準。
- `transport.json`、`import-stage.*.log`、`import_with_connector_zip.py`：本次實際傳輸與原 importer 執行紀錄。
- `copied-files.json`、`source-binding-check.json`：本次逐 bytes 採入及原 binding 核對，並非另一次 suite 執行。

這次收集／採入只做網路傳輸與輕量 JSON／digest 驗證，沒有在本機跑 CPU suite 或 benchmark，
沒有更新 K pin，也沒有執行全 repo freshness 掃描。所有原件保留 measurement head，沒有重標
成較新的執行來源。
