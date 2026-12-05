# H7 八組原生成本的獨立重播

雲端 Claude 審查 #546 時，無法從成本檔判定規劃上界是否可由原採入工具重產。這次從 GitHub 重新下載八個原始量測 ZIP，核對 artifact SHA-256 及實際 bytes，並核對 job、成功的 run attempt 與量測所簽出的提交。原採入工具使用該次已保存的 API 原文，逐組重產成本檔與內容定址的收據，兩種檔案都與 Git 完全相同。[審查](https://github.com/ZhiQiYang/geometry-axiom/pull/546#issuecomment-7430780631) · [兩個雲端工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471904297) · [可重跑的完整程式](https://github.com/ZhiQiYang/geometry-axiom/blob/a423e0530d119f80812b42bc8e04ae5e3c635ae3/.github/workflows/h7-review-reimport.yml)

比較 e46e0e88 與其父 fb71d39c，只有七個成本檔的規劃上界從 30000 改為 2000 ms。display 在該提交仍為 30000 ms，其後另外量測採入，本次以送審 head 456ea974 重播。八組均依原實測秒數，以 ceil(1.5 × 秒數 + 1) × 1000 得到規劃上界。此重播證明檔案可以原樣產生，當時操作者實際執行的命令無從由輸出反推。

| 套件 | 查核提交 | 原實測秒數 | 上界 ms | 原量測 | 原件 ID |
| --- | --- | ---: | ---: | --- | --- |
| node:h7-stage2-adapter | e46e0e88 | 0.1364762783050537 | 2000 | [46751231123](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46751231123) | 15543703907 |
| node:h7-stage2-browser | e46e0e88 | 0.11565065383911133 | 2000 | [46751237060](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46751237060) | 15545477531 |
| node:h7-stage2-display | 456ea974 | 0.14196491241455078 | 2000 | [47070526620](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47070526620) | 15700953849 |
| node:h7-stage2-fixture | e46e0e88 | 0.07673168182373047 | 2000 | [46751251403](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46751251403) | 15544018328 |
| node:h7-stage2-flow | e46e0e88 | 0.10192608833312988 | 2000 | [46751256930](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46751256930) | 15543338747 |
| node:h7-stage2-judge | e46e0e88 | 0.149580717086792 | 2000 | [46751263076](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46751263076) | 15543438620 |
| node:h7-stage2-mesh | e46e0e88 | 0.1377253532409668 | 2000 | [46751269293](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46751269293) | 15546005281 |
| node:h7-stage2-runner | e46e0e88 | 0.11988234519958496 | 2000 | [46751275810](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46751275810) | 15544668744 |

兩個 ZIP 是本次重播下載的原件，旁附解包後逐位元組相同的 JSON。JSON 含各次量測的 SHA-256、成本檔與收據雜湊，以及原 importer 的逐檔輸出。
