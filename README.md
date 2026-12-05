# 從直接承載面料單前往派生角材

#555 審查指出，將料單範圍切至「此承載面的全部角材」後，左欄仍提示面 1 的鋪排承載面上有 15 支角材。點擊入口會留在直接範圍，料單顯示 0 支。這次修正讓明確的派生入口開啟涵蓋該批角材的來源範圍。直接範圍仍可查看。[原始雙寬審查](https://github.com/ZhiQiYang/geometry-axiom/pull/555#issuecomment-7430638018)

## 來源與實測

#560 公開 9bd2aba2 與 #555 公開 e1581aef 的舊處理相同。#560 的單檔修正是 [a9b19e72](https://github.com/ZhiQiYang/geometry-axiom/commit/a9b19e7239b7da56f73d69f2b71588d833acb49e)；完整撤回是 [25986fc9](https://github.com/ZhiQiYang/geometry-axiom/commit/25986fc9236d1fe8415ad6cc592cb08e60c93195)，撤回的整棵 Git tree 與修前相同。#555 上也保留[相同修正的單檔候選](https://github.com/ZhiQiYang/geometry-axiom/commit/8319c1178090827c63307d2221806ea379ae8252)。下列六組雲端走查的實測基底為 #560。

每組操作都以對應寬度的原 flow-B 專案冷開，在真 Chromium 點選面 1，打開角材料單。先驗預設來源範圍的 15 個正式身分與承載面 2，再用鍵盤切換至直接範圍、確認 0 支。按下左欄實際屬於「15 支角材」的按鈕，核對範圍、15 個原身分及逐列來源，最後再切回直接範圍、核對場景和復原／重做歷史。每組均重編私人服務並通過 freshness probe。[雲端工作](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471796444) · [完整產品 SHA](product.json)

|寬度|版本|點連結後的範圍／列數|結果|原始觀察與畫面|
|---|---|---|---|---|
|390|修前|surface／0|5/6|[JSON](evidence/before-390/result.json) · [點後畫面](evidence/before-390/screens/03-after-derived-link.png) · [Actions 原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471796444/artifacts/15912073738)|
|390|修後|source／15|6/6|[JSON](evidence/after-390/result.json) · [點後畫面](evidence/after-390/screens/03-after-derived-link.png) · [Actions 原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471796444/artifacts/15911699979)|
|390|撤回|surface／0|5/6|[JSON](evidence/withdrawn-390/result.json) · [點後畫面](evidence/withdrawn-390/screens/03-after-derived-link.png) · [Actions 原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471796444/artifacts/15912261277)|
|1400|修前|surface／0|5/6|[JSON](evidence/before-1400/result.json) · [點後畫面](evidence/before-1400/screens/03-after-derived-link.png) · [Actions 原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471796444/artifacts/15911523173)|
|1400|修後|source／15|6/6|[JSON](evidence/after-1400/result.json) · [點後畫面](evidence/after-1400/screens/03-after-derived-link.png) · [Actions 原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471796444/artifacts/15911523191)|
|1400|撤回|surface／0|5/6|[JSON](evidence/withdrawn-1400/result.json) · [點後畫面](evidence/withdrawn-1400/screens/03-after-derived-link.png) · [Actions 原 ZIP](https://github.com/ZhiQiYang/geometry-axiom/actions/runs/47471796444/artifacts/15911623009)|

修前及撤回時，唯一失敗為 `V533_09_DIRECT_SCOPE_DERIVED_LINK_REACHES_15`。在 390×844 和 1400×900 兩寬，使用者都能點中顯示 15 支的左欄提示。修正後的目的料單逐一對應相同 15 個角材身分，再切直接範圍回到 0 支，場景與歷史相同。此走查使用桌面 Chromium 的兩種視窗大小。

## 與 H3 的銜接

#563 孤立樹另有骨架與空狀態分支；合流時須保留「有派生角材時提供明確的來源入口，只有來源與骨架皆空才顯示放置提示」。切換 `surface → 明確點派生 → source` 須只作用於派生入口；空提示開啟角材放置的行為獨立。該 H3 整合樹的 product 驗證不在這六格內。
