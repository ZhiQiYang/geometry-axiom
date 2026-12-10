# 盤點：面向代理的非結構化文字（main `16f64b65`，2026-12-04）

完整清單（1,058 個 Markdown／提示詞檔，12,467,065 bytes，逐檔位元組數）在同目錄 `inventory.tsv`。這個 repo **沒有** skill、cursor 規則、`.claude/` 或 `.cursor/` 設定。

## 一、依「會不會占用代理的上下文」分組

| 組別 | 檔案 | bytes | 何時進入上下文 |
|---|---|---:|---|
| 根目錄指示 | `CLAUDE.md` | 1,714 | 每次工作階段（Claude Code 自動載入） |
| 根目錄指示 | `AGENTS.md` | 26,291 | Codex 自動載入；Claude 依 `CLAUDE.md` 的指示自己開 |
| 被指示「開工先讀」 | `需求帳.md` | 116,326 | `AGENTS.md` 需求帳規則第 1 點要求每次開工先讀 |
| 被指示「開發前先讀」 | `geometry-guide/PRODUCT-VISION.md` | 7,579 | `AGENTS.md` 第一節要求先讀 |
| 自動化提示詞 | `.github/prompts/adversarial-review.md`、`openai-worker.md`、`api-worker.md` | 25,134 | 只由 workflow 餵給 API 模型，不進互動代理的上下文 |
| 規格（SSOT） | `公理層.md`、`geometry-guide/公理層-白話.md` | 582,176 | 按需閱讀 |
| 帳本與紀錄 | `BACKLOG.md`、`決策佇列.md`、`需求帳.md` | 992,103 | 按需閱讀（`需求帳.md` 例外，見上） |
| 流程文件 | `tests/*.md`（10 份）、`.github/scripts/EVIDENCE-CANDIDATES.md` | 261,294 | 按需閱讀 |
| 架構與設計文件 | `ARCHITECTURE.md`、`RISKS.md`、`design-qa.md`、`geometry-model-v2.md`、`geometry-core/*.md`、`geometry-web/README.md`、`geometry-guide/*.md` 等 167 份 | 2,977,352 | 按需閱讀 |
| 證據與歷史快照 | `evidence/**`、`tests/evidence/**`、`tests/release-evidence/**`、`geometry-web/docs/**`、`geometry-core/**/evidence/**`、`.github/evidence/**`，共 870 份 | 7,601,001 | 紀錄，不是指示 |

真正「每次都付費」的只有前四列：照現行規則開工，光是 `AGENTS.md`＋`需求帳.md`＋願景草案就是 150,196 bytes。本次稽核與消融的對象是這一塊。規格、帳本、證據是內容本身，不是對代理的指示，沒有列入刪除範圍。

## 二、`AGENTS.md` 逐節、逐項主張分類

分類：**重述**＝重述程式碼、型別或設定（刪除）；**可機械化**＝改成測試／lint 後刪除散文；**判斷**＝無法化約，簡潔時才列入保留候選。

| 節（bytes） | 主張 | 分類 | 處置 |
|---|---|---|---|
| 開頭（332） | 2026-09-18 的觸發事故（同時存在 5 份閱讀器） | 歷史 | 刪除；git 歷史可查 |
| 開發前先讀（603） | 先讀 `PRODUCT-VISION.md` | 判斷 | 縮成一句：它是待審草案，不是授權 |
| | 願景與條文有落差時先回報，不得自行改條文或實作 | 判斷 | 併入「條文是驗收基準」 |
| 需求帳 🔒（1,442） | 開工前先讀整份 `需求帳.md` | 判斷（成本 116 KB） | 不再要求整份先讀；需要時才開 |
| | 新需求當下記帳：原話、日期、出處；重提加一 | 判斷 | 保留候選 |
| | 回報寫 L0–L5；「完成」只指 L4 以上並附操作路徑 | 判斷 | 保留候選 |
| | 需求帳每列都有層級、層級表存在、表格不被改壞 | 可機械化 | `RequirementLedgerKeepsItsShape`（3 個測試） |
| | 狀態要當下查證；不默默暫停；層級變動同步更新 | 判斷 | 保留候選 |
| | 觸發事故三則 | 歷史 | 刪除；原話在需求帳開頭 |
| 不問技術問題 🔒（809） | 技術問題自己判斷；只問五類 | 判斷 | 保留候選 |
| 閱讀器只准一份（4,487） | 正典路徑唯一；不准離線版／手機版／精簡版／`dist/` | 可機械化 | `test_exactly_one_reader_artifact`、`test_no_build_output_next_to_the_reader` |
| | 零外部引用 | 重述 | `sync_axiom_reader.py:1139` 已有斷言 |
| | 五道完整性 assert 的逐條內容 | 重述 | `sync_axiom_reader.py` 的 `validate()`（1074–1097 行） |
| | 不能只改可見 HTML 或只改一份 JSON | 重述 | 同上；手改會讓 `--check` 失敗 |
| | `axiom-reader-design/`、`make_axiom_reader.py`、`閱讀器-設計規格.md` 已移除，不要恢復 | 可機械化 | `test_retired_reader_tooling_stays_removed` |
| | 版面判準改看 GEO-120 與第 11 流 | 重述 | `test_axiom_reader.py::test_geo120_decisions_are_not_regressed` |
| | 被要求做離線版時不做；例外要使用者當場同意 | 判斷 | 保留候選（一句） |
| 回報收件匣（2,127） | `start.ps1`、`runtime_version.py --probe`、重啟步驟 | 操作手冊 | 搬到按需閱讀的 `APP-RUNBOOK.md` |
| | 使用者提到回報先跑 `feedback_cli.py list`，不要請他重述；不刪回報資料夾 | 判斷 | 保留候選（一句） |
| SSOT 不得擅改（361） | `公理層.md` 是驗收基準；不從 C 碼反推；矛盾只回報 | 判斷 | 保留候選 |
| | 條文未定案前不得實作 | 判斷 | 保留候選 |
| | （條文被改動會被察覺） | 已機械化 | `AXIOM_SHA256` 釘值測試（`geometry-core/modeling/__init__.py` 等 9 處） |
| 改同步器補丁（1,328） | 每個補丁要登記標記；資料型標記先移除再插入 | 重述 | `PatchLog` 在 `rebuild()` 結束時驗；`test_every_patch_actually_lands` 等 4 個測試 |
| | 補丁腳本不用 shell heredoc | 操作手冊 | 搬到 `READER-BUILD.md` |
| CI 與合流（4,900） | CI 組成、突變與架構證據、合併條件、分工 | 重述 | 本節自述「不新增規則，細節以所連文件為準」；搬到按需閱讀的 `CI-AND-MERGE.md` |
| 已知地雷（1,685） | `surface N` 同占兩個 id 空間，不在 JS 自己算 id | 判斷 | 保留候選（便宜的 lint 寫不出來） |
| | `current_geometry.c` 是統一 CRLF、無 NUL | 可機械化 | `test_core_source_is_crlf_only_and_has_no_nul`、`test_core_source_is_protected_from_eol_conversion` |
| | root `.gitignore` 是允許清單制 | 重述 | 設定檔本身；保留一句提示 |
| | 同步後必須跑 `--check` 與閱讀器測試 | 已機械化 | CI 的 `py:test_axiom_reader` suite |
| | `公理層.md` 算雜湊前先正規化行尾 | 判斷 | 保留候選（一句） |
| | 帳本不可混用行尾 | 可機械化 | `test_ledgers_do_not_mix_line_endings` |
| 正典重建與驗證（1,127） | 三條指令；`--check` 不跑重建 | 操作手冊 | 搬到 `READER-BUILD.md`；一句留在保留候選 |
| Windows 上跑測試（6,515） | MSVC、SAC、bridge 重編、cdp_test | 操作手冊 | 搬到按需閱讀的 `tests/WINDOWS.md` |
| UI 減重 🔒（577） | 新增入口要寫明減項；常駐說明不超過 3 塊 | 判斷 | 保留候選（第二點理論上可做成 DOM lint，這次沒做） |

`CLAUDE.md`（1,714）整份是 `AGENTS.md` 的摘要，屬於重述；精簡後改成一行 `@AGENTS.md`，讓 Claude 與 Codex 讀同一份。

## 三、位元組去向

| | bytes |
|---|---:|
| 現行根目錄指示（`CLAUDE.md`＋`AGENTS.md`） | 28,005 |
| 改成測試後刪除的散文（重述＋可機械化＋歷史） | 約 9,000 |
| 搬到按需閱讀檔的操作手冊（五節） | 15,997 |
| 精簡後的保留候選（條件 B 的根目錄指示） | 2,966 |
| 最小版（條件 C） | 306 |

保留候選值不值得占用上下文，由同目錄 `PREREGISTRATION.md` 的消融實驗決定。
