# 第 4 線公開 PR 的正式驗證

本次為 #560 head `161fc12e26066b3f56cd8e7ce236a5fc5b857738`，base main `16f64b652bf9100c8db1d563dbba5b1c7f42a459`，實際執行合成提交 `0aaee1cdc09a627a3bfe32f33c8131d8844bbb5a`。這份紀錄保留該 PR 的正式工作、原始收據與合成樹。

| 正式 workflow | 成功工作數 | 連結 |
|---|---:|---|
| Geometry integration | 19 | [run](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47484496494) |
| Win32 build (mingw-w64) | 1 | [run](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47484496468) |
| R06 browser mutation evidence | 2 | [run](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47484496534) |

原生六個分片完整聯集為 374 套，實際執行 374 套，套件重疊為零。計數型斷言通過 7064/7066，登錄允許的略過數為 2。

canvas 兩片的 111 段、7,422 項通過原 golden 比對。每份分片 ZIP 的 manifest、指向的原檔 SHA-256、分片代號、執行 SHA 與 PR head 均比對成功。P89 原有 19 項，P5341 合計 52 項。

五分鐘 freshness 真 job 耗時 4 分 1 秒。六套自測 120 項，兩路 exit 均為 0。152 筆嚴格檢查與架構完整輸入鍵通過；不可變候選 1,497→1,880，基底全被保留。[原工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47484496494/job/145563354002) · [工作原文](freshness.log)

| 原件 | GitHub artifact ID | SHA-256 |
|---|---|---|
| [canvas-complete-coverage](canvas-complete-coverage.zip) | 15919417448 | `b4753c08cfaa52609fd0f6cfda4a348106e1112a03f1af2a941e5958e6b3c59f` |
| [native-complete-coverage](native-complete-coverage.zip) | 15918631940 | `4d8ece9992abb2188482ef78c6223e4f66643ddb2e56aefb1eff544dec8baac8` |
| [canvas-shard-1](canvas-shard-1.zip) | 15918473531 | `b0572dc06569c6f9429aac64822ee9ba804af1ba86b04c86a2f73f65aa169311` |
| [canvas-shard-2](canvas-shard-2.zip) | 15918404880 | `8b813a35d63b1a9ae6edc4833e9026e4debebe5c5e7ae56573b022aea0b1e934` |

採購流程的兩寬真 main 重走、CSV 下載與使用者驗收另依合併後結果記錄。
