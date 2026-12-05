# I78 條文草稿第五版修正紀錄（決策包第 13 題）

- 依據：`verify2-vio4.md`（第四版驗證）與彙整者對 B1 的決定（採選項 (2)）。
- 基準：`git ls-remote` 今日 main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。
- `公理層.md` 沒碰。main 的 LF 版 SHA-256 `480708e9…1bcecd`，與 `fixio/io4/axiom-main.md` 相同；行號都指這份。
- 沒推分支、沒開 PR、沒留言。主工作樹 `git status --short` 0 行。
- 第四版備份：`fixio/io5/io-clause-draft.v4.md`（SHA-256 `1be288a4…aa54f7`）；候選備份 `fixio/io5/all-candidates.v4.patch`、`test_io_readback_contract.v4.py`、`test_scenario_cleanup_observation.v4.py`。
- 第五版草稿 `io-clause-draft.md`：454 行，SHA-256 `4d5bb8af…1a02046`。
- 環境：sparse worktree `fixio/io5/wt`（detach 在 `991c76b2c`，套候選），native 在 `unshare -Urm` 內跑（`fixio/io5/ns.sh`：`/tmp/geometry-tests` 綁私有目錄、`/dev/full` 綁 `/dev/null`）。做完已刪 worktree 與私有目錄；`/dev/full` 仍是 `1, 7`。
- log：`fixio/io5/logs/`。

## B1（blocking）：(a) 的診斷碼 —— 照決定改

決定：(a) 對橋接與建模執行器都不規定診斷碼，只規定請求失敗、不回傳文字或快照、錯誤非空、建模執行器非零結束、不改 World。

改動：
- 條文 (a) 改為：「…橋接失敗時不改 World；建模執行器失敗時以非零狀態結束。本款不規定失敗的狀態與診斷碼，兩者依既有條文。」
  - 第四版還要求建模執行器「回 UNSUPPORTED」。決定的清單沒有它，所以一併拿掉。狀態也是 I33 管的（「UNSUPPORTED…不誤報為 INVALID」，`公理層.md:1608-1609`）。若彙整者要留 UNSUPPORTED，見 `impl-io5.md`「需要維護方的事」。
- 第三節「與 I33 的重疊」整段改寫：
  - 列出 B1 的事實：建立失敗測試用 EMFILE、寫出失敗用 `RLIMIT_FSIZE=0`（`test_dump_io_contract.py:10-14`），`web_bridge.c:1058-1059` 註解寫「磁碟滿、檔案大小上限」；I33 沒寫是否含執行時環境耗盡。
  - 寫明 I78 不規定碼與狀態，歸屬依 I33 等既有條文；不新增碼。
  - 程式現況改列為「實作細節，條文不背書也不禁止」。
  - 補 N-c：`公理層.md` 沒有那個碼，本版條文與採納註記都不寫它。
- 全稿拿掉碼值字面：
  - 標題與採納註記的「#549 IO 片」改為「#549 輸出入片」（採納註記會進 `公理層.md` 檔頭）。
  - 片 09、10 的程式行為改寫成「帶 `code` 欄」，碼值只留在測試名裡（`DUMP_IO_REFUSAL_CODE_IS_IO`、`H6_DUMP_CLOSE_IO_CODE`），並標「比條文嚴，屬實作細節」。
  - 第四節 A 列「拿掉 `code:"IO"`」改為「拿掉 `code` 欄」；引用的程式註解改述。
  - 第五節：兩列橋接讀回合成一列（四步都不驗碼）；關檔列的 `_IO_CODE` 移到「實作細節」。
- 第七節「橋接 `malloc` 改回 CAPACITY」工單：改寫，不刪。
  - 新工單：「依 I33 檢討兩個執行器各失敗步驟的狀態與診斷碼（與 I78 核不核可無關）」。先寫判準；判準要條文解釋就入 `決策佇列.md`；定了再另開 #549 工單。
  - 理由：問題在 (a) 拿掉碼的要求之後仍在，刪掉會藏起來。第四版的寫法先下了判準（只有 `malloc` 屬容量），與 B1 指出的建立、寫出同屬資源耗盡不一致。
- 候選 T1（`fixio/candidate-tests/integration/test_io_readback_contract.py`）：
  - 拿掉 `I78A_BRIDGE_IO_CODE`（從候選中拿掉，不改名保留）。理由：(a) 不規定碼，掛 I78A 名的斷言不該驗它；橋接碼值已有 #549 的 `DUMP_IO_REFUSAL_CODE_IS_IO`、`H6_DUMP_CLOSE_IO_CODE` 當實作細節釘住，再加一項不增加條文覆蓋。
  - 依同一理由拿掉 `I78A_MODEL_UNSUPPORTED`。
  - 橋接四步合成一個測試 `test_bridge_readback_failure_fails_closed`（ftell、rewind、malloc、read）。檔頭說明改寫。

## N-a：否決 A 時 T1 怎麼辦 —— 已改

- 第四節新增一條：候選測試跟著單元走（T1→A、T2→B、T3→G、T4 的 `I78F_*`→F1、`I78H_*`→F3）；否決哪個單元，對應候選就不交。
- 否決 A 時整份 T1 不交。09 的拒絕本體仍依 R4：建立、寫出由既有 `test_dump_io_contract`、`test_y7_io_failures` 守住；讀回四步失敗沒有具名測試，要不要以 R4 命名補測列在第七節給維護方。
- 第六節原「否決 A 時從 T1 拿掉這一項；其餘照留」刪掉，改為「T1 整份屬單元 A；否決 A 時整份不交」。
- 實跑：套 `units/A.patch` 後 T1 第五版 `Ran 4 tests … OK`（`logs/unitA-T1v5.txt`）。第四版這裡會紅 `I78A_BRIDGE_IO_CODE`；第五版已沒有這項。

## N-b：第七節 `:503-505` —— 已改

- 改為：`:503-505` 把 `ftell` 失敗、倒帶失敗、「超過 1 MiB」併成一個條件。倒帶到位置 0 不會溢位，不是容量；`ftell` 可能是容量（EOVERFLOW）；1 MiB 是 I33 的宣告上限。只有倒帶失敗要拆出才能改指 I78，另兩件留 I33。(a) 不規定 clause 欄，拆不拆都不違反。

## N1：核可後的落地步驟 —— 新增第八節

- 先例（查證）：R09b 新增 I75–I77 分三個 commit：條文 `4423f5b76`、白話 `e06a329c5`（九條都寫「(尚無白話)」）、閱讀器重建 `686a17e68`（在 main 祖先鏈上）。
- 第八節六步：
  1. 條文插入 `公理層.md:2122` 之後、`:2124` 之前，加檔頭採納註記；只放核可的款，款次重排並同步候選斷言名。
  2. `公理層-白話.md` 在 `## I77`（`:1442-1443`）之後、`## R59`（`:1445`）之前加 `## I78` / `(尚無白話)`。缺了 `sync_axiom_reader.py:789-798` 會丟 `Missing plain explanations`。三處行號都親自 `sed` 看過。
  3. 跑 `sync_axiom_reader.py`、`--check`、`tests/test_axiom_reader.py`（`AGENTS.md`、`READER-BUILD.md`）。
  4. CRLF→LF 後再算雜湊。
  5. 交候選、撤回否決單元、開第七節工單。
  6. 需求帳與層級；未進 main 不得宣稱支援。
- 沒實跑：不能改 `公理層.md`，沒在副本上試插與重建。草稿已標未查證。

## N3：(b) 的預設路徑 —— 已改

- 親自核對（head `current_geometry.c`）：
  - `--out` 在 `:10589` 解析，`:10848` 起照抄；沒給時 `:10855-10856` 用 `path_beside_source` 組出 `current_geometry.svg`。
  - 兩者都經 `:10861` 呼叫 `emit_svg_three_views`，`:2641` 進 `atomic_output_begin`。同一機制。
  - 匯出場景檔的路徑來自存檔對話框（`:4735` `GetSaveFileNameW`，預填 `canvas_export.scene`），`:4738` 呼叫 `emit_scene_file`（`:10900` 同一機制）。
- 條文 (b)：「寫到使用者指定的路徑時」改為「寫到使用者指定或預設的輸出路徑時」。
- 片 10 補上兩種路徑與對話框來源。

## N5：(l) 寫入執行緒與終止次數 —— 寫進條文並加候選測試

- 程式（親自核對）：
  - `scenario_verify.py:377`：`readers` 與 `writer` 任一還活著就回 `SCENARIO_NATIVE_EXIT`。
  - `:297-305`：`stop_sent` 讓同一次 `_run_bounded` 至多送一次終止。
  - 修前（`991c76b2c^`）：逾時時送兩次（逾時分支 `stop` 一次、`finally` 一次）；只看讀取執行緒。
- 條文 (l)：
  - 第一句加「且送入其標準輸入、讀取其標準輸出與錯誤輸出的工作也都已結束」。
  - Linux 那組由三點改四點，加「終止至多送出一次，不重送」。
  - 為什麼只放 Linux：`stop_sent` 不分平台，但 Windows 在 `taskkill` 失敗後另以 `process.kill()` 補一次（`:253-257`），且沒有實跑；T3 只在 Linux 跑。其他平台改寫成「本款不規定終止送給哪些程序、送幾次」。已寫進「刻意不寫」。
- 可測，所以加進候選 T3（`fixio/candidate-tests/integration/test_scenario_cleanup_observation.py`）：
  - `I78L_WRITER_UNFINISHED_NOT_PASS`：替身 `Thread` 只卡住名為 `write` 的工作，子程序正常結束；約 1 秒。
  - `I78L_SINGLE_TERMINATE`：`time.sleep(30)` 子程序、逾時 0.3 秒；`killpg` 記錄後照常送出（不留存活程序）。對照 `I78L_TIMEOUT_CONTROL`。
- 第一節片 15、第五節（新增兩列）、第六節 T3 列都同步。
- 第四節 G 列（撤回後行為）原寫「逾時或正常結束時送一次 SIGKILL」：實測修前逾時送兩次，已更正；並補「寫入執行緒沒結束不影響結果」。

## N6：(l) 會過時的括號 —— 已改

- 拿掉「（目前唯一讀取程序群組身分加以核對的平台）」。
- 改為明列條件：「在 Linux 上、且本次驗證自建程序群組時，另有四點…其他平台，或未自建程序群組時，本款不規定…」。
- 「未自建程序群組」是實際情形：模型工作器內的轉接呼叫用 `owns_process_group=False`（`scenario_verify.py:625-627`）。平台現況的說明本來就在第一節片 15「平台範圍」。

## N7：物理理由的絕對句 —— 已改

- 原：「檔案與回覆是方案離開程式的唯一途徑；…」
- 新：「方案經由寫出的檔案、程式間的回覆與瀏覽器內的暫存離開程式；寫到一半或根本沒寫出的結果若被當成完成，使用者會以為方案已存好，直到下次開檔才發現少了東西。驗證若在自己啟動的程序結束前就回報，報的不是最終結果。」
- 涵蓋 (j) 的恢復資料、(k) 的回報暫存（瀏覽器內的暫存），並給 (l) 一句理由。仍是一行。

## N8：符號連結 —— 寫進「刻意不寫」

- 親自核對：探針 `fixio/io5/probe_symlink.c`（直接 `#include` head 的 `atomic_output.inc`），腳本 `probe_symlink.sh`，log `logs/probe_symlink.txt`：
  - 連結→一般檔：`finish=ok`；`link` 變一般檔內容 `NEW`；`target` 仍是 `OLD`。
  - 懸空連結：`finish=ok`；`link` 變一般檔。
  - 連結→資料夾：`begin=refused`；連結不動。
  - 連結在 `sub/`、目標在 `other/`：`sub/link` 變一般檔；`other/` 只剩 `t`，內容 `OLD`。
- 原因：`atomic_output.inc:30` `stat` 跟隨連結；`:59` `rename` 取代連結本身；`:79` 暫存檔名以目的地路徑加字尾。
- 為什麼不寫進條文：「取代連結」還是「寫穿到目標」是產品取捨，條文寫了就是背書其中一種。Windows 未查證。
- 「刻意不寫」新增一條，寫明 (b) 的「目的地」照字面指輸出路徑本身。

## 行號與殘留自查

- `fixio/io3/check_refs.py` 對 head＋候選與 main `公理層.md`（LF）：`refs 236 flagged 2`（`logs/check_refs.txt`）。
  - 被標的 2 處是 `公理層-白話.md:1442-1443`、`:1445`：腳本用 `git ls-files` 找檔，非 ASCII 檔名被轉義，解析不到。已另用 `sed -n 1442,1445p` 親自看過：`## I77`、`(尚無白話)`、空行、`## R59`。
  - 第一次跑時抓到 7 處：新增的片 09 說明句插在子項之前，讓後面的 `:1063` 等被讀成測試檔行號，`:1083` 也一樣。已把說明句移到子項之後，並把兩處改寫成 `web_bridge.c:1063`、`web_bridge.c:1083`。
  - 新增或改動的引用逐條看過內容：`current_geometry.c:2641`、`:10589`、`:10848`、`:10855-10856`、`:10861`、`:4735`；`scenario_verify.py:253-257`、`:297-305`、`:301-302`、`:377-378`；`atomic_output.inc:30`、`:59`、`:79`；`test_dump_io_contract.py:10-14`、`:109`；`web_bridge.c:1049`、`:1058-1059`、`:1063`、`:1068`、`:1083`；`model_base.c:497`、`:503-505`、`:508`、`:515`；`sync_axiom_reader.py:789-798`；`公理層.md:1608-1609`、`:2122`、`:2124`。
  - main 的 `web_bridge.c:1056-1072`：腳本只能拿 head 核對；另用 `git show 16f64b652:geometry-web/web_bridge.c | sed -n 1056,1072p | grep -c malloc` 得 0。
- 碼值殘留：
  - `grep -nP '(?<![A-Za-z_])IO(?![A-Za-z_])'` 全稿 0 行。
  - 剩下的 `IO` 子字串都在識別字裡：`BASE_IO`、`DUMP_IO_*`、`H6_DUMP_CLOSE_IO_CODE`、`H6_MODEL_CANONICAL_CLOSE_IO`、`H6_SCENE_NATIVE_IO_REFUSAL_NEVER_CREATES_BLOB`、`Y7_DUMP_IO_FAILURE_REJECTED`、第六節說明被拿掉的 `I78A_BRIDGE_IO_CODE`，以及 `SCENARIO_*`、`PRECISION`、`*_RECOVERY_*`、`SECTION_MODEL` 等單字內的字母。
  - 條文區塊（兩個 ``` 之間）不含獨立的 `IO`；採納註記也不含。

## 候選補丁

- `fixio/candidate-tests/all-candidates.patch` 重產：在 worktree 套第四版補丁、`git add -N`、`git diff` 先比對與舊檔逐位元相同（`cmp` SAME），再改 T1、T3 後重產。
- 新 SHA-256 `ce657155ec173c42535d2d7df79452720bf8164687d009fad58c59dc7a7fe3b8`。與第四版同樣 6 個檔，只有 T1、T3 兩檔不同。
- 以 head `991c76b2c` 的 index `git apply --cached --check` 通過。
- `test_write_safety.additions.patch`、T2、兩個測具 `.c` 沒動。

## 第六版：第五版驗證的兩項意見

- 備份：第五版草稿 `fixio/io5/io-clause-draft.v5.md`（SHA-256 `4d5bb8af…1a02046`），本紀錄第五版 `fixio/io5/fix-io5.v5.md`。
- 第六版草稿 `io-clause-draft.md`：471 行，SHA-256 `0a239ba30f2cebce0d08d4442ae0565b7aa14a4b32e2b65f8e8c57518082be74`。
- 基準沒動：`git ls-remote` main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`。`公理層.md` 沒碰；主工作樹 `git status --short` 0 行；沒推分支。
- 候選補丁沒動：兩項都不改任何測試，`all-candidates.patch` 仍是 `ce657155…a3fe3b8`。

### 意見 1：符號連結的解讀句讓 (c) 禁止現行行為 —— 成立，已改

- 核對：
  - 第五版 :252 寫「(b) 的『目的地』照字面指輸出路徑本身」。同一單元的 (c)（:197）照字面也就指路徑本身。符號連結本身不是一般檔案；懸空連結也算「已存在」。所以 (c) 要求拒絕。
  - 程式：`atomic_output.inc:30` 用 `stat`，跟著連結判斷；`:59` 的 `rename` 取代連結本身。`logs/probe_symlink.txt`：case1 `finish=ok`、`link regular=y content=NEW`；case2 懸空連結 `finish=ok`，連結變一般檔。
  - 核可後 #549 的現行行為就是推不出的 bug。第五版 N8 那段的判斷錯了。
- 改法：採驗證者的第二個選項。
  - 條文 (c) 末句加：「輸出路徑本身是符號連結時，(b) 與本款都不適用：是否拒絕、取代連結本身還是寫到其目標，條文不規定。」寫法同 (a)、(l) 的「本款不規定…」。
  - 「刻意不寫」那段：拿掉解讀句；寫明第五版的矛盾、為什麼不寫成「(c) 跟著連結判斷」、不適用 (b) 的代價（連結情形失敗時的原檔保證也不在條文）、(d) 照常適用。
  - 為什麼不選第一個選項（在 (c) 寫明跟著連結判斷）：那等於背書 Linux `stat` 的行為；成功時「目的地」指連結還是目標仍要另外決定；Windows `_wstat64` 對連結的判斷未查證。「取代連結」還是「寫穿」是產品取捨，要規定先入 `決策佇列.md`。
- 測試影響：無。候選目錄 `grep -rn 'symlink\|islink'` 0 行；head 的 `test_atomic_output_contract.py`、`atomic_output_harness.c`、`test_dump_io_contract.py` 用 `git grep` 也是 0 行。

### 意見 2：第八節漏了登錄執行器公理版本對 —— 成立，已改

- 核對（親自）：
  - `359ef2e19`「驗證：登錄 R09b 條文的執行器公理版本對與採納鏈」，13 檔 +6908／−35，是 main 的祖先，在 `4423f5b76^..4d781c509` 之間。第五版說「分三個 commit」是錯的；當時標「（查證）」只查了三個 commit 本身，沒看同一個 PR 的其他 commit。
  - main `geometry-core/modeling/__init__.py:19-20` 是 R09b 的版本對；`:215-216` 雜湊不符就丟 `Axiom source changed without a corresponding executor version`。
  - main `tests/test_domain_decoupling_adoption.py:775-800`：`R09B_APPROVED_SHA256`、`R09B_APPROVAL_RECORD`（逐字比對 `決策佇列.md`）、`R09B_APPROVED_SOURCE`。
  - main `tests/mutation_bridge.py:142-151` 的 `oracle_hash` 收 `tests/*.py`。
  - 同一 PR 還有 `1e4c8e332`（決策佇列核可紀錄）、`a22232528`（需求帳）、`b94981131`（採納 359ef2e1 的突變與架構證據）。
  - `359ef2e19` 也改了 `geometry-core/card-reference/run_axiom_mutations.py` 的 V05 字串（照抄 `CARD_REFERENCE_AXIOM_VERSIONS` 那行）和它的架構 exclusion `sha256` pin。這兩處不含版本對的值，`git grep` 找不到，草稿另外寫明。
  - 驗證者的 log 讀過，沒重跑：`vio5c/logs/land-sync.txt`、`land-check.txt` 都 pass；`land-test.txt` `Ran 53 tests … OK`；`base-runtime-hash.txt` OK → `land-runtime-hash.txt` `FAILED (errors=6)`；`base-adoption.txt` 20 OK → `land-adoption.txt` `FAILED (failures=6)`，訊息是 `R09B_APPROVED_SOURCE`。
- 改法：第八節重寫為八步。
  - 先例改列 PR #446 的六個 commit 加證據採納，寫明全部放同一個 PR，不能只合前幾步。
  - 新步驟 4：`決策佇列.md` 核可紀錄（採納鏈逐字比對，定稿後不能改）。
  - 新步驟 5：登錄執行器版本對與採納鏈。寫明為什麼必要、驗證者實跑結果、要改的檔（照 `359ef2e19` 的範圍）、落地前用 `git grep` 查三個值的命中檔。
  - 證據影響寫進步驟 5：必然改 `tests/` 頂層 `*.py`，`oracle_hash` 的突變收據過期；重跑要派 workflow，需要維護方。
  - 第六節「放置與證據影響」補一句：候選放子目錄不影響證據，但落地步驟 5 會。
  - 末段改為：本稿沒親自實跑；驗證者試過步驟 1–3；步驟 4、5 沒人試過，一次能不能全綠未查證。

### 行號與殘留自查（第六版）

- 開 sparse worktree `fixio/io5/wt6-fixio6`（`991c76b2c`＋`all-candidates.patch`），對 main 的 LF `公理層.md` 跑 `fixio/io3/check_refs.py`：`refs 241 flagged 2`（`logs/check_refs6.txt`）。被標的 2 處同第五版：`公理層-白話.md` 的非 ASCII 檔名解析不到，前次已人工核對。做完已刪 worktree。
- 新增的引用：`modeling/__init__.py:19-20`、`:215-216`，`test_domain_decoupling_adoption.py:775-791`、`:798-800`，`mutation_bridge.py:142-151`。上面的檢查用的是 head 的檔；另用 `git show 16f64b652:<檔> | sed -n` 逐條對過 main 的內容。
- `grep -cP '(?<![A-Za-z_])IO(?![A-Za-z_])'` 全稿 0 行。
