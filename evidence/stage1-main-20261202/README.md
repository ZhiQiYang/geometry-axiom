# 階段一合併後雙寬走查（main 16f64b65，2026-12-02）

雲端 Claude 依使用者 2026-12-02 的指示（「做合併後對真 main 的雙寬走查」）執行。[PR #533 合併紀錄](https://github.com/ZhiQiYang/geometry-axiom/pull/533#issuecomment-7324923600)寫明合併前的走查是在合流前的產品樹上，合併後對真 main 的走查尚未做；本目錄就是那一次。

> 匯入 PDF 平面圖 → 兩點校準 → 選房間 → 放成天花並建立 3D 空間 → 完成面與直排鋪排 → 沿用同一份鋪排下角材 → 回一般畫面點骨架 → 來源面料單 → 裁切與採購 → 匯出 CSV

1400×900 與 390×844 各走一次。每個寬度中途另存兩次，重啟服務程序後用新瀏覽器冷開續做。

本次只新增本目錄與 `需求帳.md` 的紀錄。**沒有改產品碼**、`公理層.md`、測試、時限、斷言、golden 或 byte pin。

## 結論

**兩種寬度都走得完，41 項核對全過。**

| 寬度 | A（第 1～5 步、另存） | B（冷開、第 6～9 步、另存） | C（再冷開） | 合計 |
|---|---|---|---|---|
| 1400×900 | 13/13 | 23/23 | 5/5 | 41/41 |
| 390×844 | 13/13 | 23/23 | 5/5 | 41/41 |

- `run_flow.sh` 結束碼 0，`verify_evidence.py` 結束碼 0：`{"ok": 144, "integrity_fail": 0, "check_fail": 0}`（`main-16f64b65/exit.txt`、`verify.log`）。複製進本目錄後再驗一次，結果相同。
- 六份 result.json 的 `findings` 都是空的；`errors` 只有一筆「建立一份空白新專案…確定繼續嗎？」確認框，是走查自己按「新專案」觸發的，不是頁面錯誤。
- 層級：本次涵蓋的三個切片在這個範圍內是 **L4**（雲端實機操作）。不是使用者驗收（L5）。

## 被測對象與環境

| 項目 | 值 |
|---|---|
| main | `16f64b652bf9100c8db1d563dbba5b1c7f42a459`（tree `3f9c39c80790c335ef884fb8215f07db681cc416`；父提交 `43d7e01f…`、`bbaf1df5…`，即 #533 的合併提交；`main-16f64b65/source.txt`） |
| 工作樹 | 乾淨的獨立 clone，sparse 排除 `evidence/`、`tests/evidence/`；走查後 `git status --short` 0 列（`worktree-state.txt`） |
| 服務 | 私人測試服務 `start_local.py`，18891 埠；回報目錄在 `$TMPDIR` 底下，沒有寫進 repo 的 `feedback/` |
| runtime probe | 六次都是 `fresh:true`，version `8cba4770e03fb2fceec40680fbccf612136a1aef082e290bc4ad70cf79b4343b`；每個寬度的 A、B 是不同 pid 與 session（新服務程序） |
| 瀏覽器 | Google Chrome for Testing 158.0.8127.36，headless |
| 其他 | 非 root 使用者、`ulimit -s 16384`、`LANG=C.UTF-8`、Node 24.22.3、Playwright 1.63.0 |
| 輸入方式 | 滑鼠、鍵盤全部經 CDP `Input.*` 派發；`page.evaluate` 只讀畫面與唯讀查詢 |

與合併前 CI 走查（[run 46703650463](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46703650463)，產品 `1f0716df`）的差別：這次的產品是真 main；Playwright 是 1.63.0（CI 釘 1.57.0）；兩個寬度在同一台機器依序跑，不是兩個 job。合併前的原件在 GitHub Actions artifact，這個環境的網路政策連不到那個主機，所以沒有逐檔比對；核對項數（13／23／5）、15 支角材、購入 6 支與 18,000 mm 的守恆，和 [Codex 交接留言](https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7319622167)寫的數字相同。

## 腳本

- `scripts/walk_flow.js`：取自分支 `codex/stage1-three-e2e-1f0716dfaa74ca86ad607e08e6e6a1016c7284cf`（提交 `ee3950e059cd402ff0c5a1a773e9028a7af289ba`）的 `evidence/stage-one-20261201/scripts/walk_stage_one.js`，原樣未改。SHA-256 `947b7334a193ca7b5c656eae0d8009101aee8195f1dff2fc97978d615504fec8`（`main-16f64b65/harness.sha256`）。這支腳本不在 main，所以收一份在這裡。
- `scripts/run_flow.sh`、`run_one.sh`、`serve-wt.sh`：與 `evidence/e2e-flow-20261128/scripts/` 的同名檔逐位元組相同。
- `lib.js`、`verify_evidence.py`：直接用 `evidence/e2e-flow-20261128/scripts/` 的那一份（`walk_flow.js` 以相對路徑引用）。

重跑（非 root、已設 `TMPDIR`、`NODE_PATH` 指到 Playwright、`CHROME` 指到 Chrome）：

```sh
FLOW_SCREENSHOTS=1 bash evidence/stage1-main-20261202/scripts/run_flow.sh <main 工作樹> 18891 <輸出目錄> 1400 390
python3 -I evidence/e2e-flow-20261128/scripts/verify_evidence.py <輸出目錄> 1400 390
```

## 操作路徑（兩種寬度相同，除非另註）

| 步驟 | 操作 | 結果 |
|---|---|---|
| 1 匯入 PDF | 檔案 → 匯入參考資料… → 選 `issue54-public-rooms.pdf` 第 1 頁 →「建立描繪用面」→ 加入參考頁 | 第 1 頁成為新的描繪用面 |
| 2 兩點校準 | 底圖分頁 →「在底圖上選取兩點」→ 點房間上緣兩端 → 距離 2000 mm →「套用比例尺」 | 10 mm／PDF 單位 |
| 3 選房間 | 「選房間／描外環」→「在圖上選房間」→ 點房間內 → 勾核對 →「確認替換外環」 | 候選零寫入；確認後外環 1960×1160 |
| 4 建 3D 空間 | 屬性 → 位置「天花」、O.z 3000 →「放置這片面」→「以此面建立空間」→ 俯視 → 確認用途 → 牆底 0 → 更新預覽 → 勾核對 →「建立空間」 | 面在 z=3000；空間 6 面 |
| 5 完成面與鋪排 | 面設定… →「完成面／骨架…」→ 面內工作「完成面與鋪排」→ 到工程規格新增面材 915×1830×6 → 返回填完成面框架 → 設定鋪排（長邊沿 v、起點 320／320、直排、縫 2、門檻 8 mm）→ 派生宿主 h=33 → 預覽、確認 → 明選「建立跟隨此鋪排的主格」→ 預覽、確認 | 預覽零寫入；完成面、鋪排正式寫入；派生宿主只建一次；主格跟隨鋪排 |
| 另存 A | 檔案 → 另存新檔… | 下載 `flow-A-<寬>.gcanvas` |
| 冷開 | 重啟服務程序 → 新瀏覽器 → 新專案 → 開啟專案… | 場景逐字相同；3D 模型、校準比例、完成面／鋪排都在 |
| 6 下角材 | 面 1 → 面設定… →「完成面／骨架…」→ 面內工作「平釘天花骨架（政策 A 固定治具）」→ 填配方 → 保存配方 → 明選框架面、板材、X、勾 RC →「預覽整組骨架」→「確認骨架（一筆歷史）」 | 看得到第 5 步的板材與 X，**沿用既有完成面與鋪排**（逐字相同，不必先刪）；候選 15 支，預覽零寫入；確認一筆歷史、15 支 |
| 7a 一般畫面骨架 | 返回物件畫布 → 點面 1 卡片上的角材 | 15 支都畫出來；點到角材 1，檢查器顯示 1960 mm、27 × 33 mm、來源鏈 `timber:1>placement:2>panel-fill:1>finish-surface:1>boundary:1`，與原生值相同 |
| 7b 來源面料單 | 重新進入面 1 → 構件 → 角材 | 料單列出 15 支（承載面 2），每支長度、截面與原生相同 |
| 8 裁切與採購 | 料單檢視「裁切與採購…」→ 新增原材 27×33×3000 → 鋸縫 3、加工餘量 0、留用下限 100 →「保存設定」→「求本次方案」→「匯出精確 mm CSV」 | `COMPLETE`；新料需購入 6 支；CSV 15 件、6 支原材，每支原材守恆 |
| 另存 B → 再冷開（C） | 檔案 → 另存新檔… → 新瀏覽器開啟 → 面 1 → 料單 →「裁切與採購…」 | 場景逐字相同；模型與 15 支角材都在；裁切對話框開得起來，設定還在 |

### 料單與採購數字

15 支：1960 mm × 2、1106 mm × 4、890 mm × 3、876 mm × 3、86 mm × 3，截面都是 27 × 33 mm（取自匯出的 CSV）。

我另外從匯出的 `cutting-1400.csv`、`cutting-390.csv` 直接重算（不靠走查腳本的判定）：

- 成品長度合計 13,900 mm；15 刀 × 鋸縫 3 mm ＝ 45 mm；六支剩料 55＋55＋693＋782＋349＋2121 ＝ 4,055 mm。
- 13,900 ＋ 45 ＋ 4,055 ＝ 18,000 mm ＝ 6 支 × 3,000 mm。
- 兩個寬度的 CSV 除了兩個指紋欄位外逐位元組相同。

## 對照 11-28 走查的缺口

11-28 的缺口編號見 [`evidence/e2e-flow-20261128/README.md`](../e2e-flow-20261128/README.md)。

| 缺口 | 這次在 main `16f64b65` 的結果 | 依據 |
|---|---|---|
| E2E-1 已有完成面／鋪排時下角材被拒 | **通過**（直排、矩形房）：骨架沿用第 5 步的完成面與鋪排 | `S6_FRAMING_REFERS_TO_EXISTING_FINISH_FILL`、`S6_EXACT_SAME_CONFIRMED_CHAIN_BYTES`、`S6_FRAMING_FINISH_EQUALS_STEP5_FINISH`、`S6_FRAMING_FILL_EQUALS_STEP5_FILL` |
| E2E-2 面 1 料單看不到骨架 | **通過**：面 1 的料單列出派生宿主上的 15 支；一般畫面點得到、讀得到尺寸。承載面卡本身顯示的尺寸、「進入面內工作區」這次沒有核對 | `S7_SCHEDULE_ON_FACE1_LISTS_FRAMING`、`S7_ALL_NATIVE_MEMBERS_DRAWN`、`S7_TRUSTED_PICK_SHOWS_EXACT_NATIVE_LENGTH_AND_SOURCE` |
| E2E-3 裁切與採購到不了 | **通過** | `S8_CUTTING_ENTRY_REACHABLE`、`S8_PLAN_COMPLETE_FROM_FRAMING`、`S8_PURCHASE_SIX_AND_CSV_CONSERVES_EACH_STOCK` |
| E2E-4 已建 3D 空間角材 0 支 | **仍在**：模型角材 0；重建時「一併納入此面角材（0 支）」停用 | 觀察 `S9_EXISTING_SPACE_HAS_FRAMING`、`S9_REBUILD_CAN_INCLUDE_FRAMING` |
| E2E-5 3D 空間的頂面不能帶到完成面 | **仍在**：頂面 #7 只有文字 | 觀察 `S4_SPACE_CEILING_IS_ENTERABLE_FACE` |
| E2E-6 完成面框架不從面的放置帶入 | **仍在**：七欄全空 | 觀察 `S5_FINISH_FRAME_FROM_FACE_PLACEMENT` |
| E2E-7 從工程規格返回後完成面表單已關 | **仍在** | 觀察 `S5_MATERIAL_RETURNS_TO_FINISH_FORM` |
| E2E-8 門檻參數卡確認後草稿被清空 | **仍在** | 觀察 `S5_THRESHOLD_RETURN_KEEPS_DRAFT` |
| E2E-9 鋪排起點無提示 | 這次沒有核對 | — |
| E2E-10 390 px「重新試算」被教學卡蓋住 | **仍在**（1400 沒有這個問題） | 觀察 `S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON` |
| E2E-11 390 px 面內「檔案」被「回報」鈕蓋住 | **仍在** | 觀察 `SAVE_A_FILE_MENU_CLICKABLE_IN_FACE` |
| E2E-12 390 px 面卡「進入」鈕被檢查器蓋住 | **仍在** | 觀察 `B0_CARD_ENTER_BUTTON_CLICKABLE` |

「觀察」是腳本另外記下、不計入 41 項的項目（各 result.json 的 `observations`）。

### 390 px 是繞道走完的

390 px 的 41 項全過，但中間有三處不是照最直接的路徑：

- 參數卡的「重新試算」被教學卡蓋住，要先關教學卡。
- 面內頂列的「檔案」被「回報」鈕蓋住，腳本先按返回、回到物件畫布再開檔案選單。
- 冷開後面卡上的「進入」鈕被底部檢查器蓋住，腳本改按檢查器裡的「進入」。

所以 390 px 的 L4 意思是「用得到，但要繞道」，不是「順手」。

## 界線與未核對

- 只走一個矩形房間（1960×1160）、直排、政策 A 固定治具、單一原材種類。交丁、孔、柱、樑、凹室／L 形、多房都不在這次範圍。
- 同一專案第三個面下角材的容量（輔助線上限 16）不在這次範圍；那是 [#526](https://github.com/ZhiQiYang/geometry-axiom/pull/526) 及其取代系列的事。
- 下角材確認後的復原／重做、承載面卡的尺寸顯示、X 參數卡的使用處計數，這支腳本沒有核對。
- #512 留言 7324418975 提的「選取被 DraftGate 拒絕時仍採入骨架點選」沒有重現，也沒有排除。
- 觸控沒有走；390 px 是視口寬度，不是手機。Windows 本機、`start.ps1`、原生檔案對話框（另存走下載、開檔走 `<input type=file>`）、中文輸入法都沒有核對。
- 這是雲端實機操作，不是使用者驗收（L5）。

## 檔案

`main-16f64b65/`：

- `walk_flow.<A|B|C>-<寬>.result.json`：每步的操作路徑、核對項、觀察、截圖雜湊。
- `walk_flow.<A|B|C>-<寬>.log`：`STEP／PASS／FAIL／RESULT` 摘要；`.full.log` 是完整輸出。
- `flow-A-<寬>.gcanvas`、`flow-B-<寬>.gcanvas`：兩次另存的專案檔；`.state.json` 是冷開比對用的狀態。
- `cutting-<寬>.csv`：第 8 步真的下載到的 CSV。
- `runtime-probe.*.json`、`fb-*.build.log`、`fb-*.server.log`：服務版本與建置、啟動紀錄。
- `screens/`：50 張截圖（每個寬度 A 13 張、B 11 張、C 1 張）。
- `source.txt`、`worktree-state.txt`、`chromium.txt`、`harness.sha256`、`exit.txt`、`verify.log`、`issue54-public-rooms.pdf`。
