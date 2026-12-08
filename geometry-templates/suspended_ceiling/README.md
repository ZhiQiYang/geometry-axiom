# Z6：明架懸吊天花的第二領域試套

這是 issue #492 工作包 Z6 的**程式級架構驗證**，交付在 issue #386。
原始 Z6 基底為 main `f9c911cb17028e1fac633f15a0823f839de00ede`；J3 整合基底為
`bbaf1df5abb66883f0e6b9417423b2a451290974`，依序接在 L4、X3、X4 之後。
不新增 App 入口、正式 World 物件、scene／專案格式或施工能力；不推進需求帳功能列的 L0–L5。
本 Z6 切片未改公理、核心實作、宿主或木工模板。`geometry-core/domain-decoupling/`
下只新增三份 W 層來源登錄片段，並不是修改核心算法。

## 1. 試金石與證據的意義

領域是**擱置式明架 T 龍骨天花**：主龍骨、跨接副龍骨、600 模數時的短副龍骨、
吊點及周邊 L 收邊。板放在支承翼緣上。它的板件不使用第一模板的釘固、主支裁切優先、
`timber`、固定矽酸鈣板或 R43 木工支承 evaluator。

`oracle.py` 接受顯式規格，產生每支構件、每個吊點及每塊板的座標、身分與關係。
`geometry_program()` 真正建立公開 K 的 typed Program；每個構件及板件都交
`geometry_kernel.evaluate` 求閉合 mesh、體積、世界範圍與來源追溯。
不是只驗房間矩形就把後續自製計算稱為核心驗證。
格線、主骨列與吊點的等距展開由 `grid_client.c` 轉接既有公開 C K
`geo_lattice_window`；Python 不另寫等距座標列算法，也不編譯或搜尋其他模板。

所有型材截面是**輸入明寫的理想正交剖面**；隨附夾具是合成研究資料。
龍骨端點與長度是連接軸之間的協調跨度，**不能當作商品支數或裁切料長**。
接頭區保留名義幾何相交，不做 UNION，不宣稱全場無實體干涉；扣片、折邊、接頭孔、
壁邊高差、吊件實體及商品段長拼接均未建模。這些限制保留在缺口表，不能從閉合 mesh 推出施工合格。

## 2. 現場規則、物理理由與既有核心概念

外部手冊是選擇研究場景的證據，不是 repo 的 SSOT，也沒有改動既有公理。

| 現場事實／本片檢查 | 物理理由 | 既有核心映射與責任 |
|---|---|---|
| 明架系統區分主、副 T 構件、吊件及周邊角材；Rockfon 示例為 24 mm 明露面、38 mm 高型材 [R, PDF 2–3頁] | 角色與連接方式影響排法，不是單一木方陣列 | D3(K) `RegionDef`、D2 `FrameDef`、D20 `ExtrusionDef`；角色、商品規格留模板 |
| 板抬過格架後擱在主副骨；邊部副骨的切端落在收邊上 [A, PDF 1、5–6頁] | 板邊需要實際翼緣搭接；軸線接觸不等於有足夠支承寬度 | D3(K) 區域與 D4(K) 位姿；模板記四邊支承 ID，checker 用板與翼緣區間交集重算搭接；不套釘固規則 |
| 模數與板淨尺寸不同：Knauf 表中 600×600／600×1200 有 595×595／595×1195 mm 公制品項 [K, PDF 2頁] | 板要能放入格架，淨尺寸、格孔與支承寬度不能混成一個數 | D1 整數入值、D31 精確量；`module`、`panel.size`、左右間隙分開，沒有通用「減5」預設 |
| Rockfon 提供不同模數的格架配置，示例主骨／吊距為1200 mm，端部另有450 mm要求 [R, PDF 5、13頁] | 吊點是主骨受支承的連接位置；端部懸臂與跨距都要受限 | D10(K) 的公開 `geo_lattice_window` 展開等距列，D2映射吊點；模板檢查顯式間距／端距，不把座標合格當成承載力合格 |
| 周邊收邊需固定，主副骨有連接，板擱置不代表整套沒有固定件 [A, PDF 1、3–5頁] | 物件相交不能證明扣接、錨固或傳力有效 | `SourceKey`／`DefinitionValue` 可保留模板規格；支承、吊接與構件身分在模板輸出，不新增核心鋼架 enum |
| 板可拆仍有上方安裝深度等條件 [R, PDF 7頁] | 有淨空不代表已驗過板件移動路徑 | 本片只輸出安裝位置；拆板運動、機電、載重、防火與抗震均未驗 |

[R]: https://www.rockfon.co.uk/siteassets/commerce/en-gb/grids/documents/documentation/installation-guides/uk-installation-guide-rockfon-system-t24-e-click-51_d_10_2019.pdf
[A]: https://www.armstrong.com/content/dam/armstrongceilings/commercial/north-america/technical-guides/installing-suspended-ceilings-guide.pdf
[K]: https://knauf.com/api/download-center/v1/assets/087c3be1-1322-4763-a49d-bc76d04a3202?download=true

這三份來源各自證明上述事實；**沒有確認 Knauf 板與 Rockfon 格架的商品相容性**。
夾具內 1 mm 翼緣厚、2 mm 腹板、15 mm 板厚、8 mm 最低搭接、400 mm 首吊點／吊長等，
只是全部顯式可改的合成測試輸入，沒有宣稱來自某一認證系統或可直接施工。

## 3. 第一片的完整有限契約

輸入 schema 為 `suspended-ceiling-research/1`。完整可執行範例在
`tests/fixtures/z6_suspended_ceiling.json`；沒有省略欄位時的隱含尺寸。

- `room`：正交矩形寬、深及世界原點，無孔、凹角、柱樑與高度變化。
- `module`：只收 `[600,600]` 或 `[1200,600]`；`grid_origin` 指明第一條內部格線。
  本研究 profile 的主骨沿局部 y、以1200 mm間距從第一條 x 格線起排。
  x 模數600時，交錯的中間線是短副骨；x模數1200時，所有內部 x 格線都是主骨。
  副骨於內部 y 格線跨接兩支主骨或主骨與周邊；短副骨於相鄰 y 格線間分段。
  角色選擇是有限候選生成政策，座標列一律委由 C K 求值；沒有建立或宣稱重現
  D29／D30 的正式 World 格網來源物件、參數式或細分功能。
- `tee`／`trim`：理想 T／L 正交截面的各個尺寸。T 的翼緣及腹板寬取偶數，
  以現行整數毫米表達置中截面；奇數置中所需半毫米不會取整放行。
- `panel.size`：全板淨尺寸；`panel.inset`：x、y低側間隙；高側間隙由模數減淨尺寸再減低側間隙。
  兩側都必須離開直立腹板；裁邊板按所在格的實際跨度縮小。
  `min_bearing` 是供值的研究門檻，不是內建的安全標準。四邊逐邊保留支承件 ID 與搭接數值。
- `suspension`：顯式首吊點、最大吊距、最大端距及向上的吊長。
  生成器由首點按最大間距排點，必要時另補末端點；checker 接受其他同樣滿足間距限制的排法。
  上端只是同 x/y 的理想錨點位置，沒有屋頂實體或錨固能力證明。
- 不隱藏極窄邊格：格跨度必須大於兩倍最大支承伸入量，否則 `Z6_SCOPE_SLIVER`。
  至少一支主骨；超過完整 K 程式預算（每個實體2節點、現行 `Limits.max_nodes=512`）
  或研究吊點上限512則 `Z6_CAPACITY`。沒有提高核心限制或分批假裝全場聯合驗證。
- 全部來源與幾何入值遵守 D1；float、bool 假數字、超界、未知欄位與不支援模數明確拒絕。
  函式無正式 World 或外部寫入，拒絕不改傳入規格。

輸出 schema `suspended-ceiling-layout/1`，包含 `grid`、`members`、`hangers`、`panels`、
規格 digest。每支構件有局部／世界端點、方向、角色、協調跨度及剖面種類；吊點有主骨關聯及上下端；
每塊板有格範圍、淨範圍、尺寸、四邊支承與搭接量、厚度與 `lay-in`。
`geometry_program()` 以完整規格的 `DefinitionValue` 作來源，每個 frame 透過
`DEFINITION_REQUIRED` 依賴它；逐個 `ExportRoot.output_tag` 保留構件身分。
因此吊長等不改實體的規格變動，也不會在來源／snapshot 身分中消失。
adapter 接受的是同一規格的 canonical provider 輸出；過期摘要、改名或改端點順序等
非canonical輸入會明確回 `Z6_LAYOUT_SOURCE`，不把舊幾何掛上新來源。
獨立checker只驗幾何關係，仍容許等價端點方向、ID改名及其他有效吊點排法；
它的通過不是將任意layout當成本provider原件的授權。

## 4. 主要產出：想用核心卻用不了的清單

| ID | 想做的事與實證 | 根因／分級 | 最小處理 |
|---|---|---|---|
| G1 | 0.5 mm 剖面頂點、595板在600模數中對稱各2.5 mm；實跑皆 `INVALID/COORD_RANGE` | **若要精確詳細幾何，必須改核心及 D1，僅設計。** 不是木工特判；有理參數不等於有理幾何入值 | 另立版本化精確有理座標能力，保留目前整數能力原樣；不可偷偷以0.1mm為新單位，也不可round。此片明寫2／3 mm非對稱間隙 |
| G2 | 斜撐／斜吊件的非正交框架與斜邊；實跑 `FACE_FRAME`／`REGION_EDGE` | **要精確實體時必須擴充核心與 D2／正交區域契約，僅設計** | 先定精確可支援的非正交幾何類別、拓撲與能力拒絕；任意旋轉涉及新的精確數系，不以浮點近似混入現有K。圓線實體也不在本片能力 |
| G3 | 吊線想作正式 wire mesh／可選取線物件；`ValueType`／node definitions 沒有此公開輸出 | **本包其實不需要改核心**，題目要求吊點 | 用 D2 精確座標輸出兩端；不可用零厚度 box 冒充。將來正式線物件須另訂 K／H 契約 |
| G4 | 沒有現成鋼架「擱置／扣接／吊接」物件 | **模板介面即可** | 型別、支承 ID、間距、搭接門檻與供應商相容性由模板保留並驗。`DefinitionValue` 已可保留不透明完整規格；不新增鋼架核心 enum |
| G5 | `timber`、D36的種類、D40板規格看似不接受金屬T型材 | **其實不需要改核心**；這是固定第一模板的契約／命名 | 直接使用公開 K `RegionDef → PlacedRegionDef → ExtrusionDef`。已實際算出非矩形T／L，不冒充D7木方，也不放寬既有App物件 |
| G6 | 完整場景2節點／件會碰 `Limits.max_nodes=512` | **模板介面與有限拒絕即可** | 先預算再建構，限制內全場一次求值；更大案例未驗，不提高Limits |
| G7 | 現有 `ProgramSession` 沒有新模板 validator callback | **本包無狀態oracle不需要它**；未來權威候選整合仍有接口工作 | 不聲稱模板檢查已進App preview／confirm／history。若後續做有狀態provider，須另驗同一候選內的全約束與原子提交 |
| G8 | 商品段長、拼接／扣片、孔距、周邊高差、支承及錨固能力沒有可通用推定值 | **模板介面／產品資料即可；細節中非正交或分數實體另受G1/G2限制** | 本片保留協調跨度而非製造料長，未模型化的接頭不補假值，不把體積或接觸當成承載力驗證 |
| G9 | 全域 architecture 的 W→W 規則容許新模板依賴其他模板 | **研究守門即可**，無需改核心／全域方向表 | 新增閉合 import 邊界、反向引用負控，且真跑只有 K＋本模板的隔離樹；兩支 Python 來源各新增W片段，漏登錄仍會被原Scanner拒絕 |
| G10 | 新目錄不在 `searchRoots.python`，直接相對 import 會被現有掃描器拒絕 | **模板檔案介面即可** | constructor與K adapter同檔，checker自足，兩者不互import；測試用檔案載入。未改根manifest或增加掃描豁免 |
| G11 | Python公開K沒有等距列facade，直接用Python range會複製K的D10算法 | **模板轉接即可；本片已實際驗證** | 新增極小C client，只連結未改的K `geometry.c`／`grid.c`並呼叫公開 `geo_lattice_window`；Python透過顯式執行檔與5秒有界子行程傳送整數，不改K也不借木工helper |

### 只設計的核心擴充邊界

G1／G2 是未來「更詳細的金屬構件模型」才需要的能力，本片不依賴任何未核可條文。
最小方向是**新增可辨識版本的幾何能力**，而不是改掉所有既有輸入的含義：
來源數值需保留約分後的精確 numerator／denominator、明確mm單位、範圍及資源限制；
frame、區域、拉伸、布林、來源圖、canonical序列化與交換皆須相同數系；舊格式不能靜默升級。
不具能力的執行器必須在幾何入值前拒絕。G2還需獨立界定可精確支援的方向／曲線集合，
不能以「已有有理數」推論任意旋轉或圓弧都已解決。

本包僅交這份最小設計；**沒有把它當成已採納新條文**。若將來開此產品片，須先提出
D1／D2、相關不變量與保存／能力條文的完整逐條候選全文，取得使用者核可後才能實作。
本片沒有需使用者先拍板才可套用的依賴。

## 5. 重跑、獨立性與切片

從 repo 根目錄：

```sh
cc -std=c11 -O2 -Werror=implicit-function-declaration geometry-templates/suspended_ceiling/grid_client.c geometry-core/kernel/geometry.c geometry-core/kernel/grid.c -o /tmp/z6-grid-client
export GEOMETRY_Z6_GRID_CLIENT=/tmp/z6-grid-client
PYTHONPATH=geometry-core python -B geometry-templates/suspended_ceiling/oracle.py tests/fixtures/z6_suspended_ceiling.json
PYTHONPATH=geometry-core python -B geometry-templates/suspended_ceiling/oracle.py tests/fixtures/z6_suspended_ceiling.json --geometry
python -B tests/test_z6_suspended_ceiling.py -v
python -B tests/diagnostics/j3_z6_withdrawals.py --out /tmp/j3-z6-withdrawals
```

建置一次client並明確指定後，第一條Python命令輸出完整協調配置；第二條真正求值後附每件的閉合狀態、體積與世界範圍。
CLI只摘要mesh；Python API的 `evaluate_geometry()` 保留完整K求值結果與來源。
這是研究輸出，不是現行App的公開命令或可保存物件。

checker 只import標準庫hashlib／json，沒有 import constructor、K helper 或別的模板；它驗格線局部間距／兩端、
角色幾何／區間覆蓋、板四邊支承及真交集搭接量、板內部相交、吊點關聯／間距與世界座標。
另驗完整實體的D1世界範圍、節點／吊點容量與規格摘要；用不同有效吊點排法及打亂清單順序驗它不是偷偷重跑生成器。
測試包含兩種模數、裁邊、1764組1mm掃描、輸出負控、真K逐件體積／範圍／來源、
拒絕探針、模板→其他模板與核心→本模板的依賴負控，以及物理移除其他模板與宿主的子行程。
J3 的診斷入口另外逐相重跑 12 個具名撤回，包含真正 C K 格線偏移及模板／checker／
來源身分的撤回。它沿用 X4 結構化 assertion 判別器，不因 log 含 marker 就計為 killed。
依賴方向兩項是有效 Python 內的靜態禁止引用，刻意不以匯入失敗冒充 guard 紅；
全部只改隔離副本，原始執行輸出與本機觀測保存在 `--out`，不作正式 CI 收據。

交付順序：**T1（測試＋輸入夾具＋工具生成的suite片段）→ P1（本模板＋README＋
小型C格網轉接器＋精確gitignore放行＋各自架構來源片段）**。只T有具名的缺第二模板契約斷言；P後須全綠，
具名撤回必須仍在正常斷言紅，不能以 import／setup error 算成功。

後片只列方向，等待本片套用結果：供應商完整資料與端接／stock segmentation，
再評估正式provider候選接口。沒有自動授權核心擴充或App第二模板。

## 6. 合流與證據責任

J3 的 X3 切片將矩形截面聯集搬入 K；本 Z6 切片與它無直接檔案交集，
也不使用該新增 C API，但兩片必須在同一個最終 K 樹重跑守門。
原始 open PR 盤點中的 `.gitignore` 交集為 #468、#477、#488、#213；本片只加自己四檔的精確放行，
不是擴大整個templates目錄的允許範圍。

新 suite 由 `tests/native_registry.py --init-suite` 產生，仍是 `pending-ci-census`、
`acceptance=false`。套用端須用正式 Native suite measurement 真量測／採入count及cost；
本地測例數不冒充CI成本。新增來源／登錄改變架構input closure，正式架構證據應由原工具重跑採入；
相關突變freshness由原 `--check` 判定，若 stale就依原工具真跑。未手改任何正式衍生收據、
`tests/mutants_results.json`、歷史架構scan／report或閱讀器。

未驗：正式CI census／成本與完整CI、Windows、Chromium、其他PR的任意合流、真商品型材與接頭、
錨固／力學／消防／抗震、拆板運動、native provider／專案保存／App交易。
實際本地命令、結束碼、T／P雜湊與具名0／1／0原件見 issue #386 的Z6交付索引。
