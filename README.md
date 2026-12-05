# 第四線 #546 五分鐘證據守門的隔離驗證

受測合併樹 `99d4eb0f1dde5f8015f3c49945c3554662410623` 與公開 PR head `8f835697d022be5296ac8c84a477dee3e0ab6e46` 的完整 Git tree 相同。此輪保留五分鐘 job 上限和原 sparse checkout。先檢查基底 `16f64b652bf9100c8db1d563dbba5b1c7f42a459` 的候選包含關係，再於同一 checkout、同一 runner 同時執行兩個原本獨立的工作。自測組依原順序執行六套，自身資料與架構組依原順序執行 strict 與架構。兩個結束碼都須為零。五個工作各用獨立的 GitHub runner，未設 MUTATE_* 或重新指定快取、暫存及 store 的位置。[隔離載具](https://github.com/ZhiQiYang/geometry-axiom/blob/9acff2149d5fdc424dd157922942f55f606c462b/.github/workflows/h7-freshness-time.yml)

| 工作 | checkout 秒 | 六套秒 | strict 與架構秒 | job 秒 | 兩組 exit | GitHub 結論 | 原件 |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| [exact-merge](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47479691519/job/145547429100) | 25 | 177.86 | 53.64 | 206 | 0／0 | success | [原 ZIP](exact-merge.zip) |
| [candidate](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47479691519/job/145547429141) | 24 | 172.42 | 52.25 | 201 | 0／0 | success | [原 ZIP](candidate.zip) |
| [self-red](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47479691519/job/145547429182) | 23 | 128.23 | 38.83 | 157 | 1／0 | failure | [原 ZIP](self-red.zip) |
| [live-red](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47479691519/job/145547428879) | 24 | 175.47 | 51.88 | 204 | 0／1 | failure | [原 ZIP](live-red.zip) |
| [restored](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47479691519/job/145547429102) | 26 | 134.59 | 39.33 | 166 | 0／0 | success | [原 ZIP](restored.zip) |

真正合併樹上六套共 120 項，依原命令分別為 25、39、24、5、22、5 項。monotonic 保留基底 1,497 筆，新增 156 筆，共 1,653 筆。strict 逐原 ID 核全表 152 筆，exit 0，143 killed、1 crashed、5 equivalent、3 retired；該次未重驗執行檔 bytes。架構完整 JSON 與前次原始成功收據相同，輸入鍵 `bf7adfc96ad65cb059f5c109a0f362ff78627d64a0cbe2bc1ac358fb9e2d2496`、374 個 owned、312 個 exclusions、三份來源及原本的排序選擇。所有命令輸出與逐項 return code 收在上述 ZIP。

自測負控撤掉 .gitattributes 對 tests/mutants_results.json 的位元組保護，原 autocrlf 測試具名拒絕；同樹 strict 與架構完整通過。另一負控只在凍結架構收據加一個 LF，原架構檢查報 FROZEN_BASELINE，同樹六套與 strict 都通過。兩份不同故障對應的 job 均為 failure。雙撤回工作先逐 byte 回到原 Git blob，再跑相同完整守門；兩張 original/changed/restored SHA-256 與各負控相同。

原正式串行工作在五分鐘到期前，已完成六套、monotonic 及 strict；架構未印結果。[正式原日誌](original-sequential.log)。[隔離候選](https://github.com/ZhiQiYang/geometry-axiom/compare/8f835697d022be5296ac8c84a477dee3e0ab6e46...80102e5c53259a6e70b5483fd47c9539c57edd45) 只改 integration-tests.yml。雲端實測候選為 `8292aefdc48691951fc3a10592abb29035493089`，其後 `80102e5c53259a6e70b5483fd47c9539c57edd45` 刪去一行多餘說明；兩版每個可執行 byte 相同。此次只量測 freshness 工作，未重跑 native/browser，也沒有把五分鐘的偶發時間變異當成已排除。

[逐命令、輸出碼、時間及來源的機器核讀](readback.json) · [Actions job 步驟原文](jobs.json) · [GitHub 原 ZIP 清單](artifacts.json)

同一合併樹的原順序重演亦於五分鐘到期：第一套 25 項耗時 199.900 秒，六套 120 項皆過；同樣印出 1,497→1,653 與 152 筆 strict 0，0.048 秒後取消，架構尚無結果。[重演日誌](repeat-sequential.log)
