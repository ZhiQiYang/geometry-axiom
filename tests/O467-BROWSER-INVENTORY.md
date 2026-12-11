# O467 / O1 v3：browser 定義與待跑範圍

原 O1 基底 `48d5f3887e8cb8d222307db62dbdea287fda8442`；J3 整合基底為
`bbaf1df5abb66883f0e6b9417423b2a451290974`。19 個片段的 source bytes/SHA、
唯一 anchor 與 JS syntax 可在本機驗。未在 Chromium 實跑，沒有 browser killed 或 L4 宣稱。
未改任何 golden、段計數、預期斷言或時限；source pin 仍精確比對完整 bytes。

J3 已核對兩基底間所有五個目標檔的完整差異，實際只有
`framing-template-workspace.js` 的已合併樑／沿用鋪排整合，以及
`workspace-height.css` 的窄螢幕回報鈕專道有差異。13 個定義重綁當前來源／撤回來源
的精確 hash。`O467_R03_SOURCE_PRESELECTED` 的 before／after 同時保留 W7 新增的
`obstacles:''`；唯一語義變異仍是 `on:''` 變成 `on:'1'`，不刪障礙選擇欄。
其餘錨點、全部 case／assertions／meaning／legacyPlan 原樣保留。
`test_browser_definitions_preserve_original_r16_and_exact_current_sources` 逐欄核對
原 13 個 R16 定義，再逐片核全部 19 個來源與撤回 pin；不以重新算 hash 取代瀏覽器實跑。
原13個R16定義取自`tests/diagnostics/r16_height_mutations.py:63`，仍是P1231完整矩陣；追加3個高度錯誤。
#448新增固定高度／控件專道與既有R11、R03等合流，不推論每個排版宣告已有獨立突變。
整疊（列車三＋列車四段一～五之一）合流：段三改了 `framing-template-workspace.js` 的結果表（`<td data-ft-length>`），段五之一把 `emptySources` 改成吃 session；兩個 R03 片段原錨點已不存在，改綁到同一位置的現行文字，唯一語義變異不變（`m.length`→`m.A`；`on:''`→`on:'1'`）。段三改了 `workspace-height*.css` 與 `panel-fill-workspace.css`，16 個片段只依內容重算 before/after 的 bytes 與 sha256；changes 以外欄位不動。瀏覽器實跑未查證。

| ID | 原 O1 基底目標行 | 原裁判 | 類型 |
|---|---|---|---|
| O467_PF4A_LABEL_COLUMN_95 | `geometry-web/panel-fill-workspace.css:25` | P1284 / `PF4A_DISPLAY_390_1400` | 既有完整段計畫，待真Chromium |
| O467_R03_PREVIEW_LENGTH_FROM_A | `geometry-web/framing-template-workspace.js:37` | P2052 / `PREVIEW_TABLE` | 既有完整段計畫，待真Chromium |
| O467_R03_SOURCE_PRESELECTED | `geometry-web/framing-template-workspace.js:8` | P2052 / `SOURCES_BLANK` | 既有完整段計畫，待真Chromium |
| O467_R16_NORMAL_200PX | `geometry-web/workspace-height.css:21` | P1231 / `R123H_HEIGHT` | 原P1231 runner可執行，待真Chromium |
| O467_R16_RESIZE_FREEZES_HEIGHT | `geometry-web/workspace-height.js:75` | P1231 / `R123H_HEIGHT` | 原P1231 runner可執行，待真Chromium |
| O467_R16_SPACE_QUARTER_HEIGHT | `geometry-web/workspace-height.css:193` | P1231 / `R123H_HEIGHT` | 原P1231 runner可執行，待真Chromium |
| R123H_DOCK_BACK_OVER_CANVAS | `geometry-web/workspace-height.css:76` | P1231 / `R123H_UNOBSCURED` | 原P1231 runner可執行，待真Chromium |
| R123H_MOBILE_AT_768 | `geometry-web/workspace-height.css:9` | P1231 / `R123H_HEIGHT` | 原P1231 runner可執行，待真Chromium |
| R123H_RESTORE_GRID_340PX | `geometry-web/workspace-height-dialogs.css:32` | P1231 / `R123H_HEIGHT` | 原P1231 runner可執行，待真Chromium |
| R123H_RESTORE_SIDEBAR_DOCK_OCCLUSION | `geometry-web/workspace-height.css:59` | P1231 / `R123H_ENTRY_CONTROL_REACH` | 原P1231 runner可執行，待真Chromium |
| R123H_RESTORE_STATUSBAR_BREAKPOINT_GAP | `geometry-web/workspace-height.css:25` | P1231 / `R123H_STATUSBAR_CONTAINS_COMMAND` | 原P1231 runner可執行，待真Chromium |
| R123H_VISUAL_VIEWPORT_DENOMINATOR | `geometry-web/workspace-height.js:55` | P1231 / `R123H_DENOMINATOR` | 原P1231 runner可執行，待真Chromium |
| R123H_WITHDRAW_320_LESSON_CLIP | `geometry-web/workspace-height.css:448` | P1231 / `R123H_320_LESSON_CLIP` | 原P1231 runner可執行，待真Chromium |
| R123H_WITHDRAW_DOCK_WHEEL_OWNER | `geometry-web/workspace-height.js:19` | P1231 / `R123H_DOCK_SCROLL` | 原P1231 runner可執行，待真Chromium |
| R123H_WITHDRAW_FACE_GUIDANCE_INTRINSIC_WIDTH | `geometry-web/workspace-height.css:253` | P1231 / `R123H_CONTROLS` | 原P1231 runner可執行，待真Chromium |
| R123H_WITHDRAW_FACE_TOOL_END_GUTTER | `geometry-web/workspace-height.css:246` | P1231 / `R123H_CONTROLS` | 原P1231 runner可執行，待真Chromium |
| R123H_WITHDRAW_LENGTH_PAINT | `geometry-web/workspace-height.css:182` | P1231 / `R123H_LENGTH_DISPLAY` | 原P1231 runner可執行，待真Chromium |
| R123H_WITHDRAW_MODEL_HEIGHT | `geometry-web/workspace-height-dialogs.css:91` | P1231 / `R123H_HEIGHT` | 原P1231 runner可執行，待真Chromium |
| R123H_WITHDRAW_THREE_VIEW_SCROLL_CLEARANCE | `geometry-web/workspace-height.css:236` | P1231 / `R123H_CONTROLS` | 原P1231 runner可執行，待真Chromium |

## 執行界線

預檢：`python -B tests/diagnostics/o467_browser_mutations.py --preflight`。

R16完整0/1/0：在提交T+P且乾淨的測試分支，用原CI編好的bridge/model-base：
`python -B tests/diagnostics/o467_browser_mutations.py --repo . --bridge <bridge> --model-base <model-base> --output-dir <repo外新目錄>`。
沿原runner的900秒上限、原P1231完整結果、原具名失敗、exact restore、進程清理；本片不修改workflow。

另3片沒有generic per-case結果契約，故只交精確來源替換與原完整段裁判計畫：
- PF4A：`GEOMETRY_PANEL_FILL_ONLY=1`，原P1284之`PF4A_DISPLAY_390_1400`可讀性／命中斷言，完整同scope golden不變。
- R03兩片：`GEOMETRY_FRAMING_JIG_ONLY=1`，原P2052完整28項，分別須紅在`PREVIEW_TABLE`與`SOURCES_BLANK`。

套用端須在隔離且確定來源的server/profile做原baseline→一個source替換→還原原bytes，三輪使用同一未改的原scope。保存原stdout/stderr、畫面、完整計數、失敗具名、清理結果及三輪0/1/0；進場錯誤不算kill。若原計畫未命中，回報survived並補裁判，不能改golden消除差異。
沒有新增canvas段、沒有成本手填，也不把3個計畫當成已自動接入原browser receipt格式。
