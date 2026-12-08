# 下層六張 PR：根因、已推修正與正式收據交接（L2）

本輪範圍 #560、#562、#563、#561、#566、#567。起手已讀當下 head／base、最新討論、最新 Geometry integration attempt 的每個失敗 job，共77份原始log。本報告把修前CI、實際下層診斷及修後分支分開；13張PR修後的最新CI由root另列，以下局部測試不冒充整條CI綠。

## 已推上去的兩個 b 類修正

| 修正 | 推送commit | parent | 唯一產品樹差異 |
|---|---|---|---|
| Z3 測具取得正確framing-template權限 | 59d046842b71287be349978b9cc409c14d69fb8e | 43ef9d1d5374075126d7ee70dc43af2a0adf4ba7（H4見證基底） | tests/test_z3_frontend_lifecycle.js，+1/-1 |
| H4當前正向檢查與固定歷史負測具解除耦合 | 378391e6ec34e7a3495b8d8e2953521fb6906898 | 59d046842b71287be349978b9cc409c14d69fb8e | tests/test_unittest_runner.py，+5/-10 |

兩個fix分支分別是 `codex/ci-z3-owner-fixture-20261209`、`codex/ci-h4-history-scope-20261209`。只在H4最低基底修一次。root已讓#562接入至 **66f97dbde41b7ca37ea370da2f5f3d929597d1ff**；其parents為既有#562 fbb56f9f、共同pin修正20eaaae4、H4fix378391e6，保留先前Z3修正。此head的CI由root繼續讀回。

documents agent獨立讀13張範圍head以及main、#539、#557：只有#562含這組H4存在性檢查，因此H4專屬修正只傳#562，不把相同補丁複製到另外12張。

### Z3：先紅27/30，修後30/30

原指令 `node --test tests/test_z3_frontend_lifecycle.js` 直接執行既有測試，沒有修改native runner、任何斷言、時限或skip。原head 2c0e0adc42d6c43fedda84cdb7fcca3ca06d3383 的30項為pass27、fail3、skip0、exit1。三項都在「候選來源與編輯權限不符，請重新預覽。」失敗：

- Z3 host transport stale flag overrides native-looking terminal code
- Z3 host only native terminal consumption releases after rejected confirmation
- Z3 host pre-dispatch stale rejection retains actual lease while confirm capability is revoked

測具pending()沒有傳kind，取得預設timber-edit權限，卻送framing-template-confirm。正式Session.preview早已傳framing-template。P只補測具的參數，產品拒絕來源種類不符的守門完全不動。既有T在P後pass30、fail0、skip0、exit0。

23個執行閉包檔的head/base Git blob逐一相同，本機原bytes也23/23符合GitHub blob，因此來源明確是H4見證基底，不是main本來紅。修後遠端檔讀回與實測bytes相同。

- tree：59a49551447174da62754434d79a99b6ed613d6e
- 原blob：b4a55d26992f2c1ff29feeb61c367a13d79fcc23
- 修後blob：b1e4071a6d4b3220e55f30b261d05258801a9f96

### H4歷史負測具：單檔25項22綠，修後23綠；該單檔剩兩項都是 a

本輪單檔指令 `node --test tests/test_derived_host_presentation.js` 在#562原head親跑，25項pass22、fail3、skip0。正式registry的execution另含 `tests/diagnostics/derived_host_canvas_contract.cjs`，合計宣告31項；該額外6項當時未親跑，因此這25項不能當成完整suite結果。這個單檔的三個失敗必須拆成2a＋1b：

| 既有測試 | 首因 | 分群 |
|---|---|---|
| R205D_HISTORY_USES_VERIFIED_AGGREGATION_WITH_UNCHANGED_OLD_COUNTS | R386_CANVAS_COST_SOURCE | a，正式Canvas來源／成本 |
| R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION | H4_NEW_SUITES_REGISTERED_ONCE，35 != 0 | b，固定歷史負測具被當前H4正向契約擋住 |
| R205D_PENDING_BROWSER_DECLARATION_REMAINS_OUTSIDE_FORMAL_ACCEPTANCE | R386_CANVAS_COST_RECEIPT_REQUIRED: P1285 | a，正式Canvas成本 |

固定負測具是#539來源、固定#533 overlay，刻意不含後來H4的35套宣告。它透過原test_workspace_historical_budget驗證偽成本必須被原收據裁判拒絕；H4在歷史函式內無條件要求35套存在，導致先在35 != 0失敗，根本尚未跑到原收據裁判。這不是補H4正式收據就能修好的負測具問題。

P把H4正向存在／順序／獨立收據契約放回既有test_h4_new_suite_declarations。原count與order斷言原位保留，原added_suite_costs及完整H4收據集合斷言移過去；歷史函式後方H4 subset accounting維持原樣。原固定fixture、adversary、historical_native_registry.classify、receipt judge、預期數量、成本、時限、test數都沒有修改，也沒有新增if-present跳過。

修後同一單檔25項pass23、fail2、skip0。原偽成本負測試轉綠，該單檔剩下上述兩個Canvas a；未將此局部結果擴大為完整31項suite通過。以下四個獨立負控制也親跑，沒有把它們當正式收據：

1. 撤掉當前一個H4宣告 → H4_NEW_SUITES_REGISTERED_ONCE。
2. 改錯一個H4順序 → H4_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT。
3. 空成本觀察集合 → H4_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS。
4. 不mock當前真registry → 仍由原裁判拒絕 R386_NATIVE_EXACT_EXPECTED: node:h4_pf4b_bridge。

改動前相關四檔在#562原head與43ef9d1d基底逐字相同。H4正向檢查來源可追到005f5268e（H4 01 T），後續H4片段擴為35套。root及documents agent均獨立讀過最小diff。遠端compare與檔案讀回核對為單檔+5/-10。

- tree：014cf0decbd0d6e819e5803643ed151fb7a59a69
- 原blob：d0ed80a9afc94ac0b1915da2ef22c744cc3eee83
- 修後blob：470173778ceefd7f0baa0d10adbb77eafa154004

## 下層實跑後跳過的項目

#562歷史留言曾籠統說model_update_faces在head/base同紅。本輪已在原head的精簡完整source上，用原tests/binaries.py重新建置bridge與model-base、取得fresh sidecar，專用binary路徑避免碰其他工作。原Node測試的90s producer時限未改：

| 實際指令 | 結果 |
|---|---|
| node --test tests/test_model_update_faces_app.js | 7/7，0skip，exit0，約8s |
| node --test tests/test_model_update_faces_review.js | 5/5，0skip，exit0，約26s |

兩套都使用真native fixture／producer／replay；本輪沒有重現歷史失敗，因此不替它們加補丁。這是本輪親跑結果，不是引用舊留言當驗證。原head與現在#562的兩個b修正都不改這些產品流程，但不把這12項局部結果擴大成完整native CI通過。

以下也已有人做完，直接跳過：

- #561 repo evidence freshness在目前修前head的最新attempt已success；舊cancelled不是現況。
- #562 PF6 UI的Unexpected command surfaces測具補丁已落head，已有18/18正式交付；不重做。
- #562 H4-9入口停用、H4-10取消交界診斷、562-2隨入口停用，以及#563 H3-6回共用網格／H3-3文字補丁均已落目前head。
- #562早期四套Python缺GEOMETRY_TEST_BRIDGE，後續同head補測23／65／21／2全綠（留言7377171251），屬已解診斷環境設定。

## a 類：只交清單給包35

以下是77份修前CI原log證實的第一關，沒有手填任何正式expected／cost／ME／AE：

| PR | native／ME／AE 首紅 | Canvas首紅 |
|---|---|---|
| #560 | native來源失效node:b183-walk-contract；AE完整inputKey 65504aade7f2d7545837a360943881f01ba852175550b9d59b48b55248c6024d無原件。ME152筆strict_exit0、stale0，不能誤列缺ME。 | R386_CANVAS_COST_SOURCE |
| #562 | node:h4_pf4b_bridge pending；ME149stale／3retired。該failed freshness step未跑到AE。 | P1285缺正式成本 |
| #563 | node:h3_skeleton_ui pending；ME78stale／66killed／1crashed／4equivalent／3retired。該failed freshness step未跑到AE。 | P5193缺正式成本 |
| #561 | node:d06_snap_labels pending；freshness已綠。 | P1163缺正式成本 |
| #566 | node:framing_openings_session pending；ME149stale／3retired。該failed freshness step未跑到AE。 | P2053缺正式成本 |
| #567 | 同#566的native/ME前置。 | R386_CANVAS_COST_SOURCE |

native complete coverage的REGISTRY_RESULT=failure及Canvas complete coverage屬前置連鎖，不另算產品根因。documents表面也顯示Canvas收據錯誤，但跨群組入口耦合是b，已由共同documents修正處理，不能將documents永久丟回包35。

### 兩個本批修正對應的正式census／成本片段

| 改動檔 | registry suite／宣告 | 目前成本片段與包35動作 |
|---|---|---|
| tests/test_z3_frontend_lifecycle.js | node:z3_frontend_lifecycle；tests/suites.d/node__z3_frontend_lifecycle.json，pending-ci-census | tests/native-costs.d/node__z3_frontend_lifecycle.json目前不存在。對最終#562來源跑原Native suite measurement，再以原importer採入census及成本。局部30/30不是正式census。 |
| tests/test_unittest_runner.py | py:test_unittest_runner；tests/suites.d/py__test_unittest_runner.json目前仍count19、legacy/000241 | tests/native-costs.d/py__test_unittest_runner.json為historical-timings，引用tests/registry-evidence/native/d6daa376fbcef3d0248b76f1c37486b1aefd7bb718422bbff235d9ced39c9052.json。需對最終來源重新官方census／成本，再經原importer採入。 |

py:test_unittest_runner在43ef9d1d基底與本次P都由unittest loader列出20項，本次沒有新增或減少test；既有宣告仍19是先前H4新增case留下的待量測。**20是本輪結構列舉，不是完整正式執行census，沒有手改expected=20。** 完整原suite目前仍會被pending H4 receipts擋住，包35需按正式次序補齊。

本次改了頂層Python測具，ME oracle輸入亦需按原完整守門重核；原#562已有149stale，不能因為本次只動測試就宣稱ME可沿用。AE正式原件也以最後實際checkout為準，與作者inventory pin的維護分開。

## c 類：基底與依賴

| PR | 精確來源與處理 |
|---|---|
| #560 | main16f64b652bf9100c8db1d563dbba5b1c7f42a459。root核main六片native是綠；不稱基底全紅。 |
| #562 | H4見證base43ef9d1d5374075126d7ee70dc43af2a0adf4ba7；兩個b已提到此base的59d04684→378391e6鏈，#562只吃入同一份修正。產品進main仍需#560及正式H4路徑，H4另張正式載具本輪未確認，不捏造PR號。 |
| #563 | H3見證base0679074353d3518c3a1d1de6ffb6f33380fa4c8c帶舊#560接縫；落地需#560先進main並保留其來源料單重設，H3正式載具本輪未確認。 |
| #561 | H5見證base1ced3f4acea8218f88a61b6e41624db1f9557c74帶native/Canvas pending；等#560及H5正式整合路徑。 |
| #566 | main16f64b652bf9100c8db1d563dbba5b1c7f42a459上的H2最低產品分支。 |
| #567 | 修前base為#566 f595a341068fb7a316753a4bba9e57d1dfb9bc22；#574再疊#567，順序#566→#567→#574。 |

## 未驗及待使用者決定的邊界

- 後續 upper 在 #563 最終 5ae2b49e 用原 registry 重建 bridge/model-base，原 test_h3_space_lifecycle 完整 2/2、0 skip、24.593 秒，120s/test 時限未改；歷史 timeout 未重現、根因未確認。見 ../upper/h3-lifecycle-summary.md 的原件。500 支共享網格效能／時限取捨仍未代使用者拍板。
- #562 H4停用入口等#540 D41a落地後的重作不在本批實作。
- 其餘被a擋住的全套native／Canvas不能由局部綠推論全綠。H2/H3/H5未親跑的下層保持未確認。
- 本機曾因磁碟／連線中斷使checkout未完成，那不是遠端CI的產品紅因；恢復後才做上列本輪真跑。Canvas刻意斷線BrokenPipe也不能直接算產品bug。

## 原始資料索引

77列逐job首錯完整表另交first-failures.json（blob17957751b1a4dbcd2cb706d705aaccefb91502a7），不在此重複。每列含PR、原head、run/job id、URL、原log行號、第一失敗原句。

| 檔名 | Git blob |
|---|---|
| z3-current-red.log | 3c0107655613811d931dcb4832edfad02b477263 |
| z3-current-green.log | cfce05cfad77952994a58270f2187ad8ad4831e7 |
| z3-base-source-comparison.json | 47b8fb25c4cf48283d9d0f004ef14f6d07ac3375 |
| model562-current-app.log | 3980c19a8d7824ad6648f2d056e8d815f62c16e8 |
| model562-current-review.log | 2672d4ad77dd2985ed7a169c5ffdecb4670ac12c |
| derived562-current.log | 2abda7eb2d5519088e84de81ded113fede5d11a2 |
| derived562-after-h4-scope.log | 31a4abddc5bf7a9743cfb023a75bf5accb6810c0 |
| h4-positive-controls.log | 3f9c93a766baa376c563d87ed1875db2cf98ac25 |
| h4-history-scope.patch | b81beb7a2b84e67e8232af51301c638e2be941d0 |
| h4-scope.json（documents獨核） | 8f43fc24c4872d6ff1f9e212b6353116c44787b1 |

修前#560 freshness特殊併行輸出已核：L281 ME strict_exit0、L282 AE STALE、L362 self-tests exit0／checkout freshness exit1。原AE缺正式原件與共同documents改動後的作者pin mismatch是不同原因，前者a、後者由共同pin修正處理。
