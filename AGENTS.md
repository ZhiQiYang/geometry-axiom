# 給進到這個 repo 的 agent

機械規則已經寫成測試（`tests/agent_text/test_agent_text_contract.py`、`tests/test_axiom_reader.py`、CI 守門），違反時測試會說明原因。這裡只留測試抓不到的判斷。

## 條文是驗收基準

- `公理層.md` 是 SSOT。判斷任何行為對錯前先讀它，不從 C 碼或工法反推。發現矛盾只回報、不動手；要改必須使用者明示授權，並逐條 diff 給使用者看過。
- 條文未定案前不得實作：推不出的行為是 bug。`geometry-guide/PRODUCT-VISION.md` 是待審草案，不是授權。

## 使用者需求（🔒 2026-10-27）

- 使用者一提新需求，當下記進 `需求帳.md`：原話、日期、出處；同一需求再提，「重複」加一，並移到該組最前。需求帳不構成實作授權。
- 回報進度一律寫層級 L0–L5（定義在需求帳）。「完成／做好了」只用在 L4 以上，並附 App 操作路徑。
- 狀態要當下查證才說；沒查就寫「未查證」，不寫「以為」「應該」「已安排」。
- 不默默暫停需求：因其他工作要暫停，先告訴使用者並取得同意。層級變動時同步更新需求帳並附證據。

## 不問使用者技術問題（🔒 2026-11-02）

- 技術取捨自己判斷、繼續做。需要使用者電腦上的檔案或狀態，在 PR 留言請本機 Claude 查。
- 只問五類：新條文全文核可、改動已拍板的 🔒 決定、安全授權、花錢、永久刪除。

## 公理層閱讀器

- 正典只有 `geometry-guide/公理層-閱讀器.html`，由 `geometry-guide/sync_axiom_reader.py` 從 `公理層.md` 與 `geometry-guide/公理層-白話.md` 原位重建；不手改 HTML 或見證圖。它本身就是可離線、手機自適應的單一檔案：被要求做離線版或手機版時不另做，說明直接用正典即可。
- 動過同步器的補丁或追溯資料後，重建、`--check`、`tests/test_axiom_reader.py` 三條都要跑（`--check` 不跑重建）。細節在 `geometry-guide/READER-BUILD.md`。

## UI 減重（🔒 2026-09-29）

- 新增可見入口、按鈕或常駐說明的工單，要在 BACKLOG 條目寫明拿掉或合併了什麼；寫不出就先入 `決策佇列.md`。
- 每個工作畫面的常駐操作說明不超過 3 塊（首次教學卡、錯誤警告、狀態列不計）。

## 測試抓不到的地雷

- `surface N` 同時占用 boundary 與 placement 兩個 id 空間，撞號會靜默覆寫並回 `ok:true`。id 一律跟橋接器要（`newid <n>` 的 `surfaces`），不在 JS 裡自己算。
- 拿 `公理層.md` 的 bytes 算雜湊或比對前，先把 CRLF 正規化成 LF（Windows 簽出是 CRLF）。
- root `.gitignore` 是允許清單制；新檔 git 看不到先看它。
- 使用者提到「回報」或 `F-2026…`：先跑 `python geometry-web/feedback_cli.py list`，不要請他重述；回報資料夾不可刪。

## 按需要再讀的操作手冊

- Windows 上跑測試：`tests/WINDOWS.md`
- CI、證據與合流：`tests/CI-AND-MERGE.md`
- 開啟／重啟 App 與回報收件匣：`geometry-web/docs/APP-RUNBOOK.md`
