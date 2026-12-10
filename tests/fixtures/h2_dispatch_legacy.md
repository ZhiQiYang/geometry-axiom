# H2 既有配方的逐值比較基準

來源是 PR #533 `1f0716dfaa74ca86ad607e08e6e6a1016c7284cf` 的真實 bridge，
由原 `tests/binaries.py`、原 GCC `-std=c11 -O2` 建置。
JSON 是 `tests/diagnostics/h2_dispatch_values.py` 的原樣輸出，不是手填結果。
只將每個程序新生的 `contextKey`、`ownerKey` 正規化；其餘 read、preview、confirm、
完整 dump、revision、newid 逐值保留。24 案為 /1、/2、/7 × 四起鋪角 × 兩板長軸。
第一片用已出貨共同政策的 3740×2000；第二片及單樑無障礙對照用固定治具 3740×3301，
板長沿 u 時將房間兩軸對調。所有案例均須通過原 preview／confirm，拒絕案例由原測試另驗。

- 原始 JSON：763882 bytes。
- SHA-256：`d635fbb06697b650aa834320ce8e23789f81798dbd4fe10407cffcd85e6ccab1`。
- 基底 bridge SHA-256：`c70ebf275df93f2dd67f960db5a2ca68b017fe04dee0b8730c5d6af5babdae21`。

重生本基準須回到上述固定來源；不能以改後產品重生來解除比較失敗。
本檔不是正式成本、計數或 CI 收據。
