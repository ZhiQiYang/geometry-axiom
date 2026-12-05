# 18-3：六個操作缺口的真 Chromium 走查

固定產品基底：`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。
本資料夾是可重跑測具，沒有預先填入瀏覽器結果、golden、成本或正式收據。
真 Chromium 的紅→綠→撤回→再綠：**未實跑／未驗**。

## 來源

`scripts/walk_flow.js` 以 PR #547 head
`4041ccc0acd9faa7098c3592dea526204c8edc15` 的
`evidence/stage1-main-20261202/scripts/walk_flow.js` 重出。
原 Git blob：`fe58bfe0b440d974d62c9e0686f1d2dbde40691d`。
該 PR 在本包開工時尚未合併，因此在現行 main 的測具目錄新增此版，
不覆寫兩份歷史走查證據。三個 shell wrapper 沿用同一來源原件。
共用輸入工具仍引用 main 的 `evidence/e2e-flow-20261128/scripts/lib.js`。

原 41 個 `ok()` 呼叫及完整斷言內容逐字保留；本版新增六個正式核對。
成功路徑預期 A 18、B 24、C 5，兩寬各 47 項；這是待實跑預期，並非已驗結果。
新核對必須各執行一次；缺項、重複、false 或頁面例外均使走查退出非 0。

## 六個核對

| 代碼 | 必須核實的結果 |
|---|---|
| S5_FINISH_FRAME_NO_DEFAULT | 來源面已明確放置（0/0/3000、+X/+Y），新完成面的 O.x/y/z、U/V/N 與結構側七欄仍全空（D41:853 沒有高度預設；決策包 2026-12-05 第 6 題第 2 項撤回原 S5_FINISH_FRAME_FROM_FACE_PLACEMENT）；開表單前後 dump、history、revision 不變。 |
| S5_MATERIAL_RETURNS_TO_FINISH_FORM | 建立面材後返回同一面；表單可見，全部原欄位 raw 值一致；返回動作本身零額外寫入。 |
| S5_THRESHOLD_RETURN_KEEPS_DRAFT | 除門檻引用外全部原欄位一致；門檻精確指向本次新確認之原生參數卡 field 1（dimension、8/1），返回本身零額外寫入。 |
| S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON | 教學真的展開且在 canvas 可見；不先關教學，真指標事件命中重新試算，並取得可確認狀態。 |
| SAVE_A_FILE_MENU_CLICKABLE_IN_FACE | 仍在面 1，真指標事件命中原檔案鈕，原選單真的展開；不先返回主畫布。 |
| B0_CARD_ENTER_BUTTON_CLICKABLE | 新服務及新瀏覽器冷開後，普通點選面卡，真指標事件命中卡上的進入，實際進入同一面；不以檢查器按鈕判綠。 |

`pointer_probe.js` 只裝暫時觀測 listener 並讀 DOM；所有輸入是
CDP `Input.dispatchMouseEvent`。每次要求同點、同目標且
`isTrusted` 的 `pointerdown → pointerup → click`，並另驗實際操作結果。
不使用元素 `click()`、合成 `dispatchEvent()`、強制捲動或修改產品樣式。
它的 Node 單元測試使用明示替身，只驗證判定器與 CDP 派發序列，不能證明實際佈局可點。

核對失敗後保留原走查的診斷續走方式，以便收集後續缺口；false 不會被重試覆蓋。
其餘 E2E-4、E2E-9 等觀察不在本包，不把它們偽報為已修。

## 雲端執行

在隔離的套用工作樹，先套完整 T/P，再使用專用測試 port、專用 TMPDIR，
以非 root 帳號執行；不要指定使用者正在操作的服務。
沿用原 wrapper 的 Node 24、Python、Playwright 與 Chromium 前提。

```bash
export TMPDIR=/tmp/geometry-b183
mkdir -p "$TMPDIR"
bash tests/diagnostics/b183/scripts/run_flow.sh "$PWD" 18883 "$TMPDIR/green" 1400 390
python3 -B tests/diagnostics/b183/scripts/verify_checks.py "$TMPDIR/green"
```

兩條均應 exit 0，原始 JSON、log、截圖、CSV、專案檔與 runtime probe 全留在輸出目錄。
source 圖使用 repo 的既有 issue54 PDF。wrapper 沒有放寬原 timeout。

撤回使用交付 L1 清單的精確產品片段及 source SHA，每項從完整 P bytes 獨立開始，
不撤 T。全綠 → 單項撤回 → 還原原 bytes → 全綠；每輪輸出放不同目錄。
一般回歸檢核一定用不帶選項的 `verify_checks.py`。
撤回輪才用 `--expect-false WIDTH:MARKER` 明列預期完整失敗集合；
缺項、逾時導致流程錯誤、額外失敗或舊 41 條任一失敗都不算有效撤回。
共用草稿恢復片段若同時影響材料及門檻回程，兩個具名 false 都必須列入，不能藏掉其中一個。

三個手機遮擋撤回要求 390 px 的對應核對為 false，1400 px 保持全綠。
完成面預填／回程撤回要求兩個寬度的對應核對為 false。
完整映射與可重跑撤回命令隨 issue #386 的交付 L1 清單一併提供。

## 登錄與範圍

本包不新增 canvas module，也沒有改 canvas 的 count/cost。
新的 Node suite 以官方 initializer 宣告為 `pending-ci-census`，
正式量測、native complete、兩片 canvas、完整 browser matrix 與實機手機均待套用端執行。
動到 bridge 的唯讀 normal 欄位仍會影響突變／架構來源閉包，須由原工具重產證據，
不能借 Node 或本測具的成功冒稱正式證據新鮮。

## 18-3C 教學可讀、關閉與重開的增量測具

本節補強原 `S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON`，不增加 47 項正式核對的分母。
`lesson_probe.js` 在同一張圖解展開時，記錄每個可見 SVG 文字的矩形及三個
`elementFromPoint` 正向命中；從內捲動區起點逐段讀到末端，所有文字都必須至少
一次完整位於畫布、圖解與視窗的共同可視範圍內。需要捲動時只用真 CDP 滾輪，
記錄 `isTrusted`、原目標與座標；不直接設定 scrollTop。

隨後以原「知道了」及「圖解」按鈕的 trusted pointerdown→pointerup→click
驗證關閉、再開，重新讀完，再以真滾輪回到起點。最後仍保持圖解展開，
才點參數表單的「重新試算」並驗確認可用。若任一步失敗，E10 必須為否，
後續收合圖解以續走只能收集其他結果，不能把原否改成是。

另在真 DOM evaluator 的 Node 替身中明驗卡片「進入」缺失、hidden 祖先、inert、
display/visibility 隱藏與透明均不能成功；檔案鈕初次被回報攔截仍為否，後續
捲動或重試不能回填原結果。這些是測具判定邏輯，不是 Chromium 排版證據。
兩個寬度的真 Chromium、文字可讀性與整個冷開流程仍須在可執行環境實跑。

## 390 px 動作列可達性（決策包 2026-12-05 第 9 題 A）

使用者選 A：維持 #560 在 390 px 的動作列順序（檔案群 `order:-1` 在前，E2E-11），
左右面板開關、重做、全圖因此不在首屏。`narrow-toggle-reach-browser.cjs` 守住這個取捨：

- `B183_NARROW_390_FIRST_SCREEN_FILE`：不捲動時「檔案」中心點命中本身。
- `B183_NARROW_390_TOUCH_<id>`：以原始 CDP 觸控事件在動作列橫滑，目標捲進可視範圍且中心點命中本身。
- `B183_NARROW_390_TAB_<id>`：從頁首按 Tab，目標取得焦點，且在動作列內露出、露出部分命中本身。

不直接設定 scrollLeft，不用元素 `click()`。只跑 390×844（`isMobile`、`hasTouch`）；
1400 px 兩欄常駐、開關本來就隱藏。滑鼠直向滾輪捲不動這一列，本測具不把它算成可達。
這是作者診斷，不是已採入的 canvas 成本收據；需要獨立的 serve.py／bridge：

```bash
GEOMETRY_TEST_URL=http://127.0.0.1:18961/ node tests/diagnostics/b183/narrow-toggle-reach-browser.cjs
```
