# 18-7：獨立真瀏覽器回歸

`walk_regression.js` 沿用固定 main `16f64b65` 的
`evidence/e2e-flow-20261128/scripts/lib.js`，不修改任何 `walk_flow.js`。
兩份 `.gcanvas` 是 #547 head `4041ccc0` 的完整 flow-A 另存原件，附圖與 ZIP bytes 均保留；
來源、長度與 SHA256 在 `fixtures/source-manifest.json`。不拿重造場景代替冷開。

## 執行

請用本 checkout 的官方啟動器，在獨立空閒 port 啟動測試服務。啟動器會驗證
core、bridge、model-base 的原生收據；driver 會用官方 `runtime_version.py --probe`
核對 `fresh:true`、版本與相同 repository 絕對路徑。不要借用使用者的服務。

```sh
python3 geometry-web/start_local.py --port 18887 --binary-dir /tmp/b187-runtime
CHROME=/usr/bin/chromium APP_URL=http://127.0.0.1:18887/ WIDTH=1400 OUT=/tmp/b187-1400-run1 node tests/diagnostics/b187/walk_regression.js
CHROME=/usr/bin/chromium APP_URL=http://127.0.0.1:18887/ WIDTH=390 OUT=/tmp/b187-390-run1 node tests/diagnostics/b187/walk_regression.js
node --test --test-reporter=spec tests/test_b187_walk_regression.js
```

若執行器隔離每次命令的網路 namespace，可使用
`CHROME=/usr/bin/chromium python3 tests/diagnostics/b187/helpers/run_local.py --out /tmp/b187-owned-1400 --width 1400`。
它在同一個生命週期啟動官方服務、前後 probe、執行 driver，最後只停止自己的 Popen 子服務；
`run.json` 保存 root、完整 argv、runtime 身分、各 exit。390 另用新 out 與 `--width 390`。

每次用新 `OUT`。腳本拒絕覆蓋歷史 result，也拒絕將新結果放進既有 evidence 路徑。
`FLOW_A` override 仍必須等於該寬度的固定來源 SHA。
Node 入口 `node:b187_walk_regression` 的正式測例數與成本已從 CI 量測採入；
官方收據所列的 22 個 Node 測例均驗證裁判。[量測原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46924678303)

## 九條裁判

| marker | 實際觀測 | 具名裁判負控制 |
|---|---|---|
| R187_COLD_FLOW_A | 原 ZIP bytes、冷開 dump 逐字、0 角材；空白分頁開啟完整專案依 D51 增加一筆復原紀錄 | cold-wrong-fixture |
| R187_A_PREVIEW_ZERO_WRITE | 15 支候選；dump、revision、歷史不變 | preview-writes-world |
| R187_A_CONFIRM_15_ONE_HISTORY | 確認後 15 支且只加一筆歷史 | confirm-two-history-entries |
| R187_A_UNDO_0_EXACT | 真復原後 0 支、基線 dump 逐字與歷史位置 | undo-retains-member |
| R187_A_REDO_15_EXACT | 真重做後 15 支、確認後 dump 逐字與歷史位置 | redo-dump-byte-changed |
| R187_B_HOST_NATIVE_DIMENSIONS | 宿主 2 卡片 footer／檢查器對照原生 components bbox 1960×1160 | host-ui-one-by-one |
| R187_C_X_FRAMING_USAGE | X inventory、實際 footer／使用列、fill1→host2→15角材鏈 | X-framing-use-omitted |
| R187_D_REJECT_PRESERVES_STATE | 同 boundary1 已選、真互頂草稿→Back→真條帶拒絕後完整狀態不變 | refusal-changes-skeleton-pick |
| R187_CAPACITY_REJECT_ZERO_WRITE | 首面3 guides＋第二面8＝11，第三面再8達19，main16拒絕零寫入 | capacity-partial-write |

每寬 9 marker，這不是 Node 的正式 CI testcase 分母。Node 正例明確標為 synthetic
observation；9 個 observation-corruption 控制必先有完整綠基線，再驗指定條件轉紅。
它們不冒充瀏覽器重跑或產品撤回。真正產品撤回另有獨立原始紀錄。
缺資料、缺 marker、重複 marker、未到後段或 PAGEERR 都不能算 completed。

## 操作與語義邊界

所有滑鼠、鍵盤、select、進階指令均經 CDP Input。開啟專案由真按鈕觸發 filechooser，
再填入真 ZIP；不以 `element.click()`、`dispatchEvent()`、DOM 改值或直接 API 寫入造流程。
`evaluate` 只讀 DOM／native read queries，以及安裝測具觀測 listener／MutationObserver。
卡片定位沿用既有 `panCardIntoView` 的真中鍵平移，沒有直接改 camera/card/zoom。

一般 HTML 控制需要先正向命中及 trusted pointerdown→pointerup→click。
骨架條帶依 shipping `#ocv` pointer capture：先精確命中真條帶，再觀測同 pointerId 的
trusted down→gotcapture(#ocv)→up(#ocv、仍被capture)→lostcapture。
d 在真 mouseMoved、兩個畫格穩定後才取基線；觀測 inspector subtree mutation 與 root
身分，連等值重畫也會紅。真草稿或返回主畫布的前置沒到，直接紅，不注入私有 form。

X 的引用是原生 `panel-fill 1 / threshold` 一個正式 slot；骨架沿用該 fill 的 host2。
應顯示 1 處使用，不為 15 支角材各造一筆，也不要求 UI 另加字面「framing」。

容量案從真 flow-A 第一面出發，經進階指令建立 10、20 兩個 1960×3301 的面，正常骨架
UI 分別要求 33 支、8 guides。三個小面各15支可成功到45，不能當容量負例。
協定明確釘 main 的16 guide容量；#543 落地後須另改第三面預期為成功並重跑，
不能自動允許成功與失敗兩種結果。

瀏覽器是否實跑，以交付 raw 的 `browser.executed`、runtime probe、逐步結果、九條
checks 與 `completed` 為準。只有此腳本或 Node 22 項通過，不代表 Chromium 通過。
