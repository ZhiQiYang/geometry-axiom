# #563 H3 空間生命週期診斷

## 結論

固定最新 head `5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb` 的原始 `node:h3_space_lifecycle` 套件已完整實跑一次：**2 passed、0 failed、0 cancelled、0 skipped，exit 0**，總耗時 24.593 秒。第一例 20286.570 ms，第二例 3964.508 ms。沒有重現歷史 box 的 120 秒逾時；本輪跳過對此項寫 patch。

本次結果是「當前來源實跑綠」。歷史 box 逾時的原因仍未確認，不把它確診為環境／偶發，也不把舊失敗寫成目前 head 的紅燈。這次直接套件診斷不等於整套 native CI 或 Chromium 驗收。

## 固定來源、原命令與期限

- head：[5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb](https://github.com/ZhiQiYang/geometry-axiom/commit/5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb)。
- Registry：[tests/suites.d/node__h3_space_lifecycle.json](https://github.com/ZhiQiYang/geometry-axiom/blob/5ae2b49e582e4e2c59c4f4eb1a72bb2aba04f6bb/tests/suites.d/node__h3_space_lifecycle.json)。
- 原命令：`node --test --test-reporter=spec tests/test_h3_space_lifecycle.js`。
- 原 registry 需要 `bridge`、`model-base`；suite 上限 300 秒。測具兩例各 120000 ms、Python 子程序各 60000 ms、native command 各 20000 ms，均未修改。
- 台北實跑時間：2026-12-08 19:33:31 至 19:33:56。執行前後 `git status --porcelain` 都為空。

## 二進位身分

在已交接的薄樹切到上述 head，以未改動的 `tests/binaries.py` 原 registry 順序建置兩支，獨立輸出到 `/tmp/geometry-ci-0765/binaries/lower563`，沒有使用 #562 的二進位。只在診斷啟動器中改 OUT_DIR，不改 builder、編譯選項、來源、freshness 判斷或 sidecar 生成規則。

- 建置共 44.659 秒；兩支均 `built`，正式 freshness 檢查均 `fresh`。
- bridge 原編譯定義：`cc -std=c11 -O2 geometry-web/web_bridge.c -lm -> bridge`。
- model-base 原編譯定義：`cc -std=c11 -O2 geometry-core/model_base.c -lm -> model-base`。
- bridge source fingerprint：`3fded73a84c0b0b1eb00d2b90a82640dc20ea592096beb09f0f5e4acf0097d6a`。
- model-base source fingerprint：`0744c8ece310c63756b4e8d02c99f9491378a49e7e6e6c824fba3179f09642a8`。
- 兩份原 sidecar、完整來源逐檔 SHA-256、binary SHA-256、build 與 run 時間均保留在 result/build JSON。

## 為何沒有直接引用歷史綠燈

最後 18 則 PR 留言中，歷史 box 逾時最晚仍指向 `d74334e2`；PR 內文的 18.718／20.077 秒雲端綠燈指向更早的 `588cfae3`。後續 `d74334e2→6b192f` 已改動共用 R29 網格、model runtime、workspace 與 fixture，不能把舊綠燈當成新來源驗證。因此本輪對最新來源重建二進位並實跑原兩例。

已核 `6b192f→5ae2b49e` 的完整比較：只變更 documents/cdp driver、兩個作者 pin 與 test_cdp_floor；沒有再變更 H3 產品或這支測具。此次通過結果可對目前 head 直接使用。

## 仍然存在的 a 類

Registry 的 `expected.mode` 仍是 `pending-ci-census`。此次本機診斷沒有採入正式 census、成本、ME 或 AE，也沒有修改任何 receipt。正式原件仍交包35；當前完整 CI 是否綠必須另按最新 head 讀回。

## 原件

- `upper-pr563-h3-lifecycle.log`：原始 Node stdout/stderr。
- `upper-pr563-h3-lifecycle-result.json`：原命令、registry、結果、環境及完整 binary attestation。
- `upper-pr563-h3-lifecycle-build.log`、`upper-pr563-h3-lifecycle-build.json`：原建置輸出及 metadata。
- `upper-pr563-h3-lifecycle-reproduce.py`：診斷啟動器；使用原 registry builder 與測試命令。
