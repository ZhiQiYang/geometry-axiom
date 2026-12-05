# 對抗驗證（程式鏡頭）：I78 條文草稿第五版（決策包第 13 題）

- 對象：`io-clause-draft.md`（SHA-256 `4d5bb8af…1a02046`，454 行）、`fix-io5.md`、`fixio/candidate-tests/all-candidates.patch`（SHA-256 `ce657155…a7b1fe3b8`）。兩個雜湊都與報告相符。
- 基準：今日 `git ls-remote`：main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。
- 沒推、沒改任何分支、沒留言、沒改草稿或候選。主工作樹 `git status --short` 0 行。
- 環境：sparse worktree `vio5c/wt`（detach 在 `991c76b2c`，套候選）；native 都在 `unshare -Urm` 內跑（`vio5c/ns.sh`：`/tmp/geometry-tests` 綁 `vio5c/priv`，`/dev/full` 綁 `/dev/null`，先核 1,3 才跑）。結束時 `/dev/full` 仍是 `1, 7`。worktree、`priv`、`landing`、`sym` 都已刪。
- log：`vio5c/logs/`。突變腳本 `vio5c/mut.py`。

## 結論

- 候選 T1、T3 先紅後綠可重現；我自選的 4 個撤回都會紅；受影響 suite 全綠；沒有動 `tests/` 頂層 `*.py`。
- 有 1 項 blocking：第八節「核可後的落地步驟」照寫的去做，會讓建模執行器拒絕所有請求，main 也會紅。草稿說先例「分三個 commit」，但實際有第四個必要 commit。

## Blocking

### B1　第八節漏了「執行器公理版本對與採納鏈」這一步；照做會讓建模執行器全部拒絕

- 草稿 `io-clause-draft.md:435`：「先例：R09b 新增 I75–I77 時分三個 commit：條文、白話登記、閱讀器重建。I78 照做」。`fix-io5.md:50` 標為「先例（查證）」。
- 實際先例有第四個 commit：`359ef2e19`「驗證：登錄 R09b 條文的執行器公理版本對與採納鏈」，在 `4423f5b76..4d781c509` 的祖先鏈上。內容（`git show --stat 359ef2e19`，13 檔、+6908／−35）：
  - `geometry-core/modeling/__init__.py`：`AXIOM_REVISION`／`AXIOM_SHA256` 改成新條文 commit 與 LF 雜湊；舊版本對移入相容清單。
  - 採納鏈：`tests/make_r09b_approved_delta.py`、`tests/fixtures/r09b-approved-delta.json`，`tests/test_domain_decoupling_adoption.py` 加一層還原。
  - 其他來源釘：`run_axiom_mutations.py` 與其 `.json`、`tests/mutation_r14_repeat_panel.py` 的 `AXIOM_BLOB`、`tests/test_engineering_model_compatibility.py`、`tests/fixtures/q38j-b-native-model.json`。
- 我實跑第八節的步驟 1–3（在 scratchpad 的一份 main `16f64b652` 純檔案副本上，用 `git archive` 解出，不是 git 樹，也不是 SSOT）：
  - 條文插在 I77 物理理由之後、採納註記加在檔頭最後一則之後、`公理層-白話.md` 加 `## I78`／`(尚無白話)`。
  - `sync_axiom_reader.py` 重建 exit 0，`clauses` 225→226；`--check` exit 0；`tests/test_axiom_reader.py` `Ran 53 tests … OK`（`logs/land-sync.txt`、`land-check.txt`、`land-test.txt`）。這三步本身沒問題。
  - 但同一份副本上：
    - `tests.test_modeling_runtime -k hash`：插入前 `Ran 5 … OK`（`logs/base-runtime-hash.txt`）；插入後 `FAILED (errors=6)`，錯誤是 `ModelError: Axiom source changed without a corresponding executor version`（`modeling/__init__.py:216`，`AXIOM_VERSION`，`logs/land-runtime-hash.txt`）。`build_package` 每次都會呼叫 `_axiom_hash()`（`:280`），所以這是產品行為：每個建模請求都回 UNSUPPORTED。
    - `tests/test_domain_decoupling_adoption.py`：插入前 `Ran 20 … OK`；插入後 `FAILED (failures=6)`，6 項都是 `R09B_APPROVED_SOURCE: R09b requires the exact user-approved text`（`logs/base-adoption.txt`、`land-adoption.txt`）。
- 影響：
  - 第八節寫的是「I78 照做」，照做的結果是 main 紅、建模功能失效。這違反草稿自己「條文採納…」的前提，也和 AGENTS.md「狀態要當下查證才說」不合：先例被標成已查證，但數錯了 commit。
  - 這一步一定會改 `tests/` 頂層的 `*.py`（`test_domain_decoupling_adoption.py`、`test_engineering_model_compatibility.py`、`mutation_r14_repeat_panel.py`，可能再加 `make_i78_approved_delta.py`）。`tests/mutation_bridge.py:142-151` 的 `oracle_hash` 收 `tests/*.py`，所以落地時橋接突變收據會整批過期。第八節與第六節「證據影響」都沒提。
- 修法（改草稿文字，不必改程式）：第八節改成四步以上，把 `359ef2e19` 的工作列成必要步驟：
  - 更新 `AXIOM_REVISION`／`AXIOM_SHA256`，舊版本對移入相容清單；
  - 依核可原文產生並凍結 I78 的差異檔，在 `test_domain_decoupling_adoption.py` 加一層還原；
  - 更新 `run_axiom_mutations`、`mutation_r14_repeat_panel` 等來源釘，重產受影響的夾具；
  - 註明會改 `tests/` 頂層 `*.py`，突變收據要重產（需要維護方）；
  - 改掉「分三個 commit」「（查證）」的說法。

## 程式鏡頭

### 候選測試先紅後綠（獨立重跑）

| 測試 | head＋候選 | 紅（main 的產品檔換進來） |
|---|---|---|
| T1 `integration.test_io_readback_contract` | `Ran 4 tests … OK`（`logs/head-T1.txt`） | `web_bridge.c`、`model_base.c` 換成 main：`FAILED (failures=4)`，ftell、rewind、malloc、read 四個子測都是 `False is not True : I78A_BRIDGE_FAIL_CLOSED`。建模執行器那半在 main 也綠（修前就拒絕，草稿已標）（`logs/base-T1.txt`） |
| T3 `integration.test_scenario_cleanup_observation` | `Ran 7 tests … OK`（`logs/head-T3.txt`） | `scenario_verify.py` 換成 main：`FAILED (failures=6)`：`'SCENARIO_NATIVE_EXIT' != 'PASS'` ×3（含新的 writer 項）、`I78L_OWNER_IDENTITY_READER_MISSING` ×2、`1 != 2 : I78L_SINGLE_TERMINATE`（`logs/base-T3.txt`） |

- T3 連跑 8 次全綠，每次約 1.5 秒（`logs/rep1..8.txt`）；跑完沒有殘留的 `time.sleep(30)` 程序。
- 套 `units/A.patch` 後 T1 `Ran 4 tests … OK`（`logs/unitA-T1.txt`），與報告相符。

### 自選撤回（實作者與前兩輪都沒做過）

| 編號 | 突變 | 結果 |
|---|---|---|
| MX1 | `web_bridge.c:1066` 配置失敗時改給空字串（`if (!text) text = calloc(1, 1);`），回 `ok:true`、`text:""` | 紅：只有 `(fault='malloc')` `I78A_BRIDGE_FAIL_CLOSED`（`logs/MX1.txt`） |
| MX2 | `model_base.c:504` 不查倒帶回傳值（`(void)fseek(...)`），倒帶失敗後從檔尾讀到 0 位元組並回成功 | 紅：`(neutral=False/True, fault='rewind')` 兩項 `0 == 0 : I78A_MODEL_NONZERO_EXIT`（`logs/MX2.txt`） |
| MX3 | `scenario_verify.py:356-357` 對寫入執行緒改成無期限 `join()`（超過 5 秒期限才結束） | 紅：只有 `I78L_WRITER_UNFINISHED_NOT_PASS`，`'SCENARIO_NATIVE_EXIT' != 'PASS'`（`logs/MX3.txt`） |
| MX4 | `scenario_verify.py:349` `finally` 裡繞過 `stop()`，直接呼叫 `_stop_owned_process` | 紅：`1 != 2 : I78L_SINGLE_TERMINATE`（`logs/MX4.txt`）；另外 `reused_leader` 一項變 ERROR，是突變繞過了 `OSError` 處理的連帶效果 |

- 每個突變跑完都 `git checkout` 還原，再核 `git status` 只剩候選檔。

### 受影響的 suite

- diff 只碰測試檔：`tests/integration/` 5 個新檔與 `tests/test_write_safety.js`（#549 自己新增的檔）。另外跑覆蓋相關產品檔（`web_bridge.c`、`model_base.c`、`scenario_verify.py`、`atomic_output.inc`、`feedback.js`、`reference-workspace.js`）的 suite。
- head＋候選（`logs/suites.txt`）：`test_dump_io_contract` 4、`test_y7_io_failures` 2、`test_atomic_output_contract` 11、`test_model_output_contract` 3、`test_scenario_verify` 37、`test_host_write_contract` 4、`test_scenario_cleanup_contract` 3、T1 4、T2 1、T3 7 全 OK；`test_write_safety.js` 44／44、`test_feedback_events.js` 41／41、`test_identity_recovery_contract.js` 9／9。

### 候選補丁與證據影響

- v4→v5 逐檔比對：只有 T1、T3 兩檔不同，其餘 4 檔逐位元相同。補丁乾淨套在 head；套後 `tests/integration/` 5 檔與 scratchpad 候選檔 `cmp` 相同。
- 沒動 `tests/` 頂層 `*.py`：`git diff --name-only HEAD -- 'tests/*.py'` 0 行。
- `oracle_hash`：`tests/mutation_bridge.py:142-151` 只收 `tests/*.py`、`tests/*.c`（`glob`，不遞迴）；`tests/mutate.py:1036` 只收 `run_tests.py` 與場景檔。`tests/integration/` 的新檔不影響。
- `tests/test_write_safety.js` 是頂層 JS。`tests/mutation_r13_reconstruction_store.py:66-80` 的 `copy_sources` 會把頂層 `tests/*.js` 收進身分表；不過我找不到任何 suite 或 freshness 檢查讀它的收據（`grep mutation_r13` 在 `suites.d`、`run_all.py` 都 0 行）。T4 這一段 v5 沒改。
- 成本收據：候選不新增 canvas 段。P5356 仍未執行（草稿已標需要維護方）。
- 落地 I78 本身會讓 `oracle_hash` 收據過期，見 B1。

### 殘留的舊行為路徑（grep 同型程式碼）

- `scenario_verify.py` 是唯一的 `_run_bounded`；`killpg` 的其他命中都在 `.github/scripts` 與 evidence，不屬 (l) 的範圍。
- `tmpfile()` 讀回同型：`geometry-web/scene-import-bridge.inc:30-40`（`cmd_load_prepare`）用與 `emit_dump_text` 相同的讀回法，但 `:39` `fclose(file);` 不查回傳值，也就是片 10 修 dump 之前的寫法。它不在 (a) 的字面範圍（只管 dump、去身分 dump、建模執行器的標準場景），所以不違反條文。但草稿「刻意不寫」沒列它。列為 nonblocking。
- 其他 `tmpfile()` 位置（`transactions.inc:172`、`definition_import_bridge.inc:376`、`engineering_bridge.inc:8`、`panel_fill_builder_bridge.inc:282`）不是場景文字的讀回，沒細看（未查證）。

### 草稿新主張逐條核對（head `991c76b2c`）

- (l) 寫入執行緒：`scenario_verify.py:377` `any(... [*readers, writer])` → EXIT。相符。
- (l) 至多送一次：`:297-305` `stop_sent`。Windows 在 `:253-257` 的 `taskkill` 失敗後補一次 `process.kill()`；`:625-627` 走 `owns_process_group=False`。都與草稿相符。
- (b) 預設路徑：`current_geometry.c:10855-10856` `path_beside_source`，`:10848` 照抄 `--out`，兩者都經 `:10861` `emit_svg_three_views`，`:2641` `atomic_output_begin`。相符。
  - 匯出場景檔：`:4735` `GetSaveFileNameW` → `:4738` `emit_scene_file` → `:10900`。相符。
  - `emit_svg_three_views` 與 `emit_scene_file` 只有這兩個呼叫點（`grep`）。
- 符號連結：我重編實作者的探針（`atomic_output.inc` 取自 head）。連結指向一般檔時，`link` 變一般檔、內容是 `NEW`，`target` 仍是 `OLD`。另加一例：連結指向 FIFO 時 `begin=refused`，連結不動。與「刻意不寫」的敘述一致。
- `test_dump_io_contract.py:10-14`（RLIMIT_FSIZE、EMFILE）、`:109`；`sync_axiom_reader.py:789-798`；`公理層-白話.md:1442-1445`；`公理層.md:1608-1609`、`:2122`、`:2124`：逐行看過，都對。
- 全稿 `grep -nP '(?<![A-Za-z_])IO(?![A-Za-z_])'` 0 行。

## Nonblocking

- N1　`scene-import-bridge.inc:39` 的 `fclose` 不查回傳值，與片 10 修的 dump 關檔同型。這條不在 (a) 的範圍，建議在「刻意不寫」補一句，或在第七節開一張工單。
- N2　第三節採納註記照「檔頭最後一則之後」放。R09b（I75–I77）的先例沒有加檔頭註記（`公理層.md` 第一個 `I75` 命中在 `:2097`）。決策包指定要註記就照做；只是第八節的「照先例」與這點不一致，改 B1 時一起寫清楚。
- N3　T3 的 `I78L_WRITER_UNFINISHED_NOT_PASS` 靠 `target.__name__ == "write"` 認出寫入執行緒。程式改名時會變成假紅（不會假綠）。可接受，建議在註解寫明。

## 未查證

- Windows 的 `taskkill`／`process.kill()` 次數與符號連結行為（草稿已標）。
- B1 的落地演練只跑了 `test_modeling_runtime -k hash` 與 `test_domain_decoupling_adoption`。其他釘了公理雜湊的測試（`test_model_update.py:116`、`test_domain_source_pins.py:144`、`mutation_r14_repeat_panel`）沒跑，未查證。
