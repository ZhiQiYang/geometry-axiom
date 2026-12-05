# 第 4 線 V533 來源採購的最終樹複驗

核對料單範圍修正、P5341 官方成本、兩份 GEO-219 文件與正式架構採入後的同一棵 Git 樹。來源面有 15 支派生角材、直接承載面 0 支時，點左欄來源提示應看到 15 支。回到直接承載面仍可看到 0 支。

| 版本 | 完整 SHA |
|---|---|
| measured | `41438a8d25006e3969932814dd1dfe75561a7d92` |
| docs | `22358f36ccc3a59c4c5ac895f09de5472b9b82a7` |
| source | `93900fbc34f68d5bf2467e2e8ac1784f66fcefa2` |
| verified | `39ec2d7eed5105b2a896a6444e96664283f1c7ff` |
| tree | `c24a7c3d325b93d2bb6689242c9b47bf283f899d` |

來源樹第一次執行原架構 check 得 STALE，完整輸入鍵為 `88bf44d74d6228f0565e683e48a5d818b9ad6dd696ac1456fde22ea441b078c1`。正式 Architecture evidence 在原來源樹執行三個既有命令。最終樹的原 check 成功。[來源樹的原紅](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47474959543) · [官方架構原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47475508000)

- P89 原選單，原段 19 項全過。非預期瀏覽器例外 0 次。同一入口本次執行 P80（23 項）、P89（19 項）、P81（14 項）、P85（31 項）。
- P5341 雙寬的來源／直接承載面範圍，原段 52 項全過。非預期瀏覽器例外 0 次。同一入口本次執行 P5341（52 項）。

## R205D 成本與實際登錄

原 run_all 在本樹執行 `node:derived_host_presentation` 為 31/31。本樹比 main 的 358 套多 16 套，共 374 套。新增的具名套件如下。

- `node:b183-phone-layout`
- `node:b183-walk-contract`
- `node:b183_finish_form`
- `node:b183_source_return`
- `node:b187_draft_gate`
- `node:b187_walk_regression`
- `node:b188_datum_attach`
- `node:b188_face_delete_key`
- `node:b188_grid_pristine`
- `node:b188_room_history_hint`
- `node:g2_cutting_reopen`
- `node:g2_w1_followup`
- `node:space_model_loading`
- `py:test_b183_surface_frame`
- `py:test_g2_existing_host_timber`
- `py:test_stage1_regression_native`

原 timing_profile 在完整登錄通過。在臨時 checkout 各自移出下列檔案，原裁判各自拒收，還原後逐位元組比對且 timing_profile 再次通過。

- `tests/native-costs.d/node__derived_host_presentation.json`，原始訊息 `R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]`。
- `tests/registry-evidence/native/8ae05d9e9ba524552b0ddb6cd28f36a4c081d94c39f496288c2ce2f8632f6fff.json`，原始訊息 `R386_NATIVE_COST_RECEIPT_REQUIRED: 8ae05d9e9ba524552b0ddb6cd28f36a4c081d94c39f496288c2ce2f8632f6fff`。

原生共登錄 374 套。以當時公開列車為可信參照，原生與 canvas 的來源及成本均通過。舊列車的 1873 筆候選與 main 的 1497 筆均逐位元組保留。原突變 plan、check 的結束碼依序為 1、1。此版 check 原判為 `EVIDENCE_RECORDS_REFUSED: ambiguous distinct fresh candidates: M01`。完整原生、瀏覽器及合併終審依實際 PR 的正式 CI。[本樹複驗](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47476652050)

桌機與手機冷開的 6 格、P5341 官方 52 項，以及 8 個具名撤回各自保有完整原件。[雙寬冷開](https://github.com/ZhiQiYang/geometry-axiom/blob/f85e56fea0d1e4bffaa5f4fe87339d5af35a0228/README.md) · [正式採入](https://github.com/ZhiQiYang/geometry-axiom/blob/eb0732e1b0d8ba853cdfd2ab1cb96f1f87c2504f/README.md) · [具名撤回](https://github.com/ZhiQiYang/geometry-axiom/blob/0c3fc7592d9478056c73b8713b5a6db2d910533a/README.md)

| 實跑 | 原件 | SHA-256 |
|---|---|---|
| source / v533-gate | [15913094721](source/v533-gate.zip) | `7649b6edf73b2b5245f3605566505f8564590bf6c51174ab302cf45de37deab6` |
| final / v533-browser-P5341 | [15914545142](final/v533-browser-P5341.zip) | `e413ce7f9e93a3baf606d1fa946b131f75d5896b55d49d2397f3e0e3ceb0baa0` |
| final / v533-browser-P89 | [15913324727](final/v533-browser-P89.zip) | `922c89a33a3f556ba1210360cb9632c0a62c1c5c240c9e2a7149d36cc6bcf582` |
| final / v533-gate | [15914098763](final/v533-gate.zip) | `26aa64974a7f4534f1ae3f5579f1f7124a7e621639d69f8b9272546b9b40c938` |

第一個瀏覽器載具把回報資料放在 runner 工作區。兩項在開始 UI 前均由 `GEOMETRY_FEEDBACK_DIR must be a dedicated directory under TEMP` 拒絕，原件保留在下方。第二次用專屬 /tmp 目錄重跑兩個瀏覽器工作。原生、R205D、成本與架構沿用第一次執行成功的同一樹原件。

- [P5341 初次前置檢查的原始 ZIP](preflight/P5341.zip)，SHA-256 `c985656b88b4c5381e04c565b42b08dd062e1441884721a6b993f693812fe70f`。
- [P89 初次前置檢查的原始 ZIP](preflight/P89.zip)，SHA-256 `8da454ed822b19ffb4860f3922f114e395353b35ea8973eb52a10821a3409a61`。
