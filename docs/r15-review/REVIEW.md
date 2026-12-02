# R15 逐條差異呈閱稿

基準：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。本稿是工作包 18-12 的文件與只讀盤點交付；公理全文、產品行為、正式分類來源與正典閱讀器保持原樣。以下「前→後」是同一條文的分段呈閱，兩段仍共同適用。

## 五分鐘主表

| 題目 | 這次整理的結果 | 建議與決策狀態 |
|---|---|---|
| 條文有沒有列齊 | 從當下公理機械讀出 228 條，包含三個 FT1 非數字條號。 | 以完整清冊核對，不沿用歷史 207／208 條總數。 |
| 分類如何看 | #331 的核心／宿主／木工／混合是分析方法；正式 K／W／H／M 另列。 | 保留兩欄，不把宿主硬塞成木工或幾何。 |
| 混合條文如何拆 | 正式 M 與本次分析混合的聯集，共 110 條，逐條附原文、分段全文、理由及反向引用。 | 只切既有字句，保持原條號、適用範圍與共同驗證。 |
| 新條文的正式標記 | 前言總表及 GEO-198 補充分類涵蓋 216 條，另 12 條未明列正式作用域。 | 正式標記寫未確認；本次分析建議有理由，不冒充公理已補列。 |
| #331 決策補登 | main 已經由 #350 S1 記錄四類已決，本稿補原決策出處與範圍。 | 補追溯即可，不重開四類選擇。 |
| 對產品有何影響 | 本稿不新增物件、模板選單、存檔欄位或接受／拒絕規則。 | 沿已決 A 先行完成固定木工解耦與程式級第二模板；不能據此宣稱公開第二產品完成。 |
| 哪些不能順手改 | 新條號、端面策略旗標、身分帳擴域或新的中性角色規則，都需要另案完整語意差異。 | 未採入本次原句搬移；沒有指定全文核可就不實作。 |

**本包沒有新增需要使用者在產品行為之間重選的題目。** 已決 A 先行與四類分析繼續承接；本稿供閱覽與核對，不等於核可改寫公理或放寬舊契約。

## 分類與拆句的界線

正式作用域只讀公理前言與明示補充；分析分類承接 #331 已採方法，逐條對當下內容核對。歷史分類表與 `clause-map.json` 保留來源版本及狀態，不能覆蓋當下公理；歷史 JSON 保留的提案狀態也不能推翻後續已採納的分層。來源過期或責任尚未明列時，報告會如實標出。

K 的精確幾何、來源圖與候選交易維持共同機制；W 提供固定木工／建築流程的型別、角色與策略；H 處理專案、互動、保存與相容。混合條文第二段可能是 W，也可能是 H，不能一律叫木工。分析稿指出可共用的宿主機制，也不代表原句已成為不限型別的通用 K 規範。

每條前文由公理直接取得，保留完整條界、行號及 LF SHA-256。分段只切既有字元範圍；標題、空行和分隔另記，依來源順序可以逐字重組整條。機械核對證明字句覆蓋，不能冒充已證明自然語言的全部語意。

兩段仍以同一條號引用；「上述／以下／本條」的關係不變，不可擷取其中一段作新的獨立授權。型別涵蓋域、單位、來源版本、無環、完整候選、取消、確認、復原與舊檔相容條件均保留。第四節未納入項繼續約束兩段。

## #331 決策補登候選

以下是協調紀錄候選，**不是使用者逐字引文，也不是新的採納事件**。建議接在既有 2026-10-27 採納摘要的 #350 S1 項目後：

**#331 四類分析分類：已採納，補全來源與界線。** 原始決定見 [6368586510](https://github.com/ZhiQiYang/geometry-axiom/pull/331#issuecomment-6368586510)；現行決策佇列已透過 [#350 S1／6436674160](https://github.com/ZhiQiYang/geometry-axiom/pull/350#issuecomment-6436674160) 記錄四類已決，本項只補全追溯。分析稿採核心／宿主／木工／混合，將不含木工政策的宿主機制從分析核心類獨立列出；各條依內容說明理由，不將正式 K／W／H／M 機械換名。採納只及分類方法，公理層仍是單一事實來源；條號、正式責任、合法輸入、拒絕條件、來源、保存及相容契約不變。分類稿及檢查器須隨適用 main 核對完整唯一條號、統計、混合條文反向引用集合及整行刪除負控制。原 207 條落實回報見 [6370008416](https://github.com/ZhiQiYang/geometry-axiom/pull/331#issuecomment-6370008416)，該數量只是歷史快照。拆條號、策略旗標、身分帳擴域、D15／I19 新中性比較等方案沒有隨分類方法一併採納；如要改變契約，仍須完整原文→新文及指定全文核可。本次呈閱不直接授權修改公理或實作語意變更。

需求帳的「剩決策補登」按追溯資訊待補全理解。後續同步只記文件追溯補全，不將 R15 升為產品 L4；本包沒有與其他工作包共同修改決策佇列或需求帳。

## 核可後的程式與測試影響清單

純粹核可這份分析及原句分段，不要求產品行為改變。沿已決 A 繼續落實程式分層時，應核下列接口與驗收；本包只列清單，未實作產品重構，也不把目錄存在當作解耦完成。

| 責任與條文族 | 現行程式接點／後續處理 | 需要保持或重驗的入口 |
|---|---|---|
| K：精確幾何、格網、來源圖與候選 | `geometry-core/kernel/` 的 exact、geometry、grid、source、candidate；Python `geometry-core/geometry_kernel/{geometry,graph,evaluate,transactions,session}.py` 維持共同算法與 typed key，不反向載入 W/H。 | `test_geo261_native_kernel`、`test_geometry_kernel_geometry`、`test_geometry_kernel_graph`、`test_geometry_kernel_transactions`、`test_geometry_kernel_isolation`；語意負控制須正常編譯後在行為斷言被抓到。 |
| W：角色、材料、接觸、完成面與組構 | `geometry-templates/woodworking/native/` 的 boundary_policy、contacts、contact_world、supports、members、assembly、finish、panel_support、world_validation 等提供明確策略並呼叫 K；保留物件白名單與來源資格。 | `test_geo261_contact_sources`、`test_geo261_assembly_sources`、`test_geo261_finish_sources`、`test_geo261_domain_product`、`test_domain_decoupling_compatibility`，以及功能既有 oracle。 |
| H：權威候選與正式歷史 | `geometry-app/native/` 的 app_candidate、world_candidate、world_validation、history，及 `geometry-app/geometry_app/` 的 model_runtime、model_sources、model_world、source_closure，組裝 K/W、封存整份候選並一次提交。 | `test_geo261_native_candidate`、`test_geo261_host_candidate`、`test_geo261_candidate_product`、`test_geo261_staged_candidate_graph`、`test_geo261_host_history`；保留全量重驗、失敗零修改、取消、過期、復原與來源閉包。 |
| 前端 provider 與固定組裝 | `geometry-app/application.js`、`geometry-templates/woodworking/frontend.js` 及既有 App 接點集中建立預設和標籤；前端不另算可提交幾何，不新增模板選單。 | `tests/test_woodworking_frontend.js` 及各功能瀏覽器路徑；新建預設不重設已存值，DOM／事件相容須實跑。 |
| 程式級第二模板與依賴方向 | main 的 `geometry-templates/rectangular-grid/` 是有界程式接口見證；J3 第 06–07 片承接 #489，第 21–23 片承接 #502 明架天花試套。後續核實際採入來源，不重做另一份核心。 | `test_rectangular_template`、`test_rectangular_python`、`test_rectangular_bridge` 與 J3 原件指定守門；不等於公開第二產品或完整來源圖／候選交易已驗完。 |
| 架構、保存與來源證據 | `product-architecture.json`／`product-architecture.d/` 的來源責任、`tests/architecture_contract.py`、runtime 來源閉包與既有相容版本隨真正的產品移動同步。 | `test_architecture_contract`、`test_product_architecture`、`test_domain_source_pins`；正式掃描、收據及突變證據用原流程重產，不手填或改 pin 續綠。 |
| 條文、白話與閱讀器 | 本稿保留條號與公理 bytes，沒有閱讀器變更；日後若指定全文獲准入層，需同步正式分類、白話與交叉引用。 | 依 AGENTS 依序 `python3 geometry-guide/sync_axiom_reader.py`、同命令加 `--check`、`python3 tests/test_axiom_reader.py`；三者各有用途。 |

以上是固定基底的責任接點及後續驗收清單，不是宣稱每檔都必須修改。真正落實重構時，依實際 diff 選取相關回歸；既有時限、斷言、golden、byte pin 不變。J3 的完整順序、來源與未驗仍以其索引為準，本包沒有把其單片產品拼成另一條列車。

## 與純搬移不同的語意變更

| 額外改法 | 為何超出原句搬移 | 本稿處理 |
|---|---|---|
| 兩段各配新條號並可分別採用 | 影響交叉引用、驗收來源與單一條號契約。 | 保留原條號、兩段共同適用。 |
| 將 D7 與 D36 視為可互換的矩形掃掠 | 同形不代表來源、角色、碰撞域和用途相同。 | 保留原型別及白名單。 |
| 加可任選的端面策略旗標 | 改變合法輸入並可能繞過固定 woodworking/1。 | 不增加旗標、預設或公開選項。 |
| 配號機制抽出後直接擴大身分帳 | 共用算法不會自動授權新增涵蓋型別。 | 保留清單、排除條件與未知狀態，不補歷史記號。 |
| 只留 D15／I19 的中性數字比較 | 會遺失現行角色對應和接受／拒絕要求。 | 模板優先表仍完整有效。 |
| 刪保留段的重複公式或一律改名「核心」 | 可能移除適用限制；舊稱呼依總則指共同權威通路。 | 不改原字，另外說明責任。 |

上表是避免誤讀的界線，不是已採納的新條文包。

## 來源與驗證範圍

- [現行公理](https://github.com/ZhiQiYang/geometry-axiom/blob/16f64b652bf9100c8db1d563dbba5b1c7f42a459/公理層.md)是唯一幾何規範。
- [A 先行決定](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-6436164401)只涵蓋固定木工解耦及程式級第二模板；B 公開第二產品未採納。
- [#331 head 02086a3](https://github.com/ZhiQiYang/geometry-axiom/tree/02086a3689d27d41fbfac470f707e4d6b17b7e70)為歷史四類分析原件，未進本包 main。
- [#331 登錄更正](https://github.com/ZhiQiYang/geometry-axiom/pull/331#issuecomment-6671189491)已撤回 main 完全未記錄四類的舊判斷。
- [#331 後續核對](https://github.com/ZhiQiYang/geometry-axiom/pull/331#issuecomment-6872284705)提出 D16a、反向引用、統計與 FT1 漏讀要求。
- [J3 索引](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7328200804)包含 #489／#502 的既有交付；本包未套入或重驗其產品片。

本稿與工具的通過僅支持分類資料完整性、原文保全與只讀性；正式 CI、suite census、產品架構證據、產品整合及 App 操作驗收未在本包執行，不能據此關閉 R15 整體或標為 L4。
