# #331 歷史分析分類表

此表機械取自 PR #331 的完整原稿，只保存歷史分類與理由，不取代公理的 K/M/W/H，不把舊程式落點當成本輪驗證。

來源 PR head：`02086a3689d27d41fbfac470f707e4d6b17b7e70`。
原稿原始 SHA-256：`a6591731732b5771ab397e64d2c84f35f1557ddf5e0f8140530affee984f13cc`。
原稿基準：`f6a1589153ce1f910cbec5d705b5b3bf9df6488d`；原稿記錄的公理 LF SHA-256：`7794a7782ea87347c8b1b2f3721287c954ee3a3fa74caab570f87f066d1f892d`。
來源核可分類留言：https://github.com/ZhiQiYang/geometry-axiom/pull/331#issuecomment-6368586510 。

<!-- R15_ANALYSIS_TABLE_START -->
| 條號 | 分類 | 公理自標 | 理由 | 程式落點 | 不一致 |
| --- | --- | --- | --- | --- | --- |
| D1 | 核心 | K | 整數毫米右手座標，任何模板都用同一套相等比較。 | 未拆單體 current_geometry.c；偏K grid_bindings.inc、grid_lattice.inc、grid_subdivision_query.inc（共13個）；偏W assembly_generation.inc、derived_placements.inc、engineering.inc（共6個）；偏H app.css、app.js、section_profile_diagnostics.inc（共4個） | — |
| D2 | 核心 | K | 有向平面框架是座標轉換，不認得材料或角色。 | 未拆單體 current_geometry.c；偏K modeling/geometry.py；偏W finish_surface_types.h、finish_surfaces.inc；偏H app.css、app.js、index.html | — |
| D3 | 混合 | M | 空間邊界面（SpaceBoundarySurface)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K modeling/geometry.py；偏W finish_surfaces.inc；偏H app.js | 木工內容的條號在未拆單體 |
| D4 | 混合 | M | 承載面（PlacementSurface)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K modeling/geometry.py、references.inc、section_profile_placement.inc；偏W derived_placements.inc、engineering.inc、finish_surface_types.h；偏H model_update.py、space_modeling.py、web_bridge.c | 木工內容的條號在未拆單體 |
| D5 | 混合 | M | 空間（Space)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| D12 | 宿主 | H | 畫布座標只是顯示位置。類別裡的 boundary 是物件種類，不是角材角色。畫布座標只記錄顯示位置，不參與幾何推導，是沒有木工政策的宿主機制。 | 未拆單體 current_geometry.c；偏K model_base.c、transactions.inc | — |
| D6 | 混合 | M | 參考線（GuideLine)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K references.inc；偏H app.js | 木工內容的條號在未拆單體 |
| D6a | 混合 | M | 局部參考線位置的引用式前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K reference_types.h、references.inc；偏H app.js、source-inspector-bridge.inc | — |
| D6b | 混合 | M | 具名規格常數（SpecValue)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K reference_types.h、references.inc、section_profiles.inc | — |
| D6c | 核心 | K | 共用基準面是跨面的幾何參照，不是木工物件。 | 偏K reference_types.h、references.inc；偏H reference-ui.js | — |
| D7 | 混合 | M | 角材（Timber)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K modeling/geometry.py；偏W framing-template/core-probe/gen_scenes.py、framing-template/core-probe/parse_results.py、framing-template/core-probe/scene_reader.py（共4個）；偏H space_modeling.py | 木工內容的條號在未拆單體 |
| D8 | 混合 | M | 邊（SurfaceBoundaryEdge)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| D9 | 混合 | M | 定義與衍生值分開是核心；角材不存八角、材料版本算定義，是木工白名單，要拆出去。 | 未拆單體 current_geometry.c；偏K references.inc | 木工內容的條號在未拆單體 |
| D10 | 混合 | M | 參考網格（ReferenceGrid)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K subgrids.inc；偏H app.js | 木工內容的條號在未拆單體 |
| D10a | 混合 | M | 面材排法（PANEL_LAYOUT）的格線前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏W panel_layout_math.h；偏H app.js、prototypes/engineering-spec/tests/catalog.test.mjs | 木工內容的條號在未拆單體 |
| D11 | 混合 | M | 已有 K/W 兩段。K 對每個候選驗完整帶寬，並拒絕部分覆蓋與兩個平面拼成一個端面。W 列出三種來源。候選是否必須唯一寫在 R6，與這條的全寬不是同一件事。 | 未拆單體 current_geometry.c；偏H timber_support_projection.inc | 木工內容的條號在未拆單體 |
| D13 | 混合 | M | RC 柱（RcColumn)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K model_base.c | 木工內容的條號在未拆單體 |
| D14 | 混合 | M | RC 樑（RcBeam)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K model_base.c | 木工內容的條號在未拆單體 |
| D15 | 木工 | W | 角色名稱、優先級表和柱面等於 0 只服務木工角材。整條是木工，現行沒有另寫的核心段。 | 未拆單體 current_geometry.c；偏W framing-template/core-probe/gen_scenes.py；偏H app.js、web_bridge.c | 木工內容的條號在未拆單體 |
| D16 | 混合 | M | 同一直線上的區間差是核心；固定段必須蓋住外輪廓 FIXED 邊、延伸段算離開 RC，是木工。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| D17 | 木工 | W | 主支軸由 primary 與 boundary 的方向定義，離開這兩個木工角色就沒有對象。 | 未拆單體 current_geometry.c；偏K references.inc；偏W framing-template/core-probe/gen_scenes.py；偏H app.js | 木工內容的條號在未拆單體 |
| D18 | 混合 | M | 擋面參照（StopFaceRef)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K references.inc | 木工內容的條號在未拆單體 |
| D19 | 混合 | M | 子網格（Subgrid）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K modeling/base.py、subgrid_commands.inc、subgrids.inc；偏H app.js | 木工內容的條號在未拆單體 |
| D19a | 核心 | M | 來源子規則是精確等分與穩定引用。公理標 M 是因為同條有宿主段落，那段沒有另一套木工政策。 | 偏K grid_subdivision.inc、grid_subdivision_query.inc；偏H grid-rule-lines.js | 公理自標M |
| D20 | 核心 | K | 正交擠出是幾何。文首寫明這組正交實體尚未實作於現行 C 核心或物件畫布。 | 偏K modeling/engine.py；偏H space_modeling.py | — |
| D21 | 核心 | K | 有向邊界殼是幾何。purpose 的 boundary 是邊界用途，不是角材角色 boundary。 | 偏K modeling/engine.py、modeling/geometry.py；偏H space-workspace.js、space_modeling.py | — |
| D22 | 混合 | M | 複合空間（CompositeSpace；orthogonal-model/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/engine.py；偏H space-workspace.js、space_modeling.py | — |
| D23 | 核心 | K | 實體組合的 base 與 tools 是布林角色，不是角材的 primary／secondary。 | 偏K modeling/engine.py、modeling/geometry.py | — |
| D24 | 宿主 | H | 建模請求的完整性是交換契約。這裡的角色是請求結構，不是角材角色。建模請求只規定交換時的角色、目標與完整狀態，不是角材角色表，是沒有木工政策的宿主機制。 | 偏K modeling/engine.py；偏H space_modeling.py | — |
| D25 | 宿主 | H | 建模交換包是宿主的封裝。正交模型尚未在 C 核心與畫布實作。建模交換包是定義、能力與快照的封裝，幾何求值在別條，是沒有木工政策的宿主機制。 | 偏K model_base.c、modeling/__init__.py、modeling/base.py（共5個）；偏H modeling_cli.py、serve.py | — |
| D26 | 混合 | M | 材料版本（MaterialVersion；engineering-spec/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/__init__.py；偏W engineering.inc、engineering_types.h | — |
| D27 | 木工 | W | 工程做法版本（MethodVersion；engineering-spec/1）離開木工模板就沒有對象。 | 偏W engineering.inc | — |
| D28 | 混合 | M | 面套用與尺寸來源（EngineeringApplication / DimensionSource；engineering-spec/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/__init__.py、transactions.inc；偏W engineering.inc、engineering_commands.inc、engineering_types.h | — |
| D29 | 混合 | M | 獨立網格系統（GridSystem)前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K grid_bindings.inc、grid_lattice.inc、grid_systems.inc（共4個）；偏W engineering.inc、engineering_commands.inc、panel_layout_math.h；偏H card_reference.inc、app.js、grid-system-workspace.js（共5個） | 木工內容的條號在未拆單體 |
| D10b | 混合 | M | 相鄰格子相位差（stagger）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K grid_bindings.inc、grid_lattice.inc、grid_systems.inc（共5個）；偏W panel_layout_math.h；偏H grid-system-workspace.js | 木工內容的條號在未拆單體 |
| D30 | 核心 | K | 網格配置保存錨點與帶符號 cell。這裡的 boundary 是輪廓頂點鍵，不是邊界材。 | 偏K boundary_vertex_keys.inc、grid_bindings.inc；偏H grid-system-workspace.js、grid_binding_bridge.inc、reference-ui.js | — |
| D31 | 混合 | M | 參數卡與欄位（ParameterSet / ParameterField；parameters/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K parameter_types.h；偏H parameters.js | — |
| D32 | 混合 | M | 構件分件與接合規則版本（AssemblyRuleVersion；assembly-rule-authoring/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏W assembly.inc、assembly_types.h；偏H assembly_bridge.inc | — |
| D33 | 混合 | M | 組構綁定（AssemblyBinding；assembly-rule-authoring/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏W assembly.inc、assembly_types.h；偏H assembly_bridge.inc | — |
| D34 | 木工 | W | 組構實例（AssemblyInstance；assembly-timber-generation/1）離開木工模板就沒有對象。 | 偏K modeling/__init__.py；偏W assembly_generation.inc | — |
| D35 | 核心 | K | 斷面是平面閉區域裡的幾何，本身不帶角材義務。 | 偏K model_base.c、section_profiles.inc | — |
| D36 | 混合 | M | 斷面構件（ProfileMember；section-profile/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K section_profiles.inc | — |
| D37 | 混合 | M | 拉伸件（ProfileRun；section-profile/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K section_profiles.inc | — |
| D38 | 混合 | M | 拉伸件定位（ProfilePlacement；section-profile/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K section_profile_placement.inc；偏H section_profile_transport.py | — |
| D39 | 核心 | K | 未定位拉伸件只表示還沒有宿主，任何模板都成立。 | 產品碼無條號 | 產品碼無條號 |
| D40 | 木工 | W | 面材規格（PanelSpec；section-profile/1）離開木工模板就沒有對象。 | 偏K model_base.c、section_profiles.inc | 木工條號在偏核心檔 |
| D41 | 混合 | M | 完成面（FinishSurface；panel-fill/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K modeling/__init__.py；偏W finish_surface_types.h、finish_surfaces.inc；偏H panel_fill_bridge.inc、web_bridge.c | 木工內容的條號在未拆單體 |
| D42 | 混合 | M | 面材試排（PanelFill；panel-fill/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏W finish_surface_types.h、panel_fill_layout.inc | — |
| D43 | 混合 | M | 鋪排縫線與身分（panel-fill/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏W panel_fill_layout.inc、panel_layout_math.h | — |
| D44 | 混合 | M | 承接門檻與結果（panel-fill/1）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K parameters.inc；偏W panel_fill_layout.inc | — |
| D45 | 木工 | W | 板縫上建議哪種角色的角材，是木工鋪排配方。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| D46 | 木工 | W | 鋸縫、修整與原材的裁切設定，離開加工視圖就沒有對象。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| D47 | 木工 | W | 原材種類（StockType；cutting-plan/1）離開木工模板就沒有對象。 | 產品碼無條號 | 產品碼無條號 |
| D48 | 木工 | W | 宣告餘料（DeclaredRemnant；cutting-plan/1）離開木工模板就沒有對象。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| D49 | 木工 | W | 計量世界與需求件（CuttingDemand；cutting-plan/1）離開木工模板就沒有對象。 | 產品碼無條號 | 產品碼無條號 |
| D50 | 木工 | W | 裁切方案（CuttingPlan；cutting-plan/1）離開木工模板就沒有對象。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| D51 | 宿主 | H | 完整專案把一份世界和專案層資料包在一起，任何模板都要有專案。完整專案把一份世界和專案層資料包在一起保存，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py | — |
| D52 | 混合 | H | 附件容量是宿主機制；房間集合是建築模板的第一個領域物件，要拆開。 | 產品碼無條號 | 產品碼無條號、公理自標H |
| D53 | 混合 | H | 草稿這件事是宿主的；房間外環草稿是領域物件。 | 偏K modeling/__init__.py | 公理自標H |
| D54 | 混合 | H | 跨專案身分要分類，這是宿主；類別白名單把角材、面材、柱樑寫死，是木工型別表。 | 偏K modeling/__init__.py | 公理自標H |
| D55 | 混合 | H | 匯入的閉包與配號是宿主；閉包裡哪些木工定義可以走，是模板白名單。 | 偏K modeling/__init__.py | 公理自標H |
| D56 | 混合 | H | 未提交草稿是宿主；草稿內容寫到擋面和組構，是木工編輯。 | 偏K modeling/__init__.py | 公理自標H |
| D57 | 宿主 | H | 網格編輯草稿保存的是格線來源，不是角材配方。網格編輯草稿保存的是格線來源的編輯身分與過期狀態，不是角材配方，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| D58 | 木工 | W | 重複開間配置（BayRepeat；assembly-bay-repeat/1）離開木工模板就沒有對象。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| D59 | 混合 | H | 配號機制與受涵蓋清單寫在同一條。清單是現行七類，排除組構實例所有的角材，涵蓋域歸 H。本列不改這份清單。 | 產品碼無條號 | 產品碼無條號、公理自標H |
| D60 | 宿主 | H | 存在期由一次提交的結果決定，與材料無關。存在期由一次提交的結果開始、延續或結束，不讀材料或角色，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| D61 | 宿主 | H | 配號區段由宿主產生，核心不自己發號。這是身分機制。配號區段由執行器的宿主產生，核心不自己發號，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| D62 | 宿主 | H | 身分引用與內容指紋用來對世界外的紀錄，不是木工政策。身分引用與內容指紋用來對世界外的紀錄，世界內引用仍只以 id，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| D63 | 混合 | H | 保存模型是專案層快照；納入哪些角材與拉伸件是木工選擇。 | 產品碼無條號 | 產品碼無條號、公理自標H |
| D64 | 核心 | K | 整張參數卡對到兩軸是來源綁定。2026-10-16 的分層追加把它放在共用核心，正文沒有木工政策。 | 偏K modeling/__init__.py；偏H card_reference.inc | — |
| I1 | 核心 | K | 承載面框架要合法，是框架幾何的守門，不是木工。 | 未拆單體 current_geometry.c；偏K modeling/geometry.py；偏W finish_surface_types.h、finish_surfaces.inc | — |
| I2 | 核心 | K | 邊界面輪廓是領域無關的幾何、來源或交易，任何模板都成立。 | 未拆單體 current_geometry.c；偏H app.js | — |
| I3 | 混合 | M | fixity 陣列長度 = 邊數；不寫 → 全 FIXED。前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏H parameters.js | 木工內容的條號在未拆單體 |
| I4 | 混合 | M | Space 建構前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| I5 | 混合 | M | 角材放置前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K modeling/__init__.py、references.inc | 木工內容的條號在未拆單體 |
| I6 | 木工 | W | 角材端面貼到輪廓邊時那一邊必須是 FIXED，是木工固定邊。 | 未拆單體 current_geometry.c；偏K references.inc；偏W framing-template/core-probe/parse_results.py | 木工內容的條號在未拆單體 |
| I7 | 混合 | M | 參考線有效性前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K references.inc | 木工內容的條號在未拆單體 |
| I7a | 核心 | K | 共用基準交線唯一性是領域無關的幾何、來源或交易，任何模板都成立。 | 未拆單體 current_geometry.c；偏K references.inc | — |
| I8 | 混合 | M | 原子候選交易是核心；依賴鏈寫死邊界面、參考線和角材，是木工物件圖。 | 未拆單體 current_geometry.c；偏K references.inc、subgrid_rebind.inc、transactions.inc；偏W engineering_commands.inc；偏H card_reference.inc、app.js、engineering_bridge.inc（共5個） | 木工內容的條號在未拆單體 |
| I8a | 混合 | M | 改動已被引用的來源要先預覽，這是核心；預覽單位寫死每一支角材和它的擋面，是木工。 | 未拆單體 current_geometry.c；偏K references.inc、subgrid_commands.inc、transactions.inc；偏W finish_surfaces.inc；偏H app.css、app.js、grid_binding_bridge.inc（共6個） | 木工內容的條號在未拆單體 |
| I9 | 混合 | M | DSL 順序即依賴順序前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K model_base.c、modeling/base.py、modeling/engine.py（共5個）；偏W framing-template/core-probe/parse_results.py；偏H engineering_bridge.inc、feedback_cli.py、model_update.py（共5個） | 木工內容的條號在未拆單體 |
| I10 | 混合 | M | 網格前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K grid_systems.inc、subgrid_commands.inc、subgrid_world.inc（共4個）；偏W engineering.inc、engineering_commands.inc；偏H app.js、engineering_bridge.inc、prototypes/engineering-spec/tests/catalog.test.mjs | 木工內容的條號在未拆單體 |
| I11 | 混合 | M | 實體不重疊前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K references.inc | 木工內容的條號在未拆單體 |
| I12 | 混合 | M | 錨法二選一前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K references.inc | 木工內容的條號在未拆單體 |
| I13 | 混合 | M | 錨法幾何約束前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K reference_types.h、references.inc；偏W framing-template/core-probe/gen_scenes.py、framing-template/core-probe/parse_results.py、framing-template/core-probe/scene_reader.py；偏H app.js、reference_bridge.inc | 木工內容的條號在未拆單體 |
| I14 | 宿主 | H | canvas-pos 只要求物件存在，不重驗幾何。canvas-pos 只要求物件存在，不重驗幾何，是沒有木工政策的宿主機制。 | 未拆單體 current_geometry.c；偏K transactions.inc | — |
| I15 | 混合 | M | 柱前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K model_base.c | 木工內容的條號在未拆單體 |
| I16 | 混合 | M | 樑前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| I17 | 混合 | M | 空間重宣告使推導範圍縮小 → 柱樑一併重驗，不過整筆回滾（I8 同軌）;前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| I18 | 木工 | W | 角色必填離開木工模板就沒有對象。 | 未拆單體 current_geometry.c；偏W framing-template/core-probe/parse_results.py | 木工內容的條號在未拆單體 |
| I19 | 木工 | W | 誰的端面可以頂誰，用的是邊界材、主支、副支和柱面這套木工優先級。 | 未拆單體 current_geometry.c；偏K references.inc；偏W framing-template/core-probe/gen_scenes.py、framing-template/core-probe/parse_results.py、framing-template/oracle/framing_oracle.py（共4個）；偏H app.js | 木工內容的條號在未拆單體 |
| I20 | 木工 | W | 邊界材要整條蓋住適格外輪廓，是木工覆蓋義務。 | 未拆單體 current_geometry.c；偏K references.inc；偏W framing-template/core-probe/parse_results.py | 木工內容的條號在未拆單體 |
| I21 | 木工 | W | 主支彼此同軸、邊界材與副支要垂直於主支軸，是木工方向政策。 | 未拆單體 current_geometry.c；偏K references.inc；偏W framing-template/core-probe/gen_scenes.py、framing-template/core-probe/parse_results.py；偏H app.js | 木工內容的條號在未拆單體 |
| I22 | 混合 | M | 區間伸出之後還要不要守端面，是策略；現行策略只豁免邊界材的延伸段，所以要拆開。 | 未拆單體 current_geometry.c；偏K references.inc；偏W framing-template/core-probe/gen_scenes.py、framing-template/core-probe/parse_results.py、framing-template/oracle/framing_oracle.py（共4個） | 木工內容的條號在未拆單體 |
| I23 | 混合 | M | 網格引用的追溯與重算（2026-09-18 目的翻轉）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K grid_systems.inc、references.inc、subgrid_world.inc（共4個）；偏W framing-template/core-probe/parse_results.py；偏H app.js | 木工內容的條號在未拆單體 |
| I24 | 混合 | M | 相位差守門前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K grid_bindings.inc、grid_systems.inc、modeling/__init__.py（共5個）；偏H grid-system-workspace.js | 木工內容的條號在未拆單體 |
| I25 | 核心 | K | 子網格守門是整除與容量，不讀角色。 | 未拆單體 current_geometry.c；偏K references.inc、subgrid_commands.inc、subgrid_rebind.inc（共5個） | — |
| I25a | 混合 | M | 精確等分與使用中保護是核心；被角材線引用就不得改等分，是木工放置的保護。 | 未拆單體 current_geometry.c；偏K grid_subdivision.inc、references.inc；偏W framing-template/core-probe/parse_results.py | 木工內容的條號在未拆單體 |
| I26 | 核心 | K | 擠出構造守門是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K modeling/engine.py、modeling/geometry.py | — |
| I27 | 核心 | K | 殼接合守門是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K modeling/engine.py、modeling/geometry.py | — |
| I28 | 核心 | K | 封閉與體積守門是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K modeling/engine.py、modeling/geometry.py | — |
| I29 | 混合 | M | 組合守門前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/engine.py、modeling/geometry.py；偏H space_modeling.py | — |
| I30 | 混合 | M | 擴充交易與依賴前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/__init__.py、modeling/engine.py | — |
| I31 | 宿主 | H | 輸出缺依賴就拒絕，是交換守門。輸出缺依賴就拒絕整包，是交換守門，不決定角材怎麼裁，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py；偏H model_update.py、scenario_verify.py、space_modeling.py | — |
| I32 | 宿主 | H | 執行器要宣告自己有的能力，未知就拒絕。執行器要宣告自己有的能力，未知就拒絕，是沒有木工政策的宿主機制。 | 未拆單體 current_geometry.c；偏K model_base.c、modeling/__init__.py、modeling/base.py（共8個）；偏W engineering_commands.inc；偏H engineering_bridge.inc、model_update.py、scenario_verify.py（共4個） | — |
| I33 | 核心 | K | 精確運算與容量是領域無關的幾何、來源或交易，任何模板都成立。 | 未拆單體 current_geometry.c；偏K model_base.c、modeling/__init__.py、modeling/base.py（共5個）；偏W derived_placements.inc、finish_surfaces.inc、panel_fill_layout.inc（共4個）；偏H model_update.py、space_modeling.py | — |
| I34 | 混合 | M | 版本用身分加內容指紋是核心；不得刪已引用的材料與做法版本，是木工目錄。 | 偏W engineering.inc、engineering_commands.inc | — |
| I35 | 混合 | M | 套用合法性前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏W engineering.inc、engineering_commands.inc；偏H engineering_bridge.inc | — |
| I36 | 木工 | H | 保存已發布的材料與做法版本，只有木工工程規格用得到。 | 偏K modeling/base.py；偏W engineering_commands.inc | 公理自標H |
| I37 | 混合 | M | 網格系統與配置前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K boundary_vertex_keys.inc、grid_bindings.inc、grid_systems.inc（共5個）；偏H card_reference.inc、app.js | 木工內容的條號在未拆單體 |
| I38 | 核心 | K | 參數的單位、循環與精確求值，任何模板都成立。 | 偏K parameter_types.h、parameters.inc、references.inc（共4個）；偏W engineering.inc、engineering_commands.inc；偏H parameters.js | — |
| I39 | 宿主 | H | 參數卡整張保存，包含未使用的卡。這是來源保存，不是放材。參數卡整張保存，包含未使用的卡，是來源保存而不是放材，是沒有木工政策的宿主機制。 | 未拆單體 current_geometry.c；偏K parameters.inc；偏W engineering_commands.inc；偏H engineering_bridge.inc | — |
| I40 | 混合 | M | 組構編輯守門前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏W assembly.inc；偏H assembly_bridge.inc | — |
| I41 | 木工 | H | 組構規則的保存與能力只服務木工組構。 | 未拆單體 current_geometry.c；偏W assembly.inc；偏H assembly_bridge.inc | 木工內容的條號在未拆單體、公理自標H |
| I42 | 混合 | M | 組構實例守門與保存前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K modeling/__init__.py、references.inc；偏W assembly_generation.inc、engineering.inc；偏H assembly_bridge.inc | 木工內容的條號在未拆單體 |
| I43 | 核心 | K | 斷面輪廓合法是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K section_profiles.inc；偏H section_profile_diagnostics.inc | — |
| I44 | 核心 | K | 構件在形狀內（定義推論）是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K section_profile_validation.inc；偏H section_profile_diagnostics.inc | — |
| I45 | 核心 | K | 構件互不重疊是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K section_profile_validation.inc；偏H section_profile_diagnostics.inc | — |
| I46 | 混合 | M | 尺寸、方位與座標前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K section_profile_validation.inc、section_profiles.inc；偏H section_profile_diagnostics.inc | — |
| I47 | 核心 | K | 拉伸長度（定義推論）是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K section_profile_validation.inc；偏H section_profile_diagnostics.inc | — |
| I48 | 核心 | K | 定位合法是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K section_profile_conversion.inc、section_profile_placement.inc、section_profile_validation.inc；偏H modeling_cli.py、section_profile_bridge.inc、section_profile_diagnostics.inc（共4個） | — |
| I49 | 混合 | M | 交易與依賴前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K section_profile_validation.inc、section_profiles.inc；偏H section_profile_bridge.inc、section_profile_diagnostics.inc | — |
| I50 | 混合 | M | 隔離前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 產品碼無條號 | 產品碼無條號 |
| I51 | 宿主 | H | 斷面能力的保存是幾何物件的持久化。面材規格的內容在 D40，不在這條。斷面、構件、拉伸件與定位的保存是持久化，面材規格不在這條，是沒有木工政策的宿主機制。 | 偏K modeling/base.py、section_profile_conversion.inc、section_profiles.inc | — |
| I52 | 混合 | M | 完成面與試排完整性前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/__init__.py；偏W finish_surface_types.h、finish_surfaces.inc、panel_fill_layout.inc | — |
| I53 | 混合 | M | 分層與障礙前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K references.inc；偏W finish_surfaces.inc；偏H panel_fill_bridge.inc | — |
| I54 | 木工 | W | 比對與建立不得混用門檻離開木工模板就沒有對象。 | 產品碼無條號 | 產品碼無條號 |
| I55 | 混合 | M | 引用與交易前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏W derived_placements.inc、finish_surface_types.h、finish_surfaces.inc（共4個） | 木工內容的條號在未拆單體 |
| I56 | 木工 | H | 面材試排的保存與它依賴的工程規格，是木工鋪排。 | 未拆單體 current_geometry.c；偏W derived_placements.inc、engineering_commands.inc、finish_surface_types.h（共5個）；偏H engineering_bridge.inc、panel_fill_bridge.inc | 木工內容的條號在未拆單體、公理自標H |
| I57 | 混合 | M | 單一計算與共存前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/__init__.py | — |
| I58 | 木工 | W | 裁切設定合法離開木工模板就沒有對象。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| I59 | 木工 | W | 需求合法、去重與歸屬（求值順序見 R47）離開木工模板就沒有對象。 | 產品碼無條號 | 產品碼無條號 |
| I60 | 混合 | M | 方案守恆，對每一支被使用的料逐支成立前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 產品碼無條號 | 產品碼無條號 |
| I61 | 木工 | W | 唯讀與不回寫離開木工模板就沒有對象。 | 產品碼無條號 | 產品碼無條號 |
| I62 | 木工 | H | 裁切計畫的保存是鋸切視圖，不是幾何定義。 | 偏K modeling/__init__.py | 木工條號在偏核心檔、公理自標H |
| I63 | 宿主 | H | 一個來源頁至多一個來源平面，是附件守門。來源頁的平面數量、房間記錄的歸屬與複核是附件守門，不設定角材角色或裁切，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py | — |
| I64 | 混合 | H | 第一筆交易的形狀是宿主的；第一個房間是領域起步。 | 偏H serve.py | 公理自標H |
| I65 | 混合 | H | 草稿的數量與頂點上限是宿主；對象是房間外環。 | 產品碼無條號 | 產品碼無條號、公理自標H |
| I66 | 宿主 | H | 依身分類別決定保留或重配，規則本身不指定角材。白名單在 D54。匯入時依身分類別決定保留或重配，角材白名單在 D54 而不在這條，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| I67 | 宿主 | H | 匯入要一次做完，缺能力就拒絕。匯入要一次做完，缺能力就整筆拒絕，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py；偏H serve.py | — |
| I68 | 宿主 | H | 網格草稿的唯一與孤兒規則，對象是格線。網格草稿的唯一、孤兒與曾缺失只針對格線編輯，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py | — |
| I69 | 木工 | W | 重複開間守門離開木工模板就沒有對象。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| I70 | 宿主 | H | 身分帳啟用之後，提交後與載入後都要完整。身分帳啟用之後，提交後與載入後都要完整，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| I71 | 宿主 | H | 沒有配號區段就整筆拒絕，世界不變。沒有配號區段就整筆拒絕且世界不變，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| I72 | 宿主 | H | 身分帳的保存與能力宣告，是宿主持久化。身分帳的保存、載入與去身分 dump 是持久化，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| I73 | 混合 | H | 空間模型要不要納入拉伸件是快照選擇；條文把角材納入寫在同一條。 | 產品碼無條號 | 產品碼無條號、公理自標H |
| I74 | 核心 | K | 一組來源要完整、唯一、合法，是來源圖的守門。2026-10-16 把它放在共用核心。 | 未拆單體 current_geometry.c；偏K grid_systems.inc、modeling/__init__.py、parameters.inc；偏H card_reference.inc | — |
| R1 | 宿主 | H | 同一點多個命中取最後畫的，是拾取順序。同一點多個命中取最後畫的，是拾取順序，不是幾何判式，是沒有木工政策的宿主機制。 | 未拆單體 current_geometry.c | — |
| R2 | 混合 | M | 移動參考線要重放引用它的角材（2026-09-18 拍板反轉，取代原先的凍結語意）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 產品碼無條號 | 產品碼無條號 |
| R3 | 核心 | K | 退化或不精確就拒絕、不猜，是幾何紀律。 | 未拆單體 current_geometry.c；偏K references.inc；偏W derived_placements.inc | — |
| R4 | 混合 | H | 單一 parser 是宿主；指令文法把角材、組構、鋪排寫進同一條。 | 未拆單體 current_geometry.c；偏K references.inc；偏W finish_surfaces.inc；偏H app.js、panel_fill_bridge.inc | 木工內容的條號在未拆單體、公理自標H |
| R5 | 宿主 | H | 拖曳參考線吸附到引用式的求值結果，是幾何編輯。拖曳參考線時把游標吸到合法引用式再移動，寫入的是引用式而不是角材角色，是沒有木工政策的宿主機制。 | 未拆單體 current_geometry.c；偏K references.inc；偏H reference_bridge.inc、web_bridge.c | — |
| R6 | 混合 | M | 已有 K/W 兩段。K 把端部的完整寬度、來源資格、優先規則分開驗，並把每端是否唯一留給策略。W 的 (d) 目前要求恰好一個全寬擋面。 | 未拆單體 current_geometry.c；偏K references.inc；偏W assembly_generation.inc、framing-template/core-probe/gen_scenes.py、framing-template/core-probe/parse_results.py（共5個）；偏H timber-schedule.js、timber-supports.js、timber_support_projection.inc | 木工內容的條號在未拆單體 |
| R7 | 混合 | M | 面上投影分類 = 單一「足跡 × 輪廓接觸關係」函式前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏H app.js、web_bridge.c | 木工內容的條號在未拆單體 |
| R8 | 混合 | M | 套用（apply-proj）是快照式衍生前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K model_base.c | 木工內容的條號在未拆單體 |
| R9 | 混合 | M | 只有已放置面可接收投影（R3 不猜）；平面/立面由承載面法向決定前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏H app.js、web_bridge.c | 木工內容的條號在未拆單體 |
| R10 | 核心 | K | 拆分時孔隨片重分配是領域無關的幾何、來源或交易，任何模板都成立。 | 未拆單體 current_geometry.c | — |
| R11 | 木工 | W | 拆分出來的面保持游離，講的是柱樑投影進空間之後的領域結果。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| R12 | 木工 | H | 柱與樑共用數字 id、用 c／b 前綴分開，只對這兩個木工障礙物有意義。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體、公理自標H |
| R13 | 混合 | M | 拆分時承載面輔助資料跟著含錨點的那片走（與 R10 同一條「資料跟材料走」）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K subgrid_rebind.inc、subgrid_world.inc；偏W engineering.inc | 木工內容的條號在未拆單體 |
| R14 | 混合 | M | apply-proj 逐項選片前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| R15 | 宿主 | H | 點名的項目不存在就整筆拒絕，是交易守門。apply-proj 點名的項目不存在就整筆拒絕、不部分套用，這是交易守門而不是裁切政策，是沒有木工政策的宿主機制。 | 未拆單體 current_geometry.c | — |
| R16 | 混合 | M | top_drop（邊樑整段降低）= 半平面裁切前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| R17 | 混合 | M | 貼牆柱露出面在柱遠側緣平面前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| R18 | 混合 | M | 共線、覆蓋與穩定鍵是幾何。onBoundary 怎麼對到邊界材角色是木工。核心段已寫明不由宣告角色倒填。 | 未拆單體 current_geometry.c；偏K model_base.c、modeling/__init__.py、references.inc；偏H web_bridge.c | 木工內容的條號在未拆單體 |
| R19 | 木工 | W | 由端面規則推出轉角與漏鋪，不另存。前提是木工優先級。 | 偏W framing-template/core-probe/gen_scenes.py、framing-template/oracle/framing_oracle.py | — |
| R20 | 混合 | M | 重宣告/刪除連坐前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c | 木工內容的條號在未拆單體 |
| R21 | 混合 | M | 明寫跨距兩端（between）前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K references.inc；偏W framing-template/core-probe/gen_scenes.py；偏H app.js、timber_support_projection.inc | 木工內容的條號在未拆單體 |
| R22 | 混合 | M | 相位差求值前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K grid_bindings.inc | — |
| R23 | 混合 | M | 子格推導前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K subgrids.inc | 木工內容的條號在未拆單體 |
| R24 | 核心 | K | 擠出求值是領域無關的幾何、來源或交易，任何模板都成立。 | 產品碼無條號 | 產品碼無條號 |
| R25 | 核心 | K | 殼的開閉與法向是幾何。這裡的材料角色是實體與空洞，不是角材角色。 | 產品碼無條號 | 產品碼無條號 |
| R26 | 混合 | M | 複合空間求值前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 產品碼無條號 | 產品碼無條號 |
| R27 | 核心 | K | 正交布林是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K modeling/geometry.py | — |
| R28 | 核心 | M | 衍生面的來源追溯兩段是同一件事，沒有木工政策。公理標 M 只因為現行句子留在宿主段。 | 偏K modeling/geometry.py | 公理自標M |
| R29 | 核心 | K | 標準幾何輸出是領域無關的幾何、來源或交易，任何模板都成立。 | 偏K model_base.c、modeling/engine.py、modeling/geometry.py（共4個） | — |
| R30 | 宿主 | H | 先驗來源與能力，再構造、再輸出。這是建模順序。建模先驗來源與能力，再構造，再輸出；幾何本體在別條，這條是沒有木工政策的宿主機制。 | 偏H modeling_cli.py | — |
| R31 | 混合 | M | 工程來源求值前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏H engineering_bridge.inc、model_update.py | — |
| R32 | 混合 | M | 格線按 signed k 求值是核心；求完再放角材、支撐交給擋面規則，是木工下游。 | 偏K grid_bindings.inc、grid_lattice.inc、grid_subdivision.inc（共5個）；偏H grid_binding_bridge.inc、grid_system_bridge.inc | — |
| R33 | 核心 | M | 參數求值是來源圖。宿主段寫不自動放材，是在禁止把木工塞進核心。 | 偏K parameters.inc | 公理自標M |
| R34 | 混合 | M | 組構規則流程前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 產品碼無條號 | 產品碼無條號 |
| R35 | 木工 | W | 有限角材組構求值離開木工模板就沒有對象。 | 偏K modeling/__init__.py；偏W assembly_generation.inc | — |
| R36 | 混合 | M | 剖面矩形求值前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 產品碼無條號 | 產品碼無條號 |
| R37 | 混合 | M | 拉伸求值前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/section_profile.py | — |
| R38 | 混合 | M | 簡易定位求值前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 產品碼無條號 | 產品碼無條號 |
| R39 | 混合 | M | 預覽輸出前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/engine.py、modeling/section_profile.py | — |
| R40 | 核心 | M | 拉伸件重算是幾何。空間牆只是定位宿主的一個例子。 | 產品碼無條號 | 產品碼無條號、公理自標M |
| R41 | 混合 | M | 空間層次與衍生承載面前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 未拆單體 current_geometry.c；偏K modeling/__init__.py、references.inc、subgrids.inc；偏W derived_placements.inc、finish_surface_types.h、finish_surfaces.inc；偏H panel_fill_bridge.inc | 木工內容的條號在未拆單體 |
| R42 | 混合 | M | 板片、裁切與縫位前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏W panel_fill_layout.inc | — |
| R43 | 混合 | M | 每側承接判定前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 偏K modeling/__init__.py；偏W panel_fill_support.inc | — |
| R44 | 混合 | M | 來源網格重算與值快照前段是可共用的幾何或交易，後段把木工驗收寫在同一條，要拆開。 | 產品碼無條號 | 產品碼無條號 |
| R45 | 木工 | W | 建議、預覽與建立離開木工模板就沒有對象。 | 產品碼無條號 | 產品碼無條號 |
| R46 | 木工 | H | 重開面材試排要重播板片、縫和承接，是木工鋪排的重放。 | 偏K modeling/__init__.py | 木工條號在偏核心檔、公理自標H |
| R47 | 木工 | W | 求值順序離開木工模板就沒有對象。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| R48 | 木工 | W | 排料（確定性先適配遞減）離開木工模板就沒有對象。 | 產品碼無條號 | 產品碼無條號 |
| R49 | 木工 | W | 收尾與剩料離開木工模板就沒有對象。 | 產品碼無條號 | 產品碼無條號 |
| R50 | 木工 | H | 裁切方案匯出前要重讀計量世界，是鋸切視圖。 | 偏K modeling/__init__.py | 木工條號在偏核心檔、公理自標H |
| R51 | 宿主 | H | 錨點指紋是標準 JSON 的雜湊。欄位內容由別條定義。錨點指紋只規定標準 JSON 雜湊，房間欄位的意義在別條，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py | — |
| R52 | 混合 | H | 起步交易的步驟是宿主的；建立的對象是第一個房間。 | 產品碼無條號 | 產品碼無條號、公理自標H |
| R53 | 宿主 | H | 匯入時依類別重配身分，是宿主配號。匯入時依類別重配身分與改寫引用，是配號順序，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py、parameters.inc | — |
| R54 | 宿主 | H | 網格草稿的生命週期，對象是格線編輯。網格草稿的開啟、過期、孤兒與確認只處理格線編輯，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py | — |
| R55 | 木工 | W | 重複開間求值離開木工模板就沒有對象。 | 偏K modeling/__init__.py | 木工條號在偏核心檔 |
| R56 | 宿主 | H | 一次成功提交結算一次身分，失敗不消耗。一次成功提交結算一次身分，失敗的候選不消耗序號，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| R57 | 宿主 | H | 身分引用對目前世界做唯一判定，是比對順序。身分引用對目前世界依固定順序做唯一判定，不自動改指，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| R58 | 宿主 | H | 世界外的觀察值不是定義，勾選不改世界。世界外的觀察值不是定義，勾選不改世界，採用仍走一般交易，是沒有木工政策的宿主機制。 | 產品碼無條號 | 產品碼無條號 |
| R59 | 混合 | H | 空間模型對拉伸件做一次快照求值；角色與角材選擇是木工。 | 產品碼無條號 | 產品碼無條號、公理自標H |
| R60 | 宿主 | H | 整卡的交易、求值與保存是宿主機制。2026-10-16 把它放在 H。正文沒有角材角色。整卡的建立、對調、解除與保存走同一筆候選，正文沒有角材角色，是沒有木工政策的宿主機制。 | 偏K modeling/__init__.py；偏W engineering_commands.inc；偏H card_reference.inc | — |
<!-- R15_ANALYSIS_TABLE_END -->
