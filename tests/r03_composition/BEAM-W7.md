# W7：單支貫穿直樑的獨立研究契約與證據

`r03_composition.api.evaluate` 以顯式 `schema: "r03-composition/2"` 派送到 W7；
`/1` 的輸入、原拒絕結果與舊研究流程保持原樣。`/2` 必填
`beam_policy: "single-through-explicit-finish"`，其餘欄位沿用 `/1` 的嚴格純量契約，
不供應缺值或預設樑深。`room` 只允許 `outer`；孔仍是有明確分類來源的
`obstacles.type=hole`，在本片與柱、多樑一樣明拒。

## 本片範圍

每次研究一個明選的矩形水平完成面。零支樑或一支平行房牆、貫穿房間且兩側
都嚴格位於房間內的直樑可進入規則判斷；即使高度不相交，不貫穿樑仍拒絕。
斜樑、多樑、交叉樑、孔與柱的組合不在本片範圍。資料是實測端點，不從完成面
反推樑深，也不從其他世界物件隱含加入障礙。

板層為 `[ceiling_z, ceiling_z+t]`，木層為
`[ceiling_z+t, ceiling_z+t+h]`，只有正長度交集算相交，相切不算。
兩層都相交時，兩個剩餘矩形分量保留原完整 F 的 origin、板縫與治具基準；
各分量重建完整邊界材、主支及次支。原板縫陣列保持全域身分；marks 僅列出
至少一支實際次支使用到的原全域記號聯集，保留 anchor/delta，不重新起算。
新邊恰等於中心時由邊界材承接；中心在分量內且材寬與新邊材撞到時明拒，
不挪縫、不裁半支。兩層只有一層相交時拒絕 `BEAM_LAYER_MISMATCH`。

無樑或兩層都不相交時，逐支保留既有 flat-ceiling/2 的幾何、順序與正長度規則。
split 分量的新料長度另須至少為 `min_piece=w`。這個 split 限制不回頭縮小
既有 v2 的無樑／clear 受理域；極小矩形上的舊短主支行為不在本片改動範圍。
本片不自動產生樑側封或低面。低水平面可由使用者另行明選，並用它自己的實際
高度再生成一次。

## 建構與驗證分工

`beam_oracle.construct` 是測試用建構器，成功只標示 `candidate`。它可能先產生
仍需後驗的候選；候選本身不是幾何通過。`beam_api.evaluate` 必須呼叫
`beam_checker.check`，只有零獨立失敗才提升為 `geometry_ok`。所有研究結果均
保持 `product_authorized=false`；native world 驗證與結構安全不由此結果宣稱。

checker 只與建構器共用純量輸入契約，重新枚舉原 F 的板對、記號、分量與完整
來源跨度。它核對逐支角色／方向／包圍盒／真實長度／高度與排序、完整數量、
無重疊、端面木料支撐、次支淨跨及精確有理數 R43 兩板承托。AST 門禁同時
檢查 `ImportFrom.module` 與匯入名稱，因此 `from . import beam_oracle` 也不能繞過。

測試中的負控會污染一支長度、移除完整材、改變角色、anchor、分量、板縫、
排序或樑相交報告；checker 必須具名拒絕。無樑比較使用既有 main oracle 的
固定 v2 選項並逐值比較，故意改長度的比較器負控必須產生
`W7_NO_BEAM_V2_EVERY_MEMBER`。

## 可重跑命令

```sh
python3 -B tests/test_r03_beam_oracle.py -v
GEOMETRY_TEST_BRIDGE=/absolute/path/to/native-bridge python3 -B tests/test_r03_beam_native.py -v
python3 -B tests/test_r03_composition.py -v
python3 -B tests/diagnostics/r03_beam_evidence.py --scan /absolute/path/to/new-scan-directory
python3 -B tests/diagnostics/r03_beam_evidence.py --withdrawals /absolute/path/to/new-withdrawal-directory
python3 -B tests/diagnostics/r03_beam_evidence.py --golden tests/fixtures/r03-beam-w7-golden.json
```

scan 是 145 案的研究掃描：17 個具名案例，加兩軸的高度 2499..2541、奇偶樑寬
95..105，以及原記號／縫中心前後各 2 mm。所有連續區間步距都是 1 mm；它不
宣稱窮舉全部尺寸。輸出含完整輸入與結果的 JSONL、來源雜湊與 manifest。

native suite 另外以正式場景來源對新橋接逐支比較，覆蓋兩方向、四角點、
奇數樑寬、原記號／縫恰接及差 1 mm、相切／差 1 mm 高度、具名拒絕零寫入、
未選物件、來源變動過期、confirm 一次、undo/redo，以及真正冷啟動 dump/load。
研究掃描與 native suite 的證據範圍不同，各自記錄，不合併宣稱全域覆蓋。

撤回工具在隔離暫存樹逐項移除實際條件，記錄 baseline/withdrawn/restored
的 `0/1/0`、完整命令、具名 AssertionError、來源與 log 雜湊。匯入錯誤或
缺少函式不算抓到撤回。它不修改正式工作樹，不寫 CI 成本或歷史 ledger。

新的 suite descriptor 由 `tests/native_registry.py --init-suite` 產生，只是
`pending-ci-census` 候選，尚無 CI 量測、成本收據或正式 adoption。
