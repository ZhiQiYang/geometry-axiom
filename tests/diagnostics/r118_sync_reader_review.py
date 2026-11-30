#!/usr/bin/env python3
"""#118 留言 7253431434（sync_axiom_reader.py 靜態審查）的逐項查證。

不登錄任何 suite；只在記憶體或私有暫存目錄操作，**絕不寫入正典 HTML**。
每項的「應有行為」測試在現行 main 上預期紅，失敗訊息以具名 marker 開頭；
另附對照（control）測試證明紅燈不是測試本身壞掉。

    python3 -B tests/diagnostics/r118_sync_reader_review.py -v
"""
import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "geometry-guide/sync_axiom_reader.py"
SPEC = importlib.util.spec_from_file_location("reader_sync_r118", SCRIPT)
reader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reader)

INSERTED = "本章共通規則：所有入口都不得把未確認值當成正式輸入。"
NEW_SUB_SYNC = ("item.subs={};for(const b of state.blocks.filter(b=>b.clauseId===item.id&&b.section==='body'&&b.sub))"
                "{item.subs[b.sub]=b.source.replace(/^\\s*\\([a-z]\\)\\s*/,'');}")
OLD_SUB_SYNC_DRIFTED = ("for(const b of state.blocks.filter(b=>b.clauseId===item.id&&b.section==='body'&&b.sub)){"
                        "if(b.source===b.originalSource&&b.originalSub!==null){item.subs[b.sub]=b.originalSub;}"
                        "else if(b.source!==b.originalSource){item.subs[b.sub] = b.source.replace(/^\\s*\\([a-z]\\)\\s*/,'');}}")
CLOSE_CLEANUP = ("\n /* sheet 關閉時把 body 的讓位 padding 收回來。 */\n"
                 " dialogs.forEach(id=>{const d=document.getElementById(id);\n"
                 "  if(d)d.addEventListener('close',()=>{\n"
                 "   if(!dialogs.some(x=>{const o=document.getElementById(x);return o&&o.open;}))\n"
                 "    document.body.classList.remove('half-sheet-open');});});")


def first_style(markup):
    m = re.search(r"<style\b[^>]*>(.*?)</style>", markup, re.S)
    return m.group(1) if m else ""


def reembed(markup, state, clauses=None):
    if clauses is not None:
        markup = reader.replace_script(markup, "clause-data", reader.safe_json(clauses))
    return reader.replace_script(markup, "axiom-review-data", reader.safe_json(state))


class R118SyncReaderReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = reader.CANONICAL.read_text(encoding="utf-8")
        cls.axiom = reader.AXIOM.read_text(encoding="utf-8")
        cls.plain = reader.PLAIN.read_text(encoding="utf-8")
        cls.state = json.loads(reader.script_text(cls.html, "axiom-review-data"))
        cls.clauses = json.loads(reader.script_text(cls.html, "clause-data"))

    # ---- control：現行正典與重建都健康 ----
    def test_control_canonical_validates_and_rebuild_is_idempotent(self):
        result = reader.validate(self.html, self.axiom, self.plain)
        self.assertEqual(result["five_asserts"], "pass")
        self.assertTrue(reader.rebuild(self.html, self.axiom, self.plain) == self.html, "control: rebuild 應位元組冪等")

    # ---- 1 ----
    def test_1_unowned_normative_bytes_are_not_silently_dropped(self):
        heading = next(line for line in self.axiom.splitlines(keepends=True) if line.startswith("## 二、"))
        self.assertEqual(self.axiom.count(heading), 1)
        axiom = self.axiom.replace(heading, heading + "\n" + INSERTED + "\n", 1)
        try:
            out = reader.rebuild(self.html, axiom, self.plain)
        except ValueError:
            return  # fail-closed 拒絕即可接受
        report = reader.validate(out, axiom, self.plain)
        state = json.loads(reader.script_text(out, "axiom-review-data"))
        self.assertTrue(INSERTED in out,
                        "R118_1_UNOWNED_TEXT_DROPPED: 章標題與首條之間的規範文字既未拒絕也未出現在閱讀器；"
                        f"five_asserts={report['five_asserts']} textRevision {self.state['textRevision']}->{state['textRevision']} "
                        f"snapshotId {self.state['snapshotId']}->{state['snapshotId']}")

    # ---- 2 ----
    def test_2a_noneditable_body_block_cannot_escape_dom_integrity(self):
        state = copy.deepcopy(self.state)
        block = next(b for b in state["blocks"] if b["id"] == "D1.body.p01")
        block["editable"] = False
        markup = reembed(self.html, state)
        anchor = '<div class="review-block" data-block-id="D1.body.p01" id="block-D1.body.p01"><p class="review-target">'
        self.assertEqual(markup.count(anchor), 1)
        start = markup.index(anchor) + len(anchor)
        end = markup.index("</p>", start)
        markup = markup[:start] + "錯誤的 D1 文字" + markup[end:]
        try:
            reader.validate(markup, self.axiom, self.plain)
        except AssertionError:
            return
        self.fail("R118_2A_NONEDITABLE_ESCAPES_ASSERT5: editable:false 讓 D1.body.p01 的錯誤可見文字通過 validate")

    def test_2b_hidden_body_block_cannot_pass_text_comparison(self):
        anchor = 'id="block-D1.body.p01"><p class="review-target">'
        self.assertEqual(self.html.count(anchor), 1)
        markup = self.html.replace(anchor, 'id="block-D1.body.p01"><p class="review-target" hidden="">', 1)
        try:
            reader.validate(markup, self.axiom, self.plain)
        except AssertionError:
            return
        self.fail("R118_2B_HIDDEN_TARGET_PASSES: 規範段落加 hidden 後 validate 仍回 pass")

    def test_2_control_example_blocks_are_noneditable_today(self):
        kinds = {(b["section"], b["editable"]) for b in self.state["blocks"]}
        self.assertEqual(kinds, {("body", True), ("plain", True), ("example", False)})

    # ---- 3 ----
    def _optimized(self, flag):
        code = (
            "import importlib.util,json,sys\n"
            "s=importlib.util.spec_from_file_location('r',sys.argv[1]);r=importlib.util.module_from_spec(s);s.loader.exec_module(r)\n"
            "h=r.CANONICAL.read_text(encoding='utf-8')\n"
            "h=h.replace('<p class=\"review-target\">','<p class=\"review-target\">錯字',1)\n"
            "try:\n print(json.dumps(r.validate(h,r.AXIOM.read_text(encoding='utf-8'),r.PLAIN.read_text(encoding='utf-8')),ensure_ascii=False))\n"
            "except AssertionError as e:\n print('REJECTED',e);sys.exit(3)\n")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("PYTHONOPTIMIZE", None)
        return subprocess.run([sys.executable, *flag, "-B", "-c", code, str(SCRIPT)],
                              capture_output=True, text=True, env=env, timeout=600)

    def test_3_control_plain_python_rejects_typo(self):
        result = self._optimized([])
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn("assert 5 DOM", result.stdout)

    def test_3_optimized_python_cannot_disable_reader_integrity_checks(self):
        result = self._optimized(["-O"])
        self.assertNotEqual(result.returncode, 0,
                            "R118_3_OPTIMIZE_DISABLES_ASSERTS: python -O 下錯字正典回報 " + result.stdout.strip()[:160])

    def test_3_cli_check_under_optimize_in_private_copy(self):
        # 真 CLI `--check`，但跑在私有複本：正典 HTML 只改複本。
        with tempfile.TemporaryDirectory(prefix="r118-") as tmp:
            tmp = Path(tmp)
            guide = tmp / "geometry-guide"
            guide.mkdir()
            for name in ("sync_axiom_reader.py", "axiom_matrix.py", "公理層-白話.md"):
                shutil.copy2(ROOT / "geometry-guide" / name, guide / name)
            shutil.copy2(reader.AXIOM, tmp / "公理層.md")
            (guide / "公理層-閱讀器.html").write_text(
                self.html.replace('<p class="review-target">', '<p class="review-target">錯字', 1), encoding="utf-8")
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            env.pop("PYTHONOPTIMIZE", None)
            cmd = [sys.executable, "-B", str(guide / "sync_axiom_reader.py"), "--check"]
            normal = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=600)
            self.assertNotEqual(normal.returncode, 0, "control: 一般 --check 應拒絕錯字")
            self.assertIn("assert 5 DOM", normal.stderr)
            optimized = subprocess.run(cmd, capture_output=True, text=True, timeout=600,
                                       env=dict(env, PYTHONOPTIMIZE="1"))
            self.assertNotEqual(optimized.returncode, 0,
                                "R118_3_PYTHONOPTIMIZE_CLI_CHECK_PASSES: exit=%d %s"
                                % (optimized.returncode, optimized.stdout.strip()[:160]))

    # ---- 4 ----
    def test_4_self_consistent_wrong_title_is_rejected(self):
        state, clauses = copy.deepcopy(self.state), copy.deepcopy(self.clauses)
        old = next(c for c in clauses if c["id"] == "D1")["title"]
        for group in (clauses, state["clauses"]):
            next(c for c in group if c["id"] == "D1")["title"] = "錯誤標題"
        markup = reembed(self.html, state, clauses)
        for before, after in ((f'<h2 id="title-D1">{old}</h2>', '<h2 id="title-D1">錯誤標題</h2>'),
                              (f'data-title="{old}" id="D1"', 'data-title="錯誤標題" id="D1"'),
                              (f'<span class="clause-no">D1</span><span class="toc-title">{old}</span>',
                               '<span class="clause-no">D1</span><span class="toc-title">錯誤標題</span>')):
            self.assertEqual(markup.count(before), 1, before)
            markup = markup.replace(before, after, 1)
        try:
            reader.validate(markup, self.axiom, self.plain)
        except AssertionError:
            return
        self.fail(f"R118_4_WRONG_TITLE_PASSES: D1 標題 {old!r} 被自洽改成「錯誤標題」後 validate 仍回 pass")

    # ---- 5 ----
    def test_5_css_marker_outside_style_does_not_count_as_applied(self):
        self.assertEqual(self.html.count(reader.REF_PREVIEW_CSS), 1)
        markup = self.html.replace(reader.REF_PREVIEW_CSS, "", 1)
        script = reader.script_text(markup, "reader-script")
        markup = reader.replace_script(markup, "reader-script", "/* #ref-preview{position:fixed */\n" + script)
        try:
            out = reader.rebuild(markup, self.axiom, self.plain)
        except ValueError:
            return
        report = reader.validate(out, self.axiom, self.plain)
        self.assertTrue(reader.REF_PREVIEW_CSS in first_style(out),
                      "R118_5_CSS_MARKER_IN_JS_SKIPS_PATCH: REF_PREVIEW_CSS 不在 <style>，rebuild 與 validate 仍過 "
                      f"(patches={report['patches']})")

    # ---- 6 ----
    def test_6a_partially_evolved_reference_regex_is_not_silently_kept(self):
        new = r"[DIR]\d+[a-z]?"
        partial = r"D\d+[a-z]?|I\d+[a-z]?|R\d+"
        self.assertEqual(self.html.count(new), 2)
        markup = self.html.replace(new, partial)
        try:
            out = reader.rebuild(markup, self.axiom, self.plain)
        except ValueError:
            return
        reader.validate(out, self.axiom, self.plain)
        self.assertTrue(partial not in out,
                         "R118_6A_REGEX_MIGRATION_SILENT: 不支援 R 後綴(R58a/R58b)的引用 regex 原樣留下，rebuild 與 validate 仍過")

    def test_6b_drifted_sub_sync_is_not_silently_kept(self):
        self.assertEqual(self.html.count(NEW_SUB_SYNC), 1)
        markup = self.html.replace(NEW_SUB_SYNC, OLD_SUB_SYNC_DRIFTED, 1)
        try:
            out = reader.rebuild(markup, self.axiom, self.plain)
        except ValueError:
            return
        reader.validate(out, self.axiom, self.plain)
        self.assertTrue(NEW_SUB_SYNC in out,
                      "R118_6B_SUB_SYNC_MIGRATION_SILENT: 多一個空白的舊 sub-sync 原樣留下，rebuild 與 validate 仍過")

    # ---- 7 ----
    def test_7_check_rejects_canonical_missing_a_patch(self):
        self.assertEqual(self.html.count(CLOSE_CLEANUP), 1)
        markup = self.html.replace(CLOSE_CLEANUP, "", 1)
        # control：rebuild 路徑會把它補回來（所以冪等測試間接抓得到）
        self.assertTrue(CLOSE_CLEANUP in reader.rebuild(markup, self.axiom, self.plain), "control: rebuild 應補回 close cleanup")
        reader.PATCHES.reset()  # 模擬全新 `--check` 行程：PatchLog 是空的
        try:
            report = reader.validate(markup, self.axiom, self.plain)  # == `--check` 的唯一動作
        except AssertionError:
            return
        self.fail("R118_7_CHECK_GREEN_WITHOUT_PATCH: 缺 sheet 關閉收回 padding 的正典 --check 仍回 "
                  f"five_asserts={report['five_asserts']} patches={report['patches']}")


if __name__ == "__main__":
    unittest.main()
