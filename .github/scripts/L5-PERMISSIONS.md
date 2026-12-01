# L5 權限與攻擊面

基底：`43d7e01f98515d894cbd3a539391efcb0cc51e7c`。本頁供合併前核可權限設計；沒有在正式 GitHub runner 執行或推送。issue #536 共同規則要求會寫 repo 的 workflow 在合併前取得使用者核可，交付補丁不代表核可或已啟用。

## 觸發者與授權範圍

只開 `workflow_dispatch`，必須是本 repo 的 main 版 workflow，`github.actor` 與 `github.triggering_actor` 都是 ZhiQiYang。控制器另外核對固定 repo、owner ID `59477728`、事件、workflow_ref 及觸發 main SHA。其他人重新執行也拒絕。本片沒有 main push、issue_comment、pull_request_target 或 schedule 入口。

只接受仍 open、head.repo.full_name 等於 `ZhiQiYang/geometry-axiom` 的 PR；拒絕 fork、main 目標、不安全分支名稱與未固定的完整 SHA。輸入是 PR 正整數和順序，不能給 shell 命令、遠端 URL 或 merge strategy。`publish` 預設 false。

## 權限與程式碼執行

| 階段 | 權限與執行內容 | 防線 |
|---|---|---|
| prepare 控制 | contents/read、pull-requests/read；固定 main 的控制器與回歸測試 | 公開 clone 不保存 credentials；snapshot 固定 main 與每個 PR head。 |
| report／build 容器 | 無 GitHub/Actions 權杖、無 API 金鑰；固定 main evidence_train/adapters，但會間接載入候選 judge | network none、cap-drop ALL、no-new-privileges、非 root、唯讀 rootfs/trusted/inputs/snapshot，只有 output 與 scratch 可寫；程序、記憶體與 CPU 有上限。 |
| 收集 | 控制器只讀指定、有限大小的正常檔 | 容器退出後才收集；拒絕 symlink；不依報告內容執行命令。 |
| publish | 獨立 runner，contents/write、pull-requests/read；只執行固定 main 的控制器 | 先重取原始 heads，使用固定 main root 的 judge 重做遷移，再以純 Git 重新計算來源 merge、證據聯集與每站 commit。完全不使用候選 bundle 執行或上傳任意 objects。只在最後的 publish step 注入短效 GITHUB_TOKEN。 |

信任邊界不能只看 adapter 路徑：原 `evidence_records.py` 會從 `--root/tests/mutate.py` 載入 judge，`evidence_architecture.py` 也載入候選 scanner，因此候選準備必須在隔離容器內。publisher 的重播則將 root 固定在 main，且不呼叫 prefix judge。`without_credentials()` 對重播子程序移除 GitHub、Actions、API 金鑰與外部 Python path，再復原父程序環境；權杖不進重播的 Git／Python 子程序。

## 更新 ref 前的拒絕

重新讀 main 與全部 open PR 的 repo/ref/head/census；任何移動、關閉或資料不完整都拒絕。上傳重算 objects 之後、更新 ref 之前還會再讀一次。artifact 裡的 tree、head、parents、migration、target 或核准旗標與獨立重播不符也拒絕。

既有 PR 用 GitHub ref API `force:false`，只允許 fast-forward；沒有 `--force`、`--force-with-lease` 或 `+refspec`。新列車使用 create-ref POST，分支存在時伺服器拒絕，不做可覆寫的 PATCH。不得推 main。請注意：更新 ref API 沒有原子 expected-old SHA 欄位；最後一次快照與 PATCH 之間的競態仍由伺服器的 fast-forward 規則防止丟提交，不能宣稱有完整跨 API 交易。網路遺失或伺服器結果不明回報 `published:null/outcome:unknown`，不說零寫入。

`公理層.md`（任何層級同名檔）以及 `.github/workflows`、`.github/actions`、`.github/prompts`、`.github/scripts` 的 mode/type/blob 都受保護。接續結果相對原 PR head 帶入這些路徑的 main 變化也只報告；共同規則沒有授權例外。train 的 protected baseline 是固定 main。

所有真正 Git 衝突都停下；不使用 ours/theirs、merge=union 或 refs 選邊。遷移及不可變證據聯集仍走原工具，不寫 count/cost/receipt。Python 清單工具只給 `auto_apply:false` 建議，不接自動解衝突；JS 清單僅有人工同原則，尚未實作或實跑 JS 合流器。

本機只報告會借用來源 object bytes；實測 Git 會 freshen 部分既有 loose object 的 mtime。來源 paths／bytes／inode、HEAD／refs／index／config 不變，但不能把這說成 metadata 完全不動。workflow 已把輸入掛載 readonly；同樣要求 metadata 隔離的本機使用者應用相同容器入口。正式 runner 上唯讀掛載的執行效果仍未驗。

## 核可、最大權限與剩餘邊界

workflow 宣告 `l5-publication` environment，但名稱本身不證明 repo 已設定 required reviewers；這個設定目前未驗。合併前須依 issue #536 取得使用者對本頁與最終 workflow 的核可；若將 environment 作第二道核准門，還要確認 GitHub 中的實際 reviewer 與 bypass 設定。

短效 GITHUB_TOKEN 的 `contents:write` 是 repository 層級權限，並非逐路徑 ACL。若可信 publisher 或 runner 遭取代，權杖有效期間可能寫其他 refs。因此固定 main 工具、job 隔離、重播比對、範圍拒絕與最末步 token 都不能省略。隔離 build 的候選程式碼最多影響自己的可寫目錄及受限資源；沒有 repo 寫權杖或模型 API 金鑰。

正式 CI、量測、證據 freshness 與終審都不被本工具取代，`merge_ready` 永遠 false。GitHub 現行官方文件說明：GITHUB_TOKEN 引發的 PR opened/synchronize/reopened 會建立待核准 workflow runs；一般 push 不直接引發新 workflow。main 的 integration-tests.yml 沒有 workflow_dispatch。不能保證自動推送後 CI 無人介入完成；報告須標示待核准／未驗，不額外引入 PAT、App 私鑰或 API 金鑰。

## 來源與驗證範圍

- `.github/workflows/openai-worker.yml` 同基底的 prepare/work/push/report 分權、固定檢查與 token 最末步做法。
- `.github/scripts/evidence_records.py` 的 OriginalJudge，以及 `.github/scripts/evidence_architecture.py` 載入 scanner 的路徑。
- `.github/scripts/EVIDENCE-CANDIDATES.md` §2、§3、§6 的先 migrate 再 merge、原 judge 與證據聯集契約。
- https://docs.github.com/en/actions/concepts/security/github_token （2026-12-02 查讀）。

已執行的合成測試與具名撤回，以 issue #536 交付索引及其原始輸出封包為準。正式 runner 的容器隔離、GitHub ref API、競態與 CI 待核准路徑仍未驗；合成 MockGitHub 測試不能替代它們。
