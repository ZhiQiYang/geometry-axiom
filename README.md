# H3 來源預覽的 Python 標準庫宣告

原 H3 產品、#563 隔離基底和 #563 原 head 的 `geometry-core/modeling/base.py` 都是 Git blob `9157c1e9fd89163d69169d2aa110ddd6995e333c`，在第 3 行匯入 `ContextVar`。兩回原始官方工作在 `588cfae39d0bcae0c10af85ba88e85fb5b8f220f` 因同一個 `DEPENDENCY_UNRESOLVED` 而失敗。陰性收據都記載 `complete=false`，突變分片沒有啟動。[H3 作者索引](https://github.com/ZhiQiYang/geometry-axiom/issues/205#issuecomment-7333584388) · [官方 Mutation 原紅](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47284283817) · [官方 Architecture 原紅](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47284291560)

單行候選 `70ca10ee401c708577ee6a22968033d343ae3494` 在 `geometry-core/domain-decoupling/product-architecture.json` 的 `config.policy.pythonStdlib` 加上 `contextvars`。固定資料及十六進位雜湊在 [來源比對](data/candidate.json)。相同 manifest、原 scanner、乾淨 checkout 的正式三命令全綠。原生與瀏覽器工作另有自己的驗收。[單行補丁](https://github.com/ZhiQiYang/geometry-axiom/commit/70ca10ee401c708577ee6a22968033d343ae3494) · [官方 Architecture 修後](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47287186394)

| 驗證 | 實際結果 |
|---|---|
| `architecture-cli` | 結束碼 0，0 個診斷 |
| `architecture-unit` | 結束碼 0，205 項 |
| `architecture-product` | 結束碼 0，18 項 |
| `H3_CONTEXTVARS_DECLARATION_ACCEPTED` | 0 |
| `H3_CONTEXTVARS_DECLARATION_WITHDRAWAL` | 1，DEPENDENCY_UNRESOLVED |
| `H3_CONTEXTVARS_DECLARATION_RESTORED` | 0 |
| `H3_CONTEXTVARS_LOCAL_TEMPLATE_SHADOW_STILL_REJECTED` | LAYER_DIRECTION，K -> W |
| `H3_UNKNOWN_PYTHON_MODULE_STILL_REJECTED` | DEPENDENCY_UNRESOLVED |
| `H3_FAKE_STDLIB_DECLARATION_STILL_REJECTED` | EXTERNAL_POLICY |

三相控制直接對完整產品樹執行原 CLI。撤回時將 manifest 寫回父提交原 bytes；復原後 `git diff --quiet HEAD` 通過。同名木工模組、未登記匯入與假冒標準庫三項使用原架構測試的獨立臨時樹。可在固定候選的乾淨 Linux checkout 執行 `python3 -B /path/to/probe563.py /tmp/h3-contextvars-proof 588cfae39d0bcae0c10af85ba88e85fb5b8f220f 70ca10ee401c708577ee6a22968033d343ae3494`。[原證據輸出](data/controls-report.json) · [雲端驗收](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47287194156) · [測具](https://github.com/ZhiQiYang/geometry-axiom/blob/8b572715e621fdfa6823c423f44905fbca3075b2/probe563.py)

完整的 GitHub ZIP 都原樣保留於 `archives/`；下表的 SHA-256 已逐一比對 GitHub 原件與 ZIP 內容。Architecture 修後另產生了可採入的 repository bundle。突變全表需在修後 head 另以官方 workflow 及 supervisor 驗證。

| Run | Artifact | ZIP SHA-256 |
|---|---|---|
| [47284283817](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47284283817) | [15816064751](archives/15816064751.zip) | `28309284cc9d76fff976af4fb32975a983521dd2c5a98af060e6d58515a54252` |
| [47284291560](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47284291560) | [15816034994](archives/15816034994.zip) | `5031fcfa46c25bcdb6d770088d4c3e0e978cf8cdceb1fd911d7afc63c2427c52` |
| [47287186394](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47287186394) | [15817943665](archives/15817943665.zip) | `e2a81802a49775e711c74b08a545f31097dc5e09c98a42b620177a4dbc1313ad` |
| [47287186394](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47287186394) | [15817753883](archives/15817753883.zip) | `58dccf9cba70a3cc8435fae9b57c517c72adadc4afb537c805e1f75f3af4df61` |
| [47287194156](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47287194156) | [15817334602](archives/15817334602.zip) | `1043e35d02dca6880abccb2f4e9ee01332a5a04d1501dc2e604cb98688a3a9a2` |
