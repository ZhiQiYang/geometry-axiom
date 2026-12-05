# 第 11 項　空間頂面副本經材料頁返回

第 4 線隔離合流驗收，L2。受測基底 `1cf33b1bb5bfff15c06b8241f97be945835e8039`，T `065dacd52a1c34cdcea250b8a7ed4e8e10aaaec3`，P `1d8030e134ef9112910742849fa9dce2432e3f29`，整片撤回 `194db344b3b57851cda39d35af41ef6dc2d77899`，還原 `e7868cfde955ccbd82820e58856c536f4ba14b5c`。還原與 P 具有同一個 Git tree。正式收據採入後的候選為 `e2066fad63bfd225f5dbf20bdfc749cdcc419187`。兩份原補丁取自 [#562 審查交付](https://github.com/ZhiQiYang/geometry-axiom/pull/562#issuecomment-7430841345)。

在真實的 15 支角材專案裡，從已保存空間選頂面並建立獨立副本，於副本輸入名稱，從工程規格按「返回原面鋪排」。兩個寬度在修前均保留原有七項；新增的第八項指出來源身分消失，而且最後一次 `panel-fill-read` 後沒有重新讀 `surfaces`。修後兩寬都顯示原來源說明。真服務回覆第 3 號副本，原點 `[0,0,3000]`、U `[1,0,0]`、V `[0,1,0]`、N `[0,0,1]`。草稿、未指定的結構側、模型及復原歷史各保留原狀。[雲端執行](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472937648)

|寬度|版本|通過|原件|
|---|---|---:|---|
|1400 px|修後|8/8|[操作紀錄](after-1400/result.json) · [返回時截圖](after-1400/screens/11-source-identity-after-material-return.png) · [完整 ZIP](archives/15913160000.zip)|
|390 px|修後|8/8|[操作紀錄](after-390/result.json) · [返回時截圖](after-390/screens/11-source-identity-after-material-return.png) · [完整 ZIP](archives/15912925617.zip)|
|1400 px|修前|7/8|[操作紀錄](before-1400/result.json) · [返回時截圖](before-1400/screens/11-source-identity-after-material-return.png) · [完整 ZIP](archives/15912457714.zip)|
|390 px|修前|7/8|[操作紀錄](before-390/result.json) · [返回時截圖](before-390/screens/11-source-identity-after-material-return.png) · [完整 ZIP](archives/15913145815.zip)|

原 Node 測具修前與整片撤回各 19/21，P 與還原各 21/21。第一次具名紅為 `SPACE11_COPY_RETURN_KEEPS_SPACE_SOURCE`；置換原生原點時，具名紅為 `SPACE11_CHANGED_NATIVE_COPY_CANNOT_RESUME`。P 拒絕已變幾何、保留原草稿與禁止確認；恢復真實框架後可重讀並回到同一副本。PF5 intake 1/1、PF6 parent 18/18 在四階段皆通過。[T 原輸出](original-units-before/pf5-original-and-new.stdout) · [P 原輸出](original-units-fixed/pf5-original-and-new.stdout) · [整片撤回](original-units-withdrawn/pf5-original-and-new.stdout) · [還原](original-units-restored/pf5-original-and-new.stdout)

獨立撤回 `&&!s.spaceFace` 使已驗副本採讀普通 placement，21 項中唯有 `SPACE11_AUTHENTICATED_COPY_BYPASSES_ORDINARY_FRAME_PREFILL` 轉紅。還原後 21/21。測具為兩路提供相同的有效 frame，分別量出是否讀過 fallback；這組合法輸入上的最終表單值相同。H4 原六個撤回各保留基準 0、撤回 1、還原 0。[單撤 guard](original-units-fixed/ordinary-fallback-guard-withdrawn.stdout) · [H4 原六項](original-units-fixed/original-six/manifest.json)

官方 Node 量測確立 21 項，原 importer 逐位元組採入。舊架構鍵失效，新鍵 `efd83968cd4d7ee7d4585c7a4716af285f14f3b6e31f6ddbbcf0d9df2327d3f4` 對應九份官方原始輸出；預設突變 152 筆仍 fresh，原 `materialize` 與 `tests/mutate.py --check` 皆為 0。原執行收據採自既有正式 Mutation run，本次核 freshness。[Node 量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472817039) · [架構量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472821287) · [採入與原 strict](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473458653)

## 真 main 合流後重走

在有登入 `gh` 的目錄執行 `python dispatch-space11.py --main`。它當下讀取遠端 main，核 #560 的合流屬於該 main，在 GitHub 建立僅有 `contents: read` 的兩寬走查。受測固定為當時的 main 完整 SHA，控制以實證載具 `463c247317a3173d22c54d3f6abf39c23b3f4e87` 為父。八個原判準、15 支角材場景、兩寬截圖與原生回覆一併保留。`--plan` 只讀狀態；同一 main 與載具的同一輪不重派。合流後的真 main 與下游 H4 正式驗收仍待執行。[派送腳本](dispatch-space11.py) · [逐檔 SHA-256 與 Git blob](manifest.json)
