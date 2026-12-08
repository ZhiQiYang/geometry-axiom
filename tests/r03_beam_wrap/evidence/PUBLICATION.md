# S2 發布對照

本地一般 git push 因沒有 HTTPS 登入憑證而失敗，沒有改動任何遠端 ref。改用本次已授權的 GitHub 連接器，沿同一個 H2 尾建立三段提交；每段遠端 Git tree SHA 均逐值等於本地完整 tree，包含原始 stdout、手算 expected、斷言、文件及行尾。

作者／提交時間由 GitHub 連接器設定，因此 commit SHA 不同。這裡保留本地實跑來源 SHA，不改寫原始證據冒充遠端同 head 執行。

| 階段 | 本地 commit | GitHub commit | 兩邊相同的完整 tree |
|---|---|---|---|
| T：手算與斷言 | `a887644a3019b09875047b533a67a8578f2856bc` | [9c1238401c2bc2ca406945e4eef035bae5bc89e6](https://github.com/ZhiQiYang/geometry-axiom/commit/9c1238401c2bc2ca406945e4eef035bae5bc89e6) | `9266b512b113f08caa78d78498e374deac89099f` |
| O：獨立計算器 | `78b67e78c4792a21e4c2d6144e69bbffbb65d8b2` | [fb0861f04d371a3fd3a3d6dd06fee301d9bff4e8](https://github.com/ZhiQiYang/geometry-axiom/commit/fb0861f04d371a3fd3a3d6dd06fee301d9bff4e8) | `d9ba61c872ad775ab01945db9986bd803efac910` |
| 文件／原始證據 | `bc047a048ce47dd1f97517f32909ffaf77339c2e` | [a106df728f5bf1ebf6b4ca84fb7205afc3ae6818](https://github.com/ZhiQiYang/geometry-axiom/commit/a106df728f5bf1ebf6b4ca84fb7205afc3ae6818) | `9694445e0d0484764546c18ea9e9a19c3a8940db` |

第一段的 parent 是 `754d880a890d8628d88628e0e416b58ee1d97998`，後兩段按 T→O→文件／證據相接。沒有合併 PR、更新 main 或推其他分支；只發布指定 `codex/r03-beam-wrap-s2-20261209`，PR base 為 `codex/h2-05-06-intake-20261208`。

本發布對照及主報告的對照連結另作文件提交，不改 oracle、測試、手寫 expected 或公理。完整同 head CI 仍以新 PR 的實際 check 為準，不由 tree 相等直接宣稱 CI 通過。

正式新 suite `py:test_r03_beam_wrap_geometry_oracle` 仍待 `Native suite measurement` 官方 artifact 採入計數與成本。GitHub 連接器未提供 workflow_dispatch，環境中的 gh 未登入；沒有派發、沒有手填 expected 或成本，維持 Draft。

