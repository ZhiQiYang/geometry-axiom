# L3：權限與攻擊面（CI 接線片）

原件基底 `43d7e01f98515d894cbd3a539391efcb0cc51e7c`。本版依 #550 第 3 線只採入唯讀報告。

## 觸發、權限、執行來源

workflow 以 pull_request_target 自動處理 main 為目標的 opened/reopened/synchronize/edited/ready_for_review。分析限本 repo head；fork、無合流樹與資料不足均明示未驗。兩個 job 都 checkout 固定 github.sha 的可信 base 程式，persist-credentials:false。PR 只有 Git objects，沒有宿主 checkout。

| job | GITHUB_TOKEN 權限 | 執行內容 | 寫入範圍 |
|---|---|---|---|
| analyze | contents:read、pull-requests:read | 可信 Python 工具；候選衍生檔重現隔離在容器 | runner 暫存資料、本 run artifact |
| summary | contents:read、actions:read、pull-requests:read | 同一可信 base 的摘要程式 | 本 run 的 Actions 摘要 |

workflow 層級 permissions 為空，兩個 job 都只讀 GitHub。HTTP 客戶端只接受無 body 的 GET，所有重新導向均拒絕。原設計的自動留言與寫入 PR 權限待使用者核可。

## 報告身分與輸出

- prepare 核對 repo、PR、main/base/head 以及合流 commit 的兩個 parent 和 tree。摘要另讀一次當時的 PR 與標題／內文摘要。版本已變會標示過期。
- summary 在另一個 runner，只下載當前 run/attempt 的 artifact，以可信渲染器重建 GitHub Actions 摘要。外部文字經轉義與長度限制，完整原件保存在 artifact。
- Git 子程序移除 token 並停用 hooks。PR 文字、路徑及 JSON 都當成資料。分頁不完整、PR commits 達 API 上限、checker 出錯或 report 缺類別，都需標示未驗。

## 重現容器

先以不提供 image 的 probe 讀取工具身分與變更清單；只有確實有衍生檔變更、工具未改，且 reason 為 immutable_docker_image_unavailable 才建置映像。一般產品 PR、工具已改而須人審的 PR 不呼叫 Docker。原有未驗／不適用結果原樣保留。

Dockerfile 取自可信 base；build context 是空目錄，沒有 PR、token 或 metadata。它以 digest 釘住 Node 24 與 Python 3.12 的來源，但本次未保存官方 registry 的原始回應，兩組 digest 的存在性與實際 image build 均列未驗。建置成功後仍須以 inspect 的不可變 sha256 image ID 交給 probe，不能用靜態格式正確冒充映像已取得。

partial clone 的缺失 blobs 在宿主只作資料補齊：probe 對固定公開 repo 匿名、一次、有界 fetch，先用全新 bare repo 排除 URL rewrite／hooks／credential helper，再核 OID、type、大小及原始 bytes 雜湊。PR 不能指定 remote；來源 origin 不符就拒絕。只有物件檔匯入快取，沒有憑證或遠端設定進容器；可用 --offline 停用取檔。真 GitHub 取 blob 的網路路徑尚未實跑。

執行期無網路、唯讀 mount、無憑證、資源上限與候選樹讀取由 merge_readiness_probe.py 約束；不得掛 docker socket 或宿主輸出目錄。缺 Docker、工具、線上認證或量測原件，四組 probe 報未驗；不修改正式收據、計數、成本或閱讀器。Debian 套件會隨簽章 repository 更新；每 run 保存實際 image ID，這不宣稱工具映像能跨日逐 byte 重建。

本環境沒有 Docker：映像建置、真正容器重現與遠端 Actions 全部未驗。

## 本片資源預算

analyze job 保持 25 分鐘。六步的上限依序為 checkout 2、基建自測 3、收集 4、probe 10、checker 3、artifact 2 分鐘，合計 24 分鐘，另留 1 分鐘給 runner 收尾。artifact 步驟以 always() 保留失敗前資料。summary 是另一個 5 分鐘 job，三步合計 4 分鐘。

收集的全部 API 分頁與 Git fetch 由同一個可信 worker 完成，共用 180 秒硬牆鐘；PR 數量不會把期限逐次重設。逾時以獨立 process group 終止 worker 與 Git 子程序，最多另等 5 秒回收。stdout/stderr 直接寫檔，完成前的原始 bytes 不因停止而消失；metadata 若只有半份，回到事件版本且七項全部標未驗。

其餘本片外層預算為：無 image plan 45、映像 build 180、inspect 15、真 probe 300、checker 120 秒。連同收集共 840 秒，另有上述 5 秒回收；probe 補取必要 Git blob 也包含在 45／300 秒額度中。超時或失敗保留命令、實際結束碼或 timeout 狀態，結果改為未驗。此處只收緊新基建自身資源，不更動任何既有產品守門或 probe 內部測試時限。

## 守門與殘餘界線

### 最壞影響與權限本身的範圍

摘要 job 可讀取此 repository 的 Git 物件、PR 與 workflow artifact，實際輸出限定於本 run 的摘要。

分析 job 最壞可消耗分配的 runner 資源、使本次報告不可用或產生需人查證的診斷。容器沒有 token、網路與宿主可寫掛載；隔離仍仰賴 Docker／runner 的正常安全邊界，不能宣稱能抵抗所有容器或核心缺陷。資源、資料或工具不足時列未驗，不用提高產品時限或略過原守門換取綠燈。

官方行為參照：[pull_request_target 的安全用法](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target)、[workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)。本頁列的是實作的信任邊界，真正 Actions／Docker 執行另列未驗。

本報告不是 required check、不授予合併許可；既有 CI、斷言、時限、證據新鮮度、使用者全文核可與終審均不變。

摘要核對與閱讀之間仍可能有新的推送。摘要列出完整 SHA 和 run/attempt，終審須重核當下的 main 與 head。已消失的舊 head 可能無法由 PR commits 取回，該時段列未驗。

新 workflow 必須先進 main 才會由 pull_request_target 執行；待審 PR 不能執行自己的版本取得權限。

## 已執行與未驗

入口：python3 -I .github/scripts/test_merge_readiness_ci.py。

41 個 Python 契約測試已實跑，包含真合成 Git 合流樹及合成 REST。前一版 35 個測試的斷言與整個測試函式 AST 都逐項不變，這次僅新增 6 案。最早 31 案的斷言也不變；先前僅三個 Docker 故障替身注入需要映像的 plan，以維持原本測的故障階段。

T-only 以 L3CI_PRODUCT_ENTRYPOINT_PRESENT 具名紅；五項撤回各 0/1/0。預算新測試另在修改前真產品上以具名 AssertionError 紅、修改後綠。交付驗證器只接受目標單測、唯一 failure、AssertionError 訊息內的 marker；ERROR、import/setup 故障與 timeout 一律拒絕，另有 8 案合成輸出正反控。原始命令、結束碼、stdout/stderr 在 evidence/。測試不改既有 suite 或登錄，直接由新基建 job 呼叫。遠端 API 發布、Docker、Actions、產品原生 suite、Chromium：未驗。
