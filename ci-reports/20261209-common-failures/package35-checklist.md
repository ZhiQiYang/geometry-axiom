# 包 35：正式收據交接清單

依 2026-12-08 21:11:34（Asia/Taipei）快照交接。此清單只描述正式原件需求；本批沒有製造、量測或自行採入新的正式 census、Canvas 成本、ME 或 AE。已由他人採入的原件保留並從重做清單移除。新來源是否仍匹配，交原驗證器按最後 head 判斷。

## Native／Canvas／ME／AE

以下以初查首因列出具名缺件；它不是宣稱已窮舉門後全部 pending registry。包 35 應對最終 head 枚舉並用原官方量測／importer 採入。

| PR | Native census／成本首缺 | Canvas 正式成本 | ME／AE |
|---|---|---|---|
| #560 | walk 已採；新首缺 node:b183_finish_form | COST_SOURCE | AE 已由 520e5f50 採入，跳過重做；native5 的 ME strict_exit=0。 |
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
| #542 | 47cc93b6 已由他人採入 node:j5_r05_source_diagnostics=13、py:test_axiom_layering_draft=16，從待補清單移除 | 初查全部 browser 綠 | 共同歷史分類已由他人採入；新來源 ME／AE 仍按最後 head 重核。產品 readFault 補丁由 #569 承接。 |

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


## 追加採入，請勿重做

- #560 520e5f50：b183-walk-contract native 原件與完整 AE bundle。其餘來源收據仍按最後 head 檢查，[十二檔完整差異](external-head560-final.json)。

- #561 5927a240：r16_grid_form_runtime、test_r16_grid_form_contract、test_refusal_diagnostics、test_refusal_inventory。
- #566 7a5c9ca6：test_r03_notch_checker。
- #567 ffa1025d、#574 f9fe9419：各已採入 r13_rc_data、r13_rc_geometry、r13_rc_store、r13_rc_ui、r13_reconstruction、r13_reconstruction_store、r13_reconstruction_ui、test_r03_notch_checker。跨 PR 同 suite 不重算為不同測試。
- #542 47cc93b6：node:j5_r05_source_diagnostics=13、py:test_axiom_layering_draft=16。共同歷史測具亦已採入；原件是否綁住新測具閉包仍按原門驗。
- #543 834961bb：三個 suite 的正式 census 已存在；原作者保留 derived_host=30000ms／source_timber=10000ms 規劃上限，並採 X7=99000ms。這不是要求本批重選預算；97b3df62 動態 A1 替代方案已移出最終 tree。

採入原件：[外部 561／566／567](external-heads-final.json)、[#574](external-head574.json)、[#542／#543](claude-originals-adopted.json)。

## 最新仍確認阻擋的正式門

- #560：520e5f50 已由他人採入 b183-walk-contract 正式原件與 AE bundle，跳過重做；新 registry／native5 首因為 b183_finish_form 來源失效。Canvas COST_SOURCE 仍待原件。
- #562：h4_pf4b_bridge census、149 stale ME；本機 H4 單檔餘兩項仍為 Canvas 成本。
- #563：h3_skeleton_ui census、78 stale ME、P5193 Canvas 成本；coverage 為上游衍生。
- #575、#569 與 #542：新歷史測具閉包後已重新出現 78 stale ME，不能將較早來源的採入等同現在通過。
- #565：九份 native census，coverage 為上游衍生；兩片 Canvas 已綠，避免重做。
- #561／#566／#567／#543：最後 head 尚在排隊或 pending，原門尚未判完整來源；不得將舊 head 首因照抄為已確認最新失敗。

完整逐 job 首因見 [最新表](latest-failures.md)，所有最後 head／run／job 狀態見 [CI 讀回](ci-readback.md)。局部原測試結果不能當成正式收據，也不能以放寬判定、改 timeout 或跳過裁判代替原件。

21:11:34 追加確認：#570 registry 為 h6_cold_open census；#574 三個 native 為 149 stale ME；#542 freshness 為 78 stale ME。#563 documents 已遠端 47/47，不重做已通過的文件程式修正。
