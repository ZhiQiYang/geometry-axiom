# 正典閱讀器同步與驗證

唯一閱讀器仍是 `geometry-guide/公理層-閱讀器.html`。請勿把診斷頁、設計專案或另存版本當成正典。

## 執行

需要 Python 3 與 Node.js；不需安裝 Python / npm 套件，不連網。

```sh
python geometry-guide/sync_axiom_reader.py
python geometry-guide/sync_axiom_reader.py --check
python tests/test_axiom_reader.py
```

同步器讀取 `公理層.md`、`geometry-guide/公理層-白話.md`，以及版控中的正典 HTML。
既有 HTML 提供版面、互動腳本、歷史例圖與批註資料；同步器從目前 Markdown 重新建立全部條文、白話、子款、段落與導覽。
這是可重現的原位同步流程，不是另一套閱讀器。連續執行的輸出逐位元組相同；不產生第二份 HTML 或 `dist/`。

如需帶入另一份同源批註備份：

```sh
python geometry-guide/sync_axiom_reader.py --review-json /path/to/exported-review.json
```

同 `documentId` 與 `baseDocumentHash` 的資料才可合併；同一批註／提案／修訂 ID 內容衝突時拒絕，不覆蓋其中一方。
未送出草稿也只在無衝突時保留。內容驗證失敗時，不覆寫正典。

## 完整性與追溯

1. `documentHash` 與 blocks 的 `[id, source, separator]` 一致。
2. `clause-data` 與 `axiom-review-data.clauses` 全等。
3. 每條 body / plain 的有序 blocks 串接等於整節全文。
4. 每個 source / originalSource 雜湊正確。
5. 可編輯段落的靜態 DOM textContent 等於閱讀器自己的 `inline(source)` 結果。

此外，body 必須逐字等於獨立讀取的 `公理層.md` 原文，plain 必須等於白話來源，subs 必須重新解析；驗證不從 blocks 自行反推預期值。
測試另有獨立逐行解析器，及「內部雜湊全自洽但違反 SSOT」的故障注入，避免再次出現全文與子款一起重複卻自驗通過。

原文分段互不重複；`separator` 保留來源的換行，可能為單換行、雙換行或空字串，最後一段必為空。
未改文字的段落優先保留原 ID；改版不修改批註的原始快照、不自動 resolve，也不聲稱使用者已確認新的措辭。
若新條文刪除了仍被批註引用的段落而無法保留身份，生成器會拒絕，讓衝突可被明確處理。

歷史例圖與實錄保留原樣，清楚標示未按本次來源重跑，不能充當新功能驗收證據。
CLI 的五道結構驗證不等同真實瀏覽器、iOS 鍵盤或下載行為驗證；實際 UI 驗證結果應另列於交付記錄。

## 範圍

- `sync_axiom_reader.py` 是正典同步入口；舊診斷頁產生器 `make_axiom_reader.py` 已退役(GEO-165)。追溯診斷使用 `axiom_matrix.py`。
- 既有正典 HTML 是版本化 UI 模板的一部分；若缺失，從 Git 還原它再同步，不自行製作替代閱讀器。
- 同步不改 `公理層.md`、不重跑幾何例圖、不替使用者採納批註。
- GEO-131/133 見證圖(`geometry-guide/witness/<條號>.svg`,規範見 `witness/規範.md`)由同步器**讀檔嵌入**(引擎樣式與見證圖樣式都換成閱讀器深色,角色色不動),不執行引擎;
  圖的幾何位元組是否仍與夾具/引擎一致,由 `python geometry-guide/witness.py --check` 守。
  見證圖或 manifest 變了就要重跑同步,否則 `tests/test_axiom_reader.py` 的冪等測試會失敗——那是預期的警報。
- 原有 `snapshotAt` / `updatedAt` 是批註歷史時間，保留原值；來源同步以確定性的 `ssot-*` snapshot ID、父 snapshot 與檔案雜湊辨識，不偽造批准事件或當前日期。

## 重建與驗證（2026-12-04 自 `AGENTS.md` 原文搬入）

```sh
python3 geometry-guide/sync_axiom_reader.py          # 就地重建正典
python3 geometry-guide/sync_axiom_reader.py --check  # 只驗現有產物
python3 tests/test_axiom_reader.py                   # 冪等 + 補丁 + 資料一致性
```

**這三條各驗各的,`--check` 綠燈不代表整條管線健康**:
`--check` 只對既有的 HTML 跑 `validate()`,**不呼叫 `rebuild()`**,
所以它的輸出永遠是 `"patches": 0`——`PatchLog`(專門攔「補丁被靜默跳過」)
在這條路徑上是空的。位元組冪等也不是 `--check` 驗的,是
`test_axiom_reader.py::test_rebuild_is_byte_idempotent_and_keeps_reviews`。
動過補丁或追溯資料之後,**三條都要跑**。

既有正典 HTML 是版本化模板的一部分；缺失時從 Git 還原，不另造閱讀器。
可用 `--review-json` 合併同源批註備份；相同 ID 內容衝突必須拒絕，不自動覆寫。
修改版面／互動時仍須遵循 GEO-120 與第 11 流工單及五道 assert(設計規格已作廢)。CLI 結構檢查不能冒充手機或真實瀏覽器操作驗證。

## 改 `sync_axiom_reader.py` 的補丁時（2026-12-04 自 `AGENTS.md` 原文搬入）

同步器對一份**會演化的產物**做將近百次文字替換。這個管線最常見的失效不是「補丁做錯」,
而是**「補丁被靜默跳過」**——「有沒有套用過」是用改前/改後的樣子判定的,被改的內容一變,判定就失效。
2026-09-20/21 一天內踩了四次。

所以:**每個補丁都必須登記一個「套用後一定看得到」的標記**。
`force()` 與 `inject_css()` 會自動登記;移除式改寫(先刪再插)要自己呼叫
`PATCHES.expect_present(...)`。`rebuild()` 結束時一次驗完,失效時會指名是哪一個補丁。
新增補丁後跑一次同步,看報告裡的 `"patches"` 數字有沒有跟著加。

還有一條:**凡是內容會隨資料變的標記(算出來的數字、清單),一律「先移除再插入」**,
不得用 `force()` 的改前/改後判定——那個判定只看「形狀在不在」,看不出「內容過期了」。
2026-09-21 篩選 chip 就是這樣凍結在第一次建置的數字(GEO-152)。登記簿也擋不住這種,
要靠針對資料一致性的測試。

另外:**補丁腳本一律用檔案寫入工具產生,不要用 shell heredoc**——
heredoc 會把 `

` 這類跳脫序列吃掉,而 `current_geometry.c` 是統一 CRLF(見下方地雷)。

## 禁止與例外（2026-12-10 自舊 `AGENTS.md` 原文搬入）

2026-12-04 精簡 `AGENTS.md` 時，下面兩段沒有跟著搬過來；這裡照搬原文，不改規則。

### 禁止

- 不准新增第二個閱讀器產物。包含但不限於:離線版、手機版、桌機手機共用版、
  精簡版、任何 `npm run build` 出來的 `dist/`。
- 不准把正典 HTML「另存一份再改」成第二個長期存在的閱讀器。
  改內容時可以先產出新檔再覆蓋正典路徑,但**最終只能有一份**,舊版不保留。
- 不准把任何 build 產物當閱讀器使用、交付或提交。

### 例外

只有使用者當場明示同意才能破例,且必須在 `BACKLOG.md` 開工單記錄原因。
agent 不得自行判定「這次情況特殊」。
