# 390 px 的來源面檢查器與兩個裁切走查

#560 的正式 canvas 2/2 在 P5191 通過桌面 15 項後，選到手機的面 1，卻等不到檢查器分頁。完整分片已通過 5,754 項、沒有意外瀏覽器例外。P128 與 P1284 的 381 與 36 項已跑完。[首次正式日誌](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47082206356/job/144170184847) · [完整原始分片 ZIP](raw/47082206356/canvas-shard-2.zip)

## 同一原測具在兩個固定提交的結果

| 產品 | P5191 來源面到採購 | P5341 刪除、新增後重開 |
|---|---|---|
| #545 的 `a6a756a4acd1080452772220d64401f239f8d7d5` | 37/37，[390 px](comparison/g2-member-P5191/390-tabs-ready.png) | 33/33，[390 px](comparison/g2-member-P5341/390-tabs-ready.png) |
| #560 的 `2642119cae13c3ee5d7cbb33cac9d5b9054c41f9` | 桌面 15 項後，390 px 逾時。[原畫面](comparison/train-P5191/390-original-timeout.png) · [實際輸入與位置](comparison/train-P5191/observations.json) | 桌面 16 項後，390 px 逾時。[原畫面](comparison/train-P5341/390-original-timeout.png) · [實際輸入與位置](comparison/train-P5341/observations.json) |

原按鈕是 44×44，初始 x=458–502，工具列可視寬 248 px、內容寬 416 px。兩個原案例轉紅後，另試真水平滾輪。scrollLeft 由 0 變為 168，按鈕移至 x=290–334，正中心命中，可信點擊令分頁寬度變成 319 px。面保持 #1，連線就緒。兩個紅燈仍按原結果記錄。[P5191 橫捲](comparison/train-P5191/390-diagnostic-after-wheel.png) · [P5191 點擊](comparison/train-P5191/390-diagnostic-after-trusted-click.png) · [P5341 點擊](comparison/train-P5341/390-diagnostic-after-trusted-click.png) · [原四格工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47089323152)

## 操作依據

- 18-3 原索引的 E2E-11 明確要求檔案群首次可點。已實作的手機版面將檔案群排前，歷史與面板控制保留原橫向捲動列。既有 390 px 走查對同一檢查器先送實際水平滾輪，再核對指標命中與可信點擊。[原索引](https://github.com/ZhiQiYang/geometry-axiom/issues/386#issuecomment-7333964872) · [版面規定](https://github.com/ZhiQiYang/geometry-axiom/blob/1c081d80ae1a448766acf5952c709af2f28ef639/geometry-web/workspace-height.css#L347-L356) · [既有實際操作](https://github.com/ZhiQiYang/geometry-axiom/blob/1c081d80ae1a448766acf5952c709af2f28ef639/tests/diagnostics/b183/scripts/walk_flow.js#L65-L86)
- U1 要求兩寬從既有面內入口，以真生成的角材走到料單、裁切、採購匯出及重開。G2 要求兩寬以真 CDP 操作完成刪除與新增後的重開。兩個原驗收都保留實際資料、按鈕與後續判準。[U1 原需求](https://github.com/ZhiQiYang/geometry-axiom/issues/519) · [G2 原設計](https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7320541865) · [G2 原交付](https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7320759713)

每份原 ZIP 及每一個內檔的 SHA-256 均在清單中，截圖與 JSON 各取自對應 ZIP。[原件索引](index.json)

## 正式量測與撤回

- P5191 的原步序與計數 37 保留，正式量測 20785.621868 ms。撤回工具列的真 wheel，命中中心守門轉紅；恢復後原段再次通過，退出碼依序 0、1、0。[正式量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47092841451) · [修後 390 px](replay/P5191/fixed/390.png) · [撤回 390 px](replay/P5191/withdraw-wheel/390.png) · [還原 390 px](replay/P5191/restore/390.png)
- P5341 的原步序與計數 33 保留，正式量測 19312.39858 ms。撤回工具列的真 wheel，命中中心守門轉紅；恢復後原段再次通過，退出碼依序 0、1、0。[正式量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47092858002) · [修後 390 px](replay/P5341/fixed/390.png) · [撤回 390 px](replay/P5341/withdraw-wheel/390.png) · [還原 390 px](replay/P5341/restore/390.png)

首次候選的事件陣列使用動態索引，原來源裁判拒絕兩段。修正提交 `e7203d0622b8b8c1b5cb1c20902b322e97f33718` 保留同一鈕的 pointerdown、pointerup、click 及各自 isTrusted 檢查，並以靜態序列比對。原 importer 對六份輸出重新採入，採入提交為 `48b9d1643ad59f71190046c9dc61cb3ef03db50b`。[兩段原 CLI 採入](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47094244787) · [真實閉包](source-closures.txt) · [原登錄核驗](official-import.json)

前一次正式來源拒收只到閉包檢查。另一輪診斷已跑過修後兩段基線，隨後的報表讀取把成功時省略的 fatal 欄當成必要欄位。修正該診斷後在同一產品提交重跑，保留前次結果。[P5191 來源拒收](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47091766352) · [P5341 來源拒收](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47091777256) · [第一輪診斷輸出](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47092972888) · [完整 0/1/0 重播](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47094357815)

以上為候選 Chromium 桌面與手機視窗。實體手機及合併後 main 須另行驗收。
