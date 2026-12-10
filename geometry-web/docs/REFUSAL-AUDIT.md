# 拒絕出口稽核：H5 的第一批十則訊息

本文件是 [H5](https://github.com/ZhiQiYang/geometry-axiom/issues/535) 重基底後的交付快照，基底為 `1f0716dfaa74ca86ad607e08e6e6a1016c7284cf`，來源為 [PR #499](https://github.com/ZhiQiYang/geometry-axiom/pull/499) 的 `25dabb8f8f19d8f7a5bf7d64b49d239655f7a71a`。行為依據仍為 [公理層.md](../../公理層.md)，使用者對照表見 [REFUSALS.md](REFUSALS.md)。本文件不提升需求帳的驗收層級。

## 1. 歷史採證與本次登錄分開

PR #499 原 head 已採入三個 native suite 的 census／成本／引用及 P4924 的 39 次斷言與成本；原文件仍稱它們 pending、0／null，會誤導讀者。本 H5 只移植來源與測試，使用官方 initializer 重新登錄候選，沒有移入舊證據或手填新成本。以下兩欄直接讀取各自 Git／工作樹 JSON 生成；是此交付快照，不把兩次執行混為一件事。後續正式採入值以最右欄的來源片段為準。

| 登錄 | 原 PR #499 固定 head | 本 H5 交付快照 | 當前來源 |
|---|---|---|---|
| `node:refusal_message_contract` | `count`／13 | `pending-ci-census` | [node__refusal_message_contract.json](../../tests/suites.d/node__refusal_message_contract.json) |
| `py:test_refusal_diagnostics` | `count`／11 | `pending-ci-census` | [py__test_refusal_diagnostics.json](../../tests/suites.d/py__test_refusal_diagnostics.json) |
| `py:test_refusal_inventory` | `count`／16 | `pending-ci-census` | [py__test_refusal_inventory.json](../../tests/suites.d/py__test_refusal_inventory.json) |
| `P4924` | `ci-capture`／39；已有成本引用 | `candidate`／0；cost=null；balance=null | [P4924.json](../cdp_sections.d/P4924.json) |

三個 suite 的宣告由 `tests/native_registry.py --init-suite` 產生；diagnostics 因執行 Node consumer，明確宣告 `execution.needs_node=true`。P4924 由 `canvas_registry.js stage-module` 產生，架構排除片段由既有 fragment encoder 產生並綁定測試來源的 LF SHA-256。新增候選不改歷史斷言總數、上限、時限或 byte pin；歷史集合與新登錄的分界由 H5 共用守門處理，沒有逐案追加歷史扣除名單。

## 2. 這次實跑與未驗

| 層次 | 這次結果 | 證據界線 |
|---|---|---|
| Node 先紅後綠 | T：14 案中的 11 個具名 assertion 紅、3 控制綠；P：14／14 | 出貨 formatter、真正 query closure、無 preview 的 commit 拒絕分支。有限 DOM／transport 接縫不等於 App 實機。 |
| 原生先紅後綠 | T：十個 MESSAGE assertion 紅、memory 正控制綠；P：11／11 | 真正式 bridge 拒絕、出貨呈現函式、修正後原生續行及獨立 observer 比較。 |
| 掃描器回歸 | 16／16 | 詞法／AST 盤點工具正負控制，不代表掃描出的出口已動態觸發。 |
| 具名撤回 | 23 組各自 0／1／0 | 每組在隔離副本保留 before／withdrawn／restored 原始輸出，撤回只接受指定 assertion，import／timeout／程序錯誤不計通過。 |
| Chromium 1400×900、390×844 | **未驗** | P4924 測試來源已交付；本 H5 未跑瀏覽器，也沒有正式 count／cost／golden／完整 CI。PR 原先的 Chromium 執行不能算作本次結果。 |

原始命令、結束碼、標準輸出、錯誤輸出及測試自產 JSON，收於 H5 交付附件的 `h5-message-evidence/`。本文件是讀取原件後的說明，不是手寫正式 CI 收據。

## 3. 固定基底的靜態盤點

使用 [z4_refusal_inventory.py](../../tests/diagnostics/z4_refusal_inventory.py) 對 `1f0716dfaa74ca86ad607e08e6e6a1016c7284cf` 重新執行。`source_ref` 是被掃描版本；輸出中的 `head` 為執行掃描器的 T checkout `97ec87de2ba013622535f964222c5c9af55fca8a`。兩者不同是明示設計，不改欄位假裝同一版本。

| 指標 | 這次掃描原件值 |
|---|---:|
| `scanned_files` | 618 |
| `excluded_files` | 4967 |
| `sites` | 5130 |
| `candidates` | 9110 |
| `distinct_literal_codes` | 574 |
| `same_code_wording_groups` | 208 |
| `files_with_lexical_gaps` | 70 |
| `unsupported_platform_files` | 9 |
| `runtime_verified_sites` | 0 |

JSON SHA-256：`69b14b803abca408c8f5b693034c416ba96daecbb33fad8e5524bb6681f59799`。Markdown SHA-256：`7dbe2fd8fe2ffa970b4ed41d05e5dd1761ff6311ec404f9e6a1813c23fd2c27c`。以上數字由原件 `summary` 產生；出口、候選和不同文字群組不能合計為使用者可見拒絕總數。`runtime_verified_sites` 維持 0，沒有把十案測試結果回填成靜態掃描器的動態證據。

Python AST 與 C／JS 詞法掃描沒有執行前處理器、完整型別解析或呼叫圖；模板插值、間接呼叫、巨集、平台啟動腳本及 consumer 傳播仍有明示缺口。含中文不等於說明正確，同碼不同文字不等於同一原因。`R386_*` 等工具碼不冒充公理條號。

## 4. 十案的來源與語意

真原生夾具見 [z4_refusal_cases.json](../../tests/fixtures/z4_refusal_cases.json)。前八案把真 preview 回覆交給 [reference-ui.js](../reference-ui.js)；後兩案把真 query 回覆交給 [grid-rule-lines.js](../grid-rule-lines.js)。[Node 契約](../../tests/test_refusal_message_contract.js) 另執行同檔真正的 live query 和 [grid-system-workspace.js](../grid-system-workspace.js) 的無 preview 硬拒絕出口，並檢查未知原文不被改寫、沒有 cancel／commit 請求。

| 拒絕分支 | 已核對的語意與條文 |
|---|---|
| DIVISION_NOT_EXACT、DIVISION_RANGE | I25a 的精確等分、每軸 1～65 且至少一軸大於 1；不把 pitch 自動取整。 |
| SOURCE_KIND | 此完整原文是來源型態限制；缺服務能力的同碼變體保持原文。 |
| RULE_OVERLAP | I25a 的同格互斥；對使用者採現行選單用語「每個主格」，不用「全域規則」。 |
| RULE_REFERENCED、RULE_MISSING | 已引用規則不能改定位身分；缺可靠操作上下文時不猜不存在規則的位置。 |
| MANUAL_CONFLICT | D19／I25a 的手動子格與來源子規則互斥；`parent` 是父網格 ID，主格另由 `(i,j)` 索引辨識。 |
| INDEX_RANGE、SELECTOR_MISS | 正式子線索引必須存在、規則必須涵蓋指定主格；不以抽樣畫面順序代替身分。 |
| QUERY_CAPACITY | R32 顯示 exact 的完整所需數與上限；保留超過 JS 安全整數的十進位字串，不把 sample 當完整清單。 |

主文固定「位置／原因／修改」，診斷區保留原始 code、條文及完整 raw。只有一層已知 native `line N: ` 包裝可以去除供比對，顯示原文仍逐 byte 保留；未知後綴、錯上下文與同碼其他原因均回退原文。

網格 live query 的兩個出口都使用分行說明，多則訊息以空行區隔。[app.css](../app.css) 保留換行與長字串折行；[workspace-height.css](../workspace-height.css) 為窄畫面的多行通知提供可捲區。CSS 與 1400／390 測試來源已核對；實際版面 **未驗**。

## 5. 零寫入證據的邊界

[z4_history_bridge.c](../../tests/diagnostics/z4_history_bridge.c) 只在測試輸入邊界增加觀測，include 未改動的正式 bridge；正式出貨 binary 另跑。每案先建立非空 undo／redo，再以 `memcmp` 比較 World 本體、所有有效占用的 undo／redo snapshot、size／capacity／count／head／group flags／definition revision。SHA 只供輔助核對，沒有用 dump 或 dirty flag 代替逐位元比較。以下由本次十份 `*-memory.json` 讀取。

| 案例 | World bytes | 有效 history bytes | undo／redo |
|---|---:|---:|---:|
| `Z4_01_DIVISION_NOT_EXACT` | 7061472 | 21184416 | 2／1 |
| `Z4_02_DIVISION_RANGE` | 7061472 | 21184416 | 2／1 |
| `Z4_03_SOURCE_KIND` | 7061472 | 21184416 | 2／1 |
| `Z4_04_RULE_OVERLAP` | 7061472 | 28245888 | 3／1 |
| `Z4_05_RULE_REFERENCED` | 7061472 | 63553248 | 8／1 |
| `Z4_06_RULE_MISSING` | 7061472 | 28245888 | 3／1 |
| `Z4_07_MANUAL_CONFLICT` | 7061472 | 56491776 | 7／1 |
| `Z4_08_INDEX_RANGE` | 7061472 | 91799136 | 12／1 |
| `Z4_09_SELECTOR_MISS` | 7061472 | 28245888 | 3／1 |
| `Z4_10_QUERY_CAPACITY` | 7061472 | 28245888 | 3／1 |

前八案拒絕與取消後、後兩案唯讀拒絕後，四類比較全一致；成功修改正控制均能辨識改變。正常 bridge 另比對 dump、objects／references／newid wire bytes、revision 與公開 undo／redo 續行。

未使用 ring slots、rollback scratch、preview allocation、全部程序記憶體、任意檔案／localStorage、群組先前已成功子交易、確認已送出而回覆未知及確認後讀回失敗，均不包含在這十案的零寫入宣稱。上述 ABI byte 數是此建置觀測，不是公理或跨平台規格。

## 6. 範圍與後續

本片不修改 native 拒絕規則、API schema、候選 owner、確認條件、正式歷史、公理或正典閱讀器。新 formatter 是正式 H 層產品來源，不為通過架構守門把它排除。

全庫每個出口的動態稽核仍未完成。`V_CUT_PRIORITY` 的多種原生原因可能被舊前端一律解成角色錯誤，是原 PR 記錄的源碼候選，尚未在本 H5 動態確認；其他能力／容量變體與生命週期錯誤仍須分別驗證。第二批二十則由 H5 的 Y6 片承接，不把兩批之外的出口寫成已修。拒絕後已寫入或卡住的全產品反例與不存在性，均不能由本片推得。

正式 native census／成本、P4924 兩寬瀏覽器、合流後完整守門與 L4 使用者核對，仍按原流程完成；不能以本地綠燈或歷史採證代替。
