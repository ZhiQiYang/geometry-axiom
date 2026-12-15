# H3 對齊階段一走查

本片是測試來源，沒有 Chromium 執行收據、成本或 golden。本環境只實跑 Node；真 Chromium、雙寬操作與服務重啟均為 **未驗**。

## 原件與接入

`tests/fixtures/h3_stage1_walk_flow.js` 逐 byte 複製 PR #547 head `4041ccc0acd9faa7098c3592dea526204c8edc15` 的 `evidence/stage1-main-20261202/scripts/walk_flow.js`：53883 bytes，SHA-256 `947b7334a193ca7b5c656eae0d8009101aee8195f1dff2fc97978d615504fec8`。它是測試輸入，不是本片新跑出的證據。

`h3_walk_flow.cjs` 預設讀這份固定原件，先驗完整 SHA，再插入新段落；也可用 `--source-walk` 明確指定同一原件。原有 41 個 `ok(...)` 的 ID、順序與完整呼叫表達式逐 byte 比較保持相同。唯一搬移的既有依賴，是 main 已有 N4 `lib.js` 與同一公開 PDF 的位置；原操作與等待時限不變。新增 S9 等待最多 30000 ms，P5353 等待沿既有 15000 ms。

既有 run_flow.sh 中的 A／B／C 三次 Node 啟動，改呼叫此診斷入口。服務啟停、runtime-probe、兩種寬度與下載輸出目錄照原 orchestration 保留；B 和 C 仍須各自新瀏覽器，B 前仍須重啟服務並產生 fresh probe。以下是各次啟動的共同形狀；`PHASE`、`VW`、`VH` 由原 orchestration 給定：

```sh
APP_URL="http://localhost:$PORT/" OUT="$OUT" \
  node "$ROOT/tests/diagnostics/h3_walk_flow.cjs"
```

1400×900 和 390×844 都依 A→服務重啟及 probe→B→C 執行。保留原 run_flow 的 Chromium executable、非 root 使用者、NODE_PATH、FLOW_PDF 等設定。不得把同一頁重新載入當作冷開。`--emit /tmp/h3-walk.js` 只輸出精確插入後腳本供審查，不啟動瀏覽器。

## 新核對

S6 之前保存舊模型完整記錄。S9 先核舊 0 支模型完全沒自動改動，再走「修改模型 → 採用現行來源 → 明選原邊與每支角材 → 預覽差異 → 取消」，檢查 world、模型與 undo/redo 零寫入。重做同一路徑並明確確認後，只准同 id 整筆取代且增加一筆歷史。

逐支用原生 `origin`、三軸與 L/A/B 獨立組合八頂點，再依 R29（`公理層.md` 2412／2413／2416）把同一請求全部選定角材的頂點座標當共用切分網格，求出每支的表面格點與三角形數（每個矩形片兩個三角形）；以此比較保存的原生模型 mesh、worldBounds、三角形數及 L×A×B 體積。被別支切到的角材不再是固定八頂點／十二三角形；再檢查真 viewer 已載入全部角材。復原回完整舊記錄，重做回完整新記錄，重入工作區不變。原 `SAVE_B` 真下載保存全部內容，C 冷開比完整新模型記錄、原生幾何及 viewer。

`S9_EXISTING_SPACE_HAS_FRAMING` 與 `S9_REBUILD_CAN_INCLUDE_FRAMING` 現在是正式 check。前者的意義是在明確採用來源後同一 id 的新快照看得到骨架；舊快照保持舊狀態是另外的 D63 守門。任一前步失敗、控制等候逾時、S9 被跳過，都會補出這兩項具名 FAIL，不能只留下 timeout。

兩個 S9 的成功判定涵蓋完整明確更新路徑；已找到候選或曾顯示模型，不足以蓋過後續非拋例外的失敗或晚到逾時。B 階段的 sidecar 只保存明確成功的本輪結果；失敗的重試先移除舊紀錄。若前步失敗使 S9 完全跳過，正式 B 收尾也會移除相同輸出目錄／寬度的舊 sidecar；另一寬度不受影響，兩個 S9 完整成功時保留本輪紀錄。

C 階段先以 `H3_COLD_S9_SUCCESS_REQUIRED` 核對成功旗標、無錯誤及完整模型／原生資料，才進行原有三項冷開幾何與零寫入核對，共四項。缺檔、損壞或失敗 sidecar 都在此具名拒絕，不能沿用前次成功結果。

`P5353` 另在兩種寬度從真 native fixture 經 UI 確認 33 支骨架，面內真 CDP 點選某支後讀原生 L，再經同一明選更新流程，在模型快照料單定位同支，真 canvas 點空白清選、再點構件回選同 id 與 L。它涵蓋預覽／取消、同一筆 undo/redo 與工作區重入；冷程序保存重開由上述 walk 負責。

## Node 與套用端界線

```sh
node --test tests/test_h3_walk_flow.js
node geometry-web/canvas_registry.js stage-module --id P5353
python tests/native_registry.py --init-suite node:h3_walk_flow --file tests/test_h3_walk_flow.js --kind node-test
```

後兩項必須由官方 initializer 產生 pending 片段，實際 count/cost/slot 另由正式執行採入；不得把此文件內 authored 核對數抄成收據。Node 完整入口為十六項：原六項保留，八項涵蓋更新路徑與冷開的假成功反例，另兩項核對正式 B 收尾的跳過／失敗清理與成功保留。新清理撤回後完整入口兩項具名失敗，還原後十六項通過；這是 helper 反證，不是產品撤回或 Chromium 操作通過。

P5353 的等待時限保持原樣（來源在 2026-12-15 有改，見句末括號），其成功路徑仍為兩寬各二十六項加一項例外核對，共五十三項；這是來源契約的數量，不是本次 Chromium 執行收據。（2026-12-15 C3F：`P5353.js` 的 `state()` 改以條目身分計歷史筆數，讓它接在其他模組後面、復原堆疊已滿時仍判得出「恰好一筆」，並在視窗沒滿卻掉條目時中止；斷言式、等待時限與五十三項不變，見 `tests/CANVAS-EVIDENCE.md`「模組的起始狀態」。）helper 的 exclusion 只更新來源 SHA，並使用官方 `Scanner.check_digest` 核對；沒有改衍生架構／成本收據，也不解除其他既有守門。

撤回產品 P 時，正式 walk 應在兩個 S9 具名失敗；復原後應通過。這個真 Chromium 0/1/0 在本環境 **未驗**，不可用 Node mock 的成功取代。此片沒有改歷史 evidence、時限、斷言、golden、byte pin 或產品。
