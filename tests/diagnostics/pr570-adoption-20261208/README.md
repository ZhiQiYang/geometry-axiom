# #570 補丁接入與 C1 接線紅綠

本批將 C1 的兩片與長名稱的六片接在 #570 的當時 head
`444704505af86cb7e598f2964eee1287da6c64ac` 之後。
該 head 已帶入另一工作包的文件瀏覽器啟動修正；本批保留它，沒有退回
`238f51d` 或另加合流提交。

## 來源與內容完整性

兩來源分支共用 `972a9675deef2a8eda12f9626878e45646cfd606`。
接入前已核對最新 head 的 workflow、BACKLOG、space-workspace.css、需求帳
四個 Git blob 與來源基底相同；新檔路徑也沒有重疊。
每片都直接沿用來源的既有 Git blob，再回讀各提交的 parent、tree 與完整變更檔案表。
GitHub 連接器不能指定原作者／提交時間，因此新提交 SHA 改變；檔案 bytes 沒有重寫。

| 原來源提交 | 接入提交 |
|---|---|
| `baac7a64e57e002f8d1f1cb86d6820d1daa6cc9e` | `1553e885480031f70fc659adfb247e49aaf712f1` |
| `5271908adb54c126d7cc7e360b385f8e4e595fe4` | `f4fdfe5f2ffcca458e3597f0c4873de7cce54a65` |
| `fc37604181ab4d7a5171b72887508a8f7cc77704` | `ca7666ece265614024c60b56ac52bd883f25ebb6` |
| `191c5170a0525f234b2ee8bef8074fc75dcd6b49` | `7903a4553839aed62a9fdc5cdc24cea9d6a34f87` |
| `1138de00eb893860a7f4ebf3910f2ace52fb0b2e` | `6bf31821cea4768d2c9cc84cfb9458ae06de0e9f` |
| `ced713653373112e7ff0470d1668805766b66b0c` | `01fe13a9f5278b5ca61eeb417c7e6b97ad7648fe` |
| `2c2300217fb8875769b53c3fdcb52f57cb413dd6` | `6858b9c15c590e6da1cc17f19d087bba50b494ea` |
| `7262cd253d527680e33af284d86b5409af42538f` | `b03b446f50fc3e13b5ca7ae6603ba24f621fed11` |

後續 `bbaed5dfb28f1ac052a347bb641757fdccc73faf` 明標 UI-550「原話待補」；
`1efe6f37f1635abf855630037330ff3c5844e5aa` 同步兩處 CSS 與診斷的 L2 狀態。
兩片各只修改需求帳一行，原 322 個 CRLF 保留。沒有代造使用者原話。

## 本輪親自執行的 C1 紅綠

命令：`python3 -B .github/scripts/test_browser_diagnostics.py`。

為避開當時完整執行環境反覆離線，這次使用最小隔離檔案 checkout：
原測試、workflow 與四個鎖檔／文件均由 GitHub 原 bytes 寫入，
每檔先核對 Git blob SHA。測試本身沒有修改。

| 階段 | 原始結果 |
|---|---|
| 原 workflow 加 C1-T | exit 1；5 個 test、6 個具名 failure（含兩個 subTest） |
| 套 C1-P | exit 0；5/5 |
| 僅撤回 workflow | exit 1；同 6 個具名 failure |
| 還原 workflow | exit 0；5/5 |

輸入身份：
- 測試 blob：`7cf79b5f761314b17a33c42ec54bd12d56001fcf`。
- 原 workflow blob：`5cfbbd7b5cfef5b24f0981efe9e54a9167897578`。
- 新 workflow blob：`a97aa1a38ba8c99b3030fac98746b6cd93bf12fd`。

本測試以替身 node 實際執行派發 shell，驗證兩支皆被呼叫、失敗傳遞、
缺檔拒絕、輸出保全與既有權限；它不是完整產品 checkout 或真 Chromium 驗收。
兩支 R13 在 Node 24 的結果必須另讀 #570 自然 CI。

## 原始輸出

[`c1-redgreen.tar.xz`](c1-redgreen.tar.xz)：4,656 bytes，
SHA-256 `621f44dd87b566d56760155eb13dfd71fd35db4d1dd7ad649464c44bbe3748fb`。

封存含 12 份原始 stdout／stderr／退出碼，以及附逐檔 bytes／SHA-256、
來源身份及驗證界線的 manifest。紅燈 traceback 及嵌入的完整舊 workflow
沒有縮寫或手改。這不是正式 census、成本或架構收據。

## 層級與剩餘範圍

本批接入的是 L2 實作候選，PR 維持 draft；沒有合併、沒有修改公理層或關 PR。
UI-550 只包含 `#smSourceSummary strong`、`#smStatus` 兩處的換行修正。
來源分支的 Chromium 紅綠、撤回、短名比較見
[#549 原驗證](https://github.com/ZhiQiYang/geometry-axiom/pull/549#issuecomment-7513381389)，
不冒稱本輪新 head 已重跑那些專項。其餘顯示面原量測紅燈與未量項仍留在 BACKLOG。

C1 只接現存的兩支 R13 診斷；R07 的 C2 接線仍待其產品／決策，不在本批。
正式 CI、獨立審查、合後 App 走查與使用者驗收各按實際結果回報。
