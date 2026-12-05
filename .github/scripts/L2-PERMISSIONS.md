# L2：一次量測與採入——權限核可說明

**狀態：權限設計已核可（2026-12-05，選 A 並套 8 項上限，見文末「核可紀錄」）；合併前的驗收條件仍未完成，不得合併。**  
對應 PR #544；原基底 `d38eaa901748b81ba47ed849d533cb46356d9693`。本頁取代舊摘要中「唯讀 job 足以隔離 PR 程式」的說法；唯讀 token、主機管理權與快取是三件事。

## 誰能啟動，能做什麼

只有擁有者 **ZhiQiYang** 能從 main 手動啟動或重跑；每個有權限的 job 都核流程檔、事件、啟動者與重跑者。只處理本倉庫、開啟中、以 main 為目標的非 fork PR。推送或留言本身不啟動總控。

總控採入後，可由 GitHub 的機器人接著啟動整合檢查；該入口必須驗證這次擁有者啟動的父 run、attempt、發布原件與目前 PR head。機器人不能憑一個 PR 號自行取得入口。原本的 PR／main push 檢查仍是另有的既有事件。

流程找出欠缺量測與過期證據，呼叫原量測流程，以原匯入器準備候選。全數通過才在指定 PR 分支加一個只含本次證據的提交，排入原整合檢查並留言。它使用 GitHub 的短效 job token，不需要個人 token、模型金鑰或外部 API 金鑰。

| 階段 | GitHub 權限 | 實際邊界 |
|---|---|---|
| 準備、規劃、候選採入 | contents／actions／pull-requests:read | API 由固定 main 程式核對；會載入 PR 程式的規劃與匯入整段進隔離容器 |
| 派發量測與正式檢查 | actions:write，另有必要 read | 固定 main 程式，不執行候選程式 |
| 發布證據 | contents:write，另有必要 read | 獨立 job，只收資料，重核原件與允許路徑 |
| 留言回報 | issues:write，另有必要 read | 固定 main 程式在指定 PR 留言 |

**寫入 token 是倉庫層級；GitHub 沒有替它限制成幾個檔案。** 禁止改 main、合併、公理或流程腳本，仍依賴受審的發布程式逐項檢查。

## 每一道防線

| 防線 | 白話說明 |
|---|---|
| 身分與來源 | 同時核 repo、main、完整 workflow_ref、event、actor、triggering_actor；API 再核數字身分與 PR 來源 |
| 程序隔離 | 固定 digest 容器、非 root、禁止新增權限、無 capabilities、無外網；不掛 runner 家目錄、宿主行程或 Docker socket。控制程式與工具只讀，工作樹、Git metadata、暫存與輸出都是私有副本 |
| 憑證與快取 | 以允許清單重建子程式環境，不傳真 token、ACTIONS 服務能力或 runner 控制檔；main 總控與整合流程停用 Actions cache。整合 CI 的 PR 程式也經隔離，字型由可信版本安裝 |
| 保留原裁判 | 可信父程式取得 API 回覆與原始 artifact，製成唯讀快照，讓隔離端的原匯入器逐項重驗。未知 API、缺資料、雜湊不符直接失敗，沒有連網補抓或略過判定 |
| 生產者工具鎖定 | 除 YAML，也核實際量測控制腳本及受信依賴；修改、刪除、型別變化或新增遮蔽原模組的檔案都拒絕。修改量測工具須先獨立審查並更新可信 main |
| 原件與輸出 | 核 run／attempt／head／job／artifact 與雜湊，不拼不同執行片段；只收受限普通檔案，不把子程式輸出當 runner 指令 |
| 發布最後一關 | 再讀現行 PR；只增一個直接子提交與本次允許證據；expected-old 原子比對舊 head，force:false。別人先推進就停 |
| 相容與失敗 | 一般手動擷取仍無隱含信任錨；L2 缺 helper 或事件不一致仍拒絕。失敗不發布；發布回應不明確時只記「未確認」，不自動重送 |

受測產品與個別測試內容仍可隨 PR 改動。鎖定量測控制程式不代表已證明每一份新測試都誠實、完整；測試內容與產品行為仍須原本的 PR 審查，不能只因採入成功就通過終審。

**隔離範圍要分清楚：** 上述無憑證容器用於總控的規劃、採入，以及 main 派發的整合檢查。原四種量測 producer 沿用原執行環境，仍有唯讀 GITHUB_TOKEN 與 artifact runtime 能力，沒有改成這套無憑證容器；它們也沒有取得總控的寫入權限。

## 最壞情況與核可時告知的限制

在上述隔離步驟內執行的 PR 程式，可耗盡既定 job 時間、使測試失敗、產生被拒的資料；隔離正常時，不能因此取得主機 sudo、總控 token 或 main 快取寫權。這項保證不延伸到原四種 producer 的宿主執行環境。容器仍依賴 GitHub runner、Docker 與作業系統；不能宣稱排除所有核心漏洞。可信發布程式若另有缺陷，也可能誤用其倉庫寫權。

**原四種 producer 仍以可移動的 PR 分支派發。** 最後核對與 GitHub 解析派發之間若分支更新，結果驗證會拒收不符 run，但事後拒收不能保證不同版本的 workflow 從未開始執行。本次腳本閉包核對不消除這個原設計限制。2026-12-05 核可時已告知並接受這個執行範圍（見「核可紀錄」）；日後若要排除它，須另改成固定可信入口。

main dispatch 實際檢查 PR 的真實合流樹，但 check suite 仍掛在 main 事件上，不替代 PR required checks。取消或斷線可能發生在分支已更新、回報尚未送達之間，須核對完整 head。

規劃結果來自執行過 PR 程式的隔離程序。派發器會驗證任務格式、種類、名稱與重複項目，單次上限為 8 項（`evidence_adopt.py` 的 `MAX_PLAN_TASKS`）；超過就在派發任何量測前整批拒絕，改走人工流程。過去單次採入最多 6 項任務：4 項量測（native、canvas）加 mutation 與 architecture（例 `a26437e23`；截至 main `16f64b652` 全史 3271 個非合併提交實數，不計建立 `tests/native-costs.d` 的 R386 遷移 `41edb35c5`、`0faefd584`）。8 項時最壞約 6 個 35 分鐘量測、一次完整 mutation 與一次 architecture。任務集合是否確實需要量測，仍沒有由可信來源獨立重算；上限只限制單次耗用量。提高上限等同更改本頁權限範圍。

## 核可紀錄

使用者 2026-12-05 對整份決策包（14 題）回覆「都照你的建議，推」。決策包 5b 的建議是「選 A，並套 8 項上限補丁」，所以核可的是：

- 方案 A：擁有者手動啟動、自動採入。上表各 job 的短效 GITHUB_TOKEN 權限，即 dispatch 與 dispatch-ci 兩個派發 job 的 `actions:write`、publish 的 `contents:write`、report 的 `issues:write`。
- 單次派發上限 8 項（`MAX_PLAN_TASKS`）。超過就整批拒絕、改走人工；提高上限等同更改本頁權限範圍，要另行核可。

出處：[決策佇列.md「2026-12-05 決策包 14 題 🔒」第 5b 題](https://github.com/ZhiQiYang/geometry-axiom/blob/9c1c5643fe907e4a7c9e0ff8fe00d5443a43b744/%E6%B1%BA%E7%AD%96%E4%BD%87%E5%88%97.md?plain=1#L83-L85)（commit `9c1c5643f`；使用者原話在同節 L44）、[#550 留言 7439230242](https://github.com/ZhiQiYang/geometry-axiom/issues/550#issuecomment-7439230242)（雲端 Claude 以擁有者帳號寫的轉錄紀錄）。

決策包 5b 同時告知、沒有因此消除的限制：可移動分支的派發競速（見上節），以及 main 沒有分支保護。核可權限不代表這兩項已排除。

核可權限不等於可以合併。真 runner 隔離、正式量測與完整 CI 完成前，維持 draft、不得合併。已驗、未驗與原始 log 以交付索引為準。

依據：[缺口回報](https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7325524545)、[registry 回歸](https://github.com/ZhiQiYang/geometry-axiom/pull/544#issuecomment-7325770056)、[GitHub cache-mode](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)、[原子 expected-old](https://docs.github.com/en/graphql/reference/git)。
