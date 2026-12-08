# R05 S1：正式 Native suite measurement 原件與傳輸來源

三次量測皆由 GitHub Actions 的原 `Native suite measurement` workflow 執行，checkout 為 `c56b0cea1de07ae82b4a2d59e40506bbce42c513`、attempt 1。原始 `report.json`、ZIP bytes 及 GitHub API 物件保存在 `tests/registry-evidence/native/` 的內容定址收據中。這是首次計數與成本量測，`acceptance: false`，不代表六片完整驗收或 App L4。

| Suite | Run | 原件實測 | 原件耗時（秒） | 規劃上界（毫秒） |
|---|---|---:|---:|---:|
| `py:test_r05_cutting_native` | [48034000098](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034000098) | 11／11，0 skip | 41.41749691963196 | 90000 |
| `node:r05_cutting_plan2` | [48034849412](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034849412) | 24／24，0 skip | 0.4132981300354004 | 5000 |
| `node:r05_takeoff_storage` | [48035010358](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48035010358) | 4／4，0 skip | 0.23932194709777832 | 5000 |

上界是呼叫者明示的排程餘裕，與原件實測分開；每個上界都由原 importer 驗證嚴格大於實測且小於 1200000 毫秒。三份原 `execution.needs_node: true` 均保留。

## GitHub connector 的傳輸適配

本次 connector 允許讀取官方 `/actions/runs/<run>/jobs`、`/actions/runs/<run>/artifacts` 完整 collection JSON，也能下載官方 artifact ZIP；其 URL allowlist 拒絕單筆 `/actions/jobs/<job>` 與 `/actions/artifacts/<artifact>`。**本次沒有取得這兩類單筆端點回覆，不將 collection 來源冒稱為單筆 HTTP 回覆。**

每份 `*.collection.json` 都是 connector 回傳的官方完整 JSON 字串直接編碼為 UTF-8，沒有換行補寫或重新序列化。`selection-adapter.py.txt` 保存實際使用的傳輸適配器：先以 JSON decoder 找到根層 collection 欄位，再依精確 ID 選取唯一完整物件，保留原始起訖 byte range，將該段原 bytes 交給原 `tests/native_registry.py::import_ci_cost` 的既有 `fetch` 介面。沒有自填或修改 job、artifact、count、seconds、head 或來源收據欄位。

`transport-provenance.json` 記錄完整 collection URL、ID、原件 bytes／SHA-256、精確 byte range、物件 SHA-256、ZIP SHA-256、原 importer 與適配器 SHA-256，以及原工具輸出的 stage 路徑與雜湊。`api_originals.job`／`api_originals.artifact` 的 bytes 可用記錄的範圍逐 byte 從這些 collection 原件重建。

三個 ZIP 均由 GitHub connector 的 artifact download 取得，且實際 bytes 的 SHA-256 完全符合官方 artifact 的 `digest`。run-attempt 及 git-commit API JSON 則由允許的官方單筆端點直接取得。原 importer、原 `_receipt_original`、來源綁定、計數、成本上界與摘要檢查都沒有修改。

## 採入與後續驗證

只有原 `import_ci_cost` 產生的三份 suite 宣告、三份 cost 宣告、三份內容定址 source 收據被原樣採入。首次正式計數依原 report 自動成為 11／24／4，不手改 `pending-ci-census` 或成本來源。

後續正式 CI 仍須以原 `native_registry.verify_ci_sources` 在線讀取真正的單筆 job／artifact、run attempt、checkout 與 ZIP，核對相同身分和完整 ZIP bytes。collection 傳輸適配與此份說明都不能替代該在線守門。
