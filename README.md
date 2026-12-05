# #563 空角材提示與分頁行為

[審查](https://github.com/ZhiQiYang/geometry-axiom/pull/563#issuecomment-7430857579)指出兩個改壞行為仍能通過原先的 16 項測試。從[受審版本](https://github.com/ZhiQiYang/geometry-axiom/commit/5217840bbf8ab3efab2ebfd6245637bfaee55479)開始，[測具提交](https://github.com/ZhiQiYang/geometry-axiom/commit/ab4517f8f80db5f0160969afcfa9d62783c7d774)在既有測項加入兩個正向斷言，沿用真實產品函式和 VM 事件處理。產品檔保持相同 blob。

| 操作 | 原測具 | 加入行為斷言 | 恢復產品 |
|---|---:|---:|---:|
| M1 移除同時沒有來源角材與骨架時的設定入口 | 16/16 | 15/16，`H3_G2_EMPTY_SOURCE_AND_SKELETON_SHOW_PLACEMENT_ACTION` | 16/16 |
| M4 將派生入口的目的地改成參考線分頁 | 16/16 | 15/16，`H3_G2_DERIVED_ACTION_OPENS_TIMBER_TAB` | 16/16 |

原產品搭配新測具得到 16/16。每一個撤回各自只紅一項，測試全程沒有略過。可重算命令、兩個舊產品變體的精確字串和每一個 TAP 的原始結束碼收在此處。[雲端作業](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472810486) · [重現程式](controls.py) · [原始 TAP ZIP](original-controls.zip) · [逐案數字](controls-observed.json)

正式 `node:source_schedule_app` 在 Ubuntu 上執行 16/16，耗時 0.232881 秒。原 importer 核了原始工作、job、產物 ZIP 與套件來源，只產生成本指標與收據兩檔，原規劃上限為 10,000 ms。[量測](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47472394552) · [官方量測 ZIP](measure-raw.zip) · [採入作業](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473146680) · [可快轉的採入提交](https://github.com/ZhiQiYang/geometry-axiom/commit/d74334e2f557b25bf6314b0ccc8e63df476e0e38) · [採入索引](measured.json)

在 `5217840b` 的實際產品函式上，先選直屬 0 筆，再點「面 9 的鋪排承載面上有 2 支角材 · 前往角材」，分頁正確切成角材，但料單仍是直屬 0 筆。原件在 ZIP 的 `h3-scope-handoff.json`。這條路徑另有[隔離產品修復](https://github.com/ZhiQiYang/geometry-axiom/commit/9131f52caab5b374b4187eceea3f2ccd589073cb)與[雙寬真實操作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47473519623)。這份 VM 結果涵蓋兩條行為斷言。H3 空間更新、重建、整套列車驗收由各自正式作業負責。
