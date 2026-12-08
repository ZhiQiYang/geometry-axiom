# 包 35：本批正式收據待處理清單

本檔只列缺件與來源更新需求，不包含代造、手填或替代正式原件。最後分支／CI讀回為 2026-12-08 20:34:12（Asia/Taipei）；完整現況見 [ci-readback.md](ci-readback.md)。


以下以初查首因列出具名缺件；它不是宣稱已窮舉門後全部 pending registry。包 35 應對最終 head 枚舉並用原官方量測／importer 採入。

| PR | Native census／成本首缺 | Canvas 正式成本 | ME／AE |
|---|---|---|---|
| #560 | node:b183-walk-contract 來源失效 | COST_SOURCE | 初查 ME strict_exit=0；AE 無匹配完整 input bundle。 |
| #562 | node:h4_pf4b_bridge | P1285 | ME 149 stale；原 freshness 未走到 AE。 |
| #563 | node:h3_skeleton_ui | P5193 | ME 78 stale；原 freshness 未走到 AE。 |
| #561 | node:d06_snap_labels | P1163 | 修前 freshness 已綠；本輪 driver／作者 manifest 改變後需重核 AE。 |
| #566 | node:framing_openings_session | P2053 | ME 149 stale；原 freshness 未走到 AE。 |
| #567 | 同 #566 前置 | COST_SOURCE | ME 149 stale。 |
| #570 | node:h6_cold_open | P5356 | ME 149 stale；後續其他人另有提交，量測須依最終 head。 |
| #574 | framing_openings_session 前置；另有本片 py:test_r03_beam_wrap_geometry_oracle pending | COST_SOURCE | ME 149 stale。 |
| #575 | 本片三份 census 已採入 | 初查 browser cancelled，最新 run 另讀 | 9f9c231 已由他人採入原來源 ME／AE，88f6e9ee 另補文件，跳過重做；本輪測具來源變動後，dd8d878 新 CI 再報 78 stale ME，須按最後裁判閉包重核。 |
| #565 | o467_touch_controller 等九份，見下表 | 初查雙片及文件綠 | 0eda6bb 已由他人採入同來源 ME／AE；九份 census 仍未補，新 registry 再次確認 o467_touch_controller。 |
| #569 | 初查 j5_r05_source_diagnostics；後由 25b5e5c 採入，跳過重做 | 初查全部 browser 綠 | 初查缺 AE，已由同一後續 commit 採入；看新 CI。 |
| #543 | 8f52110 已由他人採入 X7=20、derived_host=31、source_timber=16 的三份 census／成本，跳過重做 | 初查全部 browser 綠 | 放行後顯露 HTTP、reader、負控制掛點與歷史成本比較等 b；新修分支與各項驗證另列。 |
| #542 | node:j5_r05_source_diagnostics | 初查全部 browser 綠 | 初查 freshness 綠；同功能補丁已由 #569 承接，不複製產品修正。 |

#565 九份待 census：node:o467_touch_controller、py:test_axiom_traceability、py:test_geometry_properties、py:test_j3_native_registry_git、py:test_mutation_fragments、py:test_r03_mutation_coverage、py:test_x3_r43_kernel、py:test_z5_probe_contracts、py:test_z6_suspended_ceiling。[來源與採入原件](upper/summary.md)

本輪正當測試／driver 修正也產生以下正式來源更新需求，不能沿用舊收據：

| 受影響 suite／原件 | 正式動作 |
|---|---|
| node:tests-js | test_cdp_floor.js 由 13 增 16；完整 suite 重新 census／成本。原共同基底 48 檔／843 tests 不能手填成新值。宣告、native cost、native-amendments 三者按原流程採入。 |
| #562 node:z3_frontend_lifecycle | 宣告 pending-ci-census；正式成本片段目前不存在，原量測/importer 應建立。局部 30/30 不冒充正式 census。 |
| #562 py:test_unittest_runner | 宣告仍歷史 count19，原 H4 基底與修後結構均有 20 tests；本修未增減 test。原 historical-timings 成本需重核，不手改 expected。 |
| 八張共同 driver／manifest 的 AE | 兩個作者 source pin 已合法更新；完整 AE 的輸入因此變更，正式 bundle 應在各真正適用輸入上重跑並採入。 |
| #562 頂層 Python 測具的 ME | 由原完整守門按最後來源重核；不能因只改測試而自行認定舊 ME 可沿用。 |

### 已有原件，避免重跑或重造

- #565：[Mutation evidence 47901041085](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47901041085)，對 a44b6e5 同 head success；mutation artifact 16101056865、architecture artifact 16095998774，其後已由 0eda6bb 採入，從原待辦移除。
- #575：[Mutation evidence 48037241535](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535)，對 59f9094 同 head 全部 10 jobs success；mutation artifact 16160032256、architecture artifact 16157795377，其後已由 9f9c231 採入，從原待辦移除。
- #569：[25b5e5c](https://github.com/ZhiQiYang/geometry-axiom/commit/25b5e5c804025f9c62a2e6db394d105d7e1bf111) 已採入 native run48022622012／artifact16150498935 與 AE run48021983329／artifact16149254674。其父為 c43ac7b，13 個變更全為證據／登記資料；本批直接跳過重做。[讀回證據](upper/receipt-adoption-readback.json)


## 後續已採入，跳過重做

#561／#566／#567／#574 已由他人在本輪修正head上採入既有原件，均只有suite宣告、成本與receipt物件變動；本輪來源保留。詳見 [三張讀回](external-heads-final.json) 與 [#574讀回](external-head574.json)。先前 #565／#575 的ME／AE及 #569、#543 的採入也已保留。已採入不代表來源再變後仍通過；例如 #575 dd8d878 的新CI明確再報78 stale。

## 本批變更帶來的後續來源驗真

- 共用 test_cdp_floor、cdp/documents driver與作者manifest，按最後來源量測／驗AE；作者pin不替代AE。
- 共同 test_unittest_runner 與H4/A1變體，依原成本／ME來源閉包重核；不改原裁判來沿用舊證據。
- #543 HTTP測具、生成reader與pair-guide測具，按原工具判定影響；pair-guide原21項P尚未取得完整結果，先補原驗證再談正式收據。
- 不重做 #543 已採入且本次未改其綁定兩檔的derived_host31項原件；其他正式輸入是否相符仍由原工具判定。
