# 第 4 線三份突變收據的逐欄比對

受測提交 `9ccb02d94452f3e847078125e4a27e3c266dd27b` 同時帶入 #560 與 #552 的候選。正式 `plan`、`check` 各自以退出碼 1 停在同一個首錯 `EVIDENCE_RECORDS_REFUSED: ambiguous distinct fresh candidates: M01`。#545 的採入提交供另行比對。以下其餘 ID 的 fresh 狀態未由這次守門判定。[正式工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47063998209/job/144106200033) · [原日誌節錄](gate-excerpt.log)

## M01

| 欄位 | #560 | #552 | #545 |
|---|---|---|---|
| 採入結果 | 新增候選 | 新增候選 | 保留既有，這份 ZIP 沒有新增 M01 候選 |
| 原生突變執行 head | `5c555519` | `2cbbb3d2` | `ab7bd28c` |
| 完整原始帳本的輸入鍵開頭 | `7ba979be` | `7ba979be` | `6f6c4e41` |
| 原始紀錄內的 record_sha256 開頭 | `2858cd9f` | `e80d1578` | `1917fbb5` |
| 採入 ZIP 新增的 CAS 物件雜湊開頭 | `5625a7e5` | `1a9e492f` | 無 |
| 判決與命中夾具 | killed，`_ax_i5_collinear_vertex_rect_corner.scene` | 同左 | 同左 |

三份 M01 編譯命令、編譯指紋、編譯退出碼 0 均相同。從三份原 core-1 快取實際取出基線及突變執行檔重算 SHA-256，兩種檔案各自在三份快取中逐位元組一致。原基線均為 170/170，突變後是 169 通過、1 失敗、0 基礎設施錯誤。三份原分片日誌逐位元組相同，M01 診斷均為「R6/I5/I6 timber 1: 有合法跨距但都不接觸引用的邊」。原始基線與突變 stdout／stderr 的收據雜湊分別相等。採入 ZIP 中沒有獨立的編譯器 stdout／stderr 串流。本次讀取原件，沒有再編譯或執行測試。[M01 完整欄位、收據及候選連結](M01.json) · [#560 原日誌](M01-560-core-1-execution.log) · [#552 原日誌](M01-552-core-1-execution.log) · [#545 原日誌](M01-545-core-1-execution.log)

#560 與 #552 的 M01 原紀錄僅 `execution.head` 及連動的 `record_sha256` 不同。#545 的完整 incoming 帳本也含一筆 M01，但來源閉包不同，且採入工具將該 ID 列於 retained。[三份官方來源及其 Git 永久連結](sources.json)

## 其他 ID

| 兩份採入 ZIP | 都新增這個 ID | 輸入鍵相同、候選相異 | 輸入鍵不同 | 原始 verdict 不同 |
|---|---:|---:|---:|---:|
| #560 × #552 | 149 | 71 | 78 | 0 |
| #560 × #545 | 78 | 0 | 78 | 0 |
| #552 × #545 | 78 | 0 | 78 | 0 |

#560 與 #552 的 71 組同鍵原紀錄中，66 組同為 killed，M20 同為 crashed，M09、M23、M36、M56 同為 equivalent。逐欄讀取這 71 組原紀錄，差異都限於 `execution.head` 和 `record_sha256`。其餘欄位包括原件內的編譯、測試、命中夾具與判決均相等。正式守門要求完整 record 相等。這份比對保存兩個不同執行身分，並未產生候選選擇。[逐 ID 原件與差異欄位](comparison.json) · [現行守門](https://github.com/ZhiQiYang/geometry-axiom/blob/9ccb02d94452f3e847078125e4a27e3c266dd27b/.github/scripts/evidence_records.py#L603-L613)

三組比對中，輸入鍵不同的 `R09A_N10_REPLACEMENT_EPOCH` 各有一組逐字不同的 `killed_by`。三份紀錄同為 killed，方法相同，`loadfile` 子案例帶入的 `/tmp/r09a-native-…/saved.scene` 目錄各異。JSON 保留三筆原文字串。不同輸入鍵的編譯及測試欄位差異也逐 ID 留存。[完整比對](comparison.json)

## 原件核對範圍

| PR | 採入 ZIP 的 GitHub SHA-256，已實算 | 更新／保留 | 已對照採入提交的 Git blob |
|---|---|---:|---:|
| #560 | `4522880d02b7f094407ab0b5924594bc62f900509435addf3ec8cd2070a9520f` | 149／3 | 300 |
| #552 | `2a6a7687735220901dd756ed1daee05b64e3362dd7f99c586c2012f6e0cc8cab` | 149／3 | 300 |
| #545 | `bce5cee9e4ec14b310e1a03cc0f2a5a022ec832077a67efa3f3e034057eb9c5d` | 78／74 | 158 |

每組另驗官方完整帳本 ZIP 與 core-1 分片 ZIP 的 GitHub digest。先核對候選路徑雜湊、CAS 物件雜湊、原 summary、解壓後原 ledger、完整 152 筆原紀錄的雜湊與分片執行身分，再核對每個新增候選的完整內容等於原 ledger 的同 ID 紀錄。另從固定版本原工具重算每筆候選 input key。三份 core-1 的 manifest、分片帳本、快取、執行日誌另逐一核對。實際解開二進位快取比對的範圍是三組 M01 的基線及突變執行檔。原守門工作日誌採 GitHub API 回傳的 22,653 bytes，SHA-256 為 `4e433e3c6597ea82b865d5fd316611e43633a77d1543812608e164f6c15047af`。[九份 GitHub artifact、digest 與原帳本](sources.json) · [原守門首錯](gate.json)
