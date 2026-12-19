# J3：補抓與歷史封存的接續範圍

基底是 #533 head `bbaf1df5abb66883f0e6b9417423b2a451290974`，
來源 #460 head 是 `c6c79de877a80b8ce4f33a1134065ee12f52fd06`。
本片只改登錄工具及其測試，不是產品能力交付。

## 兩份修法如何合併

| 來源 | 採入範圍 | 未沿用之處與理由 |
|---|---|---|
| #460 T9／T33 | 所有 Git 讀取停用 lazy fetch；指定 commit／blob 才補抓；每次 fetch 最多 3 次、每次至多 10 秒，同一行程第一次補抓起共用 30 秒截止點，含 1 秒清理預留；保留原 T33 真實 file:// 雙段診斷 | 不搬歷史 `.github/evidence/`。原來逐 blob 手工重建 archive 的作法，沒有保留 export-ignore／export-subst，不能覆蓋 #508 已進 main 的修正。 |
| #508 留言 7314887216、commit c8c5036e | 保留 `--attr-source=<歷史 SHA> archive --worktree-attributes` 及既有 tar 路徑／member 檢查 | 在 archive 前補齊 wanted 檔案與同一 SHA 的祖先 `.gitattributes`，避免 archive 讀取時隱性連線。沒有改用 HEAD 或工作樹屬性。 |
| #460 必修 P460-1 | 每階段先驗 returncode，batch-check 回覆還須逐 OID 完整、順序及型別吻合；失敗保留階段／exit／stderr，以 `GitObjectsUnavailable` 向外傳並快取 | 只有成功查樹確認該 path 不存在，才回原 `R386_NATIVE_BASE_ORIGINAL_REQUIRED` ValueError。存在卻讀不到的 path、截短或錯 OID 回覆，均不可冒充缺檔。 |

同型入口一併處理 `_git_bytes()`、歷史來源列舉、歷史 execution 封存及
`verify_ci_sources()` 的可信基底讀取。快取以 checkout 的 resolved path 和
revision 為鍵，即使 Git 身分查詢本身失敗也能記住故障。

## 成功結果與限額

成功 `git show` 的 stdout 原 bytes 直接回傳，沒有正規化換行、重新序列化或
更改可觀測內容。歷史封存仍以原 Git archive 處理同一 SHA、同一 wanted pathspec；
tar 安全檢查與後續 `_legacy_export()`／宣告推導保持原流程。

原 registry 契約的 22 項與 60 秒未改。新 suite 是獨立
`py:test_j3_native_registry_git`，由官方 initializer 產生 pending 宣告，
不手填 count／成本。既有 T33 診斷獨立執行，不插入原 22 項。

整群終止只在 POSIX 以新 session 加 `killpg` 保證；非 POSIX 保留原
「只終止直接 Git 子行程、收尾等待仍有截止點」範圍，子孫清理未驗。
本片沒有新增 Windows 清除行程樹的承諾。

## T、具名撤回與驗收界線

```sh
python3 -B tests/test_j3_native_registry_git.py
python3 -B tests/diagnostics/native_registry_fetch_deadline.py
python3 -B tests/diagnostics/j3_native_registry_git_withdrawals.py \
  --out /tmp/j3-registry-withdrawals --include-deadline
```

新 T 包含成功 bytes、真缺路徑、tree／batch 前後失敗、非零退出但貌似完整
stdout、截短／重複／錯 OID 回覆、OSError／timeout、重複查詢快取，及真實
冷 partial clone 的 attributes／不抓無關 blob 對照。
撤回執行器逐一移除 tree returncode、batch 前／後 returncode、完整回覆、OID
身分、故障快取、已存在路徑讀取、歷史 attributes 與共用截止點。
每條須為正常 0、指定 AssertionError 1、原 bytes 復原後 0；error、skip、
逾時或別的 marker 不算指定紅。每階段原 stdout／stderr／exit、精準撤回
git diff 與來源 SHA-256 均保留在指定的新輸出目錄。

新宣告仍須正式 `Native suite measurement` 與原 `--import-suite` 採入。
修改 `tests/native_registry.py` 後的 mutation／architecture freshness，
由原工具判定並循正式工作流重產；本片不手寫收據、成本、execution.head 或
來源雜湊。L4 與本片的本機隔離測試，不是整合列車完整 registry／native／browser
或 GitHub Actions 驗收。
