# 公開索引補丁的人工進件

以 GitHub issue 的索引留言編號為輸入。操作環境為 Linux、Python 3 與 Git。先在可信工作目錄取齊基底 Git 物件，指定一個全新的輸出目錄。索引格式與欄位見 [JSON Schema](../.github/scripts/patch_intake.schema.json) 和[合成範例](patch-intake-example.json)。

```sh
python3 -B .github/scripts/patch_intake.py "$INDEX_COMMENT_ID" --repo . --out "$DELIVERY_DIR"
```

指令從本專案的公開 GitHub API 讀取索引、基底分支與各段原件，在暫存的 Git 索引逐步套用 T、P 與後續補丁。每一步核對留言作者、原件與檔案的 SHA-256、變更路徑與檔案模式、受保護路徑、套件登記與測試宣告。若指定基底是 commit，另查見證分支是否包含它。公開 API 的匿名請求額度適用於這個入口。

成功後，新目錄內有依序編號的 `01.patch` 等原件、`manifest.json` 與最後寫出的 `receipt.json`。收據包含實際基底 SHA、每一步的 tree、檔名、位元組數與 SHA-256。`test_status` 的值為 `unrun`。中斷後若找不到收據，保留該目錄供查核，重試時指定另一個新目錄。

## 維護者的操作順序

1. 讀索引及每份補丁，檢查內容是否符合工單授權。以收據中的基底 SHA 另開工作分支，確認工作樹乾淨。若上游基底已移動，另在新基底比對並記錄差異。
2. 按收據順序，先執行 `git apply --index --check <補丁路徑>`，再執行 `git apply --index <補丁路徑>`。每步用 `git write-tree` 核對收據裡該步的 tree，再個別提交。
3. 在雲端測試環境依 `manifest.json` 的 `steps`、`withdrawals` 與 `declarations` 跑具名紅、綠與每次單獨撤回、還原。記下對應 SHA、stdout、stderr、exit、測數與具名失敗。把未跑與受阻項逐項寫入 PR。
4. 由維護者依專案流程推送、開 PR 並附上原索引、收據與實測。原始契約與各分片位於 [#536 總索引](https://github.com/ZhiQiYang/geometry-axiom/issues/536#issuecomment-7325537052)。

這個入口只送出公開 GET，所有輸出都在本機。候選測試由維護者另行檢視與安排執行。
