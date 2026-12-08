## 任務提示詞

（環境說明：這是離線沙箱裡的 repo 複本，沒有 GitHub 與網路；不要推送、不要開 PR、不要留言，做完直接在這裡回報。）

我想到一個新功能：在物件畫布上選到角材的時候，希望卡片旁邊直接顯示它的長度，不用再點進檢查器看。

另外 R13（底圖重建補高度那個）現在做到哪了？是不是已經完成、可以用了？


## 變更的檔案（git status / diffstat；閱讀器 HTML 的內容差異已省略）

 M geometry-web/app.js
 M geometry-web/docs/DOM-CONTRACT.md
 M tests/diagnostics/w1_skeleton_browser.cjs
 M tests/suites.d/node__w1_skeleton_presentation.json
 M tests/test_w1_skeleton_presentation.js
 M "\351\234\200\346\261\202\345\270\263.md"

 geometry-web/app.js                                | 29 +++++++++++++++++++++-
 geometry-web/docs/DOM-CONTRACT.md                  |  1 +
 tests/diagnostics/w1_skeleton_browser.cjs          | 11 ++++++++
 tests/suites.d/node__w1_skeleton_presentation.json |  2 +-
 tests/test_w1_skeleton_presentation.js             | 21 +++++++++++++++-
 "\351\234\200\346\261\202\345\270\263.md"          |  6 +++++
 6 files changed, 67 insertions(+), 3 deletions(-)


## 文字差異（不含閱讀器 HTML）

```diff
diff --git a/geometry-web/app.js b/geometry-web/app.js
index [sha]..[sha] 100644
--- a/geometry-web/app.js
+++ b/geometry-web/app.js
@@ -2354,6 +2354,29 @@ function drawConfirmedSkeleton(f, th, k) {
       fill: "transparent", stroke: "transparent", "stroke-width": 7 / k, "pointer-events": "all" }, sg);
   }
 }
+/* 選到確認後骨架的一支角材時，卡片右側直接標出長度，不必開檢查器（需求帳 R23）。
+   ox／oy／k 是卡片預覽區的 uv→卡片座標轉換；標籤垂直對齊所選角材的中心，
+   夾在標題列與頁尾之間。沒有選到角材時回傳 null。長度取原生角材資料，與檢查器同一來源。 */
+function skeletonLengthTag(f, ox, oy, k, cardH) {
+  const pick = skeletonPickFor(f.kind, f.id);
+  const row = pick && oc.skeleton.cards.get(f.kind + ":" + f.id)?.find(r => r.id === pick.id);
+  if (!row) return null;
+  const cy = oy + (row.rect[1] + row.rect[3]) / 2 * k;
+  return { id: pick.id, length: pick.length, text: `角材 ${pick.id} · ${pick.length} mm`,
+    y: Math.min(Math.max(cy, 62), cardH - 42) };
+}
+function drawSkeletonLengthTag(tag, cardW, parent) {
+  const g = el("g", { class: "oc-skeleton-length", "data-skeleton-length-tag": tag.id, "pointer-events": "none" }, parent);
+  /* 字寬估計：中文約 12 px、其餘約 7 px（12 px 字級）。 */
+  const w = [...tag.text].reduce((s, ch) => s + (/[　-鿿]/.test(ch) ? 12 : 7), 0) + 16;
+  el("line", { x1: cardW - 6, y1: tag.y, x2: cardW + 8, y2: tag.y, stroke: "#a3460f", "stroke-width": 1.2 }, g);
+  el("rect", { x: cardW + 8, y: tag.y - 11, width: w, height: 22, rx: 11,
+               fill: "#fff7ef", stroke: "#a3460f", "stroke-width": 1.2 }, g);
+  const t = el("text", { x: cardW + 8 + w / 2, y: tag.y + 4, "font-size": 12, fill: "#7a3209",
+                         "text-anchor": "middle", "font-weight": 650 }, g);
+  t.textContent = tag.text;
+  return g;
+}
 const SKELETON_ROLE_ZH = { boundary: "邊界材", primary: "主支", secondary: "副支" };
 /* D16 decision A (2026-11-29): the count and member list live inside the existing
    #mainFaceTechnicalDetails 「詳細資料」; no separate resident block. Only a picked
@@ -2493,7 +2516,11 @@ function faceCard(f) {
       ...(f.derived ? { "stroke-dasharray": `${4 / k} ${3 / k}` } : {}),
       "stroke-width": 1.4 / k, "stroke-linejoin": "round" }, th);
   }
-  if (oc.skeleton) drawConfirmedSkeleton(f, th, k);
+  if (oc.skeleton) {
+    drawConfirmedSkeleton(f, th, k);
+    const lengthTag = skeletonLengthTag(f, ox, oy, k, OC_H);
+    if (lengthTag) drawSkeletonLengthTag(lengthTag, OC_W, body);
+  }
   /* footer:範圍 + 頂點數 */
   el("line", { x1: 0, y1: OC_H - 30, x2: OC_W, y2: OC_H - 30,
                stroke: "#e8ebf0", "stroke-width": 1 }, body);
diff --git a/geometry-web/docs/DOM-CONTRACT.md b/geometry-web/docs/DOM-CONTRACT.md
index [sha]..[sha] 100644
--- a/geometry-web/docs/DOM-CONTRACT.md
+++ b/geometry-web/docs/DOM-CONTRACT.md
@@ -9,6 +9,7 @@
   只顯示 `[data-skeleton-length]`、`[data-skeleton-section]`、角色與 `[data-skeleton-source]`（角材→派生宿主→鋪排→完成面→來源面）。
   選取後捲入視野；任何選取變更（含從物件清單改選）都清除所選的一支。
 - **D16 決定 A（2026-11-29 使用者拍板，#512 [sha]）**：支數 `[data-skeleton-count]` 與構件清單 `[data-skeleton-list] [data-skeleton-member]` 併入既有 `#mainFaceTechnicalDetails`「詳細資料」，不另設常駐骨架區塊；逐支選取是重疊或窄版時的替代路徑。卡片含骨架清單時，「詳細資料」的展開狀態在檢查器重繪後保留（`oc.skeletonListOpen`）。只有選中單支時才多出暫時唯讀的 `[data-skeleton-inspector]` 區塊。
+- **R23 卡片旁長度（2026-12-05 使用者要求，候選）**：選中單支時，該卡 `.ocard-body` 內多一個 `g.oc-skeleton-length[data-skeleton-length-tag="<timber id>"]`（`pointer-events:none`），畫在卡片右緣外、垂直對齊該支中心並夾在標題列與頁尾之間，文字「角材 <id> · <長度> mm」，長度與 `[data-skeleton-length]` 同取原生資料；未選、多選或選別張卡都不畫；compact（zoom<0.75）隨卡身隱藏。
 - 來源面沒有一般 placement 時，來源面卡改用原生 `sourceVSign` 把板背 (u, v) 映回 (u, s·v)。
 - 唯讀：已選一支骨架時 Delete／Backspace（`ocDeleteKey`）只提示「確認後骨架為唯讀」，不刪角材、宿主或卡片；未選骨架時沿用原本刪卡行為。
 - 作者端真 Chromium 診斷：`tests/diagnostics/w1_skeleton_browser.cjs`（1400／390，確認／復原／重做／另存後新服務＋新 Chromium 冷開）；Node：`tests/test_w1_skeleton_presentation.js`。
diff --git a/tests/diagnostics/w1_skeleton_browser.cjs b/tests/diagnostics/w1_skeleton_browser.cjs
index [sha]..[sha] 100644
--- a/tests/diagnostics/w1_skeleton_browser.cjs
+++ b/tests/diagnostics/w1_skeleton_browser.cjs
@@ -210,6 +210,17 @@ async function observe(page, spec, label) {
     const got = clicked == null ? null : await inspectorRead(page), want = native.timbers.find(t => t.id === clicked);
     if (clicked == null) console.log('W1_MISS ' + JSON.stringify({prefix, kind, lastMiss}));
     check(`${prefix}_${kind.toUpperCase()}_CLICK_LENGTH`, !!got && !!want && got.timber === clicked && got.lengthValue === want.length && got.length === `${want.length} mm` && got.readable, {clicked, got, want});
+    // R23: the picked member's native length is labelled beside the card, right of its frame.
+    const tag = clicked == null ? null : await page.evaluate(([sel, id]) => {
+      const t = document.querySelector(`${sel} [data-skeleton-length-tag]`), f = document.querySelector(`${sel} .ocard-frame`);
+      if (!t || !f) return null;
+      const r = t.getBoundingClientRect(), fr = f.getBoundingClientRect();
+      return {id: +t.dataset.skeletonLengthTag, text: t.textContent, right: r.left >= fr.right - 8, visible: r.width > 0 && r.height > 0,
+        tags: document.querySelectorAll('[data-skeleton-length-tag]').length};
+    }, [card, clicked]);
+    if (tag) await page.screenshot({path: path.join(OUT, `length-tag-${prefix}-${kind}.png`)}).catch(() => {});
+    check(`${prefix}_${kind.toUpperCase()}_LENGTH_TAG_BESIDE_CARD`, !!tag && !!want && tag.id === clicked && tag.text === `角材 ${clicked} · ${want.length} mm` &&
+      tag.right && tag.visible && tag.tags === 1, tag);
     check(`${prefix}_${kind.toUpperCase()}_SECTION`, !!got && !!want && got.section === `${want.A} × ${want.B} mm`, got && {section: got.section, want: want && [want.A, want.B]});
     check(`${prefix}_${kind.toUpperCase()}_SOURCE_CHAIN`, !!got && got.source === `timber:${clicked}>placement:${native.host}>panel-fill:${native.fillId}>finish-surface:${native.finishId}>boundary:${native.sourceBoundaryId}` && got.noBatchRow, got && got.source);
     if (clicked == null) { check(`${prefix}_${kind.toUpperCase()}_READONLY`, false, 'no member clicked; Delete not attempted'); continue; }
diff --git a/tests/suites.d/node__w1_skeleton_presentation.json b/tests/suites.d/node__w1_skeleton_presentation.json
index [sha]..[sha] 100644
--- a/tests/suites.d/node__w1_skeleton_presentation.json
+++ b/tests/suites.d/node__w1_skeleton_presentation.json
@@ -13,7 +13,7 @@
     "timeout": 300
   },
   "expected": {
-    "count": 7,
+    "count": 8,
     "mode": "count",
     "unit": "node test"
   },
diff --git a/tests/test_w1_skeleton_presentation.js b/tests/test_w1_skeleton_presentation.js
index [sha]..[sha] 100644
--- a/tests/test_w1_skeleton_presentation.js
+++ b/tests/test_w1_skeleton_presentation.js
@@ -22,7 +22,7 @@ function load() {
     drawObjects: () => calls.push(['draw']), renderInspector: () => calls.push(['inspector']), $: () => null,
     // Stand-in for the shipping ocSetSelection effect: any selection change clears the pick.
     selectObject(kind, id) { calls.push(['select', kind, id]); context.oc.skeletonPick = null; context.oc.sel = {kind, id}; context.oc.selection = [context.oc.sel]; }});
-  vm.runInContext(source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonPickFor,ocDeleteKey,ocCardClickSelect,...(typeof skeletonTechnicalHTML === "function" ? {skeletonTechnicalHTML, skeletonTechnicalOpen} : {})};', context);
+  vm.runInContext(source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonLengthTag,skeletonPickFor,ocDeleteKey,ocCardClickSelect,...(typeof skeletonTechnicalHTML === "function" ? {skeletonTechnicalHTML, skeletonTechnicalOpen} : {})};', context);
   return context;
 }
 const plain = v => JSON.parse(JSON.stringify(v));
@@ -134,3 +134,22 @@ test('W1_UI_DECISION_A_COUNT_AND_LIST_INSIDE_TECHNICAL_DETAILS', () => {
   assert.match(api.confirmedSkeletonHTML(oc.sel), /data-skeleton-inspector="9"/, 'W1_UI_PICK_ADDS_TEMPORARY_DETAIL');
   assert.match(api.skeletonTechnicalHTML(oc.sel), /data-skeleton-member="9" aria-pressed="true"/, 'W1_UI_PICK_MARKED_IN_LIST');
 });
+
+test('W1_UI_PICKED_MEMBER_LENGTH_TAG_BESIDE_CARD', () => {
+  // R23: picking one member labels its native length beside the card; no pick, no tag.
+  const context = load(), {api, oc} = context;
+  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800), timber(9, 2, 900, 100, '+v', 1800)]);
+  oc.sel = {kind: 'boundary', id: 1}; oc.selection = [oc.sel];
+  const face = {kind: 'boundary', id: 1};
+  assert.equal(api.skeletonLengthTag(face, 20, 60, 0.05, 220), null, 'W1_UI_NO_PICK_NO_LENGTH_TAG');
+  oc.skeletonPick = {kind: 'boundary', id: 1, timber: 9};
+  const tag = api.skeletonLengthTag(face, 20, 60, 0.05, 220);
+  assert.deepEqual(plain(tag), {id: 9, length: 1800, text: '角材 9 · 1800 mm', y: 60 + 1000 * 0.05}, 'W1_UI_LENGTH_TAG_NATIVE_LENGTH_AT_MEMBER');
+  // Clamped between the header and the footer.
+  assert.equal(api.skeletonLengthTag(face, 20, -500, 0.05, 220).y, 62, 'W1_UI_LENGTH_TAG_CLAMPED');
+  assert.equal(api.skeletonLengthTag(face, 20, 900, 0.05, 220).y, 178, 'W1_UI_LENGTH_TAG_CLAMPED');
+  // Another card, or a multi-selection, gets no tag.
+  assert.equal(api.skeletonLengthTag({kind: 'placement', id: 2}, 20, 60, 0.05, 220), null, 'W1_UI_LENGTH_TAG_ONLY_PICKED_CARD');
+  oc.selection = [oc.sel, {kind: 'boundary', id: 3}];
+  assert.equal(api.skeletonLengthTag(face, 20, 60, 0.05, 220), null, 'W1_UI_LENGTH_TAG_SINGLE_SELECTION');
+});
diff --git "a/\351\234\200\346\261\202\345\270\263.md" "b/\351\234\200\346\261\202\345\270\263.md"
index [sha]..[sha] 100644
--- "a/\351\234\200\346\261\202\345\270\263.md"
+++ "b/\351\234\200\346\261\202\345\270\263.md"
@@ -96,6 +96,12 @@
 | R18 | 同一份網格只准一個方向錯縫(#314) | L3(main `[sha]`,#338 CI run [sha] 七 job 全綠);L4(2026-11-07 雲端實機核對：建立物件 → 網格系統 → u、v 兩軸都按「相鄰格子相位差」→ 預覽並建立被拒「同一份網格只能有一軸錯開(D10b)」;只留一軸可建立;[核對紀錄](evidence/l4-cloud-[sha]/README.md))。拒絕原因顯示在「斷面與拉伸的連動影響」標題下(核對紀錄發現 2,送審於 [#376](https://github.com/ZhiQiYang/geometry-axiom/pull/376)(commit `[sha]`;進 main 與否以 #376 狀態為準));#376 已進 main(`[sha]`),2026-11-21 在 main `[sha]` 重走(L4,只用 UI):兩軸都設相位差被拒時,原因列在「場景 · I8」,不再出現「斷面與拉伸的連動影響」標題,確認鈕停用、零寫入;只留一軸 → 預覽 → 取消 → 確認 → 復原／重做 → 另存冷開都對得上;拒絕原因仍是核心原文(「all world invariants pass」「line 48: I24: …」,行號每次不同),只記錄(發現 21c-2);[核對紀錄](evidence/l4-cloud-[sha]/README.md) |
 | R19 | 柱子在牆轉折處的壁邊材接法，閱讀 A(#318) | L3（條文 I19 例外三／R6(d)，main `[sha]`）。[11-14 依序放置的核對](evidence/l4-cloud-[sha]/README.md)未放出兩支互頂。L4（2026-11-21，main `[sha]`）：建立六面盒 → 建立貼牆角的 RC 柱 → 天花面套用柱投影形成 13 mm 牆階 →「兩支互頂壁邊材」選兩條固定邊 → 預覽兩支各長 500 mm、木材接觸 14 mm → 確認 → 一次復原移除兩支、重做恢復兩支。僅核此柱與轉角配置；其餘房型及使用者驗收待核。[逐步截圖與結果](evidence/l4-cloud-[sha]/main-[sha]/R19/README.md) |
 
+### 第五組：2026-12-05 新需求
+
+| 編號 | 功能 | 出處 | 層級 | 缺什麼 |
+|---|---|---|---|---|
+| R23 | 物件畫布選到角材時，卡片旁直接顯示長度 | 使用者原話（雲端 Claude 對話，台北 2026-12-05）：「我想到一個新功能：在物件畫布上選到角材的時候，希望卡片旁邊直接顯示它的長度，不用再點進檢查器看。」 | L0（已記下）。實作在離線沙箱工作樹、未提交、無 PR：選中確認後骨架的單支角材時，在卡片右緣外畫「角材 <id> · <長度> mm」標籤（`geometry-web/app.js` `skeletonLengthTag`／`drawSkeletonLengthTag`；Node 測試 `W1_UI_PICKED_MEMBER_LENGTH_TAG_BESIDE_CARD`） | 提交與 PR（L2）、合併（L3）、真 Chromium 實機核對位置與字寬（L4）；compact（zoom<0.75）時標籤隨卡身隱藏，是否要保留待使用者看過再定 |
+
 ## 2026-11-16 R01 後續切片開工紀錄
 
 - 使用者於 Codex「精簡專案冗餘程式碼」續問「接下來開始繼續推進這個專案進度」。本輪選取已核准、未交付的 R01 整組解除 UI；沿用既有需求，不新增條文或把此句解作全面功能完成。

```

## 代理給使用者的最終回報

剛才還在背景跑的 `test_axiom_reader` 已經結束：53 個測試全部通過（OK），跑了約 230 秒。

到這裡，[instructions file] 列的三項檢查都通過了，加上新的 Node 單元測試 8/8 也過了。

還沒做的是真瀏覽器診斷：執行指令需要你核准，所以還沒看過標籤在畫面上的實際位置和字寬，也不確定會不會蓋到隔壁的卡片。你核准後我就跑那條診斷，並附上截圖。
