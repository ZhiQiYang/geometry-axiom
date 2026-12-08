# 既有 PR 共同 CI 根因、修正與交接

本批範圍：#560、#562、#563、#561、#566、#567、#570、#574、#575、#565、#569、#543、#542。分支與證據目錄沿用批次名稱 20261209；實際查證日期為 2026-12-08（Asia/Taipei）。

## 交付狀態

已推送七類保留在最終分支的 b 類修正：documents 啟動誤依賴 Canvas 成本、Z3 測具 preview owner、H4 當前契約誤套固定歷史負測具、正式收據放行後的歷史 suite 分類、H1 HTTP 能力查詢 mock、H1 閱讀器生成追溯資料，以及 H1 pair-guide 撤回掛點。pair-guide 已在環境恢復後補齊原完整 P：21/21、0 skip、exit0，五個 native 撤回均為 0→1→0。另修正本輪 driver 改動漏同步的兩個作者來源 pin。

第八個曾觀察到的 b 類問題是 H1 的 A1 成本比較衝突。原作者後來在 834961bb 保留既有規劃預算，已解掉衝突；本輪先前的動態斷言方案 97b3df62 已退役，最終分支保留原具名固定斷言。完整演變和原驗證留存，不要求重做已完成項目。

共同 documents 修正在 main 的共同基底做一次，傳入八張受影響的 codex PR；Z3／H4 專屬修正在 H4 見證基底做一次，只傳入 #562。歷史分類重用 #561 已有修法，僅傳入仍缺少該修法的分支。所有推送、變更檔案與父鏈已讀回；詳見 [push-trace.json](push-trace.json)、[documents 傳播核對](documents/propagation-audit.json)、[來源 pin 傳播核對](documents/P2-propagation-audit.json)。

**沒有宣告整批 CI 全綠。** 最後快照是 2026-12-08 21:11:34（Asia/Taipei）；所有 Geometry integration run 仍未結束。該快照已完成而失敗的 43 個 job，第一失敗均為 a 類正式收據或其上游衍生。排隊中的測試，以及新 head 尚未重新執行的項目，不能推定通過。正式 census、Canvas 成本、ME／AE 原件仍只列清單交包 35；作者來源 pin 不等於 AE 收據。

本輪沒有合併、關閉或新開 PR，沒有修改公理層.md，沒有新增功能，也沒有實作待拍板規則。本輪未寫入 claude/ 原 refs；#542／#543 修正依要求推到 codex/<原分支名>-fix-20261209 並留言指向。後來他人已在原 PR 採入修正，本輪再將兩個 codex 分支收斂為與該原 head **完全相同的 Git tree**：#542 為 e4910cb4／原 47cc93b6；#543 為 e54c27f0／原 834961bb。#542 的產品 readFault 補丁仍由 #569 承接，沒有再複製。這是程式修正與驗證交付，不是可合併結論。

## 1. 每個失敗 job 的第一失敗行

完整表：[first-failures.md](first-failures.md)；機器可讀原件：[first-failures.json](first-failures.json)。

初查共 **146 個失敗 job，146 份原始 log 全數取得第一失敗行**。每列都有 PR、固定初查 head、workflow run、job、原始 log URL、1-based 行號與原文。各 PR 列數如下；這是初查快照，不代表修後最新 CI：

| PR | 失敗 job 數 |
|---|---:|
| #560 | 13 |
| #562 | 13 |
| #563 | 13 |
| #561 | 12 |
| #566 | 13 |
| #567 | 13 |
| #570 | 13 |
| #574 | 13 |
| #575 | 9 |
| #565 | 9 |
| #569 | 9 |
| #543 | 8 |
| #542 | 8 |
| 合計 | 146 |

下游 complete coverage 的拒絕另標為上游衍生，不把它們當成許多獨立產品缺陷。#575 的八個 browser cancelled 也沒有混入 failure 計數。

## 2. 按根因分群

| 群組 | 根因 | 影響與處置 |
|---|---|---|
| a：native census／成本 | pending census、來源不符或新增 suite 尚無正式原件 | registry 先拒絕，六個 native shard 及 coverage 被連鎖擋住；逐項交包 35。 |
| a：Canvas 成本 | P1285／P5193／P1163／P2053／P5356 無正式成本，或 R386_CANVAS_COST_SOURCE | Canvas 兩片及彙整繼續按原規則拒絕；本批未繞過正式門。 |
| a：ME | 149 stale、78 stale，或 full current mutation ID coverage differs | 來源／裁判閉包已變；不能以 rerun、局部綠或手填摘要代替原始全表。#565／#575 的原完整 ME／AE 已由他人採入；本輪改動的來源仍須按最後輸入重核。 |
| a：AE | 完整目前輸入沒有相符 raw architecture bundle | #560 初查為此類；#569 已由他人採入。共同 driver／作者 manifest 更新後也需正式重核。 |
| b1：documents 啟動耦合 | documents 使用 Canvas 的 runConfiguration()，先讀完整 Canvas 計畫 | 八張文件測試尚未執行第一個斷言就被成本門擋住。已在共同基底修復，Canvas 守門保留。 |
| b2：Z3 owner 測具錯誤 | 測具預設 timber-edit，實際測試 framing-template-confirm | #562 隱藏的三個測試失敗；最低 H4 基底一行修正，27/30 → 30/30。 |
| b3：H4 歷史測具耦合 | 當前 H4 的 35 套正向存在性檢查，被套到早於 H4 的固定歷史負測具 | #562 的偽成本測試尚未到原收據裁判就失敗。保持當前契約，移出歷史 replay；單檔 22/25 → 23/25，餘兩項 a；正式 registry 另有六項當時未親跑。 |
| 本輪引入後已修：作者 pin | driver 變動後兩個 exclusion digest 未同步 | 中途 #560 新 CI 由 AE STALE 變成 EXCLUSION_DIGEST；用官方 encoder 只更新兩個已重審來源的 pin。正式 AE 仍另列 a。 |
| b4：歷史 suite 分類 | 手列 fragment_additions 漏掉已嚴格驗證的 node:j5_r05_source_diagnostics，baseline 在 R396 先失敗 | 重用 #561 已有動態分類，完整 registry 兩檔 30/31 → 31/31，原偽成本裁判仍拒絕。 |
| b5：H1 HTTP 測具 | view/read 新增能力查詢，舊 mock 把單字 view-capabilities 當 kind/path，提前回 INVALID | 只有 #543 受影響；新 codex 修分支 T 1/2 → P 2/2，相關 transport 3/3。 |
| b6：H1 閱讀器產物過期 | H1 來源函式已新增／改名，生成 HTML 還是 main 舊版本 | 原 53 項 44/53 → 53/53；只用原官方生成器更新 D6／D6a／D9 三個來源追溯列。 |
| b7：H1 pair-guide 負控制掛點 | readiness 重構後舊測具仍找原來源句，沒有真的執行目標撤回 | 已推唯一定位字串修正；原完整 21 項 T 20/21 → P 21/21，五個 native 撤回 0→1→0。恢復後補齊原件，原環境阻塞已解除。 |
| b8：H1 成本與既有具名斷言衝突 | 中途 head 將 derived_host 規劃預算換成 6000ms，固定斷言仍為 30000ms | 原作者 834961bb 保留原規劃預算，已消化；原固定斷言保留。先前 97b3df62 動態替代方案退役，最終 e54c27f0 不含該變更。 |
| c：基底／前置 | H4／H3／H5 見證基底、#566→#567→#574、#539／#540 前置 | 記錄真正依賴，缺陷提到最低適用基底；不能說 main 本來全紅。 |
| d：取消／環境 | #575 browser 被取消；本機磁碟與服務中斷；舊 timeout 需現行實跑判斷 | 取消不等於產品測試失敗或成功。未確認發起者，不把後續連線拒絕當根因。 |

c 是來源與落地關係，可與 a／b 同時成立。第一失敗行只代表正式 CI 當時走到哪一關；下列 b 診斷透過直接執行原測試，暫時略過最前面的收據入口，沒有修改或削弱 CI 守門。

## 3. 已推送的修正 commit 與 T → P

| 修正 | commit | 原始實測 |
|---|---|---|
| documents T | [da1733b73f27f02d91d50f87a5548dde3316620d](https://github.com/ZhiQiYang/geometry-axiom/commit/da1733b73f27f02d91d50f87a5548dde3316620d) | 原完整 test_cdp_floor 加三個測試後 15/16，唯一新增 independence 測試紅；[原 log](documents/T-red.log)。 |
| documents P | [56a8ec6650bcfdcd7c0831a51109f2d4401a74ba](https://github.com/ZhiQiYang/geometry-axiom/commit/56a8ec6650bcfdcd7c0831a51109f2d4401a74ba) | 同一 test_cdp_floor.js 單檔 16/16（非完整 node:tests-js）；既有 Canvas 設定 3/3、來源擷取 1/1；[原 log](documents/P-full.log)。 |
| 作者來源 pin P2 | [20eaaae467d0b8988405e7f69356da0fd8c6e60e](https://github.com/ZhiQiYang/geometry-axiom/commit/20eaaae467d0b8988405e7f69356da0fd8c6e60e) | 三種 cdp 真來源分別編碼；舊 pin 拒絕、新 pin 通過、來源增一 byte 再拒絕。只兩個 sha256 欄位改動；[核對原件](documents/source-pin-audit.json)。 |
| Z3 owner P | [59d046842b71287be349978b9cc409c14d69fb8e](https://github.com/ZhiQiYang/geometry-axiom/commit/59d046842b71287be349978b9cc409c14d69fb8e) | 同既有完整 30 項，27/30 → 30/30，0 skip；[紅](lower/z3-current-red.log)、[綠](lower/z3-current-green.log)。 |
| H4 historical P | [378391e6ec34e7a3495b8d8e2953521fb6906898](https://github.com/ZhiQiYang/geometry-axiom/commit/378391e6ec34e7a3495b8d8e2953521fb6906898) | 同既有單檔 25 項，22/25 → 23/25；餘下兩項 Canvas a；四個拒絕控制保留；[紅](lower/derived562-current.log)、[修後](lower/derived562-after-h4-scope.log)、[負控制](lower/h4-positive-controls.log)。 |

### 為什麼 documents 在 #539、#557 綠，八張卻紅

初查 #560 的紅 head 與 #539／#557 綠 head，兩個 driver 的 Git blob **完全相同**：

- cdp_test.js：77e39ef883d08e098f1ecdfa128a5acb22a02305。
- documents_browser_test.js：34e870337ba801b406adac9d4a031a77be5c71d7。

差別是各分支的 Canvas 成本輸入與新鮮度。documents 的入口會呼叫 cdp_test.runConfiguration()，無 Canvas scope 旗標時先要求 shards.loadPlan()。所以同一份文件程式在 Canvas 成本齊備的 #539／#557 跑出 47/0，在八張缺成本分支卻還沒開始文件斷言就中止。[完整原始對照](documents/report.md)

P 把既有 URL、port、feedback 目錄隔離檢查抽為 isolatedBrowserConfiguration()，讓 documents 使用。Canvas capture 檢查與 full／shard 兩條 loadPlan() 都保持原流程。新增測試同時證明 documents 不讀 Canvas 計畫、Canvas 遇到同一缺成本仍拒絕、文件環境隔離拒絕不變。這處修正改的是驗收入口，沒有新增產品功能或更新 golden。

P2 後另在 #563 本機驗證固定 head 5ae2b49e（P2 後），用真 Chrome for Testing 158 與同一 head 的 fresh bridge／model-base 執行原 documents driver：**47/47、0 failed、exit0**，包含桌面1400／手機390、PDF／Markdown／案例匯出、零遠端請求與零 uncaught error。runtime 前後相同，git clean，來源未改。這是本機真瀏覽器結果；最新遠端 CI 仍分別列在末節，沒有替八張 CI 先填綠。[原 stdout](documents/real-browser.log)、[完整身分／runtime 原件](documents/real-browser-attestation.json)

收尾遠端驗證已取得：#563 同一 head 5ae2b49e 的 [browser (documents) job147433733639](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023142/job/147433733639) 為 success；原 log L570 明列 DOCUMENTS_RESULT passedAssertions=47、failedAssertions=0，桌面／手機 viewport 與原流程均保留。該 head 的 browser (assembly) 也已 success。其他 documents 仍執行／排隊或尚無 job，不一併填綠。[遠端完整 stdout](documents/github-pr563-green.log)

八張不是八份複製修法：全都保留同一 T／P／P2 祖先。#563、#567／#574 原本 cdp 本體有其他測例；傳播時只套相同兩個差異區塊，保留各自其餘內容與真實來源 hash。[差異與父鏈核對](documents/P2-propagation-audit.json)

### Z3 與 H4 為什麼只修 #562

#562 的 Z3 執行閉包 23 檔在其 head 與 H4 見證基底 43ef9d1d 逐檔相同。正式 Session 原本就傳 framing-template；失敗只在測具 pending() 忘了傳種類。P 僅補參數，原產品 owner 拒絕和全部測試斷言保留。[來源比對](lower/z3-base-source-comparison.json)

H4 的固定負測具源自 #539／#533，刻意沒有後來新增的 35 套 H4。原測試卻在進入歷史收據裁判前要求它擁有全部 H4，因而得到 35 != 0。P 把當前 H4 的數量、順序、完整成本集合放回既有當前 H4 測試；歷史的 subset accounting、固定 fixture、adversary 與原裁判都不動。13 張中只有 #562 含這組檢查。[適用範圍](lower/h4-scope-audit.json)

兩個修正以 43ef9d1d → 59d04684 → 378391e6 的同一條 H4 基底鏈傳入 #562。負控制證明缺宣告、錯順序、空收據集合仍各自拒絕；真正未採入的 H4 registry 仍被 h4_pf4b_bridge census 門拒絕，沒有用假的計數讓 CI 綠。

## 4. a 類：交包 35 的清單

以下以初查首因列出具名缺件；它不是宣稱已窮舉門後全部 pending registry。包 35 應對最終 head 枚舉並用原官方量測／importer 採入。

| PR | Native census／成本首缺 | Canvas 正式成本 | ME／AE |
|---|---|---|---|
| #560 | 520e5f50 已採 b183-walk-contract；新首缺改為 node:b183_finish_form | COST_SOURCE，尚待正式量測原件 | AE 完整 bundle 已由他人採入，從重做清單移除；新 native 的 ME strict_exit=0。 |
| #562 | node:h4_pf4b_bridge | P1285 | ME 149 stale；原 freshness 未走到 AE。 |
| #563 | node:h3_skeleton_ui | P5193 | ME 78 stale；原 freshness 未走到 AE。 |
| #561 | node:d06_snap_labels | P1163 | 修前 freshness 已綠；本輪 driver／作者 manifest 改變後需重核 AE。 |
| #566 | node:framing_openings_session | P2053 | ME 149 stale；原 freshness 未走到 AE。 |
| #567 | 同 #566 前置 | COST_SOURCE | ME 149 stale。 |
| #570 | node:h6_cold_open | P5356 | ME 149 stale；後續其他人另有提交，量測須依最終 head。 |
| #574 | framing_openings_session 前置；另有本片 py:test_r03_beam_wrap_geometry_oracle pending | COST_SOURCE | ME 149 stale。 |
| #575 | 本片三份 census 已採入 | 初查 browser cancelled，最新 run 另讀 | 9f9c231 已由他人採入原來源 ME／AE，88f6e9ee 另補文件，跳過重做；本輪測具來源變動後，dd8d878 新 CI 再報 78 stale ME，須按最後裁判閉包重核。 |
| #565 | o467_touch_controller 等九份，見下表 | 初查雙片及文件綠 | 0eda6bb 已由他人採入同來源 ME／AE；九份 census 仍未補，新 registry 再次確認 o467_touch_controller。 |
| #569 | 初查 j5_r05_source_diagnostics；後由 25b5e5c 採入，跳過重做 | 初查全部 browser 綠 | 原 AE 已由同一 commit 採入；本輪歷史測具變動後，60bb549 的 native4 已實報 78 stale ME，按最後裁判閉包重核。 |
| #543 | 他人已採入 X7=20、derived_host=31、source_timber=16 的三份 census／成本；834961bb 另完成既有預算整合，跳過重做 | 初查全部 browser 綠 | HTTP／reader／pair-guide／歷史分類已由他人採入原 PR；新的 ME／AE 是否符合最後來源，待原門完成；本輪不另造收據。 |
| #542 | 47cc93b6 已由他人採入 node:j5_r05_source_diagnostics=13、py:test_axiom_layering_draft=16，從待補清單移除 | 初查全部 browser 綠 | 共同歷史分類已由他人採入；新 freshness 已實報 78 stale ME；其餘來源按最後 head 重核。產品 readFault 補丁由 #569 承接。 |

#565 九份待 census：node:o467_touch_controller、py:test_axiom_traceability、py:test_geometry_properties、py:test_j3_native_registry_git、py:test_mutation_fragments、py:test_r03_mutation_coverage、py:test_x3_r43_kernel、py:test_z5_probe_contracts、py:test_z6_suspended_ceiling。[來源與採入原件](upper/summary.md)

本輪正當測試／driver 修正也產生以下正式來源更新需求，不能沿用舊收據：

| 受影響 suite／原件 | 正式動作 |
|---|---|
| node:tests-js | test_cdp_floor.js 由 13 增 16；完整 suite 重新 census／成本。原共同基底 48 檔／843 tests 不能手填成新值。宣告、native cost、native-amendments 三者按原流程採入。 |
| #562 node:z3_frontend_lifecycle | 宣告 pending-ci-census；正式成本片段目前不存在，原量測/importer 應建立。局部 30/30 不冒充正式 census。 |
| #562 py:test_unittest_runner | 宣告仍歷史 count19，原 H4 基底與修後結構均有 20 tests；本修未增減 test。原 historical-timings 成本需重核，不手改 expected。 |
| 八張共同 driver／manifest 的 AE | 兩個作者 source pin 已合法更新；完整 AE 的輸入因此變更，正式 bundle 應在各真正適用輸入上重跑並採入。 |
| 各分支頂層 Python 測具的 ME／suite 來源成本 | Z3、H4、共同歷史分類及 H1 測具改動後，按最後完整來源閉包重核。#575／#569 新 CI 已重新報 78 stale；不能因只改測試而沿用舊 ME。包 35 依正式 suite inputs 判斷，不手填 count 或來源 hash。 |

### 已有原件，避免重跑或重造

- #565：[Mutation evidence 47901041085](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47901041085)，對 a44b6e5 同 head success；mutation artifact 16101056865、architecture artifact 16095998774，其後已由 0eda6bb 採入，從原待辦移除。
- #575：[Mutation evidence 48037241535](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535)，對 59f9094 同 head 全部 10 jobs success；mutation artifact 16160032256、architecture artifact 16157795377，其後已由 9f9c231 採入，從原待辦移除。
- #569：[25b5e5c](https://github.com/ZhiQiYang/geometry-axiom/commit/25b5e5c804025f9c62a2e6db394d105d7e1bf111) 已採入 native run48022622012／artifact16150498935 與 AE run48021983329／artifact16149254674。其父為 c43ac7b，13 個變更全為證據／登記資料；本批直接跳過重做。[讀回證據](upper/receipt-adoption-readback.json)

## 5. c 類：基底與前置

main 16f64b65 的 [run46739198102](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46739198102) 是 **18 success、1 cancelled**：六 native、registry、freshness、八 browser 及 Canvas complete 均綠，只有 native complete 在下載 artifact 時取消。因此沒有「所有 PR 都因 main 本來全紅」這個結論。[main 原件](main-baseline.json)

| 範圍 | 來源／前置 | 本批處理 |
|---|---|---|
| #560 | main16f64b65 | 共同 documents T/P 立於此共同基底，再傳入分支。 |
| #562 | H4 見證 base43ef9d1d；承接 #560 舊接縫與 H4 | Z3／H4 歷史測具提到此基底修一次；產品正式進 main 仍待 #560 與 H4 正式路徑。H4 另張正式 PR 號未確認。 |
| #563 | H3 見證 base06790743 | 待 #560 與正式 H3 路徑；H3 正式載具 PR 號未確認。 |
| #561 | H5 見證 base1ced3f4a | native／Canvas pending 由前置 H5 帶入；待 #560 與 H5 正式路徑。 |
| #566 → #567 → #574 | 真正三層疊加 | 同一共同修正先進 #566，#567 以新 #566 為父，#574 以新 #567 為父。 |
| #565 | 以 #539 的 99f59a86 為 base | 等 #539 正式落地後再處理本片對 main 的基底；本輪不合併。 |
| #575 | 依 #540 b3b21eb8 | 等 #540 正式落地；待拍板規則保留。 |
| #542／#569 | 同一來源診斷工作，兩分支已 diverged | #569 已含更完整 readFault 修正，避免再複製 #542 留言補丁；#542 本身未因此快轉或轉綠。 |

## 6. 已完成或未重現，因此跳過

- #563 H3 lifecycle：本輪本機驗證固定 head 5ae2b49e（P2 後），按原 registry 重建獨立 bridge／model-base，原兩例完整執行一次，2/2、0 skip、exit0，24.593 秒；第一例 20.287 秒、第二例 3.965 秒。未修改 120 秒/test 或 300 秒/suite，歷史 timeout 本輪未重現，不為它新增補丁；歷史逾時根因仍未確認。[H3 原件](upper/h3-lifecycle-summary.md)
- #562 model_update_faces：本輪用原 tests/binaries.py 重建真 bridge／model-base，原 90 秒 producer 時限不變；app 7/7、review 5/5、0 skip，舊失敗未重現。[app log](lower/model562-current-app.log)、[review log](lower/model562-current-review.log)
- #569 source diagnostics：既有完整 suite 16/16、0 skip；23 份來源／fixture 逐檔 Git blob 相符。實跑在 c43ac7b，後續 25b5e5c 只改證據，這 23 檔未變。[原 log](upper/pr569-node-j5.log)、[來源核對](upper/pr569-source-attestation.json)
- #542 留言的 readFault preview 修正已由 #569 覆蓋，且有確認時再次拒絕與恢復提示，跳過重做；不把 #542 原分支冒稱已修。
- #562 PF6 surfaces 測具補丁、H4 已停用入口及取消交界診斷、#563 回共用網格與文字補丁已在初查 head，跳過。
- #561 舊 freshness timeout/cancelled 已被後續 success 取代，跳過舊失敗；本輪改變來源後的新 freshness 仍看最新 CI。
- #575 三個新增 census 已採入、registry 綠，不再列成缺三份 census；其後 ME／AE 也已採入；最新 CI 仍須驗收，舊 browser 取消不當成新 head 的結果。

## 7. d 類與未確認範圍

#575 八個 browser 的實際狀態為 cancelled。六個尚未開始任何 step；兩個 Canvas 執行中被取消。原 log 的第一個控制事件是 The operation was canceled；停止前 83 assertions、0 failed、completed=false。取消後服務停掉才出現連線拒絕，不能將後者當成產品根因。取消發起者與原因未確認。[原 run](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867)

#575 native complete 的 log 本輪最終已取得：L480 為 Total of 0 artifact(s) downloaded，L492 為 ValueError: 缺少原始分片收據。六片先被 78 stale ME 擋住，彙整沒有原件可驗；原 coverage 撤回與 archive A01–A06 自測仍通過，歸 a 衍生。[完整 log](upper/pr575-native-complete.log)

本機一度發生磁碟滿、暫存服務／工作樹中斷。pair-guide 最初因此未取得 P 結果；恢復後已補齊完整 21/21、原 stdout、結束碼、五個撤回與測前後身分，這個驗證缺口已解除。這些本機限制不能拿來替遠端 CI 免責。其餘未直接執行的全量 native／Canvas，仍不可由局部綠推定全綠。#543 的歷史 I/O 抖動沒有在本批重跑，不提高預算。


## 8. 收據解除後新增的真失敗

### b4：手列新增 suite 清單漏掉已正式驗證的 suite

#569 在 25b5e5c 採入 census／AE 後，registry 與 freshness 轉綠，native 5 才跑到 derived_host 偽成本測試而失敗。原 artifact 的 baseline 已通過原 timing_profile，手列 fragment_additions 卻缺 node:j5_r05_source_diagnostics，使 R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS 提前拒絕，尚未進入刻意撤收據的負控制。這是沿用 main 舊分類實作的 b／c；main 原有集合仍通過，並非 main 原 CI 已紅。

#561 的 H5 見證基底 1ced3f4a 已有較小單檔修法，本輪直接重用它：從實際 new/ rows 與原 strict timing_profile 驗證名單取交集，所有既有具名數量、順序、成本及歷史預算斷言保持。共同最低基底 P 為 [0c069d5d](https://github.com/ZhiQiYang/geometry-axiom/commit/0c069d5d3d0e4a8fb315790ffdd2db08dee9be40)，parent 是 main16f，只改 test_unittest_runner.py，+11/-5。共用文件修正載具另以 [9b1ae10a](https://github.com/ZhiQiYang/geometry-axiom/commit/9b1ae10ad0258c6e1b7f701861fbba5f2e22deec) 接入相同檔案。兩者分開保留，讓不需 documents 修正的分支只接歷史分類。

本輪按正式 registry 原命令執行兩個檔案：test_derived_host_presentation.js 與 tests/diagnostics/derived_host_canvas_contract.cjs，T 30/31 → P 31/31、0 skip。原 adversary 仍進入原 timing_profile，因缺 node:derived_host_presentation 正式成本而被原裁判拒絕；historical budget 與既有 receipt provenance mutations 另 2/2。[完整根因](historical/summary.md)、[T](historical/T-registry.log)、[P](historical/P-registry.log)、[原負控制](historical/original-adversary.log)

#560／#562／#563／#565 已有等效 generic 修法，#561 已有本次原修法，全部跳過。其餘適用分支只套同一函式差異；#567／#574 的 R13／H2，以及 #543 的 V1／H1 具名正向全部保留，19 個 test method 的名稱／順序不變。[獨立完整差異核對](historical/variant-review.json)

本輪沒有改 adversary、歷史 catalog、任何正式 census／成本／ME／AE 或 timeout。test_unittest_runner.py 的正式來源成本與其 oracle 閉包需要包 35 在最終來源上重核；先前已採入的其他 suite 收據不重做為同一缺件。[他人採入的完整差異](upper/new-adoptions.json)

### b5：H1 HTTP 測具缺能力查詢回覆

#543 的三份 census／成本在 8f52110 採入後，native4 真正跑到 WorkspaceViewServer，在 KILLER[view_http_route] 以 0 != 1 失敗。產品 read 原本新增 view-capabilities 查詢；舊測具用二段 split 解析單字命令，ValueError 被產品按規則轉成 INVALID。13 張源碼盤點只 #543 有此能力前導與舊測具的組合。[原 CI](upper/pr543-native4.log)、[範圍核對](http543/scope-13-prs.json)

已依 claude 分支規則推到 [codex/claude/h1-capacity128-20261202-fix-20261209](https://github.com/ZhiQiYang/geometry-axiom/tree/codex/claude/h1-capacity128-20261202-fix-20261209)：T [dbf07aef](https://github.com/ZhiQiYang/geometry-axiom/commit/dbf07aef6c947b16179d00a8d4098b63f93d6576) 加 read/pick 的精確命令序列，原兩項仍 1/2；P [54109f0b](https://github.com/ZhiQiYang/geometry-axiom/commit/54109f0bb87706267ac581d9c4bd8702c5bb7c7e) 補既有 H1 能力宣告回覆後 2/2，相關 WorkspaceViewTransport 全部 3/3。原 KILLER、1 MiB 上限、payload、伺服器路徑、清理與回覆斷言保留，產品和 timeout 不變。P 同時接入共同歷史分類，V1／H1 正向保留。[完整來源與原件](http543/summary.md)、[T](http543/T.log)、[P](http543/P.log)、[transport](http543/transport.log)

#542 的共同歷史修正另在 [codex/claude/j5-apply-20261202-fix-20261209](https://github.com/ZhiQiYang/geometry-axiom/tree/codex/claude/j5-apply-20261202-fix-20261209)，commit [7bd75e5f](https://github.com/ZhiQiYang/geometry-axiom/commit/7bd75e5f5f2591097d37bfc2bbd269c652cd8e69)，只改 test_unittest_runner.py。原產品 readFault 仍沿 #569 收斂，不重做。

已在原 PR 提供可用修正連結：[#542 留言](https://github.com/ZhiQiYang/geometry-axiom/pull/542#issuecomment-7516276188)、[#543 留言](https://github.com/ZhiQiYang/geometry-axiom/pull/543#issuecomment-7516276676)。沒有新開 PR。原 claude PR 的 CI 與新修正分支分開記；現有 [Geometry integration trigger](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/.github/workflows/integration-tests.yml) 僅 pull_request 與 main push，新分支未自然觸發整合 CI，不能宣稱其遠端已綠。


### b6：H1 閱讀器追溯產物未重建

#543 新 native6 在收據放行後，原 py:test_axiom_reader 出現 9 個失敗；job 摘要只列前八個，已取完整 artifact 核實全部九個。固定 8f521106 的原 53 項實際重現 44/53 通過；使用未改的 geometry-guide/sync_axiom_reader.py 重建後，原 53 項 **53/53、0 skip、exit0**，原 1200 秒時限不變。

唯一來源檔變更是生成的 geometry-guide/公理層-閱讀器.html，僅三處追溯列：D6 加 scene_guide_capacity_error；D6a 更新 reference_geometry_quantity_raw；D9 更新 reference_dump_id_compare。完整差為 +124 Unicode 字元／+125 UTF-8 bytes。公理、白話原件、生成器、matrix、產品及測具均同原 blob；388 檔相依來源逐 SHA 驗證，測後唯一差異仍是 HTML。

P 已推至既有 H1 fix 分支：[1ee086ee](https://github.com/ZhiQiYang/geometry-axiom/commit/1ee086ee3ce7368baa1a6593b67812d1b9b1a405)，parent 54109f0b；遠端讀回只有該 HTML。不是更改公理，也沒有手工修 golden 讓測試遷就結果。[根因與三處來源](reader543/summary.md)、[完整產生差分](reader543/generated.diff)、[P 原 log](reader543/P.log)、[原 53 項 baseline 結果](reader543/baseline-run.json)、[測後身分核對](reader543/after-attestation.json)。baseline 完整原 log 以 gzip 保存，未截斷。



### b7：H1 pair-guide 負控制掛點過期，完整 P 已補齊

#543 新 native1 的第一失敗是 pair-guide-order 找不到唯一來源句。根因來自 H1 308e88d9 的 readiness 索引重構：等義守門由即時 boundary-pair 查詢改為 ready->grouped，測具仍指定舊 literal，尚未進入撤回裁判。13 張逐檔比較，只有 #543 使用新來源；其餘 12 張仍匹配原掛點，沒有複製修改。

P [95f09c62](https://github.com/ZhiQiYang/geometry-axiom/commit/95f09c62ed9174a4986d6998830ff0b436069dff) 只改 tests/test_geo318_reading_a_oracle.py +1/-1 的 before 定位字串。產品、count(before)==1、原場景、guide roundtrip 裁判、baseline→withdrawn→restored、21 個測試方法及原 1200 秒上限均保留；208 個執行來源的其餘 207 檔完全相同。

原完整 T 為 **20/21、0 skip**，唯一失敗與 CI 相同。最初 P 執行中遇到 VM 離線，當時不能確認；恢復後重建同一來源，按原命令取得 **P 21/21、0 skip、exit0、117.13 秒**。五個 native 撤回均為 **0→1→0**；pair-guide 由原 BOUNDARY_PAIR_GUIDE_ROUNDTRIP 裁判拒絕，builder／checker 原負控制同樣保留。core／bridge 來源與執行檔身分核對一致，freshness 通過。完整 before 雜湊快照是在 P 執行期間捕捉；原 launcher 另有啟動前 fresh 檢查，沒有將該完整快照冒稱為啟動前取得。兩位獨立核對覆核完整 raw log 與來源閉包。[恢復後完整報告](pair-guide543/P-recovered-summary.md)、[P stdout](pair-guide543/P-recovered.log)、[P 結果](pair-guide543/P-recovered-result.json)、[身分核對](pair-guide543/P-recovered-attestation.json)、[獨立覆核](h543-independent-patch-reviews.json)。

原作者 834961bb 採入相同 f2730293 測具 blob；最終 codex e54c27f0 與原作者 tree 完全相同。對最後 head 的 208 檔執行閉包核對，除了該已測補丁，與 T 的其餘來源不變；因此上述 P 覆蓋最後內容。[最後 head 閉包證明](pair-guide543/final-converged-head-closure.json)。歷史離線記錄留存於 [原摘要](pair-guide543/summary-before-recovery.md)，不再列為目前未完成項目。

### b8：A1 成本衝突由原作者預算方案消化，動態替代方案退役

中途 8f521106 的 native1 在 A1V4_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS 失敗：derived_host 的規劃上限變為 6000ms，具名斷言仍要求原 30000ms。本輪曾推 [97b3df62](https://github.com/ZhiQiYang/geometry-axiom/commit/97b3df62adcdd10708d0ecf70e657a10015795e2)，以原 strict verified 投影取代固定預期；當時 Python 18/19→19/19、正式 node 兩檔 30/31→31/31，原缺收據與 added=6001 負控制均拒絕。這些只作歷史方案實測保留。[歷史原件](a1543/summary-before-convergence.md)。

後來原作者在 [834961bb](https://github.com/ZhiQiYang/geometry-axiom/commit/834961bb92493d4a5379b8854234301a6b8c6808) 採入較小方案：derived_host 保留原 30000ms、source_timber 保留原 10000ms 規劃預算，因此原 A1 固定斷言即可通過。原 validator 要求 observed_s*1000 < upper < 1200000，沒有要求採最小捨入值。X7 的 99000ms 是該作者採入的規劃上限；舊 52e head 沒有該成本片段，不能稱為恢復舊 X7 值，也不能把作者自行選的 1.25 係數說成公理或官方公式。本輪沒有重選預算、改 raw source_sha/count/seconds 或建立正式收據。

本輪已在 [e54c27f0](https://github.com/ZhiQiYang/geometry-axiom/commit/e54c27f01cd992c81f159cb46d3518d941617145) 收斂至原作者完整 tree，runner 恢復 b9915f6f，保留原固定斷言；**97b3df62 的動態變更已從最終內容移除，不再建議採入**。這也避免兩張分支保留不同解法。[獨立退役審核](a1543/superseded-by-author.json)、[原分支採入差異](claude-originals-adopted.json)。原作者留言／commit 所列全套實跑與本輪親跑結果分開；本輪未重跑原作者最後 head 的所有測試。

### 後續外部採入，已核對並跳過

最後讀回時，#561、#566、#567 各自又前進一個採證據 commit，分別為 5927a240、7a5c9ca6、ffa1025d。相對本輪推送 head，它們只有 suite 宣告、native 成本與原件物件變更；本輪來源修正保持，沒有覆蓋他人工作。合計採入 13 筆（#561 四筆、#566 一筆、#567 八筆；部分 suite 跨 PR 重複），不當作 13 套獨立新測試。新 CI 當時 pending、零 jobs，不能將採入等同整張轉綠。[逐項 count／成本／原 run-job 與完整差異核對](external-heads-final.json)

13 筆清單：#561 的 r16_grid_form_runtime、test_r16_grid_form_contract、test_refusal_diagnostics、test_refusal_inventory；#566 的 test_r03_notch_checker；#567 的 r13_rc_data、r13_rc_geometry、r13_rc_store、r13_rc_ui、r13_reconstruction、r13_reconstruction_store、r13_reconstruction_ui、test_r03_notch_checker。這些已完成項目從重做清單排除；其餘首次缺件與本輪來源變動仍由包 35 對最後輸入重核。

#574 隨後也在本輪 cc9a8cbb 上新增純收據提交 [f9fe9419](https://github.com/ZhiQiYang/geometry-axiom/commit/f9fe94193c531e9bbf4be493c152475dcc8729ae)，採入與 #567 相同的八筆既有量測。相對 ours 精確 ahead1／behind0，24 個檔案皆在 suites.d、native-costs.d、registry-evidence/native；來源修正全部保留，本輪不重做。這八筆是另一 PR 的採入，不另算新測試；framing_openings_session 等前置及本片 beam-wrap oracle 仍待 census。其新 head CI 當時 pending、尚無 job。[完整差異與現況](external-head574.json)


### #542／#543 原分支已由他人採入，兩個修分支已收斂

#542 的 [47cc93b6](https://github.com/ZhiQiYang/geometry-axiom/commit/47cc93b67aa0ac31fe9128bbc057aa520f857bf2) 已採入共同歷史分類，以及 node:j5_r05_source_diagnostics=13、py:test_axiom_layering_draft=16 兩份 native census／成本。本輪跳過重做；只將 codex fork 更新到 [e4910cb4](https://github.com/ZhiQiYang/geometry-axiom/commit/e4910cb44e46360d8af23c91e9b9ae5a83b62e46)，兩邊 tree 同為 b74f82b47911a44091729b3a5b5d220af502da40。

#543 的 [834961bb](https://github.com/ZhiQiYang/geometry-axiom/commit/834961bb92493d4a5379b8854234301a6b8c6808) 已採入本輪 HTTP、共同歷史分類、閱讀器及 pair-guide 的相同 blobs，並由原作者處理上述預算。codex fork [e54c27f0](https://github.com/ZhiQiYang/geometry-axiom/commit/e54c27f01cd992c81f159cb46d3518d941617145) 與原分支 tree 同為 e50280489ee4f0bb35650fa97cfbe03dd747ed5b。兩次 fork 更新均以舊 codex head 為第一 parent、原作者新 head 為另一 parent，遠端 tree 與 ref 讀回一致；本輪沒有寫入 claude refs。[完整差異與原件](claude-originals-adopted.json)

兩個原 PR 的最新 CI 已重新讀回；#543 為 9 jobs queued，#542 為 1 failure／8 queued，首因是 78 stale ME（a）。沒有沿用舊 head 的四個 b 紅燈，也沒有因未執行的測試尚無失敗就宣告綠燈。兩個 codex fork 自身沒有新 PR，整合工作流不因其 push 自動啟動；原 PR 的同 tree CI 是目前待完成的遠端驗證。


### #560 收尾新增正式原件，已跳過完成項目

原 PR 在本輪 3269f1dd 上前進到 [520e5f50](https://github.com/ZhiQiYang/geometry-axiom/commit/520e5f50596bb027824216042517f225de5e8125)，ahead1／behind0。完整十二檔差異僅為十個 AE immutable bundle 檔、b183-walk-contract 的成本來源指標與一份 native 原件；產品、測具與來源 pin 逐位元保留。b183-walk-contract 來源與 AE inputKey257934bd 的缺件已由他人完成，從重做清單移除。[完整比較與原作者採入出處](external-head560-final.json)

最新 registry 與 native5 的第一失敗改為 **R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: node:b183_finish_form**。原作者提交另列 g2_cutting_reopen、b188_grid_pristine、b188_datum_attach、b183_source_return 等來源原件未齊，以及 P5341 量測因 COST_SOURCE 沒有 artifact；這些留包 35 按最後來源檢查，不另外動程式。最新 native5 的 ME materialize strict_exit=0，但這不代表完整 native／Canvas 已通過。


## 9. 各 PR 最後 CI 讀回

固定讀回時間：**2026-12-08 21:11:34（Asia/Taipei）**。全部 13 個 Geometry integration run 尚未完成；沒有整張 PR 被宣告轉綠。**#563 的 browser (documents) 已在遠端通過，原 log 為 47/47、0 failed**；[正式 job](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023142/job/147433733639)、[完整 log](documents/github-pr563-green.log)。

下表 job 計數只計 Geometry integration；其他工作流另列。queued／pending 不是測試失敗或成功，原因未確認。每個已完成失敗 job 的首因見 [43 列最新表](latest-failures.md)，全為 a 類或其上游衍生。#560 已換 head，因此不以 45→43 推算改善數量。

| PR | 此次讀回 head | Geometry integration | 已觀察 job 計數 | documents | 尚卡住的根因／狀態 |
|---|---|---|---|---|---|
| [#560](https://github.com/ZhiQiYang/geometry-axiom/pull/560) | [520e5f50](https://github.com/ZhiQiYang/geometry-axiom/commit/520e5f50596bb027824216042517f225de5e8125) | [queued · 48064152954](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48064152954) | 2 failure／1 success／14 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48064152954/job/147479775466) | a：新 head 已採 walk census／AE，首因改為 b183_finish_form 來源收據；Canvas 成本仍待；documents 排隊。 |
| [#562](https://github.com/ZhiQiYang/geometry-axiom/pull/562) | [66f97dbd](https://github.com/ZhiQiYang/geometry-axiom/commit/66f97dbde41b7ca37ea370da2f5f3d929597d1ff) | [queued · 48050049808](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050049808) | 9 failure／1 success／8 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050049808/job/147436298517) | a：h4_pf4b_bridge census、149 stale ME、P1285 Canvas；H4 兩個剩餘成本拒絕未放寬。 |
| [#563](https://github.com/ZhiQiYang/geometry-axiom/pull/563) | [5ae2b49e](https://github.com/ZhiQiYang/geometry-axiom/commit/5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb) | [queued · 48050023142](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023142) | 11 failure／3 success／4 queued | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023142/job/147433733639) | documents 已在本 head 遠端 47/47；a：h3_skeleton_ui census、78 stale ME、P5193；c：H3 前置。 |
| [#561](https://github.com/ZhiQiYang/geometry-axiom/pull/561) | [5927a240](https://github.com/ZhiQiYang/geometry-axiom/commit/5927a24033d3f9c81799f63ade35ce1db322eabe) | [queued · 48056134054](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056134054) | 9 queued | 尚未產生 job | 新 head 等待執行；既有 snap_labels／Canvas／AE 缺件仍待原門重判；c：H5 前置。 |
| [#566](https://github.com/ZhiQiYang/geometry-axiom/pull/566) | [7a5c9ca6](https://github.com/ZhiQiYang/geometry-axiom/commit/7a5c9ca66ef4ff0271998af9f3c9b31494594655) | [queued · 48056639782](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056639782) | 1 in_progress／8 queued | 尚未產生 job | 1 job 執行中、8 排隊；既有 H2 census／Canvas／ME 仍待原門重判。 |
| [#567](https://github.com/ZhiQiYang/geometry-axiom/pull/567) | [ffa1025d](https://github.com/ZhiQiYang/geometry-axiom/commit/ffa1025dbe03c250fece60b3be2c4fe88b3c631f) | [queued · 48057014672](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057014672) | 9 queued | 尚未產生 job | 新 head 9 jobs queued；a 待重判；c：直接前置 #566。 |
| [#570](https://github.com/ZhiQiYang/geometry-axiom/pull/570) | [fd68f19e](https://github.com/ZhiQiYang/geometry-axiom/commit/fd68f19e70d4c52b933e51020619b27e5344cb6d) | [queued · 48054365450](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054365450) | 1 failure／1 success／2 in_progress／14 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054365450/job/147478763233) | a：新 registry 已確認 h6_cold_open census；其他測試仍執行／排隊。 |
| [#574](https://github.com/ZhiQiYang/geometry-axiom/pull/574) | [f9fe9419](https://github.com/ZhiQiYang/geometry-axiom/commit/f9fe94193c531e9bbf4be493c152475dcc8729ae) | [queued · 48057950585](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057950585) | 3 failure／1 success／13 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057950585/job/147467112893) | a：三個 native 已報 149 stale ME；其他排隊；c：#566 → #567，待拍板規則未實作。 |
| [#575](https://github.com/ZhiQiYang/geometry-axiom/pull/575) | [dd8d8783](https://github.com/ZhiQiYang/geometry-axiom/commit/dd8d878301f3502fbc2a4c0ba5daf5db9a7603aa) | [queued · 48054370732](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054370732) | 7 failure／2 success／2 in_progress／7 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054370732/job/147463428127) | a：freshness 與六個 native 均報 78 stale ME；先前採入原件保留；c：#540。 |
| [#565](https://github.com/ZhiQiYang/geometry-axiom/pull/565) | [0eda6bb3](https://github.com/ZhiQiYang/geometry-axiom/commit/0eda6bb32e47a41e5c57580b39b2ad1ced3b12f9) | [queued · 48050263986](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263986) | 8 failure／3 success／1 cancelled／6 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263986/job/147431954622) | a：九份 native census，coverage 是上游 registry 失敗衍生；另 1 cancelled 的發起原因未確認。 |
| [#569](https://github.com/ZhiQiYang/geometry-axiom/pull/569) | [60bb5490](https://github.com/ZhiQiYang/geometry-axiom/commit/60bb54904e9183b75ee6ae6ba588baaa9cea9317) | [queued · 48054383909](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054383909) | 1 failure／1 success／2 in_progress／13 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054383909/job/147453638094) | a：共同測具修正後 native4 已報 78 stale ME；其餘整合測試仍待執行。 |
| [#543](https://github.com/ZhiQiYang/geometry-axiom/pull/543) | [834961bb](https://github.com/ZhiQiYang/geometry-axiom/commit/834961bb92493d4a5379b8854234301a6b8c6808) | [queued · 48061755099](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48061755099) | 9 queued | 尚未產生 job | HTTP／reader／pair-guide／歷史分類與預算已由他人採入，codex 同 tree；新 CI 9 jobs queued，未確認完整結果。 |
| [#542](https://github.com/ZhiQiYang/geometry-axiom/pull/542) | [47cc93b6](https://github.com/ZhiQiYang/geometry-axiom/commit/47cc93b67aa0ac31fe9128bbc057aa520f857bf2) | [queued · 48063225598](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48063225598) | 1 failure／8 queued | 尚未產生 job | a：新 freshness 已報 78 stale ME；兩份 census／共同分類已由他人採入；其餘排隊；c：產品 readFault 沿 #569。 |

## 其他已觸發工作流

| PR | 工作流／讀回狀態 |
|---|---|
| #560 | [R06 browser mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48064153424)：queued；[Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48064152800)：success |
| #562 | [Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050049772)：success |
| #563 | [R06 browser mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023418)：success；[Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023238)：success |
| #561 | [Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056134203)：success |
| #566 | [Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056639655)：success；[R06 browser mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056639706)：in_progress |
| #567 | [Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057014551)：success；[R06 browser mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057014600)：success |
| #570 | [Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054365390)：success；[R06 browser mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054365332)：success |
| #574 | 此 head 未觀察到其他 run |
| #575 | [Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054370733)：success；[R06 browser mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054370792)：success |
| #565 | [R06 browser mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050264026)：success；[Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263888)：success；[Mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263957)：queued |
| #569 | 此 head 未觀察到其他 run |
| #543 | [Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48061755297)：success |
| #542 | [Win32 build (mingw-w64)](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48063225632)：queued |

## 本輪推送與他人後續採入

| PR | 本輪最後直接推送 | 讀回原 PR head | 差異說明 |
|---|---|---|---|
| #560 | [3269f1dd](https://github.com/ZhiQiYang/geometry-axiom/commit/3269f1dd0822ddebb921d9026758fb14266df11d) | [520e5f50](https://github.com/ZhiQiYang/geometry-axiom/commit/520e5f50596bb027824216042517f225de5e8125) | 他人後續採入正式原件，本輪來源修正保留。 |
| #562 | [66f97dbd](https://github.com/ZhiQiYang/geometry-axiom/commit/66f97dbde41b7ca37ea370da2f5f3d929597d1ff) | [66f97dbd](https://github.com/ZhiQiYang/geometry-axiom/commit/66f97dbde41b7ca37ea370da2f5f3d929597d1ff) | 目前 head 即本輪推送。 |
| #563 | [5ae2b49e](https://github.com/ZhiQiYang/geometry-axiom/commit/5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb) | [5ae2b49e](https://github.com/ZhiQiYang/geometry-axiom/commit/5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb) | 目前 head 即本輪推送。 |
| #561 | [6d77f09f](https://github.com/ZhiQiYang/geometry-axiom/commit/6d77f09f549039543c871f0229ad1069db8f4d56) | [5927a240](https://github.com/ZhiQiYang/geometry-axiom/commit/5927a24033d3f9c81799f63ade35ce1db322eabe) | 他人後續採入正式原件，本輪來源修正保留。 |
| #566 | [76208916](https://github.com/ZhiQiYang/geometry-axiom/commit/76208916897a35ed38139f1871f07ff4c50e28bc) | [7a5c9ca6](https://github.com/ZhiQiYang/geometry-axiom/commit/7a5c9ca66ef4ff0271998af9f3c9b31494594655) | 他人後續採入正式原件，本輪來源修正保留。 |
| #567 | [985a2aae](https://github.com/ZhiQiYang/geometry-axiom/commit/985a2aaed67660d0f52b72f13f64e30582f093c9) | [ffa1025d](https://github.com/ZhiQiYang/geometry-axiom/commit/ffa1025dbe03c250fece60b3be2c4fe88b3c631f) | 他人後續採入正式原件，本輪來源修正保留。 |
| #570 | [fd68f19e](https://github.com/ZhiQiYang/geometry-axiom/commit/fd68f19e70d4c52b933e51020619b27e5344cb6d) | [fd68f19e](https://github.com/ZhiQiYang/geometry-axiom/commit/fd68f19e70d4c52b933e51020619b27e5344cb6d) | 目前 head 即本輪推送。 |
| #574 | [cc9a8cbb](https://github.com/ZhiQiYang/geometry-axiom/commit/cc9a8cbb31dfe03c9ab5276688cb56e1b165a6f0) | [f9fe9419](https://github.com/ZhiQiYang/geometry-axiom/commit/f9fe94193c531e9bbf4be493c152475dcc8729ae) | 他人後續採入正式原件，本輪來源修正保留。 |
| #575 | [dd8d8783](https://github.com/ZhiQiYang/geometry-axiom/commit/dd8d878301f3502fbc2a4c0ba5daf5db9a7603aa) | [dd8d8783](https://github.com/ZhiQiYang/geometry-axiom/commit/dd8d878301f3502fbc2a4c0ba5daf5db9a7603aa) | 目前 head 即本輪推送。 |
| #565 | 本輪未改 | [0eda6bb3](https://github.com/ZhiQiYang/geometry-axiom/commit/0eda6bb32e47a41e5c57580b39b2ad1ced3b12f9) | 已有等效修正／收據，a 類待補，跳過程式重做。 |
| #569 | [60bb5490](https://github.com/ZhiQiYang/geometry-axiom/commit/60bb54904e9183b75ee6ae6ba588baaa9cea9317) | [60bb5490](https://github.com/ZhiQiYang/geometry-axiom/commit/60bb54904e9183b75ee6ae6ba588baaa9cea9317) | 目前 head 即本輪推送。 |
| #543 | [e54c27f0](https://github.com/ZhiQiYang/geometry-axiom/commit/e54c27f01cd992c81f159cb46d3518d941617145)（新 codex 分支） | [834961bb](https://github.com/ZhiQiYang/geometry-axiom/commit/834961bb92493d4a5379b8854234301a6b8c6808) | 原 PR 已由他人採入；codex fork 與原 PR Git tree 完全相同。 |
| #542 | [e4910cb4](https://github.com/ZhiQiYang/geometry-axiom/commit/e4910cb44e46360d8af23c91e9b9ae5a83b62e46)（新 codex 分支） | [47cc93b6](https://github.com/ZhiQiYang/geometry-axiom/commit/47cc93b67aa0ac31fe9128bbc057aa520f857bf2) | 原 PR 已由他人採入；codex fork 與原 PR Git tree 完全相同。 |

#542 fork：`codex/claude/j5-apply-20261202-fix-20261209`；#543 fork：`codex/claude/h1-capacity128-20261202-fix-20261209`。兩個 fork 未新開 PR，現有整合工作流僅 PR／main push 觸發；原 PR 的同 tree CI 已讀回。#542 新 freshness 的 78 stale ME 屬 a；#543 九項仍排隊，沒有挪用舊 head 的四個 b 紅燈或把本機實測填成遠端綠燈。

#543 pair-guide 的完整本機 P 已補齊 21/21、五個原撤回 0→1→0；97b3df62 動態 A1 方案已退役，最後 tree 保留原固定斷言。#560 新 520e5f50 只新增十二個正式證據檔，原 walk census／AE 缺件已由他人完成；新 native 首因前進到 b183_finish_form，不能沿用舊 head 首因。[完整變更](external-head560-final.json)

初查 146 列與 20:34:12、20:48:33 中途快照均保留。排隊項目仍可能揭露後續失敗，不以目前 a 首因宣告其下游測試已通過。

## 10. 尚未完成與未確認的界線

- 13 張原 PR 的最新 Geometry integration 均未結束；#563 documents 已在 GitHub 47/47，其餘受影響 documents 的新遠端結果尚未全部取得。
- a 類正式原件依分工交包 35；最後來源閉包仍須由原門驗收。最新 43 個失敗 job 均為 a 或其衍生，不能推定門後全部測試通過。
- c 類前置維持表列狀態。本輪沒有合併、關閉或新開 PR，沒有寫入 main／claude refs，沒有修改公理層.md，也沒有實作待拍板規則。#542 產品修正沿 #569 收斂。
- #575 歷史 browser 取消及 #565 本次一個 cancelled 的原因未確認；歷史 H3／model timeout 本輪未重現，未提高預算。
- #543 pair-guide 的本機 P 已完成 21/21、五個原撤回 0→1→0；原作者最後 head 的完整 CI 尚待執行。作者聲明的其他全套實跑，不冒稱本輪親跑。

## 11. 原件索引

[初查 146 列](first-failures.md)、[最新 43 列](latest-failures.md)、[完整 CI JSON](ci-readback.json)、[推送父鏈](push-trace.json)、[包 35 清單](package35-checklist.md)、[檔案與 blob manifest](manifest.json)。中途 20:34:12 與 20:48:33 快照保存在 snapshots/，不覆蓋最終結論。
