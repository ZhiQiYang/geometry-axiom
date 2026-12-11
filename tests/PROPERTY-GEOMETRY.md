# Z5：幾何屬性測試、獨立差分與反例重播

本文件對應 [issue #492 工作包 Z5](https://github.com/ZhiQiYang/geometry-axiom/issues/492)，原始實作基底為 `f9c911cb17028e1fac633f15a0823f839de00ede`；J3 整合基底為 #533 `bbaf1df5abb66883f0e6b9417423b2a451290974`（與當期 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 同樹）。行為規格只取自 [公理層.md](../公理層.md)；下列測試是明列生成域內的可執行檢查，不增訂公理、不取代其他既有驗收，也不宣稱已證明所有合法 World。

本批新增一個有界的原生測試 suite、一套手動搜尋／重播介面、20 條不變量的獨立述詞，以及三類獨立差分案例。原 PR 的正式計數（6 個 unittest）與規劃成本上限（120000 ms）曾由 Native suite measurement run `46204387619` 匯入；這是歷史來源。J3 納入補強後來源已改，宣告由官方 initializer 重生為 `pending-ci-census`，只把其預設 1200 秒收緊回原 90 秒；未搬入舊成本或收據，須對最終列車正式量測（見〈正式 CI 計數與成本〉）。那份量測收據本身是 `acceptance:false`；它與本機執行結果都不能充作六個 native 分片與 complete 的整體驗收。本文所列種子、上限及案例配置是程式設定；最終交付證據須另附實際命令、原始輸出與產物指紋。

## 檔案與執行分工

| 檔案 | 責任 |
|---|---|
| [tests/property_geometry/driver.py](../tests/property_geometry/driver.py) | 啟動真正的 native bridge，讀寫逐行 JSON，限制命令及案例時間，保存命令／回應；異常結束、非 JSON 及逾時均報基礎設施失敗。 |
| [tests/property_geometry/scenarios.py](../tests/property_geometry/scenarios.py) | 由種子產生合法場景及操作序列，執行預覽、確認、取消、拒絕、undo／redo、載入及新行程重開；提供場景縮減候選。 |
| [tests/property_geometry/predicates.py](../tests/property_geometry/predicates.py) | 以公開觀測獨立執行下列 20 條述詞，回報實際檢查數、非空覆蓋及未支援域。 |
| [tests/property_geometry/differential.py](../tests/property_geometry/differential.py) | 獨立算出 grid／panel／framing 的期望結果，與真正產品回應逐值比較；提供差分案例及縮減候選。 |
| [tests/property_geometry/runner.py](../tests/property_geometry/runner.py) | 統一重播入口、失敗分類，以及限時限次、保留原失敗碼的縮減。 |
| [tests/property_geometry/controls.py](../tests/property_geometry/controls.py) | 對真產品產生的觀測做 20 個故意竄改，檢查各述詞能在正確條號報錯。 |
| [tests/test_geometry_properties.py](../tests/test_geometry_properties.py) | 固定種子 CI 候選套件；同時驗覆蓋、差分、種子重現、裁判敏感度與縮減器分類。 |
| [tests/fuzz_geometry.py](../tests/fuzz_geometry.py) | 手動 `search`／`replay`，保存搜尋摘要、原始反例、操作回應及縮減結果。 |
| [tests/diagnostics/z5_property_mutations.py](../tests/diagnostics/z5_property_mutations.py) | 手動原生產品突變工具：隔離編譯 C 原始碼、執行具名突變與恢復對照。 |
| [tests/suites.d/py__test_geometry_properties.json](../tests/suites.d/py__test_geometry_properties.json) | 新 suite 宣告；需要 `bridge`、外層時限維持 90 秒、J3 為 `pending-ci-census`；不可手填計數。 |

Python 部分只用標準函式庫。述詞不匯入產品建構器或產品驗證器，也不以產品回傳的 `validate.ok` 代替自行判定。產品的 `ok` 只用於辨識設定與協定操作是否成功；幾何期望值須另行計算。framing 差分使用 repo 既有、僅供測試的獨立 oracle，詳見後文。

## 合法生成域與操作

`scenarios.generate_case(seed, steps=8)` 回傳 `z5-scene-case/1` JSON 資料。它先選參數再執行，沒有用「丟掉失敗案例、直到抽到產品接受者」改變分布。

目前每個完整場景含一個矩形直接宿主、明選且正交的座標軸、主網格、同父 cell 的手動子網格、來源化 guide、邊界材與主支。截面同時含奇數及偶數寬度選項。另有一個小矩形直接宿主（surface 3），它的 e2 明寫為 FREE、e0 貼一支邊界材；沒有任何端面碰到那條 FREE 邊。另一個輪廓在矩形、單凹口或單孔之間選擇，透過真正的完成面／面材試排交易建立派生宿主及其邊界材。身分帳先檢查未啟用狀態，再明示啟用。

每個未縮減案例至少含八類操作：改具名規格、改主格、改角材截面、改 `canvas-pos`、物件建立／重宣告／刪除、取消預覽、非法操作拒絕、保存後載入。種類完整保留，順序與數值依種子變化；`steps` 大於八時再加入額外操作。可提交的幾何編輯在提交後執行 undo／redo，分別核對前後 checkpoint；純 `canvas-pos` 依 I14 檢查，不假設它屬於原生 World 的復原歷史。

### 刻意違規的嘗試

種子場景與上述編輯全部合法，單靠它們，產品從來沒有機會違反任何一條「必須拒絕」的規則：把規則拿掉的產品照樣通過每一條 snapshot 述詞。因此每次「非法操作拒絕」事件除了原有五行（含 redo 可達性探針），還會送出 `scenarios.illegal_attempts` 產生的 21 行，分別針對 I1、I2、I3、I5、I6、I7、I9、I10、I11、I12、I14、I18、I21、I25、I33。每一行都由案例參數與當下已提交觀測中的位置（只當輸入，不當期望值）構造成「接受即違反該條」，例如把 guide 移到角材半寬會超出宿主的位置、把另一支主支所在的軸改成 secondary、把邊界材端面所頂的邊改成 FREE。

裁判不採信產品的說法：被拒絕時以 I8 核對完整 dump、revision、身分帳零寫入；若產品接受（含先給合法預覽再確認），先對新 World 執行全部獨立述詞，讓違反的條號以 `Z5_Ixx` 具名失敗，述詞都沒抓到時才以 `Z5_ILLEGAL_ATTEMPT_ACCEPTED` 失敗。結果的 `events` 以 `illegal-attempt` 記錄實際送出的行數。

這 21 行原樣保留。`probes.py` 保存 probe-id、輸入 oracle、已知違規集合、完整回應／nested violations／首錯及 confirm/cancel；語法拒絕、複合 guard、無法重建與容量分列。原 I9 刪除探針是依賴保護，原 I33 數值探針是 D1 越界，不冒稱 I9／I33 獨立殺傷力。preview 先核零寫入，再實試非法 token 確認；confirm 拒絕也不能洗掉假 valid，另以 `Z5_INVALID_PREVIEW_OFFERED` 報錯，並取消測試自己產生的候選。三條獨立裁判負控制在 `test_z5_probe_contracts.py`，另以官方 initializer 宣告待量測、90 秒 suite。

`rejections.py` 補 I3、I8、I13、I23、I70、I72 獨立輸入契約；`witnesses.py` 的九個隔離輸入補 I7 缺 spec／成環與面外零可見段正例、I9 EOF 未放置／前向引用、無子格 I10 反序／越界、I18 省略 role、I25 160 跨度除以 3、I33 合法查詢需要 65 線但 limit=64（QUERY_CAPACITY 且沒有部分 axes）。I5／I11 從相鄰合法場景只改一個 spec，造成完整支跨孔／平行材重疊。這些是固定輸入，未宣稱完成每 seed 八個新非法隨機擾動方案。

原 CI seeds 49205、20261128、71 保留，另加 seed 0，矩形、缺角、孔三形都進操作 corpus。載入後對直接 boundary 1／3／8 的環數、環索引、逐頂點及逐 fixity 比對作者輸入，先驗集合長度，不用 zip 漏環，也不從 dump 省略形式自行補 F 冒稱原生證據。派生環與任意多孔的原生全覆蓋未主張。35 秒 scene、12 秒單場、25 秒 differential 與 90 秒 suite 限制不變。

這個域沒有任意多孔拓撲、任意所有權組構、全部 D6a 來源式、所有錯縫來源或全部容量邊界。測試若碰到述詞未支援的來源模式，必須回報 `domain_gaps`，不能把沒檢查的物件記為通過。

### 20 條述詞的觀測介面

`Bridge.snapshot()` 收集下列完整回應，額外用 Python 對場景文字的 UTF-8 bytes 算 SHA-256：

| snapshot 鍵 | bridge 命令 |
|---|---|
| `dump` | `dump` |
| `bare` | `dump-deidentified` |
| `references` | `references` |
| `objects` | `objects` |
| `identity` | `identity-read` |
| `panel` | `panel-fill-read` |

述詞本身不啟動行程，可直接呼叫：

```python
from tests.property_geometry.predicates import check_snapshot

report = check_snapshot(snapshot)
report = check_snapshot(snapshot, previous=before, event="reject")
report = check_snapshot(snapshot, event={"kind": "undo", "expected": checkpoint})
```

`checks` 是實際執行的斷言數；`exercised` 另外判斷該條是否有非空測試對象。例如空 World 的網格數小於上限，不代表網格功能已覆蓋；未啟用身分帳也不能當成有效記號覆蓋。`domain_gaps` 列出未支援情況。固定 corpus 要求無 gap，且合計 `exercised` 正好涵蓋下列 20 條。

違反條件時拋出 `PropertyViolation`，帶有 `clause`、`detail`，訊息以 `Z5_Ixx` 開頭。這是縮減器保存同一失敗的識別碼，不是公理層新條號。

## 20 條公理對照與可主張範圍

條號連結固定到上述基底的 `公理層.md`。每列是實際述詞的子集說明，不能將通過一列解讀成該條所有擴充契約都已驗收。

| SSOT 條號 | 可執行檢查 | 範圍限制 |
|---|---|---|
| [I1][i1] | 宿主 U/V/N 單位、兩兩正交、右手叉積。 | 直接 placement 的 N 依 D2 由 U×V 定義；派生 frame 的顯式 N 另行比對。 |
| [I2][i2] | 外環與孔環至少四點、非零面積、正交非零邊，排除折返、自交及非法孔相交；孔嚴格在外環內。 | 生成器只選有限輪廓家族，不是全部正交多邊形拓撲。 |
| [I3][i3] | 每個環的 fixity 長度對應邊數，值為 F/X；本木工模板未寫時按全 F 解讀。 | 不把模板的全 FIXED 預設泛化為其他領域核心。 |
| [I5][i5] | 從實際 timber 世界原點、軸、長度與 A 重建 A0 足跡，投影回宿主，再用環邊分割與精確有理中點檢查完整包含。 | 不是只查角點或 bbox；目前對象為生成域內的普通角材與派生宿主角材。 |
| [I6][i6] | 足跡端面與輪廓邊有正長度接觸時，該邊必須 F。 | 沒有端面接觸時不計為本條已覆蓋；載有角材的宿主上沒有任何 FREE 邊時也不計（全 FIXED 的 World 無從違反本條）。 |
| [I7][i7] | guide 宿主存在、offset 為 D1 精確整數；獨立套用 frame 求世界點／方向，所有觀測片段位於該線。 | 不對全部 D6a 來源式重建完整依賴圖；此處檢查可觀測幾何子集。 |
| [I8][i8] | 拒絕／取消／預覽保留完整 dump 回應與身分配號觀測；undo／redo／重開還原指定場景 bytes 與記號。 | 不將場景序列化 bytes 冒稱包含 C padding 的 World 原始記憶體；行程配號高水位不隨 undo 倒退。 |
| [I9][i9] | boundary 先於引用它的直接 placement 保存；正式快照的 timber 定義、placed 集合、references 集合一致；grid 宿主存在。 | 只在完整提交快照執行，不將尚未 place 的互動暫態當完整 World；不涵蓋所有型別的前向引用。 |
| [I10][i10] | 網格總數上限、每宿主一主格、各軸嚴格遞增與線數上限；有限確切序列位於有效 bounds。 | `from-fill` 取樣不是完整無限序列，也不要求無限來源所有線都在面內。 |
| [I11][i11] | 同宿主每對角材足跡的正面積交集必須為零；邊或點接觸可接受。 | 不把不同宿主的平面材料混成同一互斥域。 |
| [I12][i12] | 每支角材保存的 anchor 為 `at-line` 或 `at-face`。 | 不接受以自由座標取代來源錨點，也不擴充已廢除的錨法。 |
| [I13][i13] | 足跡寬長與奇數寬 +cross 分配；guide、有限 grid、無錯縫 lattice 的對齊、方向與宿主；子格足跡留在 cell。 | 來源子規則及 stagger band 未納入這個 snapshot 述詞，遇到則列 gap。 |
| [I14][i14] | `canvas-pos` 指向存在物件；改 metadata 不改其他保存定義、記號與 guide／grid／timber 幾何。 | 只能驗語義零幾何變更，不能從外部證明內部完全沒有呼叫 revalidate。 |
| [I18][i18] | 保存 role 明確合法，priority 恰在 custom 時存在，公開 role 與保存 role 一致。 | 不用顏色或名稱猜角色。 |
| [I21][i21] | 同宿主 primary 軸唯一，boundary／secondary 不與其平行。 | 沒有 primary 的狀態不算本條完整方向覆蓋。 |
| [I23][i23] | explicit／series 獨立展開後逐值比對；`from-fill` 已觀測 signed index 符合精確 affine map；保存引用與公開 grid 依賴一致。 | 不由取樣吻合推論 sample 完整，也不取代來源差分 oracle。 |
| [I25][i25] | 手動 ordinal 子格的父主格、同宿主、D19 標準相鄰四界、正跨度、1…65 精確等分、至少一軸大於 1、子線位置、cell 唯一性及正面積有效交集。 | 主格線與 bbox 邊界重合時保留標準 `min/max`；此處未生成 `lattice-cell`。 |
| [I33][i33] | 觀測的宿主、位置、尺寸及格線符合 D1 整數範圍；述詞用 Python `int`／`Fraction` 精確計算。 | 不是所有原生溢位與容量分類分支的證明。 |
| [I70][i70] | 啟用時受涵蓋物件鍵與記號一對一、記號唯一、格式及 serial 上限正確；未啟用時沒有記號。 | D34 owned 角材不在第一生成域，遇到則列 gap；同 id 不被當作同存在期的證明。 |
| [I72][i72] | 完整 dump 僅移除 identity 行與能力宣告後，須逐 byte 等於去身分 dump；內容 hash、active／capability 及保存／live 記號一致。 | 這是原生場景契約，不是完整瀏覽器 `.gcanvas` 專案與附件驗收。 |

## 真正的 oracle 差分

差分的輸入是同一份 case JSON；產品經 bridge 取得輸出，期望值由獨立路徑計算。比較的不只是 `ok`、數量或摘要 hash。

| 類型 | 獨立期望與逐值比較 | 已界定的域 |
|---|---|---|
| Grid | Python `Fraction` 按 D19a／I25a 求父 cell bounds、內線座標及裁切片段；比較完整 `grid-rule-query` 回應，包括 signed cell、axis、innerIndex、coordinate、segments、ref；並驗查詢零寫入。 | 無錯縫 REPEAT／REPEAT_PANEL 的精確整除來源子規則，含 binding 與超過 JavaScript 精確整數範圍的 signed cell 身分。大 cell 索引不等於大世界座標。 |
| Panel | 獨立用矩形區間交集求每片 body、fragment key、四角、面積、whole／cut、厚度及縫線。只依穩定 tile／seam 身分排序，仍保留全部值與重數。 | 矩形完成面、straight 鋪排、u／v 方向、不同 origin／gap／尺寸／厚度；無孔、無障礙、無交丁。 |
| Framing | 使用 [既有獨立 framing oracle](../geometry-core/framing-template/oracle/framing_oracle.py) 的 `build` 及 `check`；比對所有 member kind／rect／length、seams、marks，另檢查原生截面、role、長度、深度方向及由八頂點得到的實體 bounds。 | `flat-ceiling/2` 的矩形、四種起角及兩種方向，固定明選材料參數；尺寸族不需要 seam retreat 或 R-butt。oracle 自己若回 conflict、core limit 或 checker 失敗，分類為入域失敗。 |

Framing 這條路徑驗的是實際產品 preview 的幾何與取消零寫入，不宣稱已驗所有 framing 提交流程。一般場景生成另有真提交、派生宿主、undo／redo 與重開。表中三類差分與 20 條 snapshot 述詞各有範圍，不能互相灌入未執行的覆蓋數。

## 重播、序列化與身分

依 [D61][d61]，每次執行與整體重開後都要用新的密碼學亂數區段。實作以 `secrets.token_hex(16)` 設定 epoch，並在失敗操作紀錄中保留實際命令。**種子固定幾何、參數及操作順序，不固定跨次執行的身分記號或含身分 scene bytes。** 重播反例會取得新 epoch，重現的是同一輸入及失敗條件；不能為了讓不同執行的整份 dump 相同而重用 nonce。

在同一次執行內，undo／redo 逐 byte 比對對應 checkpoint 的保存場景及記號。身分帳是 World 的一部分；epoch 與行程 `nextSerial` 是 session 配號狀態。復原保留已消耗的序號高水位，重開只載回既有記號，不重新配號；整體載入之後再設定 fresh epoch。新行程 cold reopen 再次載入同一場景，以排除只依賴舊行程快取的往返結果。

`.scene` 保存的是 native dump。此處的 byte 相等不包含 C 結構 padding、行程記憶體、完整 `.gcanvas` 專案附件或作業系統檔案對話框。不能把它改寫成那些層面的驗收。

拒絕案例除比對完整 scene、revision、身分帳與配號狀態，也先建立可觀察的 redo 標記，再 undo、執行非法操作，接著要求 redo 仍能到原標記、undo 仍能回到原 World。這比只看 `history_changed:false` 多驗了一條實際可達路徑；它沒有直接讀取 raw history memory，也沒有證明任意深度歷史中的所有隱藏空步都不存在。

## 反例縮減

搜尋遇到語義失敗，先把原始 case、錯誤及命令／回應寫入 `failure.json`，才開始縮減。`runner.minimize_native` 逐一重播候選，只有**同一個原失敗碼**再次出現才接受縮減；設定失敗、未知 schema、觀測失敗、oracle 入域失敗、另一條斷言、行程 crash 或逾時都不能冒充原反例。

場景縮減刪除整段操作，或縮小平移、尺寸與事件參數，保留初始依賴骨架。差分縮減降低 origin、cell 身分、binding anchor、分割數或矩形尺寸；整除條件與最少細分軸等已知前提在候選生成時保留，其餘由相同的 oracle／設定檢查守住。

縮減最多嘗試 80 個候選，並受 `--shrink-seconds` 與搜尋剩餘時間共同限制。報告中的 `locally_minimal` 只有在候選域走完、沒有未定候選且最後重播仍有原失敗時才為真；它是這組有限縮減規則下的局部最小，不是全域最小。`budget_exhausted`、`inconclusive_attempts` 與 `replay_verified` 必須一起閱讀，不能只看到檔名中的 minimum 就宣稱已找到最小反例。

## 固定種子套件與手動長跑

所有命令從 repo 根目錄執行。預設透過 [tests/_bridge.py](../tests/_bridge.py) 查驗 fresh binary 及 sidecar；沒有可信 binary 時依既有建置規則處理，不能以舊 exe 或 SkipTest 當通過。手動 `--bridge` 是刻意提供實驗 binary 的入口，只記錄其 SHA-256，不替呼叫者證明該 binary 的來源新鮮度。

### CI 候選套件

```bash
python3 -B tests/run_all.py --build \
  --measure-suite py:test_geometry_properties \
  --report /tmp/z5-native-measure.json
```

固定設定包括：場景種子 `49205`、`20261128`、`71`，每個 10 個事件；差分種子 `49205`、`1`、`20261128`，每個產生 9 個案例。場景組自身限 35 秒，差分組限 25 秒；新 suite 外層時限 90 秒。這些是新增套件的預算，沒有擴大既有 suite 或 child timeout。正式規劃成本上限 120000 ms 來自 run `46204387619` 的量測；改動本套件或生成器後的實際耗時仍以 CI 分片收據為準。

套件輸出 `Z5_SCENE_COVERAGE`、`Z5_DIFFERENTIAL_COVERAGE`、`Z5_CHECKER_CONTROLS`，分別保留述詞實際檢查數、差分物件數與裁判對照結果。這些數值不是 registry 的 unittest 計數，也不能拿來推估 CI 耗時。

### 手動搜尋與重播

```bash
python3 -B tests/fuzz_geometry.py search \
  --seed 49205 --cases 300 --steps 12 --seconds 120 \
  --shrink-seconds 30 --out /tmp/z5-search

python3 -B tests/fuzz_geometry.py replay \
  /tmp/z5-search/failure.json --seconds 30
```

`--out` 使用新的執行目錄；已有 `summary.json` 或 `failure.json` 時工具拒絕覆寫。每四個 case 有一個完整場景操作序列，另外三個來自 grid／panel／framing 差分串流。案例總數不因失敗、逾時或產品拒絕而默默減少。

`search` 預設 `--seed 49205`、`--cases 300`、`--steps 12`、`--seconds 120`、`--shrink-seconds 30`。`--steps` 至少為 8；`--shrink-seconds 0` 可停用縮減。單個搜尋案例最多 25 秒，亦受剩餘總時間限制。`--seconds` 從 binary 取得後開始計搜尋及縮減，不是編譯整個產品的總時限。長跑可明示增加案例數與時間，仍須保留有限上限，例如：

```bash
python3 -B tests/fuzz_geometry.py search \
  --seed 20261128 --cases 10000 --steps 20 --seconds 3600 \
  --shrink-seconds 60 --out /tmp/z5-search-long
```

`summary.json` 記錄 seed、要求／完成數、source HEAD、binary SHA-256、結果、耗時及差分總量。`failure.json` 保留原 case；若完成縮減，另有 `minimum`。`replay` 可讀該檔、含 `case` 的記錄，或直接 case JSON；存在 `minimum.case` 時優先重播它。要重新檢查原始案例，可另存原 `case` 為 JSON 再 replay。

| 結果 | exit code 與解讀 |
|---|---|
| `passed` | 0；要求的案例全部完成，且沒有 domain gap。 |
| `property-failure` | 1；出現具名語義斷言，仍須判讀原始證據才能認定產品缺陷。 |
| `budget-exhausted`、`domain-gap`、`setup-or-infrastructure-failure` | 2；不算通過，也不算有效突變擊殺。 |

`replay` 失敗輸出使用 `status: failed`，另附 `code`；語義失敗 exit 1，其他失敗 exit 2。檔案讀寫錯誤也不能列為幾何反例。

手動工具以命令及候選 deadline 管理搜尋預算，並有有界的子程序關閉步驟；純 Python oracle 計算及 JSON 寫檔收尾沒有額外的硬性中斷程序。因此這是搜尋預算加收尾，不保證整個 CLI 在同一個 wall-clock 瞬間終止。需要嚴格外層時限時，應由程序監督器控制；CI 的新 suite 已另有 90 秒外層時限。

## 裁判竄改與產品突變分開記錄

`controls.check_controls(snapshot)` 要求一份真正已提交且身分帳啟用的標準生成場景觀測。它不讀暫存 fixture、不替產品製造期望幾何，也不修改呼叫者提供的快照。對 20 條逐一驗「原觀測通過 → 竄改後恰在指定 `Z5_Ixx` 失敗 → 恢復後通過」。例如移出宿主、錯誤角色、非標準子格細分或重複身分記號。回報的 `outcomes: [0, 1, 0]` 是**述詞結果**，不是子行程 exit code；`product_mutations` 固定為 0。

真正的產品突變另用：

```bash
python3 -B tests/diagnostics/z5_property_mutations.py \
  --out /tmp/z5-product-mutation
```

這個工具從編譯器取得實際 include closure，複製到 checkout 外的新目錄，注入 `--mutation` 指名的產品突變（預設第一個）。它依序重新編譯原版、突變版、恢復版，要求三次 probe 的**真 exit code** 為 0／1／0，且突變階段只能紅在該突變指定的斷言。編譯錯誤、crash、逾時或錯誤斷言均屬 blocked。原碼與裁判指紋須保持一致。

| `--mutation` | 產品改動 | 重播案例 | 唯一接受的紅 |
|---|---|---|---|
| `Z5_M01_SUBDIVISION_PLUS_ONE` | `geometry-core/kernel/grid.c` 的細分座標 `+1` | grid 差分（種子 49205） | `Z5_GRID_ALL_VALUES` |
| `Z5_M02_FREE_EDGE_END_ACCEPTED` | 原 6 替換式、8 occurrences 集合；contact 的兩處是候選過濾，並非直接拒絕 guard | 場景（種子 49205、10 個事件） | `Z5_I6` |
| `Z5_M03_PARALLEL_SECONDARY_ACCEPTED` | `member_reference.c` 不再拒絕與主支平行的 boundary／secondary | 同上 | `Z5_I21` |
| `Z5_M04_FAILED_LOAD_ADVANCES_REVISION` | 失敗載入仍推進 revision | I8 保全 redo／undo | `Z5_I8` |
| `Z5_M05_WRONG_GUIDE_AXIS_ACCEPTED` | 移除 guide 軸檢查 | I13 同數值錯軸 | `Z5_I13` |
| `Z5_M06_PARENT_CARDINALITY_CHANGE_ACCEPTED` | 仍有 child 卻改父線數 | I23 不動既有兩界 | `Z5_I23` |
| `Z5_M07_DUPLICATE_INCARNATION_ACCEPTED` | 不同 key 接受相同記號 | I70 active dump 單處重複 | `Z5_I70` |
| `Z5_M08_INFER_MISSING_IDENTITY_CAPABILITY` | 靜默推斷缺少能力宣告 | I72 只刪 requires | `Z5_I72` |
| `Z5_M09_HOLE_CROSSING_ACCEPTED` | 共用包含原語略過孔 | I5 between 上下支撐跨孔 | `Z5_I5` |
| `Z5_M10_PARALLEL_OVERLAP_ACCEPTED` | 保留橫向支撐，略過同向障礙及兩個 pair 檢查 | I11 中線 200／210、寬 20 | `Z5_I11` |

M02、M03 是「拿掉拒絕規則」的突變：只有在生成器送出違規嘗試時，述詞才有東西可抓。加入違規嘗試之前，這兩個突變的場景 probe 以 exit 0 通過（工具回報 blocked）。

其 `report.json` 明示 `acceptance: false`，保留 compile／probe 命令、輸出、來源與 binary 指紋。它是手動敏感度證據，不能填入或冒充既有正式 mutation 收據。20 個觀測竄改與這些 C 突變的數量、失敗碼與退出碼必須分表呈現。

`tests/diagnostics/z5_free_edge_ablation.py --out /tmp/z5-free-ablation` 保留八處全撤，再逐次只恢復一處，另試 u 終端三處候選集合。四個 fixture 分開 u 終端、u 起端、v 終端、between；全撤 bytes 必須等於原 M02。每輪保留完整命令、首錯、來源與 binary hash。此 witness 未用到某處不等於產品死碼。以上是宣告，實際殺傷以 raw 輸出為準；編譯、逾時、錯 marker 都是 blocked。

## 正式 CI 計數與成本

J3 當期宣告保持待量測，不附任何成本或採入原件。以下只記原 PR #500 的歷史，不能把舊量測沿用為本列車驗收；本列車亦未攜入下列歷史檔案。這些歷史檔案曾由 `tests/native_registry.py --import-suite` 產生，不是手填。

| 項目 | 原 PR 歷史值與來源 |
|---|---|
| 計數 | [tests/suites.d/py__test_geometry_properties.json](../tests/suites.d/py__test_geometry_properties.json) 的 `expected` 為 `count: 6`（unittest）。 |
| 成本 | [tests/native-costs.d/py__test_geometry_properties.json](../tests/native-costs.d/py__test_geometry_properties.json) 的 `planning_upper_ms: 120000`。 |
| 原件 | [Native suite measurement](../.github/workflows/native-suite-measure.yml) run `46204387619`、job `141163583503`、artifact `15287121749` 的 `report.json`，量測的 checkout 是 `e20190687cad97214a232974da51ee214778926d`；原件保存在 `tests/registry-evidence/native/93fa341b80c3fa6f1d7526002add879a09124803e7c4b82ad7e51ec02a4b97a9.json`。 |

可主張的範圍：

- 那份量測報告是 `acceptance=false`、只量這一個 suite。它證明該 checkout 上 6 個測試通過及其耗時，不等於十二個 native 分片與 `native complete coverage` 全過；後者以各 head 當次 `Geometry integration` 的分片收據為準，本文件不代為宣稱。
- 收據綁定 suite 宣告與 `tests/test_geometry_properties.py` 的內容雜湊。改動那個檔案或宣告後，registry 會以 `R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION` 拒絕，必須重新量測並匯入。`tests/property_geometry/` 下的生成器、述詞與差分模組不在這個綁定內，改動它們不會讓收據過期，但也表示收據量到的耗時不含之後的改動。
- 新 suite 已有宣告，不要重新執行 `--init-suite` 覆蓋它。

需要重新量測時，遵照 [tests/FRAGMENTED-REGISTRIES.md](../tests/FRAGMENTED-REGISTRIES.md)：

1. 在具有最終候選程式的分支上派發 Native suite measurement，`suite` 精確填 `py:test_geometry_properties`。保留真 run、job、artifact 身分及原始輸出。
2. 有官方 artifact 存取權限的執行者，使用真 ID 導入；`Z5_PLANNING_UPPER_MS` 由該次實測合理設定，須嚴格大於報告中的毫秒且小於 1200000。以下變數是需要由原件填入的輸入，沒有預設或虛構數字：

   ```bash
   python3 -B tests/native_registry.py --import-suite py:test_geometry_properties \
     --run-id "$Z5_RUN_ID" --job-id "$Z5_JOB_ID" --artifact-id "$Z5_ARTIFACT_ID" \
     --member report.json --planning-upper-ms "$Z5_PLANNING_UPPER_MS" \
     --out /tmp/z5-native-import-stage
   ```

3. 工具在線核官方來源，輸出到 checkout 外的新 stage。將 stage 原樣採入，不手填 expected count、cost 或 artifact digest，再按 registry 文件跑一致性檢查與正式 suite，最後等待正式分片及 complete。

本機結果、手算計數與本文件都不能取代上述原件。

## 證據交付與缺陷狀態

最終證據應附上固定基底、候選檔案指紋、fresh binary 來源及 SHA-256、每項實際命令與 exit code、原始 suite 輸出、搜尋摘要、反例與縮減旗標、兩類敏感度對照，以及 CI 真原件的導入狀態。本文不預填執行耗時、通過數或突變結果；以所附原件為準。

本片未新增產品缺陷判定，因此問題修復所需的 P 項回歸證明不適用。故意竄改觀測、人工 C 突變、設定失敗或未支援域都不能改稱已找到的產品 bug；若後續搜尋找到可重現缺陷，再保存原始與縮減反例，按該缺陷另做修復前失敗／修復後通過的回歸證據。

[i1]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1235
[i2]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1236
[i3]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1238
[i5]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1255
[i6]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1263
[i7]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1265
[i8]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1279
[i9]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1337
[i10]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1351
[i11]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1377
[i12]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1386
[i13]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1395
[i14]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1415
[i18]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1440
[i21]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1468
[i23]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1487
[i25]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1529
[i33]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1604
[i70]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L2047
[i72]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L2065
[d61]: https://github.com/ZhiQiYang/geometry-axiom/blob/f9c911cb17028e1fac633f15a0823f839de00ede/公理層.md#L1157
