# R06 成功原件：PR head 59f9094

[Run 48037021827](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021827)（attempt 1，`pull_request`）為 `completed/success`。以下兩個 job 均成功：

- [card-archive-mutations / 147376279722](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021827/job/147376279722)
- [browser-mutations / 147376280155](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021827/job/147376280155)

本目錄是在 executor 暫存遺失後，重新從 GitHub 取得同一成功 run 的正式原件；重新擷取不代表重跑 CI 或本機測試。

## 真正 checkout

兩份完整 job log 都記錄真正 checkout 為 PR head：

`59f9094691e972309b50dc7abe7e56192ae06908`

Artifact 名稱中的 `7d047e348b43002b9fd4434639de0d6912dbc542` 是 workflow 使用 `github.sha` 命名時的 test merge SHA，**不是這兩個 job 的真正 checkout**。原 log、API JSON 與 artifact 名稱均原樣保存。

## 原判定

Native 前置的 baseline／restored 均為 `pass/green`；`r06_br13_confirm_cancelled_candidate` 為 `killed/exact-assertion`。

Browser baseline／restored 均為 `pass/green`；實際有以下 **5 個** `killed/exact-assertion`。Step 標題沿用 three，計數依原 log：

| Mutation | 原判定 |
|---|---|
| `r06_browser_omit_checkbox_loses_tuple` | killed/exact-assertion |
| `r06_browser_repeat_archive_downgrade` | killed/exact-assertion |
| `r06_browser_hide_created_owned_rows` | killed/exact-assertion |
| `r06_main_browser_drop_workspace_cutting` | killed/exact-assertion |
| `r06_browser_legacy_member_identity_rejected` | killed/exact-assertion |

Card archive 的 A01-format、A02-manifest、A03-source-markers、A04-reader、A05-version、A06-nested 共 **6 個 killed**。已讀原 ZIP 的 `report.json`：baseline exit 0、0 failures／skips；每個 red exit 1 且有具名斷言失敗；每個 restored exit 0、0 failures／skips；`exit-code.txt` 為 0。

## 原件與保存範圍

`run.json`、`jobs.json`、`artifacts.json` 是 connector 回傳的官方完整 JSON 字串直接編碼保存的 UTF-8 bytes；兩份 `*.job.log` 是完整 decoded job logs，未裁切或改寫。

| Artifact | 官方 ID | 官方 ZIP 大小 | 本目錄保存範圍 |
|---|---:|---:|---|
| [card archive](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021827/artifacts/16156898853) | 16156898853 | 14035 bytes | 完整原 ZIP：`card-archive.zip`；實際 bytes／SHA-256 已對官方 metadata 核實。 |
| [browser mutations](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037021827/artifacts/16158283062) | 16158283062 | 14579813 bytes | 完整 decoded job log 與官方 artifact metadata；未下載、未採入此 ZIP。 |

Card ZIP 實際 SHA-256 與官方 digest 相符：

`83f4369ca9b3c3f5117907c3be751b85a76f27f716fa1ae5472c12fcff4acf9f`

Browser ZIP 的**官方 metadata digest**（本次未下載 bytes，未自行驗 ZIP）：

`db188c25a2d595a24e0b30b633310cf7195cd6bda5012562d4cee63264802641`

本目錄**未封存完整 browser artifact archive**，不能將 decoded log 與 metadata 說成已保存 ZIP 內全部原件。`files.json` 只是本目錄檔案的 bytes／SHA-256 索引，供複製核對。

