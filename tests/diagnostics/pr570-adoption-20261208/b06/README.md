# B570-06 原始驗證封存

三個既有 suite 的來源測具已修正，原計數與所有拒絕守門保留。此包保存本機原 T／P 與七組撤回的 JSON、完整 log、三檔差分及必要直接來源，供核對與重現。

| 原 suite | T | P | skip |
|---|---:|---:|---:|
| `py:test_identity_host_gate_shape` | 4 / 5，1 fail | 5 / 5 | 0 |
| `py:test_pr353_legacy_snapshot` | 6 / 7，1 fail | 7 / 7 | 0 |
| `py:test_domain_source_pins` | 13 / 16，3 failed parents | 16 / 16 | 0 |

## 範圍與來源

原實跑的獨立副本 HEAD 是 `57570e0b52fa7f892b39d2b3697800aad972db3d`。副本含先前準備的無關 B07 成本／測具覆層；本包 `b06.patch` 只含以下三檔，沒有採入該成本覆層。三套都由原 `tests/_unittest_runner.py` 直接執行，不進 `run_all` 的分片規劃或成本更新。

整合前另讀回 `7fda2994249f07f3ee92dead62e2bc3c07379b3a`。原 GitHub compare 的 16 個變更路徑均屬 B07 成本、收據或測具，沒有本包三目標或所附直接來源；三目標的原 blob 也逐一讀回相同。此讀回不冒充在 7fda 重跑原測試。摘要在 `base-readback.json`。

| 檔案 | 原 blob | 修正 blob |
|---|---|---|
| `tests/test_identity_host_gate_shape.py` | `173148c931d518ae16140912ff07c3feead04557` | `c06ff05548afec48fdabb382199bce4e266a809c` |
| `tests/run_pr353_compat_mutations.py` | `24900994e337f7b50595553dc8fbe94869ebb638` | `9f64d111af8edbfa8a34bf9f23932573db74eaa0` |
| `tests/test_domain_source_pins.py` | `f1b95f97865f7d28a3c34cfa3378ea7f59a44932` | `5f84bbc3872596446e193848bec354981ded71be` |

修正分別為：在 GDI 真呼叫點鎖住 `emit_scene_file`，再檢查 helper 的去識別與原旗標復原順序；補齊 PR353 current reader 實際需要的兩個 CJS 模組；補齊 scenario verifier 已讀取的三個檔案，維持獨立的完整相對路徑／LF 正規化雜湊預期，並逐檔確認同 size／mtime 下內容改變仍改變 pin。

## 七組原撤回

每組依序為原 P、撤回、復原。全部 `0 / 1 / 0`，撤回都抵達指定既有測試的 assertion failure，沒有以 import error、skip 或崩潰充當失敗。完整原報告與 log 位於 `withdrawals/`。

| 撤回 | 具名失敗測試 | exit sequence |
|---|---|---|
| `gdi_helper_caller` | `test_gdi_wires_gate_before_apply_and_sets_flag_once` | `0 / 1 / 0` |
| `gdi_helper_deidentification` | `test_gdi_wires_gate_before_apply_and_sets_flag_once` | `0 / 1 / 0` |
| `pr353_exact_values_dependency` | `test_formal_snapshot_reads_all_seven_without_git_or_override` | `0 / 1 / 0` |
| `pr353_reconstruction_dependency` | `test_formal_snapshot_reads_all_seven_without_git_or_override` | `0 / 1 / 0` |
| `scenario_carrier_store_pin` | `test_scenario_keeps_relative_path_lf_pair_digest` | `0 / 1 / 0` |
| `scenario_carrier_edit_pin` | `test_scenario_keeps_relative_path_lf_pair_digest` | `0 / 1 / 0` |
| `scenario_reassociation_pin` | `test_scenario_keeps_relative_path_lf_pair_digest` | `0 / 1 / 0` |

暫改的 `current_geometry.c`、`scenario_verify.py` 與 PR353 copy list 均於各輪復原；最終來源 blob 與撤回前完全相同。這是來源形狀、Node reader closure 與 pin plumbing 的測試。沒有執行原生視窗、native executable 或瀏覽器；domain suite 原先即明標 hash-only synthetic native boundary。`acceptance=false`，不充作 GitHub CI 成本或 App 驗收。

## 封存內容與完整性

- `runs/`：三套原 T／P 的 runner JSON 與完整 log。
- `withdrawals/`：七組 control／mutant／restored 的原 JSON、log 與彙整。
- `sources/T/`、`sources/P/`：三個改動檔案的原始 bytes。
- `sources/reference/`：直接裁判、read-back／fixture／新增依賴與原 suite／成本宣告。
- `b06.patch`：只包含三個 B06 測具檔的精確差分。
- `validation.json`：實際命令、原報告、來源及範圍。
- `manifest.json`：逐項 bytes、SHA-256、Git blob；列出除 manifest 自身以外的每一個成員。
- `reproduce-withdrawals.py`：本機實際執行的撤回驅動；重現時需調整其工作目錄，保留原檔便於逐字核對。

`original-validation.tar.xz`：227,400 bytes，84 個檔案，SHA-256：

```text
bd2dcf6a1a15f97e60278bdae00fd1c81c24a1d3602d2195c54dfed7f8d261bd
```

封存不是整個 repo 的替代快照；重現需完整 checkout 所列 base，套入 `b06.patch`，再執行 `validation.json` 的原三個 runner 命令。原固定 legacy fixture／historical costs 保持原件，suite 計數仍是 5／7／16；沒有新增成本、改時限或刪斷言。最後自然 CI 與重新產生的 ME 由整合候選的真 head 另行核收。
