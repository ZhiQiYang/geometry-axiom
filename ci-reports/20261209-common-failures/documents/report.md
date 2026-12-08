# documents 共因修復與來源審查交付（L2）

## 結論與範圍

八張 PR 的 browser (documents) 都在 documents 的第一個斷言前，被 Canvas 成本收據攔住。呼叫鏈是 `documents_browser_test.js:5` → `cdp_test.runConfiguration()` → 無 Canvas 範圍旗標時 `shards.loadPlan()` → `canvas_registry.verifyCost()`。documents 不執行 Canvas 分片，但錯把 Canvas 完整計畫當成啟動前置。

#560（紅）、#539 與 #557（綠）的 cdp_test.js 都是 blob `77e39ef883d08e098f1ecdfa128a5acb22a02305`；documents_browser_test.js 都是 blob `34e870337ba801b406adac9d4a031a77be5c71d7`。差別在各分支的 Canvas 成本輸入與新鮮度，並非三張的 documents 程式不同，也不是字型安裝失敗。首紅之後的 document 行為仍應由修後 CI 重驗；原 log 沒有跑到，不能算已驗。

## 本輪實讀 baseline

| PR | 本輪開始 head | documents job | 第一失敗或成功原件 |
|---|---|---|---|
| #560 | `a4bead8a` | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47897024694/job/147239620557) | `Error: R386_CANVAS_COST_SOURCE`（原log第527行） |
| #562 | `2c0e0adc` | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47897307129/job/147239649623) | `Error: R386_CANVAS_COST_RECEIPT_REQUIRED: P1285`（原log第529行） |
| #563 | `6b192f40` | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47897296719/job/147239586574) | `Error: R386_CANVAS_COST_RECEIPT_REQUIRED: P5193`（原log第528行） |
| #561 | `83124ee1` | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47087527493/job/145539209095) | `Error: R386_CANVAS_COST_RECEIPT_REQUIRED: P1163`（原log第528行） |
| #566 | `f595a341` | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48007334350/job/147277458515) | `Error: R386_CANVAS_COST_RECEIPT_REQUIRED: P2053`（原log第528行） |
| #567 | `754d880a` | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48009548173/job/147284616583) | `Error: R386_CANVAS_COST_SOURCE`（原log第528行） |
| #570 | `238f51db` | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48022818876/job/147328705478) | `Error: R386_CANVAS_COST_RECEIPT_REQUIRED: P5356`（原log第528行） |
| #574 | `df366a33` | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48032295137/job/147361975127) | `Error: R386_CANVAS_COST_SOURCE`（原log第528行） |
| #575 | `59f90946` | [cancelled](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867/job/147379151566) | 本輪取消，log 404，未查證 |
| #565 | `a44b6e5e` | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47901041160/job/146920360353) | 47/0，實跑成功 |
| #569 | `c43ac7be` | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48021704358/job/147324295205) | 47/0，實跑成功 |
| #543 | `52e9b761` | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47070665059/job/144130559224) | 47/0，實跑成功 |
| #542 | `b234a5b9` | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46762232202/job/143053806408) | 47/0，實跑成功 |
| #539 | `99f59a86` | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47073436658/job/144147650681) | 47/0，實跑成功 |
| #557 | `ee32b146` | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48021420643/job/147323338527) | 47/0，實跑成功 |

原始 PR、run、job 彙整於 baseline.json，documents 原始 job log 另存逐張 pr-N.log。#575 的取消不能計為 documents 測試失敗。

## 已推送的共同修正

分支：`codex/ci-common-fix-20261209`。共同基底 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。

- T：[`da1733b73f27f02d91d50f87a5548dde3316620d`](https://github.com/ZhiQiYang/geometry-axiom/commit/da1733b73f27f02d91d50f87a5548dde3316620d)，只在既有 `tests/test_cdp_floor.js` 新增三個測試，+66/-0。
- P：[`56a8ec6650bcfdcd7c0831a51109f2d4401a74ba`](https://github.com/ZhiQiYang/geometry-axiom/commit/56a8ec6650bcfdcd7c0831a51109f2d4401a74ba)，兩個 driver +11/-6。
- P2：[`20eaaae467d0b8988405e7f69356da0fd8c6e60e`](https://github.com/ZhiQiYang/geometry-axiom/commit/20eaaae467d0b8988405e7f69356da0fd8c6e60e)，parent 為 P；用官方 encoder 更新兩個已重審的測試 driver 作者 exclusion pin，各一行替換。這是作者來源清單修正，沒有產生或採用正式架構收據。
- P tree：`c73ac2a67a09a072afc72231fd7dd3e8da9abb52`。
- 三檔遠端/本機 bytes 已用 git blob hash 逐一核對：test `989786c3c5dfa57436103551b48673a9c478b7d3`；cdp `eff429b090a679c35011daa5fa13e5f7983f1020`；documents `eca672adec0bc45af39d273be5fa0c82d87ca673`。

修正抽出原有 URL、port、feedback 目錄隔離檢查，供 documents 直接使用。Canvas 的 capture 檢查仍先行、full/shard 兩處原 `loadPlan()` 都保留，未加繞過旗標、未放寬 Canvas 守門、未修改收據或 golden。

本機 T 提交 `52f30a63` 是環境斷線前的工作副本；遠端 T 是用相同測試檔另建的提交，不能混稱同一 SHA。

## T → P 原始驗證

- T：`node --test tests/test_cdp_floor.js`，16 tests，15 pass / 1 fail，exit 1。唯一紅燈 `DOCUMENTS_STARTUP_INDEPENDENT_OF_CANVAS_RECEIPTS`，原錯誤 `R386_CANVAS_COST_RECEIPT_REQUIRED: fixture`。
- P：同命令、同一完整 suite，16/16，exit 0。原 13 項全部保留且成功。
- 新三項測試分別守住：documents 不讀 Canvas 計畫、Canvas full/shard 遇到同一缺收據仍拒絕、documents 的 URL/port/feedback 隔離拒絕不變。
- 既有 `R360_CANVAS_SCOPE_REJECTS_SHARD_PLUS_IDENTITY_ONLY`（會從真 cdp source 擷取函式）1/1。
- 既有 Canvas 設定三項：`harness syntax and numeric outer gate retain every late first-shard block`、`CANVAS_FAKE_SCOPE rejects old aliases, unknown, mixed, modifier and golden-update shard scopes`、`original harness full/partial configuration still performs no browser work when imported`，3/3。
- 兩個 driver `node --check` 成功；`run_all.check_registry()` 回 `[]`。
- 原始輸出：`T-red.log`、`P-full.log`、`P-existing-canvas-config.log`。
- 首次本機 documents 啟動曾因 `No usable temporary directory found` 受阻。環境恢復後已在 #563 最終來源 `5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb` 跑原真 Chromium documents：47/47，exit 0；詳見下一節。遠端 PR CI 仍需對各最新 head 讀回。

## 補驗：#563 精確最終來源的原 documents 真瀏覽器

原命令 node geometry-web/documents_browser_test.js，在 #563 的 5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb 實跑完成：

- DOCUMENTS_RESULT：passedAssertions 47、failedAssertions 0；driver 與外層執行均 exit 0。
- 真桌面 1400×900 與手機 390×844：PDF 頁面渲染、寬度與縮放、Markdown 安全處理、案例及筆記往返、場景／草稿／undo 保持、零遠端請求、零 uncaught browser exceptions、零失敗資產請求，全部為原 driver 既有斷言。
- 精確來源測前後 git status 皆空，head 與 driver bytes 不變；沒有改 code、timeout、golden 或收據守門，沒有執行整個 Canvas。
- bridge／model-base 使用該 head 的原 tests/binaries.py require_fresh 成功核驗的 binary 與原 sidecar；未重建或替換其他人的 binary。完整來源／binary hashes、原 sidecar 與明示環境保存在 attestation。
- 使用獨立服務 port 18963、CDP 9463、feedback 與 Chrome profile；服務已在測後結束。
- 測前及測後原 runtime_version.py --probe 均 exit 0，fresh: true，root 相同，runtime version 皆為 f2e4119c98121e5b26e0ad15fb1cc730aa81cc09e019922fbd44e2693101582b。
- Node v24.22.3。系統 /usr/bin/chromium 的真正執行檔缺失，改用已存在且可執行的 Google Chrome for Testing headless shell 158.0.8127.107，透過原 GEOMETRY_CHROME 入口指定，沿用 --no-sandbox；原 driver 自行建立 profile、核對其擁有的 CDP endpoint。

這是 #563 最終 head 的本機真瀏覽器結果；不是 GitHub CI，也不能把其餘七張的整體 CI 算為綠。各最新 PR CI 以本批總交付讀回為準。

| 原件 | Git blob |
|---|---|
| documents-pr563-original.log | f9fff96e3304ab1b2e1ca4e7bbd912e81dc49fc2 |
| documents-pr563-attestation.json | 335ce5a34efcd218325d837b9b09d4fccdc39319 |
| documents-pr563-server.log | 430afa14e69b6bd96b4ee55754c36418c1680bc3 |
| documents-pr563-run-original.py | a0f9957f135af12ad7e7bda5ea7fd81e2924f279 |

畫面原件留在本輪專屬暫存目錄；attestation 保存八張 screenshot 的檔名、bytes 與 SHA-256，未將大圖／PDF 寫入工作區或冒充正式證據。

## 作者 exclusion pin：本輪已修正

P 改了兩個 driver 後，首次修後 #560 的 freshness 進入原 inventory 守門，報 geometry-web/cdp_test.js:1: EXCLUSION_DIGEST: immutable lf digest is absent or mismatched。這是本輪來源修改必須同步處理的作者清單，不應混同缺正式 Architecture evidence 而留給包 35。

依 tests/FRAGMENTED-REGISTRIES.md 的 architecture source manifest 流程，重新審查兩個 driver：本次只抽出原隔離設定並改 documents 呼叫，兩檔仍由 Node 測試入口執行；沒有新增產品頁面引用、產品入口或產品依賴。既有 collection、完整 path、reason 與 hashMode: lf 原樣保留，唯一變更欄位為精確來源 sha256。歷史 tests/registry-source-reviews/ 原件沒有覆寫。

產生器固定為 common P 的 tests/architecture_contract.py，Git blob b9c227c647959e0f1789d7ade0a924a9bae3b370。使用其原 fragment_manifest_files，沒有 refresh-all。#563 與 #567/#574 的 cdp 本體不同，分別依實際 source bytes 產生，沒有將 common pin 套在不同來源。

| driver／分支來源 | 更新前 LF SHA-256 | 更新後 LF SHA-256 | 新 fragment Git blob |
|---|---|---|---|
| cdp，common 與 #560/#562/#561/#566/#570 | `0683a5a818a5aa0badca82d8624d9cec8fec5b17f433a5543cf01bfe8c701bca` | `797f69f61bad656746d57005f96f570025b302a5c37cedfb1f465280a88d26b4` | `1f46cd62b630e9c2a7644125ea3b20c332fcd45c` |
| cdp，#563 | `891df55beeed21c7721700c85a89f847320d4b36ef26920f3978b9da4247dbca` | `696c4c244352cee96c4829a3ac4f3745efc8002a14f820a1df9385cba283af58` | `e0b6b3ef15ccd3dc78cae4399a1b5778eb30d9f8` |
| cdp，#567/#574 | `74a5f1d62603ae296760d1323c38167a313ea67793f1719640bd2584fd315869` | `7db9f2575f31728ee41de2ad0b16b00486701aff06576129d3d903def487799a` | `7c6ced55d460fdd66c9e1fc648013ac925514336` |
| documents，全部八張 | `0ab5cec0dd5f497e9501c68dce6970658f1d39c1f8a2c62183744b47b5826886` | `2396bbf0cd34fede97611e90f92b8df7678831ceb7ac048c783bd2048148a701` | `8f52287ce17d9e21451a93e08f715101d3be981c` |

兩個 fragment 的固定路徑為 geometry-core/domain-decoupling/product-architecture.d/exclusions/geometry-web/cdp_test.js.json 與同目錄的 documents_browser_test.js.json。

專項原始驗證 review-pins-raw.log exit 0，涵蓋全部三種 cdp 來源：

- 遠端 source、舊 fragment、官方 encoder 和 root manifest 的 Git blob 逐 byte 相符。
- 原 encoder 能重現舊 fragment 的完整 bytes；新輸出只有這兩個 sha256 欄位改變，分類、理由、hashMode 與 root config 不變。
- 原 scanner 在只含兩個 driver 的隔離 inventory probe 接受新 pin。
- 逐個換回舊 pin，均被同一 EXCLUSION_DIGEST 拒絕。
- 對每個 driver 加一 byte 後，新 pin 亦拒絕；驗後逐 byte 還原。

這只驗兩個具名 driver 的作者 pin，不是完整 repository Architecture evidence，沒有以此聲稱正式 AE 或全 repo freshness 已綠。原件包括 review-pins.py、review-pins-report.json、review-pins-raw.log、driver-references.log。

## 共同修正的傳播獨立核對

先以原 head 與第一輪修正 head 做完整 compare：八張的三個共同檔案 patch（忽略 hunk 行號）全部逐字相同。#563 原 cdp 其餘內容、#567/#574 原新增測例均保留。#562 額外 Z3 fixture 修正只有 beginTimberPreview('framing-template') 一行。

P2 後再讀每張合流 commit：除 #562 同時接入下節 H4 修正外，全部只更新兩個作者 pin，各 +1/-1；各自 fragment blob 精確等於 encoder 輸出。每張第一父提交都是更新前 head，原工作沒有被覆蓋。

| PR | P2 後核對 head | 本次 commit 的變更 |
|---|---|---|
| #560 | `3269f1dd0822ddebb921d9026758fb14266df11d` | 兩個作者 pin |
| #562 | `66f97dbde41b7ca37ea370da2f5f3d929597d1ff` | 兩個作者 pin，另接 H4 來源測試修正 |
| #563 | `5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb` | 兩個作者 pin，cdp 採 #563 真來源 |
| #561 | `6d77f09f549039543c871f0229ad1069db8f4d56` | 兩個作者 pin |
| #566 | `e83f42516f3c48227f19cbcb3d0b68abe0b5a453` | 兩個作者 pin |
| #567 | `5485958c7602b58110343e73f8b445fabd48630b` | 由新 #566 繼承，cdp 採 #567 真來源 |
| #570 | `75d17bb57acdad36a69280b6b72fd601b5aa739d` | 兩個作者 pin；第一父提交保留其他人更新的 36c78606 |
| #574 | `43a5c8265a048d5e3f119476888deec96551443b` | 由新 #567 繼承，cdp 採 #574 真來源 |

#570 在第一輪共同合流 44470450 之後另有 11 個 C1、R13/#550 與記帳提交；本次 pin 合流以其最新 36c78606 為第一父提交，完整保留。不要以本輪起點 238f51db 的 CI 代替最新 head。

證據：propagation-audit.json、P2-propagation-audit.json。這些是來源與祖先核對；每張正式 CI 的最後讀回由本批總交付表記錄，不能用本表的來源核對代替 CI 成功。

## H4 固定歷史負測具：獨立審核

另一路 native 診斷在 #562 找到真失敗：tests/diagnostics/derived_host_registry_adversary.py 用固定 #539／#533 歷史 fixture 呼叫當前 test_workspace_historical_budget。歷史 fixture 沒有 H4，新增的 35 套 H4 當前正向檢查卻先報 H4_NEW_SUITES_REGISTERED_ONCE（35 != 0），未到原本要驗的收據裁判。

獨立讀取本批 13 張及 main、#539、#557 的 tests/test_unittest_runner.py，只有 #562 含這段 H4 檢查。#562 的 H4 基底 43ef9d1d5374075126d7ee70dc43af2a0adf4ba7 與該 PR 起點在此檔的 blob 完全相同（d0ed80a9afc94ac0b1915da2ef22c744cc3eee83）；修正落在該基底鏈，僅向 #562 傳播。

已遠端讀回修正 [378391e6ec34e7a3495b8d8e2953521fb6906898](https://github.com/ZhiQiYang/geometry-axiom/commit/378391e6ec34e7a3495b8d8e2953521fb6906898)，parent 是 Z3 基底修正 59d046842b71287be349978b9cc409c14d69fb8e。只改 tests/test_unittest_runner.py，+5/-10：

- H4 的完整數量、精確順序與獨立成本集合三條當前正向合約，收斂在既有 test_h4_new_suite_declarations。case 數沒有改。
- 固定歷史 replay 移除這三條與其歷史範圍無關的前置；後方 H4 subset accounting 原樣保留。
- 固定 fixture、adversary、historical_native_registry.classify 與原 timing_profile 收據裁判皆未改，也未 mock H4 常數來造綠。

已直接讀取另一 agent 的原始執行輸出：test_derived_host_presentation.js 單檔 25 項由 22/25 變為 23/25，目標 R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION 轉綠。兩項剩紅分別為 R386_CANVAS_COST_SOURCE 與 R386_CANVAS_COST_RECEIPT_REQUIRED: P1285，仍列 a 類。這是單一檔案診斷；正式 node:derived_host_presentation registry execution 還包含另一個 .cjs 的 6 項，宣告為 31 項，這次 H4 單檔原件不能聲稱完整正式 suite 已跑完。

四個保留拒絕控制全部符合預期：缺 H4 宣告仍報 REGISTERED_ONCE、錯順序仍報 REGISTERED_IN_NEW_FRAGMENT、空成本集合仍報 HAVE_INDEPENDENT_CI_RECEIPTS，不 mock 的當前 H4 仍被原 R386_NATIVE_EXACT_EXPECTED: node:h4_pf4b_bridge 拒絕。沒有將當前 H4 缺正式 census／成本冒充通過。

原始單檔 25 項 log blob：31a4abddc5bf7a9743cfb023a75bf5accb6810c0；拒絕控制 log blob：3f9c93a766baa376c563d87ed1875db2cf98ac25；適用範圍查表：h4-scope.json。

## 交包 35 的正式證據清單

本輪已修作者 driver pins；以下正式證據仍未產生或採入，不能和作者來源清單混為一項。

1. test_cdp_floor.js 屬 node:tests-js，不是獨立 cdp-floor suite。來源宣告 tests/suites.d/node__tests-js.json、成本 tests/native-costs.d/node__tests-js.json、歷史 amendment tests/registry-evidence/native-amendments/node__tests-js.json。共同基底原 48 檔/843 tests；單檔由 13 增 16，完整 suite 的正式 census/成本仍要重新實跑採入，不能沿用舊來源收據。
2. 正式 Architecture evidence：兩個作者 pin 已隨 P2 更新，完整 manifest 輸入閉包因而變更。需原流程在各適用 head 真跑並採入正式原件。舊 tests/registry-source-reviews/ bytes 保持，沒有改舊審閱原件替新來源續綠。
3. 原有八張 Canvas 成本缺漏／過期仍存在。documents 修正僅解除獨立 documents 的錯誤前置，Canvas full/shard 仍照原流程拒絕。
4. #562 的 H4 pending native census／成本仍存在；H4 邏輯修正保留原拒絕。正式採入由包 35 按實際來源完成。
5. 本次沒有產生或修改 mutation ledger；是否另需 ME，以各最新 head 原 freshness 守門讀回為準，不能從本專項推定。

## 紀律

未改公理層.md，未修改產品行為，未合併 PR，未關閉 PR，未自行出可合併結論。共同 documents 修正在共同基底只做一次，再保留同一 T/P/P2 祖先傳入各底層與真上層分支。H4 特有修正只在其基底鏈落一次，沒有複製到不含 H4 的分支。
