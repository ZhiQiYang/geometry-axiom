# Registry contract 成功原件：head 59f9094

[Geometry integration run 48037021867](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867) 的 [registry contract job 147377722010](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867/job/147377722010) 已 `completed/success`，attempt 1。原命令為：

`python3 -B tests/registry_migrate.py check --self-test --report /home/runner/work/_temp/registry-contract.json`

整體 workflow 後來為 `completed/cancelled`；本目錄保存的是該 job 已完成的獨立成功，不能據此宣稱六片 native、八組 browser 或整個 Geometry integration 通過。

本目錄是在 executor 暫存遺失後，重新從 GitHub 取得同一正式 run 的 log、API 與 artifact 原件。沒有重跑測試，也沒有重建遺失的本機 stdout／stderr。

## API head 與真正 checkout

- API 所指 PR head：`59f9094691e972309b50dc7abe7e56192ae06908`。
- 原 job log 的真正 checkout：test merge `7d047e348b43002b9fd4434639de0d6912dbc542`。
- 原 report 的可信 base：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`，來源為 `verified-test-merge-first-parent`。
- 新量測收據的原執行來源仍為前一產品 head `c56b0cea1de07ae82b4a2d59e40506bbce42c513`。這次 registry 在上述 test merge 在線驗證它們，沒有改寫量測來源 head。

## 原報告的實際結果

`registry-contract.json` 原件記錄：

- `native_cost_source_verification.status = verified`
- `verified_online = 3`，三份新增 Native suite measurement 來源實際在線驗真。
- `inherited_from_base = 26`
- `native_suites = 361`（登錄套件數）。
- 五組 self-test 全部 exit 0，共 **98 項**：

| 原子命令 | 原計數 | Exit |
|---|---:|---:|
| `tests/diagnostics/native_registry_contract_check.py` | 22 | 0 |
| `tests/diagnostics/canvas_registry_contract_check.cjs` | 1 | 0 |
| `tests/diagnostics/architecture_registry_contract_check.py` | 35 | 0 |
| `tests/diagnostics/registry_migration_contract_check.py` | 19 | 0 |
| `.github/scripts/test_canvas_slot_proof.py` | 21 | 0 |

## 原 artifact 與保存方式

[Artifact 16156954565](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867/artifacts/16156954565)，名稱 `registry-contract`，官方 ZIP 大小 **4290 bytes**。

已重新下載完整 `registry-contract.zip`；實際長度及 SHA-256 與官方 artifact metadata 完全相符：

`eefd5973de48672b0c709b4a5fba570ebca33b1e42649d164f116f70da422d37`

ZIP 唯一成員 `registry-contract.json` 直接解出原 bytes 保存，沒有重寫 JSON。完整 `registry-contract.job.log` 是 connector 回傳的 decoded job log；`run.json`、`jobs.json`、`artifacts.json` 為重新擷取的官方完整 JSON 字串直接保存的 UTF-8 bytes。`jobs.json` 與 `artifacts.json` 保存完整 collections，沒有把篩出的物件冒稱為單筆端點回覆。

`files.json` 僅是本目錄已保存檔案的 bytes／SHA-256 索引，不是另外產生的 CI 驗收收據。

