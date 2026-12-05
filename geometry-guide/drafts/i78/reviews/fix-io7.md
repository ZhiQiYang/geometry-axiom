# I78 條文草稿第七版修正紀錄（決策包第 13 題）

- 依據：`verify-io5-clause.md`（條文鏡頭）N1–N5、`verify-io5-code.md`（程式鏡頭）N1–N3，以及彙整者對 (l) 的決定（選項 (2) 的一致延伸）。第六版已處理兩項 blocking，見 `fix-io5.md` 末節。
- 基準：`git ls-remote` 今日 main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。
- `公理層.md` 沒碰；行號指 main 的 LF 版 `fixio/io4/axiom-main.md`（SHA-256 `480708e9b2547b31…`）。沒推分支、沒開 PR、沒留言。主工作樹 `git status --short` 0 行。
- 第六版備份：`fixio/io7/io-clause-draft.v6.md`（SHA-256 `0a239ba3…82be74`）；候選補丁備份 `fixio/io7/all-candidates.v6.patch`（`ce657155…a7fe3b8`）、T3 備份 `fixio/io7/test_scenario_cleanup_observation.v6.py`。
- 第七版草稿 `io-clause-draft.md`：493 行，SHA-256 `a7bc2c234e56a7bb7629a0c099ca298234f9ce529f348b648061137923c75d2f`。改稿腳本 `fixio/io7/edit_draft7.py`（32 處，每處先斷言舊字串恰好出現一次）。
- 環境：sparse worktree `fixio/io7/wt7-fixio7`（detach 在 `991c76b2c`，套候選）；測試在 `unshare -Urm` 內跑（`fixio/io7/ns7.sh`：`/tmp/geometry-tests` 綁私有目錄、`/dev/full` 綁 `/dev/null`）。做完已刪 worktree 與私有目錄；`/dev/full` 仍是 `1,7`。log 在 `fixio/io7/logs/`。

## 彙整者決定：(l) 拿掉狀態詞與診斷碼

- 事實：main LF 版 `公理層.md` `grep -c SCENARIO` 為 0。第六版 (l) 會首次在公理層引入兩個碼。
- 條文 (l) 改動：
  - 拿掉「即回報 UNSUPPORTED（…EXIT）；這個診斷優先於逾時（…TIMEOUT），不得回報驗證通過」，改為「期限內未能確認，不論本次是逾時還是正常結束，都判本次驗證失敗，不回報驗證通過」。
  - Linux 四點的第二點改為「無法觀察該程序群組，同樣判失敗，不回報驗證通過」。
  - 讀寫工作要結束、5 秒共用期限、帶頭者核對、「終止至多送出一次，不重送」都照第五、六版。
  - 末句加「本款不規定失敗的狀態與診斷碼，兩者依既有條文」，寫法同 (a)。
  - 條文區塊大寫字樣只剩 `CSV`、`SVG`。（第八版更正：實際還有 `Linux`、`World`，都不是碼；見 `verify-io7-clause.md` 非阻擋 6、`fix-io8.md`。）
- 其他章節同步：
  - 片 15：碼值改述為「清理失敗那個碼」「逾時那個碼」；寫明 `:378` 的 `_fail` 拋 `ModelError`（`:63-64`），不回傳輸出；`owner` 為 None 時由 `:284-285` 設 `cleanup_failed`。依據段的「EXIT 優先於 TIMEOUT」改成「清不完就判失敗（不論逾時或正常結束）」，優先順序移到「刻意不寫」。
  - 「刻意不寫」新增 (l) 的狀態、碼與優先順序：程式現況 `scenario_verify.py:377-382`；#549 的 `H6_SCENARIO_CLEANUP_SHARED_DEADLINE`（`tests/test_scenario_cleanup_contract.py:148-192`，碼值斷言在 `:187`；第八版更正：該測試的 `finally` 延到 `:197`，範圍應為 `:148-197`，草稿已改）比條文嚴，屬實作細節。
  - 第四節 G 列、第五節三列（共用期限、無法觀察、寫入工作）改用行為描述。共用期限那列寫明：修前也是失敗，這項的修前紅證明的是共用期限與碼的優先順序，不是「判失敗」。（驗證後更正：這句不對，修前紅只證明碼的優先順序，共用期限沒有修前紅；見末節。）
  - 同理，片 12、第三節、第五節、第七節的建模執行器碼值字面改述為「寫檔類、容量類、記憶體類」，第一次出現處指向 `fixio/io3/logs/print_codes.txt`。
- `:14` 的說法：改為「(a) 不再要求任何診斷碼值」，並加括號更正：第五版當時 (l) 仍寫狀態與碼，第七版才拿掉。
- 第七版變更摘要寫在檔頭第 22–28 行。

### 候選 T3 跟著改（與 T1 一致）

- `fixio/candidate-tests/integration/test_scenario_cleanup_observation.py`：
  - 五項 `I78L_*_NOT_PASS`（`LIVE_MEMBER`、`SCAN_FAILURE`、`OWNER_UNOBSERVABLE`、`REUSED_LEADER`、`WRITER_UNFINISHED`）由 `assertEqual("SCENARIO_NATIVE_EXIT", code, …)` 改為 `assertNotEqual("PASS", code, …)`。`outcome()` 只在 `_run_bounded` 沒拋錯時回 `"PASS"`，所以這等於「拋出失敗」。
  - 逾時對照 `I78L_TIMEOUT_CONTROL` 改名 `T3_TIMEOUT_PATH_CONTROL`，不掛 I78。它仍比對逾時那個碼，只用來確認 `I78L_SINGLE_TERMINATE` 走到逾時分支。這是 T3 唯一的碼值比對，屬實作細節（決定允許「碼留在測試裡」）。不拿掉的理由：拿掉後，若清理在逾時路徑上另外失敗，`SINGLE_TERMINATE` 的意義會變模糊。
  - 檔頭文件字串寫明以上兩點。
- 程式鏡頭 N3：`HeldWriter` 前加註解，寫明靠 `_run_bounded` 內部函式名 `write` 認出寫入工作；改名時替身攔不到，執行通過，這項變紅（假紅，不會假綠）。
- 補丁重產：先在 worktree 對第六版候選 `git add -N`＋`git diff`，與舊檔 `cmp` 逐位元相同；換上新 T3 後重產。
  - 新 SHA-256 `e3a9bf0a659941e247d8a11c3a58c3b73c93f8f5ef18f2da3dc3d44e9e07a7c1`。同樣 6 個檔，只有 T3 不同（其他 4 個整合檔 `cmp` 相同；`test_write_safety.js` 段未動）。
  - 以臨時 index `read-tree 991c76b2c` 後 `git apply --cached --check` 通過。

## 條文鏡頭 N2：第八節逐條 diff 與部分核可

- 第八節步驟 1 拆成四小點：
  - 插入前把逐條 diff（條文全文、採納註記、部分核可時重排後的款次）給使用者看過並核可。依據寫明 `AGENTS.md`「條文是驗收基準」。
  - 插入位置不變。
  - 部分核可：重排，款內交互引用（(c) 的「(b) 與本款」）同步改；重排後的全文併在上面的 diff 再核可一次，步驟 4 的核可紀錄記重排後的全文。
  - 為什麼重排、不保留空號：main LF 版逐段掃過所有 4 格縮排的字母款，沒有一段跳號（腳本輸出 `[]`），空號沒有先例；插入前本來就要給使用者看 diff，重排併在同一次核可，不多一輪。代價是候選斷言名改字母。

## 條文鏡頭 N3、N4：第七節 clause 欄

- 改為「哪些步驟改指 `I78`、哪些留 `I33`，依下面『依 I33 檢討』的結果決定，本稿不先下判準」。檢討判為 I33 的留或改指 `I33`，其餘可改指 `I78`。
- 逐項列現況，不再下結論：`:497`、`:501`、`:515`、`:517` 寫 `I32`（建立 EMFILE、寫出 EFBIG 可能屬 I33）；`:503-505` 三件事併一個條件；`:508` `malloc`。
- N4：刪掉「照第三節的分法」。原文的倒帶判斷改為直接陳述，而且也交給檢討結果。
- 順手更正：第六版說「超過 1 MiB 是 I33 的宣告上限」。`公理層.md` 的 1 MiB 只出現在 `:1951`、`:1975`（不屬 I33）；這個上限是建模執行器自己的（`model_base.c:504` `1024 * 1024`）。已改寫。

## 條文鏡頭 N5：Windows 補送

- 照 `scenario_verify.py` 寫：`:253-255` 以 `subprocess.run` 呼叫 `taskkill /T /F`（`check=False`）；只有這個呼叫拋 `OSError` 或 `subprocess.TimeoutExpired` 時，`:256-257` 才補 `process.kill()`；`taskkill` 回非零不補。

## 程式鏡頭 N1：`scene-import-bridge.inc:39`

- 核對：`cmd_load_prepare`（`:25`）的暫存讀回在 `:30-38`，`:39` `fclose(file);` 不查回傳值。#549 沒動這個檔（`git log 16f64b652..991c76b2c` 0 筆、`git diff 16f64b652...991c76b2c` 0 行）。
- 處置：寫進「刻意不寫」，不開工單。理由：(a) 的字面範圍不含匯入預備；關檔失敗就拒絕，現有條文推不出，照改會引入推不出的行為。要納入得先擴 (a) 並經核可。

## 程式鏡頭 N2：檔頭採納註記的先例

- 核對：`公理層.md:6-63` 有 13 則採納註記（GEO-128 到 GEO-262／I74）；R09b（I75–I77）沒有加，第一個 `I75` 在 `:2097`。決策包第 13 題沒有指定要加註記（`decisions.md:20`、`:278`）。
- 第三節改寫：先例不一致、本稿仍建議加的理由、加不加由使用者核可時一併決定；放在 `:61-63` 之後。
- 第八節先例段補一句「只有檔頭採納註記與先例不同」；步驟 1 改成「採納註記也核可時」才加。

## 行號與殘留自查

- `fixio/io3/check_refs.py` 對 head＋候選與 main LF `公理層.md`：`refs 257 flagged 2`（`fixio/io7/logs/check_refs7.txt`）。被標的 2 處同前版：`公理層-白話.md:1442-1443`、`:1445`，腳本解析不到非 ASCII 檔名；已用 `git show 16f64b652:geometry-guide/公理層-白話.md | tr -d '\r' | sed -n 1442,1445p` 看過：`## I77`、`(尚無白話)`、空行、`## R59`。
- 新增或改動的引用逐條看過內容：`scenario_verify.py:63-64`、`:253-255`、`:255`、`:256-257`、`:284-285`、`:377-382`、`:378`；`scene-import-bridge.inc:25`、`:30-38`、`:39`；`test_scenario_cleanup_contract.py:148`（碼值斷言 `:187`）；`model_base.c:504`；`公理層.md:6`、`:61-63`、`:2097`。
- 殘留：
  - `grep -cP '(?<![A-Za-z_])IO(?![A-Za-z_])'` 全稿 0。
  - `SCENARIO_` 只剩三個測試識別字：`H6_SCENARIO_OWNED_GROUP_DRAINED`、`H6_SCENARIO_CLEANUP_SHARED_DEADLINE`、`H6_SCENARIO_BORROWED_GROUP_UNTOUCHED`（#549 的既有斷言名）。不含 `H6_SCENARIO_` 的 `SCENARIO_` 0 行。
  - 其餘含 `IO` 子字串的都在識別字或一般英文字內：測試名 `DUMP_IO_*`、`H6_DUMP_CLOSE_IO_CODE`、`H6_MODEL_CANONICAL_CLOSE_IO`、`H6_SCENE_NATIVE_IO_REFUSAL_NEVER_CREATES_BLOB`、`Y7_DUMP_IO_FAILURE_REJECTED`、`I78A_BRIDGE_IO_CODE`（說明第五版拿掉的斷言）、`*_RECOVERY_*`、`*_SECTION_MODEL_*`；I33 原文的 `PRECISION`；第八節步驟 5 的 `AXIOM_REVISION`、`AXIOM_SHA256`、`AXIOM_VERSION`、`AXIOM_BLOB`、`CARD_REFERENCE_AXIOM_VERSIONS`（落地時要改的程式常數與版本錯誤碼，與 I78 無關）。程式碼值 `BASE_*` 已全部改述，0 行。
  - 條文區塊（第一對 ``` 之間）沒有 `UNSUPPORTED`、`INVALID` 或任何碼。

## 驗證後修正：第五節片 15 共用期限那列（`verify-io7-code.md`）

### 判斷：成立

- 驗證者主張：`H6_SCENARIO_CLEANUP_SHARED_DEADLINE` 修前紅只在 `:187` 碼值斷言；拿掉非條文斷言後，共用期限沒有修前紅。草稿說「證明共用期限」不對。
- 我自己重跑過（sparse worktree `fixio/io7b/wt7b-fixio7b`，`991c76b2c`＋候選；`unshare -Urm`，腳本 `fixio/io7b/ns7b.sh`）：
  - 測試副本刪 `:187`（碼值）、`:188`（訊息）、`:190`（探查次數）三行，`ROOT` 改 `parents[2]`，放 `tests/integration/`。head 綠（`fixio/io7b/logs/head-deadline-only.txt`）；換成 `991c76b2c^` 的 `scenario_verify.py` 也綠（`pre-deadline-only.txt`）。與驗證者 `vcode-io7/logs/pre-deadline-only.txt` 同結果。
  - 原因核對 `991c76b2c^:geometry-web/scenario_verify.py:265-279`：逾時後 `process.wait(timeout=5)`，`finally` 再對三個執行緒各 `join(timeout=1)`，各步各自計時；測試替身只記第一次清理等待，所以 `:189` `[5.0]`、`:191` 假時鐘 ≤ 105 修前都成立。
  - head 上它確實守群組屏障：突變「屏障前把 `cleanup_deadline` 重設為 `now + 5`」→ `5 != 1 : H6_SCENARIO_CLEANUP_SHARED_DEADLINE`（`my9-contract-v7b.txt`，即驗證者的 MY9）。
- 連帶：第五節「另斷言碼值…」前的「斷言等待期限只給一次 5 秒」也不對（修前也只等一次 5 秒，替身只記第一次），已拿掉。第六節「本版都轉成候選測試」對這一句不完整。

### 改法：補 T3 候選，並改寫第五節那列

- 選「補 T3 候選」而不只標「沒有修前紅」：條文 (l) 寫了「各步共用，不重新起算」，沒有修前紅就沒證明這句被守住。
- 新測試 `test_cleanup_steps_share_one_deadline`（`fixio/candidate-tests/integration/test_scenario_cleanup_observation.py:138-185`）：
  - 子程序 `time.sleep(30)`、逾時 0.3 秒，走逾時路徑。
  - 假時鐘從 100 起算。清理中每次等帶頭者、每次收尾執行緒，都記為用掉整段給的時間；每送一次終止記 1 秒。真的呼叫照常、很快返回。
  - 斷言：`I78L_SHARED_DEADLINE` 假時鐘 ≤ 105；`I78L_SHARED_DEADLINE_OBSERVED` 有記到清理步驟；`I78L_SHARED_DEADLINE_NOT_PASS` 沒有通過。不斷言碼。
  - 「每送一次終止記 1 秒」的用意：讓開始清理到等帶頭者之間有時間經過，等待若重新給 5 秒就會超過。沒有這一點時，「等帶頭者改回固定 5 秒」的突變照綠（第一次試做實測，已改掉）。
- 紅綠（全部在 `fixio/io7b/logs/`，突變腳本 `fixio/io7b/mut7b.py`）：
  - head：8 OK（`green-T3v7b.txt`），連跑 3 次全 OK（`rep1..3-T3v7b.txt`）。head 實測：等帶頭者 4 秒、三個執行緒各 0 秒，結束在 105.0。
  - 修前（`991c76b2c^`）：7 項紅（`red-T3v7b-pre.txt`），新增的是 `109.0 not less than or equal to 105.0 : I78L_SHARED_DEADLINE`；原有 6 項照舊。
  - 撤回 1：`:357`、`:361` 收尾改回 `join(timeout=1)` → 只有 `108.0 … : I78L_SHARED_DEADLINE` 紅（`red-T3v7b-join.txt`）。
  - 撤回 2：`:353` 改回 `wait(timeout=5)` → 只有 `106.0 … : I78L_SHARED_DEADLINE` 紅（`red-T3v7b-wait.txt`）。
  - 既有突變用新 T3 重跑，各只紅原本那一項：`:377` 只看讀取執行緒 → `I78L_WRITER_UNFINISHED_NOT_PASS`（`red-T3v7b-writer.txt`）；刪 `:301-302` → `1 != 2 : I78L_SINGLE_TERMINATE`（`red-T3v7b-once.txt`）；刪 `:245-246` → `I78L_REUSED_LEADER_NOT_SIGNALLED`（`red-T3v7b-identity.txt`）。
  - 碼與狀態對調（`:378` 換容量類碼、狀態 INVALID）→ 8 OK（`codeswap-T3v7b.txt`）。
  - 限制：MY9（群組屏障重給 5 秒）新 T3 照綠（`my9-T3v7b.txt`），因為測試時群組已清空。那一步由既有 `H6_SCENARIO_CLEANUP_SHARED_DEADLINE` 守。草稿已寫明分工。
  - 既有 `tests.test_scenario_cleanup_contract` 在 head＋候選上 3 OK（`head-contract.txt`）。
- T3 檔頭文件字串順手改正：第七版寫「every I78L_* assertion checks only that the run failed」，但 `REUSED_LEADER_NOT_SIGNALLED`、`SINGLE_TERMINATE` 本來就不是這種斷言。改為只說 `I78L_*_NOT_PASS`，其餘數訊號或讀假時鐘，都不驗碼。草稿檔頭 `:23` 同步改成 `I78L_*_NOT_PASS`。
- 放置不變：仍在 `tests/integration/`，不影響 `oracle_hash`（第六節既有說明）。

### 補丁重產

- 備份：第七版 T3 `fixio/io7b/test_scenario_cleanup_observation.v7.py`（`1108e904…68f113`）、補丁 `fixio/io7b/all-candidates.v7.patch`（`e3a9bf0a…e07a7c1`）、草稿 `fixio/io7b/io-clause-draft.v7.md`（`a7bc2c23…75d2f`）、本紀錄 `fixio/io7b/fix-io7.v7.md`。
- 先用第七版 T3 在 worktree `git add -N`＋`git diff` 重產，與舊補丁 `cmp` 逐位元相同（`fixio/io7b/regen-v7.patch`）。換上新 T3 後重產。
- 新 `all-candidates.patch` SHA-256 `a89d2d4855f1bf392bf299bc5df349b0cc59449c7d0a859bf5856bd9a76e015b`。同樣 6 個檔；逐檔比對只有 T3 段不同。
- 臨時 index `read-tree 991c76b2c` 後 `git apply --cached --check` 通過。
- 新 T3 檔 SHA-256 `d17bc55814954df38ad08e778aa2c291d833a6de7a0ad75fd01e100ef8a490f5`，192 行。

### 草稿改動（`fixio/io7b/edit_draft7b.py`，9 處，每處先斷言舊字串恰好一次；另 2 處小修）

- 檔頭第七版下加「驗證後修訂」一點（`:29`）；`:23` 改 `I78L_*_NOT_PASS`。
- 片 15 `:161`：補修前各步各自計時與 T3 修前紅。
- 第五節片 15 共用期限那列（`:410`）改寫：
  - 測試欄逐行寫 `:189`–`:192` 斷言什麼；`:187`、`:188` 標實作細節。拿掉「斷言等待期限只給一次 5 秒」，改寫為 `:189` 只記到一次 5 秒、修前也是。
  - 紅欄：紅停在 `:187`；**條文層級沒有修前紅**，附副本證據與原因；head 上守群組屏障（MY9）。
  - 候選欄：T3 `I78L_SHARED_DEADLINE` 與它的守備範圍。
- 第六節前言（`:420`）加共用期限補候選的說明；T3 列（`:432`）、T3 說明加一點、原始輸出路徑、補丁 SHA（`:442`）更新。
- 條文區塊（第一對 ``` 之間）與第七版逐字相同（`diff` 0 行）。

### 自查

- 草稿 495 行，SHA-256 `205e9dd82a4df1c6509840de3c3196c43968e8078ab9313f6d602317f73eb03c`。
- `fixio/io3/check_refs.py` 對 head＋新候選與 main LF `公理層.md`：`refs 271 flagged 2`（`fixio/io7b/logs/check_refs7b.txt`）。被標的 2 處同前版（`公理層-白話.md:1442-1443`、`:1445`，非 ASCII 檔名腳本解析不到，前版已人工核對）。與第七版 log 比對，新增的引用（`scenario_verify.py:245-246`、`:353`、`:357`、`:361`、`:377`；`test_scenario_cleanup_contract.py:148`、`:187`–`:192`）逐條看過內容相符。
- `grep -cP '(?<![A-Za-z_])IO(?![A-Za-z_])'` 全稿 0。`SCENARIO_` 只在三個測試識別字：`H6_SCENARIO_CLEANUP_SHARED_DEADLINE`（3 次）、`H6_SCENARIO_OWNED_GROUP_DRAINED`（2）、`H6_SCENARIO_BORROWED_GROUP_UNTOUCHED`（1），都是 #549 既有斷言名。
- `git ls-remote`：main `16f64b652bf9`、`refs/pull/549/head` `991c76b2cdec`，都沒動。`公理層.md` 沒碰；沒推分支、沒開 PR、沒留言。
- 兩個 worktree（`wt7b-fixio7b`、查行號用的 `wt7c-fixio7b`）與私有目錄都已刪；主工作樹 `git status --short` 0 行；`/dev/full` 仍是 `1,7`。
