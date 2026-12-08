# 各 PR 修後 CI 讀回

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
