# 五個成員固定順序的原工具 dry-run

固定 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`，採 #550 公告與實際第一父鏈的順序，執行一次該版原 `evidence_train.py --dry-run`。工具結束碼 0，五個前綴均成功建立，Git 來源衝突為零。每站 `blocking_ids` 均為空，`review_required` 為 true。工具回傳 `published:false`、`merge_ready:false`。以下「突變」欄是該前綴的原裁判嚴格退出碼。[公告與順序](https://github.com/ZhiQiYang/geometry-axiom/issues/550#issuecomment-7351600118) · [單次雲端工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47083329925/job/144172706101)

| 順序 | 成員 head | 突變 | 過期 ID 數 | M01 唯一吻合候選 | 架構原件吻合 |
|---|---|---:|---:|---|---|
| 1 | #555 `e1581aef` | 0 | 0 | `f0d9cf8d` | 是 |
| 2 | #545 `a6a756a4` | 0 | 0 | `f0d9cf8d` | 否 |
| 3 | #556 `5bb1c17d` | 1 | 78 | `f0d9cf8d` | 否 |
| 4 | #552 `1c081d80` | 1 | 78 | `36205ae1` | 否 |
| 5 | #559 `f3133d84` | 1 | 78 | `36205ae1` | 否 |

三至五站是同一組 78 筆 stale。各站原裁判對 M01 均選出一筆 killed，前三站取自既有執行 `1f0716df`，後兩站取自 #552 的 `2cbbb3d2`。第 4 線在 `258a35d2` 額外採入的候選 `22174332` 未出現在這五個前綴。正式 `9ccb02d9` 另含這份階段收據，實際 plan 與 check 因兩份完整紀錄有別，均拒絕 M01。[五站全部識別值與末站 78 筆](result.json) · [實際整合線的 M01 原件與首錯](https://github.com/ZhiQiYang/geometry-axiom/blob/75da863924c926c4a8b2710bfe8321f8cd8b339b/README.md)

純五個成員得到的末站 tree 為 `e26f608b328a30149c026f6dcbe85a40fb651aa2`。逐一對 main 到五份成員與公開 #560 `2642119c` 的完整提交清單，確認整合線另外含階段證據採入、R396 和 R205D 歷史預算修正、P73／P78／P128 三個回歸修正，以及 P73 架構來源雜湊更新。這些工作仍以真正整合版本的 CI 驗收。[固定提交的履歷範圍](ancestry.json)

本次僅執行組車與原件檢查。沒有派送突變、原生或瀏覽器測試。保存的官方原 ZIP 含受測 SHA、完整指令、三個工具雜湊、五份逐站輸出、標準輸出及退出碼。原 ZIP 為 6,039,079 bytes；從 GitHub 下載後重算 SHA-256 `2012b175bd93756dcd899f6d3210d0818f0741cc132114e10fed71191753d564`。五個獨立前綴 JSON 都與原標準輸出的相應段落相等。[原 ZIP](original-dry-run.zip) · [GitHub artifact](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47083329925/artifacts/15707998516)
