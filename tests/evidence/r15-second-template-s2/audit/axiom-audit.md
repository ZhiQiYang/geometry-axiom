# R15 S2：條文與木工假設唯讀盤點

## 判定與基準

**這一片可以在不改 K 的前提下，驗證「顯式選定封閉面 → 明架主／副架的協調配置 → 幾何跨度料單」。** 條文已允許公開 K API 的程式級第二模板；現有條文沒有提供明架天花的商品、接頭或施工規則。實作應將研究排法與尺寸全部顯式供值，將輸出稱為協調跨度／幾何料單，不能冒充商品支數、製造裁切長度、正式 World 或施工合格判定。

本盤點固定於 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`。所有行號都以讀取 bytes 後將 CRLF 換成 LF 計數；`公理層.md` 的 LF SHA-256 為 `480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd`。產品願景是探索草案，不作為增加規則的授權。

**本次實讀的純 K 路徑沒有發現仍寫死木工規則的反例。** 找到的木工契約主要已位於 W，另有 H 的固定產品組裝與舊名稱轉接。這個結論只涵蓋下列明列範圍，不能擴張成「所有解耦已完成」；尤其來源圖、完整候選交易、正式 App provider、保存與完整驗收不是這條無狀態最小路徑能證明的事。

讀取範圍包含 `AGENTS.md`、`需求帳.md`、`geometry-guide/PRODUCT-VISION.md`、公理分層及相關 D／I／R 條文、K 的 geometry／grid／placement API、K Python 對應型別與求值檔、H 組裝與相容轉接，以及表列 W 實作。另讀 #248 設計與 18-12 逐條盤點、#489／#502 留言原件及 #502 模板原件。這是唯讀審計草稿；本審計沒有修改產品、條文、既有測試，也沒有執行完整回歸或重新核驗遠端 CI。

## 1. #248、18-12 與兩張 PR 的正確讀法

| 來源 | 已有內容 | 對 S2 的約束與缺口 |
|---|---|---|
| [#248 設計](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-6436062033) | A 為既有固定木工解耦、程式級第二模板與原產品相容；B 才追加公開第二產品、選擇、正式保存及新型別。A 的逐條差異是無，執行既有條文。 | S2 延續 A，零新增 UI／公開命令／可保存種類。設計中的完整來源圖及候選證據需求仍存在，不能以一次幾何輸出宣稱全部完成。 |
| [A 先行決策](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-6436164401) | A 已決定先行。 | 不重問選 A/B，不將未採納 B 的候選正文寫入現行產品。 |
| [18-12 逐條盤點](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-7338659890)、[總索引](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-7338898645) | 228 條逐條整理；正式 scope 216 條、12 條未分配，110 條分析上的混合聯集；分類稿與後續作業分派。 | 這些分析分類不是新的正式 K／W／H／M，也不是條文已改、產品已搬或測試已跑。總索引包含 #489、#502 的列車分片，不表示已合入或已重驗它們。 |
| [#502](https://github.com/ZhiQiYang/geometry-axiom/pull/502) | Z6-1 已有明架研究 oracle、獨立 checker、公開 Python K 實體求值、C `geo_lattice_window` 轉接、依賴負控與去除其他模板／宿主的隔離測試。 | 原件明寫型材與排法是合成研究資料；主骨沿 local y、1200 pitch、600／1200 模數是該研究 profile，不能升格為現場標準。它尚未交 native provider／App 交易。S2 可對照原件 oracle，但應保留研究邊界。 |
| #502 留言原件的最後審查 | 該審查記錄 head `89c8d07b973ef11c5c8a25841d78d072bba24095` 的 Z6 suite 14 passed；阻擋指向 R396 新 suite 的 CI 成本／歷史歸屬，而非聲稱模板 oracle 本身紅。 | 這是既有審查紀錄，不是本審計重跑結果；不可拿舊的 census／freshness 狀態代替現在的 CI，亦不可免除既有全套守門。 |
| [#489](https://github.com/ZhiQiYang/geometry-axiom/pull/489) | X3-1 將區間排序、矩形斷面聯集、邊緣覆蓋等通用 helper 從 W 抽往 K；木工參與範圍與判定仍留 W。 | 它不是本片「從 K 搬走木工政策」的已合併事實。S2 主副架／跨度料單可直接用 main 現有 geometry/grid API，無須引用該未合併 API。 |
| #489 留言原件的最後審查 | 該審查記錄 head `1cedf401e170a75422fda28275ab1e838dd2d922`，22 checks 中 20 success／2 failure；首先失敗是固定 integration base 的 K tree 不變守門。 | 更新 pin 前須審查實際全 K 差異；不應讓 S2 為了依賴它而改核心、放寬守門或導入未審差異。 |

`需求帳.md:88` 已記 R15 分層與既有守門 L3；`:154` 明記 R15 是無 App 路徑的內部架構、不適用 L4。S2 分支／PR 的證據應另外列明，不把本片進度改報為公開第二模板可用。

## 2. 哪些條文足以支撐最小路徑

| 步驟／責任 | 現行條文（公理層 LF 行號） | 可以採取的最小實作 | 不能由此推定 |
|---|---|---|---|
| 程式級第二模板 | 分層契約 K `:69`、W `:73`、獨立 API `:75`、H `:77`、M `:79` | 模板只向公開 K 呼叫；測試直接供值；既有產品仍固定 woodworking/1。 | 新模板 selector、正式命令、scene／project 欄位、第二套 World。 |
| 選定閉面 | D1 `:94–100`、D2 `:102–103`、D3(K) `:107`、D4(K) `:117`；I1 `:1235`、I2 `:1236–1237` | 呼叫者顯式交一個 `GeoFrame` 與 `GeoRegionView`；K 驗證閉合、正交、範圍與框架；首片明確拒絕非矩形或孔。 | 自動選最近面、從 bbox 宣稱閉合、全 FIXED、RC 種類或已有施工支承。 |
| 排架座標 | D10(K) `:295`、D29(K) `:641` | 所有軸向、起點／相位與 pitch 由研究輸入提供，K 展開 signed 格線索引與座標；模板決定哪條是主架／副架。 | 600／1200 或固定主向是通用規則；wood primary／secondary 角色自動成立。 |
| 構件端點與協調跨度 | D3(K) `:107`、D16(K) `:431`、R6(K) `:2181`、D2 `:102–103` | K 做閉區域內線裁切與局部／世界映射；模板保留角色、連接軸、來源格線身分；跨度來自該幾何結果。 | 木工 R6(W) 裁切優先、固定牆接觸、接頭扣片的實際裁切扣除。 |
| 理想 T／L 實體（若保留 #502 幾何核對） | D3(K)、D2、D20；分層 `:75` | 使用公開 `RegionDef → PlacedRegionDef → ExtrusionDef`；全部截面尺寸顯式供值。 | 將明架偽裝為 D7 `timber` 或放寬 D36(W) 種類；半毫米取整、斜件近似。 |
| 料單 | 分層 `:73–75`；D49 `:956–969` 的範圍反證 | 新模板自己的輸出，逐構件保留身分，再以角色／profile／協調跨度分組；總數與總跨度由已生成構件核對。 | D49 的正式木工裁切需求件、商品支數、下刀長度、鋸縫／修整／接料優化。D49 的需求件是 D7 已放置角材，不能借其名稱自動擴及金屬。 |
| 有限拒絕 | D1 `:94–100`、I33 `:1604–1609` | 缺必要研究參數、非法框架、範圍／容量不足有明確失敗；不得交半份結果。 | 容量不夠就截短成功、用浮點／取整補幾何、猜現場缺值。 |

這裡「選面」是 native API 呼叫者選定輸入，不是 UI 新增選取模式。首片限制矩形無孔是實作能力範圍，不能把 K 本來可處理的正交凹形與孔誤說成未受條文允許。

## 3. 最重要的產出：本片遇到的木工假設與分層現況

下表的「遇到」指本片選擇原生實作路徑時實際檢查的介面／程式，不表示第二模板已調用。**A1–A9 不是現存 K 違規清單**；它們是有具體行號的木工假設紀錄，並標出已在 W/H 的事實。若之後發現 K 直接引用任一模板，應新增獨立 K 違規列，不得以 H 裝配的例外放過。

| ID | 檔案與 LF 行號（固定 main） | 假設／會造成的誤用 | 對應條文 | 現在在哪一層、是否已隔離 | 該怎麼搬／本片處理 |
|---|---|---|---|---|---|
| A1 | `geometry-templates/woodworking/native/boundary_policy.c:2–4`；`boundary_policy.h:8–15` | 沒寫邊屬性時全部 FIXED，並帶木工空間分類。明架選中的閉面若借這個 constructor，就會帶入 RC／固定邊的產品含義。 | D3(W) `:111–113`、I3(K/W) `:1240–1244`；分層 `:69,73` | **已在 W**；K `GeoRegionView` 不含 fixity。 | 規則留 W；第二模板傳中性區域，若要端部支承方式由自己的明示研究規格給定，缺現場規則則列待提供。 |
| A2 | `geometry-templates/woodworking/native/members.c:66–103`，尤其 `:77–82,94–96`；`members.h:22–27` | 角材只收 A/B，自動跨距，禁止明示料長；角色 boundary／primary／secondary／custom 決定 cut priority。 | D7(W) `:233–246`、D15 `:412–427`；K 掃掠 `:229` | **已在 W**；不能把 wood member 當 K 的通用梁型別。 | 規則留 W；明架提供自身角色／profile，K 只接受解析後的幾何；不要新增鋼架 enum 到 K 或擴充 `WoodMember`。 |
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
| 2 | `grid.h:17–22,39–41` 的 `GeoLattice`、`GeoLatticeWindow`、`geo_lattice_window` | 主架方向、每向 pitch／phase／signed anchor index、有限查詢窗、主副架角色分配；全數顯式。 |
| 3 | `geometry.h:55–62` 的 `geo_loop_clip_line`；若未來需要完整域含孔與障礙則 `:81–87` 的 `geo_strip_intervals` | 哪些格線生成哪種構件，副架在哪些連接軸之間分段；本片僅用核可研究契約，不能新增現場政策。 |
| 4 | `geometry.h:72–74` 的 `geo_frame_point`／`geo_frame_direction`／`geo_frame_project_uv` | 將每件保留的局部端點映射世界；呼叫端必須驗 D1 世界範圍，不能僅驗局部值。 |
| 5 | 模板內部資料結構與料單輸出，不需要新 K API | 每件具穩定研究身分、角色、profile、來源格線／span；分組計數與總跨度，清楚註記 coordination span。 |

最小編譯閉包可以只包括新模板 C 檔、測試 harness、`geometry-core/kernel/geometry.c` 與 `grid.c` 以及它們已宣告的 K headers。#502 的 `grid_client.c` 已示範直接連這兩個 K 實作；不需 `current_geometry.c`、`WoodDocument`、`timber`、App parser 或其他模板。這個結論是 API 足以支援設計；實際建置／斷言／隔離收據由本片實作者另交，不能以本文件代替。

模板角色與分件是領域政策，留在第二模板；K 格線、裁切和座標轉換是共用機制。不能在 template 用自己的 range／除法／裁切實作替代已有 K 然後只對房間呼叫一次 K，宣稱整條排架已靠 K。

## 5. 現場規則缺什麼：列待使用者提供，不用阻斷程式級研究

#502 原件 `README.md:22–25,44–46,53–70,89–99` 已明確區分合成輸入與現場可用規則。原件的外部手冊是研究背景，不是本 repo SSOT，且沒有驗過跨廠牌商品相容性。以下沒有可從現行公理推出唯一值，S2 不替使用者填預設：

| 待提供項 | 缺它會影響什麼 | S2 可交到哪裡 |
|---|---|---|
| 具名系統／廠牌型號與版本、T/L 型材完整截面／實際尺寸 | 型材真實幾何、供應商相容性、哪個商品料號 | 顯式理想整數正交 profile；不宣稱商品實物。 |
| 主副架實際模數、主架方向的選擇、第一條位置、周邊裁邊及窄格策略 | 哪種排法是現場合格、何時改向／置中 | 任意顯式研究參數的有限、確定生成；600／1200 僅作 #502 對照 fixture。 |
| 扣片／插口／孔距／端接及搭接長度、收邊高差 | 主副架實際可相接、協調跨度如何換成製造裁切長度 | 只保留連接軸端點／跨度，不扣出未定接頭長度。 |
| 商品段長與接長位置、接頭數量規則、包裝／採購單位 | 商品支數、料號、下料及採購表 | 幾何跨度料單；不同跨度同身分保留，不等於一段商品。 |
| 吊點起終端距／最大距、吊具型別、樓板錨固、周邊固定、承載／抗震／消防／機電障礙規則 | 施工支承與合格判定、吊件／固定件數量 | 這片只到主副架；#502 如回歸吊點，仍是顯式研究約束，不能算安全驗證。公理 `:2916,2920–2922` 明列邊界。 |
| 若後續加板材：板淨尺寸、邊形、安裝間隙、最低搭接、可拆淨空 | 擱置、實際支承與拆裝 | 不套 D40 矽酸鈣板，也不把 D44(W) 的 8 mm 拿來當鋼架標準。 |
| 料單驗收定義：只含架材或含收邊／吊件／扣件，依跨度／裁切／商品哪一種計量 | 輸出是否足以現場下單或加工 | 本片固定清楚標示主副架協調跨度與數量；真現場 BOM 待具名規則。 |

上述資料將來若要變成產品採用的預設／接受條件，須先呈閱對應條文全文，不能因測試 fixture 有數字便認定已採納。此片可先使用顯式合成研究規格完成程式驗證，不需把技術選擇交回使用者，也不需自行補任何現場值。

## 6. 本審計能證明與未證明的事

- 已核：現行條文足以支持受限的程式級第二模板；表列木工假設的實際位置／分層；現有 C K API 的最小連線；#502 原件的研究界線及缺口。
- 未核：新 provider 整合後 suite、T→P 紅綠與具名撤回、K→任一模板負控、木工全部既有測試、完整 CI／mutation／architecture freshness、Windows、任意 PR 合流；需要交付方以本片固定提交提供真收據。P 草稿的獨立局部實跑另見第 7 節。
- 不據本片宣稱：完整 R15 解耦、公開第二產品模板、原生候選交易與保存、現場施工可行、力學／錨固／商品相容合格。

這張表應跟隨 S2 原生與測試一起交付，並保持「尚未發現 pure K 木工政策殘留」與「已存在且應保留在 W/H 的木工契約」兩種結論清楚可辨。

## 7. P 草稿獨立審查與局部實跑

審查 `/tmp/r15-research/native-contract.h` 與 `native-impl.c` 的當時副本，未修改 P。實跑副本的 SHA-256：

| 檔案 | SHA-256 |
|---|---|
| `native.h` | `ee20b253e554413a196d48bd7631212180474ad526af08c7d8122e44d8043883` |
| `native.c` | `043cdcf6da04b555337dab56fa0a39fc284ef6c9cc317bea2566943a8e00ac3e` |
| 本審計獨立 `native-audit-harness.c` | `a75a4056ea1798d817c7ded9fe836db654df625028b38294d1c946eaba9ff502` |

**沒有在此草稿發現數值溢位、容量截斷、失敗改寫 out、木工角色／來源偷渡或支承索引錯配。** 各模數與首偏移、main_every、U/V 主向皆由呼叫者明示；未見 600／1200／8 mm 隱藏預設。SCSource 明帶來源 kind、owner、id 與 revision，結果擁有來源值、框架、四個輪廓點和配方副本；這是研究輸入快照，不是 K 完整來源圖或正式交易。

有一個應明寫的範圍事項：`native.c:144,151–159` 固定產生四筆 `SC_PERIMETER`，它們也加入 BOM；契約雖說主副架接到 perimeter，還應明說四邊的協調構件是此研究配方的一部分。如果本片聲稱只輸出主副架材料件，這四邊應作邊界參照，不能悄悄算作已知收邊商品。保留它們為研究周邊協調構件也可，但名稱、README、料單範圍與原件對照都須一致，不能據此宣稱現場要求每邊一支 L 料。

獨立 harness 位於 `/tmp/r15-research/native-audit-harness.c`，只在 `/tmp/r15-native-audit` 複製草稿及連到固定 main 的 K。編譯使用 `-std=c11 -O1 -g -fsanitize=undefined,address -fno-omit-frame-pointer -Werror=implicit-function-declaration`，連 `geometry.c`、`grid.c`；執行 exit 0：

```text
INDEPENDENT_NATIVE_AUDIT success=288 rejected=672 bounds=2
```

960 組涵蓋正反輪廓順序、U/V 主向、三種有效右手 frame、多種偏移／間距／main_every。接受的每個構件都獨立檢查端點確實在所指支承的線段上、世界座標一致、跨度為正、BOM 的分組個數與總跨度可由逐件清單重算；拒絕皆檢查 out 舊 bytes 完全不變。另驗 D1 最大座標與 `UINT_MAX` main_every，以及 99,999,999 條格線需求的容量診斷與原子拒絕。

環境限制如實保留：第一次把所有 warning 升 error 時，既有 K `grid.c:44` 的 misleading-indentation 使編譯失敗；未修改 K，改用此專案既有的 implicit-declaration error 範圍後編譯。預設 LeakSanitizer 因 ptrace 環境不可用，最終執行只以 `ASAN_OPTIONS=detect_leaks=0` 關掉 leak 探測，AddressSanitizer 與 UndefinedBehaviorSanitizer 保留。沒有把這次局部實跑當成正式新 suite、木工回歸或完整 sanitizer／CI 證據。
