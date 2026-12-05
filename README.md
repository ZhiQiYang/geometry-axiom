# 第 4 線五分鐘證據守門

公開提交 `1383e576def68bcab87d021375a9c2827de654ef` 對 main `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 的真合成提交 `6543ef7d6458cc362780e0c3a4b83285eed87929` 上，六套自測和候選單調性均通過。原 strict 啟動 38 秒後，GitHub 以五分鐘上限取消工作。該份 job 未回傳當次 strict 或架構結果。[原始工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47482604732/job/145556801522) · [完整輸出](original.log) · [GitHub 註記](annotations.json)

候選 `161fc12e26066b3f56cd8e7ce236a5fc5b857738` 的父提交為 `1383e576def68bcab87d021375a9c2827de654ef`，對父的唯一差異為 `.github/workflows/integration-tests.yml`。其完整 Git blob `412d9c8ea1231dbec47764b02def1d0187cd9e74` 與 #546 的固定提交 `80102e5c53259a6e70b5483fd47c9539c57edd45` 相同。五分鐘硬限、六套自測、兩個原判決與單調性均保留。只有 freshness 的 checkout 略過頂層 `evidence/`，仍簽出 `tests/evidence/` 與 `.github/evidence/`。六套自測和兩個原判決在同一 runner 上各依原順序執行，兩組退出碼都須為零。[候選差異](https://github.com/ZhiQiYang/geometry-axiom/compare/1383e576def68bcab87d021375a9c2827de654ef...161fc12e26066b3f56cd8e7ce236a5fc5b857738)

| 工作 | GitHub job | 工作秒數 | 自測組退出碼 | strict 與架構組退出碼 | 原件 |
|---|---|---:|---:|---:|---|
| exact-merge | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47483385704/job/145559295042) | 211 | 0 | 0 | [原始 ZIP](exact-merge.zip) |
| candidate | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47483385704/job/145559294926) | 249 | 0 | 0 | [原始 ZIP](candidate.zip) |
| self-red | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47483385704/job/145559295032) | 162 | 1 | 0 | [原始 ZIP](self-red.zip) |
| live-red | [failure](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47483385704/job/145559295023) | 154 | 0 | 1 | [原始 ZIP](live-red.zip) |
| restored | [success](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47483385704/job/145559294792) | 247 | 0 | 0 | [原始 ZIP](restored.zip) |

真合成樹與候選都跑完六套共 120 項自測、152 筆原始 strict 與完整架構輸入檢查。自測組移出 mutants_results 的 Git attributes 條目時，原 autocrlf 判準拒收；另一組只在凍結的架構收據增加一個 LF，原架構判準報 FROZEN_BASELINE。兩次各自的另一組原命令仍過。撤回前後的 Git bytes 與五個工作各命令 stdout、stderr、時間及退出碼均保存在 ZIP。 [逐命令核對](readback.json)

相同合成提交的完整簽出與稀疏簽出另有兩組 hosted 對照。[逐筆、物化與不可變原件對照](https://github.com/ZhiQiYang/geometry-axiom/blob/80c8cf6736954159ee035ec4a6822c3fe8f5480d/README.md)
