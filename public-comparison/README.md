# #563 公開採入和隔離採入的逐檔比對

公開採入 [`0a476fc21f91a9247403d2dad15749c10411088e`](https://github.com/ZhiQiYang/geometry-axiom/commit/0a476fc21f91a9247403d2dad15749c10411088e) 與隔離的 [`7b1548ebb7470242faf8034a257b98b1acba92c7`](https://github.com/ZhiQiYang/geometry-axiom/commit/7b1548ebb7470242faf8034a257b98b1acba92c7) 有同一個父提交 `70ca10ee401c708577ee6a22968033d343ae3494`。從兩個 root tree 遞迴比對，公開版本多 10 個檔，全部來自一份官方架構原件。原隔離雙父 [`aefa7103` 的驗收](../verified/README.md) 以 `7b1548ebb7470242faf8034a257b98b1acba92c7` 為證據父提交，原收據維持其實際受測版本。

直接查 `aefa7103` 的 `.github/evidence` 子樹為 `97ec59462f08987352b3445009606dbcacc48fbc`，與純證據父逐位元組相同。公開的對應子樹為 `8ecd43c396363ae96b45335197a5351cd0690ab3`。以下十檔亦是舊雙父與公開樹在整個證據目錄的全部差異。舊雙父另有一個測具與四個成本／收據檔，位於該目錄以外。

兩棵樹的 `.github/evidence/mutations` 都指向 Git tree `4b7b8471a8988c80fe75ea51f3b32b89a9bb96e8`，所有候選、選取引用、原件與全表的檔名、mode 和 blob bytes 均相同。原官方突變全表 152 筆，原採入工具採入 149 筆、保留 3 筆。[突變採入明細](../verified/adoption-result.json)

| 官方架構原件 | 收據目錄 | ZIP SHA-256 | 採入位置 |
|---|---|---|---|
| [Architecture 47287186394](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47287186394)，[ZIP](../archives/15817943665.zip) | `c674f680085775b1c3f6ea8e1eb109fb9320d54270c14563043881ca4d058772` | `e2a81802a49775e711c74b08a545f31097dc5e09c98a42b620177a4dbc1313ad` | 公開及隔離兩棵 |
| [Mutation 前置架構 47288019690](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47288019690)，[ZIP](15818985432.zip) | `1d86128d8e8f574e4a157b42f92bbee37f42919e082dd9acf4dee8237952f2df` | `04e32a59e6a9885861aa6e0ee6526cbf145f0646d836f5eddf2ac7a49e9c1eec` | 公開樹額外保留 |

兩份原件均指向 `70ca10ee401c708577ee6a22968033d343ae3494` 和同一完整輸入鍵，每份各 10 個成員。逐一用原始 bytes 計算 Git blob OID，結果均與遠端相符。CLI 輸出與 scan 相同。以下五個成員有差異。

- `architecture-unit.stderr` 的 205 項耗時為 0.325 秒與 4.739 秒。
- `architecture-product.stderr` 的 18 項耗時為 9.137 秒與 8.904 秒。
- `PRODUCT-ARCHITECTURE.md` 的差異是原工作 ID。
- `product-architecture-receipt.json` 的差異是原工作 ID 及上述兩個 stderr 的 SHA-256。
- `bundle.json` 記錄各自的原工作及相應的成員雜湊。

完整清單含兩邊 root tree、兩份 ZIP 的各成員 Git OID、兩個 origin 與額外十檔的路徑和 mode。[逐檔對照](public-evidence-comparison.json)

後續公開提交 `5217840bbf8ab3efab2ebfd6245637bfaee55479` 保留上述兩份 origin，兩位父提交的守門、原架構、原突變全表及 12/12、16/16 兩套測具均已通過。[最終公開提交的原 ZIP 與驗收](../public-final/README.md)
