# H7 審查修正的合流驗證

受測 head `9c5932d310dd0902f422eb2319599e39e010559b`。合流提交 `3d694264f2d1431a91df0f64ee4cc8f8e4f7cff6` 的兩個 parent 為 H7 瀏覽器與其採入收據 `ad0a725d6bac25a06a6e6dc7f44ccaf62fae78d1`、R396 與 R205D 的修正 `478113cdb126dd75045e4b7f82d1bb80faa9c160`。兩側修改路徑無交集。合流後的單檔提交將 adapter 的實測數從 13 更新為 17，規劃上限 2,000 ms。[合流父鏈](https://github.com/ZhiQiYang/geometry-axiom/commit/3d694264f2d1431a91df0f64ee4cc8f8e4f7cff6) · [精確測數提交](https://github.com/ZhiQiYang/geometry-axiom/commit/9c5932d310dd0902f422eb2319599e39e010559b) · [正式量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472793782)

| H7 正式套件 | 獨立量測 SHA | 真測數 | 原始耗時 | 規劃上限 |
|---|---|---:|---:|---:|
| adapter | `2f9d4b5262f50302fdc8e7a431e8ebe99d6c82a1` | 17/17 | 0.15853619575500488 秒 | 2,000 ms |
| display | `b3bd30f3f7291963bfa4cc2c2e95bcaa3ba8c0d9` | 19/19 | 0.11751794815063477 秒 | 2,000 ms |

兩個原始 ZIP 的 GitHub digest、收據 SHA-256 及各自量測 head 見 [join.json](join.json)。此處另核過採入收據的 ZIP bytes 與其中的 report。[display 量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473407420) · [原 importer](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473658491/job/145527917905) · [五檔採入](https://github.com/ZhiQiYang/geometry-axiom/commit/b31c1bfce5d666d57ed797ebda6a5e1d499bd6f8)

| 在這個 head 實際跑的守門 | 結果 |
|---|---|
| 全套 `tests.test_unittest_runner` 與原註冊的 R205D Node 雙檔入口 | 19/19、31/31 |
| 原 R447 診斷、五個原具名撤回 | 6/6，各自 0／1／0 |
| 八個 H7 原 Node 入口 | 17/8/19/10/44/20/33/10，全數 161/161、無略過 |
| 未列名、帶正式 2,000 ms 收據的第九套 | 原 `timing_profile` 接受收據；R396 指出 `node:b188-stagger-refusal`，移出後重驗通過 |
| 明列的 H7 adapter 規劃成本降為 1 ms | 原 `timing_profile` 與 R396 均回 `R386_NATIVE_CI_OBSERVED_COST_AND_MARGIN`；還原後兩者通過 |
| 現行 R205D 成本撤回、歷史 cohort 重複登錄 | 各自遭具名拒絕，還原後通過 |

原規劃器以 366 套、4 個量測情境實算六片。逐片取每套耗時上界後加總，依序為 1,017,978, 1,018,002, 1,017,932, 1,018,002, 1,017,897, 1,017,999 ms。最大片加 120,000 ms 開銷與 30,000 ms 餘裕為 1,168,002 ms，低於原 1,200,000 ms 門檻。[六片成員與完整矩陣](budget.json)

四份 GitHub 原 ZIP、官方 digest、下載後 SHA-256 與逐檔雜湊在 [來源索引](manifest.json)。獨立驗收保留先前首輪失敗、公開舊版放行同一第九套與宿主實測。此處實測的是分片規劃與具名守門，正式完整六片與合入 main 的 CI 另記。[本次雲端工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473921094) · [修正過程原件](https://github.com/ZhiQiYang/geometry-axiom/blob/d77322ad7f18b4c3b2ccde59dcca823ca6202410/README.md)
