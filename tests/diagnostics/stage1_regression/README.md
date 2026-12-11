# 階段一補核：原生部分

對應 issue #548 工作包 18-7 的 (a)、(b)、(c) 與容量。產品基準是
`16f64b652bf9100c8db1d563dbba5b1c7f42a459`。兩個 scene 是 PR #547 head
`4041ccc0acd9faa7098c3592dea526204c8edc15` 中 flow-A 另存檔的 `world.scene`
原始 bytes；`tests/fixtures/stage1_regression/source.json` 列出 archive／state／scene
雜湊。逐一核對 archive member 與原 `state.json.scene` 後擷取，沒有用舊 33／53 支夾具代替 15 支案例。

| 入口核對 | 原生可證明的範圍 |
| --- | --- |
| R187A | 冷開 flow-A 後確認 15 支；一次 undo 回到 0 支、一次 redo 回到 15 支。dump、定義雜湊、配號讀值逐一回到原狀。每步 revision 加一，再耗盡原生 undo／redo 堆疊，核對只有 load 與 confirm 兩筆紀錄。 |
| R187B | 宿主 2 的原生有效區域是 `[320,320]` 到 `[2280,1480]`，實際尺寸 1960×1160 mm。objects 卡片 bbox 等於 surfaces components 的範圍，讀取不改 World／revision／配號。 |
| R187C | X 卡 1 欄 1 的值是 8/1 mm，唯一直接使用處是 fill 1 的 threshold。其 canvasTargets 是 boundary 1 與 host 2，15 支真 timber references 全部位於 host 2。正確計數為 1 處，不把 15 支角材膨脹成 15 或 16 處使用。 |
| R187CAP | #543 已落地（guide 容量 16→128）。首面 15 支／3 guides，另加 1960×3301 面後總計 48 支／11 guides；同樣第三面另需 8 guides，現在預覽必須成功且零寫入，確認恰好一步 history，總計 81 支／19 guides，undo／redo 逐一回到原狀。先核對該第三面在空餘容量下能單獨成功預覽。 |

R187CAP 是明示的 19-guide 工作量。#543 落地前它以 CAPACITY 拒絕；列車三（#584 已含 #543）
依本設計改成預期成功，不放寬為「成功或拒絕都算過」。對應的負控制改為撤回 #543
（`GEO_GUIDE_CAPACITY` 改回 16），該測試必須在 `R187_PREVIEW_ACCEPTED` 失敗。這裡不改核心容量。

R33 要求使用清單由真實引用反推；本案例的骨架經 `X → fill 1 → host 2 → 15 timbers`
使用 X，沒有另外一個保存的「framing X 槽」。本測試同時核對 typed owner、欄位、targets
與真正的 timber references；只核 `count > 0` 不足以通過。

## 執行

先用原 `tests/binaries.py` 建立及核驗 fresh bridge，再從 repo 根目錄執行：

```sh
GEOMETRY_TEST_BRIDGE=/tmp/your-registry/bridge python3 tests/_unittest_runner.py tests/test_stage1_regression_native.py --json-out /tmp/stage1-result.json --log /tmp/stage1.log
```

如要保存完整原生指令、請求與回覆，設 `GEOMETRY_STAGE1_NATIVE_RECEIPTS` 為獨立輸出目錄；
檔案使用無損 xz 壓縮，含 fixture 與 binary 身分，不由摘要反造回覆。
新 suite 由原 initializer 產生。正式 CI 量得 4 個父測例，宣告、成本及原件已由官方 importer 採入。[量測原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/46917977062)

## 產品負控制

只在自己的隔離 checkout 執行，`--build-root` 應指到暫存目錄：

```sh
python3 tests/diagnostics/stage1_regression/negative_controls.py --baseline-bridge /tmp/your-registry/bridge --build-root /tmp/stage1-mutants --out /tmp/stage1-controls
```

`CC` 必須與 baseline 的原官方 build 相同。四個撤回分別移除 confirm history、將 host bbox
讀值留為零、略過 threshold 使用處、在 capacity 拒絕時錯記一筆 history。每個都保存 before／after
原始片段與來源 SHA，透過未修改的 `binaries.py` 新編產品，再以相同完整入口跑具名 assertion red，
最後恢復原始 bytes、核驗原 binary freshness 並重跑完整入口 green。未改寫回覆或放寬斷言；
這些是本片診斷原件，不冒充正式 mutation evidence 採入。

真 Chromium 的卡片／檢查器文字、實際點擊、DraftGate 與前端歷史計數不由此原生入口宣稱通過，
須由獨立 `walk_regression.js` 走查的原始輸出判定。
