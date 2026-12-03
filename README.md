# 第 4 線 V533 第 12 項

[精簡草稿 PR #563](https://github.com/ZhiQiYang/geometry-axiom/pull/563) 的 base 是 #560 與正式 H3 原件組成的隔離見證。差異只有 T 的既有 U1 案例與 P 的來源角材清單。P 為 588cfae39d0bcae0c10af85ba88e85fb5b8f220f。此處可讀到 Actions 原 ZIP、GitHub SHA-256、原 JSON 與截圖。公開 PR 的正式採入是後續步驟。

| 項目 | 實跑 | 原件 |
|---|---|---|
| 來源料單與骨架同時存在 | T 的 U1 有 1/16 紅；兩寬都抓到 `V533_09_DERIVED_TIMBER_SOURCE`。 | [修前](red/index.json) |
| 1400×900、390×844 來源與採購 | P 兩寬的 11 項各通過；各自匯出的 CSV 有 15 個真 ID、實際的放置面，與 6 支三米採購料逐筆相符。 | [修後](fixed/index.json) |
| 冷開舊模型，由來源面再次建立空間 | 原 #560 兩寬各為 0 支、勾選停用；合流 P 各有 15 個不同 ID，都顯示真正放置面 #2；第一列實際中心命中。原 ID 的已存快照仍是 0 支。 | [桌機修前](red/index.json) · [桌機修後](fixed/index.json) · [390 修前與修後](narrow/index.json) · [原件交叉核對](independent-checks.json) |
| 產品單一撤回 | 從 P 反套單檔單段後，與 T 的整個樹相同，兩寬復現同一具名失敗。雲端原 U1 運行 P、W、P 為 16/16 → 15/16 → 16/16，三相皆無跳過。 | [撤回](withdrawal/index.json) · [反向 patch 識別](withdrawal.json) |
| H3／G2 正式 Node 與 Python 入口 | 14 個 Node 入口共 128/128、四個 Python 入口 24/24，涵蓋原生 worldBounds、Python source_placement_ids、作用域拒絕、明確更新才整筆取代原模型，以及 500 支真運算。 | [全套原 stdout/stderr](fixed/index.json) · [獨立核對實測數](independent-checks.json) |

## 在正式 main 再跑兩寬

`replay-main.py` 只使用 `gh` 和 Python 標準函式庫讀 GitHub，建立一個獨立的唯讀 Actions 載具。它先核 #560 已合入當時的 main，記下實際受測 SHA，然後在 1400×900 和 390×844 冷開 #547 原 .gcanvas。每次各自驗 15 個 ID、所有真宿主及可點第一列，以及舊模型 0 支。輸出列有此次 run 的查詢命令。

在此資料分支 checkout 的目錄執行：

```sh
python replay-main.py --main
```

目前使用者工作站亦可執行：

```powershell
python D:/geometry-axiom-work/line4-20261202/cache/form-h3-main-replay.py --main
```

載具固定為 [68df73ba73f43e31c14d2c968a3572a78ffa9799](https://github.com/ZhiQiYang/geometry-axiom/commit/68df73ba73f43e31c14d2c968a3572a78ffa9799)，用來源工具列既有的水平滾輪和中心命中開屬性。固定的 `space.cjs` Git blob 為 `02c7594e9cd7bcba8147a9f0735876a1c6cb244e`，`run.sh` 與 `run.cjs` 的雜湊也會列在派工輸出。同一程式對 PR #563 的 P 實際重跑，兩種寬度各有三項通過，圖和結果 JSON 逐份保全。[該次檔案](replay-two-widths/index.json) · [首輪同載具雙寬重播](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47088442484) · [派工原件](replay-candidate.json)

## 來源與範圍

[原 H3 唯一索引](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7333584388) 規定從 main 16f64b652bf9100c8db1d563dbba5b1c7f42a459，先套 d2-T 63 檔，再套 d-P 26 檔。兩片逐檔核 before、after 與 Git mode，兩棵樹各為 230c7740b8c696c74c7c2fbcb9af02db916e77b9、372105660f7c3302a75fedb3104fe2c5aca31652。#560 取 2642119cae13c3ee5d7cbb33cac9d5b9054c41f9；共 18 個路徑與 H3 都有修改、8 個三方衝突。所有 89 個交付路徑保存在合流樹，76 個檔案的原 blob 完全相同，含空間模型 Python、來源、原生 world bounds 及專案儲存器。[逐檔 Git blob](product-tree-audit.json)

首次 390 舊載具在「屬性」前被水平工具列擋住。首次四個獨立 canvas 段被 CDP 的 TEMP 路徑前置檢查攔截，Node 的首套數量收集器只認 TAP；原檔保留於 fixed 資料夾。這些前置錯誤與實際產品斷言分開記錄。

## 原交付 Chromium 分段

P5121 實跑 23/23、P5193 實跑 59/59、P5344 實跑 23/23。第 4 線的 #12 雙寬三項與這些分段各有自己的原件。H3→模型明確更新的 P5353 在 1400 先通過 9 項，檢核了 33 支角材、原生 ID、面內命中、Delete 零寫入和舊模型仍為 0。下一步等待 `[data-face-settings="1"]` 逾時，三項紅。390 與其餘流程在該分段未執行。[合流後四段的原 ZIP 與記錄](profiles/index.json)

接著從 H3-d2-T → d-P 的原樹單獨比對。原樹先在 P5121 舊成本被 `R386_CANVAS_COST_SOURCE` 擋下；那次執行還沒到 P5353。將 P5121 已通過來源核驗的正式片段、原 ZIP 與 receipt 三份原樣附到該樹，這次官方入口實際執行 P5353。兩棵產品樹的結果皆為 9 綠、3 紅，首錯字串、三個紅點及其順序完全相同，無網路失敗或未預期瀏覽器例外。完整測試檔、P5353 及其 helper 均保留原交付 bytes。未走完的明確更新與後續 3D／冷開驗收，留作 H3 的既有待處理項。[首次成本拒絕](pristine-registry/index.json) · [原 H3 產品實跑](pristine-p5353/index.json) · [精確比對](p5353-comparison.json) · [三份來源相符的成本檔](p5353-pristine-cost.json)