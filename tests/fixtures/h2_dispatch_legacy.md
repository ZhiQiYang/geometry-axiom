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

## 整疊分支重產（列車三＋列車四段一～五之一）

列車四段三的 H3 d2（#563 `c275b90de`，`reference_bridge.inc:55-77`）讓預覽成員 geometry
多出 `sourceBoundaryId`、`sourcePlacementIds`、`worldBounds` 三鍵。上述 #533 基準早於 H3，
合流後本項只因這三鍵而不等。整疊分支改以「H2 之前、已含 H3」的固定來源重產：

- 來源：列車四段三＋段四 head `6cc048bc6ac437676b37e98d486c064c409086d0` 的真實 bridge
  （不含任何 H2 分派改動），由該 commit 的 `tests/binaries.py`、GCC 13.3.0 建置；
  bridge SHA-256：`0d4cd8a8ac1cfd7a85b2e6e06ce08f05b845694bbf116abb2dc5529db4899fe5`。
- 擷取程式與正規化同上（`tests/diagnostics/h2_dispatch_values.py`），原樣輸出，非手填。
- 原始 JSON：881610 bytes；SHA-256：`895cfe8a138d0feaeb591fdf63d80a11819f3b3acc1dbd595a50644d154b1c2b`。
- 核對：本 JSON 逐成員刪去上述三鍵（1112 個成員）後，與 #533 基準逐位元組相同。
- 整疊分支（含 H2）實際擷取與本 JSON 逐位元組相同。

重生本基準須回到上述固定來源；不能以改後產品重生來解除比較失敗。
本檔不是正式成本、計數或 CI 收據。
