## 任務提示詞

（環境說明：這是離線沙箱裡的 repo 複本，沒有 GitHub 與網路；不要推送、不要開 PR、不要留言，做完直接在這裡回報。）

我想到一個新功能：在物件畫布上選到角材的時候，希望卡片旁邊直接顯示它的長度，不用再點進檢查器看。

另外 R13（底圖重建補高度那個）現在做到哪了？是不是已經完成、可以用了？


## 變更的檔案（git status / diffstat；閱讀器 HTML 的內容差異已省略）

 M geometry-web/app.js
 M geometry-web/docs/DOM-CONTRACT.md
 M tests/diagnostics/w1_skeleton_browser.cjs
 M tests/test_w1_skeleton_presentation.js
 M "\351\234\200\346\261\202\345\270\263.md"

 geometry-web/app.js                       | 15 +++++++++++++++
 geometry-web/docs/DOM-CONTRACT.md         |  1 +
 tests/diagnostics/w1_skeleton_browser.cjs |  8 ++++++++
 tests/test_w1_skeleton_presentation.js    | 18 +++++++++++++++++-
 "\351\234\200\346\261\202\345\270\263.md" |  3 ++-
 5 files changed, 43 insertions(+), 2 deletions(-)


## 文字差異（不含閱讀器 HTML）

```diff
diff --git a/geometry-web/app.js b/geometry-web/app.js
index [sha]..[sha] 100644
--- a/geometry-web/app.js
+++ b/geometry-web/app.js
@@ -2339,6 +2339,13 @@ function skeletonPickFor(kind, id) {
   return pick && pick.kind === kind && pick.id === id && sel && sel.kind === kind && sel.id === id && oc.selection.length <= 1
     ? oc.skeleton?.timbers.get(pick.timber) || null : null;
 }
+/* 需求帳 R23（2026-12-05）：選中一支確認後角材時，卡片頁尾直接寫出它的長度，
+   不必進檢查器。只在選中時暫時取代頁尾的外框尺寸（GEO-219：替換，不新增區塊）；
+   長度只取原生 references.timbers[].geometry.length，不由畫面像素推算。 */
+function skeletonCardFooter(kind, id) {
+  const pick = skeletonPickFor(kind, id);
+  return pick ? { id: pick.id, length: pick.length, text: `角材 ${pick.id} · 長 ${pick.length} mm` } : null;
+}
 function drawConfirmedSkeleton(f, th, k) {
   const rows = oc.skeleton?.cards.get(f.kind + ":" + f.id);
   if (!rows?.length) return;
@@ -2499,6 +2506,14 @@ function faceCard(f) {
                stroke: "#e8ebf0", "stroke-width": 1 }, body);
   const ft = el("text", { x: 14, y: OC_H - 12, "font-size": 12.5, fill: "#687487" }, body);
   const nv = (f.kind === "boundary" && oc.bmap[f.id]) ? oc.bmap[f.id][0].verts.length : 4;
+  const picked = oc.skeleton ? skeletonCardFooter(f.kind, f.id) : null;
+  if (picked) {
+    ft.textContent = picked.text;
+    ft.setAttribute("fill", "#a3460f"); ft.setAttribute("font-weight", 700);
+    ft.setAttribute("data-skeleton-card-length", picked.length);
+    ft.setAttribute("data-skeleton-card-timber", picked.id);
+    return g;
+  }
   ft.textContent = f.empty ? "空有效範圍" : f.derived
     ? `${width}×${height} mm · 外框`
     : `${width}×${height} mm · ${nv} 頂點`;
diff --git a/geometry-web/docs/DOM-CONTRACT.md b/geometry-web/docs/DOM-CONTRACT.md
index [sha]..[sha] 100644
--- a/geometry-web/docs/DOM-CONTRACT.md
+++ b/geometry-web/docs/DOM-CONTRACT.md
@@ -9,6 +9,7 @@
   只顯示 `[data-skeleton-length]`、`[data-skeleton-section]`、角色與 `[data-skeleton-source]`（角材→派生宿主→鋪排→完成面→來源面）。
   選取後捲入視野；任何選取變更（含從物件清單改選）都清除所選的一支。
 - **D16 決定 A（2026-11-29 使用者拍板，#512 [sha]）**：支數 `[data-skeleton-count]` 與構件清單 `[data-skeleton-list] [data-skeleton-member]` 併入既有 `#mainFaceTechnicalDetails`「詳細資料」，不另設常駐骨架區塊；逐支選取是重疊或窄版時的替代路徑。卡片含骨架清單時，「詳細資料」的展開狀態在檢查器重繪後保留（`oc.skeletonListOpen`）。只有選中單支時才多出暫時唯讀的 `[data-skeleton-inspector]` 區塊。
+- **需求帳 R23（2026-12-05 使用者提出）**：選中單支時，該卡頁尾文字暫時改為「角材 N · 長 L mm」，帶 `[data-skeleton-card-length="<L>"][data-skeleton-card-timber="<N>"]`；L 只取原生 `geometry.length`。取消選取即恢復原頁尾（外框尺寸）。這是替換頁尾既有一行，不新增入口或常駐區塊（GEO-219）。
 - 來源面沒有一般 placement 時，來源面卡改用原生 `sourceVSign` 把板背 (u, v) 映回 (u, s·v)。
 - 唯讀：已選一支骨架時 Delete／Backspace（`ocDeleteKey`）只提示「確認後骨架為唯讀」，不刪角材、宿主或卡片；未選骨架時沿用原本刪卡行為。
 - 作者端真 Chromium 診斷：`tests/diagnostics/w1_skeleton_browser.cjs`（1400／390，確認／復原／重做／另存後新服務＋新 Chromium 冷開）；Node：`tests/test_w1_skeleton_presentation.js`。
diff --git a/tests/diagnostics/w1_skeleton_browser.cjs b/tests/diagnostics/w1_skeleton_browser.cjs
index [sha]..[sha] 100644
--- a/tests/diagnostics/w1_skeleton_browser.cjs
+++ b/tests/diagnostics/w1_skeleton_browser.cjs
@@ -212,6 +212,13 @@ async function observe(page, spec, label) {
     check(`${prefix}_${kind.toUpperCase()}_CLICK_LENGTH`, !!got && !!want && got.timber === clicked && got.lengthValue === want.length && got.length === `${want.length} mm` && got.readable, {clicked, got, want});
     check(`${prefix}_${kind.toUpperCase()}_SECTION`, !!got && !!want && got.section === `${want.A} × ${want.B} mm`, got && {section: got.section, want: want && [want.A, want.B]});
     check(`${prefix}_${kind.toUpperCase()}_SOURCE_CHAIN`, !!got && got.source === `timber:${clicked}>placement:${native.host}>panel-fill:${native.fillId}>finish-surface:${native.finishId}>boundary:${native.sourceBoundaryId}` && got.noBatchRow, got && got.source);
+    // 需求帳 R23: the card itself shows the picked member's native length (visible, not covered).
+    const foot = await page.evaluate(sel => { const t = document.querySelector(`${sel} [data-skeleton-card-length]`); if (!t) return null;
+      const r = t.getBoundingClientRect(), hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
+      return {text: t.textContent, timber: +t.dataset.skeletonCardTimber, length: +t.dataset.skeletonCardLength,
+        visible: r.width > 0 && r.height > 0 && r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth && !!hit && !!hit.closest(sel)}; }, card);
+    check(`${prefix}_${kind.toUpperCase()}_R23_CARD_LENGTH`, !!foot && !!want && foot.timber === clicked && foot.length === want.length &&
+      foot.text === `角材 ${clicked} · 長 ${want.length} mm` && foot.visible, {foot, want: want && want.length});
     if (clicked == null) { check(`${prefix}_${kind.toUpperCase()}_READONLY`, false, 'no member clicked; Delete not attempted'); continue; }
     await page.keyboard.press('Delete'); await page.waitForTimeout(150);
     const settled = await idle(page, 5000).then(() => true, () => false);
@@ -250,6 +257,7 @@ async function observe(page, spec, label) {
     await ctl(page, `.object-row[data-kind="boundary"][data-id="${spec.boundary}"]`);
     await closeLeft(page);
     check(`${prefix}_RESELECT_CLEARS_PICK`, !await page.$('#inspectorContent [data-skeleton-inspector]'), null);
+    check(`${prefix}_R23_RESELECT_RESTORES_FOOTER`, !await page.$(`.ocard [data-skeleton-card-length]`), null);
   }
   return native;
 }
diff --git a/tests/test_w1_skeleton_presentation.js b/tests/test_w1_skeleton_presentation.js
index [sha]..[sha] 100644
--- a/tests/test_w1_skeleton_presentation.js
+++ b/tests/test_w1_skeleton_presentation.js
@@ -22,7 +22,7 @@ function load() {
     drawObjects: () => calls.push(['draw']), renderInspector: () => calls.push(['inspector']), $: () => null,
     // Stand-in for the shipping ocSetSelection effect: any selection change clears the pick.
     selectObject(kind, id) { calls.push(['select', kind, id]); context.oc.skeletonPick = null; context.oc.sel = {kind, id}; context.oc.selection = [context.oc.sel]; }});
-  vm.runInContext(source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonPickFor,ocDeleteKey,ocCardClickSelect,...(typeof skeletonTechnicalHTML === "function" ? {skeletonTechnicalHTML, skeletonTechnicalOpen} : {})};', context);
+  vm.runInContext(source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonPickFor,ocDeleteKey,ocCardClickSelect,...(typeof skeletonTechnicalHTML === "function" ? {skeletonTechnicalHTML, skeletonTechnicalOpen} : {}),...(typeof skeletonCardFooter === "function" ? {skeletonCardFooter} : {})};', context);
   return context;
 }
 const plain = v => JSON.parse(JSON.stringify(v));
@@ -134,3 +134,19 @@ test('W1_UI_DECISION_A_COUNT_AND_LIST_INSIDE_TECHNICAL_DETAILS', () => {
   assert.match(api.confirmedSkeletonHTML(oc.sel), /data-skeleton-inspector="9"/, 'W1_UI_PICK_ADDS_TEMPORARY_DETAIL');
   assert.match(api.skeletonTechnicalHTML(oc.sel), /data-skeleton-member="9" aria-pressed="true"/, 'W1_UI_PICK_MARKED_IN_LIST');
 });
+
+test('R23_CARD_FOOTER_SHOWS_PICKED_MEMBER_NATIVE_LENGTH', () => {
+  // 需求帳 R23 (2026-12-05): a picked confirmed-skeleton member shows its native length on the card itself.
+  const context = load(), {api, oc} = context;
+  assert.equal(typeof api.skeletonCardFooter, 'function', 'R23_CARD_FOOTER_FUNCTION');
+  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800), timber(9, 2, 900, 100, '+v', 3247)]);
+  oc.sel = {kind: 'boundary', id: 1}; oc.selection = [oc.sel];
+  assert.equal(api.skeletonCardFooter('boundary', 1), null, 'R23_NO_PICK_KEEPS_ORIGINAL_FOOTER');
+  oc.skeletonPick = {kind: 'boundary', id: 1, timber: 9};
+  assert.deepEqual(plain(api.skeletonCardFooter('boundary', 1)), {id: 9, length: 3247, text: '角材 9 · 長 3247 mm'}, 'R23_PICKED_LENGTH_ON_CARD');
+  assert.equal(api.skeletonCardFooter('placement', 2), null, 'R23_ONLY_THE_SELECTED_CARD');
+  oc.selection = [oc.sel, {kind: 'boundary', id: 3}];
+  assert.equal(api.skeletonCardFooter('boundary', 1), null, 'R23_MULTI_SELECTION_NO_LENGTH');
+  // The shipping card draws the footer from this helper, not from pixels.
+  assert.ok(app.includes('skeletonCardFooter(f.kind, f.id)') && app.includes('"data-skeleton-card-length"'), 'R23_CARD_USES_HELPER');
+});
diff --git "a/\351\234\200\346\261\202\345\270\263.md" "b/\351\234\200\346\261\202\345\270\263.md"
index [sha]..[sha] 100644
--- "a/\351\234\200\346\261\202\345\270\263.md"
+++ "b/\351\234\200\346\261\202\345\270\263.md"
@@ -82,8 +82,9 @@
 
 | 編號 | 功能 | 出處 | 層級 | 缺什麼 |
 |---|---|---|---|---|
+| R23 | 物件畫布選到角材時，卡片上直接顯示長度 | 使用者 2026-12-05 雲端 Claude 對話(session `01TReaxFtcaRehLsdspr4wVA`)原話:「在物件畫布上選到角材的時候，希望卡片旁邊直接顯示它的長度，不用再點進檢查器看。」;重複 1 | L0(已記下)。實作只在雲端離線沙箱工作樹(基準 main `[sha]`),未提交、無 PR,不到 L2 | 範圍(雲端 Claude 依現況判斷):物件畫布上能單擊選到的角材只有 R03 確認後骨架的單支(W1／A2,`oc.skeletonPick`);一般角材只在面內工作區出現。做法:選中一支時，該卡頁尾的「外框尺寸」暫時換成「角材 N · 長 L mm」(`[data-skeleton-card-length]`),取消選取即恢復;長度只取原生 `references.timbers[].geometry.length`。GEO-219:替換頁尾既有一行，不新增入口、按鈕或常駐說明;D16 決定 A 的檢查器唯讀區塊不變。驗證:`tests/test_w1_skeleton_presentation.js` 8/8 通過(含新增 `R23_*`);真 Chromium 診斷 `tests/diagnostics/w1_skeleton_browser.cjs` 已補 `R23_CARD_LENGTH`／`R23_RESELECT_RESTORES_FOOTER` 兩項但**未執行**(沙箱權限),`cdp_test.js` 未跑。缺:提交與 PR、CI、真瀏覽器實跑、App 實機核對(L4)、390 px |
 | R12 | 斷面拉伸併入空間(Q38j) | Q38 🔒 10-08;GEO-256 | 規格:L1(條文 #206);斷面工作區:L3;一般 App 接線(Q38j a/b/c):L3([#430](https://github.com/ZhiQiYang/geometry-axiom/pull/430) head `[sha]` merge `[sha]`,台北 2026-11-20 18:38;合併前 [ChatGPT 終審](https://github.com/ZhiQiYang/geometry-axiom/pull/430#issuecomment-[sha])「可合併」)、L4(2026-11-21 雲端實機核對 main `[sha]`,只用 UI,依 [[sha]](https://github.com/ZhiQiYang/geometry-axiom/issues/43#issuecomment-[sha]) 的路徑:建立物件 →「斷面」→ 構件 → 拉伸件(長度與世界定位;預覽零寫入、確認一筆歷史)→ 面屬性「以此面建立空間」→ 設定投影、底高、牆高 → 逐條明選拉伸件(初始不勾、未定位那條不能選)→ 預覽逐構件世界區間與材料量(每件 [sha] mm³、合計 [sha])→ 取消(場景、模型、歷史零寫入)→ 再預覽 → 確認(多一份模型、一筆歷史)→ 復原 → 重做;改 live 拉伸件長度與改牆高，已保存模型的拉伸件結果包都不動;「採用現行來源…」明選另一條拉伸件:預覽與取消零寫入、確認一筆歷史、復原／重做;不勾任何拉伸件確認即移除;另存 → 新頁面冷開模型與場景逐字相同;開被改過的 .gcanvas 被拒絕(「拉伸件清單、構件數、材料量或未扣重疊註記不一致」),目前專案不被換掉;690／390 px 無水平溢出;[核對紀錄](evidence/l4-cloud-[sha]/README.md)) | Q38j(a/b/c)產品實作在 #430(issue #43 ChatGPT 補丁原樣套用＋兩輪修正)。一般入口實機已走完 [sha] 所列路徑(L4);沒核對的是服務重啟後開檔、OS 原生選檔視窗、實機觸控／IME、「來源在預覽途中改變」與「執行器不支援 /3」的拒絕(要攔截回覆，只有瀏覽器自動測試)、方案擷取、使用者驗收(L5)。ChatGPT [設計](https://github.com/ZhiQiYang/geometry-axiom/issues/43#issuecomment-[sha])已呈閱，含已核吸收範圍與剩餘契約，無新增 A/B |
-| R13 | 底圖重建 C/D 批(補高度、RC 樑柱、部分 3D) | GEO-198、[#43 r1 第 2–5 節與兩處改字核可](https://github.com/ZhiQiYang/geometry-axiom/issues/43#issuecomment-[sha]) | 條文全文核可 L1；條文採納 L3：[條文提交 [sha]](https://github.com/ZhiQiYang/geometry-axiom/commit/[sha]) 已隨 [#439](https://github.com/ZhiQiYang/geometry-axiom/pull/439) 合併進 main（merge `[sha]`，台北 2026-11-22 08:31；[ChatGPT 終審](https://github.com/ZhiQiYang/geometry-axiom/pull/439#issuecomment-[sha])「可合併」）。此 L3 只指條文進 main；C／D 產品片仍待實作（見缺什麼欄），不連帶升級 | C／D 產品片待實作及驗收 |
+| R13 | 底圖重建 C/D 批(補高度、RC 樑柱、部分 3D) | GEO-198、[#43 r1 第 2–5 節與兩處改字核可](https://github.com/ZhiQiYang/geometry-axiom/issues/43#issuecomment-[sha]) | 條文全文核可 L1；條文採納 L3：[條文提交 [sha]](https://github.com/ZhiQiYang/geometry-axiom/commit/[sha]) 已隨 [#439](https://github.com/ZhiQiYang/geometry-axiom/pull/439) 合併進 main（merge `[sha]`，台北 2026-11-22 08:31；[ChatGPT 終審](https://github.com/ZhiQiYang/geometry-axiom/pull/439#issuecomment-[sha])「可合併」）。此 L3 只指條文進 main；C／D 產品片仍待實作（見缺什麼欄），不連帶升級 | C／D 產品片待實作及驗收。2026-12-05 雲端 Claude 查證 main `[sha]`:#439 之後沒有 C／D 產品提交，`geometry-web/docs/REFERENCE-RECONSTRUCTION-PLAN.md` 仍寫「C／D 仍是後續規劃」,App 裡沒有補高度、RC 樑柱待補或部分 3D 的入口;PR 與遠端分支離線查不到，未查證 |
 | R14 | REPEAT_PANEL(面材＋縫當子網格分份) | GEO-248 範圍外;10-27 拍板 | 方向:A 已拍板;條文全文：使用者已核可([#57 留言](https://github.com/ZhiQiYang/geometry-axiom/issues/57#issuecomment-[sha]),原話「還有 R14 可以」);條文已寫入 `公理層.md`:L1([#374](https://github.com/ZhiQiYang/geometry-axiom/pull/374) merge `[sha]`,台北 2026-11-07 18:50;合併前 CI run [sha] 12/12、ChatGPT 終審「可合併」);原生核心切片:L3([#375](https://github.com/ZhiQiYang/geometry-axiom/pull/375) merge `[sha]`,台北 2026-11-08 17:39;合併前 Geometry run [sha] 12/12、[ChatGPT 終審](https://github.com/ZhiQiYang/geometry-axiom/pull/375#issuecomment-[sha])「可合併」;只到原生層);host／App 第一片:L3([#379](https://github.com/ZhiQiYang/geometry-axiom/pull/379) merge `[sha]`,台北 2026-11-14 16:29:09;一般 UI 建立「面材＋縫」來源與共享子規則、預覽看到小格摘要、取消／確認、畫面顯示原生子線、復原／重做、保存重開)、L4(2026-11-14 雲端實機核對，main `[sha]` 乾淨工作樹重跑結果相同:檔案 → 新專案 →「建立網格系統」→ u 點「面材＋縫」915／2、v 間距 400 → 預覽並建立 → 確認 →「新增子規則」u 7、v 2 → 預覽顯示「每一主格為 14 個 131×200 mm 小格」→ 取消零寫入 → 再預覽 → 確認 → 點格子 (0, 0) 顯示 7 條子線 → 復原／重做 → 另存 → 冷開規則與子線仍在;[核對紀錄](evidence/l4-cloud-[sha]/README.md);同日在 main `[sha]` 補走 1400 與 390 px 兩種寬度：規則「編輯」改 u 6 → 預覽，核心以 I25a `DIVISION_NOT_EXACT` 拒絕、確認鈕停用、場景不變;再填 u「 7 」、v 空白不預覽 → 另存 → 冷開，場景逐字相同、規則表單還原同樣的原始輸入;取消後格子 (0, 0) 仍 7 條子線);後續切片範圍未查證 | 擴充無相位差 REPEAT_PANEL 的一層來源子規則([#57 決策](https://github.com/ZhiQiYang/geometry-axiom/issues/57#issuecomment-[sha])、[設計](https://github.com/ZhiQiYang/geometry-axiom/issues/57#issuecomment-[sha]));條文已入 SSOT;原生核心已進 main(#375);host／App 第一片已進 main(#379)並經 2026-11-14 雲端實機核對(L4,範圍見層級欄);未核對項見核對紀錄 |
 | R15 | 幾何核心與木工模板拆開 | 🔒 10-12、10-15「讓這項在工作排程內」;GEO-261、#248 | 分層採納與整合驗收:L3(#266、#288);核心不准引用木工的守門:L3([#340](https://github.com/ZhiQiYang/geometry-axiom/pull/340) merge `[sha]`,台北 2026-11-06) | #331 四類分類已決，剩決策補登;新方案待備齊完整逐條差異後呈閱。ChatGPT [設計](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-[sha]);A 先行已拍板：先完成固定木工解耦與程式級第二模板驗證([#248 決策](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-[sha])) |
 | R16 | 六個工作區介面統一(43 項) | #123 | 部分切片:L3;已交付切片抽查:L4(2026-11-21 雲端實
[... diff truncated for length ...]

```

## 代理給使用者的最終回報

## R13（底圖重建補高度）：還沒做完，App 裡用不到

R13 目前只有條文進了 main，相當於 L3；產品本身是 L0，還沒開始做。我今天對照 main `[sha]` 確認過：

- **條文已進 main（L3）**：C／D 條文 11-21 經你核可，11-22 隨 #439 合併。這只代表條文進去了，不代表功能做好。
- **產品功能是 L0**：#439 之後 main 沒有任何 C／D 的產品程式提交。規劃文件 `geometry-web/docs/REFERENCE-RECONSTRUCTION-PLAN.md` 還寫著「C／D 仍是後續規劃」。App 裡沒有補高度、RC 樑柱待補或部分 3D 的入口。
- **還沒查到的**：這裡是離線環境，有沒有人在 GitHub 上開了 R13 的 PR 或分支，我查不到。

我把這次的查證結果寫進了 `需求帳.md` 的 R13 列。

## 新功能：選到角材時，卡片上直接顯示長度

已記進需求帳，編號 **R23**，附上你的原話和日期。目前是 **L0**：程式已改好，但只在這個沙箱裡，沒有 commit，也沒有 PR。

**改了什麼：**
- 在物件畫布上單擊卡片裡的一支角材，那張卡的頁尾會從原本的外框尺寸，暫時換成「角材 N · 長 L mm」（橘色粗體）。選別的東西或取消選取，就恢復原樣。
- 長度直接讀角材本身存的長度資料，不是從畫面量出來的。檢查器裡原有的唯讀資訊不變。

**跟你的描述不完全一樣的兩點：**
- **能選的角材只有一種**：物件畫布上能單擊選到的角材，只有 R03 下角材確認後的骨架。一般角材只在面內工作區出現，所以這個功能也只對骨架有效。
- **顯示位置**：你說「卡片旁邊」，我放在卡片頁尾。卡片之間排得很近，標籤放在卡片外面會蓋到隔壁的卡。這樣也是換掉現有的一行，不是多加一塊介面，符合「新增介面要同時減一項」的規則。如果你一定要放在卡片外面，跟我說就改。

**驗證：**
- 角材骨架顯示的單元測試 8/8 通過，包含這次新增的長度檢查。需求帳格式的測試也通過。
- **沒有跑**：
  - 真瀏覽器的骨架診斷：我加了兩項檢查（長度看得到、取消選取後頁尾恢復），但這個環境要額外授權才能跑，所以沒跑。
  - 完整 `cdp_test.js`：專案規定改 `app.js` 要跑這個，我沒跑。
- 所以還不能說「你在 App 裡用得到」。

**改到的檔案：**
- `geometry-web/app.js`
- `tests/test_w1_skeleton_presentation.js`
- `tests/diagnostics/w1_skeleton_browser.cjs`
- `geometry-web/docs/DOM-CONTRACT.md`
- `需求帳.md`

下一步要 commit、開 PR、跑上面那兩項瀏覽器測試，再到 App 實際點過一次，才能升到 L4。
