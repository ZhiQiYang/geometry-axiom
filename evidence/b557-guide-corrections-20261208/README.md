# #557 卡 01／05：正式導覽修正與補走狀態

2026-12-08（台北）。採入基底 `a30347f5574a3a58c2b32169ba0287dc06c0a504`；指定分支 `codex/line2-18-9-records-20261202`。產品核對 main 為 `16f64b652bf9100c8db1d563dbba5b1c7f42a459`，兩者的產品目錄及公理相同。

**本包為 L2 文件修正；四組真 App 重走仍未查證，沒有新增 L4／L5。終審交雲端 Claude，本作者不自批可合併。**

## 修正與依據

採入 [修正附件 7434551065](https://github.com/ZhiQiYang/geometry-axiom/pull/557#issuecomment-7434551065) 的兩卡內容，處理 [B557-01／B557-02](https://github.com/ZhiQiYang/geometry-axiom/pull/557#issuecomment-7493563584)，另校正已知缺口的版本界線。附件內無關的 #543 帳本 head 更新沒有帶入。

| 阻擋 | 正式導覽改動 |
|---|---|
| B557-01 | 卡 01 第 5 步補「返回面設定 → ← 物件畫布 → 三視圖」。390 px 點料後再展開頂列「檢查器」，讀可見的「角材 N」。53 支、明選來源及取消零寫入要求保留。 |
| B557-02 | 卡 05 第 3 步明列三筆原生變更：鋪排、派生宿主、來源主格；各有比較表，另有「主格 #1」有效值表，共四張。主支偏好在有效值表由「不存在」變「沿 u」。這個前置已有完成面，本候選沒有完成面變更表。 |

公理先 CRLF→LF 後，I8 為 LF 1279–1294、I8a 為 LF 1295–1327。I8a LF 1297 要求列完整影響集合的來源、舊／新定義或有效值，沒有要求每個候選都有固定四種變更。沒有改產品迎合錯誤預期，也沒有放寬表數、時限、既有測試或 byte pin。

主要缺口表的 15 列均補原件受測版本／來源，分開 main 已採入的接線、#547 在 1960×1160／15 支的限定雙寬證據，以及尚未重驗範圍。不能把 15 支代證卡 01 的 53 支或第一片的 33 支。卡 02／03 只改版本說明；其他卡操作步驟不變。

## 原失敗原件保全

`evidence/l5-guide-check-20261128/` 的 **42 份檔案全部不改**，包括 README、walk.cjs、輸入與截圖。逐檔 Git blob 核對見 [static-checks.log](static-checks.log) 與 [artifact-inventory.json](artifact-inventory.json)。原正式導覽 bytes 仍在 parent `a30347f5574a3a58c2b32169ba0287dc06c0a504`；現行 docs 採修正文案。

原受測版本 `48d5f3887e8cb8d222307db62dbdea287fda8442` 的兩卡／兩寬皆 exit 1：[原 README](../l5-guide-check-20261128/README.md)保留卡 01 缺返回物件畫布而逾時、卡 05 沒有完成面變更表的原始紀錄。T56 窄版檢查器補驗仍依它自己的版本記錄，沒有改成本輪重跑。

## 本輪執行結果：前置成功，瀏覽器受阻

正式 `start_local.py --build-only` 成功建出 core、bridge、model-base。專用服務與四組腳本在同一個程序樹執行，各組官方 `runtime_version.py --probe 18757` 均 exit 0 且 `fresh:true`，隨後都停在 Chromium 啟動；**尚未開 App、未點新專案或開啟原件**。

| 卡／目標尺寸 | 結果 | 原始輸出 |
|---|---|---|
| 01／1400×900 | browser 階段 `not_completed`、exit 2 | [stdout](raw/01-1400-corrected/stdout.log)／[stderr](raw/01-1400-corrected/stderr.log)／[result](raw/01-1400-corrected/result.json) |
| 01／390×844 | browser 階段 `not_completed`、exit 2 | [stdout](raw/01-390-corrected/stdout.log)／[stderr](raw/01-390-corrected/stderr.log)／[result](raw/01-390-corrected/result.json) |
| 05／1400×900 | browser 階段 `not_completed`、exit 2 | [stdout](raw/05-1400-corrected/stdout.log)／[stderr](raw/05-1400-corrected/stderr.log)／[result](raw/05-1400-corrected/result.json) |
| 05／390×844 | browser 階段 `not_completed`、exit 2 | [stdout](raw/05-390-corrected/stdout.log)／[stderr](raw/05-390-corrected/stderr.log)／[result](raw/05-390-corrected/result.json) |

各目錄另含官方 probe 原始 `runtime.stdout`／`runtime.stderr`。瀏覽器錯誤是：

```text
/usr/bin/chromium: 153: exec: /usr/lib/chromium/chromium: not found
<process did exit: exitCode=127, signal=null>
```

這是環境前置阻擋，不是產品斷言失敗，不能算紅→綠。本輪 App 截圖與成功輸出未產生、未查證；舊導覽對照模式也未在本輪進入 App。

[environment/](environment/) 保存這次正式建置、服務啟停與逐組啟動的原始輸出；`launch-local.py` 是實際執行的本環境程序編排原件，保留當時的絕對路徑。只停止本次啟動的服務程序，沒有停止使用者服務。

四組原始輸出使用的腳本原件另存為 [environment/recheck-attempted.cjs](environment/recheck-attempted.cjs)（SHA-256 `0a9539b71542d0e5382d15687e8fe7383ed921e9d1df010593cdea89de6ec8a4`）。交付前 QA 發現它的卡 05 前置守門誤用 `fill-grid` 行名；現行 [recheck.cjs](recheck.cjs) 已依真正的 `grid G on P from-fill F` dump 語法修正，防止漏擋已存在來源主格的前置。四組都在到達此判斷前受阻，輸出沒有重寫；修正後腳本只做語法檢查，App 執行仍未查證。

## 同前置重走方法（需要維護方）

使用可啟動 Chromium 的非 root Linux 環境與此分支 checkout，先啟動專用、可丟棄的服務；勿指向使用中的 App：

```sh
python3 geometry-web/start_local.py --port 18757
```

另一終端指定實際可用 Chromium 與全新輸出目錄，依序執行：

```sh
export APP_URL=http://127.0.0.1:18757/
export CHROME=/absolute/path/to/chromium
export OUT=/absolute/path/to/new-evidence-directory
node evidence/b557-guide-corrections-20261208/recheck.cjs 01 1400 --original-guide
node evidence/b557-guide-corrections-20261208/recheck.cjs 01 390 --original-guide
node evidence/b557-guide-corrections-20261208/recheck.cjs 05 1400 --original-guide
node evidence/b557-guide-corrections-20261208/recheck.cjs 05 390 --original-guide
node evidence/b557-guide-corrections-20261208/recheck.cjs 01 1400
node evidence/b557-guide-corrections-20261208/recheck.cjs 01 390
node evidence/b557-guide-corrections-20261208/recheck.cjs 05 1400
node evidence/b557-guide-corrections-20261208/recheck.cjs 05 390
```

Playwright 沿既有測具的 Node module 解析方式安裝或用 `NODE_PATH` 指定；外部執行腳本時用 `GEOMETRY_REPO_ROOT` 指向 checkout。每組先官方 probe，再建立獨立 browser/context，真點「檔案 → 新專案」核對空白，最後固定開啟原 `inputs/01.gcanvas` 或 `05.gcanvas`。不讀 `OUT/inputs` 的替代檔、不手造封裝；已有輸出目錄就拒絕覆寫。

`--original-guide` 保留舊缺步／錯表期待；預設模式修正這兩項，保留 53 支、精確四個表題、三筆原生變更、取消 dump 不變、同主格確認／復原／重做、真指標命中與窄版可見性。操作 timeout 沿用 5500 ms，候選等待沿用 15000 ms。這支額外走查不取代既有 suite 或 CI 守門。

請維護方補同版舊路徑紅／修正路徑綠、四組畫面與原始輸出，再由雲端 Claude 對當時完整 head／main 終審。CI 綠燈不能代替四組走查。

## 層級與完整性

文件差異與 `node --check recheck.cjs` 已親查，原始命令輸出見 [static-checks.log](static-checks.log)。[artifact-inventory.json](artifact-inventory.json) 由工具讀真實檔案計算 bytes／SHA-256；它是來源與原件保全清單，不是成功測試收據。

L0：兩阻擋與待補證據已記錄。L1：沒有新條文／決策。L2：本修正在 #557 待審。L3：未合入 main。L4：本輪沒有新增。L5：沒有使用者驗收。推送只限指定分支；不合併、不刪分支、不自批可合併。
