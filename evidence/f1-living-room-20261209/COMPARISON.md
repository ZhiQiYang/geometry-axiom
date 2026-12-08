# F1 客廳：App 與獨立 oracle 比對

整體狀態：**FAIL**；結束碼 **1**。

相符只代表該項實際觀測與獨立期望一致；已知阻擋、不具同一條件的結果與缺值均不計通過。

95 支是政策 A 的獨立構造，仍有兩段 R43 承接不足；這份比較不把它寫成完整模板已通過。

完整原值、逐張板與逐支角材對照見 `comparison.json`；可篩選明細見 `panel-comparison.csv`、`timber-comparison.csv`。

## 已發現的產品來源讀值不符

同次正式 `world.scene`、`panelFill.state` 與 scenario 都有 1 個柱孔，三個 `/framing-template/read` 回覆卻各自給出 `source.holes: 0`。兩個寬度均重現。外環六點相符，來源 boundaryId 也相同。

原始回覆：[1400 px](run/1400/native-ui-responses.json)、[390 px](run/390/native-ui-responses.json)。比較器直接讀取這兩份實跑記錄，沒有重寫回覆或調整 oracle。

這是 **PRODUCT_DEFECT_CANDIDATE／error**，使比較器以 **1／FAIL** 結束；不是走查執行器錯誤，也不是可用已知模板範圍阻擋略過的項目。

根因仍未確認。[framing_template_bridge.inc L118–119](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/geometry-web/framing_template_bridge.inc#L118-L119) 是讀取 `surface->hole_count` 輸出，不能推定為字面硬編 0。所有回覆的 `generatorInvocations` 仍為 0，證明尚未執行生成；這個資料不符和無法生成 F1 必須分列。

| 寬度 | 模板版本 | 正式 scenario／World／PF 孔數 | read 孔數 | generatorInvocations | 原始記錄索引 |
|---:|---|---|---:|---:|---:|
| 1400 | flat-ceiling/2 | {"scenario":1,"worldScene":1,"panelFillState":1} | 0 | 0 | 2 |
| 1400 | flat-ceiling/1 | {"scenario":1,"worldScene":1,"panelFillState":1} | 0 | 0 | 3 |
| 1400 | flat-ceiling/7 | {"scenario":1,"worldScene":1,"panelFillState":1} | 0 | 0 | 4 |
| 390 | flat-ceiling/2 | {"scenario":1,"worldScene":1,"panelFillState":1} | 0 | 0 | 2 |
| 390 | flat-ceiling/1 | {"scenario":1,"worldScene":1,"panelFillState":1} | 0 | 0 | 3 |
| 390 | flat-ceiling/7 | {"scenario":1,"worldScene":1,"panelFillState":1} | 0 | 0 | 4 |

## 1400 px

走查狀態：`blocked-framing-and-missing-procurement-inputs`；使用觀測：`observation`。

| 項目 | oracle／必要條件 | App 實際值 | 判定 | 分類與理由 |
|---|---|---|---|---|
| 實跑寬度 | 1400 | 1400 | 相符 | VERIFIED_MATCH； |
| Rejected F1 reads do not write scene or history | True | True | 相符 | WALK_ASSERTION； |
| Downloaded world.scene equals the UI-built scene | True | True | 相符 | WALK_ASSERTION； |
| Cold reopen preserves complete world.scene | True | True | 相符 | WALK_ASSERTION； |
| Cold reopen recomputes identical finish/fill/host/grid state | True | True | 相符 | WALK_ASSERTION； |
| F1 外環（循環／反向等價） | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | 相符 | VERIFIED_MATCH； |
| 柱孔（環次序／起點／方向不影響） | [[[2300,1300],[2700,1300],[2700,1700],[2300,1700]]] | [[[2700,1700],[2300,1700],[2300,1300],[2700,1300]]] | 相符 | VERIFIED_MATCH； |
| 實際模板來源 read 版本集合 | [1,2,7] | [1,2,7] | 相符 | NATIVE_READ_EVIDENCE； |
| scenario／正式 World／PF 的孔數一致 | {"scenario":1,"worldScene":1,"panelFillState":1} | {"scenario":1,"worldScene":1,"panelFillState":1} | 相符 | VERIFIED_MATCH； |
| flat-ceiling/2 read HTTP／契約 | [200,true,"framing-template-read/2","framing-template-read-result/2"] | [200,true,"framing-template-read/2","framing-template-read-result/2"] | 相符 | NATIVE_READ_EVIDENCE； |
| flat-ceiling/2 read 來源 boundaryId | [1,1] | [1,1] | 相符 | VERIFIED_MATCH； |
| flat-ceiling/2 read 外環與正式 World／PF 一致 | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | 相符 | VERIFIED_MATCH；原始 HTTP 回覆 native-ui-responses.json 第 2 筆（從 0 起算）。 |
| flat-ceiling/2 read 孔數與正式 World／PF 一致 | 1 | 0 | 不符／須查 | PRODUCT_DEFECT_CANDIDATE；同次 scenario／World／PF 孔數為 {'scenario': 1, 'worldScene': 1, 'panelFillState': 1}；原始 read source.holes=0。根因未確認；bridge L118 讀 surface->hole_count，不是字面硬編 0。不能以已知 FT_READ_CONTRACT 阻擋遮蔽來源資料不一致。 |
| flat-ceiling/2 尚未調用生成器 | 0 | 0 | 相符 | VERIFIED_MATCH；來源 read 的資料不符出現在生成之前；沒有 95 支 App 候選可供生成結果核對。 |
| flat-ceiling/1 read HTTP／契約 | [200,true,"framing-template-read/1","framing-template-read-result/1"] | [200,true,"framing-template-read/1","framing-template-read-result/1"] | 相符 | NATIVE_READ_EVIDENCE； |
| flat-ceiling/1 read 來源 boundaryId | [1,1] | [1,1] | 相符 | VERIFIED_MATCH； |
| flat-ceiling/1 read 外環與正式 World／PF 一致 | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | 相符 | VERIFIED_MATCH；原始 HTTP 回覆 native-ui-responses.json 第 3 筆（從 0 起算）。 |
| flat-ceiling/1 read 孔數與正式 World／PF 一致 | 1 | 0 | 不符／須查 | PRODUCT_DEFECT_CANDIDATE；同次 scenario／World／PF 孔數為 {'scenario': 1, 'worldScene': 1, 'panelFillState': 1}；原始 read source.holes=0。根因未確認；bridge L118 讀 surface->hole_count，不是字面硬編 0。不能以已知 FT_READ_CONTRACT 阻擋遮蔽來源資料不一致。 |
| flat-ceiling/1 尚未調用生成器 | 0 | 0 | 相符 | VERIFIED_MATCH；來源 read 的資料不符出現在生成之前；沒有 95 支 App 候選可供生成結果核對。 |
| flat-ceiling/7 read HTTP／契約 | [200,true,"framing-template-read/7","framing-template-read-result/7"] | [200,true,"framing-template-read/7","framing-template-read-result/7"] | 相符 | NATIVE_READ_EVIDENCE； |
| flat-ceiling/7 read 來源 boundaryId | [1,1] | [1,1] | 相符 | VERIFIED_MATCH； |
| flat-ceiling/7 read 外環與正式 World／PF 一致 | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | 相符 | VERIFIED_MATCH；原始 HTTP 回覆 native-ui-responses.json 第 4 筆（從 0 起算）。 |
| flat-ceiling/7 read 孔數與正式 World／PF 一致 | 1 | 0 | 不符／須查 | PRODUCT_DEFECT_CANDIDATE；同次 scenario／World／PF 孔數為 {'scenario': 1, 'worldScene': 1, 'panelFillState': 1}；原始 read source.holes=0。根因未確認；bridge L118 讀 surface->hole_count，不是字面硬編 0。不能以已知 FT_READ_CONTRACT 阻擋遮蔽來源資料不一致。 |
| flat-ceiling/7 尚未調用生成器 | 0 | 0 | 相符 | VERIFIED_MATCH；來源 read 的資料不符出現在生成之前；沒有 95 支 App 候選可供生成結果核對。 |
| 來源有效平面 mm² | 20600000 | 20600000 | 相符 | VERIFIED_MATCH； |
| 完成高 mm | 2361 | 2361 | 相符 | VERIFIED_MATCH； |
| 完成面框架／結構側 | {"origin":[0,0,2361],"U":"+X","V":"+Y","N":"+Z","side":1} | {"U":"+X","V":"+Y","N":"+Z","origin":[0,0,2361],"side":1} | 相符 | VERIFIED_MATCH； |
| B1 真實輸入的 XY／Z 區間 | {"xy":[0,1350,5000,1650],"z":[2400,2800]} | {"xy":[0,1350,5000,1650],"z":[2400,2800]} | 相符 | VERIFIED_MATCH； |
| 完成面明選 B1 | ["b1"] | ["b1"] | 相符 | VERIFIED_MATCH； |
| B1 與兩層開區間相交 | [false,false] | [false,false] | 相符 | VERIFIED_MATCH； |
| 衍生宿主起高 mm | 2367 | 2367 | 相符 | VERIFIED_MATCH； |
| 衍生宿主角材高 mm | 33 | 33 | 相符 | VERIFIED_MATCH； |
| 衍生宿主未暗扣樑／填柱孔 | True | True | 相符 | VERIFIED_MATCH； |
| 面材寬／長／厚 mm | [915,1830,6] | [915,1830,6] | 相符 | VERIFIED_MATCH； |
| 鋪排方向／起點／縫寬／模式 | {"lengthAlong":"v","origin":[0,0],"gap":2,"pattern":"straight"} | {"lengthAlong":"v","origin":[0,0],"gap":2,"pattern":"straight"} | 相符 | VERIFIED_MATCH； |
| X 參數的精確值 mm | 8 | 8 | 相符 | VERIFIED_MATCH； |
| 面材 tileCount | 16 | 16 | 相符 | VERIFIED_MATCH； |
| 面材 fragmentCount | 16 | 16 | 相符 | VERIFIED_MATCH； |
| 面材 wholeCount | 7 | 7 | 相符 | VERIFIED_MATCH； |
| 面材 cutCount | 9 | 9 | 相符 | VERIFIED_MATCH； |
| 所有來源板 signed (i,j) | [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2],[2,0],[2,1],[2,2],[3,0],[3,1],[3,2],[4,0],[4,1],[5,0],[5,1]] | [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2],[2,0],[2,1],[2,2],[3,0],[3,1],[3,2],[4,0],[4,1],[5,0],[5,1]] | 相符 | VERIFIED_MATCH； |
| 逐張 key／本體／whole／分片數／面積 | 16 | 16 | 相符 | VERIFIED_MATCH； |
| 全部板本體 mm² | 20542832 | 20542832 | 相符 | VERIFIED_MATCH； |
| 有效面減板本體的縫面積 mm² | 57168 | 57168 | 相符 | VERIFIED_MATCH； |
| 沒有把其他宿主角材算入 F1 | [] | [] | 相符 | VERIFIED_MATCH；承接集合依衍生宿主身分判定；同平面或同尺寸不建立宿主關係。 |
| 政策候選角材支數 | 95 | 0 | 不符／阻擋 | PRODUCT_CAPABILITY_GAP；95 支是有兩段 R43 不足的政策構造；App 一般入口未生成此候選，0 支是阻擋不符。 |
| 角材逐支長度 multiset mm | [375,375,375,375,375,375,375,375,400,400,400,400,400,400,400,400,400,400,400,400,400,400,409,409,409,409,409,426,426,426,426,426,426,426,426,4… | [] | 不符／阻擋 | PRODUCT_CAPABILITY_GAP； |
| 料單角材總長 mm | 102904 | 0 | 不符／阻擋 | PRODUCT_CAPABILITY_GAP； |
| 可見料單支數與原生已放置件一致 | 0 | 0 | 相符 | VERIFIED_MATCH；顯示 0 支符合空 World；不等於已完成 F1 料單。 |
| 空骨架的 R43 讀值 | True | True | 相符 | VERIFIED_MATCH；只驗目前空角材集合的承接讀值；不能拿來比政策候選兩段不足。 |
| 政策 A 候選未達完整 R43 承接 | [{"axis":"v","centerMm":1831,"sourceSeamIndex":0,"rangeMm":[2727,2737],"negativeMm":0,"positiveMm":0,"supported":false},{"axis":"v","centerMm"… | {"appTimberCount":0,"appInsufficientSegmentCount":23} | 未可比／阻擋 | ORACLE_SUCCESS_ASSUMPTION_REJECTED；R43 條文明確：兩段不足；D44 允許合法紅燈試排保存。若把 95 支政策構造當成必然全承接合格解，是成功假設錯誤，本 oracle 已拒絕該假設而保留 95 支。這不是條文缺口或公理邏輯矛盾。App 未生成同一候選，兩種狀態不可直接比較。 |
| 一般料單轉裁切入口 | 可用正式角材建立需求 | {"status":"entry-blocked","reason":"此料單沒有正式角材，無法建立裁切需求。","newStockCount":null,"settings":"not reached"} | 不符／阻擋 | PRODUCT_CAPABILITY_GAP；實際原因是 SCOPE_EMPTY／沒有正式角材；尚未進入裁切設定或執行採購計算。 |
| 裁切與採購量 | {"status":"INCOMPLETE","diagnostics":[{"code":"MISSING_INPUT","fields":["stockLengthMm","kerfMm","allowanceMm","endTrimMm","minKeepMm","declar… | {"status":"entry-blocked","reason":"此料單沒有正式角材，無法建立裁切需求。","newStockCount":null,"settings":"not reached"} | 未可比／阻擋 | MISSING_USER_INPUT；oracle 缺 S、k、a、e、r_min、明示餘料六欄。App 本次先被空料單阻擋，未驗證 MISSING_SETTING；null 不是 0 或完整相符。 |
| .gcanvas 檔案存在 | True | True | 相符 | EVIDENCE_INTEGRITY； |
| .gcanvas 雜湊 | bf5f9c0aac82e196919b26ab092c0608d910d051834aec6e082ea99d520d4fa7 | bf5f9c0aac82e196919b26ab092c0608d910d051834aec6e082ea99d520d4fa7 | 相符 | EVIDENCE_INTEGRITY； |
| 另存 World 與最後 App 觀測逐字相同 | True | True | 相符 | SAVE_ROUNDTRIP； |
| 冷重開使用全新服務／瀏覽器 | [true,true] | [true,true] | 相符 | REOPEN_EVIDENCE； |
| 開檔前新服務沒有場景定義 | [] | [] | 相符 | REOPEN_EVIDENCE； |
| 冷重開原生 session 與原建模服務不同 | True | True | 相符 | REOPEN_EVIDENCE； |
| sessionChanged 自述與 session 原值相符 | True | True | 相符 | REOPEN_EVIDENCE； |
| 冷重開 World 與另存前逐字相同 | True | True | 相符 | SAVE_ROUNDTRIP； |
| 冷重開 World 與 .gcanvas 內檔逐字相同 | True | True | 相符 | SAVE_ROUNDTRIP； |
| 冷重開重新求值的完成面／鋪排／宿主／格網相同 | True | True | 相符 | SAVE_ROUNDTRIP； |
| 重開自述布林與原文獨立比對一致 | [true,true] | [true,true] | 相符 | REOPEN_EVIDENCE； |
| 已記錄步驟截圖都存在 | [] | [] | 相符 | EVIDENCE_INTEGRITY； |

### 逐張面材

| signed (i,j) | oracle whole／分片／面積 mm² | App whole／分片／面積 mm² | key／分片幾何 | 判定 |
|---|---|---|---|---|
| [0,0] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [0,1] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [0,2] | cut／1／1039440 | cut／1／1039440 | True／True／True | 相符 |
| [1,0] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [1,1] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [1,2] | cut／1／1039440 | cut／1／1039440 | True／True／True | 相符 |
| [2,0] | cut／1／1514450 | cut／1／1514450 | True／True／True | 相符 |
| [2,1] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [2,2] | cut／1／1039440 | cut／1／1039440 | True／True／True | 相符 |
| [3,0] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [3,1] | cut／1／1365958 | cut／1／1365958 | True／True／True | 相符 |
| [3,2] | cut／1／510064 | cut／1／510064 | True／True／True | 相符 |
| [4,0] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [4,1] | cut／1／1068720 | cut／1／1068720 | True／True／True | 相符 |
| [5,0] | cut／1／759450 | cut／1／759450 | True／True／True | 相符 |
| [5,1] | cut／1／484720 | cut／1／484720 | True／True／True | 相符 |

### 角材長度分組

| 完成長 L（mm） | oracle 支數 | App 可對應支數 |
|---:|---:|---:|
| 375 | 8 | 0 |
| 400 | 14 | 0 |
| 409 | 5 | 0 |
| 426 | 13 | 0 |
| 876 | 13 | 0 |
| 890 | 29 | 0 |
| 1773 | 1 | 0 |
| 2236 | 1 | 0 |
| 2946 | 3 | 0 |
| 3200 | 1 | 0 |
| 4746 | 6 | 0 |
| 5000 | 1 | 0 |

逐支足跡、角色、priority 與缺件狀態列在 `timber-comparison.csv`，沒有用空表取代 95 支期望。

## 390 px

走查狀態：`blocked-framing-and-missing-procurement-inputs`；使用觀測：`observation`。

| 項目 | oracle／必要條件 | App 實際值 | 判定 | 分類與理由 |
|---|---|---|---|---|
| 實跑寬度 | 390 | 390 | 相符 | VERIFIED_MATCH； |
| Rejected F1 reads do not write scene or history | True | True | 相符 | WALK_ASSERTION； |
| Downloaded world.scene equals the UI-built scene | True | True | 相符 | WALK_ASSERTION； |
| Cold reopen preserves complete world.scene | True | True | 相符 | WALK_ASSERTION； |
| Cold reopen recomputes identical finish/fill/host/grid state | True | True | 相符 | WALK_ASSERTION； |
| F1 外環（循環／反向等價） | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | 相符 | VERIFIED_MATCH； |
| 柱孔（環次序／起點／方向不影響） | [[[2300,1300],[2700,1300],[2700,1700],[2300,1700]]] | [[[2700,1700],[2300,1700],[2300,1300],[2700,1300]]] | 相符 | VERIFIED_MATCH； |
| 實際模板來源 read 版本集合 | [1,2,7] | [1,2,7] | 相符 | NATIVE_READ_EVIDENCE； |
| scenario／正式 World／PF 的孔數一致 | {"scenario":1,"worldScene":1,"panelFillState":1} | {"scenario":1,"worldScene":1,"panelFillState":1} | 相符 | VERIFIED_MATCH； |
| flat-ceiling/2 read HTTP／契約 | [200,true,"framing-template-read/2","framing-template-read-result/2"] | [200,true,"framing-template-read/2","framing-template-read-result/2"] | 相符 | NATIVE_READ_EVIDENCE； |
| flat-ceiling/2 read 來源 boundaryId | [1,1] | [1,1] | 相符 | VERIFIED_MATCH； |
| flat-ceiling/2 read 外環與正式 World／PF 一致 | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | 相符 | VERIFIED_MATCH；原始 HTTP 回覆 native-ui-responses.json 第 2 筆（從 0 起算）。 |
| flat-ceiling/2 read 孔數與正式 World／PF 一致 | 1 | 0 | 不符／須查 | PRODUCT_DEFECT_CANDIDATE；同次 scenario／World／PF 孔數為 {'scenario': 1, 'worldScene': 1, 'panelFillState': 1}；原始 read source.holes=0。根因未確認；bridge L118 讀 surface->hole_count，不是字面硬編 0。不能以已知 FT_READ_CONTRACT 阻擋遮蔽來源資料不一致。 |
| flat-ceiling/2 尚未調用生成器 | 0 | 0 | 相符 | VERIFIED_MATCH；來源 read 的資料不符出現在生成之前；沒有 95 支 App 候選可供生成結果核對。 |
| flat-ceiling/1 read HTTP／契約 | [200,true,"framing-template-read/1","framing-template-read-result/1"] | [200,true,"framing-template-read/1","framing-template-read-result/1"] | 相符 | NATIVE_READ_EVIDENCE； |
| flat-ceiling/1 read 來源 boundaryId | [1,1] | [1,1] | 相符 | VERIFIED_MATCH； |
| flat-ceiling/1 read 外環與正式 World／PF 一致 | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | 相符 | VERIFIED_MATCH；原始 HTTP 回覆 native-ui-responses.json 第 3 筆（從 0 起算）。 |
| flat-ceiling/1 read 孔數與正式 World／PF 一致 | 1 | 0 | 不符／須查 | PRODUCT_DEFECT_CANDIDATE；同次 scenario／World／PF 孔數為 {'scenario': 1, 'worldScene': 1, 'panelFillState': 1}；原始 read source.holes=0。根因未確認；bridge L118 讀 surface->hole_count，不是字面硬編 0。不能以已知 FT_READ_CONTRACT 阻擋遮蔽來源資料不一致。 |
| flat-ceiling/1 尚未調用生成器 | 0 | 0 | 相符 | VERIFIED_MATCH；來源 read 的資料不符出現在生成之前；沒有 95 支 App 候選可供生成結果核對。 |
| flat-ceiling/7 read HTTP／契約 | [200,true,"framing-template-read/7","framing-template-read-result/7"] | [200,true,"framing-template-read/7","framing-template-read-result/7"] | 相符 | NATIVE_READ_EVIDENCE； |
| flat-ceiling/7 read 來源 boundaryId | [1,1] | [1,1] | 相符 | VERIFIED_MATCH； |
| flat-ceiling/7 read 外環與正式 World／PF 一致 | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | [[0,0],[5000,0],[5000,3000],[3200,3000],[3200,4800],[0,4800]] | 相符 | VERIFIED_MATCH；原始 HTTP 回覆 native-ui-responses.json 第 4 筆（從 0 起算）。 |
| flat-ceiling/7 read 孔數與正式 World／PF 一致 | 1 | 0 | 不符／須查 | PRODUCT_DEFECT_CANDIDATE；同次 scenario／World／PF 孔數為 {'scenario': 1, 'worldScene': 1, 'panelFillState': 1}；原始 read source.holes=0。根因未確認；bridge L118 讀 surface->hole_count，不是字面硬編 0。不能以已知 FT_READ_CONTRACT 阻擋遮蔽來源資料不一致。 |
| flat-ceiling/7 尚未調用生成器 | 0 | 0 | 相符 | VERIFIED_MATCH；來源 read 的資料不符出現在生成之前；沒有 95 支 App 候選可供生成結果核對。 |
| 來源有效平面 mm² | 20600000 | 20600000 | 相符 | VERIFIED_MATCH； |
| 完成高 mm | 2361 | 2361 | 相符 | VERIFIED_MATCH； |
| 完成面框架／結構側 | {"origin":[0,0,2361],"U":"+X","V":"+Y","N":"+Z","side":1} | {"U":"+X","V":"+Y","N":"+Z","origin":[0,0,2361],"side":1} | 相符 | VERIFIED_MATCH； |
| B1 真實輸入的 XY／Z 區間 | {"xy":[0,1350,5000,1650],"z":[2400,2800]} | {"xy":[0,1350,5000,1650],"z":[2400,2800]} | 相符 | VERIFIED_MATCH； |
| 完成面明選 B1 | ["b1"] | ["b1"] | 相符 | VERIFIED_MATCH； |
| B1 與兩層開區間相交 | [false,false] | [false,false] | 相符 | VERIFIED_MATCH； |
| 衍生宿主起高 mm | 2367 | 2367 | 相符 | VERIFIED_MATCH； |
| 衍生宿主角材高 mm | 33 | 33 | 相符 | VERIFIED_MATCH； |
| 衍生宿主未暗扣樑／填柱孔 | True | True | 相符 | VERIFIED_MATCH； |
| 面材寬／長／厚 mm | [915,1830,6] | [915,1830,6] | 相符 | VERIFIED_MATCH； |
| 鋪排方向／起點／縫寬／模式 | {"lengthAlong":"v","origin":[0,0],"gap":2,"pattern":"straight"} | {"lengthAlong":"v","origin":[0,0],"gap":2,"pattern":"straight"} | 相符 | VERIFIED_MATCH； |
| X 參數的精確值 mm | 8 | 8 | 相符 | VERIFIED_MATCH； |
| 面材 tileCount | 16 | 16 | 相符 | VERIFIED_MATCH； |
| 面材 fragmentCount | 16 | 16 | 相符 | VERIFIED_MATCH； |
| 面材 wholeCount | 7 | 7 | 相符 | VERIFIED_MATCH； |
| 面材 cutCount | 9 | 9 | 相符 | VERIFIED_MATCH； |
| 所有來源板 signed (i,j) | [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2],[2,0],[2,1],[2,2],[3,0],[3,1],[3,2],[4,0],[4,1],[5,0],[5,1]] | [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2],[2,0],[2,1],[2,2],[3,0],[3,1],[3,2],[4,0],[4,1],[5,0],[5,1]] | 相符 | VERIFIED_MATCH； |
| 逐張 key／本體／whole／分片數／面積 | 16 | 16 | 相符 | VERIFIED_MATCH； |
| 全部板本體 mm² | 20542832 | 20542832 | 相符 | VERIFIED_MATCH； |
| 有效面減板本體的縫面積 mm² | 57168 | 57168 | 相符 | VERIFIED_MATCH； |
| 沒有把其他宿主角材算入 F1 | [] | [] | 相符 | VERIFIED_MATCH；承接集合依衍生宿主身分判定；同平面或同尺寸不建立宿主關係。 |
| 政策候選角材支數 | 95 | 0 | 不符／阻擋 | PRODUCT_CAPABILITY_GAP；95 支是有兩段 R43 不足的政策構造；App 一般入口未生成此候選，0 支是阻擋不符。 |
| 角材逐支長度 multiset mm | [375,375,375,375,375,375,375,375,400,400,400,400,400,400,400,400,400,400,400,400,400,400,409,409,409,409,409,426,426,426,426,426,426,426,426,4… | [] | 不符／阻擋 | PRODUCT_CAPABILITY_GAP； |
| 料單角材總長 mm | 102904 | 0 | 不符／阻擋 | PRODUCT_CAPABILITY_GAP； |
| 可見料單支數與原生已放置件一致 | 0 | 0 | 相符 | VERIFIED_MATCH；顯示 0 支符合空 World；不等於已完成 F1 料單。 |
| 空骨架的 R43 讀值 | True | True | 相符 | VERIFIED_MATCH；只驗目前空角材集合的承接讀值；不能拿來比政策候選兩段不足。 |
| 政策 A 候選未達完整 R43 承接 | [{"axis":"v","centerMm":1831,"sourceSeamIndex":0,"rangeMm":[2727,2737],"negativeMm":0,"positiveMm":0,"supported":false},{"axis":"v","centerMm"… | {"appTimberCount":0,"appInsufficientSegmentCount":23} | 未可比／阻擋 | ORACLE_SUCCESS_ASSUMPTION_REJECTED；R43 條文明確：兩段不足；D44 允許合法紅燈試排保存。若把 95 支政策構造當成必然全承接合格解，是成功假設錯誤，本 oracle 已拒絕該假設而保留 95 支。這不是條文缺口或公理邏輯矛盾。App 未生成同一候選，兩種狀態不可直接比較。 |
| 一般料單轉裁切入口 | 可用正式角材建立需求 | {"status":"entry-blocked","reason":"此料單沒有正式角材，無法建立裁切需求。","newStockCount":null,"settings":"not reached"} | 不符／阻擋 | PRODUCT_CAPABILITY_GAP；實際原因是 SCOPE_EMPTY／沒有正式角材；尚未進入裁切設定或執行採購計算。 |
| 裁切與採購量 | {"status":"INCOMPLETE","diagnostics":[{"code":"MISSING_INPUT","fields":["stockLengthMm","kerfMm","allowanceMm","endTrimMm","minKeepMm","declar… | {"status":"entry-blocked","reason":"此料單沒有正式角材，無法建立裁切需求。","newStockCount":null,"settings":"not reached"} | 未可比／阻擋 | MISSING_USER_INPUT；oracle 缺 S、k、a、e、r_min、明示餘料六欄。App 本次先被空料單阻擋，未驗證 MISSING_SETTING；null 不是 0 或完整相符。 |
| .gcanvas 檔案存在 | True | True | 相符 | EVIDENCE_INTEGRITY； |
| .gcanvas 雜湊 | bd1958d0d3dea3ef6b86da7099f16fbe559bdb63b0b12036158563e401d05f28 | bd1958d0d3dea3ef6b86da7099f16fbe559bdb63b0b12036158563e401d05f28 | 相符 | EVIDENCE_INTEGRITY； |
| 另存 World 與最後 App 觀測逐字相同 | True | True | 相符 | SAVE_ROUNDTRIP； |
| 冷重開使用全新服務／瀏覽器 | [true,true] | [true,true] | 相符 | REOPEN_EVIDENCE； |
| 開檔前新服務沒有場景定義 | [] | [] | 相符 | REOPEN_EVIDENCE； |
| 冷重開原生 session 與原建模服務不同 | True | True | 相符 | REOPEN_EVIDENCE； |
| sessionChanged 自述與 session 原值相符 | True | True | 相符 | REOPEN_EVIDENCE； |
| 冷重開 World 與另存前逐字相同 | True | True | 相符 | SAVE_ROUNDTRIP； |
| 冷重開 World 與 .gcanvas 內檔逐字相同 | True | True | 相符 | SAVE_ROUNDTRIP； |
| 冷重開重新求值的完成面／鋪排／宿主／格網相同 | True | True | 相符 | SAVE_ROUNDTRIP； |
| 重開自述布林與原文獨立比對一致 | [true,true] | [true,true] | 相符 | REOPEN_EVIDENCE； |
| 已記錄步驟截圖都存在 | [] | [] | 相符 | EVIDENCE_INTEGRITY； |

### 逐張面材

| signed (i,j) | oracle whole／分片／面積 mm² | App whole／分片／面積 mm² | key／分片幾何 | 判定 |
|---|---|---|---|---|
| [0,0] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [0,1] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [0,2] | cut／1／1039440 | cut／1／1039440 | True／True／True | 相符 |
| [1,0] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [1,1] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [1,2] | cut／1／1039440 | cut／1／1039440 | True／True／True | 相符 |
| [2,0] | cut／1／1514450 | cut／1／1514450 | True／True／True | 相符 |
| [2,1] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [2,2] | cut／1／1039440 | cut／1／1039440 | True／True／True | 相符 |
| [3,0] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [3,1] | cut／1／1365958 | cut／1／1365958 | True／True／True | 相符 |
| [3,2] | cut／1／510064 | cut／1／510064 | True／True／True | 相符 |
| [4,0] | whole／1／1674450 | whole／1／1674450 | True／True／True | 相符 |
| [4,1] | cut／1／1068720 | cut／1／1068720 | True／True／True | 相符 |
| [5,0] | cut／1／759450 | cut／1／759450 | True／True／True | 相符 |
| [5,1] | cut／1／484720 | cut／1／484720 | True／True／True | 相符 |

### 角材長度分組

| 完成長 L（mm） | oracle 支數 | App 可對應支數 |
|---:|---:|---:|
| 375 | 8 | 0 |
| 400 | 14 | 0 |
| 409 | 5 | 0 |
| 426 | 13 | 0 |
| 876 | 13 | 0 |
| 890 | 29 | 0 |
| 1773 | 1 | 0 |
| 2236 | 1 | 0 |
| 2946 | 3 | 0 |
| 3200 | 1 | 0 |
| 4746 | 6 | 0 |
| 5000 | 1 | 0 |

逐支足跡、角色、priority 與缺件狀態列在 `timber-comparison.csv`，沒有用空表取代 95 支期望。

## 判定界線

- `PRODUCT_CAPABILITY_GAP`：一般入口確實拒絕 F1，無可確認候選；屬產品可用範圍缺口，不以修改 oracle 解決。
- `ORACLE_SUCCESS_ASSUMPTION_REJECTED`：政策 A 的 95 支構造有兩段明確的 R43 不足。若假定政策構造必然全承接合格，是 oracle 的成功假設錯誤；本版保留 95 支與不足見證，拒絕該假設。條文並無缺口或邏輯矛盾，D44 也明確允許合法紅燈試排保存。後續可在既有規則內另驗排法或釐清預期，不能改 X 或新增豁免迎合結果。
- `MISSING_USER_INPUT`：oracle 的採購六欄沒有來源。App 實際先因沒有正式角材而遇到 SCOPE_EMPTY，未進設定表，也未驗 MISSING_SETTING；這不是 0 購入量或產品採購算法錯誤的證據。
- `PRODUCT_DEFECT_CANDIDATE`：固定來源幾何／排板的已計算期望與 App 實值不同，須逐項查產品或 oracle 假設；程式不調整期望迎合。
- `RUNNER_ERROR`、`OBSERVATION_SCHEMA_ERROR`、`EVIDENCE_INTEGRITY`：執行器或證據不足，不能拿來判產品通過。

本次是雲端實際 App 走查，不是使用者驗收；不能據此寫 L5。
