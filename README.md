# 第 4 線 H4 與 18-3 的 PF6 父層契約

隔離父 `43ef9d1d5374075126d7ee70dc43af2a0adf4ba7` 與 #562 原四檔 `0a01fc5ff019729a2e6ea70a3f33c86f34740e87` 各跑未改的 18 項，均為 16 綠、2 紅。兩項的第一個錯誤完全相同。

```text
PF6_UI14_PARENT_CONTRACT_USABLE: Unexpected command surfaces
```

受影響的兩條是 `PF6_UI14_FORMAL_ACTION`、`PF6_UI14_LEGACY_HIDDEN`。前者驗正式按鈕帶入填板 ID、父層有未決變更時禁用；後者驗舊五動作的服務仍能開啟，並拒絕從偽造按鈕叫出 PF6。[隔離父及原四檔的雲端重現](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47290692545)

修正 `0a0adf380b7f452c74d0e6e948670a49936a4ef6` 只在 `openedWorkspace` 增加一條命令分支。原 C 服務列的是 placement；H4 原情境有 boundary 8、完成面 1 與填板 1。在既有 `PanelFillBuilder.fixture()` 以實際 bridge 讀得 `{"ok":true,"surfaces":[]}`。接著新增 placement 8，讀到承載面 8、邊界 8、法向與四條邊，兩種回覆均保存。[原案例](https://github.com/ZhiQiYang/geometry-axiom/blob/0a01fc5ff019729a2e6ea70a3f33c86f34740e87/tests/diagnostics/pf6_review_browser.cjs#L58) · [原生實作](https://github.com/ZhiQiYang/geometry-axiom/blob/0a01fc5ff019729a2e6ea70a3f33c86f34740e87/geometry-web/web_bridge.c#L719) · [修正差異](https://github.com/ZhiQiYang/geometry-axiom/commit/0a0adf380b7f452c74d0e6e948670a49936a4ef6)

修後原套件 18/18，撤回新增的一行並核回原 Git blob 後 16/18，還原後 18/18。令 `surfaces` 精準回覆 `ok:false`，兩條均指名 `PF6_NATIVE_SURFACES_REFUSED`；把命令名改成未註冊字串，兩條均回到原 `Unexpected command surfaces`。所有案例均無略過。另驗 `test_b183_finish_form` 21/21, `test_b183_source_return` 10/10, `test_h4_pf6_handoff` 46/46, `test_pf5_space_face` 18/18, `test_pf5_space_face_intake` 1/1、原 #552 承載面框架 2/2（含 24 個正交組合）。[具名負控制及原件](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47291368836)

修後走查首次在上述 Node 測項全部跑完後，因額外要求原生 `newid.placement == 0` 結束為紅燈。舊 UI 測具固定給 0，原生並無承載面時在此實際回覆 1。獨立補跑保存了原生 `newid`、dump、空及非空 surfaces 回覆，並驗證讀取不改場景；本次產品修正僅新增 surfaces 回覆。[原始首錯](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47291368836/job/144900315782) · [獨立原生補驗及 #552 框架覆核](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47292245579)

正式 `node:panel_fill_builder_ui` 18/18，0.177825 秒。原 importer 由 GitHub 讀取固定 run、job、artifact、checkout，輸出套件盤點、成本與原始收據三檔，規劃上限 2,000 ms。採入子提交 `11c23cc864083fcf1dc3578581aa987783b5c531`；承接時保留修正及成本的父鏈。[正式量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47291105315) · [原 importer](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47291612389) · [採入提交](https://github.com/ZhiQiYang/geometry-axiom/commit/11c23cc864083fcf1dc3578581aa987783b5c531)

H4 交接盤點涵蓋 35 套原生套件；H4-final、隔離父與原 #562 這三份清單中，各只有本套宣告引用了修改的 JS。原突變 bridge 裁判列入 tests 的 Python、C 與場景檔；架構 manifest 列入五個產品目錄。接回正式分支後仍以該分支原守門為準。[35 套交接表](https://github.com/ZhiQiYang/geometry-axiom/blob/2865f3bd13e7d3849442159b5b3894ad9009d56b/README.md) · [本次對帳](scope.json)

各資料夾保存 GitHub 原始 ZIP。manifest.json 列有官方 digest、下載後 SHA-256、長度與每個成員的 SHA-256。[完整結果](results.json) · [原生實際回覆](native-surface-contract.json)

驗證範圍為隔離來源的 Node、原生 bridge 與本套成本。實際 main、整體 CI、實機瀏覽器流程的狀態另隨正式產品分支記錄。
