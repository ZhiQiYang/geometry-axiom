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

 geometry-web/app.js                       | 19 ++++++++++++++++++-
 geometry-web/docs/DOM-CONTRACT.md         |  1 +
 tests/diagnostics/w1_skeleton_browser.cjs |  9 ++++++++-
 tests/test_w1_skeleton_presentation.js    | 18 +++++++++++++++++-
 "\351\234\200\346\261\202\345\270\263.md" |  6 ++++++
 5 files changed, 50 insertions(+), 3 deletions(-)


## 文字差異（不含閱讀器 HTML）

```diff
diff --git a/geometry-web/app.js b/geometry-web/app.js
index [sha]..[sha] 100644
--- a/geometry-web/app.js
+++ b/geometry-web/app.js
@@ -2354,6 +2354,23 @@ function drawConfirmedSkeleton(f, th, k) {
       fill: "transparent", stroke: "transparent", "stroke-width": 7 / k, "pointer-events": "all" }, sg);
   }
 }
+/* Length tag beside the card for the picked member, so the length reads without the
+   inspector. Outside .ocard-body: it stays visible when the card is compact. */
+function skeletonLengthTagText(kind, id) {
+  const pick = skeletonPickFor(kind, id);
+  return pick ? `角材 ${pick.id} · ${pick.length} mm` : "";
+}
+function drawSkeletonLengthTag(f, g) {
+  const text = skeletonLengthTagText(f.kind, f.id);
+  if (!text) return;
+  const pick = skeletonPickFor(f.kind, f.id);
+  const wide = (text.match(/[^\x00-\x7f]/g) || []).length;
+  const w = Math.ceil(wide * 12 + (text.length - wide) * 7 + 18), x = OC_W + 8, y = 58;
+  const tg = el("g", { class: "oc-skeleton-length", "data-skeleton-length-tag": pick.id, "pointer-events": "none" }, g);
+  el("rect", { x, y, width: w, height: 22, rx: 11, fill: "#fff4e8", stroke: "#a3460f", "stroke-width": 1 }, tg);
+  el("text", { x: x + w / 2, y: y + 15, "font-size": 12, fill: "#7a3410", "text-anchor": "middle", "font-weight": 650 }, tg)
+    .textContent = text;
+}
 const SKELETON_ROLE_ZH = { boundary: "邊界材", primary: "主支", secondary: "副支" };
 /* D16 decision A (2026-11-29): the count and member list live inside the existing
    #mainFaceTechnicalDetails 「詳細資料」; no separate resident block. Only a picked
@@ -2493,7 +2510,7 @@ function faceCard(f) {
       ...(f.derived ? { "stroke-dasharray": `${4 / k} ${3 / k}` } : {}),
       "stroke-width": 1.4 / k, "stroke-linejoin": "round" }, th);
   }
-  if (oc.skeleton) drawConfirmedSkeleton(f, th, k);
+  if (oc.skeleton) { drawConfirmedSkeleton(f, th, k); drawSkeletonLengthTag(f, g); }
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
+- R23（2026-12-05 使用者提出）：選中單支時，該卡 `.ocard` 群組（在 `.ocard-body` 外，compact 仍可見）多一個 `g.oc-skeleton-length[data-skeleton-length-tag="<timber id>"]`（`pointer-events:none`），位於卡片右側，文字「角材 N · 長度 mm」，長度與 `[data-skeleton-length]` 同源；未選單支時不畫。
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
+    // R23: the picked member's length also shows beside its card, same value as the inspector.
+    const tag = clicked == null ? null : await page.evaluate(([sel, id]) => { const t = document.querySelector(`${sel} [data-skeleton-length-tag]`); if (!t) return null;
+      const r = t.getBoundingClientRect(), c = document.querySelector(`${sel} .ocard-frame`).getBoundingClientRect(), v = document.querySelector('#ocv').getBoundingClientRect();
+      return {id: +t.dataset.skeletonLengthTag, text: t.textContent, beside: r.left >= c.right, inView: r.right <= v.right && r.bottom <= v.bottom && r.width > 0,
+        count: document.querySelectorAll('[data-skeleton-length-tag]').length}; }, [card, clicked]);
+    check(`${prefix}_${kind.toUpperCase()}_LENGTH_TAG`, !!tag && !!want && tag.id === clicked && tag.text === `角材 ${clicked} · ${want.length} mm` && tag.beside && tag.count === 1, tag);
+    if (clicked != null) await page.screenshot({path: path.join(OUT, `length-tag-${prefix}-${kind}.png`)}).catch(() => {});
     if (clicked == null) { check(`${prefix}_${kind.toUpperCase()}_READONLY`, false, 'no member clicked; Delete not attempted'); continue; }
     await page.keyboard.press('Delete'); await page.waitForTimeout(150);
     const settled = await idle(page, 5000).then(() => true, () => false);
@@ -249,7 +256,7 @@ async function observe(page, spec, label) {
     await ctl(page, `.object-row[data-kind="placement"][data-id="${native.host}"]`);
     await ctl(page, `.object-row[data-kind="boundary"][data-id="${spec.boundary}"]`);
     await closeLeft(page);
-    check(`${prefix}_RESELECT_CLEARS_PICK`, !await page.$('#inspectorContent [data-skeleton-inspector]'), null);
+    check(`${prefix}_RESELECT_CLEARS_PICK`, !await page.$('#inspectorContent [data-skeleton-inspector]') && !await page.$('[data-skeleton-length-tag]'), null);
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
+  vm.runInContext(source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonPickFor,ocDeleteKey,ocCardClickSelect,...(typeof skeletonTechnicalHTML === "function" ? {skeletonTechnicalHTML, skeletonTechnicalOpen} : {}),...(typeof skeletonLengthTagText === "function" ? {skeletonLengthTagText} : {})};', context);
   return context;
 }
 const plain = v => JSON.parse(JSON.stringify(v));
@@ -134,3 +134,19 @@ test('W1_UI_DECISION_A_COUNT_AND_LIST_INSIDE_TECHNICAL_DETAILS', () => {
   assert.match(api.confirmedSkeletonHTML(oc.sel), /data-skeleton-inspector="9"/, 'W1_UI_PICK_ADDS_TEMPORARY_DETAIL');
   assert.match(api.skeletonTechnicalHTML(oc.sel), /data-skeleton-member="9" aria-pressed="true"/, 'W1_UI_PICK_MARKED_IN_LIST');
 });
+
+test('W1_UI_PICKED_MEMBER_LENGTH_TAG_BESIDE_CARD', () => {
+  const context = load(), {api, oc} = context;
+  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800), timber(9, 2, 900, 100, '+v', 1250)]);
+  oc.sel = {kind: 'boundary', id: 1}; oc.selection = [oc.sel];
+  assert.equal(typeof api.skeletonLengthTagText, 'function', 'W1_UI_LENGTH_TAG');
+  assert.equal(api.skeletonLengthTagText('boundary', 1), '', 'W1_UI_NO_PICK_NO_LENGTH_TAG');
+  oc.skeletonPick = {kind: 'boundary', id: 1, timber: 9};
+  assert.equal(api.skeletonLengthTagText('boundary', 1), '角材 9 · 1250 mm', 'W1_UI_LENGTH_TAG_NATIVE_LENGTH');
+  // Only the card that owns the pick shows the tag; another selection clears it.
+  assert.equal(api.skeletonLengthTagText('placement', 2), '', 'W1_UI_LENGTH_TAG_ONLY_PICKED_CARD');
+  oc.sel = {kind: 'boundary', id: 9}; oc.selection = [oc.sel];
+  assert.equal(api.skeletonLengthTagText('boundary', 1), '', 'W1_UI_LENGTH_TAG_CLEARED_WITH_SELECTION');
+  // The shipping faceCard draws the tag on the card group, outside the compact-hidden body.
+  assert.ok(app.includes('drawConfirmedSkeleton(f, th, k); drawSkeletonLengthTag(f, g);'), 'W1_UI_LENGTH_TAG_DRAWN_ON_CARD');
+});
diff --git "a/\351\234\200\346\261\202\345\270\263.md" "b/\351\234\200\346\261\202\345\270\263.md"
index [sha]..[sha] 100644
--- "a/\351\234\200\346\261\202\345\270\263.md"
+++ "b/\351\234\200\346\261\202\345\270\263.md"
@@ -96,6 +96,12 @@
 | R18 | 同一份網格只准一個方向錯縫(#314) | L3(main `[sha]`,#338 CI run [sha] 七 job 全綠);L4(2026-11-07 雲端實機核對：建立物件 → 網格系統 → u、v 兩軸都按「相鄰格子相位差」→ 預覽並建立被拒「同一份網格只能有一軸錯開(D10b)」;只留一軸可建立;[核對紀錄](evidence/l4-cloud-[sha]/README.md))。拒絕原因顯示在「斷面與拉伸的連動影響」標題下(核對紀錄發現 2,送審於 [#376](https://github.com/ZhiQiYang/geometry-axiom/pull/376)(commit `[sha]`;進 main 與否以 #376 狀態為準));#376 已進 main(`[sha]`),2026-11-21 在 main `[sha]` 重走(L4,只用 UI):兩軸都設相位差被拒時,原因列在「場景 · I8」,不再出現「斷面與拉伸的連動影響」標題,確認鈕停用、零寫入;只留一軸 → 預覽 → 取消 → 確認 → 復原／重做 → 另存冷開都對得上;拒絕原因仍是核心原文(「all world invariants pass」「line 48: I24: …」,行號每次不同),只記錄(發現 21c-2);[核對紀錄](evidence/l4-cloud-[sha]/README.md) |
 | R19 | 柱子在牆轉折處的壁邊材接法，閱讀 A(#318) | L3（條文 I19 例外三／R6(d)，main `[sha]`）。[11-14 依序放置的核對](evidence/l4-cloud-[sha]/README.md)未放出兩支互頂。L4（2026-11-21，main `[sha]`）：建立六面盒 → 建立貼牆角的 RC 柱 → 天花面套用柱投影形成 13 mm 牆階 →「兩支互頂壁邊材」選兩條固定邊 → 預覽兩支各長 500 mm、木材接觸 14 mm → 確認 → 一次復原移除兩支、重做恢復兩支。僅核此柱與轉角配置；其餘房型及使用者驗收待核。[逐步截圖與結果](evidence/l4-cloud-[sha]/main-[sha]/R19/README.md) |
 
+### 第五組：2026-12-05 新提
+
+| 編號 | 功能 | 出處 | 層級 | 缺什麼 |
+|---|---|---|---|---|
+| R23 | 物件畫布選到角材時，卡片旁直接顯示長度 | 使用者原話(雲端 Claude session，2026-12-05):「在物件畫布上選到角材的時候，希望卡片旁邊直接顯示它的長度，不用再點進檢查器看。」 | L0(已記下)。工作樹候選(未提交、未開 PR，不到 L2):點選卡片上的確認後骨架角材後，卡片右側顯示「角材 N · 長度 mm」標籤(`drawSkeletonLengthTag`，值與檢查器 `[data-skeleton-length]` 同源);Node 測試 `W1_UI_PICKED_MEMBER_LENGTH_TAG_BESIDE_CARD` 通過 | 只涵蓋物件畫布上可點的確認後骨架角材(W1)；面內工作區的角材選取不在本片。未在真瀏覽器看過標籤位置與 390 px 窄版；未提交、未審查 |
+
 ## 2026-11-16 R01 後續切片開工紀錄
 
 - 使用者於 Codex「精簡專案冗餘程式碼」續問「接下來開始繼續推進這個專案進度」。本輪選取已核准、未交付的 R01 整組解除 UI；沿用既有需求，不新增條文或把此句解作全面功能完成。

```

## 代理給使用者的最終回報

剛才還在跑的 `test_axiom_reader.py` 已經跑完，53 個測試全部通過。現在 `[instructions file]` 列的三項檢查都過了，`app.js` 的語法檢查也沒問題。

這次改到的檔案是 `geometry-web/app.js`、`geometry-web/docs/DOM-CONTRACT.md`、`tests/test_w1_skeleton_presentation.js`、`tests/diagnostics/w1_skeleton_browser.cjs` 和 `需求帳.md`，都還沒提交。

標籤還是沒有人在畫面上實際看過，因為真瀏覽器診斷在這個環境不能跑，要你在本機跑一次才算確認。
