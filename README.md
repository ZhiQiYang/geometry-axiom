# 18-7 兩種寬度的實際操作證據

修前與修後各從原始 flow-A 完整專案開檔。在面內建立互頂草稿、返回畫布，再按已選面上的角材條帶。修前雖顯示拒絕訊息，仍會選取角材 1 並重畫檢查器；修後保留草稿及原選取。每組亦核對冷開、角材確認及復原、宿主尺寸、參數引用和容量拒絕。

| 寬度 | 產品 | 結果 | 點擊前 | 拒絕後 | 原始記錄 | 完整 ZIP |
|---|---|---|---|---|---|---|
| 1400 px | 修前 | 8/9，D 轉紅 | [點擊前](1400/before/screens/d-before-click.png) | [拒絕後](1400/before/screens/d.png) | [JSON](1400/before/result.json) | [ZIP](1400/before/original.zip) |
| 1400 px | 修後 | 9/9，負控制 9/9 | [點擊前](1400/after/screens/d-before-click.png) | [拒絕後](1400/after/screens/d.png) | [JSON](1400/after/result.json) | [ZIP](1400/after/original.zip) |
| 390 px | 修前 | 8/9，D 轉紅 | [點擊前](390/before/screens/d-before-click.png) | [拒絕後](390/before/screens/d.png) | [JSON](390/before/result.json) | [ZIP](390/before/original.zip) |
| 390 px | 修後 | 9/9，負控制 9/9 | [點擊前](390/after/screens/d-before-click.png) | [拒絕後](390/after/screens/d.png) | [JSON](390/after/result.json) | [ZIP](390/after/original.zip) |

每個 ZIP 均與 GitHub Artifact API 的 SHA-256 及大小一致。每份走查記錄包含七張截圖的 SHA-256。各寬度在點擊前的修前、修後畫面逐位元相同。[來源、提交與雜湊清單](index.json)

Node 具名撤回驗證使用原始 T、P 及撤回後完整入口。將選取被拒後立即返回的一行暫時撤回時，同一個保留角材選取的斷言轉紅。重放、撤回、還原及既有回歸均保留原始輸出。[T](node/T.tap)　[P](node/P.tap)　[撤回](node/withdrawn.tap)　[還原](node/restored.tap)　[既有回歸](node/W1.tap)　[走查裁判](node/judge.tap)

本存檔記錄 #556 成員分支的 Chromium 操作。main 合併後的整合驗收由 #560 記錄。
