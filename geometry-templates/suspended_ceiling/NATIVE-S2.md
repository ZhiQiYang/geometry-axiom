# R15 程式級第二模板驗證 S2：明架主副架與幾何跨度料單

## 結論、版本與範圍

這片以未改的公開 C K，走通「程式明示選定閉矩形 → 依顯式研究配方排主副架 → 輸出逐件明細與協調跨度料單」。**本片實讀的 pure K 路徑沒有發現仍寫死木工政策的反例；下方九項是已隔離在 W/H 的木工接點，不是九個核心 bug。**

- 基底：main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。
- 分支：`codex/r15-second-template-s2-20261209`。
- 遠端 T commit：`d48dd69a3eb64718bc31792c02c2db1eb8120bc6`；P commit：`fbaf5bb56d054dee0dccaa7dae9aba9d878b430c`。原執行的本機 T/P 與遠端逐 tree 相同，映射及未改寫的原收據見證據索引。
- 交付層級：原生／測試片 L2（[草稿 PR #576](https://github.com/ZhiQiYang/geometry-axiom/pull/576)）；R15 既有分層與守門 L3 不因本片升級。此內部架構片沒有新增 App 操作路徑，不宣稱 L4／L5。
- `公理層.md`、全部 70 個正式登錄 K 來源、既有木工模板、宿主、UI 與木工／既有產品測試及夾具保持 bytes 原樣。`geometry-core/domain-decoupling/` 只新增兩份 **W 層來源登錄**，不是更改 K 實作。共用 `test_unittest_runner.py` 僅精確登錄本片兩套的所有權、計數與正式量測成本；原歷史集合、等式和測試方法數保留。

完整原件在 [tests/evidence/r15-second-template-s2](../../tests/evidence/r15-second-template-s2/README.md)。正式 CI 狀態以本分支 PR 的當前 head 為準；本機原始執行與正式 census／成本／freshness 分開記錄，作者不自批可合併。

## 1. 來源現況與承接方式

| 來源 | 本輪查到的現況 | S2 怎麼承接 |
|---|---|---|
| [#248 設計](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-6436062033)與[A 先行決策](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-6436164401) | A 已決：固定木工解耦與程式級第二模板；公開第二產品 B 未採納。 | 使用原生 API，不新增 UI、公開 scene 命令、保存物件、外掛開關或能力宣告。 |
| [18-12 逐條盤點](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-7338659890)與[總索引](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-7338898645) | 228 條清冊、110 條混合分析聯集；正式 scope 216 條，12 條未明列。這是分類／呈閱，不是條文已改或產品已搬。 | 保留原條號與 K/W/H/M 責任，不把分析稿當作額外施工規範。 |
| [#489](https://github.com/ZhiQiYang/geometry-axiom/pull/489)，head `1cedf401e170a75422fda28275ab1e838dd2d922` | 仍 open／draft、未合併；將 W 中的中性支承 helper 抽往 K。讀回 [Geometry run 46255767872](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46255767872)，native 3/6 紅在 `test_kernel_has_no_changes_against_the_fixed_integration_base`，完整 coverage 隨之紅。 | 這片不需那組尚未合併 API，也不把更新 K tree pin 當作解法。只用 main 現有 geometry/grid API。 |
| [#502](https://github.com/ZhiQiYang/geometry-axiom/pull/502)，head `89c8d07b973ef11c5c8a25841d78d072bba24095` | 仍 open／draft、未合併；已有 Python oracle＋獨立 checker＋真 K 求值，C 僅轉接格線。讀回 [Geometry run 46216154814](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46216154814)，native 5/6 紅在 `test_workspace_historical_budget`／`R396_NEW_SUITES_HAVE_IND`。 | 精確原件另在 main K 上重跑 14/14 綠；不重寫其 Python oracle，也不將舊成本／證據收據搬來續綠。新片在同一模板目錄加入 `native.[ch]`，未依賴 #502 未合併程式碼。 |

#502 的 600／1200、理想截面與吊點值是合成研究 profile，不是已核可現場標準。S2 只承接主副架的幾何協調意義；新原生 API 的間距、第一條位置、主向與主架週期全部由呼叫者明示。

## 2. 原生契約與實作

入口是 [native.h](native.h) 的 `sc_layout(face, rules, out, diagnostic)`。呼叫者先選定一個面，供入 `GeoRegionView`、右手 `GeoFrame`，以及分別帶 kind／owner／id／revision 的面來源和配方來源；沒有名稱比對或尺寸相等自動歸併。

| 輸入／輸出 | 明確行為 |
|---|---|
| 選定面 | K 驗正交閉區域與框架；此研究配方只接受無孔矩形，凹面／孔明確回 `REGION_SCOPE`。這是本模板能力限制，並非 K 不會處理孔或凹形。 |
| 配方 | `main_axis`、`module_across`、`module_along`、`first_across`、`first_along`、`main_every` 均必填。offset 從低側邊量起，必須在 `(0,module]`；第一條跨向線及之後每隔 `main_every` 條為主架。 |
| 格線與裁切 | 直接呼叫 K 的 `geo_lattice_window`、`geo_loop_clip_line`；模板只選角色、在相鄰連接軸間組成副架，沒有第二套週期／裁切算法。 |
| 周邊 | 固定研究配方包括四筆 perimeter 協調構件，會列入跨度表；它們不表示 RC 固定、收邊料號、接頭或承載能力已確認。 |
| 逐件輸出 | 每件有角色、K 格線索引、分段序、局部／世界端點、跨度、兩端連接的成員索引；周邊另保留原輸入環的邊索引。`geo_frame_point` 負責世界映射。 |
| 料單 | 依角色與協調跨度分組，保留 count、各組總跨度及全場總跨度。個別成員仍完整保留，不因分組而合併身分。**幾何段數不是商品支數；跨度不是裁切料長或採購量。** |
| 有限範圍 | 每向最多 64 條內部格線、完整結果最多 512 段。超限明確拒絕，不抽樣、不截短成功、不提高 K 上限。 |
| 失敗／快照 | 失敗不改 `out` bytes；成功一次替換本地結果，保留面／規則的來源、revision 與值副本。這不等於 K3 持久化、來源圖重驗或正式 World 候選交易。 |

核心編譯閉包只有 `types.h`、`geometry.h/.c`、`grid.h/.c` 五檔。隔離測試實體只複製這五檔、新模板兩檔與 test harness；木工模板、宿主、既有產品 binary 都不在樹內。刻意漏掉 `grid.o` 會出現 `geo_lattice_window` 的真 linker 錯誤；該項僅證明依賴，不算語意突變捕獲。

### 七個獨立手算案例

所有尺寸單位都是 mm，表內段數含四筆周邊。完整每段端點、角色與支承關係由測試中的獨立 Python oracle 推導；oracle 不匯入 K、模板或 App。手算總量再另核 oracle，避免只做生成器自己對自己。

| 案例 | 面與明示排法 | 周邊／主架／橫副架／短副架段數 | 四類總跨度 | 全場合計 |
|---|---|---|---|---|
| A | 3600×2400；600×600；first 600/600；every 2；主向 V | 4／3／12／8 | 12000／7200／10800／4800 | 27 段，34800 |
| B | 3600×2400；1200×600；first 1200/600；every 1；V | 4／2／9／0 | 12000／4800／10800／0 | 15 段，27600 |
| C | 2501×1901；其餘同 B；含 101 mm 邊段 | 4／2／9／0 | 8804／3802／7503／0 | 15 段，20109 |
| D | 同 A，local min=(-300,500)，世界原點(130,-70,2400)，框架旋轉90° | 4／3／12／8 | 同 A；所有世界端點獨立比對 | 27 段，34800 |
| E | 2800×2100；700×350；first 350/350；every 2；V | 4／2／15／12 | 9800／4200／14000／4200 | 33 段，32200 |
| F | 900×700；600×600；first 300/300；every 2；V | 4／1／2／0 | 3200／700／900／0 | 7 段，4800 |
| G | 同 A 的尺寸與間距，主向改 U | 4／2／15／6 | 12000／7200／12000／3600 | 27 段，34800 |

A 的料單明細是：周邊 2400×2、3600×2；主架 2400×3；橫副架 600×6、1200×6；短副架 600×8。它是研究配置的幾何跨度表，無商品定尺、鋸縫、接頭扣除或吊件。

### T → P 與負控制

| 驗證 | 原始結果 |
|---|---|
| 原生 T | 18 個方法中，獨立手算案例核對通過；另外 17 個方法共 43 筆 failure 記錄（33 筆 subtest、10 筆方法層級）為 `R15_NATIVE_TEMPLATE_MISSING`。exit 1；不是 import／setup／compile error。 |
| 方向守門 T | 8 項中 5 綠、3 個具名 `R15_SECOND_TEMPLATE_W_REGISTRATION` 紅。既有 scanner 本來可守住任一 W，T 紅的是本片 provider 與登錄尚未存在。 |
| 原生 P | 同一份 18 個方法全部通過，0 skip。逐件核對完整座標、跨度、角色、來源與 BOM，另驗範圍／容量／原子拒絕、原環邊索引及重算後舊值不變。 |
| 方向守門 P | 同一份 8 項全部通過，0 skip。70 個 K 來源逐 bytes 複製後全量基準掃描；負控制分別注入 `geometry.c`、`geometry.h`、`canonical.py`、`interval-allocation.js` 四個入口，覆蓋真木工／rectangular／明架 C header、Python／JavaScript 與未知第三域，未登錄來源也被擋。不是對 70 檔逐一注入。 |
| 三個原生語意撤回 | `main_every` 硬寫 2、世界 x 偏 1 mm、BOM 總跨度偏 1 mm：均 0／1／0。九個 phase 的編譯、連結與 client 全正常 exit 0，僅既有完整 oracle 在突變 phase 產生普通 AssertionError。 |
| 架構掃描 | 原 `architecture_contract.py` 全產品掃描 `ok=true`、diagnostics=[]；原 scanner 205 項單元驗證亦通過。未修改 scanner 或方向表。 |
| 舊測試基準與 P 回歸 | main 與最終 P 的原 runner 各跑相同30套344項，全綠、0 skip；20套明名木工240項、rectangular三套24項、其餘來源／域／保存80項。P 的重建、鎖阻擋與補跑原件均保留；30份有效 P 報告仍為局部 `acceptance=false`。 |
| #502 精確原件 | 六檔 Git blob SHA 逐一匹配後，原14項在 main 的未改 K 上全部通過。它仍是獨立的上游研究原件，不將其未合併程式當成本分支已擁有。 |

局部獨立審稿還有 ASan＋UBSan 的960組研究輸入：288成功、672容量等明確拒絕，皆驗支承、世界座標、BOM及拒絕不改結果；另兩個大數邊界。這是當時 P 草稿的局部審查，不替代正式 suite／CI；LeakSanitizer 因 ptrace 環境不可用而未驗。

兩個新 suite 最初由原工具登錄為 `pending-ci-census`；保留原 aggregate 因 `R386_NATIVE_EXACT_EXPECTED` 拒絕的原件。其後正式工作流程在遠端 P 真跑，由原 `import_ci_cost` 校驗官方 run/job/checkout/artifact 原件、ZIP digest、source binding，生成 census 與成本；沒有手填 expected、修改測量秒數或改 golden。

| 正式工作流程 | 結果 | 收據用途 |
|---|---|---|
| [依賴守門量測 48031438572](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48031438572) | 8/8；0 fail/skip；1.9022598266601562秒 | 原 census 為8；規劃上界10000ms是明示餘裕，不是實測耗時。 |
| [原生 oracle 量測 48031570251](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48031570251) | 18/18；0 fail/skip；0.5229096412658691秒 | 原 census 為18；規劃上界5000ms。 |
| [Architecture evidence 48031133910](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48031133910) | success；原完整架構命令通過 | 不可變 bundle 原樣新增採入，原 `evidence_architecture.py check` exit0；固定歷史三檔不動。 |
| [完整 Mutation evidence 48034578420](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48034578420) | 七個分片與原 aggregate verify 全部 success；152 ID／149 active | 原完整帳本為143 killed、1 crashed、5 equivalent、3 retired；stale／blocked／unrun／invalid／survived全0。原執行核驗 binary bytes，採入後原 freshness 入口亦通過。 |

兩份量測仍標 `acceptance=false`，不代表完整十二片驗收。採入後，原共用歷史預算測試在 R396 對兩個未列名稱產生普通斷言紅；只加本片兩套的精確 name/order/count/cost 後，同一測試轉綠，歷史集合與等式不變。未知第三套即使有同名正成本，在已驗證 timing_profile 的 checkpoint 之後仍被原 R396 普通斷言擋住（0/1/0）。這是守門擴充，沒有放寬木工測試。

新增根層測試改變 bridge mutation 的 oracle 閉包，因此已用來源凍結 head `725ba1c7621fae67cf10c535ff1550dba11ad5fa` 真跑上述完整 Mutation 工作流程。官方 artifact `16158342803` 的 ZIP digest 逐 bytes 相符；在程式／oracle／工具輸入相同的 `499d0c6af98f4998a04889106cf4bcef1d8a18fd` 上，原 `adopt`、`check`、`materialize`、`mutate --check` 四個入口皆 exit0，152 筆 strict 通過。採入保留74筆有效舊引用、更新78筆過期引用，只新增158份不可變 store 原件，沒有替換或刪除既有原件；固定 `tests/mutants_results.json` seed 在物化檢查後逐 bytes 還原。

原 CI 的 `origin_binary_bytes_verified=true` 與本次採入的 `binary_bytes_reverified=false` 分開保留：前者是真執行時的二進位核驗，後者是本次來源／收據新鮮度核對，沒有宣稱在採入環境又重跑一次二進位。官方 API、digest、命令、輸出、來源同一性與158檔差異清單見[最後補證封存](../../tests/evidence/r15-second-template-s2-final/README.md)。首輪 F 的 native 在物化步驟被78筆 stale 擋住的原 logs 亦保留；整張 PR 的 freshness／十二片／browser 仍以當前 head 的正式 CI 判斷，不能將單套量測或完整 Mutation 綠燈改稱完整整合 CI 綠燈。

重跑本片測試：

```sh
python -B tests/test_r15_suspended_ceiling_native.py -v
python -B tests/test_r15_second_template_direction.py -v
python -B tests/architecture_contract.py --root . --manifest geometry-core/domain-decoupling/product-architecture.json
```

下面的條文與接點行號固定於 main；計數前一律 CRLF→LF。公理 LF SHA-256：`480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd`。

## 3. 最重要的產出：本片遇到的木工假設與分層現況

下表的「遇到」指本片選擇原生實作路徑時實際檢查的介面／程式，不表示第二模板已調用。**A1–A9 不是現存 K 違規清單**；它們是有具體行號的木工假設紀錄，並標出已在 W/H 的事實。若之後發現 K 直接引用任一模板，應新增獨立 K 違規列，不得以 H 裝配的例外放過。

| ID | 檔案與 LF 行號（固定 main） | 假設／會造成的誤用 | 對應條文 | 現在在哪一層、是否已隔離 | 該怎麼搬／本片處理 |
|---|---|---|---|---|---|
| A1 | `geometry-templates/woodworking/native/boundary_policy.c:2–4`；`boundary_policy.h:8–15` | 沒寫邊屬性時全部 FIXED，並帶木工空間分類。明架選中的閉面若借這個 constructor，就會帶入 RC／固定邊的產品含義。 | D3(W) `:111–113`、I3(K/W) `:1240–1244`；分層 `:69,73` | **已在 W**；K `GeoRegionView` 不含 fixity。 | 規則留 W；第二模板傳中性區域，若要端部支承方式由自己的明示研究規格給定，缺現場規則則列待提供。 |
| A2 | `geometry-templates/woodworking/native/members.c:66–103`，尤其 `:77–82,94–96`；`members.h:22–27` | 角材只收 A/B，自動跨距，禁止明示料長；角色 boundary／primary／secondary／custom 決定 cut priority。 | D7(W) `:233–246`、D15 `:412–427`；K 掃掠 `:229` | **已在 W**；不能把 wood member 當 K 的通用梁型別。 | 規則留 W；明架提供自身角色與顯式配方，本片只輸出幾何協調線段，尚無型材截面；不要新增鋼架 enum 到 K 或擴充 `WoodMember`。 |
| A3 | `geometry-templates/woodworking/native/contacts.c:38–88` | 只有 boundary 可頂到外輪廓 RC，側面阻擋由嚴格裁切優先決定，boundary 對 boundary 有例外。 | D15、I19 `:1442` 起、I20 `:1464–1467`、R6(K/W) `:2181` 起 | **已在 W**，屬木工接觸與端點接受政策。 | 留 W；明架在本片只保留連接軸協調端點，不採木工頂接裁料；真扣接、收邊端部扣除待規則。 |
| A4 | `geometry-templates/woodworking/native/member_reference.c:209` 起、`:306` 起、`:374` 起；H `current_geometry.c:6241–6256` | 主方向、一致角色、A0 接觸面與引用放材語意。若把 main/cross 對映成 wood primary/secondary，會連帶引進先有主向、邊材及木工放置條件。 | D7(W) `:239–246`、D17 `:451–456`、I20/I21 `:1464–1471` | **實質政策已在 W**，H 函式轉接；尚有 legacy timber 名稱不等於 K 政策。 | 留 W；新 provider 的沿軸選擇為顯式模板資料，直接用 K `GeoFrame`，不呼叫 `timber_place_*`。 |
| A5 | `geometry-templates/woodworking/native/engineering.c:142,219–231,272–281` | 材料種類僅 timber/panel，欄位 A/B/width/length，做法角色僅 boundary／primary／secondary。 | D26(K/W) `:589–600`、D27 `:604–609`、分層 `:71,73` | **已在 W**；版本化／typed key 的機制與材料 schema 的政策不同。 | schema 留 W；明架輸入自己的顯式研究規格；若日後接 K 來源圖，使用 typed、不透明來源，不能把顯示名稱當身分。 |
| A6 | `geometry-templates/woodworking/native/section_profile.c:6,165–177`；H `geometry-core/section_profiles.inc:1–6` | 固定矽酸鈣 6 mm、寬嚴格小於 915、板長 1830；斷面 member kind 只 timber/panel。直接改常數會改第一模板契約。 | D36(W)、D40 `:840–843`，尤其 `:843` 明禁通用全域預設 | **已在 W**；`geometry-core/section_profiles.inc` 是 H alias，不是 K 幾何。 | 留 W；T/L 可經公開 K 正交區域與拉伸，不借／放寬 D36 產品型別。原件 #502 已有這條實證路徑。 |
| A7 | `geometry-templates/woodworking/native/cut_list.c:4–46`；H `current_geometry.c:10485–10520` | 只收已 placed 的 `world->wood.timbers`，以 length/A/B/role 分組；輸出稱角材。這不能當任意領域的料單介面。 | D7(W)、D49 `:956–969`；分層 `:73,75,77` | **聚合已在 W，印表在 H**；不是 pure K 依賴木工。 | 保留既有輸出；新模板用自己的主／副架清單產生協調跨度料單。若未來需要共用報表容器，只能抽中性資料格式，不能把 wood 篩選／分組語意搬進 K。 |
| A8 | `geometry-templates/woodworking/native/panel_support.c:29–46,56–103`；H `geometry-core/panel_fill_support.inc:23–37` | 木工面材縫／同承載面的角材選取與 R43 承接判讀；模板中的通用聯集／覆蓋 helper 尚待 #489 抽出。`threshold` 是參數，本函式沒有藏 8 mm。 | D44(K/W) `:903–913`、R43(K/W) `:2620–2635`；分層 `:79` | **政策在 W；通用機制仍位於 W 是另一種未完成抽離**，不能倒寫成 K 內木工污染。 | S2 主副架與跨度料單不依賴它。若後續要共用精確支承寬度，應依 #489 把中性 helper 抽 K，參與者／警告／拒絕政策留模板；本片不改核心，也不複製該算法充當新 K。 |
| A9 | `geometry-templates/woodworking/native/flat_ceiling.h:15–18` | 既有 flat-ceiling/1 配方限定固定 RC 邊、木工 literal 尺寸、板材來源與門檻、完整木工候選；名稱叫天花不代表可套明架。 | 分層 `:73,75`；D3(W)、D7(W)、D41–D45 的木工流程 | **已在 W** 的特定產品 recipe。 | 保留；明架另有研究 provider，不把木工平頂配方的中間結果改標鋼架、不改既有 oracle。 |

### 被排除的誤報與真正限制

| ID | 實讀位置 | 判定 | 理由／後續 |
|---|---|---|---|
| N1 | `current_geometry.c:11–14`；`geometry-core/domain-decoupling/product-architecture.d/sources/current_geometry.c.json:4–7`；`geometry-app/native/woodworking_unity.inc` | **H 組裝，不是 K→W 違反方向** | manifest 明列 H；既有 native 主入口同時組裝 K/W/H 符合分層 `:77,79`。第二模板不能連這支含木工的舊 binary 來冒充獨立 K。 |
| N2 | `geometry-core/panel_layout_math.h:4–10`；其架構來源片段 `:4–7` | **H 相容別名，不是木工公式還在 K** | 函式只轉給 `geo_period_*`；是否日後整理舊名不影響 S2。 |
| N3 | `geometry-core/kernel/grid.c:150–154`；`grid.h:1–2,23–27` | **木工語境註解，不列政策違規** | D10a(K) `公理層.md:346` 本來就精確規定 body/gap、floor-half-gap 與嚴格終止公式。它接受明示 body/gap，沒有固定尺寸／材料類型／角色選擇。S2 只需 `geo_lattice_window`。 |
| N4 | `geometry-core/kernel/geometry.h:10–12,21–30,38–63`；#502 README G1/G2/G6 | **通用幾何／資源能力界線，不是木工假設** | 整數毫米、正交框架／區域及容量來自 D1/D2/I2/I33；半毫米、斜件、大場景不能靠換模板放行。需擴充時另呈條文，S2 不做。 |

「核心引用任一模板」守門應以 **K 層來源與其傳遞依賴** 為根，擋住任何 `geometry-templates/*`，包含沒有 woodworking 名字的第二、第三模板；不得以 `geometry-core/` 所有路徑粗暴等同 K，也不得只搜尋 woodworking 字串。模板隔離測試應在實體移除其他模板／H 後可編譯並執行，驗證的結果仍須含正常功能斷言；純 import／link 失敗不能冒充有效的語意負控。

## 4. 最小原生 C 路徑：現有公開 K API 足夠

| 順序 | 既有 K API 與行號 | 模板應自行提供的部分 |
|---|---|---|
| 1 | `geometry.h:21–24` 的 `GeoFrame`、`GeoLoop2View`、`GeoRegionView`；`:38–39,63` 的 `geo_frame_is_valid`／`geo_loop_is_valid`／`geo_region_is_valid` | 選中的來源識別、顯式區域和框架、矩形無孔研究範圍檢查。只靠 bbox 不夠，先驗真閉區域。 |
| 2 | `grid.h:17–22,39–41` 的 `GeoLattice`、`GeoLatticeWindow`、`geo_lattice_window` | 呼叫者明示主架方向、每向 pitch 與第一條 offset；本片以首線為 index 0，只查首線之後的有限範圍。主副架角色分配留模板，沒有對外提供 signed anchor index 參數。 |
| 3 | `geometry.h:55–62` 的 `geo_loop_clip_line`；若未來需要完整域含孔與障礙則 `:81–87` 的 `geo_strip_intervals` | 哪些格線生成哪種構件，副架在哪些連接軸之間分段；本片僅用核可研究契約，不能新增現場政策。 |
| 4 | `geometry.h:72–74` 的 `geo_frame_point`／`geo_frame_direction`／`geo_frame_project_uv` | 將每件保留的局部端點映射世界；呼叫端必須驗 D1 世界範圍，不能僅驗局部值。 |
| 5 | 模板內部資料結構與料單輸出，不需要新 K API | 每件保留角色、格線索引、分段序、端點與 span，結果保留面／配方來源；分組計數與總跨度，清楚註記 coordination span。此片沒有型材截面或正式成員身分圖。 |

最小編譯閉包只包括新模板 C 檔、測試 harness、`geometry-core/kernel/geometry.c` 與 `grid.c` 以及它們已宣告的 K headers。#502 的 `grid_client.c` 已示範直接連這兩個 K 實作；本片的實體隔離建置與完整原生 oracle 又驗證不需 `current_geometry.c`、`WoodDocument`、`timber`、App parser 或其他模板。實際建置／斷言／隔離收據見第 2 節與證據索引，不以本文件代替執行原件。

模板角色與分件是領域政策，留在第二模板；K 格線、裁切和座標轉換是共用機制。不能在 template 用自己的 range／除法／裁切實作替代已有 K 然後只對房間呼叫一次 K，宣稱整條排架已靠 K。

## 5. 現場規則缺什麼：列待使用者提供，不用阻斷程式級研究

#502 原件 `README.md:22–25,44–46,53–70,89–99` 已明確區分合成輸入與現場可用規則。原件的外部手冊是研究背景，不是本 repo SSOT，且沒有驗過跨廠牌商品相容性。以下沒有可從現行公理推出唯一值，S2 不替使用者填預設：

| 待提供項 | 缺它會影響什麼 | S2 可交到哪裡 |
|---|---|---|
| 具名系統／廠牌型號與版本、T/L 型材完整截面／實際尺寸 | 型材真實幾何、供應商相容性、哪個商品料號 | 此片未建立型材截面，只輸出協調線段；#502 另有理想整數正交 profile 的研究原件。 |
| 主副架實際模數、主架方向的選擇、第一條位置、周邊裁邊及窄格策略 | 哪種排法是現場合格、何時改向／置中 | 任意顯式研究參數的有限、確定生成；600／1200 僅作 #502 對照 fixture。 |
| 扣片／插口／孔距／端接及搭接長度、收邊高差 | 主副架實際可相接、協調跨度如何換成製造裁切長度 | 只保留連接軸端點／跨度，不扣出未定接頭長度。 |
| 商品段長與接長位置、接頭數量規則、包裝／採購單位 | 商品支數、料號、下料及採購表 | 幾何跨度料單；不同跨度同身分保留，不等於一段商品。 |
| 吊點起終端距／最大距、吊具型別、樓板錨固、周邊固定、承載／抗震／消防／機電障礙規則 | 施工支承與合格判定、吊件／固定件數量 | 這片只到主副架；#502 如回歸吊點，仍是顯式研究約束，不能算安全驗證。公理 `:2916,2920–2922` 明列邊界。 |
| 若後續加板材：板淨尺寸、邊形、安裝間隙、最低搭接、可拆淨空 | 擱置、實際支承與拆裝 | 不套 D40 矽酸鈣板，也不把 D44(W) 的 8 mm 拿來當鋼架標準。 |
| 料單驗收定義：只含架材或含收邊／吊件／扣件，依跨度／裁切／商品哪一種計量 | 輸出是否足以現場下單或加工 | 本片固定清楚標示主副架協調跨度與數量；真現場 BOM 待具名規則。 |

上述資料將來若要變成產品採用的預設／接受條件，須先呈閱對應條文全文，不能因測試 fixture 有數字便認定已採納。此片可先使用顯式合成研究規格完成程式驗證，不需把技術選擇交回使用者，也不需自行補任何現場值。

## 6. 仍須分開驗收的項目

- 本片最小路徑沒有接入完整 K typed graph、候選、取消／提交／復原、正式 World、保存或 App。不能據此宣稱整個 R15 已完成。
- 新明架模板的 Windows／MSVC 編譯、商品型材、端接、錨固、力學／消防／抗震與施工可行性未查證；既有 Win32 build 的綠燈不涵蓋新模板。這片沒有新增 UI，故沒有新 App／真手機／瀏覽器操作路徑可驗收。
- 正式 suite census／成本、architecture bundle 與完整 fresh mutation 證據已有上述原件；整張 PR 的當前 head CI 仍由原守門判斷。若正式執行受阻，交付留言列出當下 run／首個失敗，不把局部綠燈改稱完整 CI 綠燈。
- 未合併、不刪分支；後續獨立審查仍須固定當下 head/main，作者不自批可合併。
