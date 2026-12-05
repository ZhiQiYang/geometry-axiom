# 第 4 線突變證據的歧義裁定與實際採入

來源是 [b2af9e2c02c95c7e4830b2e4d22e029230596179](https://github.com/ZhiQiYang/geometry-axiom/commit/b2af9e2c02c95c7e4830b2e4d22e029230596179)。裁定先保留 #560 的成員原件，再從最終樹移出 `258a35d2` 提早採入的 300 個突變檔。中途提交、完整原始收據、每個檔案的精確歸屬與五個成員現行 head 均已保存。[獨立審查裁定](https://github.com/ZhiQiYang/geometry-axiom/pull/560#issuecomment-7431166686) · [逐檔所有權與 #556 原件](https://github.com/ZhiQiYang/geometry-axiom/blob/6e18eb904c8de7597b81e5cfeba43cce43b896dd/README.md)

在保留雙親的 #556 合流樹，原 plan 先因 M01 報歧義。逐一評估全部候選，71 個 ID 各有兩份不同的有效紀錄，78 個僅有過期紀錄，另 3 個已退役。移出中途 300 檔後，原 plan 的 71 個有效紀錄均指向 #552，整個突變目錄等於 main 與五成員實際 Git 檔案的聯集。餘下 78 項由同一個正式 workflow 完整重測。當時 strict 的退出碼為 1，架構及六個來源的候選保留檢查通過。[合流與來源明細](staged.json)

正式 supervisor 完成 152 筆驗證。原採入工具採入 78 筆、沿用 74 筆，提交只新增 158 個內容定址的檔案。最終原 plan 無歧義、無待重跑、無阻擋；現行全表以 `evidence_records.py check` 通過，再把同一正式視圖物化到固定路徑，於 120 秒限制內執行 `python3 -B tests/mutate.py --check` 通過。架構、對 main、五個成員及採入父提交的原候選保留檢查均通過。原判決計數為 killed 143、crashed 1、equivalent 5、retired 3；其餘皆 0。此次的 freshness 勾稽和正式執行時核對的二進位 bytes 分別載於原收據。[採入提交](https://github.com/ZhiQiYang/geometry-axiom/commit/1383e576def68bcab87d021375a9c2827de654ef) · [全部檔案與正規採入結果](final.json)

| 階段 | 執行與控制提交 | 完整 ZIP | SHA-256 |
|---|---|---|---|
| 採入前的真合流 | [GitHub run 47476390300](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47476390300) · `3225c1362d78558580300ba9eba22eba57093e5b` | [15914313604](archives/15914313604.zip) | `b2ea051994248a11e2c61cb8812134cb1d10ef02175aca5c1c4af4eac890f88a` |
| 同一原合流的逐筆原判決 | [GitHub run 47477439112](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47477439112) · `257245909383cdd920ba9a7f5b7d7dbf60d3a1e0` | [15914955736](archives/15914955736.zip) | `a8d429bd9c50c7d916ccbcc98c4dcede5bdaed154e4671694d21f3958fe4a904` |
| 完整正式突變 | [GitHub run 47477348243](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47477348243) · `b2af9e2c02c95c7e4830b2e4d22e029230596179` | [15916356045](archives/15916356045.zip) | `1737ccc4f746920465f8211dadc92a1db680a983a32e3b3635c167051ff30418` |
| 原工具採入 | [GitHub run 47481167752](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47481167752) · `6797ee6ad0f070262c5319b7058f5ff67723cd08` | [15916486293](archives/15916486293.zip) | `6799fd110bb07ecf32aff6f6ff00347d0ca600be983d18597b3a9cb95c1c9ac6` |
| 提交後的原工具驗證 | [GitHub run 47481755602](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47481755602) · `ccbefd797e13f320e70dfe4cac005c3905d2dce2` | [15916597765](archives/15916597765.zip) | `f204823f5a5b93be3b8b87c165678fcc2bfc9b7143eb0db2ce5a1924dea0d13d` |

第一次前置驗證把逐筆候選表與命令退出紀錄寫成同一個檔名，執行輸出仍保存了原表的 SHA-256。第二列用同一提交及同一裁判重取全部逐筆紀錄。原裁判以集合迭代退役的 3 個種子；首輪的拜訪順序為 M51、M55、M35，重取時為 M51、M35、M55。只將第二列表的這個欄位三者排列還原，就得到首輪已固定的完整 SHA-256。每筆判決、原因與來源實際相同。[六種順序與雜湊](census-order-compare.json) · [依首輪順序重建的表](original-order-reconstructed.json.gz)。正式 Mutation evidence 共執行一次。

完整的 Geometry integration、最新 main 終審、合流後兩寬操作與 L5 使用者驗收各有自己的驗收紀錄。
