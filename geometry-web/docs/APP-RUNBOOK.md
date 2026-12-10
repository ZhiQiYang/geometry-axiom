# App 操作手冊：回報收件匣與開啟／重啟的版本紀律

> 2026-12-04 自 `AGENTS.md` 原文搬出（按需閱讀，不再常駐於每次工作階段）。

## 使用者回報收件匣(GEO-183)

### 開啟與重啟應用的版本紀律（GEO-231）

使用者要求「開啟應用」時，以 `geometry-web/start.ps1` 為一般入口。
已有服務不可只看網址能連線就沿用；先跑
`python geometry-web/runtime_version.py --probe <port>`，成功才可宣稱為目前版本。
404、指紋不符、不同 repository 或 `fresh:false` 都不能當成功。
固定 `X-Geometry-Release` 是能力名稱，不是目前程式版本。

需要重啟時先保全目前專案與核心 `dump`；只停止目標 port 的服務及其子 bridge，
驗證或重編目前核心後啟動，載回場景並逐字核對 dump，再驗 `/runtime` 與實際畫面。
不得把使用者在用的服務當測試服務重置。完整 `.gcanvas` 的附圖及草稿不可用 `.scene`
備份冒充；保留瀏覽器分頁與既有專案恢復資料，不能擅清瀏覽器儲存。

使用者測 geometry-web 時用 F8 / 右下「回報」鈕 / Shift+F8 當場留回報,程式錯誤也會自動存一筆。
每筆在 repo 的 `feedback/<id>/`(不進 git):說明、指到的 DOM 元素、畫面狀態、回報前的操作黑盒子、
當下世界 `world.scene`、畫面快照 `page.html`、選填截圖。

- 使用者提到「回報」「剛剛測的」「F-2026…」、或開工時,**先跑**
  `python geometry-web/feedback_cli.py list`,再 `show <id>`;不要先請使用者重新描述。
- 元素字串(例如 `button#btnUndo`、`[data-fi-tab="guide"]`)對照 `geometry-web/docs/DOM-CONTRACT.md` 找功能,
  操作序列裡的 `api` 指令對照 `公理層.md` 判斷是不是條文要求的拒絕。
- 重現:`replay <id>` 用 core.exe 載回當下世界並列出改世界的指令;`page.html` 可直接用瀏覽器開來看畫面。
- 修完用 `close <id> "已修 <commit>"`;判定是條文要求的行為用 `--status wontfix` 並寫出條號。
  **不要刪回報資料夾**——那是使用者的原始紀錄。
- 回報只是線索,不是規格:使用者說「應該要能…」而條文不允許時,照 SSOT 紀律回報矛盾,不得直接改行為。
