# #563 與 #560 的派生角材入口

從面 1 的直屬範圍 0 筆，點「面 1 的鋪排承載面上有 15 支角材 · 前往角材」。修正後會到來源範圍並顯示原先同一批 15 個正式身分，使用者仍可切回直屬 0 筆。

隔離候選以 #563 的 [5217840b](https://github.com/ZhiQiYang/geometry-axiom/commit/5217840bbf8ab3efab2ebfd6245637bfaee55479) 及[兩條 VM 保護](https://github.com/ZhiQiYang/geometry-axiom/commit/ab4517f8f80db5f0160969afcfa9d62783c7d774) 為父，將 [#560 的明確派生入口修正](https://github.com/ZhiQiYang/geometry-axiom/commit/a9b19e7239b7da56f73d69f2b71588d833acb49e) 接到 H3 的對應分支。此次[產品差異](https://github.com/ZhiQiYang/geometry-axiom/commit/9131f52caab5b374b4187eceea3f2ccd589073cb)只改一個 JS 檔。[撤回](https://github.com/ZhiQiYang/geometry-axiom/commit/32e85cdde088d724b4a5efa34d4e72466707c8d0)還原父提交的完整 Git tree。 [精確樹與 blob](product.json)

每一格分別冷開 #547 的兩個原專案副本，使用同一個已核版本的新建私人原生服務。flow-B 逐一對照 15 個唯讀骨架身分、來源料單身分及承載面 2，選直屬 0 筆後用 Chromium 真點派生入口，再切回直屬。flow-A 在來源與骨架都空時真點設定並放置，確認打開空角材分頁。兩種流程各自核對原生場景與歷史。390 像素寬時亦實際開啟左右抽屜。

| 視窗 | 階段 | flow-B 派生入口 | flow-A 空面 | 原件 |
|---|---|---|---|---|
| 390×844 | 修前 | surface／0，6/7 | 3/3 | [派生原始 JSON](evidence/before-390/flow-B/result.json) · [點後畫面](evidence/before-390/flow-B/screens/03-after-derived-link.png) · [空面原始 JSON](evidence/before-390/flow-A/result.json) · [空面入口](evidence/before-390/flow-A/screens/empty-01-left-placement-action.png) · [原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473519623/artifacts/15912892791) |
| 390×844 | 修正 | source／15，7/7 | 3/3 | [派生原始 JSON](evidence/after-390/flow-B/result.json) · [點後畫面](evidence/after-390/flow-B/screens/03-after-derived-link.png) · [空面原始 JSON](evidence/after-390/flow-A/result.json) · [空面入口](evidence/after-390/flow-A/screens/empty-01-left-placement-action.png) · [原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473519623/artifacts/15913036462) |
| 390×844 | 撤回 | surface／0，6/7 | 3/3 | [派生原始 JSON](evidence/withdrawn-390/flow-B/result.json) · [點後畫面](evidence/withdrawn-390/flow-B/screens/03-after-derived-link.png) · [空面原始 JSON](evidence/withdrawn-390/flow-A/result.json) · [空面入口](evidence/withdrawn-390/flow-A/screens/empty-01-left-placement-action.png) · [原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473519623/artifacts/15913340511) |
| 1400×900 | 修前 | surface／0，6/7 | 3/3 | [派生原始 JSON](evidence/before-1400/flow-B/result.json) · [點後畫面](evidence/before-1400/flow-B/screens/03-after-derived-link.png) · [空面原始 JSON](evidence/before-1400/flow-A/result.json) · [空面入口](evidence/before-1400/flow-A/screens/empty-01-left-placement-action.png) · [原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473519623/artifacts/15912194096) |
| 1400×900 | 修正 | source／15，7/7 | 3/3 | [派生原始 JSON](evidence/after-1400/flow-B/result.json) · [點後畫面](evidence/after-1400/flow-B/screens/03-after-derived-link.png) · [空面原始 JSON](evidence/after-1400/flow-A/result.json) · [空面入口](evidence/after-1400/flow-A/screens/empty-01-left-placement-action.png) · [原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473519623/artifacts/15913067266) |
| 1400×900 | 撤回 | surface／0，6/7 | 3/3 | [派生原始 JSON](evidence/withdrawn-1400/flow-B/result.json) · [點後畫面](evidence/withdrawn-1400/flow-B/screens/03-after-derived-link.png) · [空面原始 JSON](evidence/withdrawn-1400/flow-A/result.json) · [空面入口](evidence/withdrawn-1400/flow-A/screens/empty-01-left-placement-action.png) · [原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473519623/artifacts/15912977456) |

修前與撤回在兩寬都只紅 `V533_09_DIRECT_SCOPE_DERIVED_LINK_REACHES_15`。每組的原始 JSON、截圖、私人服務的版本檢查與 SHA-256 對照皆可從[逐筆索引](index.json)核對。此走查涵蓋桌面 Chromium 的兩個視窗大小。空間工作區更新與重建、跨瀏覽器行為及整體成本另由原套件檢查。
