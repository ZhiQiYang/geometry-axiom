# CI 共同根因：上層七張查證

這是本批開始時的 head／CI 快照，另附 #569 與截至 2026-12-08 19:42:59（台北）的 #575／#565／#543 後續採入讀回。初始表與首紅原件保留歷史 head，最新待辦以後續採入表為準。root 另負責共同修正與推送後 CI，本文件不冒充推送後的綠燈。層級維持 L2，不是合併結論。沒有修改公理層、golden、正式 census、成本或原始證據。

## 後續採入：已有人完成，跳過重做（台北 19:42:59）

| PR | 現在 head／直接 parent | 已採入、從 a 待辦移除 | 仍待處理／當前自然 CI |
|---|---|---|---|
| #575 | [9f9c231](https://github.com/ZhiQiYang/geometry-axiom/commit/9f9c23148bf4c55ebbe4d86fff70871b3f9fc505) ← 59f9094 | run48037241535 的 ME／AE；78 stale 補原件、74 fresh 保留 | 這次初始已知 a 均已採入。後續只讀又見88f6e9ee559e5f2de2fd2b96dfb5c3e8972e1847直接承接9f9c231，保留採入；本表以下仍是採入當下的CI快照：[GI48051395762](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48051395762) 9 jobs queued，仍待自然 CI 驗收。舊 run 的8個browser取消不冒充新head結果。 |
| #565 | [0eda6bb](https://github.com/ZhiQiYang/geometry-axiom/commit/0eda6bb32e47a41e5c57580b39b2ad1ced3b12f9) ← a44b6e5 | run47901041085 的 ME／AE；165 IDs 採新原件、3保留 | 九份 native census 仍未改。[GI48050263986](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263986) registry 已紅於 o467_touch_controller；其餘8jobs queued。 |
| #543 | [8f52110](https://github.com/ZhiQiYang/geometry-axiom/commit/8f521106d7782731e9beff7fb9c03ffe2e7f0c62) ← 52e9b76 | 三套 census／成本：X7=20、source_timber_schedule=16、derived_host_presentation=31 | [GI48049723539](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539) registry成功，scope及native5成功；native4揭露下述b，其餘12queued／1running，freshness仍queued。 |

三個新 commit 的直接 parent 都是本批初始 head，已逐一讀新 commit 及最新留言。#575／#565 沒有 PR 留言；#543 共18則，最後仍是12月5日的舊 head 稽核，三張都沒有新採入 commit 之後的留言。這次採入由 Git 內容查證，不拿舊留言代替新狀態。

完整 Git tree 差異已核對：#575 新增168檔（78 candidates＋78 objects＋1 ledger＋1 origin＋10架構bundle），#565 新增358檔（165 candidates＋165 objects＋16 refs＋1 ledger＋1 origin＋10架構bundle），全部位於 .github/evidence，沒有刪改既有原件或產品／測試／workflow。#543 完整9檔是3份suite宣告、3份成本、3份原件；只更新正式計數與規劃成本，未改測試斷言或timeout。細節與每檔Git SHA見 `new-adoptions.json`。

#543 的新 registry [147419991654](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539/job/147419991654) 原log已核，L358–372 的 native cost source verification 為 verified，包含7份online原件。不能再列三套census待量測。

### #543 在 a 解除後新露出的 b

[native4 job147419991683](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539/job/147419991683) 已實際執行61套。L436第一失敗明細：

```text
2026-12-08T11:42:51.7929674Z     - test_workspace_view_server.WorkspaceViewServer.test_two_routes_use_bounded_server_files_and_only_the_matching_command [failure] AssertionError: 0 != 1 : KILLER[view_http_route]
```

該suite為2測、1過1失敗。這不是缺收據，也不是前面的documents作者pin問題；source/head已綁8f52110。後續已在固定來源實跑：原2項1過1失敗；T加精確命令序列仍1過1失敗；P補H1原有格式的能力宣告後2/2，完整WorkspaceViewTransport 3/3。原因是read先發view-capabilities，而舊HTTP mock直接split兩詞；只更新mock，保留原KILLER、1MiB上限、payload/path/cleanup assertions。T blob ddf2f2bfd0b4f425a634884600031ae313a1e7f7、P blob 636144d13483a0a34555b6b4a42e21cc05b0e214。13張scope核對只有#543相符；root統一寫入codex/claude/h1-capacity128-20261202-fix-20261209，不動原claude。詳見h543-http-summary.md及原始紅綠logs；本機通過不冒充原PR已綠。

## 初始現況與第一原因（不是最新待辦）

| PR | 初始已查證 head | Geometry run | 成功／失敗／取消 | registry／native 首因 | Canvas／documents | freshness |
|---|---|---|---|---|---|---|
| #570 | `238f51dbcdb25f1103595864191ebbda32f2de40` | [48022818876](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48022818876) | 6／13／0 | registry缺 `node:h6_cold_open` census；六native先遇149 stale ME | Canvas 1/2、2/2、complete缺P5356成本；documents誤讀同一Canvas成本 | 149 stale／3 retired，include閉包已變 |
| #574 | `df366a33bb5deabacb43fd009414747211bb0495` | [48032295137](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48032295137) | 6／13／0 | registry缺 `node:framing_openings_session` census；六native先遇149 stale ME | Canvas三job是 `R386_CANVAS_COST_SOURCE`；documents誤讀同一成本 | 149 stale／3 retired |
| #575 | `59f9094691e972309b50dc7abe7e56192ae06908` | [48037021867](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867) | 2／9／8 | registry綠；六native為78 stale ME（66 killed、1 crashed、4 equivalent、3 retired） | 八browser被取消；canvas complete因 `BROWSER_RESULT: cancelled` 拒絕 | 78 stale；其後同head完整ME已成功，尚未採入 |
| #565 | `a44b6e5edad6032d9e90d5723a61cbc9fac950d5` | [47901041160](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47901041160) | 10／9／0 | registry缺 `node:o467_touch_controller` census；六native是 `full current mutation ID coverage differs` | 八browser與canvas complete均綠，documents沒有共因紅 | mutation全表範圍不同；同head完整ME已成功，尚未採入 |
| #569 | `c43ac7be2260495afd32bee3ed5f45d1bcacb31c` | [48021704358](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48021704358) | 10／9／0 | registry及六native缺 `node:j5_r05_source_diagnostics` census | 八browser與canvas complete均綠 | mutation原門已綠（143 killed、1 crashed、5 equivalent、3 retired），架構沒有相符bundle；input key `9f60f385e45f720d565745d6f3d39387d1fe28ed362ea9f42db95df8ebd56dfc` |
| #543 | `52e9b7613ded9375f2126e84105f52b23955128e` | [47070665059](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47070665059) | 11／8／0 | registry及六native缺 `node:derived_host_presentation` census | 八browser與canvas complete均綠 | 綠 |
| #542 | `b234a5b9565cf8d6e4f92b637165274fe57e8ede` | [46762232202](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46762232202) | 11／8／0 | registry及六native缺 `node:j5_r05_source_diagnostics` census | 八browser與canvas complete均綠 | 綠 |

首紅逐 job 表另見 `upper-first-failures.json`，69 列、69 個失敗 job 的完整 log 均已親讀。#575 native complete coverage 的 raw log 後續成功取回，[job 147380768707](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867/job/147380768707) L492 確認為 `2026-12-08T10:23:08.9100152Z ValueError: 缺少原始分片收據`，traceback 從 L486 開始。L480 顯示下載 `native-shard-*` 得到 0 份 artifact；六個 native shard 先被 78 stale ME 擋住，故 complete coverage 沒有原始分片收據可驗。前面的 registry、coverage 撤回／還原自測與 archive A01–A06 均成功，這不是新產品 b。正式 artifact [16156354965](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867/artifacts/16156354965)也已下載核對，不能拿自測結果替代六份原始 native 分片收據。完整該 job log 另見 `upper-pr575-native-complete.log`。

## 後續已有人完成：#569 正式收據採入

2026-12-08 19:20（台北）重讀，#569 head 已由 `c43ac7be2260495afd32bee3ed5f45d1bcacb31c` 前進為 [`25b5e5c804025f9c62a2e6db394d105d7e1bf111`](https://github.com/ZhiQiYang/geometry-axiom/commit/25b5e5c804025f9c62a2e6db394d105d7e1bf111)，新 commit 的直接 parent 就是舊 head。此 commit 已採入 `node:j5_r05_source_diagnostics` census 與目前 input key 的架構原件，本批直接跳過重做這兩項。

- native 原件：[run 48022622012](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48022622012)，job 147327240287、artifact 16150498935。
- architecture 原件：[run 48021983329](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48021983329)，job 147325073236、artifact 16149254674。
- 新 head 自然 CI：[Geometry integration 48048154070](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48048154070)，此刻 `queued`，無 conclusion。不能繼續把舊 head 的九個失敗當成最新，也不能提早報全綠。

GitHub 單一 commit 的完整 changed-files 清單只有 13 個檔案：十份 architecture bundle 成員、native cost、native registry evidence、suite census 數字。前述直接 parent 關係及完整差異證明，本輪實跑的 23 份來源／fixture／測具內容均未變。16/16 是在舊 head c43ac7b 的相同來源內容跑的，仍須以 25b5e5c 自然 CI 作整體驗收。本節不是替此採入 commit 宣告正式守門通過。

#542 初次API快照的head欄過時，已重取更正為b234a5；上述registry job [143053554229](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46762232202/job/143053554229) 原log L263確實列 `PR_HEAD: b234a5b9565cf8d6e4f92b637165274fe57e8ede`，因此這個12月1日run確實對目前head，不是拿別的head來報。

## a：只移交包35的正式收據清單

- **#570**：native registry首缺h6_cold_open。PR同head交付列25個新suite，其中23 pending-ci-census、2 exit-code-only；本輪未把舊交付數字當成全部suite重新量測。Canvas缺P5356正式成本。ME 149 stale，且ME失敗遮住後面的AE，AE當前結果未查證。
- **#574**：承接#566→#567，registry首缺framing_openings_session；本片新增 `py:test_r03_beam_wrap_geometry_oracle` 仍pending。Canvas成本來源過期；ME 149 stale。AE因前門中止未查證。
- **#575**：三份新suite census初始即已採入，不能再列缺三份census。後續9f9c231又已採入正式ME／AE；這次初始已知a待辦都已完成，跳過重做，等新自然CI。
- **#565**：九份待census仍為：`node:o467_touch_controller`、`py:test_axiom_traceability`、`py:test_geometry_properties`、`py:test_j3_native_registry_git`、`py:test_mutation_fragments`、`py:test_r03_mutation_coverage`、`py:test_x3_r43_kernel`、`py:test_z5_probe_contracts`、`py:test_z6_suspended_ceiling`。ME／AE已由0eda6bb正式採入，從a待辦移除；新head registry仍在同一o467 census紅。
- **#569**：初始缺 `node:j5_r05_source_diagnostics` 正式 census 與目前輸入的 AE；後續已由 25b5e5c 採入，改列「已完成、跳過重做，等新 head 自然 CI 驗收」。ME 初始原門成功。
- **#543**：三套原待census已由8f52110全部採入，且新自然CI registry通過，從a待辦移除。先前X7→derived-host的量測依賴已完成；不改預算。新露出的workspace_view_server失敗改列b，見上方。
- **#542**：目前head缺 `node:j5_r05_source_diagnostics` census；但來源修正已有#569承接，應按收斂順序處理，不同時複製兩份產品補丁。

## 已完成並已由他人採入的原件

### #575

[Mutation evidence 48037241535](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535) 已在head `59f9094691e972309b50dc7abe7e56192ae06908` 完成，attempt 1、event workflow_dispatch、全部10個job success，完成時間2026-12-08 10:54:07 UTC（台北18:54:07）。包含原Architecture三命令、plan、七個mutation shard、完整證據驗證。

- [mutation-complete-evidence 16160032256](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535/artifacts/16160032256)
- [architecture-repo-evidence 16157795377](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535/artifacts/16157795377)

後續已由9f9c23148bf4c55ebbe4d86fff70871b3f9fc505採入上述原件。本批跳過重做；新自然CI仍待完成。

### #565

[Mutation evidence 47901041085](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47901041085) 已在head `a44b6e5edad6032d9e90d5723a61cbc9fac950d5` success，event pull_request，2026-12-07 20:29:57 UTC完成。

- [mutation-complete-evidence 16101056865](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47901041085/artifacts/16101056865)
- [architecture-repo-evidence 16095998774](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47901041085/artifacts/16095998774)

上述ME／AE已由0eda6bb32e47a41e5c57580b39b2ad1ced3b12f9採入；本PR仍待九份census，完整ME成功不等於native套件已實際執行。

## b：守門後的實測與已做項

共同documents根因由另一工作分片修復：documents測具入口錯用Canvas分片配置，尚未做文件測試就要求Canvas成本。這解釋#570／#574紅，而本組#565／#569／#543／#542 documents綠；不是八份文件產品各自壞掉。

這次直接執行 **#569完整原有 `tests/test_j5_r05_source_diagnostics.cjs`：16 passed、0 failed、0 cancelled、0 skipped，exit 0**。Node v24.22.3。從固定c43ac7b透過repo逐檔匯出23份相依來源與fixture，以 `sha1("blob " + byteLength + "\0" + bytes)` 逐檔核對Git blob SHA全部相符。這只是避開最前面的receipt門直接做診斷，沒有改正式守門、沒有編造成本或census，也不冒充真Chromium或整個native全綠。原始輸出見 `upper-pr569-node-j5.log`；23檔原件身分見 `upper-pr569-source-attestation.json`。

已親讀#569產品來源：
- identity-ledger.js的readFault讓previewAllowed拒絕錯型別／不完整讀取。
- validateConfirm再次拒絕原審或現行readFault，不因unknown同值放行。
- model-update-app.js對讀取不可信提示重新開啟並檢查來源。

這已涵蓋#542最新留言的未推預覽門補丁，且多守確認路徑與恢復提示。本批跳過重做#542同一缺陷，沿#569已有修正與16項實測收斂。#542原head本身未因此變綠，也未關閉。

其他被a遮住的完整native六片仍未查證：執行環境多次離線、/tmp滿與工作樹重建中斷，沒有拿既有留言或a類首錯推論底下全部綠。後續#543的新自然CI已露出workspace_view_server具名b，已完成原2項T→P及完整3項transport測試；不能以這5項局部通過推論完整native六片全綠。

## c：依賴與基底

- #574直接疊#567（754d880），#567疊#566。framing_openings_session／Canvas成本／149 stale的前置由其上游帶入；先修／採入最底層再讓上層接收，另保留本片自己的oracle census。
- #565以#539 `99f59a8609cafef832c01109fcc24ff5f7d3f25a` 為base；#539先按其守門落地再改本PR base，不合回#539分支。
- #575依#540 `b3b21eb8216b717e6723cc310628b4047021bafe`；#540未進main前不能合併。本批不改公理，也不偷實作尚待拍板的題。
- #542與#569是同一S1的原分支與精簡修正版；本次查到比較結果diverged，不能把#569當成#542已快轉。產品修正已做與原PR仍紅必須分開回報。

## d：取消／環境

#575 Integration八browser的結論是cancelled：六個尚未有任何step即同時取消，兩個Canvas在執行中被取消。job [147379151790](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021867/job/147379151790) 原log L734為 `The operation was canceled.`；停止前83 assertions、0 failed、completed=false。取消後服務被終止所產生的連線失敗不能據此斷言產品bug。取消是誰／哪個控制動作發起，未確認。Canvas complete在L645讀到 `BROWSER_RESULT: cancelled` 後按原規則失敗。需要保留的狀態是a＋d，不是測試綠燈。

#543既有I/O抖動調查已讀，沒有在本輪重跑、沒有改預算。這次本機離線／磁碟不足僅列診斷環境限制，不改寫為GitHub產品失敗。
