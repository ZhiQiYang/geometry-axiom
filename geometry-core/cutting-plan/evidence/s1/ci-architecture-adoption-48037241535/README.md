# 正式架構原件的本機採入核對

正式來源為 [Mutation evidence run 48037241535 的架構 job](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48037241535/job/147377049047)，head `59f9094691e972309b50dc7abe7e56192ae06908`、attempt 1。官方 artifact `16157795377` 的 ZIP 實際 SHA-256 為 `701a5e5f99e08c3ebfbae272b3a4291a50d508b8f1847451badc271004f362e6`。

十個 bundle 檔原樣採入 `.github/evidence/architecture/260ad1c0643e745681d172c9a4fbbb4b89ab5a35d8b674f79ecca796b411e9e4/a76504f654eda98099b1550e9f34367d4730ef89cdc1e465d27dd9adccf474c2/`，逐檔 bytes 及 Git blob SHA 均核對相同。

本目錄保存原 `evidence_architecture.py check` 在同一來源 checkout 的實際命令與 stdout／stderr。第一次稀疏 checkout 缺少 120 個原來源及其 exclusion fragments，原工具確實回 STALE，輸出保留於 `prehydrate.*`。只從 HEAD 的原 Git bytes 補齊 240 個檔案（664591 bytes）後，692 個輸入 LF SHA 全部與正式 bundle 相符；再次執行原 check 得 `exit 0`、`ok: true`、379 owned、313 exclusions。

`command.json` 是本機命令紀錄，不是新造的 CI 收據。這次只驗正式原件與目前完整來源相符，沒有重新執行 scanner／產品測試，也沒有重新核驗突變執行檔。正式三命令成功仍以原 CI bundle 為準；沒有修改來源 pin、驗證器或歷史收據。
