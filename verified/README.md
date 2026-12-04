# #563 H3 原架構、突變與兩套實測的合流驗收

受測樹 [`aefa7103625e3195ed96590d5da9c2425495561f`](https://github.com/ZhiQiYang/geometry-axiom/commit/aefa7103625e3195ed96590d5da9c2425495561f) 依序保留以下兩個父提交。

- 兩套測具與官方成本 [`dc859aebb37914008fc56bf595d5b186cf9473a3`](https://github.com/ZhiQiYang/geometry-axiom/commit/dc859aebb37914008fc56bf595d5b186cf9473a3)。
- 純 AE/ME 證據 [`7b1548ebb7470242faf8034a257b98b1acba92c7`](https://github.com/ZhiQiYang/geometry-axiom/commit/7b1548ebb7470242faf8034a257b98b1acba92c7)。其唯一父為原證據輸入 `70ca10ee401c708577ee6a22968033d343ae3494`。

雙側原 Git diff、檔案路徑與 OID 逐一核對，保留兩個父分支的內容。證據側有 310 個檔案。架構原輸入鍵為 `ea309de738bb09b40d7f9f9b8a1cf0c782bd3bbbf0bdd12c2c593d03058da0f7`，原 Architecture 輸出 374 個受管來源、317 個排除對象。首次失敗、單行修正、撤回與同名模組的負控制另有完整原件。[H3 標準庫正反證](../README.md) · [套件成本原件](https://github.com/ZhiQiYang/geometry-axiom/blob/90a040da79f9d18be562e3029c362acbb21e52f6/README.md)

官方 Mutation 原 supervisor 實際校驗二進位，152 筆全表嚴格退出碼 0。判決為 143 killed、1 crashed、5 equivalent、3 retired；其餘分類為 0。全表 SHA-256 為 `44351598211a654e0784adf928807970053e6b5528f9dc54a1651bdac3328186`。原 `evidence_records.py adopt` 採入 149 筆、保留 3 筆，原執行已核二進位、這一次的 freshness 核輸入及對應收據。[完整 supervisor](mutation-supervisor-summary.json) · [採入明細](adoption-result.json)

| 雙父實際檢查 | 結束碼 | 數量 |
|---|---:|---|
| `retain-cost` | 0 |  |
| `retain-evidence` | 0 |  |
| `architecture` | 0 |  |
| `materialize` | 0 |  |
| `strict` | 0 |  |
| `test_b188_face_delete_key` | 0 | 12/12，略過 0 |
| `test_source_schedule_app` | 0 | 16/16，略過 0 |

| 官方 run | 原始 ZIP | SHA-256 |
|---|---|---|
| [47288019690](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47288019690) | [15821246043](archives/15821246043.zip) | `d778a049c9b8386bb2fc9e3e6be32982193b8687c3d7ab4fb1c6d992bac8c086` |
| [47293622535](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47293622535) | [15820742563](archives/15820742563.zip) | `b6ab487d258c1ca1f3d5e40040df9b9122e66d6e5c515a91284f96242010659d` |
| [47288339326](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47288339326) | [15818309993](archives/15818309993.zip) | `363f407ee649da604869c80d845fd91c8737cc287943c37c9d4699c6e686d513` |
| [47294566668](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47294566668) | [15821442072](archives/15821442072.zip) | `d3cafb48b6de51c99fbfc975ffbacb0b3507b5c8c2fce5a4cad53aa210338b4b` |

以上是這棵隔離樹的收據。H3 原 T 另有 13 個待正式 census 的 native 套件，P5193/P5353 未有相應 canvas 成本；H3 本身帶入的 derived_host_presentation 原成本亦過期。原 P5353 真操作在純 H3 與銜接樹同一個設定入口遇到三個紅點。這些屬於第 5 線登記的後續項目。
