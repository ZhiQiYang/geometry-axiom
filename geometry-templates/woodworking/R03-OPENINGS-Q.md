# R03 / H2：普通孔 flat-ceiling/4

H2 固定總基底：`1f0716dfaa74ca86ad607e08e6e6a1016c7284cf`。普通孔產品來源為 #503 `e53c211e7564925fd4c3fd4b785ed5613960eab3`，必修來源為 `618ba3e3b38347bbe3ec24cda1bd4f1f24d73ec5`；在分派表、L 形、R-butt 之後逐片整合。每片實際基底、T／P、雜湊與本輪原始輸出以 issue #205 H2 逐片索引為準。下方 Y1／#503 的執行紀錄均為歷史資料，不代表本輪重跑；本輪 P20550 未在 Chromium 實跑。PR #483 head `07d5c6e8572fe9ffc003e4885ccd5c7874a500aa` 只有退片紀錄，不是本片的產品依賴。此文件描述產品候選的有限契約，不修改《公理層.md》，也不是 main 的 L4 驗收紀錄。

## 輸入與有限能力

沿「物件列 → 雙擊面 → 屬性 → 面設定 → 完成面／骨架 → 面內工作 → 平釘天花骨架（普通孔）」進入 `flat-ceiling/4`。先在面輪廓建立真正的 D3 孔，再明選放置框架、固定板材版本、X 參數欄位及材料方式。每個孔的用途與適用依據不得空白；第一片最多一孔。依據最多 512 個 UTF-8 bytes，只是本次用途輸入，不代表設備荷載或施工合格。

| 用途 | 候選行為 | 拒絕條件 |
| --- | --- | --- |
| `light_recessed` 輕型崁燈 | 真孔從板材扣除；維持第二片全部角材，不加框 | 不在單一名義板內，或與任一角材有正面積交疊 |
| `large_opening` 較大開口 | 以既有完整主支為兩側承接，生成兩橫框、兩孔側框；必要副支裁切成保留原記號／板縫來源的殘段 | 主支或邊界材碰孔／框、缺完整承接、短件、過長未支撐跨距、任何原生合法性或板縫承接不合 |
| `loaded_equipment` 重量設備 | 回 `UNSUPPORTED_CAPABILITY`，沒有候選 token、沒有部分寫入 | 第一片一律拒絕；原生模型尚不能建立與驗證獨立吊筋及固定條件 |

外環必須是軸對齊矩形，面框架水平且法向 +N，整個 World 無柱樑。孔為一個軸對齊矩形且真正屬於該邊界；零孔逐支等於 `flat-ceiling/2`。不移孔、不移主支、不改板縫，不搜尋替代排法，不做 FT02 退縫、R-butt、B1 凹室或多面整批。

## 具名契約遷移：R03 普通開口用途與驗收作用域 v1

D41 已含真孔；D43 明定孔邊不是有效接縫，D44／R43 驗實際兩板接縫。研究模板的每一板邊規則不能直接當成全部普通開口的已核可公理。新版本不改 v1/v2 的無孔契約、舊規則 oracle 或既有測試。H2 的 composition api 來源綁定僅依固定基底的三行 /2 樑分派更新單一 SHA；其餘 pin 與歷史 golden 保留，詳見 oracle README。

輕孔條件依 [已核可的有限決定](https://github.com/ZhiQiYang/geometry-axiom/pull/503#issuecomment-7254325572) 執行：同一塊板內、無角材正面積交疊、無有效接縫穿過，不另補孔框；零間隙接觸可以接受，完整 World／I19／R43 仍須通過。這是限定用途的已核可政策，不宣稱可由公理唯一推出，也不代表設備施工合格。

W 層另對普通孔作明確幾何限制：輕型孔必須板內避骨；較大孔的橫框是 `secondary/3`、孔側框 `custom/4`、真正切開的記號／板縫副支殘段 `custom/5`。殘段保留原 mark/seam anchor；不得把其他副支任意改為 custom 逃過 C12/C13。完整候選仍通過 `world_revalidate`、實際木材 footprint 等值和 `pf_support_build` 的逐段承接。

獨立最大未支撐跨距檢查對所有材料區間逐段分割，以 `M − w` 為上界；窄條例外僅限寬小於角材寬且兩側真的都有木材。X 採原生有理數，沒有整數截斷或近似容差。掃描含 340 mm 接受／341 mm 拒絕的邊界；建構器有輸出但統一 oracle 的獨立 checker 判錯時，產品必須拒絕。

## API 與交易

新 `framing-template-read/4` 僅接受 `flat-ceiling/4` 的固定 policy fingerprint：

```text
48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225
```

read 回傳現行來源 `openings: [{key: "h0", rect: [...]}]`。`h0` 是本次來源位置鍵，不是跨修改的永久孔身分。preview 沿 `framing-template-generate/1`，僅完整身分 `flat-ceiling/4` 多一個必填 `openings` 陣列，各項恰為 `key/kind/classificationSource`；不收客戶端第二份 rect。零孔必須傳空陣列。來源鍵、context、revision、完整 definition fingerprint、template fingerprint 及 owner 同時綁定；來源改動後候選失效。

預覽及取消零寫入。確認沿原 `framing-template-confirm TOKEN OWNER` 一筆歷史；同一 owner 的回執／取消、外來 token、原生完整合法性和單一交易持有人規則不改。用途文字只證明這次輸入，不補足不存在的工程能力。

## 保存與舊專案

孔幾何由 D3 保存；確認後填面、宿主、網格、角材與導引線都走既有普通 World 定義。四框導引線引用實際派生孔邊 `edge-key:`，偏移是獨立尺寸來源；不以孔座標常數假裝來源鏈。切後副支沿原記號／板縫 anchor。

配方保留既有 schema，只保存固定 `/4`、既有尺寸預設與排向。`kind/classificationSource` 和本次 on/panel/X 明選均不存入配方；用途文字也不另外寫入 World。重開後再次生成要重選，不能宣稱已有持久化分類稽核鏈。載入與重建不呼叫生成器；v1/v2 配方、未知版本唯讀與錯 pin 拒絕照舊。

## Oracle、測試與真實驗證界線

`tests/diagnostics/r03_openings_q_oracle/` 保留 G 原件及既有 fixture bytes；Y1 的驗收 adapter 改為直接使用 Z2 的統一 `tests/r03_composition/api.py::evaluate`。其建構器與獨立 checker 從 issue #205 留言 7239751136 指定的 base64 原件還原，保留原 bytes 及 SHA-256。每案明設 `seam_retreat=none`、`r_butt=false`，不把 G 預設的退縫／R-butt 接受域當成本片授權。

`w_compare.py` 驗有限 W header；`tests/test_framing_openings_composition.py` 另驗真正 bridge 的逐支輸出、完整世界幾何、來源與實際板片。兩層證據分開列。既有 browser golden 必須與統一 oracle 重新逐值核對，不重寫它來配合產品。`w_withdrawals.py`、原生／HTTP 及 Node 撤回工具各在隔離來源真跑 0／1／0；編譯／載入／逾時不算預期紅。

native/HTTP 的 `tests/test_framing_openings.py` 驗逐支種類、角色、優先序、方向、矩形、長度、世界高度及實際板材孔扣面積，並驗零孔第二片等值、來源／owner／陳舊、取消、確認、復原重做、另存原生冷開及錯誤輸入。Node 的 `tests/test_framing_openings_session.js` 驗嚴格來源、payload、候選綁定、拒絕與真正 project-store pack/unpack 不升版。各自另有可攜具名撤回工具。

P20550 在 1400/390 px 透過真 UI 操作三個完整夾具、配方保存及整組交易。幾何／材料夾具用明示原生命令準備；進場從物件列真雙擊、屬性、面設定、完成面／骨架選單進入，不直接改 `oc`／`fe` 或呼叫工作區內部 `open()`。先從同一路徑選固定治具 v2、保存配方、明選框架／板材／X／材料，再按預覽與確認。`Session.preview()` 自然執行 `beginTimberPreview → transport.post → bindTimberPreview`，確認沿原 `assertTimberPreviewToken`、收據與一次歷史提交；不能用直接 fetch 取得的 token 冒充工作階段持有者。

新增 `UI_SEED_*` 檢查 v2 每支既有欄位與八頂點、預覽零寫入、同一 session/requestId/token/owner、真按鈕事件及一筆歷史。v2 原協定沒有 `priority` 欄位，種子不虛構此欄；v4 的完整優先序檢查保留。#503 建立歷史種子時，當時 World 只有 16 條 guide 容量，原大矩形種子與大孔候選共需 20 條而正確被拒；因此以 `r03q_seed_fixture.py` 從 Z2 產生另一本 3740×1000、18 支／2 guides 的 v2 種子原件，與大孔 12 guides 共存時不放寬容量。原三案 golden、53 支無孔與 58 支大孔驗收完全保留。每案完整確認、復原、重做及種子保全後，再以真 UI 復原清理該案，防止跨案例累積。之後以 `newid n` 的 `.surfaces` 建新面，逐行驗原種子保全。

前次真 Chromium 158 在 1400×1000 與 390×844 完整執行原 P2055（本次更名為 P20550）：120 通過、0 失敗、0 略過、0 未預期例外，`completed=true`；四張孔分類／預覽表原始截圖與全部命令、退出碼和原始輸出隨交付索引。候選 SVG 現階段畫外環和角材，孔座標由來源欄明示。目視 1400 截圖仍可見既有預覽表四位數長度折行；這是 #454 A 明列的獨立小片，未混入 Q 修改。P20550 的 `LAYOUT` 只驗容器寬度與控件可達，不冒稱已驗數字不折行。正式 canvas 成本不由歷史局部執行代填。

前次紀錄中的既有 P205／P2052 真 Chromium 分別 25／28 項全過，包含原下載 `.gcanvas` 在全新服務與 Chrome profile 冷開且零重新搜尋。這不能代替普通孔 `/4` 的完整 `.gcanvas` 冷開；Q 該項、實體觸控、Windows 及設備施工能力仍未驗。

## 套用端次序與衍生檔

先套 T 並保留具名預期紅原始輸出，再套 P，編譯 bridge、跑新舊測試與具名撤回。T/P 解碼 bytes、sha256、完整命令和 exit code 以 issue #205 實作索引為準。新增 native suites 是 `py:test_framing_openings`、`py:test_framing_openings_composition`、`node:framing_openings_session`，片段仍為 `pending-ci-census`；worker 用 `Native suite measurement` 及 `native_registry.py --import-suite` 真實導入計數／成本。P20550 也保留未量測宣告；歷史局部 120 項不手寫成正式 census 或成本。

實際核對 P2052 的 `driver-identity` 及既有官方 artifact 的 `manifest.driver_sha256`，兩者均為 `6e147dfd2cbd1edbbccf303395a056304e0ce8ccb09e3a2fbfaf815cea7e6b13`。本片修改的 recipes/session/workspace、H bridge 與 transport 不在該 driver 的來源身分閉包，不能推定舊成本失效；原成本保留，worker 仍須跑 P2052 真回歸。這訂正設計交付時過度預告「P2052 成本需重測」的說法。若之後合流真的改動 driver 閉包、派發或具名腳本，才依原守門重量測 P2052，絕不手改 hash。

P20550 新片段由 `stage-module` 產生，`assertions: 0 / cost: null` 明示尚未量測；套用端以 `Canvas section measurement` 真跑後用 `canvas_registry.js import-cost` 導入官方原件，不可直接改成手算數字。正式全段驗收前仍須跑實際兩寬 UI 及既有斷言。所有操作細節依 `tests/FRAGMENTED-REGISTRIES.md`，不改封存 golden、既有斷言或時限。Mutation evidence、架構正式掃描收據與其他受來源變更影響的衍生檔由原 producer 重產，這份候選不附偽造收據。

H2 合流順序為分派表 → #477（凹室／L 形）→ #478（R-butt）→ 本片 Q → 單柱 → 多面整批，每個前綴各跑自己的新舊回歸。普通孔 T/P 基於前片真實樹產生，不以整檔覆蓋前兩片產品。共同接點是 framing recipes/session/workspace/bridge/transport 與面內選單，不能以整檔覆蓋處理衝突。read 協定與模板版本不能只按數字相等分派：#477 的 `/3`、Q 的 `/4`，以及 #478 的 `framing-template-read/2` 加 `flat-ceiling-rbutt/1` 要依完整 tuple 對照；並保留邊界值讀取與儲存區的生命期。

合流後須補：各版本零孔與既有輸出的逐支同一性；普通孔與 L／凹室、R-butt、需 FT02 退縫的交叉案例仍依各版本明定範圍拒絕；拒絕零寫入及不留下租約；模式切換不重用其他版本的 source/read/token；混合配方保存、未知版本唯讀、錯 pin 拒絕、取消／確認／復原重做／冷開不搜尋；P2052／兩張 PR 各自 UI／P20550 在1400與390寬依真入口串接。新的組合生成政策若未授權，不因三片共存就開啟。只有真實改動 driver 閉包時重量測既有成本；新段與正式證據仍走原 producer。多孔、非矩形孔與設備吊筋是後續片。

## 歷史 #503 段落身分更正（2026-11-29）

本 PR 的普通孔 module 改名為 `P20550`，讓 `P2055` 專屬 #504 的派生宿主 driver。上述前次 Chromium 120 項紀錄原來以 `P2055` 印出；歷史 log 不改寫，也不因改名宣稱重新執行。當前 source 僅更換段 ID／檔名／前綴與排除 pin，原斷言、15000 ms、8 次重試與 golden 不變。新 run 使用 `GEOMETRY_CANVAS_MODULE_ONLY=1 GEOMETRY_CANVAS_MODULE=P20550`，再以 `node tests/diagnostics/r03q_section_identity.cjs . 原始stdout路徑` 核對完整120項具名順序。此 census 是局部原始輸出檢查，不替代正式 Canvas section measurement 收據與成本。

歷史 #503 身分更正後的紀錄另有一輪真 Chromium 158.0.8127.0：P20550 的 1400／390 全部 120 項通過、0 失敗、0 略過；`sectionOrder=["P20550"]`、`sections={"P20550":120}`，完整具名順序由上述裁判核對。原始命令與輸出保留在本次交付包 `503-module-final/`；前次四張截圖、P205／P2052 舊紀錄仍屬歷史原件，不混稱本次重跑。
