# 守門不變對照

本片只有新增檔案，沒有改任何原有測試、時限、golden、pin、registry、收據、成本或 workflow。下表的「拒絕」是拒絕把缺證情形認證為已驗；L3 本身不取代原 CI 的硬拒絕，也不擋合併。原本會由既有守門拒絕的情形，仍交同一份未修改的程式判定。

原正式入口保留：integration-tests.yml 的 evidence freshness（第 49–50 行）、registry contract（第 114 行）、native／canvas 與 coverage；native_registry、evidence_records、evidence_architecture 及 reader 工具本身都未修改。上述原檔行號以本片固定基底為準。

| 原本需拒絕／補證的情形 | 本片對應位置（定稿行號） | 處理及原守門保留方式 |
|---|---|---|
| 未核可的公理變更 | `.github/scripts/merge_readiness.py:184` | 列出公理變更；使用者全文核可仍由原 AGENTS／終審負責。 |
| 夾帶未宣告檔案 | `.github/scripts/merge_readiness.py:190` | 逐檔差集待審，不把作者理由當成授權。 |
| 減少舊斷言、同數目替換裁判 | `.github/scripts/merge_readiness.py:232` | 逐條保留刪改原文，舊測試本身與原時限不動。 |
| 增加時限／預算、減少 expected／斷言計數 | `.github/scripts/merge_readiness.py:253` | 列 JSON before/after；文字型規則另逐行列出。 |
| 改 golden、byte pin、skip 或突變基準 | `.github/scripts/merge_readiness.py:242` | 列基準 bytes 差異，不幫作者重算或接受新的基準。 |
| retired／equivalent／hash 清單改動 | `.github/scripts/merge_readiness.py:257` | 列值變更；仍交原 strict judge 與既有政策判定。 |
| 改固定歷史收據／架構產物 | `.github/scripts/merge_readiness.py:307` | 保留 AGENTS 固定歷史 bytes 的限制，不自動採入。 |
| 缺來源、逾時、矛盾或錯樹的重現材料 | `.github/scripts/merge_readiness.py:272` | 只認完整命令／雜湊及相同 base/head/merge/tree；before=after=真合流 bytes 才可記 reproduced。 |
| 驗證現有收據被冒稱重新執行 | `.github/scripts/merge_readiness.py:323` | 保留 validated 字樣並標未驗；不偽造 run、成本或 census。 |
| 工具本身已改，拿新工具自證 | `.github/scripts/merge_readiness_probe.py:653`、`.github/scripts/merge_readiness_probe.py:673` | 停止該組自動認證，保留缺失／改動清單。 |
| 內文 base/head 或檔數不符 | `.github/scripts/merge_readiness.py:365` | 逐欄對真 SHA、合流差異與正式登錄；不改內文來消除發現。 |
| 疊著在途 PR 舊提交 | `.github/scripts/merge_readiness.py:416` | 指出 included/current 與 PR；歷史不足明示未驗。 |
| 把 main 修正覆回祖先或刪掉 main 新檔 | `.github/scripts/merge_readiness.py:427` | 真 blob／不存在狀態比對；其他語意回退仍需審查。 |
| 撤回沒有入口或具名裁判 | `.github/scripts/merge_readiness.py:482` | 保留具體缺失；存在入口也不當成真 0/1/0。 |
| 鎖定區段被修改或移除 | `.github/scripts/merge_readiness.py:545` | 只用可信 base 的鎖定狀態，刪鎖記不會解鎖。 |
| 錯的合流父提交 | `.github/scripts/merge_readiness.py:569` | 七項未驗；CI 另以 API／Git 雙重核對。 |
| fork／非 main／其他 repo | `.github/scripts/merge_readiness_ci.py:133` | 不把它當成此工作包已分析的本 repo 合流。 |
| 過期 head/main/內文報告被當成當前結果 | `.github/scripts/merge_readiness_ci.py:392` | 渲染摘要前重讀，舊報告不當成當前結果。 |
| 把報告改成合併通行證 | `.github/scripts/merge_readiness_ci.py:223` | 摘要程式要求 advisory=true；沒有 required-check 採用或合併動作。 |
| 收集掛住或只寫出半份 metadata | `.github/scripts/merge_readiness_ci.py:340` | 180 秒整體硬上限，終止整組子程序、保存原始輸出並列未驗。 |

## 驗證界線

T/P 的 git apply --check 與實際套用、正反測試及具名撤回原件隨交付提供。差異全部為新增路徑，能以 git diff --name-status 核對。這是既有 bytes 未變的靜態證據，不冒稱全部產品 suite 已實跑。真正 Docker、GitHub Actions、正式產品 native／canvas 及量測來源均未驗；套用端仍須跑原有 CI。

新增工作量／資源上限只限制本報告能觀察多少；超限輸出未驗，沒有放寬任何正式產品時限或降低原接受標準。
