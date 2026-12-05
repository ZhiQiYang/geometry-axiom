# L5 權限說明：把 PR 接上新版 main，或把幾張 PR 組成列車

**核可範圍只到報告模式。** 決策包第 5a 題（使用者 2026-12-05 回覆「都照你的建議，推」）：
准合併，但只用報告模式；publish 等 `l5-publication` 審批關卡設好後另准。
原補丁基底是 PR #541 `9e3f16c1c08e007a344577054d8700c5c6682283`；報告模式守門加在 `ffc52728cf0d6bec6458870a5b845f4535455367` 上。對照 main
`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。補丁與測試不代表已啟用自動寫入。

## 寫入工作預設關閉（程式強制）

- publish 工作的 `if` 第一條是 `vars.L5_PUBLISH_APPROVED == 'true'`（`l5-continuation.yml:133`）。
- 這個 repo 變數沒設時是空字串，publish 工作直接略過，不配發寫入票；
  勾 `publish=true`、選 `resume`／`train` 都一樣。
- 只有使用者另准 publish 後，才由擁有者在 Settings → Secrets and variables → Actions → Variables
  設 `L5_PUBLISH_APPROVED=true`。這屬安全授權（`AGENTS.md`「只問五類」），agent 不得自行設定。
- 另准前要先做：`l5-publication` 設審批人，並考慮替 main 開分支保護（目前沒有，見下節）。
- 測試：`test_l5_permissions_hardening.py:96`
  `test_publish_stays_off_until_repository_variable_explicitly_approves`；
  撤回 `l5_permissions_withdrawal.py` 的 `publish-report-only-gate`。
- `resume`／`train` 的 prepare 用同一個變數守門（`l5-continuation.yml:30`）：
  它只為 publish 產生候選，不在本次核可範圍。變數未設時整個工作略過，只剩 `mode=report` 會執行。
  測試：`test_l5_permissions_hardening.py:122`
  `test_resume_and_train_prepare_stay_off_until_publish_is_approved`；
  撤回 `l5_permissions_withdrawal.py` 的 `prepare-report-only-gate`。

## 誰能啟動，會得到什麼

只有擁有者 **ZhiQiYang 本人**能在 GitHub Actions 手動啟動或重新執行。
必須從本專案 main 的指定流程檔啟動；別人推程式、留言或從另一份流程啟動都不符合入口。
預設只產生報告（`mode=report`、`publish=false`），可以先看哪些分支能接、哪些有衝突。

以下是另准 publish、設好 `L5_PUBLISH_APPROVED=true` 之後的行為；目前不會發生。
明確選 `publish=true` 後，才會啟動另一台負責發布的機器：它能把通過檢查的合流提交
加入本專案既有 PR 分支，或建立一條新的列車分支。正常流程不改 main、不合併 PR、不強推，
不改公理、工作流程、actions、prompts 或控制腳本；真衝突留給人工處理，不能偷偷選一邊。
每個新 head 仍需要正式 CI 與獨立終審。

## 每道防線，以及它在保護什麼

| 防線 | 白話說明 |
|---|---|
| 1. 兩個工作都先驗身分 | prepare 與 publish 各自核對專案、擁有者 ID、原啟動者、重跑者、main、手動事件與完整流程檔位置；進入第一步及控制程式後再驗。發布不能只靠前一個工作替它檢查。 |
| 2. 工具材料固定內容 | 容器底圖固定完整 digest；套件只從 `20261120T000000Z` 的 Ubuntu 快照取得，三份簽章索引另有已提交的精確 SHA-256。即使拿到另一份合法簽署的索引也不接受；直接與間接相依套件都鎖在這些索引。缺版本、簽章／雜湊錯誤、安裝失敗都停止，沒有改抓最新版的備案。 |
| 3. PR 程式與寫入票分開 | 可能載入 PR 程式的準備工作在無網路、無權杖、非 root 容器內執行；來源與控制工具唯讀，只有暫存及輸出能寫，另限制程序數、記憶體及 CPU。發布工作在獨立機器，只執行固定 main 的控制程式。 |
| 4. 固定來源，再獨立重算 | 先固定 main 與每張 PR 的完整版本；發布時重新從原始版本計算遷移、合流、父提交及檔案內容，不直接相信準備容器交來的 bundle。PR 關閉、換來源、版本移動或資料不完整都拒絕。 |
| 5. 寫入範圍有限 | 拒絕 fork、main 目標、危險路徑、符號連結與受保護檔案；只接受正常 Git 能乾淨完成的合流及原工具認可的證據聯集，不手填數量、成本或收據。 |
| 6. 更新當下仍要是同一舊版本 | GitHub 在同一次原子操作中核對 `beforeOid` 與 `force:false`。即使分支移動後仍可順著歷史前進，只要和原先記住的版本不同，就不能採用原決定。新列車使用只能新建的操作，已有同名分支就拒絕。 |
| 7. 不拿模糊結果當成功 | 網路中斷、API 錯誤、回覆無法綁定本次請求，都記「發布結果未確認」，不重新讀一個新舊值硬試、不改走較弱的更新方式。多張 PR 是逐張發布，前面成功、後面停止時會列部分成功。 |
| 8. 保留人工核可與驗收 | 發布先要 repo 變數 `L5_PUBLISH_APPROVED=true`（預設關閉，見上節），再綁 `l5-publication` environment；但名稱不等於已設好審批人，必須另查 GitHub 實際設定。自動化不代替使用者權限核可、正式檢查或合併判斷。 |

## 實際拿到的權限與最壞情況

準備工作只有讀取程式與 PR 的權限。發布工作拿 GitHub 每次工作自動核發的短效
`contents:write` 與 `pull-requests:read`，寫入票只交給最後的發布步驟；不使用 PAT、模型金鑰或新的 App 私鑰。
PR 程式在隔離正常運作時可以破壞自己的暫存輸出、讓這次準備失敗或耗到資源上限。
容器仍依賴宿主的隔離能力，不能把本機測試說成已證明正式 runner 絕不會失守。

寫入票本身是整個 repository 的權限，**不是 GitHub 逐路徑限制的票**。
若可信 main 的發布程式或發布機器本身遭破壞，最壞可能在票有效期間改動其他分支；
「不能改 main／保護路徑」由上述程式防線約束，不能宣稱權杖本身沒有該能力。
另外，發布已送出但回覆遺失時，分支可能已更新；此時必須先核對結果，不能當作零寫入重跑。
main 目前沒有分支保護（2026-12-05 查：`branches/main` 回 `protected:false`，rulesets 為空）。

## 已知未驗與後續

已驗的是合成 Git repository、假 API／APT 及具名撤回；正式 GitHub dispatch、實際 Docker 建置與隔離、
真 GitHub 原子更新、environment 審批人設定及新 head 正式 CI 均**未驗**。
既有 PR 盤點仍是舊快照，本補丁不宣稱已重新盤點所有 PR，也不保證 token 推送後 CI 必然自動跑完。
使用者已選「准合併，只用報告模式」（決策包 5a）。publish 要等 `l5-publication` 審批人設好、
正式 runner 驗收完，使用者另准後才開變數；在那之前寫入流程不啟用，維持人工接續。
`l5-publication` 是否存在、審批人與 bypass 設定：未查證（API 回 403）。

技術來源及重播方式：[依賴鎖定](L5-DEPENDENCIES.md)、[接續工具](L5-CONTINUATION.md)、
[GitHub 原子更新規格](https://docs.github.com/en/graphql/reference/git#updaterefs)、
[Ubuntu 快照服務](https://snapshot.ubuntu.com/)。
