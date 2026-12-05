# L2：整合測試隔離補丁與驗證範圍

**狀態：權限設計已核可（2026-12-05，決策包 5b：選 A 並套 8 項上限；紀錄見 [L2-PERMISSIONS.md「核可紀錄」](L2-PERMISSIONS.md#核可紀錄)與[決策佇列.md 第 5b 題](https://github.com/ZhiQiYang/geometry-axiom/blob/9c1c5643fe907e4a7c9e0ff8fe00d5443a43b744/%E6%B1%BA%E7%AD%96%E4%BD%87%E5%88%97.md?plain=1#L83-L85)）；合併前的驗收條件仍未完成，不得合併。** 本補丁以 PR #544 的
`d38eaa901748b81ba47ed849d533cb46356d9693` 為原始基線；文件中的綠燈是本機合成測試結果，
不代表正式 GitHub runner、Docker 或完整產品 CI 已驗證。

## 權限如何分開

只有原來已獲准的擁有者 dispatch，或附有擁有者採入證明的 bot dispatch，能進入 main 的整合流程。
每個執行 PR 程式的步驟都先由 main 的控制程式重新查詢目前 PR、呼叫者與真實合流 commit 的兩個父節點。
任何一項改變，當步就停止。原來的 PR 與 main push 流程仍走原本的 Bash 執行方式。

| 執行位置 | 可做的事 | 帶出的資料 |
| --- | --- | --- |
| 可信 main 主機控制程式 | 以唯讀 token 查 GitHub；下載必要資料；建立容器；停止容器後收檔 | 原上傳路徑的普通檔案、受限的程序記錄 |
| PR 程式所在容器 | 執行原測試；修改自己的 checkout、Git 資料與暫存副本；使用容器內本機服務 | 沒有 token；沒有主機 sudo 能力；沒有網路；不能寫主機工作檔或 Actions 指令檔 |
| 主機上的兩個固定結果比較 | 僅比較 registry 的 `success` 或 browser 的 `skipped` | 退出碼；新測試逐字限制命令與環境，不能在相同名稱下換成 PR 程式 |

最壞情況下，PR 程式仍可能破壞自己的副本、拖到原時限、產生錯誤結果或不可信的記錄。
它的 stdout/stderr 只存成資料檔，不交給 Actions 的指令解析器。正式容器與 runner 的實際隔離仍待驗證；
本機的 mock launcher 測試不能證明容器、核心或主機工具鏈沒有漏洞。

## 每一道防線

1. **主機只取 main 控制碼。** 各 job 在任何 PR 執行前，從觸發的 `github.sha` archive
   `.github/scripts` 與字型 action 到 checkout 外。控制程式以 Python `-I` 啟動，拒絕從 PR 載入主機模組。
2. **每一步重驗身份與真實 checkout。** 重新跑原 `resolve`，保留擁有者／bot、parent run、artifact、
   PR head、base 與兩個合流父節點的原檢查；不改寫 `GITHUB_SHA`。
3. **所有 PR 程式都在私有副本中。** checkout 和 `.git` 複製位元組，不使用共享 Git objects；
   私有副本跨步驟保留，以維持原建置流程。原 runner temp 路徑在容器內對應私有 state，`/tmp` 也獨立。
4. **憑證與主機指令檔不繼承。** 唯讀 API 快照、事件資料、當步腳本與 registry helper 綁為唯讀輸入；
   原 registry 驗證只是改用離線傳輸，所有身份與實際父節點檢查仍在。
5. **快取權限關閉。** `evidence-adopt.yml` 與 `integration-tests.yml` 設 `cache-mode: none`。
   Dispatch 的中文字型安裝只取 main action 的安裝區塊，在 PR 啟動前執行；不跑 PR 本地 action，也不還原或儲存 Actions 快取。
6. **輸出只按原路徑收回。** native、registry、canvas、各 screenshot 路徑維持原白名單。
   停止／移除容器前不收檔；拒絕 symlink、hardlink、特殊檔與超量輸出。下載的 shard artifacts 另複製至唯讀輸入。
7. **PR 不能用 step output 跳過檢查。** 兩個 path scope 步驟只接受完整的 `browser=true\n`。
   `false`、額外欄位、額外空行或多行輸出均拒絕；私有 `GITHUB_ENV` 不向主機傳播。
8. **原預算不放寬。** 八個 job 定義、八處真實 checkout、六個 native shards、八個 browser matrix 條目及
   原 5／10／15／20／35 分鐘限制均保留；兩種字型安裝分支皆維持 8 分鐘。

## 舊測試接線的等強適配

固定 d38 原 workflow 對原接線斷言實跑得到 2 個具名 assertion failures，0 個 setup errors。
原因是既有 L2 已新增 `integration-context`，原測試仍只接受新增前的逐字內容。
以下適配保留原依賴與拒絕條件；沒有調整任何數量、golden、成本或時限。

| 原斷言 | 新斷言 | 保留的拒絕條件 |
| --- | --- | --- |
| browser 只列 `path-scope` | 精確列 `[integration-context, path-scope]` | 少了 path-scope 仍紅；只有明確 false 才能略過 |
| canvas complete 只列 `browser`，使用 `always()` | 精確列 `[integration-context, browser]`，保留 `always()` 並要求 context 成功 | 少了 browser、略過分支或成功判定仍紅 |
| native complete 列 `[native, registry-contract]` | 精確列 `[integration-context, native, registry-contract]`，保留 `always()` 並要求 context 成功 | 分別撤掉 native、registry 都紅；registry 結果仍須 success |
| registry event 直接取觸發事件 | 精確取已驗證 context 的 `event_name` | 改回未經 context 的來源即紅 |
| registry PR head 直接取事件 PR 欄位 | 精確取已驗證 context 的 `pr_head` | 改回 dispatch 上沒有該 PR 的來源即紅 |

原 `R391_DROP_BROWSER_NEEDS_PATH_SCOPE` 現在只撤去陣列中的 `path-scope`，保留 context。
原 skipped 分支完整保留原 bytes，故原刪除整個分支的撤回仍有效。
`test_l2_legacy_workflow_compatibility.py` 用 AST 只載入這兩組原斷言方法，方法內斷言維持原內容；
這項聚焦檢查不等同執行完整 native suite。

## 已完成的合成驗證

- Wrapper 先紅 16 個具名失敗，補丁後 17 項全綠。新增的一項是本機 `file://` partial clone：
  原 base catalog blob 真正缺席時，私有 remote 不可用會得到 exit 128；主機預載必要兩個 catalog 後綠。
- 原 d38 接線斷言 2 紅，等強適配後 2 綠。新增固定主機比較命令的限制也先紅後綠。
- 最終一起重跑 wrapper 17、原接線 2、context 14、執行隔離 22、workflow 5、producer source 19、registry hardening 12，
  共 91 項綠。這是此組測試檔的合計，與其他報告中的相同測試不可重複加總。
- 新／接續的 22 項具名撤回全部為 `0 / 1 / 0`，每次都有指定 assertion、沒有 setup error，並逐位元恢復原檔。
  包含兩個 workflow 快取政策、單一步驟 wrapper、main bootstrap、PR 字型 action、固定主機命令、
  當前 head、實際父節點、私有 checkout、scope 輸出、artifact 白名單、停止後收檔、base blobs、stdout 不外溢、
  原三項 R391、原 native／registry／browser 依賴，以及 registry event／head 來源。
- 原 context 的 6 項撤回仍全部 `0 / 1 / 0`。

## 尚未驗證

此環境沒有 Docker daemon。尚未在正式 GitHub runner 證明 Docker mount、主機 `/usr` 工具鏈與釘選映像 ABI、
Chrome／中文字型、完整 native/browser 原套件、正式 Actions 快取政策或 artifact 上傳的實際行為。
合成測試不連 GitHub、不 dispatch、不寫入遠端分支。這些邊界須保留在核可資料中，不能改稱正式 CI 全綠。
