# P4921 官方成本量測原件

本包保存 PR #570 技術 CI 修復後，P4921 正式 section measurement 的官方原件。這是成本量測，`acceptance:false`，不代替整片 canvas 或完整 App 驗收。

| 項目 | 官方值 |
|---|---|
| 來源 head | `d653c2fbe89fa079c403981ad89d802eccebee1c` |
| 分支 | `codex/pr570-ci-fixes-20261208-db53` |
| Run／attempt | [48095618957](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48095618957)／1，completed／success |
| Measure job | [147580796995](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48095618957/job/147580796995)，completed／success |
| Artifact | `16183268912`，`canvas-section-P4921`，3,809 bytes |
| 斷言 | 40 過／0 紅／0 略過，0 非預期瀏覽器例外 |
| 原量測成本 | `10671.935274` ms；整支 harness 的 `elapsedSeconds` 為 23 |
| Module closure SHA-256 | `4a5762f1e96c96d94fbbe1ad8279a882a215d2635088656ad6f7b47a4669656f` |

官方 artifact ZIP 的原 digest：

```text
sha256:71df865f9b8d9067850f112901e5c05aba8620c99fbb52c436846542dad4eb95
```

下載 bytes 已與官方 artifact collection 的 digest 相符；五份 ZIP 內原件的 hash 均依原 manifest 核對，原 `canvas_registry.js::verifyMeasurement` 通過，回傳 40 assertions 與上述原毫秒值。主代理其後執行未改動的 `importCost`，回報成功採入三個成本檔案；本包的下載階段紀錄仍保留當時的 `cost_imported:false`，沒有回寫歷史紀錄。主代理的 registry check 為 113 sections、登錄 7482 assertions、exit 0；這是登錄檢查，不是另一次實跑 7482 個斷言。

## 官方狀態原文

`jobs.json` 與其中原始 span 的 `job.json` 頂層已是 completed／success，但部分 steps 仍滯後為 in_progress／pending。這些原 JSON 未改寫。完成判讀依官方 run／attempt 終態、原 job log 的實際 40/0 與 capture_verified 輸出，以及原 artifact 和原驗證器結果。

## 封存內容

`official-originals.tar.xz` 包含 17 檔：官方 run、attempt、jobs collection、artifacts collection、原始 member span 的 job／artifact JSON、原 job log、來源 workflow、未改動的 artifact.zip、ZIP 內五份原件，以及本次讀回驗證與 SHA256SUMS。官方 collection 的 member span 以 JSONDecoder.raw_decode 擷取，沒有重排或補寫欄位。

封存包為 20,092 bytes，SHA-256：

```text
7426f721a0ee8dcf1629a62c490b827b3a70c45ff3970da3b809b1e06b70dea1
```

層級仍為既有 PR 的 L2 技術驗證；完整自然 CI 與後續合流、使用者驗收分開記錄。
