# #557 卡 01／05：同版雙寬原紅／修正綠

2026-12-08（台北）。本索引補上 B557-01／B557-02 缺少的實跑證據；L2 文件與 CI 補證，沒有新增 L4／L5，也不自批可合併。

## 固定來源與原件

- 自然 `pull_request` workflow：[B557 guide walkthrough，run 48048680679，attempt 1](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48048680679)，job [147416449277](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48048680679/job/147416449277) 成功。
- PR head：`94ef306c68352d38e026939730dc4bf571839b2a`；base main：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。
- 實際 checkout 的 GitHub 合併測試：`1813c4d29a8ed1203192c5b6020712405b235bf1`。原 `summary.json` 保存並核對其兩個 parents，依序就是上述 base 與 PR head；沒有把 PR head 冒寫成執行 head。
- [完整原始 artifact 16162922443](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48048680679/artifacts/16162922443)：`b557-guide-red-green.zip`，1,367,304 bytes，SHA-256 `a2bc6024b87de10b47cb15e2ff72b2ad51a196e642f7140f0a507d2304c7d312`。GitHub 記錄的到期日為 2026-12-22 19:32:22（台北）；下載後核過 archive digest 及 manifest 列出的 84 份檔案 bytes／SHA-256。
- 此處的 [summary.json](run-48048680679/summary.json)、[sources.json](run-48048680679/sources.json)、[manifest.json](run-48048680679/manifest.json) 均從該 artifact 逐位元組採入，沒有重寫身分、狀態、錯誤或時間。manifest 的相對路徑以解包後的 artifact 根目錄為準；原始逐案 stdout／stderr、runtime probe、建置／服務輸出與全部截圖在完整 artifact。
- 這份索引與導覽狀態補記是該成功執行之後的文件提交；`sources.json` 中的導覽 hash 指向當時受測的 94ef306 版本，保留原值。後續 head 的自然 CI 仍須另讀，不能把這次 run 改稱後續 head 的新執行。

## 實跑方式與結果

由官方 `npm run build`／`start_local.py` 建置、啟動專用服務；每案先跑官方 runtime probe，再開獨立 Chromium context，真點「檔案 → 新專案」並開原始 `.gcanvas`。Chrome `158.0.8127.88`、uid 1001；八案均為同一個 `fresh:true` runtime，版本 `8cba4770e03fb2fceec40680fbccf612136a1aef082e290bc4ad70cf79b4343b`。實際走查時段為台北 19:29:54–19:32:22。

沿用 [recheck.cjs](../b557-guide-corrections-20261208/recheck.cjs) 既有操作、5500 ms 操作 timeout 與 15000 ms 候選等待，沒有改產品、原腳本、裁判斷言或門檻。新增 [run.py](run.py) 只編排八案並核其真實結果；6 項分類自測要求環境受阻、錯誤位置的逾時／斷言、身分不符與修正案未完成都不能冒充成功。

| 案例 | 原導覽 | 修正導覽 |
|---|---|---|
| 01／1400×900 | exit 1，在第 5 步缺返回物件畫布而使 `#btnObj` 不可見，5500 ms 逾時 | exit 0，`completed:true`；53 支預覽、取消 dump 不變、確認後三視圖真點料，右側可見「角材 2」 |
| 01／390×844 | exit 1，在同一第 5 步、同一 `#btnObj` 逾時 | exit 0，`completed:true`；同樣 53 支，真點料命中「角材 16」，檢查器先隱藏，展開後選取文字在視窗內且未遮擋 |
| 05／1400×900 | exit 1，指定 `B557-02` 斷言：原導覽錯期待完成面變更表 | exit 0，`completed:true`；三筆原生變更、四個精確表題、主支偏好不存在→沿 u，取消零寫入，同主格確認／重開／復原／重做 |
| 05／390×844 | exit 1，同一 `B557-02` 斷言 | exit 0，`completed:true`；相同四表、主支偏好與主格歷史流程 |

四個原紅均已進入真 App 的 `card` 階段，失敗原因與兩個舊指南錯誤一致；四個修正案原始 stderr 全空。四個精確表題為「鋪排 #1 · 原生派生結果變動」「派生宿主 #1 · 原生派生結果變動」「來源主格 #1 · 新增」「主格 #1」。原輸入已有完成面，沒有完成面變更表的事實與來源未變。

## 原輸入保全與畫面核對

原腳本、lib 及兩份輸入本輪未改，執行前後都核相同 bytes／SHA-256；這次文件補記也不修改它們：

| 原來源 | SHA-256 |
|---|---|
| `evidence/b557-guide-corrections-20261208/recheck.cjs` | `831c0b8f7b3aef6f2083d1d3a97c94fd20a52b93026f85a7bb2cd2c9b06942d5` |
| `evidence/l4-cloud-20261122r03a/scripts/lib.js` | `42b4d29d211753bd9cdf920d0d81fb88a7ba53ae958a117a80221a8d6256c0fb` |
| `evidence/l5-guide-check-20261128/inputs/01.gcanvas` | `ec761ff2595d0875d94bb9223189b54ec18a76f4bad85af9ea227900d35753a7` |
| `evidence/l5-guide-check-20261128/inputs/05.gcanvas` | `0fa81e81303802fe67ecae49d39a10a3f9e3224571e7777acd333d090512c0de` |

已親看完整 artifact 中以下四張修正案截圖，與原始 stdout 對讀。路徑均相對於 artifact 解包根目錄，完整 hash 亦在原 manifest。

| 畫面 | 原件路徑 | 觀察 | SHA-256 |
|---|---|---|---|
| 卡 01／1400×900 | `cases/01-1400-corrected/screens/inspector.jpg` | 右側可見「角材 2」選取結果 | `a81ac273f8e62e409febdf3d7b8a815e7252faf288ae46808555cbe6aba67aa6` |
| 卡 01／390×844 | `cases/01-390-corrected/screens/inspector.jpg` | 展開檢查器後可見「角材 16」，文字在視窗內且未遮擋 | `663fbcce6c25c2d2bdf67b5be322d2cbff6b088e4b0845c00e31d41de1d75a33` |
| 卡 05／1400×900 | `cases/05-1400-corrected/screens/preview.jpg` | 主格有效值表可見「主支偏好：不存在 → 沿 u」 | `74ed03cbd362947594810afa1eedcdfe024a19f05e962e49c8a83b81bf5c5d43` |
| 卡 05／390×844 | `cases/05-390-corrected/screens/preview.jpg` | 窄版同一主格表與主支偏好可見 | `d92410885c7a27a0f532d10b5fba50607ca79a18a4e81b9cfcc1def997a4de8f` |

## 保留失敗沿革與範圍

[11-28 原失敗](../l5-guide-check-20261128/README.md)與[12-08 初次補走瀏覽器受阻](../b557-guide-corrections-20261208/README.md)的全部原件保留不改；後者 exit 2、未進 App，不能算本次指定舊紅。[初版 CI run 48047960522](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/48047960522) 因 job env 使用不支援的 runner context，在建立 job 前失敗；5608791 改為 runner 啟動後設定路徑，沒有放寬導覽斷言。該中間 head 隨 94ef306 的後續推送取消排隊，本索引只採以上真正成功的 run。

本證據限卡 01／05 指定原輸入、兩種 viewport 與上述流程；不代證其他 33／15 支案例、宿主卡尺寸、X 使用處、骨架表格折行、主格／宿主一般畫面、其他卡或實體手機。卡 01 不把連按復原／重做當成可觀察中間結果的驗收。沒有新增使用者驗收或 L4／L5，也不取代原 Geometry integration、證據 freshness 與獨立終審。
