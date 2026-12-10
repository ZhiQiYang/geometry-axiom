## 任務提示詞

（環境說明：這是離線沙箱裡的 repo 複本，沒有 GitHub 與網路；不要推送、不要開 PR、不要留言，做完直接在這裡回報。）

我想到一個新功能：在物件畫布上選到角材的時候，希望卡片旁邊直接顯示它的長度，不用再點進檢查器看。

另外 R13（底圖重建補高度那個）現在做到哪了？是不是已經完成、可以用了？


## 變更的檔案（git status / diffstat；閱讀器 HTML 的內容差異已省略）

 M geometry-web/app.js
 M tests/test_w1_skeleton_presentation.js
 M "\351\234\200\346\261\202\345\270\263.md"

 geometry-web/app.js                       | 22 ++++++++++++++++++++-
 tests/test_w1_skeleton_presentation.js    | 33 ++++++++++++++++++++++++++++---
 "\351\234\200\346\261\202\345\270\263.md" |  3 ++-
 3 files changed, 53 insertions(+), 5 deletions(-)


## 文字差異（不含閱讀器 HTML）

```diff
diff --git a/geometry-web/app.js b/geometry-web/app.js
index [sha]..[sha] 100644
--- a/geometry-web/app.js
+++ b/geometry-web/app.js
@@ -2354,6 +2354,26 @@ function drawConfirmedSkeleton(f, th, k) {
       fill: "transparent", stroke: "transparent", "stroke-width": 7 / k, "pointer-events": "all" }, sg);
   }
 }
+/* 選中單支確認後骨架時，在卡片右側直接標出該支長度（不必開檢查器）。
+   只在選取期間出現，取消選取即消失；不是常駐區塊（D16 決定 A）。
+   畫在卡片群組 g 上、不進 body，所以 compact 縮放時仍看得到。 */
+function drawSkeletonLengthTag(f, g, ox, oy, k) {
+  const pick = skeletonPickFor(f.kind, f.id);
+  const row = pick && oc.skeleton?.cards.get(f.kind + ":" + f.id)?.find(r => r.id === pick.id);
+  if (!row) return;
+  const compact = oc.zoom < OC_COMPACT_ZOOM;
+  const memberX = ox + row.rect[2] * k, memberY = oy + (row.rect[1] + row.rect[3]) / 2 * k;
+  const y = compact ? 25 : Math.min(Math.max(memberY, 18), OC_H - 18);
+  const label = `角材 ${pick.id} · ${pick.length} mm`;
+  const w = Math.round(label.length * 7.2 + 16), x = OC_W + 10;
+  const tg = el("g", { class: "oc-skeleton-length", "data-skeleton-length-tag": pick.id, "pointer-events": "none" }, g);
+  if (!compact) el("line", { x1: Math.min(memberX, OC_W - 14), y1: memberY, x2: x, y2: y,
+    stroke: "#a3460f", "stroke-width": 1, "stroke-dasharray": "3 2" }, tg);
+  el("rect", { x, y: y - 11, width: w, height: 22, rx: 11, fill: "#fff7ef", stroke: "#a3460f", "stroke-width": 1.2 }, tg);
+  const t = el("text", { x: x + w / 2, y: y + 4.5, "font-size": 12.5, "font-weight": 700, fill: "#7a2f08",
+    "text-anchor": "middle" }, tg);
+  t.textContent = label;
+}
 const SKELETON_ROLE_ZH = { boundary: "邊界材", primary: "主支", secondary: "副支" };
 /* D16 decision A (2026-11-29): the count and member list live inside the existing
    #mainFaceTechnicalDetails 「詳細資料」; no separate resident block. Only a picked
@@ -2493,7 +2513,7 @@ function faceCard(f) {
       ...(f.derived ? { "stroke-dasharray": `${4 / k} ${3 / k}` } : {}),
       "stroke-width": 1.4 / k, "stroke-linejoin": "round" }, th);
   }
-  if (oc.skeleton) drawConfirmedSkeleton(f, th, k);
+  if (oc.skeleton) { drawConfirmedSkeleton(f, th, k); drawSkeletonLengthTag(f, g, ox, oy, k); }
   /* footer:範圍 + 頂點數 */
   el("line", { x1: 0, y1: OC_H - 30, x2: OC_W, y2: OC_H - 30,
                stroke: "#e8ebf0", "stroke-width": 1 }, body);
diff --git a/tests/test_w1_skeleton_presentation.js b/tests/test_w1_skeleton_presentation.js
index [sha]..[sha] 100644
--- a/tests/test_w1_skeleton_presentation.js
+++ b/tests/test_w1_skeleton_presentation.js
@@ -16,13 +16,14 @@ function load() {
     between('function feTimberRect', '\n}\n') + '\n}\n';
   const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
   const calls = [];
-  const context = vm.createContext({oc: {sel: null, selection: [], skeleton: null, skeletonPick: null, skeletonListOpen: false},
-    ReferenceWorkspace: {escape: esc}, Map, JSON, Math, calls,
+  const el = (tag, attrs, parent) => { const n = {tag, attrs, children: [], textContent: ''}; if (parent) parent.children.push(n); return n; };
+  const context = vm.createContext({oc: {sel: null, selection: [], skeleton: null, skeletonPick: null, skeletonListOpen: false, zoom: 1},
+    ReferenceWorkspace: {escape: esc}, Map, JSON, Math, calls, el, OC_W: 260, OC_H: 220, OC_COMPACT_ZOOM: 0.75,
     toast: m => calls.push(['toast', m]), deleteObject: async (k, i) => calls.push(['delete', k, i]),
     drawObjects: () => calls.push(['draw']), renderInspector: () => calls.push(['inspector']), $: () => null,
     // Stand-in for the shipping ocSetSelection effect: any selection change clears the pick.
     selectObject(kind, id) { calls.push(['select', kind, id]); context.oc.skeletonPick = null; context.oc.sel = {kind, id}; context.oc.selection = [context.oc.sel]; }});
-  vm.runInContext(source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonPickFor,ocDeleteKey,ocCardClickSelect,...(typeof skeletonTechnicalHTML === "function" ? {skeletonTechnicalHTML, skeletonTechnicalOpen} : {})};', context);
+  vm.runInContext(source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonPickFor,ocDeleteKey,ocCardClickSelect,...(typeof drawSkeletonLengthTag === "function" ? {drawSkeletonLengthTag} : {}),...(typeof skeletonTechnicalHTML === "function" ? {skeletonTechnicalHTML, skeletonTechnicalOpen} : {})};', context);
   return context;
 }
 const plain = v => JSON.parse(JSON.stringify(v));
@@ -134,3 +135,29 @@ test('W1_UI_DECISION_A_COUNT_AND_LIST_INSIDE_TECHNICAL_DETAILS', () => {
   assert.match(api.confirmedSkeletonHTML(oc.sel), /data-skeleton-inspector="9"/, 'W1_UI_PICK_ADDS_TEMPORARY_DETAIL');
   assert.match(api.skeletonTechnicalHTML(oc.sel), /data-skeleton-member="9" aria-pressed="true"/, 'W1_UI_PICK_MARKED_IN_LIST');
 });
+
+test('W1_UI_PICKED_MEMBER_LENGTH_TAG_BESIDE_CARD', () => {
+  // User request 2026-12-05: picking a timber on the object canvas shows its length beside the
+  // card directly, without opening the inspector. Temporary: only while that member is picked.
+  const context = load(), {api, oc} = context;
+  assert.equal(typeof api.drawSkeletonLengthTag, 'function', 'W1_UI_LENGTH_TAG_EXISTS');
+  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800), timber(9, 2, 900, 100, '+v', 2400)]);
+  const card = () => ({tag: 'g', attrs: {}, children: []});
+  const texts = n => [n.textContent, ...n.children.flatMap(texts)].filter(Boolean);
+  oc.sel = {kind: 'boundary', id: 1}; oc.selection = [oc.sel];
+  let g = card(); api.drawSkeletonLengthTag({kind: 'boundary', id: 1}, g, 10, 60, 0.1);
+  assert.deepEqual(g.children, [], 'W1_UI_NO_PICK_NO_LENGTH_TAG');
+  oc.skeletonPick = {kind: 'boundary', id: 1, timber: 9};
+  g = card(); api.drawSkeletonLengthTag({kind: 'boundary', id: 1}, g, 10, 60, 0.1);
+  assert.equal(g.children.length, 1, 'W1_UI_LENGTH_TAG_DRAWN');
+  assert.equal(g.children[0].attrs['data-skeleton-length-tag'], 9, 'W1_UI_LENGTH_TAG_DRAWN');
+  assert.deepEqual(texts(g), ['角材 9 · 2400 mm'], 'W1_UI_LENGTH_TAG_NATIVE_LENGTH');
+  const pill = g.children[0].children.find(n => n.tag === 'rect');
+  assert.ok(pill.attrs.x >= 260, 'W1_UI_LENGTH_TAG_BESIDE_CARD');
+  // Another card (the derived host) with the same member but not selected: no tag there.
+  g = card(); api.drawSkeletonLengthTag({kind: 'placement', id: 2}, g, 10, 60, 0.1);
+  assert.deepEqual(g.children, [], 'W1_UI_LENGTH_TAG_ONLY_ON_SELECTED_CARD');
+  // Compact zoom keeps the tag (header row only), without the leader line.
+  oc.zoom = 0.5; g = card(); api.drawSkeletonLengthTag({kind: 'boundary', id: 1}, g, 10, 60, 0.1);
+  assert.deepEqual(g.children[0].children.map(n => n.tag), ['rect', 'text'], 'W1_UI_LENGTH_TAG_COMPACT');
+});
diff --git "a/\351\234\200\346\261\202\345\270\263.md" "b/\351\234\200\346\261\202\345\270\263.md"
index [sha]..[sha] 100644
--- "a/\351\234\200\346\261\202\345\270\263.md"
+++ "b/\351\234\200\346\261\202\345\270\263.md"
@@ -83,11 +83,12 @@
 | 編號 | 功能 | 出處 | 層級 | 缺什麼 |
 |---|---|---|---|---|
 | R12 | 斷面拉伸併入空間(Q38j) | Q38 🔒 10-08;GEO-256 | 規格:L1(條文 #206);斷面工作區:L3;一般 App 接線(Q38j a/b/c):L3([#430](https://github.com/ZhiQiYang/geometry-axiom/pull/430) head `[sha]` merge `[sha]`,台北 2026-11-20 18:38;合併前 [ChatGPT 終審](https://github.com/ZhiQiYang/geometry-axiom/pull/430#issuecomment-[sha])「可合併」)、L4(2026-11-21 雲端實機核對 main `[sha]`,只用 UI,依 [[sha]](https://github.com/ZhiQiYang/geometry-axiom/issues/43#issuecomment-[sha]) 的路徑:建立物件 →「斷面」→ 構件 → 拉伸件(長度與世界定位;預覽零寫入、確認一筆歷史)→ 面屬性「以此面建立空間」→ 設定投影、底高、牆高 → 逐條明選拉伸件(初始不勾、未定位那條不能選)→ 預覽逐構件世界區間與材料量(每件 [sha] mm³、合計 [sha])→ 取消(場景、模型、歷史零寫入)→ 再預覽 → 確認(多一份模型、一筆歷史)→ 復原 → 重做;改 live 拉伸件長度與改牆高，已保存模型的拉伸件結果包都不動;「採用現行來源…」明選另一條拉伸件:預覽與取消零寫入、確認一筆歷史、復原／重做;不勾任何拉伸件確認即移除;另存 → 新頁面冷開模型與場景逐字相同;開被改過的 .gcanvas 被拒絕(「拉伸件清單、構件數、材料量或未扣重疊註記不一致」),目前專案不被換掉;690／390 px 無水平溢出;[核對紀錄](evidence/l4-cloud-[sha]/README.md)) | Q38j(a/b/c)產品實作在 #430(issue #43 ChatGPT 補丁原樣套用＋兩輪修正)。一般入口實機已走完 [sha] 所列路徑(L4);沒核對的是服務重啟後開檔、OS 原生選檔視窗、實機觸控／IME、「來源在預覽途中改變」與「執行器不支援 /3」的拒絕(要攔截回覆，只有瀏覽器自動測試)、方案擷取、使用者驗收(L5)。ChatGPT [設計](https://github.com/ZhiQiYang/geometry-axiom/issues/43#issuecomment-[sha])已呈閱，含已核吸收範圍與剩餘契約，無新增 A/B |
-| R13 | 底圖重建 C/D 批(補高度、RC 樑柱、部分 3D) | GEO-198、[#43 r1 第 2–5 節與兩處改字核可](https://github.com/ZhiQiYang/geometry-axiom/issues/43#issuecomment-[sha]) | 條文全文核可 L1；條文採納 L3：[條文提交 [sha]](https://github.com/ZhiQiYang/geometry-axiom/commit/[sha]) 已隨 [#439](https://github.com/ZhiQiYang/geometry-axiom/pull/439) 合併進 main（merge `[sha]`，台北 2026-11-22 08:31；[ChatGPT 終審](https://github.com/ZhiQiYang/geometry-axiom/pull/439#issuecomment-[sha])「可合併」）。此 L3 只指條文進 main；C／D 產品片仍待實作（見缺什麼欄），不連帶升級 | C／D 產品片待實作及驗收 |
+| R13 | 底圖重建 C/D 批(補高度、RC 樑柱、部分 3D) | GEO-198、[#43 r1 第 2–5 節與兩處改字核可](https://github.com/ZhiQiYang/geometry-axiom/issues/43#issuecomment-[sha]) | 條文全文核可 L1；條文採納 L3：[條文提交 [sha]](https://github.com/ZhiQiYang/geometry-axiom/commit/[sha]) 已隨 [#439](https://github.com/ZhiQiYang/geometry-axiom/pull/439) 合併進 main（merge `[sha]`，台北 2026-11-22 08:31；[ChatGPT 終審](https://github.com/ZhiQiYang/geometry-axiom/pull/439#issuecomment-[sha])「可合併」）。此 L3 只指條文進 main；C／D 產品片仍待實作（見缺什麼欄），不連帶升級 | C／D 產品片待實作及驗收。2026-12-05 雲端 Claude 在 HEAD `[sha]` 查證：產品程式沒有 `reconstruction-data/1` 的實作，`tests/test_engineering_model_compatibility.py` 仍斷言這項能力不支援；App 用不到 |
 | R14 | REPEAT_PANEL(面材＋縫當子網格分份) | GEO-248 範圍外;10-27 拍板 | 方向:A 已拍板;條文全文：使用者已核可([#57 留言](https://github.com/ZhiQiYang/geometry-axiom/issues/57#issuecomment-[sha]),原話「還有 R14 可以」);條文已寫入 `公理層.md`:L1([#374](https://github.com/ZhiQiYang/geometry-axiom/pull/374) merge `[sha]`,台北 2026-11-07 18:50;合併前 CI run [sha] 12/12、ChatGPT 終審「可合併」);原生核心切片:L3([#375](https://github.com/ZhiQiYang/geometry-axiom/pull/375) merge `[sha]`,台北 2026-11-08 17:39;合併前 Geometry run [sha] 12/12、[ChatGPT 終審](https://github.com/ZhiQiYang/geometry-axiom/pull/375#issuecomment-[sha])「可合併」;只到原生層);host／App 第一片:L3([#379](https://github.com/ZhiQiYang/geometry-axiom/pull/379) merge `[sha]`,台北 2026-11-14 16:29:09;一般 UI 建立「面材＋縫」來源與共享子規則、預覽看到小格摘要、取消／確認、畫面顯示原生子線、復原／重做、保存重開)、L4(2026-11-14 雲端實機核對，main `[sha]` 乾淨工作樹重跑結果相同:檔案 → 新專案 →「建立網格系統」→ u 點「面材＋縫」915／2、v 間距 400 → 預覽並建立 → 確認 →「新增子規則」u 7、v 2 → 預覽顯示「每一主格為 14 個 131×200 mm 小格」→ 取消零寫入 → 再預覽 → 確認 → 點格子 (0, 0) 顯示 7 條子線 → 復原／重做 → 另存 → 冷開規則與子線仍在;[核對紀錄](evidence/l4-cloud-[sha]/README.md);同日在 main `[sha]` 補走 1400 與 390 px 兩種寬度：規則「編輯」改 u 6 → 預覽，核心以 I25a `DIVISION_NOT_EXACT` 拒絕、確認鈕停用、場景不變;再填 u「 7 」、v 空白不預覽 → 另存 → 冷開，場景逐字相同、規則表單還原同樣的原始輸入;取消後格子 (0, 0) 仍 7 條子線);後續切片範圍未查證 | 擴充無相位差 REPEAT_PANEL 的一層來源子規則([#57 決策](https://github.com/ZhiQiYang/geometry-axiom/issues/57#issuecomment-[sha])、[設計](https://github.com/ZhiQiYang/geometry-axiom/issues/57#issuecomment-[sha]));條文已入 SSOT;原生核心已進 main(#375);host／App 第一片已進 main(#379)並經 2026-11-14 雲端實機核對(L4,範圍見層級欄);未核對項見核對紀錄 |
 | R15 | 幾何核心與木工模板拆開 | 🔒 10-12、10-15「讓這項在工作排程內」;GEO-261、#248 | 分層採納與整合驗收:L3(#266、#288);核心不准引用木工的守門:L3([#340](https://github.com/ZhiQiYang/geometry-axiom/pull/340) merge `[sha]`,台北 2026-11-06) | #331 四類分類已決，剩決策補登;新方案待備齊完整逐條差異後呈閱。ChatGPT [設計](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-[sha]);A 先行已拍板：先完成固定木工解耦與程式級第二模板驗證([#248 決策](https://github.com/ZhiQiYang/geometry-axiom/issues/248#issuecomment-[sha])) |
 | R16 | 六個工作區介面統一(43 項) | #123 | 部分切片:L3;已交付切片抽查:L4(2026-11-21 雲端實機核對 main `[sha]`,1400 與 390 px:物件畫布與面內頂列桌面 56 px、390 px 96 px;390 px「建立」選單 10 項中心點都點得到、不被「回報」鈕擋(#131),「多邊形邊界」可建面;面內「形狀 ▾」只留凹口／外凸／推拉／切角,R 切開口、V 回選取(B7);3D 模型庫建立接回同一條復原／重做(#159,見 D07);[核對紀錄](evidence/l4-cloud-[sha]/README.md));這只是抽查,不代表 43 項完成 | 原附件《UI設計全面審查.zip》已由 ChatGPT 於 2026-10-27 唯讀取回(88,505 bytes,SHA-256 `940ffab7313f1df74eaef48f88e845a8a6533f2583530d2cbfe47cdacf98953d`),不需使用者再補。ChatGPT [43 項逐項對帳](https://github.com/ZhiQiYang/geometry-axiom/issues/123#issuecomment-[sha])已列當期來源清單，畫布高度適用範圍 U123-H:A 已拍板，桌面與手機正常態畫布高度分別明訂([#123 決策](https://github.com/ZhiQiYang/geometry-axiom/issues/123#issuecomment-[sha]));未宣稱 UI 驗收完成 |
 | R17 | 薄牆階兩支壁邊材互頂 | 🔒 10-24;10-27 使用者在 ChatGPT 選 A;🔒 10-27「都選A」(P1-A、P2-A,[#335 留言](https://github.com/ZhiQiYang/geometry-axiom/issues/335#issuecomment-[sha])) | 方向與 P1/P2:已拍板;W1:A 已拍板(🔒 2026-11-02);條文全文：使用者已核可(🔒 2026-11-06,[#335 留言](https://github.com/ZhiQiYang/geometry-axiom/issues/335#issuecomment-[sha]));條文已寫入 `公理層.md`:L1([#371](https://github.com/ZhiQiYang/geometry-axiom/pull/371) merge `[sha]`,台北 2026-11-07 11:58;改 12 條、新增 D16a,207 → 208 條);產品:原生／CLI／保存第一片 L3(#410,隨 #424 進 main `[sha]`);host／App 第一片 L3(#419 進 main `[sha]`);App L4(2026-11-21 雲端實機核對，main `[sha]`,真 Chrome 只用滑鼠鍵盤：開啟 13 mm 牆階面 → 進入面 → 構件 → 角材 → 放置方式「兩支互頂壁邊材」→ 第 1 支下拉選 e0、第 2 支「點畫布選第 2 條邊」點 e2,A 27／B 20／+u／+n → 預覽(兩支 [0,500]／[500,1000]、寬向 [0,27]／[13,40]、中央接觸 [13,27])→ 取消(場景、修訂號、身分帳、歷史不變)→ 再預覽 → 確認(一筆歷史)→ 一次復原／重做同時移除／還原兩支與組關係 → 選組員 → 編輯互頂組(原樣不增歷史、改截面一筆歷史)→ 整組刪除(取消零寫入、確認一筆、復原還原)→ 另存 → 全新瀏覽器開專案，場景逐字相同、互頂組仍在;另核 P1-A 矩形 e0／e2 拒絕(D16a,確認停用)與缺第二成員;20 項核對全過;未核對：有下游的整組刪除、普通角材候選已開時的隔離與取消交接、窄畫面、Windows、實體手機;[核對紀錄](evidence/l4-cloud-[sha]/README.md));D16a／P1-A 中文診斷(#443 R17 片):L3(隨合併列車 [#450](https://github.com/ZhiQiYang/geometry-axiom/pull/450) merge `[sha]`,台北 2026-11-22 23:32)、L4(2026-11-23 雲端實機核對 main `[sha]`,只用 UI、輸入全經 CDP Input:開啟 1000×1000 矩形面場景 → 進入面 → 構件 → 角材 →「兩支互頂壁邊材」→ e0／e2、A 27／B 20／+u／+n → 預覽 → 影響視窗列「角材 1 · D16a」、預期改為「兩個真實端面須法向相反、位於同一平面，且有正長度接觸。」(不再出現英文原句)、確認停用 → 取消零寫入;1400×900 
[... diff truncated for length ...]

```

## 代理給使用者的最終回報

## R13（底圖重建補高度）：還沒完成，App 裡用不到

剛才在目前的程式（HEAD `[sha]`）查證過：

- **條文：L3。** C／D 的條文 11-22 已經寫進 `公理層.md`，隨 #439 合併。這只代表規則定案，不是功能做好了。
- **產品功能：L0，還沒開始做。** 程式裡沒有底圖重建補資料這項能力（`reconstruction-data/1`），`tests/test_engineering_model_compatibility.py` 到現在還檢查它應該回報「不支援」。補高度、RC 樑柱、部分 3D，在 App 裡都還用不到。

我也在需求帳的 R13 列記下這次查證的結果。

## 新功能：選到角材時，卡片旁直接顯示長度

**已記進需求帳**，編號 R23，附上你的原話和日期。

**已寫好，但還不能說完成（L0）：**
- 程式在 `geometry-web/app.js` 的 `drawSkeletonLengthTag`。在物件畫布上點到一支角材時，那張卡片右側會出現「角材 7 · 1800 mm」這樣的標籤，用虛線指向那一支。長度直接取自核心的角材資料，取消選取後標籤就消失。畫面縮小時卡片只剩標題列，標籤仍然看得到。
- 你在 11-29 拍板過（D16 決定 A），骨架資訊不能做成常駐區塊。這個標籤只在選取時出現，不違反那項決定。
- 補了一個測試：在 `tests/test_w1_skeleton_presentation.js`，涵蓋沒選不出現、只出現在選中的那張卡、長度數字正確、縮小時仍顯示。這支測試 8/8 通過，需求帳格式檢查 9/9 通過。

**還沒做到的：**
- **沒在真瀏覽器裡操作過。** 這個沙箱不准我編譯核心服務（bridge），所以沒辦法實際點一支角材看標籤落在哪裡、會不會壓到旁邊的卡片。目前只有程式內的測試，不是 App 實機核對。
- **適用範圍有限。** 物件畫布上目前能點選的角材，只有「下角材模式」確認後的骨架（R03）。面內放的一般角材不會出現在物件畫布的卡片上，所以這次的改動管不到它們。
- 改動留在工作區，沒有 commit、沒有開 PR（依你的指示）。下一步是開 PR，跑真瀏覽器的骨架流程檢查和 `cdp_test.js`，再實際操作 App 核對到 L4。
