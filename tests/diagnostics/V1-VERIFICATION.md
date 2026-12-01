# #509 V1 第一片：驗證、重跑與仍待處理項目

交付日期：2026-11-29（Asia/Taipei）。固定基底：`f9c911cb17028e1fac633f15a0823f839de00ede`。來源：[工作包 V1](https://github.com/ZhiQiYang/geometry-axiom/issues/509)、[#454 共同規則](https://github.com/ZhiQiYang/geometry-axiom/issues/454)。

本片的 guides 16→128 已在本地通過三個完整天花面的原生及真 Chromium 流程。這是可套用候選及局部實測，尚未進 main，沒有 push、開 PR 或合併。X7 的 500 支 preview 預算仍紅；正式全量 CI、Windows 與容量全部出口的閉合證明仍未完成。不得把本片寫成整個 V1、整屋工法或部署後 L4 已完成。

## 1. T／P 身分與順序

| 片 | 解碼後 bytes | SHA-256 | 套用前狀態 |
|---|---:|---|---|
| T | 37986 | `babd76350318e04add5e50e40297851a9c72ee1d1c6bcc3c3c8cb3ce870fa651` | 固定基底 |
| P | 9588 | `a8b6c3420ee431cbc9e1c127495ac79e4450990d94175f96b2d51e4fea5538f6` | 同基底＋T |

每片為未壓縮 unified diff 的 base64，解碼後驗 bytes／SHA，再依序 `git apply --check`、`git apply`。診斷 D 片不屬於產品修正，也不修改 formal expected、cost 或 CI 衍生證據。T/P 全部 16 個檔案的套用結果與實測來源逐 byte 核對，命令原流另附。

T 明確遷移三項容量契約：guide kernel 的 16→128，reference 的第17條可接受／第129條拒絕，以及 workspace hidden root 的608→720／721拒絕。原先16條與608筆的相容性、滿額替換、排序／刪除、UINT32 identity、零寫入等仍受驗證。這不是宣稱所有測試預期值完全沒變；沒有放寬幾何 oracle、golden、byte pin、測試時限或其他上限。

## 2. 原生先紅後綠

`tests/test_v1_guide_capacity.py` 在同一專案連續完成三個3740×3301面，每個完整面為53支角材、8條guide。逐支比對既有獨立oracle，從每支真實八頂點核對世界位置；同時驗preview/cancel零寫入、confirm一筆history、undo/redo、既有面保留與冷程序開啟。另驗16條舊案、128滿額、129拒絕及滿額更新。

| 測試 | main＋T | main＋T＋P |
|---|---|---|
| `test_v1_guide_capacity.py` | 4條，3 failures、0 errors、0 skips；第三面 `V1_FULL_FACE_3_ACCEPTED` 紅 | 4/4通，6.923s，0 skips |
| `test_v1_guide_import.py` | 2條，2 failures、0 errors、0 skips | 2/2通，2.120s，0 skips |
| guide kernel suite | 新容量斷言在main正常exit1 | 13/13通，3.514s，含既有負對照 |

main前兩面累計8/16條guide與53/106支角材成功；第三面回 `NATIVE_INVALID`，訊息為 `CAPACITY: full candidate exceeds existing World member/guide capacity`。不是用小種子避開上限，也不是把編譯／逾時／環境錯誤當紅。P第三面得到24條guide、159支角材。

匯入兩條T另外保證：128條候選完整；cancel不改World或history；129條回CAPACITY/UNSUPPORTED、沒有部分final_scene；下一次語法錯誤仍為VALIDATION，不殘留容量診斷。

重跑新套件的正式本機量測入口：

```sh
python3 -B tests/run_all.py --build --measure-suite py:test_v1_guide_capacity --report /tmp/v1-guide-measure.json
python3 -B tests/run_all.py --build --measure-suite py:test_v1_guide_import --report /tmp/v1-import-measure.json
```

兩條命令本次均exit0，收據仍為 `acceptance:false`。新native fragments由官方 `native_registry.py --init-suite` 生成，保留 `pending-ci-census`。套用端須依正常CI流程導入，不能拿本機結果手寫正式計數。

需對固定舊binary跑同一份T時，設定 `GEOMETRY_TEST_BRIDGE` 與 `GEOMETRY_V1_RECEIPTS`，以Python unittest執行相同測試檔；保留命令回覆與binary SHA。使用手動編譯binary執行需要freshness sidecar的其他套件可能skip，此種exit0不算通過。

## 3. 既有回歸與堆疊

用原有 `_unittest_runner.py` 的JSON計數及原始1200秒suite時限實跑：workspace10/10、reference51/51、scene import10/10、framing22/22、GDI8通過＋2平台skip，共101通過、2skip、0失敗。這是選定回歸範圍，沒有宣稱完整倉庫全綠。

兩個skip：Linux沒有Windows GDI resource harness；環境沒有MinGW `_WIN32`編譯器。相關Windows結果為未確認。

K-stack-guard真跑：GCC `-O2 -fstack-usage` 最大產品框為core/model-base的1,795,680 bytes，bridge為1,795,664 bytes，均低於既有2MiB。原8MiB及16MiB堆疊案例按既有規則執行通過。P沒有新增以值持有World的局部變數，沒有提高stack cap。

正式建置bridge指紋：`d212946fb8b00b15a594749838bf5a616487a3f9ca9f65d0a18db0f4602e74ba`；原生T、撤回及UI用獨立編譯的同源bridge：`7d0d9f388a6acf6a80a45c19ce6305b0f8117394d6fb7eb42918462f0be65648`。基底bridge：`0417f16798dc0fafd6f45044b919d3ab8a52c7cd7b50d7b921c5d03fb2f2cd4a`。不同編譯命令的binary不能混稱同一檔。

## 4. 具名撤回

| ID | 撤回 | 指定紅燈 |
|---|---|---|
| W01 | kernel guide128→16 | `V1_FULL_FACE_3_ACCEPTED` |
| W02 | host alias→獨立16 | `V1_FULL_FACE_3_ACCEPTED` |
| W03 | 直接guide容量詳細訊息 | `V1_CAPACITY_ACTIONABLE_DIAGNOSTIC` |
| W04 | framing容量分類 | `V1_CAPACITY_IS_NOT_GEOMETRY_INVALID` |
| W05 | import容量分類 | `V1_IMPORT_CAPACITY_CLASSIFICATION` |
| W06 | import診斷reset | `V1_IMPORT_DIAGNOSTIC_RESET` |
| W07 | Python hidden roots720→608 | `KILLER[transport_root_capacity]` |

七組實測皆0/1/0，撤回時必須是指定assertion、零errors／skips。前六組使用C編譯器實際展開的196檔閉包、私有來源與binary；還原後所有來源指紋必須與baseline相同，再重用經指紋核對的baseline binary重跑。沒有宣稱還原時再次編譯。W07以私有Python來源執行既有transport真測試。

```sh
python3 -B tests/diagnostics/v1_guide_withdrawals.py --out /tmp/v1-withdrawals --work /tmp/v1-withdrawal-work
python3 -B tests/diagnostics/v1_transport_withdrawal.py --out /tmp/v1-transport-withdrawal
```

W02首輪保存收據遇到ENOSPC，該次排除；完整重跑才計為有效。原件保留。編譯錯誤、逾時、崩潰或保存失敗一律不算kill。

## 5. 真Chromium與相容性

Chromium `158.0.8127.0`。同一份P5091在1400×900與390×844各走三面，57/57通；正式 `cdp_test.js` module-only dispatcher亦57/57，無browser exception、transport failure或skip，收據仍為partial／acceptance:false。基底紅在1400第三面 `P5091 W1400_FACE3_PREVIEW_CONFIRMABLE`；該次首失敗中止，沒有聲稱基底390分支已跑。

初始面／材料／參數fixture使用原生API；配方與來源選擇、preview、cancel、confirm及undo/redo以真UI操作。這是Linux headless Chromium及390px viewport，沒有宣稱實體手機或Windows。

由UI下載的三面`.gcanvas`為30,968 bytes，SHA256 `7a84cdd2fbe2620a9be545ae8231a7e6f46d1d342960c10f93c1e17951b39535`。新服務＋新Chromium冷開與舊版拒絕共11/11通；新冷開保持24/159與配方，沒有生成器請求，重新保存後world.scene及manifest.json逐byte相等。舊版UI顯示D6容量錯誤，原World、專案identity、revision、dirty、recipe及history identity保持。

獨立cross-binary `.scene`驗證：舊16條正典540B在新版輸入與dump都不改；新版24條756B、128條3593B交舊版時，load-prepare與loadfile均明拒、輸入及live World不變。舊版仍是原有訊息，沒有宣稱舊binary得到P的詳細診斷。

```sh
python3 -B tests/diagnostics/v1_capacity_compat.py --old-bridge /absolute/path/to/old-bridge --new-bridge /absolute/path/to/new-bridge --output /tmp/v1-compat.json
```

瀏覽器完整重跑方式見 [V1-BROWSER.md](V1-BROWSER.md)。候選fragment的assertions0／cost null來自官方stage-module；成本須用正式CI measurement／import-cost，不得填入本機26012ms觀測。

## 6. 容量成本與X7失敗

真World：7,061,472→7,699,872B，+638,400B（9.04%）；66份history配置466,057,152→508,191,552B，+42,134,400B（40.18MiB）；一個candidate的兩份World增加1,276,800B。這是配置總bytes，並非量到程序RSS。

`v1_capacity_cost.py`使用真World宣告與headers編譯，不用替身struct。排除其他本次編譯／browser工作後，暖機memcpy七批、每批128次的每次中位數main為0.218401914ms、P為0.248129094ms。原始七值保留。這只量暖機拷貝，不能替代transaction／load／save延遲或可靠的性能因果估計。

```sh
python3 -B tests/diagnostics/v1_capacity_cost.py --root /absolute/path/to/baseline --label main --output /tmp/v1-world-main.json
python3 -B tests/diagnostics/v1_capacity_cost.py --root /absolute/path/to/patched --label P --output /tmp/v1-world-P.json
```

X7借用[#496固定head](https://github.com/ZhiQiYang/geometry-axiom/pull/496) `4152bce4be51c2f84f786e551403f837d8f6a14e`的五個原始診斷腳本，沒有混入該PR產品最佳化，沒有修改budgets。來源bytes、Git blob及SHA另附。套用端可在獨立diagnostic checkout取出以下五檔後用現有binary重跑：`x7_scenarios.py`、`x7_benchmark.py`、`x7_budget.py`、`x7_budgets.json`、`x7_schedule_benchmark.cjs`，均位於`tests/diagnostics/`。

```sh
python3 -B tests/diagnostics/x7_scenarios.py --bridge /absolute/path/to/new-bridge --out /tmp/v1-x7-fixtures
python3 -B tests/diagnostics/x7_benchmark.py --fixtures /tmp/v1-x7-fixtures/browser-bundle.json --bridge /absolute/path/to/old-bridge --repeats 3 --out /tmp/v1-x7-main
python3 -B tests/diagnostics/x7_benchmark.py --fixtures /tmp/v1-x7-fixtures/browser-bundle.json --bridge /absolute/path/to/new-bridge --repeats 3 --out /tmp/v1-x7-P
python3 -B tests/diagnostics/x7_budget.py --report /tmp/v1-x7-main/report.json --budget tests/diagnostics/x7_budgets.json --out /tmp/v1-x7-main-budget.json
python3 -B tests/diagnostics/x7_budget.py --report /tmp/v1-x7-P/report.json --budget tests/diagnostics/x7_budgets.json --out /tmp/v1-x7-P-budget.json
```

main與P正式比較依序隔離執行，各33項操作×3次、99個數值樣本。初次P量測與另一套工作重疊，原件保留但排除比較；沒有挑快的一次代替完整三次。

| 操作，中位數ms | main | P |
|---|---:|---:|
| 53支preview | 53.185 | 58.148 |
| 53支confirm | 40.598 | 42.889 |
| 53支load | 307.551 | 279.802 |
| 111支import prepare | 196.435 | 212.459 |
| 111支import confirm | 11.337 | 20.644 |
| 111支load | 214.165 | 252.249 |
| 500支preview | 4544.485 | 4933.438 |
| 500支confirm | 378.540 | 441.937 |
| 500支load | 4423.359 | 5091.286 |

**原budget checker兩次均exit1。** 500支preview上限4010ms；main三值4662.255171／4544.485371／4334.983658ms，P三值4933.438080／4712.209425／5099.301971ms，全部超標。另逐項比較全部數值：兩版各3/99超標，皆為上述preview；未把fail-fast只檢到首失敗誤稱全項完成。21/21個輸出原件bytes相同（9 references、9 scene、3 CSV-array）；再解碼後的7/7份CSV bytes亦相同。基底已超標仍是失敗，不能因此說P滿足預算。53／111／500原始檔與正式輸出保留；111的batch是完整scene import，不是假稱目前生成器支援F1。

結論：原有選定suite deadline與stack gate通過，不等同X7所有預算通過。不得提高4010ms或縮小500支測具。須與#496在既定預算下合流再量；若仍不通，再按設計片評估不可變分池與快照重構。#471 spare-slot可減滿history搬移，但不消除本片World變大的空間與單次拷貝成本。

## 7. 盤點、整屋模型與獨立紅缺陷

```sh
python3 -B tests/diagnostics/v1_capacity_audit.py --ref f9c911cb17028e1fac633f15a0823f839de00ede --output /tmp/v1-capacity.json
python3 -B tests/diagnostics/v1_capacity_house.py --ref f9c911cb17028e1fac633f15a0823f839de00ede --output /tmp/v1-house.json
python3 -B tests/diagnostics/v1_capacity_history.py --bridge /absolute/path/to/old-bridge --output-dir /tmp/v1-canvas-red
```

盤點是詞法候選加逐項人工來源核對，並非所有上限已發現或所有caller已安全的形式證明。348命名候選均有處置；完整JSON及未確認清單另附。固定陣列／索引、guard、有界操作仍供後片追查。詳見`docs/v1-capacity-audit.md`。

整屋64個oracle排法通過獨立checker；6／7／8面模型guide需求102／112／119，八面timber分項上界401。包含凹室、孔與梁柱定位假設的模型只作容量規劃，不能升格為現行App全支援；spec64、placement16、spaces4等仍需後片。

Canvas診斷在main正常assertion紅：213合法可定位目標，212個位置滿額，刪column1後擺beam21，再undo成功卻遺失beam21現行位置。指定marker為 `ASSERT:V1_CANVAS_UNDO_PRESERVES_LIVE_POSITION`；這是已確認資料遺失，P未修、應留紅供後片。其他疑似截斷未建立合法可達反例時，只記未確認，不能用偽造World或直接寫陣列冒充產品測試。

## 8. 交付前A–F自查及待辦

- 範圍：P僅guides及直接相依診斷／transport；其他容量只盤點與後片計畫。
- 守門：沒有更改oracle、golden、byte pin、既有時限；容量契約預期變更已明列。
- 公理：未修改SSOT或鎖定決定，沒有需要新條文核可的依賴。
- 先紅後綠：真native／真Chromium原流、binary SHA、指定assertion與撤回0/1/0齊備；環境失敗另外保留、不算通過。
- 層級：候選在本地App走通指定路徑；main尚未具有此改動，未宣稱完整L4或整屋工法完成。
- 衍生資料：新fragments經官方初始化；正式計數、成本、golden與CI收據未手寫。本次author review及診斷報告不是正式CI衍生證據。

待套用端：先驗T/P hash及apply-check，再依原規則CI census、canvas measurement與全量gate；處理X7預算紅並與#496／#471合流；Windows另驗。後片等第一片套用結果，再修canvas遺失、spec與宿主容量。現階段沒有需使用者拍板的技術選擇。

## 2026-12-01　#526 的 I24 完整 K 樹審查

審查對象為 main `2676756a2223923df033a6cb94c059e71ae6f114` 與 #526 的 `45793cf009fc2465a182b98198150702ff83b038`。#509 的原始 P 明列通用 guide store 容量從 16 條增至 128 條，獨立補核重新套用原件並量測容量、歷史記憶體與舊檔相容性。八面規劃共需 119 條。K 的容量適用於所有 LOCAL／DATUM 輔助線，房間、工法及 I24 提交政策皆未進入 K。[原始 P 與 K 容量驗證](https://github.com/ZhiQiYang/geometry-axiom/issues/509#issuecomment-7244811678) · [獨立補核](https://github.com/ZhiQiYang/geometry-axiom/issues/509#issuecomment-7248375472)

從留言解碼 P 得 9,588 bytes，SHA-256 為 `a8b6c3420ee431cbc9e1c127495ac79e4450990d94175f96b2d51e4fea5538f6`。取其唯一 K 差分，把舊釘樹 `f0ceb5f778e97c5af86e642a77bdbcf75af49fbb` 的 `guides.h` 中 `#define GEO_GUIDE_CAPACITY 16` 換成 `128`，重算 Git blob 與 tree 得下表。用 `git diff-tree -r --raw --no-abbrev` 對照兩樹，61 個檔案中僅這個 blob 改變，模式仍為 100644。這也是原始 P 提交 `5ed576ce87fc5369c4939ba9cfaa2c9354823ff8` 對其 parent 的完整 K 差分。

| 項目 | Git 物件 |
|---|---|
| 原 guides.h | `5d3215367f532412447dfa7f6d9e7a14d661a295` |
| 套用 P 的 guides.h | `2efc3fe58a3a580d95435f9500116da80e055323` |
| 推導出的完整 K tree，與 #526 相同 | `338958e3eb030c9fbd6fd0d29ab7ddd6d404cdf0` |

`GeoGuideStore.values` 的陣列長度與 `geo_guides_put` 的寫入界限都取自同一常數。滿額仍可依 ID 取代原槽，第 129 條新增在寫入前被拒絕。World 的上限、文字欄位與引用求值快取也沿用該常數。原始 T 的 K harness 直接在獨立 store 驗證 128 條、滿額取代、刪除與排序。#526 在更正釘值前的正式 native 已通過三面容量 4/4、匯入 2/2 與引用契約 51/51。[容量與匯入](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46575037307/job/142396166645) · [引用契約](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46575037307/job/142396166688)

I24 仍以原整合基底核對最初實作的 K 差異為空，再對工作樹中的完整 K tree 做相等斷言。這次只遷移後者的預期樹，任何後續檔案內容、模式或增刪仍會觸發守門。
