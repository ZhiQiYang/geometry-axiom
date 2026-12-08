# 13 張 PR 與兩個修正分支的最後 CI 讀回

讀回時間：**2026-12-08 20:34:12（Asia/Taipei）**。下表 head 由 PR API 重新取得，再只查該 head 的 pull_request workflow runs 與最新 attempt jobs。排隊或尚無 jobs 不是通過；其他人採入收據的後續 head 另列，沒有以本輪較舊 head 的結果代替。

| PR | 最後實際 head | 本輪推送／修正 fork | Geometry integration | 已建立 jobs 的實際狀態 | documents | 尚卡群組／界線 |
|---|---|---|---|---|---|---|
| [#560](https://github.com/ZhiQiYang/geometry-axiom/pull/560) | [3269f1dd](https://github.com/ZhiQiYang/geometry-axiom/commit/3269f1dd0822ddebb921d9026758fb14266df11d) | [3269f1dd](https://github.com/ZhiQiYang/geometry-axiom/commit/3269f1dd0822ddebb921d9026758fb14266df11d) | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049981713) | 1 success／9 failure／1 in_progress／7 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049981713/job/147443569885) | a：b183 native 來源失效、Canvas 成本來源、AE 原件；documents 遠端仍排隊。 |
| [#562](https://github.com/ZhiQiYang/geometry-axiom/pull/562) | [66f97dbd](https://github.com/ZhiQiYang/geometry-axiom/commit/66f97dbde41b7ca37ea370da2f5f3d929597d1ff) | [66f97dbd](https://github.com/ZhiQiYang/geometry-axiom/commit/66f97dbde41b7ca37ea370da2f5f3d929597d1ff) | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050049808) | 1 success／6 failure／10 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050049808/job/147436298517) | a：h4_pf4b_bridge census、149 stale ME；H4 單檔尚有兩項 Canvas 成本拒絕。 |
| [#563](https://github.com/ZhiQiYang/geometry-axiom/pull/563) | [5ae2b49e](https://github.com/ZhiQiYang/geometry-axiom/commit/5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb) | [5ae2b49e](https://github.com/ZhiQiYang/geometry-axiom/commit/5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb) | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023142) | 1 success／7 failure／1 in_progress／8 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023142/job/147433733639) | a：h3_skeleton_ui census、78 stale ME；c：H3 前置。 |
| [#561](https://github.com/ZhiQiYang/geometry-axiom/pull/561) | [5927a240](https://github.com/ZhiQiYang/geometry-axiom/commit/5927a24033d3f9c81799f63ade35ce1db322eabe) | [6d77f09f](https://github.com/ZhiQiYang/geometry-axiom/commit/6d77f09f549039543c871f0229ad1069db8f4d56) | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056134054) | 9 queued | 尚無 job | 新 head 等待執行；既有 snap_labels／Canvas／AE 缺件仍待原門重判；c：H5 前置。 |
| [#566](https://github.com/ZhiQiYang/geometry-axiom/pull/566) | [7a5c9ca6](https://github.com/ZhiQiYang/geometry-axiom/commit/7a5c9ca66ef4ff0271998af9f3c9b31494594655) | [76208916](https://github.com/ZhiQiYang/geometry-axiom/commit/76208916897a35ed38139f1871f07ff4c50e28bc) | [pending](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056639782) | 尚無 jobs | 尚無 job | 新 head 尚無 jobs；既有 H2 census／Canvas／ME 仍待原門重判。 |
| [#567](https://github.com/ZhiQiYang/geometry-axiom/pull/567) | [ffa1025d](https://github.com/ZhiQiYang/geometry-axiom/commit/ffa1025dbe03c250fece60b3be2c4fe88b3c631f) | [985a2aae](https://github.com/ZhiQiYang/geometry-axiom/commit/985a2aaed67660d0f52b72f13f64e30582f093c9) | [pending](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057014672) | 尚無 jobs | 尚無 job | 新 head 尚無 jobs；a 待重判；c：直接前置 #566。 |
| [#570](https://github.com/ZhiQiYang/geometry-axiom/pull/570) | [fd68f19e](https://github.com/ZhiQiYang/geometry-axiom/commit/fd68f19e70d4c52b933e51020619b27e5344cb6d) | [fd68f19e](https://github.com/ZhiQiYang/geometry-axiom/commit/fd68f19e70d4c52b933e51020619b27e5344cb6d) | [pending](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054365450) | 尚無 jobs | 尚無 job | 新 head 尚無 jobs；既有 h6_cold_open／Canvas／ME 待重判。 |
| [#574](https://github.com/ZhiQiYang/geometry-axiom/pull/574) | [f9fe9419](https://github.com/ZhiQiYang/geometry-axiom/commit/f9fe94193c531e9bbf4be493c152475dcc8729ae) | [cc9a8cbb](https://github.com/ZhiQiYang/geometry-axiom/commit/cc9a8cbb31dfe03c9ab5276688cb56e1b165a6f0) | [pending](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057950585) | 尚無 jobs | 尚無 job | 新 head 尚無 jobs；a 待重判；c：#566 → #567；待拍板規則未實作。 |
| [#575](https://github.com/ZhiQiYang/geometry-axiom/pull/575) | [dd8d8783](https://github.com/ZhiQiYang/geometry-axiom/commit/dd8d878301f3502fbc2a4c0ba5daf5db9a7603aa) | [dd8d8783](https://github.com/ZhiQiYang/geometry-axiom/commit/dd8d878301f3502fbc2a4c0ba5daf5db9a7603aa) | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054370732) | 4 failure／5 queued | 尚無 job | a：新來源再報 78 stale ME；先前採入原件保留；c：#540。 |
| [#565](https://github.com/ZhiQiYang/geometry-axiom/pull/565) | [0eda6bb3](https://github.com/ZhiQiYang/geometry-axiom/commit/0eda6bb32e47a41e5c57580b39b2ad1ced3b12f9) | 本輪未改，a 類交包 35 | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263986) | 2 success／8 failure／1 cancelled／1 in_progress／6 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263986/job/147431954622) | a：九份 native census，coverage 是上游 registry 失敗衍生；另 1 cancelled 的發起原因未確認。 |
| [#569](https://github.com/ZhiQiYang/geometry-axiom/pull/569) | [60bb5490](https://github.com/ZhiQiYang/geometry-axiom/commit/60bb54904e9183b75ee6ae6ba588baaa9cea9317) | [60bb5490](https://github.com/ZhiQiYang/geometry-axiom/commit/60bb54904e9183b75ee6ae6ba588baaa9cea9317) | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054383909) | 1 success／16 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054383909/job/147453638094) | 共同歷史分類已推；本 head 除 path scope 外尚待執行，未確認整合結果。 |
| [#543](https://github.com/ZhiQiYang/geometry-axiom/pull/543) | [8f521106](https://github.com/ZhiQiYang/geometry-axiom/commit/8f521106d7782731e9beff7fb9c03ffe2e7f0c62) | [95f09c62](https://github.com/ZhiQiYang/geometry-axiom/commit/95f09c62ed9174a4986d6998830ff0b436069dff)（另推 fork） | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539) | 7 success／4 failure／7 queued | [queued](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723539/job/147421286209) | 原 claude head 的 4 紅皆 b；修正已在新 fork。pair-guide 完整 P 未確認，驗證受 d 環境離線阻塞。 |
| [#542](https://github.com/ZhiQiYang/geometry-axiom/pull/542) | [b234a5b9](https://github.com/ZhiQiYang/geometry-axiom/commit/b234a5b9565cf8d6e4f92b637165274fe57e8ede) | [7bd75e5f](https://github.com/ZhiQiYang/geometry-axiom/commit/7bd75e5f5f2591097d37bfc2bbd269c652cd8e69)（另推 fork） | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46762232202) | 11 success／8 failure | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46762232202/job/143053806408) | a：j5_r05_source_diagnostics census；共同歷史修正已另推；c：產品修正由 #569 承接。 |

## 其他 workflow

| PR | 同 head workflow | 狀態 |
|---|---|---|
| #560 | [R06](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049981647) | success |
| #560 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049981830) | success |
| #562 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050049772) | success |
| #563 | [R06](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023418) | success |
| #563 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050023238) | success |
| #561 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056134203) | success |
| #566 | [R06](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056639706) | queued |
| #566 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48056639655) | queued |
| #567 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057014551) | queued |
| #567 | [R06](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48057014600) | in_progress |
| #570 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054365390) | success |
| #570 | [R06](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054365332) | in_progress |
| #574 | 此 head 未查到其他 pull_request run | 未觸發／未確認，未算通過 |
| #575 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054370733) | success |
| #575 | [R06](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48054370792) | in_progress |
| #565 | [R06](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050264026) | success |
| #565 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263888) | success |
| #565 | [Mutation evidence](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48050263957) | queued |
| #569 | 此 head 未查到其他 pull_request run | 未觸發／未確認，未算通過 |
| #543 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48049723516) | success |
| #542 | [Win32](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46762232283) | success |

## claude 原 PR 與新修正分支

- #542 原 PR head [b234a5b9](https://github.com/ZhiQiYang/geometry-axiom/commit/b234a5b9565cf8d6e4f92b637165274fe57e8ede)；新分支 [codex/claude/j5-apply-20261202-fix-20261209](https://github.com/ZhiQiYang/geometry-axiom/tree/codex/claude/j5-apply-20261202-fix-20261209)，head [7bd75e5f](https://github.com/ZhiQiYang/geometry-axiom/commit/7bd75e5f5f2591097d37bfc2bbd269c652cd8e69)。同 head 查 pull_request runs=0、push runs=0。
- #543 原 PR head [8f521106](https://github.com/ZhiQiYang/geometry-axiom/commit/8f521106d7782731e9beff7fb9c03ffe2e7f0c62)；新分支 [codex/claude/h1-capacity128-20261202-fix-20261209](https://github.com/ZhiQiYang/geometry-axiom/tree/codex/claude/h1-capacity128-20261202-fix-20261209)，head [95f09c62](https://github.com/ZhiQiYang/geometry-axiom/commit/95f09c62ed9174a4986d6998830ff0b436069dff)。同 head 查 pull_request runs=0、push runs=0。

原 Geometry integration 只由 pull_request 或 main push 觸發；本輪未為了觸發 CI 另外開 PR 或改 workflow，也未寫入原 claude 分支。新 fork 的局部實測結果在對應報告，不等同原 PR 已消化補丁或遠端 CI 已綠。

## 已失敗 jobs 的原 log

目前已結束且 failure 的 **46 個 jobs** 全部再按第一原因核對，沒有未取首因的 failure。[最新第一失敗行表](latest-failures.md)、[完整結構化結果](ci-readback.json)。其中 42 個屬 a 或其下游衍生，4 個屬原 #543 head 的 b；本批新增修正另在 fork。原初查 146 行與這 46 行處於不同 head／排程進度，不能用差額宣稱轉綠。
