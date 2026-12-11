# 新 suite 的正式測量與整合檢查

本目錄保存本輪六個 suite 的正式 CI 量測索引、採入後的局部執行，以及原登錄檢查輸出。行為突變的 0 → 1 → 0 原件在上層報告逐案連結；這些 CI 收據不取代突變證據。

## 原件與採入

[official-measurements.json](official-measurements.json) 列出 run、job、artifact、checkout、report 與原匯入器產生的各檔 SHA-256。六套均成功，共 21 案；原 `native_registry.import_ci_cost` 產生的 stage 原樣採入 `tests/suites.d`、`tests/native-costs.d` 與 `tests/registry-evidence/native`。

drafts 採用 run 48038306835，source SHA 為 `a711ad2a4a017411def4163527f58b9727384058b9a36ab007cf1edcc1a0cd90`。run 48035656010 是修正前測試的歷史，沒有採用。

## 未修改驗證器的檢查

- [new-suites-run.json](new-suites-run.json)、[stdout](new-suites.stdout.log)、[stderr](new-suites.stderr.log)：原 `run_all` 的 `--only axiom_gaps`，6 suites／21 pass／0 fail／0 skip。二進位目錄設定為本輪隔離的 fresh cache，原 freshness 檢查與 runner 皆未改。
- [registry-connected-report.json](registry-connected-report.json)：364 個 suite、4 個真成本 profile、6 份新增收據線上驗真、26 份以可信 base 繼承；原 canvas 與 architecture 檢查均成功。
- [six-shard-plan.json](six-shard-plan.json)：由原 partition／validate 函式確認 364 個 suite 恰好分配到六片，新六套均恰好一次。這是規劃驗證，不是六片實際驗收。
- [validation-tool-hashes.json](validation-tool-hashes.json)：原工具 SHA-256，沒有修改工具來取得上述成功。

## 網路傳輸邊界

未帶憑證的原 CLI 在此環境取得 HTTP 403；[原失敗](registry-cli.stderr.log) 與 [命令／exit](registry-cli.receipt.json) 保留。後續使用使用者已連接的官方 GitHub 連接器取得 metadata 與原 artifact ZIP，沒有改動驗證條件，也沒有回傳手填的成功結果。

原 `native_registry` 本身接受 `fetch` transport。`registry_migrate.check` 會重新載入該模組，故 [實際 driver](registry-online-driver.py.txt) 僅在載入後以相同 transport 替換 `_github_bytes`。原 `check`、`verify_ci_sources`、來源閉包、身份、計數、ZIP bytes 比對、canvas 子行程及 architecture scanner 全部照常執行。

連接器支援 run/attempt 與 commit 的原 JSON，以及 run 的 jobs/artifacts collection；job/artifact 單筆路由未暴露。因此傳給原驗證器的是官方 collection 中相同 id 的**完整物件**，只做 JSON 序列化。不是聲稱拿到單筆 endpoint 的原 HTTP response bytes。[online-metadata](online-metadata) 保存每次官方完整 collection／原文、選取 endpoint 與 id、輸入 byte 數和 hash；ZIP 由官方 artifact download 工具提供，與原收據的完整 archive bytes 逐位元比較。

本輪沒有取得、輸出或移植 token。原件與工具的執行 head 可以早於本報告提交 head，因測試及產品 source binding 均由原驗證器核對。

## 驗證範圍

六個官方單套量測的 `acceptance` 是 false。局部 runner 清楚輸出「部分執行」。不得將上述成功稱為完整 native/browser CI、全量突變重跑，或舊 mutation evidence freshness 已通過。舊 freshness 的原 materialize SIGKILL 與未執行 `--check` 見上層報告。

## 登錄工具自我測試的本地前置缺件

首次原 `registry_migrate.py self-test` 在第一組 22 案中出現 1 failure、4 errors；原件存 [stdout](registry-self-test.stdout.log)、[stderr](registry-self-test.stderr.log)。五項皆在讀封存可信基底 `cd980cae62605d2827d5c693ea6d2b96dcf69e10` 時缺 Git 物件；現行產品基底與本輪新 tests 不在這個歷史樹中。此失敗仍保留，不能計入成功或用修改測試消除。另在外部 bare object store 取得該官方 commit 及原驗證器需要的歷史 blobs，以供原命令重跑；補齊後已原樣重跑成功：**5 組、22／1／35／19／21，共 98 案、0 skip、exit 0**。見 [完整原始收據](registry-self-test-with-history.json)、[stdout](registry-self-test-with-history.stdout.log)、[stderr](registry-self-test-with-history.stderr.log) 及 [原命令與環境](registry-self-test-with-history.receipt.json)。唯一額外環境設定是 `GIT_ALTERNATE_OBJECT_DIRECTORIES` 指向官方歷史 Git objects；沒有改現行 repo、封存 seed 或自測斷言。
