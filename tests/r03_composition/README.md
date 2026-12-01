# R03 組合 oracle（issue #492／Z2）

這是一套以 main `f9c911cb17028e1fac633f15a0823f839de00ede` 為基底的**測試與研究工具**。它以一份輸入、一條生成管線及一個獨立檢查入口，核對矩形、凹室、普通孔、真 RC 柱、FT02 與 R-butt 的組合。沒有產品入口、沒有 World 提交，也不改配方或舊專案；所有結果 `product_authorized=false`。

## 輸入與執行

`cases.base_case()` 是明確列值的測試向量，數字來自固定 G 夾具，不能當作產品預設。完整輸入必須提供：

- `schema=r03-composition/1`、`room.outer` 正交外環及具型別 `obstacles`。
- 板、木層起點 `ceiling_z`；`parameters` 包含 P、L、gap、w、h、t、M、min_piece；毫米整數不接受 bool 或 float。
- 精確 `threshold={num,den}`；`layout.corner` 是固定 x/y 框架的四角，`lengthAlong=u|v` 是板長方向。
- `policies` 必填退縫 none/ft02、R-butt 布林、fixed_jig/legacy_common、reject/g_research 孔規則。
- `limits` 明填木料、實際連通板片及每軸縫數的上限，不得高於 512、4225、64。不截掉超量輸出來偽裝成功。

一般使用只呼叫 `api.evaluate(case)`。它先產生完整診斷候選，再執行獨立檢查；構造診斷非空、檢查失敗或能力不足均為 `rejected`。只有完整候選且所有本包檢查通過才是 `geometry_ok`，仍只代表研究幾何。前置輸入已拒、根本未構造者明寫 `independent_check_status=not_constructed`，不能算檢查通過。

```sh
# 新 suite 的本機測試；正式 count/cost 尚待 CI 量測。
python3 -B tests/test_r03_composition.py

# 有界完整掃描，out 必須是新目錄；已有 1200 秒硬上限，不修改既有 suite 時限。
python3 -B tests/r03_composition/scan.py --profile full --jobs 4 --out /tmp/z2-full

# 快速研究抽樣，不取代完整掃描，也不取代產品驗收。
python3 -B tests/r03_composition/scan.py --profile ci --jobs 4 --out /tmp/z2-ci

# 真來源撤回；每項保存原碼綠／撤回紅／原碼還原綠。
python3 -B tests/r03_composition/withdrawals.py --out /tmp/z2-withdrawals
```

Python 標準函式庫即可，無需網路安裝、原生編譯或未合併 PR 的產品碼。

## 統一構造及相容證據

`generator.py` 只載入 main 的單一 Policy A 骨架核心，先逐 byte 核來源 SHA-256 `7aa56990aa36abab695aee816c64710ffa60974cf1880879634885259406b359`。真 RC 柱依 R41 的兩層正厚交集處理，普通孔在其後做明示研究轉換，從不送進 RC-hole channel。`geometry_helpers.py` 只含這條管線使用的幾何操作，沒有另一套按 PR 分派的生成器。

`legacy/` 是只供比較的六份原件，固定 bytes 與來源在 manifest；它們不能成為新生成器的依賴。Q／C1 的原件來自可驗 SHA 的交付補丁，因 #483、#488 的當前 head 都已退片，不能假稱 head 內保留了產品。各片來源及產品合流清單見 [INTEGRATION.md](INTEGRATION.md)。

`conformance.run_conformance()` 的 111 案涵蓋 main 矩形24、L/U16、G孔11、C1柱40、R-butt16、拒絕域2、v1共同域2。比較保存完整順序、成員全部 metadata、板片、來源及拒絕資格；不是只比支數、面積或排序後 footprint。R-butt 的輸出協定本身有固定 kind 順序，轉接只按該協定投影；G 未保存的 signed k／治具 anchor 明寫由輸入與實際幾何推導，**不宣稱已驗原生保存來源鏈**。舊幾何相同與現行嚴格檢查通過分別報告。

關閉 FT02 同時關閉 G7、短 RC 面及 P182 三路，且維持 PR #478 原有「需要 FT02 就拒絕」域；不能靠其他移骨分支冒充相容。關閉 R-butt 只停可選貼合，不禁止必要避碰。內部 P182 裁判在 R-butt 關閉時不再強制 C11；這是建構器的政策化，外部檢查器不借用這個裁判。

X 始終保留原 num/den。只在整數位置搜尋的可行下界使用 ceil(X)，因整數深度 d ≥ X 等價於 d ≥ ceil(X)；檢查與報告仍用原精確門檻，不四捨五入 X。

## 獨立檢查與已確認矛盾

`checker.py`／`checker_geometry.py` 不 import 新生成器、其幾何 helper 或任何舊 oracle。它以精確有理數切格、真 RC 帶區間、實際矩形、端面接觸、連通片和來源重導義務。輸出內的 seams、moved、kind、role、priority、板片 key、接觸及承靠報告都不能單獨授權自己。

| 類別 | 可重現反例 | 本包處理及理由 |
|---|---|---|
| 生成成功不等於全域可行 | 開口 `[200,377,500,777]` 與向上1mm的 `[200,376,500,776]`；後者副骨連續淨跨341，超過367−27=340 | 保留完整候選並以 `G_SECONDARY_SPACING` 明確拒絕；不能任意加一支無來源的料救場 |
| 短段橋接不能取消 R43 | 959×1872、gap3，X=40/4與41/4；後者真雙板縫有2mm缺口，兩側實際深度均0 | `Z2_R43_BEARING` 拒絕；原有幾何與舊 pin 不改，歷史 checker 的綠燈不升格為現行合規 |
| 局部貼合不等於整支可移 | 31mm牆階加柱，一段已貼、一段差2mm，整支硬移會撞另一段 | 只檢整支平移及全部接觸，不把舊 C11 局部要求當正確答案；真承靠不足仍照 R43 拒絕 |
| 孔與 RC 型別混用 | 同一 footprint 若當 RC 可截 main，普通孔則沒有此權限 | 以真型別重算完整 main 跨距，普通孔穿主骨明拒，不靠改名解決 |
| 額外料與來源偽造 | L 中追加懸空副支；mark改名為doubling／boundary；主支任移1mm；偽造縫來源、板片key或moved | 補實際幾何＋來源資格；`adversarial.py` 保存對抗輸出，錯誤報告與例外不能當成功偵測 |
| 必要避碰被誤稱R-butt | 3700×2000、none/false 的末 main 因碰RC而必須推−8 | 不報禁用R-butt違規；仍依需要FT02的舊能力域拒絕，分清原因 |
| 合法邊界延伸被漏算覆蓋 | U形反向起鋪，輸入可證的boundary/1整支覆蓋縫線，原新checker只計固定段 | 計入它的完整真覆蓋，但不改main端部全寬固定支承；移除該材的控制測試仍必紅，原6mm<X8的R43仍拒絕 |
| 層模型與產品能力 | 樑底2539相切／2538侵1mm、只碰板層或木層的柱、承載設備 | 相切不算交疊；平釘層障礙／部分層柱／設備明報能力限制，不能直接宣稱物理不可能 |

研究的所有板邊完工目標與正式 R43 真兩板縫義務分開標示。`G_PANEL_EDGE_SUPPORT` 的 scope 會區分孔研究邊或 Policy A 目標；正式 R43 只根據真板體重算每側連續承靠，不以平均、別片木料或短段橋接代替。

## 掃描、最小性及未驗界線

完整 Cartesian 主矩陣有3840列：3房型 × 10個孔類型/位置選項 × 有無柱 × 2退縫 × 2R-butt × 4起角 × 2板向 × 2尺寸。另有1mm邊界、有理X、容量、部分層、最小R43鄰域及 main 歷史P182／整支貼合見證。完整計數從列舉器產生，不手寫到正式 suite census。

`rows.jsonl` 保存每列完整輸入、因子、生成與檢查狀態、全部失敗碼、實際數量及結果 hash。`counterexamples/` 保存每一失敗碼在**已列舉有限集合**內，按障礙數、頂點數、面積、canonical input排序的最小候選與完整輸出；1mm／精確X鄰值另保留。這不是所有實數尺寸的全域最小性證明。

掃描有例外、逾時、少列或開始／結束來源雜湊不同，結束碼均1，`complete=false`；不得據此報正式完成。檢查失敗是研究發現，不是工具失敗；完整掃描可以結束0並同時保留大量合理拒絕。

**仍未證明的範圍：** 非原位 P182 候選的「所有較優候選確實不可行」沒有第二套完整搜尋證明，會具名 `Z2_P182_PREFERENCE_UNVERIFIED`、保守拒絕，不能把 trace 自述當成已驗。其餘歷史搜尋中所有窄窗選優亦不宣稱已逐一形式證明。原生完整 World、正式來源重放、bridge／App、交易歷史、冷開與結構承載不在這份研究證據內，均見整合清單待驗。

## 交付與正式量測

T／P 按 #205 留言索引提供 LF base64 原件、bytes、SHA-256、固定完整基底及原始命令輸出；原件可直接用 `git apply --check` 驗。具名撤回只屬本機 source proof，不冒稱 Mutation evidence workflow 收據。

新 `py:test_r03_composition` 片段由 `tests/native_registry.py --init-suite` 產生，保持 `pending-ci-census`。套用端須執行正式 Native suite measurement，再由有官方 artifact 權限者原樣 import；正式 count、cost、Mutation evidence及其他衍生收據由既有 producer生成。未取得這些證據之前不得宣稱正式CI已過，不手填計數／成本或修改舊斷言、golden、pin及時限。
